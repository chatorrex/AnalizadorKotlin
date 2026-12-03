"""Analizador educativo para un subconjunto explícito de Kotlin.

Fases: lexer con posiciones, parser de descenso recursivo y revisión semántica
con tabla de símbolos y ámbitos. No sustituye al compilador oficial Kotlin.
No se ejecuta código Kotlin ni se traduce/compila desde aquí.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any


KEYWORDS = {
    "fun", "val", "var", "if", "else", "while", "for", "in", "return",
    "break", "continue", "true", "false", "null", "package", "import",
    "class", "object", "interface", "when", "do", "try", "catch",
    "finally", "throw", "data", "enum", "sealed", "open", "override",
    "private", "public", "internal", "protected", "const", "lateinit",
    "typealias", "as", "is", "this", "super",
}
TYPES = {"Int", "Long", "Double", "Float", "Boolean", "String", "Char", "Unit"}
BUILTINS = {"print", "println", "readLine"}
OPERATORS = [
    "!==", "===", "?.", "?:", "::", "->", "++", "--", "+=", "-=", "*=", "/=", "%=",
    "==", "!=", ">=", "<=", "&&", "||", "..", "!!", "+", "-", "*", "/", "%",
    "=", "<", ">", "!", "?", ".",
]
DELIMITERS = {"(", ")", "{", "}", "[", "]", ":", ",", ";"}
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%="}
NUMERIC = {"Int", "Long", "Double", "Float"}
INTEGER = {"Int", "Long"}
UNSET = object()


@dataclass(frozen=True)
class Token:
    kind: str
    lexeme: str
    line: int
    column: int
    offset: int = 0

    @property
    def category(self) -> str:
        return {
            "KEYWORD": "Reservada", "TYPE": "Tipo", "IDENT": "Identificador",
            "INT": "Entero", "LONG": "Entero Long", "FLOAT": "Decimal Float",
            "DOUBLE": "Decimal", "STRING": "Cadena", "CHAR": "Carácter",
            "OP": "Operador", "PUNCT": "Delimitador", "COMMENT": "Comentario",
            "NEWLINE": "Salto de línea", "EOF": "Fin de archivo",
        }.get(self.kind, self.kind)


@dataclass(frozen=True)
class Diagnostic:
    phase: str
    message: str
    line: int
    column: int


@dataclass
class Symbol:
    name: str
    type_name: str
    value: str
    scope: str
    kind: str
    line: int


@dataclass
class AnalysisResult:
    tokens: list[Token]
    diagnostics: list[Diagnostic]
    symbols: list[Symbol]
    phases: dict[str, str]
    duration_ms: float
    ast: list[Node] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.diagnostics and all(v == "Correcto" for v in self.phases.values())

    def count(self, phase: str) -> int:
        return sum(d.phase == phase for d in self.diagnostics)


class Lexer:
    def __init__(self, source: str):
        self.source = source
        self.index = 0
        self.line = 1
        self.column = 1
        self.tokens: list[Token] = []
        self.errors: list[Diagnostic] = []

    def _peek(self, n: int = 0) -> str:
        pos = self.index + n
        return self.source[pos] if pos < len(self.source) else ""

    def _advance(self) -> str:
        ch = self._peek()
        self.index += 1
        if ch == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        return ch

    def _emit(self, kind: str, start: int, line: int, col: int) -> None:
        self.tokens.append(Token(kind, self.source[start:self.index], line, col, start))

    def tokenize(self) -> tuple[list[Token], list[Diagnostic]]:
        while self.index < len(self.source):
            start, line, col = self.index, self.line, self.column
            ch = self._peek()
            if ch in " \t\r\f":
                self._advance()
            elif ch == "\n":
                self._advance()
                self._emit("NEWLINE", start, line, col)
            elif ch == "/" and self._peek(1) == "/":
                self._advance(); self._advance()
                while self._peek() not in {"", "\n"}:
                    self._advance()
                self._emit("COMMENT", start, line, col)
            elif ch == "/" and self._peek(1) == "*":
                self._block_comment(start, line, col)
            elif ch == '"':
                self._string(start, line, col)
            elif ch == "'":
                self._character(start, line, col)
            elif ch.isdigit():
                self._number(start, line, col)
            elif ch.isalpha() or ch == "_":
                self._identifier(start, line, col)
            elif ch in DELIMITERS:
                self._advance()
                self._emit("PUNCT", start, line, col)
            else:
                op = next((op for op in OPERATORS if self.source.startswith(op, start)), None)
                if op:
                    for _ in op:
                        self._advance()
                    self._emit("OP", start, line, col)
                else:
                    self.errors.append(Diagnostic("Léxico", f"Carácter no reconocido: {ch!r}", line, col))
                    self._advance()
        self.tokens.append(Token("EOF", "", self.line, self.column, self.index))
        return self.tokens, self.errors

    def _block_comment(self, start: int, line: int, col: int) -> None:
        self._advance(); self._advance()
        depth = 1
        while self._peek() and depth:
            if self._peek() == "/" and self._peek(1) == "*":
                depth += 1
                self._advance(); self._advance()
            elif self._peek() == "*" and self._peek(1) == "/":
                depth -= 1
                self._advance(); self._advance()
            else:
                self._advance()
        if depth:
            self.errors.append(Diagnostic("Léxico", "Comentario de bloque sin cerrar.", line, col))
        self._emit("COMMENT", start, line, col)
        # Un comentario multilínea puede separar sentencias en Kotlin.
        line_now, col_now = line, col
        for pos, character in enumerate(self.source[start:self.index], start):
            if character == "\n":
                self.tokens.append(Token("NEWLINE", "\n", line_now, col_now, pos))
                line_now, col_now = line_now + 1, 1
            else:
                col_now += 1

    def _string(self, start: int, line: int, col: int) -> None:
        if self.source.startswith('"""', start):
            for _ in range(3): self._advance()
            while self._peek() and not self.source.startswith('"""', self.index):
                self._advance()
            if not self._peek():
                self.errors.append(Diagnostic("Léxico", "Cadena multilínea sin cerrar.", line, col))
            else:
                for _ in range(3): self._advance()
        else:
            self._advance()
            closed = False
            while self._peek() and self._peek() != "\n":
                if self._peek() == "\\":
                    self._advance()
                    if self._peek() not in {"", "\n"}:
                        self._advance()
                elif self._peek() == '"':
                    self._advance()
                    closed = True
                    break
                else:
                    self._advance()
            if not closed:
                self.errors.append(Diagnostic("Léxico", "Cadena de texto sin cerrar.", line, col))
        self._emit("STRING", start, line, col)

    def _character(self, start: int, line: int, col: int) -> None:
        self._advance()
        if self._peek() == "\\":
            self._advance()
            if self._peek() and self._peek() != "\n": self._advance()
        elif self._peek() and self._peek() not in {"'", "\n"}:
            self._advance()
        if self._peek() == "'":
            self._advance()
        else:
            self.errors.append(Diagnostic("Léxico", "Literal Char inválido (debe contener un carácter).", line, col))
            while self._peek() and self._peek() not in {"\n", "'"}:
                self._advance()
            if self._peek() == "'": self._advance()
        self._emit("CHAR", start, line, col)

    def _number(self, start: int, line: int, col: int) -> None:
        while self._peek().isdigit() or self._peek() == "_": self._advance()
        decimal = False
        if self._peek() == "." and self._peek(1).isdigit():
            decimal = True
            self._advance()
            while self._peek().isdigit() or self._peek() == "_": self._advance()
        if self._peek() in {"e", "E"}:
            decimal = True
            self._advance()
            if self._peek() in {"+", "-"}: self._advance()
            if not self._peek().isdigit():
                self.errors.append(Diagnostic("Léxico", "Exponente numérico incompleto.", line, col))
            while self._peek().isdigit() or self._peek() == "_": self._advance()
        suffix = self._peek()
        if suffix in {"f", "F", "l", "L"}:
            self._advance()
        if "__" in self.source[start:self.index] or self.source[start:self.index].endswith("_"):
            self.errors.append(Diagnostic("Léxico", "Uso inválido de guiones bajos en el número.", line, col))
        if suffix in {"f", "F"}:
            kind = "FLOAT"
        elif suffix in {"l", "L"}:
            kind = "LONG"
            if decimal:
                self.errors.append(Diagnostic("Léxico", "Un número decimal no puede usar el sufijo L.", line, col))
        else:
            kind = "DOUBLE" if decimal else "INT"
        self._emit(kind, start, line, col)

    def _identifier(self, start: int, line: int, col: int) -> None:
        while self._peek() and (self._peek().isalnum() or self._peek() == "_"):
            self._advance()
        word = self.source[start:self.index]
        kind = "TYPE" if word in TYPES else "KEYWORD" if word in KEYWORDS else "IDENT"
        self._emit(kind, start, line, col)


