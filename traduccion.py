"""Representación intermedia didáctica del AST, no un backend ejecutable."""
from dataclasses import fields
import analizador as a


def ast_text(nodes):
    lines = ['Programa']
    def visit(value, depth, label=''):
        prefix = '  ' * depth + label
        if isinstance(value, (a.Node, a.Param)):
            lines.append(f'{prefix}{type(value).__name__} [L{value.token.line}:C{value.token.column}]')
            for f in fields(value):
                if f.name == 'token': continue
                visit(getattr(value, f.name), depth+1, f.name+': ')
        elif isinstance(value, (tuple, list)):
            lines.append(prefix + f'[{len(value)}]')
            for item in value: visit(item, depth+1)
        elif isinstance(value, a.Token):
            lines.append(prefix + repr(value.lexeme))
        else: lines.append(prefix + ('?' if value is a.UNSET else repr(value)))
    for node in nodes: visit(node, 1)
    return '\n'.join(lines)


class Translator:
    def __init__(self):
        self.lines = []
        self.temps = self.labels = self.names = 0
        self.scopes = [{}]
        self.loops = []

    def emit(self, text): self.lines.append(text)
    def temp(self):
        self.temps += 1
        return f'%t{self.temps}'
    def label(self):
        self.labels += 1
        return f'L{self.labels}'
    def bind(self, name):
        self.names += 1
        ref = f'{name}#{self.names}'
        self.scopes[-1][name] = ref
        return ref
    def ref(self, name):
        return next((s[name] for s in reversed(self.scopes) if name in s), name)
    def calc(self, expr):
        t = self.temp(); self.emit(f'{t} = {expr}'); return t
    def expr(self, n):
        if isinstance(n, a.Literal):
            # Preserve the Kotlin source spelling; templates are symbolic intrinsics.
            raw = n.token.lexeme.replace('\n', '\\n')
            if n.type_name == 'String' and '$' in raw:
                return self.calc(f'template {raw}')
            return raw
        if isinstance(n, a.Name): return self.calc(self.ref(n.name))
        if isinstance(n, a.Group): return self.expr(n.inner)
        if isinstance(n, a.Unary): return self.calc(f'{n.op} {self.expr(n.right)}')
        if isinstance(n, a.Binary):
            l = self.expr(n.left)
            if n.op in ('&&', '||'):
                t, end = self.temp(), self.label()
                self.emit(f'{t} = {l}')
                self.emit(f'if{"False" if n.op == "&&" else "True"} {t} goto {end}')
                self.emit(f'{t} = {self.expr(n.right)}')
                self.emit(end+':'); return t
            r = self.expr(n.right)
            return self.calc(f'{l} {n.op} {r}')
        if isinstance(n, a.Call):
            args = [self.expr(x) for x in n.args]
            for arg in args: self.emit(f'param {arg}')
            return self.calc(f'call {n.callee.name}, {len(args)}')
        if isinstance(n, a.Assign):
            name = self.ref(n.target.name)
            old = self.calc(name) if n.op != '=' else None
            val = self.expr(n.value)
            if old is not None: val = self.calc(f'{old} {n.op[0]} {val}')
            self.emit(f'{name} = {val}'); return 'Unit'
        if isinstance(n, a.IncDec):
            name = self.ref(n.operand.name)
            old = self.calc(name)
            new = self.calc(f'{old} {n.op[0]} 1')
            self.emit(f'{name} = {new}')
            return new if n.prefix else old
        raise ValueError(f'Expresión no traducible: {type(n).__name__}')
    def branch(self, n):
        self.scopes.append({})
        try: self.stmt(n)
        finally: self.scopes.pop()
    def stmt(self, n):
        if isinstance(n, a.Directive): self.emit(f'; {n.token.lexeme} {n.name}')
        elif isinstance(n, a.VarDecl):
            val = self.expr(n.initializer) if n.initializer else None
            name = self.bind(n.name)
            self.emit(f'decl {"var" if n.mutable else "val"} {name}: {n.declared_type or "inferido"}')
            if val is not None: self.emit(f'{name} = {val}')
        elif isinstance(n, a.FunDecl):
            self.emit(f'func {n.name}:'); self.scopes.append({})
            for p in n.params: self.emit(f'arg {self.bind(p.name)}: {p.type_name}')
            if n.expression_body: self.emit(f'return {self.expr(n.body)}')
            else:
                for s in n.body.statements: self.stmt(s)
                if n.return_type == 'Unit': self.emit('return Unit')
            self.scopes.pop(); self.emit(f'endfunc {n.name}'); self.emit('')
        elif isinstance(n, a.Block):
            self.scopes.append({})
            for s in n.statements: self.stmt(s)
            self.scopes.pop()
        elif isinstance(n, a.ExprStmt): self.expr(n.expression)
        elif isinstance(n, a.IfStmt):
            other, end = self.label(), self.label()
            self.emit(f'ifFalse {self.expr(n.condition)} goto {other}')
            self.branch(n.then_branch)
            if n.else_branch:
                self.emit(f'goto {end}'); self.emit(other+':'); self.branch(n.else_branch); self.emit(end+':')
            else: self.emit(other+':')
        elif isinstance(n, a.WhileStmt):
            start, end = self.label(), self.label()
            self.emit(start+':'); self.emit(f'ifFalse {self.expr(n.condition)} goto {end}')
            self.loops.append((end, start)); self.branch(n.body); self.loops.pop()
            self.emit(f'goto {start}'); self.emit(end+':')
        elif isinstance(n, a.ForStmt):
            iterator = self.calc(f'iterator {self.expr(n.iterable)}')
            start, end = self.label(), self.label()
            self.scopes.append({}); name = self.bind(n.variable.lexeme)
            self.emit(f'decl iterador {name}'); self.emit(start+':')
            check = self.calc(f'hasNext {iterator}'); self.emit(f'ifFalse {check} goto {end}')
            self.emit(f'{name} = next {iterator}')
            self.loops.append((end, start)); self.branch(n.body); self.loops.pop()
            self.emit(f'goto {start}'); self.emit(end+':'); self.scopes.pop()
        elif isinstance(n, a.ReturnStmt): self.emit(f'return {self.expr(n.value) if n.value else "Unit"}')
        elif isinstance(n, a.BreakStmt): self.emit(f'goto {self.loops[-1][0 if n.keyword == "break" else 1]}')
        else: raise ValueError(f'Instrucción no traducible: {type(n).__name__}')
    def translate(self, nodes):
        self.emit('; IR DIDÁCTICO / TRES DIRECCIONES (no ejecutable)')
        self.emit('; %tN = temporal; nombre#N = símbolo; L N = etiqueta')
        self.emit('; template, iterator, hasNext y next son operaciones abstractas.'); self.emit('')
        for n in nodes: self.stmt(n)
        return '\n'.join(self.lines)+'\n'


def translate_kotlin(source):
    result = a.analyze_kotlin(source)
    if not result.ok: raise ValueError('Corrige los errores del análisis antes de traducir.')
    return Translator().translate(result.ast)
