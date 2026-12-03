"""Pruebas sin interfaz: python -m unittest -v test_analizador.py"""

import unittest

from analizador import analyze_kotlin


class KotlinAnalyzerTests(unittest.TestCase):
    def test_programa_completo(self):
        code = '''fun sumar(a: Int, b: Int): Int {
    return a + b
}
fun main() {
    val a = 10
    val b = 20
    val resultado: Int = a + b
    println("Total: $resultado")
    if (resultado > 20) {
        println(sumar(a, b))
    } else {
        println(0)
    }
    for (i in 1..3) {
        println(i)
    }
}
'''
        r = analyze_kotlin(code)
        self.assertTrue(r.ok, r.diagnostics)
        self.assertEqual("30", next(s.value for s in r.symbols if s.name == "resultado"))
        self.assertIn("función", [s.kind for s in r.symbols])
        self.assertGreater(len(r.tokens), 20)

    def test_detectar_error_lexico(self):
        r = analyze_kotlin("fun main() { val x = @ }")
        self.assertEqual(1, r.count("Léxico"))
        self.assertEqual("Omitido", r.phases["Sintáctico"])

    def test_detectar_error_sintactico(self):
        r = analyze_kotlin("fun main() { val n = (10 + ) }")
        self.assertEqual(1, r.count("Sintáctico"))
        self.assertEqual("Omitido", r.phases["Semántico"])

    def test_llave_de_cierre_sobrante_no_bloquea(self):
        r = analyze_kotlin("}")
        self.assertTrue(r.count("Sintáctico") > 0)

    def test_llave_de_cierre_faltante(self):
        r = analyze_kotlin("fun main() { val a = 2")
        self.assertTrue(any("Falta '}'" in d.message for d in r.diagnostics))

    def test_detectar_error_semantico(self):
        r = analyze_kotlin('fun main() { val n: Int = "hola" }')
        self.assertTrue(any("Tipos incompatibles" in d.message for d in r.diagnostics))
        self.assertEqual("Correcto", r.phases["Sintáctico"])

    def test_variable_no_declarada(self):
        r = analyze_kotlin("fun main() { println(nuncaDeclarada) }")
        self.assertTrue(any("no declarado" in d.message for d in r.diagnostics))

    def test_val_no_se_puede_reasignar(self):
        r = analyze_kotlin("fun main() {\n val a = 10\n a = 11\n}")
        self.assertTrue(any("val" in d.message for d in r.diagnostics))

    def test_var_si_puede_reasignar(self):
        r = analyze_kotlin("fun main() {\n var a: Int = 10\n a = 11\n}")
        self.assertTrue(r.ok, r.diagnostics)

    def test_condicion_debe_ser_boolean(self):
        r = analyze_kotlin("fun main() { if (10) { println(1) } }")
        self.assertTrue(any("Boolean" in d.message for d in r.diagnostics))

    def test_funcion_cantidad_de_argumentos(self):
        r = analyze_kotlin("fun suma(a: Int, b: Int): Int { return a+b }\nfun main(){ suma(2) }")
        self.assertTrue(any("2 argumento(s)" in d.message for d in r.diagnostics))

    def test_funcion_debe_retornar(self):
        r = analyze_kotlin("fun suma(a: Int): Int { println(a) }")
        self.assertTrue(any("todas las rutas" in d.message for d in r.diagnostics))

    def test_retorno_en_ambas_ramas(self):
        r = analyze_kotlin("fun prueba(a:Int):Int { if(a>0){return 1} else {return 2} }")
        self.assertTrue(r.ok, r.diagnostics)

    def test_scope(self):
        r = analyze_kotlin("fun main() { if (true) { val x = 3 }\n println(x) }")
        self.assertTrue(any("no declarado" in d.message for d in r.diagnostics))

    def test_variable_sin_inicializar(self):
        r = analyze_kotlin("fun main() {\n var x: Int\n println(x)\n}")
        self.assertTrue(any("antes de inicializarse" in d.message for d in r.diagnostics))

    def test_asignacion_condicional_no_es_segura(self):
        r = analyze_kotlin("fun main() {\n var x: Int\n if (true) { x = 5 }\n println(x)\n}")
        self.assertTrue(any("antes de inicializarse" in d.message for d in r.diagnostics))

    def test_numeros_y_operaciones(self):
        r = analyze_kotlin('fun main() {\n val a = 1 + 2 * 3\n val b: Double = 2.0 + 3\n val c = true && false\n}')
        self.assertTrue(r.ok, r.diagnostics)
        self.assertEqual("7", next(s.value for s in r.symbols if s.name == "a"))

    def test_comentarios_anidados_multilinea(self):
        r = analyze_kotlin('fun main(){\n val x=2/* abc\n /*def*/ ghi */val y=3\n}')
        self.assertTrue(r.ok, r.diagnostics)

    def test_literal_cadena_sin_cerrar(self):
        r = analyze_kotlin('fun main(){ println("sin cerrar) }')
        self.assertTrue(r.count("Léxico") > 0)

    def test_tipos_nullable(self):
        r = analyze_kotlin('fun main() { val x: String? = null }')
        self.assertTrue(r.ok, r.diagnostics)

    def test_interpolacion_nombre_inexistente(self):
        r = analyze_kotlin('fun main() { println("Hola $usuario") }')
        self.assertTrue(any("'$usuario'" in d.message for d in r.diagnostics))


if __name__ == "__main__":
    unittest.main()
