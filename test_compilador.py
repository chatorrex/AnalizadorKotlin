"""Pruebas del IR y del backend. Las de JVM se omiten si faltan herramientas."""
import tempfile
import unittest
from pathlib import Path
from analizador import analyze_kotlin
from traduccion import translate_kotlin, ast_text
from compilador import compile_kotlin, run_jar, tool

HERE = Path(__file__).parent

class TranslationTests(unittest.TestCase):
    def test_ast(self):
        result = analyze_kotlin('fun main() { val x = 1 + 2 }')
        self.assertTrue(result.ok)
        text = ast_text(result.ast)
        for item in ('FunDecl', 'VarDecl', 'Binary', 'Literal'):
            self.assertIn(item, text)

    def test_ir_completo(self):
        ir = translate_kotlin((HERE / 'ejemplos/correcto.kt').read_text())
        for item in ('func main:', 'func sumar:', 'call sumar, 2', 'ifFalse', 'goto', 'iterator', 'hasNext', 'template', 'endfunc main'):
            self.assertIn(item, ir)

    def test_ir_bloqueado(self):
        for file in ('error_lexico.kt', 'error_sintactico.kt', 'error_semantico.kt'):
            with self.subTest(file=file), self.assertRaises(ValueError):
                translate_kotlin((HERE / 'ejemplos' / file).read_text())

    def test_cortocircuito(self):
        ir = translate_kotlin('fun prueba(): Boolean = true\nfun main() { val x = false && prueba() }')
        self.assertLess(ir.index('ifFalse'), ir.index('call prueba, 0'))

    def test_ambitos(self):
        ir = translate_kotlin('fun main() {\n val x=1\n if(true){ val x=2\n println(x) }\n println(x)\n}')
        self.assertIn('x#1', ir)
        self.assertIn('x#2', ir)

    def test_compilacion_bloqueada(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'test.jar'
            result = compile_kotlin('fun main() { val x = @ }', dest)
            self.assertFalse(result.ok)
            self.assertFalse(dest.exists())

@unittest.skipUnless(tool('kotlinc', 'KOTLINC') and tool('java'), 'Se requieren kotlinc y java')
class JVMTests(unittest.TestCase):
    def test_compila_y_ejecuta_ejemplo(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = compile_kotlin((HERE / 'ejemplos/correcto.kt').read_text(), Path(tmp) / 'test.jar')
            self.assertTrue(result.ok, result.output)
            self.assertTrue(result.runnable)
            run = run_jar(result.jar)
            self.assertTrue(run.ok, run.output)
            self.assertIn('Resultado: 30\nSuma con función: 30\nMayor que 20\n0\n1\n2\n1\n2\n3', run.output)

    def test_error_real_no_sobrescribe(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'test.jar'
            dest.write_bytes(b'previous')
            source = 'import inexistente.noexiste\nfun main() { println(1) }'
            self.assertTrue(analyze_kotlin(source).ok)
            r = compile_kotlin(source, dest)
            self.assertFalse(r.ok)
            self.assertEqual(dest.read_bytes(), b'previous')

if __name__ == '__main__': unittest.main()