# ===== Árbol sintáctico (AST) =====

@dataclass
class Node:
    token: Token


@dataclass
class Literal(Node):
    value: Any
    type_name: str


@dataclass
class Name(Node):
    name: str


@dataclass
class Unary(Node):
    op: str
    right: Node


@dataclass
class Binary(Node):
    left: Node
    op: str
    right: Node


@dataclass
class Call(Node):
    callee: Node
    args: list[Node]


@dataclass
class Assign(Node):
    target: Node
    op: str
    value: Node


@dataclass
class IncDec(Node):
    operand: Node
    op: str
    prefix: bool


@dataclass
class Group(Node):
    inner: Node


@dataclass
class VarDecl(Node):
    name: str
    declared_type: str | None
    initializer: Node | None
    mutable: bool


@dataclass
class Param:
    token: Token
    name: str
    type_name: str


@dataclass
class FunDecl(Node):
    name: str
    params: list[Param]
    return_type: str
    body: Node
    expression_body: bool = False


@dataclass
class Block(Node):
    statements: list[Node]


@dataclass
class IfStmt(Node):
    condition: Node
    then_branch: Node
    else_branch: Node | None


@dataclass
class WhileStmt(Node):
    condition: Node
    body: Node


@dataclass
class ForStmt(Node):
    variable: Token
    iterable: Node
    body: Node


