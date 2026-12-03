// Ejemplo válido para el subconjunto Kotlin soportado
fun sumar(a: Int, b: Int): Int {
    return a + b
}

fun main() {
    val a: Int = 10
    val b = 20
    val total = a + b

    println("Resultado: $total")
    println("Suma con función: " + sumar(a, b))

    if (total > 20) {
        println("Mayor que 20")
    } else {
        println("No es mayor que 20")
    }

    var contador = 0
    while (contador < 3) {
        println(contador)
        contador++
    }

    for (i in 1..3) {
        println(i)
    }
}
