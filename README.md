# Analizador de Kotlin — Lenguajes y Autómatas II

Aplicación de escritorio hecha en **Python** y **CustomTkinter**, basada en una interfaz oscura, para demostrar las etapas de **análisis léxico, sintáctico, semántico, generación de código intermedio, compilación y ejecución**.

> **Alcance:** es un analizador **educativo para un subconjunto de Kotlin**, no implementa la gramática y semántica completas del lenguaje ni sustituye a `kotlinc`. La traducción genera una representación intermedia (IR) didáctica, no ejecutable. La compilación real utiliza el código Kotlin original y `kotlinc`, no el IR generado por la aplicación; el compilador oficial produce su propia representación intermedia y bytecode JVM.

## Requisitos

- Python 3.10 o posterior (recomendado 3.11 o 3.12).
- CustomTkinter instalado mediante `pip`.
- En Ubuntu/Debian puede ser necesario instalar Tkinter: `sudo apt install python3-tk`.
- Para compilar y ejecutar: JDK compatible (por ejemplo, OpenJDK 17) y compilador Kotlin/JVM (`kotlinc`) en PATH. También se puede indicar la ruta del compilador mediante la variable de entorno `KOTLINC`. Las fases de análisis y traducción funcionan sin Java ni Kotlin.

## Instalación en Ubuntu

Dentro de esta carpeta, en una terminal:

```bash
sudo apt update
sudo apt install python3-tk python3-venv openjdk-17-jdk
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python interfaz.py
```

Instala también el compilador Kotlin/JVM si aún no lo tienes (por ejemplo, usando SDKMAN si ya está configurado: `sdk install kotlin`, o el paquete de tu distribución si está disponible). Comprueba las herramientas:

```bash
java -version
kotlinc -version
```

Si falta `kotlinc`, el analizador sigue funcionando pero el botón Compilar informa del requisito. No se descargan dependencias automáticamente. En Windows, instala Java y Kotlin y añade sus directorios `bin` al PATH antes de iniciar Python.

En Windows:

```powershell
py -m pip install -r requirements.txt
py interfaz.py
```

## ¿Qué hace la aplicación?

1. **Cargar:** abre archivos `.kt` o `.kts` como texto (el análisis implementado está enfocado a archivos `.kt`).
2. **Analizar:** ejecuta primero el análisis léxico, después el sintáctico y finalmente el semántico, siempre que las etapas anteriores no tengan errores. No se muestran éxitos inventados de etapas omitidas.
3. **Traducir:** ejecuta el análisis y, si es correcto, genera IR de tres direcciones a partir del AST; aparece en la pestaña IR y puede exportarse a `.ir`.
4. **Compilar:** valida y genera el IR, solicita el destino `.jar` y llama a `kotlinc` con `-include-runtime`. Los diagnósticos reales se muestran en Consola.
5. **Ejecutar:** se habilita si la compilación produjo un JAR con un punto de entrada `main`. Ejecuta `java -jar`, muestra stdout/stderr y el código de salida. La entrada opcional se envía como una línea a stdin, no es interactiva.
6. **Guardar / Nuevo:** permite editar y guardar código Kotlin, con aviso de cambios sin guardar.
7. **Explorador:** muestra los tokens con posición y categoría, tabla de símbolos (nombre, tipo, valor estático cuando se conoce y ámbito), errores con línea/columna el AST, el IR, la consola de ejecución y un registro del proceso.
8. **Editor:** números de línea, resaltado básico de sintaxis y acceso al error haciendo clic en «Ir».

Atajos: `Ctrl+O` para abrir, `Ctrl+S` para guardar, `Ctrl+N` para nuevo y `Ctrl+Enter` para analizar.

## Subconjunto de Kotlin implementado

- Léxico: identificadores, palabras reservadas, comentarios `//` y `/* ... */` (incluidos anidados), literales numéricos, booleanos, cadenas, caracteres, operadores y delimitadores.
- Sintaxis: `fun`, `val`, `var`, tipos básicos, declaración de parámetros, asignaciones, bloques, `if`/`else`, `while`, `for (i in 1..5)`, `return`, `break`, `continue`, llamadas directas a funciones y operaciones aritméticas, relacionales y lógicas.
- Semántica: declaración/uso de variables, ámbitos, duplicados dentro de un mismo ámbito, mutabilidad `val`/`var`, tipos compatibles, condiciones booleanas, número/tipo de argumentos, tipos de retorno, inicialización básica y errores como división constante por cero.
- Tipos básicos: `Int`, `Long`, `Float`, `Double`, `String`, `Char`, `Boolean`, `Unit` y sus anotaciones nullable (`String?`, etc.).
- Funciones integradas reconocidas: `print`, `println` y `readLine` (esta última retorna `String?`).
- Cadenas: se comprueba el uso de variables simples con `$nombre` o `${nombre}`; las expresiones complejas dentro de plantillas aún no reciben análisis semántico completo.