@dataclass
class ReturnStmt(Node):
    value: Node | None


@dataclass
class BreakStmt(Node):
    keyword: str


@dataclass
class ExprStmt(Node):
    expression: Node


@dataclass
class Directive(Node):
    name: str


class ParseFailure(Exception):
    pass


class Parser:
    BINDING = {
        "=": 1, "+=": 1, "-=": 1, "*=": 1, "/=": 1, "%=": 1,
        "||": 2, "&&": 3, "==": 4, "!=": 4, "===": 4, "!==": 4,
        "<": 5, ">": 5, "<=": 5, ">=": 5, "in": 5,
        "..": 6, "+": 7, "-": 7, "*": 8, "/": 8, "%": 8,
    }

    def __init__(self, tokens: list[Token]):
        self.tokens = [t for t in tokens if t.kind != "COMMENT"]
        self.index = 0
        self.errors: list[Diagnostic] = []
        self.parentheses = 0

    def _cur(self) -> Token:
        return self.tokens[min(self.index, len(self.tokens) - 1)]

    def _before(self) -> Token:
        return self.tokens[max(self.index - 1, 0)]

    def _advance(self) -> Token:
        token = self._cur()
        if token.kind != "EOF": self.index += 1
        return token

    def _at(self, *words: str) -> bool:
        return self._cur().lexeme in words

    def _kind(self, kind: str) -> bool:
        return self._cur().kind == kind

    def _consume(self, text: str, message: str | None = None) -> Token:
        if self._at(text): return self._advance()
        self._fail(self._cur(), message or f"Se esperaba '{text}'.")

    def _identifier(self, context: str) -> Token:
        if self._kind("IDENT"): return self._advance()
        self._fail(self._cur(), f"Se esperaba un identificador para {context}.")

    def _fail(self, tok: Token, message: str):
        self.errors.append(Diagnostic("Sintáctico", message, tok.line, tok.column))
        raise ParseFailure()

    def _skip_sep(self) -> None:
        while self._kind("NEWLINE") or self._at(";"):
            self._advance()

    def _soft_break(self) -> None:
        if self.parentheses:
            while self._kind("NEWLINE"): self._advance()

    def _end_simple(self) -> None:
        if self._cur().kind not in {"NEWLINE", "EOF"} and not self._at(";", "}"):
            self._fail(self._cur(), "Falta un salto de línea, ';' o '}' para terminar la sentencia.")

    def _synchronize(self, top_level: bool = False) -> None:
        if self._kind("EOF"): return
        if top_level and self._at("}"):
            self._advance()
            return
        start = self.index
        while not self._kind("EOF") and not self._kind("NEWLINE") and not self._at(";", "}"):
            self._advance()
        if self._kind("NEWLINE") or self._at(";"):
            self._advance()
        if self.index == start and not self._kind("EOF") and not self._at("}"):
            self._advance()

    def parse(self) -> tuple[list[Node], list[Diagnostic]]:
        nodes: list[Node] = []
        self._skip_sep()
        while not self._kind("EOF"):
            try:
                if self._at("fun"):
                    nodes.append(self._function())
                elif self._at("val", "var"):
                    nodes.append(self._var())
                elif self._at("package", "import"):
                    nodes.append(self._directive())
                else:
                    self._fail(self._cur(), "En el nivel global se espera 'fun', 'val', 'var', 'package' o 'import'.")
            except ParseFailure:
                self._synchronize(top_level=True)
            self._skip_sep()
        return nodes, self.errors

    def _directive(self) -> Directive:
        start = self._advance()
        name = self._identifier("la directiva").lexeme
        while self._at("."):
            self._advance()
            if self._at("*"):
                name += ".*"
                self._advance()
                break
            name += "." + self._identifier("la directiva").lexeme
        self._end_simple()
        return Directive(start, name)

    def _type(self) -> str:
        tok = self._cur()
        if tok.kind != "TYPE":
            self._fail(tok, "Se esperaba un tipo admitido (Int, Long, Double, Float, String, Boolean, Char, Unit).")
        self._advance()
        optional = "?" if self._at("?") else ""
        if optional: self._advance()
        return tok.lexeme + optional

    def _var(self) -> VarDecl:
        start = self._advance()
        name = self._identifier("la variable")
        declared = None
        if self._at(":"):
            self._advance()
            declared = self._type()
        initializer = None
        if self._at("="):
            self._advance()
            initializer = self._expr()
        if declared is None and initializer is None:
            self._fail(name, f"La variable '{name.lexeme}' necesita un tipo o valor inicial.")
        self._end_simple()
        return VarDecl(name, name.lexeme, declared, initializer, start.lexeme == "var")

    def _function(self) -> FunDecl:
        self._consume("fun")
        name = self._identifier("la función")
        self._consume("(")
        self.parentheses += 1
        params: list[Param] = []
        try:
            self._soft_break()
            if not self._at(")"):
                while True:
                    pname = self._identifier("el parámetro")
                    self._consume(":", "Se esperaba ':' después del parámetro.")
                    ptype = self._type()
                    params.append(Param(pname, pname.lexeme, ptype))
                    self._soft_break()
                    if not self._at(","): break
                    self._advance()
                    self._soft_break()
            self._consume(")")
        finally:
            self.parentheses -= 1
        return_type = "Unit"
        if self._at(":"):
            self._advance()
            return_type = self._type()
        self._skip_newline_only()
        if self._at("{"):
            body = self._block()
            return FunDecl(name, name.lexeme, params, return_type, body)
        if self._at("="):
            self._advance()
            body = self._expr()
            self._end_simple()
            return FunDecl(name, name.lexeme, params, return_type, body, expression_body=True)
        self._fail(self._cur(), "La función necesita un bloque '{ ... }' o un cuerpo '= expresión'.")

    def _skip_newline_only(self) -> None:
        while self._kind("NEWLINE"): self._advance()

    def _block(self) -> Block:
        start = self._consume("{")
        nodes: list[Node] = []
        self._skip_sep()
        while not self._at("}") and not self._kind("EOF"):
            try:
                nodes.append(self._statement())
            except ParseFailure:
                self._synchronize()
            self._skip_sep()
        self._consume("}", "Falta '}' para cerrar el bloque.")
        return Block(start, nodes)

    def _statement(self) -> Node:
        start = self._cur()
        if self._at("val", "var"): return self._var()
        if self._at("{"): return self._block()
        if self._at("if"): return self._if()
        if self._at("while"): return self._while()
        if self._at("for"): return self._for()
        if self._at("return"):
            self._advance()
            value = None if self._kind("NEWLINE") or self._at(";", "}") else self._expr()
            self._end_simple()
            return ReturnStmt(start, value)
        if self._at("break", "continue"):
            self._advance()
            self._end_simple()
            return BreakStmt(start, start.lexeme)
        if self._at("fun"):
            self._fail(start, "En esta versión las funciones se declaran en el nivel global.")
        if start.kind == "KEYWORD" and start.lexeme not in {"true", "false", "null"}:
            self._fail(start, f"La construcción '{start.lexeme}' aún no está soportada.")
        expression = self._expr()
        self._end_simple()
        return ExprStmt(start, expression)

    def _condition(self, construct: str) -> Node:
        self._consume("(", f"Se esperaba '(' después de '{construct}'.")
        self.parentheses += 1
        try:
            expr = self._expr()
            self._soft_break()
            self._consume(")", f"Se esperaba ')' en '{construct}'.")
        finally:
            self.parentheses -= 1
        return expr

    def _branch(self) -> Node:
        self._skip_newline_only()
        if self._at("{"): return self._block()
        return self._statement()

    def _if(self) -> IfStmt:
        start = self._advance()
        condition = self._condition("if")
        then_branch = self._branch()
        self._skip_newline_only()
        else_branch = self._branch() if self._at("else") and self._advance() else None
        return IfStmt(start, condition, then_branch, else_branch)

    def _while(self) -> WhileStmt:
        start = self._advance()
        condition = self._condition("while")
        return WhileStmt(start, condition, self._branch())

    def _for(self) -> ForStmt:
        start = self._advance()
        self._consume("(", "Se esperaba '(' después de 'for'.")
        self.parentheses += 1
        try:
            var = self._identifier("el iterador de for")
            self._consume("in", "Se esperaba 'in' en el for.")
            iterable = self._expr()
            self._soft_break()
            self._consume(")", "Se esperaba ')' al terminar el for.")
        finally:
            self.parentheses -= 1
        return ForStmt(start, var, iterable, self._branch())

    def _expr(self, min_bp: int = 0) -> Node:
        self._soft_break()
        token = self._advance()
        if token.kind in {"INT", "LONG", "DOUBLE", "FLOAT", "STRING", "CHAR"}:
            type_name = {"INT": "Int", "LONG": "Long", "DOUBLE": "Double", "FLOAT": "Float", "STRING": "String", "CHAR": "Char"}[token.kind]
            value: Any = token.lexeme
            if type_name in NUMERIC:
                try:
                    literal = token.lexeme.replace("_", "").rstrip("fFlL")
                    value = float(literal) if type_name in {"Double", "Float"} else int(literal)
                except ValueError:
                    value = UNSET
            elif type_name == "String":
                value = token.lexeme[3:-3] if token.lexeme.startswith('"""') else token.lexeme[1:-1]
            elif type_name == "Char":
                value = token.lexeme[1:-1]
            left: Node = Literal(token, value, type_name)
        elif token.lexeme in {"true", "false", "null"}:
            left = Literal(token, token.lexeme == "true" if token.lexeme != "null" else None, "Boolean" if token.lexeme != "null" else "Nothing?")
        elif token.kind == "IDENT":
            left = Name(token, token.lexeme)
        elif token.lexeme == "(":
            self.parentheses += 1
            try:
                inner = self._expr()
                self._soft_break()
                self._consume(")", "Se esperaba ')' para cerrar la expresión.")
            finally:
                self.parentheses -= 1
            left = Group(token, inner)
        elif token.lexeme in {"-", "+", "!", "++", "--"}:
            right = self._expr(9)
            left = IncDec(token, right, token.lexeme, True) if token.lexeme in {"++", "--"} else Unary(token, token.lexeme, right)
        else:
            self._fail(token, f"Se esperaba una expresión válida; se recibió '{token.lexeme or 'fin de archivo'}'.")
        while True:
            self._soft_break()
            current = self._cur()
            if current.lexeme == "(" and 10 >= min_bp:
                self._advance()
                self.parentheses += 1
                args: list[Node] = []
                try:
                    self._soft_break()
                    if not self._at(")"):
                        while True:
                            args.append(self._expr(2))
                            self._soft_break()
                            if not self._at(","): break
                            self._advance()
                            self._soft_break()
                    self._consume(")", "Falta ')' al terminar los argumentos.")
                finally:
                    self.parentheses -= 1
                left = Call(current, left, args)
                continue
            if current.lexeme in {"++", "--"} and 10 >= min_bp:
                self._advance()
                left = IncDec(current, left, current.lexeme, False)
                continue
            bp = self.BINDING.get(current.lexeme, -1)
            if bp < min_bp: break
            self._advance()
            right = self._expr(bp if current.lexeme in ASSIGN_OPS else bp + 1)
            if current.lexeme in ASSIGN_OPS:
                left = Assign(current, left, current.lexeme, right)
            else:
                left = Binary(current, left, current.lexeme, right)
        return left