**No están soportados aún:** clases, objetos, `when`, interfaces, genéricos, arreglos, inferencia completa de Kotlin, sobrecarga de funciones, corrutinas, imports resueltos, extensiones, llamadas a métodos como `.toInt()`, smart casts y control de flujo exhaustivo en todos los casos. Una construcción no admitida normalmente se informa como error sintáctico; **un análisis sin errores solo confirma el subconjunto soportado**.

Los valores visibles en la tabla de símbolos son **cálculos estáticos simples**, cuando es seguro conocerlos (ejemplo: `val total = 10 + 20` → 30). No son resultados de ejecutar el programa.

## Representación intermedia (IR)

Ejemplo de `val total = 10 + 20`:

```text
%t1 = 10 + 20
decl val total#1: inferido
total#1 = %t1
```

`%tN` son temporales, `nombre#N` distingue símbolos de ámbitos diferentes y `LN` son etiquetas. Se usan instrucciones abstractas `param`, `call`, `return`, `goto`, `ifFalse`, `ifTrue`, `iterator`, `hasNext`, `next` y `template`. No se optimiza ni se interpreta el IR; las plantillas de cadenas se conservan como operaciones simbólicas. El AST incluye las ubicaciones de los nodos. El IR sirve para exponer la traducción de construcciones sintácticas, no es ensamblador, Java ni bytecode ejecutable.

## Compilación y ejecución

El backend ejecuta el equivalente a:

```bash
kotlinc programa.kt -include-runtime -d programa.jar
java -jar programa.jar
```

Se utiliza el texto actual del editor, aunque todavía no se haya guardado. El JAR se publica solo si el compilador tiene éxito. Si se edita el código, se invalidan los resultados anteriores y se deshabilita Ejecutar hasta recompilar. El compilador oficial puede detectar errores adicionales al análisis educativo. El análisis y la traducción se bloquean cuando las fases previas contienen errores. La compilación y ejecución se realizan en un hilo separado para no bloquear la ventana, con tiempos límite de 120 s y 10 s respectivamente. La ejecución no es un sandbox: ejecuta solo código y JAR de confianza, con tus propios permisos.

## Organización del proyecto

```text
analizador_kotlin/
├── interfaz.py               # Interfaz gráfica
├── analizador.py             # Léxico, parser y semántico
├── traduccion.py             # AST e IR de tres direcciones
├── compilador.py             # Integración Kotlin/JVM
├── test_compilador.py        # Pruebas de IR y JVM
├── requirements.txt
├── test_analizador.py        # Pruebas automáticas sin interfaz
├── README.md
└── ejemplos/
    ├── correcto.kt
    ├── error_lexico.kt
    ├── error_sintactico.kt
    └── error_semantico.kt
```

## Cómo probar

Abrir la interfaz con `python interfaz.py`. El programa inicial muestra un ejemplo válido; presiona **02 Analizar**. Después usa **01 Cargar** y selecciona los archivos de `ejemplos` para observar los distintos tipos de errores.

Para ejecutar las pruebas del motor **sin interfaz gráfica**, usa:

```bash
python -m unittest -v
```

Las 21 pruebas originales y las 8 nuevas (29 en total) pasaron en el entorno de desarrollo, incluidas la compilación y ejecución del ejemplo correcto con Kotlin/JVM 1.9.0 y Java 21. Si faltan Java o Kotlin, se omiten las dos pruebas que necesitan JVM. La interfaz se verificó sintácticamente, pero no se pudo ejecutar visualmente en el entorno de desarrollo por falta de CustomTkinter.

### Demostración de clase

1. Abre `ejemplos/correcto.kt` y analiza. Revisa Tokens, Símbolos y AST.
2. Traduce y muestra temporales y saltos en IR. Exporta el IR si lo deseas.
3. Compila y elige `programa.jar`. Revisa el diagnóstico de Kotlin/JVM.
4. Ejecuta y comprueba los resultados 30, 30, la condición y los ciclos.
5. Abre cada ejemplo con errores y verifica que las fases correspondientes se detienen y no se genera un nuevo JAR.