@dataclass
class Entry:
    name: str
    type_name: str
    mutable: bool
    initialized: bool
    kind: str
    token: Token
    scope: str
    value: Any = UNSET
    params: list[str] = field(default_factory=list)


class Scope:
    def __init__(self, name: str, parent: Scope | None = None):
        self.name = name
        self.parent = parent
        self.table: dict[str, Entry] = {}

    def resolve(self, name: str) -> Entry | None:
        if name in self.table: return self.table[name]
        return self.parent.resolve(name) if self.parent else None


class Semantic:
    def __init__(self):
        self.errors: list[Diagnostic] = []
        self.global_scope = Scope("global")
        self.scope = self.global_scope
        self.entries: list[Entry] = []
        self.current_function: Entry | None = None
        self.loop_level = 0
        self.block_counter = 0

    def _error(self, token: Token, msg: str) -> None:
        self.errors.append(Diagnostic("Semántico", msg, token.line, token.column))

    def _declare(self, entry: Entry) -> None:
        if entry.name in self.scope.table:
            self._error(entry.token, f"'{entry.name}' ya fue declarado en el ámbito '{self.scope.name}'.")
            return
        self.scope.table[entry.name] = entry
        self.entries.append(entry)

    def _nest(self, name: str):
        self.scope = Scope(name, self.scope)

    def _leave(self):
        assert self.scope.parent is not None
        self.scope = self.scope.parent

    @staticmethod
    def _nullable(typ: str) -> bool:
        return typ.endswith("?")

    @staticmethod
    def _core(typ: str) -> str:
        return typ.removesuffix("?")

    def _compatible(self, expected: str, got: str) -> bool:
        if "Error" in {expected, got}: return True
        if got == "Nothing?": return self._nullable(expected)
        if expected == got: return True
        return self._nullable(expected) and self._core(expected) == got

    def _type_error(self, token: Token, expected: str, got: str) -> None:
        if not self._compatible(expected, got):
            self._error(token, f"Tipos incompatibles: se esperaba {expected}, se obtuvo {got}.")

    def analyze(self, nodes: list[Node]) -> tuple[list[Symbol], list[Diagnostic]]:
        for node in nodes:
            if isinstance(node, FunDecl):
                entry = Entry(node.name, node.return_type, False, True, "función", node.token,
                              "global", UNSET, [p.type_name for p in node.params])
                self._declare(entry)
        for node in nodes:
            if isinstance(node, FunDecl):
                self._function(node)
            elif isinstance(node, VarDecl):
                self._var(node)
        symbols = [Symbol(e.name, e.type_name, self._format(e.value), e.scope, e.kind, e.token.line)
                   for e in sorted(self.entries, key=lambda x: (x.token.line, x.token.column))]
        return symbols, self.errors

    def _function(self, node: FunDecl) -> None:
        entry = self.global_scope.table.get(node.name)
        if not entry or entry.token is not node.token: return
        self.current_function = entry
        self._nest(f"{node.name}()")
        for p in node.params:
            self._declare(Entry(p.name, p.type_name, False, True, "parámetro", p.token,
                                self.scope.name))
        if node.expression_body:
            got, _ = self._eval(node.body)
            if node.return_type != "Unit":
                self._type_error(node.token, node.return_type, got)
            # Para cuerpo de expresión sin anotación explícita, inferir tipo.
            elif got != "Error" and got != "Unit":
                entry.type_name = got
        else:
            self._block(node.body, create_scope=False)
            if node.return_type != "Unit" and not self._guarantees_return(node.body):
                self._error(node.token, f"La función '{node.name}' debe retornar {node.return_type} en todas las rutas.")
        self._leave()
        self.current_function = None

    @staticmethod
    def _guarantees_return(node: Node) -> bool:
        if isinstance(node, ReturnStmt):
            return True
        if isinstance(node, Block):
            return any(Semantic._guarantees_return(stmt) for stmt in node.statements)
        if isinstance(node, IfStmt) and node.else_branch:
            return (Semantic._guarantees_return(node.then_branch)
                    and Semantic._guarantees_return(node.else_branch))
        return False

    def _snapshot(self) -> list[tuple[Entry, bool, Any]]:
        """Estado de variables visibles antes de entrar a una rama."""
        out = []
        scope = self.scope
        while scope is not None:
            out.extend((e, e.initialized, e.value) for e in scope.table.values()
                       if e.kind in {"variable", "parámetro"})
            scope = scope.parent
        return out

    @staticmethod
    def _restore(snapshot: list[tuple[Entry, bool, Any]]) -> None:
        for entry, initialized, value in snapshot:
            entry.initialized = initialized
            entry.value = value

    @staticmethod
    def _changed(before: list[tuple[Entry, bool, Any]]) -> list[bool]:
        return [(e.initialized != init or e.value != value)
                for e, init, value in before]

    def _block(self, node: Block, create_scope: bool = True) -> None:
        if create_scope:
            self.block_counter += 1
            self._nest(f"{self.scope.name}/bloque{self.block_counter}")
        for stmt in node.statements:
            self._statement(stmt)
        if create_scope: self._leave()

    def _statement(self, node: Node) -> None:
        if isinstance(node, VarDecl): self._var(node)
        elif isinstance(node, Block): self._block(node)
        elif isinstance(node, ExprStmt): self._eval(node.expression)
        elif isinstance(node, IfStmt):
            typ, _ = self._eval(node.condition)
            self._type_error(node.condition.token, "Boolean", typ)
            before = self._snapshot()
            self._branch(node.then_branch)
            then_state = [(e.initialized, e.value) for e, _, _ in before]
            self._restore(before)
            if node.else_branch: self._branch(node.else_branch)
            else_state = [(e.initialized, e.value) for e, _, _ in before]
            for (entry, _, _), (init_then, val_then), (init_else, val_else) in zip(
                    before, then_state, else_state):
                entry.initialized = init_then and init_else
                entry.value = val_then if init_then and init_else and val_then == val_else else UNSET
        elif isinstance(node, WhileStmt):
            typ, _ = self._eval(node.condition)
            self._type_error(node.condition.token, "Boolean", typ)
            before = self._snapshot()
            self.loop_level += 1
            self._branch(node.body)
            self.loop_level -= 1
            changed = self._changed(before)
            self._restore(before)
            for (entry, _, _), modified in zip(before, changed):
                if modified: entry.value = UNSET
        elif isinstance(node, ForStmt):
            typ, _ = self._eval(node.iterable)
            if typ not in {"IntRange", "LongRange", "Error"}:
                self._error(node.iterable.token, "Este analizador acepta ciclos 'for' sobre rangos numéricos (ej. 1..5).")
            before = self._snapshot()
            self._nest(f"{self.scope.name}/for@{node.token.line}")
            self._declare(Entry(node.variable.lexeme, "Long" if typ == "LongRange" else "Int", False,
                                True, "iterador", node.variable, self.scope.name))
            self.loop_level += 1
            self._branch(node.body)
            self.loop_level -= 1
            self._leave()
            changed = self._changed(before)
            self._restore(before)
            for (entry, _, _), modified in zip(before, changed):
                if modified: entry.value = UNSET
        elif isinstance(node, ReturnStmt):
            got, _ = self._eval(node.value) if node.value else ("Unit", UNSET)
            if not self.current_function:
                self._error(node.token, "'return' solo puede usarse en una función.")
            else:
                self._type_error(node.token, self.current_function.type_name, got)
        elif isinstance(node, BreakStmt):
            if self.loop_level == 0:
                self._error(node.token, f"'{node.keyword}' solo se permite dentro de ciclos.")

    def _branch(self, node: Node) -> None:
        if isinstance(node, Block): self._block(node)
        else:
            self.block_counter += 1
            self._nest(f"{self.scope.name}/rama{self.block_counter}")
            self._statement(node)
            self._leave()

    def _var(self, node: VarDecl) -> None:
        typ = node.declared_type
        value = UNSET
        if node.initializer:
            got, value = self._eval(node.initializer)
            if typ is None: typ = got
            else: self._type_error(node.token, typ, got)
        if typ is None: typ = "Error"
        if typ == "Unit": self._error(node.token, "Una variable no puede tener tipo Unit.")
        if typ == "Nothing?" and node.declared_type is None:
            # Kotlin infiere Nothing? para null, pero no es útil para asignaciones posteriores.
            pass
        self._declare(Entry(node.name, typ, node.mutable, node.initializer is not None,
                            "variable", node.token, self.scope.name, value))

    @staticmethod
    def _format(value: Any) -> str:
        if value is UNSET: return "—"
        if value is None: return "null"
        if value is True: return "true"
        if value is False: return "false"
        if isinstance(value, str):
            return repr(value)[:38]
        if isinstance(value, tuple) and len(value) == 2:
            return f"{value[0]}..{value[1]}"
        return str(value)[:38]

    def _eval(self, node: Node) -> tuple[str, Any]:
        if isinstance(node, Literal):
            if node.type_name == "String":
                for match in re.finditer(r"(?<!\\)\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))", node.value):
                    name = match.group(1) or match.group(2)
                    ref = self.scope.resolve(name)
                    if not ref:
                        self._error(node.token, f"La variable '${name}' de la cadena no está declarada.")
                    elif not ref.initialized:
                        self._error(node.token, f"La variable '{name}' de la cadena no fue inicializada.")
            return node.type_name, node.value
        if isinstance(node, Group): return self._eval(node.inner)
        if isinstance(node, Name):
            entry = self.scope.resolve(node.name)
            if not entry:
                if node.name in BUILTINS: return "BuiltIn", UNSET
                self._error(node.token, f"Identificador '{node.name}' no declarado.")
                return "Error", UNSET
            if entry.kind == "función": return "Function", UNSET
            if not entry.initialized:
                self._error(node.token, f"La variable '{node.name}' se usa antes de inicializarse.")
            return entry.type_name, entry.value
        if isinstance(node, Unary):
            got, val = self._eval(node.right)
            if node.op == "!":
                self._type_error(node.token, "Boolean", got)
                return "Boolean", not val if val is not UNSET and isinstance(val, bool) else UNSET
            if got not in NUMERIC and got != "Error":
                self._error(node.token, f"El operador '{node.op}' requiere un número, recibió {got}.")
                return "Error", UNSET
            return got, (-val if node.op == "-" else val) if val is not UNSET else UNSET
        if isinstance(node, Binary): return self._binary(node)
        if isinstance(node, Call): return self._call(node)
        if isinstance(node, Assign): return self._assign(node)
        if isinstance(node, IncDec):
            if not isinstance(node.operand, Name):
                self._error(node.token, f"El operador '{node.op}' necesita una variable.")
                return "Error", UNSET
            entry = self.scope.resolve(node.operand.name)
            if not entry:
                self._error(node.token, f"Identificador '{node.operand.name}' no declarado.")
                return "Error", UNSET
            if not entry.mutable:
                self._error(node.token, f"No se puede modificar '{entry.name}': fue declarada con val.")
            if not entry.initialized:
                self._error(node.token, f"La variable '{entry.name}' se usa antes de inicializarse.")
            if entry.type_name not in NUMERIC:
                self._error(node.token, f"El operador '{node.op}' requiere una variable numérica.")
            entry.value = UNSET
            return entry.type_name, UNSET
        return "Error", UNSET

    def _binary(self, node: Binary) -> tuple[str, Any]:
        lt, lv = self._eval(node.left)
        rt, rv = self._eval(node.right)
        op = node.op
        if "Error" in {lt, rt}: return "Error", UNSET
        if op in {"&&", "||"}:
            self._type_error(node.token, "Boolean", lt)
            self._type_error(node.token, "Boolean", rt)
            if isinstance(lv, bool) and isinstance(rv, bool):
                return "Boolean", (lv and rv) if op == "&&" else (lv or rv)
            return "Boolean", UNSET
        if op in {"==", "!=", "===", "!=="}:
            if op in {"===", "!=="} and lt in NUMERIC | {"Boolean", "Char"}:
                self._error(node.token, "Usa '==' o '!=' para comparar valores básicos en Kotlin.")
            if lv is not UNSET and rv is not UNSET:
                result = lv == rv
                return "Boolean", result if op in {"==", "==="} else not result
            return "Boolean", UNSET
        if op == "in":
            if rt not in {"IntRange", "LongRange"}:
                self._error(node.token, "El operador 'in' requiere un rango admitido (ej. 1..5).")
            elif lt not in {"Int", "Long"}:
                self._error(node.token, "Se esperaba un valor entero antes de 'in'.")
            if lv is not UNSET and isinstance(rv, tuple):
                return "Boolean", rv[0] <= lv <= rv[1]
            return "Boolean", UNSET
        if op == "..":
            if lt not in INTEGER or rt not in INTEGER:
                self._error(node.token, "El rango '..' necesita dos valores enteros.")
                return "Error", UNSET
            name = "LongRange" if "Long" in {lt, rt} else "IntRange"
            return name, (lv, rv) if lv is not UNSET and rv is not UNSET else UNSET
        if op in {"<", "<=", ">", ">="}:
            if lt not in NUMERIC or rt not in NUMERIC:
                self._error(node.token, f"La comparación '{op}' requiere operandos numéricos.")
                return "Error", UNSET
            if lv is not UNSET and rv is not UNSET:
                result = {"<": lambda: lv < rv, "<=": lambda: lv <= rv,
                          ">": lambda: lv > rv, ">=": lambda: lv >= rv}[op]()
                return "Boolean", result
            return "Boolean", UNSET
        if op == "+" and (lt == "String" or rt == "String"):
            return "String", str(lv) + str(rv) if lv is not UNSET and rv is not UNSET else UNSET
        if lt not in NUMERIC or rt not in NUMERIC:
            self._error(node.token, f"El operador '{op}' necesita números, recibió {lt} y {rt}.")
            return "Error", UNSET
        if op == "%" and (lt not in INTEGER or rt not in INTEGER):
            # Kotlin sí admite resto en Float y Double, así que no prohibir.
            pass
        result_type = "Double" if "Double" in {lt, rt} else "Float" if "Float" in {lt, rt} else "Long" if "Long" in {lt, rt} else "Int"
        if lv is UNSET or rv is UNSET: return result_type, UNSET
        if op in {"/", "%"} and rv == 0:
            self._error(node.token, "División por cero detectada en una expresión constante.")
            return result_type, UNSET
        try:
            operations = {"+": lambda: lv + rv, "-": lambda: lv - rv, "*": lambda: lv * rv,
                          "/": lambda: (int(lv / rv) if result_type in INTEGER else lv / rv),
                          "%": lambda: lv % rv}
            result = operations[op]()
            return result_type, result
        except (ValueError, OverflowError, ZeroDivisionError, KeyError, TypeError):
            return result_type, UNSET

    def _call(self, node: Call) -> tuple[str, Any]:
        args = [self._eval(arg) for arg in node.args]
        if not isinstance(node.callee, Name):
            self._error(node.token, "Solo se soportan llamadas directas a funciones, ej. suma(2, 3).")
            return "Error", UNSET
        name = node.callee.name
        entry = self.scope.resolve(name)
        if entry is None and name in {"print", "println"}:
            if len(args) > 1:
                self._error(node.token, f"'{name}' acepta 0 o 1 argumento en este analizador.")
            return "Unit", UNSET
        if entry is None and name == "readLine":
            if args:
                self._error(node.token, "'readLine' no recibe argumentos.")
            return "String?", UNSET
        if not entry:
            self._error(node.callee.token, f"Función '{name}' no declarada.")
            return "Error", UNSET
        if entry.kind != "función":
            self._error(node.callee.token, f"'{name}' no es una función.")
            return "Error", UNSET
        if len(args) != len(entry.params):
            self._error(node.token, f"'{name}' espera {len(entry.params)} argumento(s), recibió {len(args)}.")
        for i, ((got, _), expected) in enumerate(zip(args, entry.params), 1):
            if not self._compatible(expected, got):
                self._error(node.args[i - 1].token,
                            f"Argumento {i} de '{name}': se esperaba {expected}, se obtuvo {got}.")
        return entry.type_name, UNSET

    def _assign(self, node: Assign) -> tuple[str, Any]:
        typ, val = self._eval(node.value)
        if not isinstance(node.target, Name):
            self._error(node.token, "La asignación necesita una variable como destino.")
            return "Error", UNSET
        target = self.scope.resolve(node.target.name)
        if not target:
            self._error(node.target.token, f"Identificador '{node.target.name}' no declarado.")
            return "Error", UNSET
        if target.kind != "variable" and target.kind != "parámetro":
            self._error(node.token, "No puedes asignar un valor a una función.")
            return "Error", UNSET
        if not target.mutable and target.initialized:
            self._error(node.token, f"No se puede reasignar '{target.name}': fue declarada con val.")
        if node.op != "=":
            if not target.initialized:
                self._error(node.token, f"'{target.name}' debe inicializarse antes de '{node.op}'.")
            if node.op == "+=" and target.type_name == "String":
                typ = "String"
                val = UNSET
            elif target.type_name not in NUMERIC or typ not in NUMERIC:
                self._error(node.token, f"El operador '{node.op}' necesita valores numéricos.")
        self._type_error(node.token, target.type_name, typ)
        if target.mutable or not target.initialized:
            target.initialized = True
            target.value = val if node.op == "=" else UNSET
        return "Unit", UNSET


def analyze_kotlin(source: str) -> AnalysisResult:
    started = time.perf_counter()
    tokens, lexical_errors = Lexer(source).tokenize()
    phases = {"Léxico": "Correcto" if not lexical_errors else "Con errores",
              "Sintáctico": "Omitido", "Semántico": "Omitido"}
    diagnostics: list[Diagnostic] = list(lexical_errors)
    symbols: list[Symbol] = []
    ast: list[Node] = []
    if not lexical_errors:
        ast, syntax_errors = Parser(tokens).parse()
        diagnostics.extend(syntax_errors)
        phases["Sintáctico"] = "Con errores" if syntax_errors else "Correcto"
        if not syntax_errors:
            symbols, semantic_errors = Semantic().analyze(ast)
            diagnostics.extend(semantic_errors)
            phases["Semántico"] = "Con errores" if semantic_errors else "Correcto"
    duration = (time.perf_counter() - started) * 1000
    return AnalysisResult(tokens, diagnostics, symbols, phases, duration, ast)
