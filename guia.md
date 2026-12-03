# Compilador educativo de Kotlin para la JVM

**Manual de uso y guía para la exposición — Lenguajes y Autómatas II**

- **Proyecto:** `compilador_kotlin_jvm_propio.zip`
- **Versión:** Backend y ensamblador propios, implementados en Python.

---

## Contenido

1. [Qué es el proyecto y cómo presentarlo](#1-qué-es-el-proyecto-y-cómo-presentarlo)
2. [Funcionamiento de cada fase](#2-funcionamiento-de-cada-fase)
3. [Compilación: cómo se construye el ejecutable](#3-compilación-cómo-se-construye-el-ejecutable)
4. [Demostración práctica frente al profesor](#4-demostración-práctica-frente-al-profesor)
5. [Archivos y funciones importantes del proyecto](#5-archivos-y-funciones-importantes-del-proyecto)
6. [Instalación y ejecución en Ubuntu](#6-instalación-y-ejecución-en-ubuntu)
7. [Instalación y ejecución en Windows 10 / 11](#7-instalación-y-ejecución-en-windows-10--11)
8. [Uso desde la terminal y verificación independiente](#8-uso-desde-la-terminal-y-verificación-independiente)
9. [Preguntas posibles del profesor](#9-preguntas-posibles-del-profesor)
10. [Alcance, limitaciones y pruebas](#10-alcance-limitaciones-y-pruebas)

---

## 1. Qué es el proyecto y cómo presentarlo

Nuestro proyecto es un compilador educativo que transforma un subconjunto del lenguaje **Kotlin** en bytecode ejecutable por la **máquina virtual de Java (JVM)**. Está desarrollado en **Python** y cuenta con una interfaz gráfica que permite observar las diferentes etapas de la compilación.

La diferencia respecto de la versión anterior es que antes se utilizaba `kotlinc` para compilar el código fuente original. Ahora el programa genera sus propias instrucciones JVM a partir del código intermedio y escribe directamente el archivo binario `.class`. **No utiliza `kotlinc`, `javac`, Jasmin, ASM ni otro compilador o ensamblador externo para esta tarea.**

- **Java** se utiliza para verificar y ejecutar el resultado.
- **CustomTkinter** se utiliza exclusivamente para la interfaz gráfica.
- **Python** es el lenguaje en el que está implementado el compilador, no el lenguaje de destino.

### Guion de introducción

> «Desarrollamos un compilador educativo para un subconjunto de Kotlin. El objetivo no es reemplazar al compilador oficial, sino demostrar cómo se transforma un programa de alto nivel en instrucciones ejecutables. Implementamos el análisis léxico, sintáctico y semántico, la generación de código intermedio, su optimización, la generación de instrucciones JVM y el ensamblado del bytecode. Finalmente, Java ejecuta el archivo JAR que nuestro programa produce. La interfaz permite observar todo el proceso.»

### Flujo del compilador

```text
Código fuente Kotlin (.kt)
           |
           v
Analizador léxico --> Tokens
           |
           v
Analizador sintáctico --> AST
           |
           v
Analizador semántico --> Tipos y tabla de símbolos
           |
           v
Generación de IR tipado (código intermedio)
           |
           v
Optimización opcional del IR
           |
           v
Generación propia de instrucciones JVM
           |
           v
Ensamblado propio --> Archivo ProgramaKt.class
           |
           v
Empaquetado --> Archivo .jar
           |
           v
Verificación y ejecución en Java
```

> **Nota:** La simulación paso a paso es una herramienta didáctica adicional: interpreta las instrucciones generadas sin utilizar la JVM real.

---

## 2. Funcionamiento de cada fase

### 2.1. Análisis léxico (pestaña `Tokens`)

El *lexer* recorre el texto fuente y reconoce sus unidades léxicas. Identifica palabras reservadas, identificadores, literales, operadores y delimitadores; también procesa los comentarios. Cada token conserva información de su ubicación para poder señalar errores.

**Ejemplo:** `val a: Int = 10`

| Lexema | Clasificación |
| :--- | :--- |
| `val` | Palabra reservada |
| `a` | Identificador |
| `:` | Delimitador |
| `Int` | Nombre de tipo reconocido |
| `=` | Operador de asignación |
| `10` | Literal entero |

Las etiquetas exactas de clasificación se consultan en la pestaña **Tokens**. Un **lexema** es el texto reconocido; un **token** es su representación con una categoría y datos de ubicación.

- **Error de prueba:** `val a = 10 @ 3`  
  En el subconjunto implementado, `@` no es reconocido en esa expresión. También puede probarse una cadena sin comillas de cierre.

**Cómo explicarlo:**

> «El analizador léxico transforma una secuencia de caracteres en tokens. No comprueba todavía si la estructura completa de las instrucciones es válida.»

---

### 2.2. Análisis sintáctico (pestaña `AST`)

El *parser* recibe los tokens y comprueba su organización según las reglas gramaticales implementadas. Utiliza **descenso recursivo**: funciones del *parser* reconocen las distintas construcciones del lenguaje y la precedencia de las expresiones.

Construye un **AST** (*Abstract Syntax Tree* o árbol de sintaxis abstracta), que representa las operaciones y estructuras relevantes del programa.

**Ejemplo:** `val resultado = 10 + 20 * 3`

```text
Declaración: resultado
          |
          +
         / \
       10   *
           / \
         20   3
```

La multiplicación está dentro de la suma, por eso se calcula primero.

- **Error de prueba:** `val resultado = (10 + )`  
  Falta una expresión después del operador `+`.

**Cómo explicarlo:**

> «El parser comprueba la gramática y genera el AST. El árbol permite representar las operaciones de manera jerárquica sin depender del texto original. Así se conserva correctamente la precedencia.»

---

### 2.3. Análisis semántico (pestaña `Símbolos`)

Verifica que el programa tenga sentido según sus reglas de tipos y ámbitos. Comprueba declaraciones, inicialización, referencias, llamadas a funciones, tipos de argumentos, retornos y restricciones de `val`/`var`.

La tabla de símbolos registra información de variables y funciones, como su nombre, tipo, ámbito y valor estimado cuando puede determinarse. No representa la memoria real durante la ejecución.

**Errores de prueba (por separado):**

| Código | Error detectado |
| :--- | :--- |
| `val a: Int = "Hola"` | Tipos incompatibles |
| `val a = inexistente + 5` | Variable no declarada |
| `val fijo = 10` seguido de `fijo = 20` | Reasignación no permitida de `val` |
| `if (123) { println(1) }` | La condición debe ser `Boolean` |

**Cómo explicarlo:**

> «Un programa puede estar bien escrito gramaticalmente y aun así no ser válido. Por ejemplo, asignar una cadena a una variable `Int`. El análisis semántico verifica estas reglas antes de generar instrucciones.»

**Control de errores:**
- Si el análisis léxico falla, no se ejecutan las fases posteriores.
- Si falla el sintáctico, se omite el semántico.
- Si existen errores de análisis, no se permite traducir ni generar un JAR nuevo.
- El usuario puede corregir el texto y volver a analizarlo.
- El backend también puede rechazar una construcción válida para el analizador pero no implementada por él.

---

### 2.4. Traducción (botón `Traducir`; pestañas `IR`, `JVM` y `Bytes`)

Traducir significa cambiar la representación de un programa conservando su comportamiento dentro del subconjunto soportado. No se trata de traducir comentarios ni de convertir Kotlin a Java fuente.

Primero, `Lowerer` transforma el AST en un **IR tipado**: una representación intermedia con instrucciones sencillas, referencias a variables, constantes, temporales, etiquetas y saltos.

**Ejemplo real de `ejemplos/demostracion.kt`:**

```kotlin
fun main() {
    val resultado = 10 + 20 * 3
    println(resultado)
}
```

**Fragmento del IR original generado:**

```text
%t1 = 20 * 3
%t2 = 10 + %t1
resultado#3 = %t2
%t4 = resultado#3
println %t4
return
```

`%t1` y `%t2` son temporales; `#3` distingue el símbolo. El IR se almacena como objetos Python tipados, no solamente como el texto que se muestra. Cada instrucción tiene además la línea de origen.

Para un `if`/`else`, el IR usa saltos condicionales, etiquetas y saltos incondicionales. Para un `while`, utiliza un salto hacia la condición que permite repetir el cuerpo. Esas construcciones se convierten en saltos reales de bytecode en la etapa siguiente.

El generador JVM recibe el IR y selecciona instrucciones de la JVM.

**Ejemplo real, fragmento correspondiente al cálculo anterior:**

```text
bipush 20     ; apila 20
iconst_3      ; apila 3
imul          ; multiplica los dos enteros
istore 0      ; guarda el resultado en la ranura local 0
bipush 10     ; apila 10
iload 0       ; carga el resultado anterior (60)
iadd          ; suma ambos enteros
istore 1      ; guarda 70 en la ranura 1
iload 1       ; carga 70
istore 2      ; guarda 70 en la variable resultado
```

La JVM es una máquina de pila: la mayoría de las operaciones toman operandos de la pila y colocan el resultado en ella. Las ranuras locales permiten guardar y recuperar datos del método actual.

**Cómo explicarlo:**

> «Traducir es transformar el AST en una representación más simple y, a partir de ella, seleccionar las instrucciones de la arquitectura destino. Nuestro IR sí participa en la compilación final. Las pestañas `IR` y `JVM` muestran las dos representaciones y `Bytes` muestra cómo se codifican las instrucciones.»

---

### 2.5. Optimización (botón `Optimizar`; pestaña `Opt.`)

El optimizador trabaja sobre el IR. Aplica **propagación de constantes dentro de bloques**, **plegado de constantes** y **eliminación de copias de temporales que ya no se utilizan**. No ejecuta el programa durante la compilación ni elimina indiscriminadamente las llamadas a funciones.

**Comparación en código:**

| IR original | IR optimizado (fragmento) |
| :--- | :--- |
| `%t1 = 20 * 3`<br>`%t2 = 10 + %t1`<br>`resultado#3 = %t2` | `resultado#3 = 70` |

| JVM original | JVM optimizada (fragmento) |
| :--- | :--- |
| `bipush 20`<br>`iconst_3`<br>`imul`<br>`...`<br>`iadd`<br>`...` | `bipush 70`<br>`istore 2` |

Se calcula de antemano la expresión constante. El resultado sigue siendo `70`, pero se necesitan menos instrucciones en ejecución.

**Resultados comprobados para el archivo `demostracion.kt` completo:**

| Métrica | Original | Optimizado |
| :--- | :--- | :--- |
| Instrucciones JVM | 18 | 10 |
| Tamaño de `ProgramaKt.class` | 317 bytes | 304 bytes |
| Salida | 70 | 70 |

Las instrucciones disminuyen un **44.4 %** en este ejemplo. La medición incluye el método `main` puente. No implica que todos los programas mejoren en ese porcentaje ni demuestra una mejora temporal exacta. El optimizador no reduce todavía las ranuras locales reservadas.

**Cómo explicarlo:**

> «La optimización transforma el código intermedio para evitar trabajo innecesario sin modificar el resultado observable. El mismo backend genera bytecode a partir del IR original o del optimizado.»

---

## 3. Compilación: cómo se construye el ejecutable

### 3.1. Generación de bytecode propio

Las instrucciones simbólicas son nombres legibles de las operaciones JVM. El bytecode es su representación binaria. El ensamblador propio convierte los nombres y operandos en bytes conforme a la especificación.

**Ejemplos reales de la tabla de opcodes:**

| Instrucción | Hexadecimal | Binario |
| :--- | :--- | :--- |
| `bipush 20` | `10 14` | `00010000 00010100` |
| `iconst_3` | `06` | `00000110` |
| `imul` | `68` | `01101000` |
| `istore 0` | `36 00` | `00110110 00000000` |
| `iload 0` | `15 00` | `00010101 00000000` |
| `iadd` | `60` | `01100000` |
| `return` | `B1` | `10110001` |

En `bipush 20`, `0x10` es el opcode de la operación y `0x14` representa el operando decimal `20`. En `imul`, `0x68` es suficiente porque los dos operandos se toman de la pila. Los valores hexadecimales y binarios son dos maneras de representar los mismos bytes.

El ensamblador calcula el tamaño de cada instrucción y la posición de las etiquetas antes de codificar los saltos. Para saltar, escribe un desplazamiento relativo a la posición del opcode, no el texto de la etiqueta. También calcula la altura máxima de la pila y registra la cantidad de ranuras locales.

### 3.2. Formato ClassFile

No basta con concatenar las instrucciones: la JVM necesita una estructura válida de clase. Nuestro ensamblador construye, entre otros, los siguientes elementos:

- **Magic number:** `CA FE BA BE`, identificador del formato `.class`.
- **Versión del formato:** `49.0` (correspondiente a Java 5).
- **Constant pool:** tabla de nombres, tipos, cadenas y referencias.
- **Datos de la clase:** `ProgramaKt` y su superclase `java/lang/Object`.
- **Métodos:** con sus nombres y descriptores de tipos.
- **Atributos `Code`:** `max_stack`, `max_locals` y bytes de las instrucciones.

La versión `49.0` se eligió para utilizar el mecanismo clásico de verificación por inferencia sin implementar `StackMapTable`. **Java 21 puede verificar y ejecutar las clases generadas; no significa que sea necesario instalar Java 5.**

El *constant pool* evita guardar directamente en cada instrucción el nombre completo del método, campo o cadena referenciado. Por ejemplo, `getstatic` utiliza un índice que identifica `System.out`; `invokevirtual` utiliza otro índice para `println`. Esos índices se resuelven al ensamblar.

Los descriptores identifican parámetros y retorno de los métodos:

| Descriptor | Significado |
| :--- | :--- |
| `()V` | Sin parámetros y retorno `void` (`Unit` en Kotlin) |
| `(II)I` | Dos parámetros `Int` y retorno `Int` |
| `(I)V` | Un parámetro `Int` y sin valor de retorno |

El `main` puente tiene la firma JVM `main(String[] args)` y llama a nuestro `main()V` generado, para que `java -jar` pueda iniciar el programa.

### 3.3. Empaquetado del JAR

El botón **Compilar** vuelve a ensamblar el IR activo y verifica que los bytes coincidan exactamente con la previsualización de la pestaña **Bytes**. Posteriormente empaqueta el archivo usando `zipfile` de Python.

**Contenido de un JAR ejecutable generado:**

```text
META-INF/MANIFEST.MF
ProgramaKt.class
```

El manifiesto identifica la clase de entrada (`Main-Class: ProgramaKt`). No incluye el runtime de Kotlin; usa la biblioteca estándar de Java para operaciones como impresión y manejo de cadenas.

**Cómo explicarlo:**

> «Nuestro ensamblador no llama a otro compilador. Selecciona los opcodes, calcula los saltos y construye el formato binario de una clase JVM. Después empaqueta esa clase en un JAR con su manifiesto. Podemos mostrar los bytes exactos y compararlos con un desensamblador independiente.»

### 3.4. Ejecución real y simulación

**Ejecutar** invoca Java con el equivalente a:

```bash
java -Xverify:all -jar programa.jar
```

Java verifica el bytecode y ejecuta el punto de entrada. No genera nuestro archivo JAR. La JVM puede interpretar o compilar internamente el bytecode a código nativo durante la ejecución; eso es responsabilidad de Java, no de nuestro compilador educativo.

**Demostrar** utiliza un simulador propio en Python de las instrucciones admitidas. Muestra contador de programa, marcos de llamadas, pila, ranuras locales y salida. Permite avanzar una instrucción, diez pasos, hasta el final o reiniciar. No es un depurador de la JVM real.

**Ejemplo de los primeros pasos del cálculo, una vez dentro de `main()`:**

| Instrucción | Pila después | Ranuras locales |
| :--- | :--- | :--- |
| `bipush 20` | `[20]` | — |
| `iconst_3` | `[20, 3]` | — |
| `imul` | `[60]` | — |
| `istore 0` | `[]` | `0 = 60` |
| `bipush 10` | `[10]` | `0 = 60` |
| `iload 0` | `[10, 60]` | `0 = 60` |
| `iadd` | `[70]` | `0 = 60` |
| `istore 1` | `[]` | `0 = 60, 1 = 70` |

---

## 4. Demostración práctica frente al profesor

### Antes de la exposición

- [ ] Verificar que Python y Java estén disponibles desde la terminal.
- [ ] Abrir el proyecto actualizado y probar la interfaz completa.
- [ ] Tener los archivos de ejemplos y una carpeta para guardar los JAR.
- [ ] Restaurar el código correcto después de cada error intencional.

### Primera demostración: Análisis y control de errores

1. Pulsar **01 Cargar** y abrir `ejemplos/demostracion.kt`.
2. Pulsar **02 Analizar**. Mostrar **Tokens**, **AST** y **Símbolos**.
3. Explicar por qué la multiplicación está debajo de la suma en el AST.
4. Cargar `ejemplos/error_lexico.kt` y analizar; mostrar el diagnóstico.
5. Intentar **Traducir** / **Compilar** y comprobar que no se genera un JAR nuevo.
6. Repetir con `error_sintactico.kt` y `error_semantico.kt`.
7. Cargar nuevamente `demostracion.kt`.

### Segunda demostración: Traducción y compilación propia

1. Analizar `demostracion.kt`.
2. Pulsar **03 Traducir**. Mostrar la pestaña **IR** y seguir los temporales.
3. Abrir **JVM** y señalar `bipush`, `imul`, `iadd`, `istore` e `iload`.
4. Abrir **Bytes** y explicar, por ejemplo, que `bipush 20` es `10 14`.
5. Pulsar **05 Compilar** y guardar como `original.jar`.
6. Mostrar en **Consola** los pasos del ensamblado y empaquetado.
7. Pulsar **06 Ejecutar**. Debe aparecer `70` y código de salida `0`.
8. Abrir una terminal donde guardaste el JAR y ejecutar:

```bash
java -Xverify:all -jar original.jar
javap -c -p -classpath original.jar ProgramaKt
jar tf original.jar
```

9. Comparar las instrucciones de `javap` con la pestaña **Bytes**. (`javap` es un desensamblador independiente del JDK; no interviene en la generación del archivo).

### Tercera demostración: Pila y optimización

1. Pulsar **07 Demostrar** mientras está activo el IR original.
2. Usar **Siguiente** hasta observar la multiplicación y la suma.
3. Mostrar cómo los valores entran y salen de la pila.
4. Pulsar **04 Optimizar** y abrir **Opt.** Comparar original y optimizado.
5. Mostrar **JVM** y **Bytes** con el modo optimizado activo.
6. Compilar otra vez, ahora como `optimizado.jar`.
7. Ejecutar: debe volver a aparecer `70`.
8. Comparar ambos archivos con `javap` y las estadísticas de **Opt.**

> **Nota:** Pulsar **Traducir** restaura el modo original. Editar el código invalida los resultados previos y el ejecutable de la interfaz. Cambiar entre los modos requiere compilar nuevamente; los JAR ya guardados permanecen en el disco.

### Cuarta demostración: Funciones, condiciones y ciclos

Cargar `ejemplos/correcto.kt`; analizar, traducir, compilar y ejecutar. Este archivo incluye una función `sumar`, variables, interpolación de cadenas, `if`/`else`, `while` y `for`.

**Salida esperada de `correcto.kt`:**

```text
Resultado: 30
Suma con función: 30
Mayor que 20
0
1
2
1
2
3
```

El archivo `control.kt` permite demostrar `continue`, rangos y comparación de cadenas.

**Salida esperada de `control.kt`:**

```text
Total: 24
true
true
```

### Guion de cierre

> «Con estas pruebas demostramos que los analizadores detectan errores, que el IR es una entrada real del generador JVM, que la optimización modifica las instrucciones sin cambiar el resultado del ejemplo y que el ensamblador produce un JAR ejecutable de manera independiente.»

---

## 5. Archivos y funciones importantes del proyecto

| Archivo | Descripción y elementos clave |
| :--- | :--- |
| `analizador.py` | Lexer, parser de descenso recursivo, AST, semántica y símbolos. `analyze_kotlin()` es la entrada al análisis. |
| `traduccion.py` | Presentación del AST y acceso a la representación intermedia. |
| `ir_jvm.py` | `Lowerer` (transforma el AST en IR tipado), `IR` (instrucción intermedia), `Ref` y `Const` (referencias a ranuras y constantes), `Function` (datos de cada función, tipos y ranuras) y `optimize()` (transformaciones de optimización). |
| `jvm.py` *(clave)* | **Archivo principal para defender la compilación propia.** `Generator` (selecciona y emite instrucciones JVM), `OP` (tabla mnemónico-opcode), `max_stack()` (alturas de pila a través del flujo de control), `assemble_method()` (offsets y codificación), `Pool` (constant pool), `assemble()` (serializa la estructura `ClassFile`), `symbolic()` y `byte_text()` (vistas JVM y bytes). Usa `struct` para escribir valores binarios en orden *big-endian*. |
| `compilador.py` | `build_pipeline()` (conecta análisis, IR, optimización y ensamblado), `package_pipeline()` (reensambla, compara bytes y guarda el JAR) y `run_jar()` (invoca Java). Usa `zipfile` y `subprocess`. |
| `simulador.py` | Implementa el simulador de las instrucciones JVM admitidas. Mantiene la pila, las ranuras y los marcos de llamadas. |
| `interfaz.py` | Interfaz gráfica, editor, botones, pestañas y diagnósticos. `_translate()`, `_optimize()`, `_compile()`, `_execute()` y `_demo()` conectan la interfaz con las fases del compilador. |
| `cli.py` | Permite compilar y ejecutar desde una terminal sin interfaz gráfica. |
| `requirements.txt` | Dependencia gráfica: `customtkinter>=5.2.0,<6`. |
| `test_analizador.py` / `test_compilador.py` | Pruebas automatizadas del frontend y backend. |
| `README.md` / `PRUEBAS.txt` / `ejemplos/` | Documentación original, resultados de pruebas y código de ejemplo. |

---

## 6. Instalación y ejecución en Ubuntu

**Requisitos:** Python 3.10 o posterior, Tkinter, entorno virtual y Java. Se recomienda **JDK 21** para ejecutar y usar `javap` y `jar`. Si Java 21 ya está instalado, no es necesario reinstalarlo. Tampoco se necesita Kotlin, SDKMAN ni Jasmin para esta versión del proyecto.

### Paso 1. Instalar dependencias desde la terminal

```bash
sudo apt update
sudo apt install python3 python3-tk python3-venv unzip
```

Si no tienes Java:

```bash
sudo apt install openjdk-21-jdk
```

### Paso 2. Comprobar versiones

```bash
python3 --version
java -version
javap -version
```

### Paso 3. Descomprimir el ZIP y entrar en el proyecto

Ejemplo suponiendo que el ZIP está en `Descargas` (si se llama `Downloads`, usa `~/Downloads`):

```bash
cd ~/Descargas
unzip compilador_kotlin_jvm_propio.zip -d compilador_propio
cd compilador_propio/analizador_kotlin
ls
```

Asegúrate de estar en la carpeta que contiene `interfaz.py` y `requirements.txt`.

### Paso 4. Crear el entorno virtual e instalar CustomTkinter

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Paso 5. Abrir la interfaz

```bash
python interfaz.py
```

Las siguientes veces solo necesitas entrar en la carpeta del proyecto, activar `.venv` y ejecutar `interfaz.py`. Puedes salir del entorno con `deactivate`.

### Paso 6. Prueba rápida

En la interfaz abre `ejemplos/demostracion.kt` y pulsa **Analizar**, **Traducir**, **Compilar** y **Ejecutar**. La salida debe ser `70`.

### Soluciones comunes (Ubuntu)

- **`No module named tkinter`:** instala `python3-tk`.
- **`No module named customtkinter`:** activa `.venv` y repite la instalación.
- **Java no está disponible en `PATH`:** comprueba `java -version` e instala el JDK si falta. Para inspeccionar bytecode necesitas el JDK.
- **No se encuentra `interfaz.py`:** revisa la carpeta actual con `pwd` y `ls`.
- **Si `pip` indica `externally-managed-environment`:** usa el entorno virtual como se indicó; no es necesario instalar paquetes globalmente.

---

## 7. Instalación y ejecución en Windows 10 / 11

Se recomienda **Python 3.10 o posterior** y **JDK 21** para Windows. Utiliza instaladores oficiales adecuados para tu arquitectura (normalmente x64). No se requiere Kotlin, SDKMAN ni WSL.

### Paso 1. Instalar Python

Descarga Python desde [python.org/downloads/windows](https://www.python.org/downloads/windows/). Si el instalador tradicional muestra la opción **Add Python to PATH**, actívala y conserva el componente **Tcl/Tk e IDLE**. Si usas el instalador de administración de Python, comprueba que `py` funcione después.

### Paso 2. Instalar JDK 21

Por ejemplo, Eclipse Temurin JDK 21 desde [adoptium.net](https://adoptium.net/). Selecciona **JDK** (no únicamente JRE). Si el instalador ofrece agregar Java a `PATH`, habilita esa opción. `JAVA_HOME` es opcional para este proyecto. Cierra y vuelve a abrir la terminal después de instalar.

### Paso 3. Comprobar desde PowerShell

```powershell
py --version
java -version
javap -version
```

Si `py` no está disponible, comprueba `python --version`. Utiliza `python` en lugar de `py` al crear el entorno virtual si esa es tu instalación.

### Paso 4. Descomprimir el ZIP

En el Explorador de archivos, haz clic derecho sobre `compilador_kotlin_jvm_propio.zip` y selecciona **Extraer todo**. Entra en la carpeta `analizador_kotlin` extraída (debe contener `interfaz.py`, `requirements.txt` y los demás módulos Python). En la barra de direcciones del Explorador escribe `powershell` y pulsa `Enter` para abrir la terminal directamente en esa carpeta.

### Paso 5. Crear el entorno virtual

```powershell
py -m venv .venv
```

### Paso 6. Instalar dependencias y abrir el programa

La forma recomendada en Windows es usar directamente el Python del entorno virtual. Funciona en PowerShell sin activar scripts:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe interfaz.py
```

Alternativamente, puedes activar el entorno en PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python interfaz.py
```

*(Si PowerShell bloquea `Activate.ps1`, utiliza la forma recomendada de arriba; no necesitas cambiar la política de seguridad de Windows).*

Si usas **CMD** en lugar de PowerShell:

```bat
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python interfaz.py
```

### Paso 7. Comprobar la ejecución

Carga `ejemplos/demostracion.kt` y pulsa **Analizar**, **Traducir**, **Compilar** y **Ejecutar**. Guarda el archivo con nombre `original.jar` en una carpeta con permisos de escritura. La salida esperada es `70`.

Para abrir el programa en otra ocasión, entra en la misma carpeta y ejecuta desde PowerShell:

```powershell
.\.venv\Scripts\python.exe interfaz.py
```

### Soluciones comunes (Windows)

- **`py` o `python` no reconocido:** comprobar la instalación de Python.
- **`java` no reconocido:** comprobar que el directorio `bin` del JDK esté en `PATH`; cerrar y volver a abrir la terminal. En PowerShell: `where.exe java`.
- **`javap` no reconocido:** instala un JDK, no solamente un JRE.
- **Tkinter no disponible:** reinstala Python con soporte Tcl/Tk. Prueba: `.\.venv\Scripts\python.exe -m tkinter`.
- **Error de permisos al guardar:** elige Documentos o una carpeta propia.
- **Entorno entre sistemas:** no copies el entorno `.venv` de Ubuntu a Windows; créalo nuevamente en cada sistema operativo.

---

## 8. Uso desde la terminal y verificación independiente

La interfaz es opcional: `cli.py` permite usar el mismo compilador sin CustomTkinter. Las siguientes órdenes se ejecutan en la carpeta del proyecto.

### Ubuntu (con `.venv` activo)

```bash
python cli.py ejemplos/demostracion.kt -o original.jar --mostrar todo --ejecutar
python cli.py ejemplos/demostracion.kt -o optimizado.jar --optimizar --mostrar jvm --ejecutar
python -m unittest -v
```

### Windows (PowerShell, sin activar `.venv`)

```powershell
.\.venv\Scripts\python.exe cli.py ejemplos/demostracion.kt -o original.jar --mostrar todo --ejecutar
.\.venv\Scripts\python.exe cli.py ejemplos/demostracion.kt -o optimizado.jar --optimizar --mostrar jvm --ejecutar
.\.venv\Scripts\python.exe -m unittest -v
```

Para consultar todas las opciones, ejecuta `cli.py --help` con el Python correspondiente. `--mostrar` acepta `ir`, `jvm`, `bytes` o `todo`.

### Verificación del JAR (comandos iguales en Ubuntu y PowerShell)

```bash
java -Xverify:all -jar original.jar
java -Xverify:all -jar optimizado.jar
javap -c -p -classpath original.jar ProgramaKt
javap -c -p -classpath optimizado.jar ProgramaKt
javap -verbose -classpath original.jar ProgramaKt
jar tf original.jar
```

Ejecuta esos comandos en la carpeta donde guardaste los JAR. Si hay espacios en una ruta, rodéala con comillas. Los dos archivos del ejemplo imprimen `70`, y `javap` permite comparar las instrucciones reales.

---

## 9. Preguntas posibles del profesor

**1. ¿Ustedes hicieron el compilador o utilizan una librería de Kotlin?**  
Implementamos el frontend, el IR, su optimizador, el generador JVM y el ensamblador binario en Python. No utilizamos el compilador de Kotlin ni Jasmin. Java ejecuta y verifica el resultado.

**2. ¿Qué librerías utilizan y para qué?**  
CustomTkinter y Tkinter para la interfaz; `struct` para escribir bytes según el formato binario; `zipfile` para empaquetar el JAR y `subprocess` para ejecutar Java. Ninguna de ellas analiza Kotlin ni decide qué instrucciones JVM corresponden al programa fuente.

**3. ¿Cuál es la diferencia entre traducir y compilar?**  
En esta interfaz, **Traducir** construye el IR y genera instrucciones JVM y una previsualización de sus bytes. **Compilar** vuelve a ensamblar el IR activo, verifica la coincidencia de bytes y guarda el archivo JAR. La traducción es parte del proceso general de compilación.

**4. ¿Dónde están los opcodes?**  
En la tabla `OP` de `jvm.py`. `assemble_method` codifica las instrucciones y operandos; `assemble` construye la clase completa.

**5. ¿Por qué necesitan un código intermedio?**  
Simplifica las expresiones y estructuras de control, facilita las optimizaciones y permite separar el frontend del backend. El generador consume el IR tipado, no vuelve a interpretar el texto Kotlin.

**6. ¿Por qué no generan código máquina x86?**  
El destino elegido es la JVM. Su formato permite ejecutar los JAR en distintos sistemas operativos que tengan una JVM compatible. El bytecode es código de una máquina virtual, no código máquina nativo x86.

**7. ¿Qué hace la JVM y qué hace su simulador?**  
La JVM verifica y ejecuta realmente el archivo `.class` del JAR. El simulador es una implementación didáctica parcial que muestra la pila, las ranuras y las llamadas al ejecutar los mnemónicos generados.

**8. ¿Cómo demuestran que su compilador genera bytecode real?**  
Mostramos los bytes en la interfaz, inspeccionamos el JAR con `jar tf`, lo desensamblamos con `javap` y lo ejecutamos con `java -Xverify:all -jar`. El programa funciona sin la interfaz ni Python una vez generado el JAR.

**9. ¿Cómo comprueban que la optimización funciona?**  
Compilamos `demostracion.kt` con y sin optimización. Las versiones imprimen `70`, pero el bytecode pasa de 18 a 10 instrucciones. Los tests también verifican casos adicionales de comportamiento y optimización.

**10. ¿Qué ocurre si hay un error?**  
Se muestra el diagnóstico y su ubicación cuando corresponde. No se permite generar un JAR nuevo a partir de un programa que no supera las validaciones. El usuario puede corregirlo y volver a analizar.

**11. ¿Soportan todo Kotlin?**  
No. Es un compilador educativo de un subconjunto definido. Las construcciones fuera del alcance se rechazan durante el análisis o la generación de código, según corresponda.

---

## 10. Alcance, limitaciones y pruebas

### Soporte del backend

- Tipos: `Int`, `Boolean`, `Char`, `String` y retorno `Unit`.
- Variables locales `val`/`var`.
- Operaciones enteras, comparaciones, cortocircuito lógico, asignación, incremento/decremento.
- Estructuras de control: `if`/`else`, `while`, `for` sobre rangos `Int` directos, `in` sobre rangos `Int`, `break`/`continue`.
- Funciones superiores y recursión.
- `print`/`println`, concatenación que comienza por `String` y plantillas `$nombre` o `${nombre}`.

### Limitaciones

- No implementa todo Kotlin. El analizador reconoce algunas estructuras que el backend todavía no puede compilar, entre ellas: `Long`, `Float`, `Double`, `nullable`/`null`, `readLine`, variables globales, clases, colecciones, `package`/`import` y plantillas con expresiones arbitrarias.
- No implementa optimización global, metadatos Kotlin, `StackMapTable` ni un verificador completo de bytecode.
- Máximo de 256 ranuras por método; se rechazan saltos o métodos demasiado grandes.
- El simulador también tiene límites de pasos y marcos de llamada.
- Java realiza la verificación completa al ejecutar. Solo debe ejecutarse código de confianza.

### Verificación realizada para esta guía

- Se inspeccionó el ZIP `compilador_kotlin_jvm_propio.zip` y su código.
- Se repitieron las 41 pruebas automatizadas: todas aprobaron.
- Se generaron y ejecutaron `original.jar` y `optimizado.jar` con Java 21 usando `cli.py`. Ambos imprimieron `70` y terminaron con código `0`.
- Se confirmaron las 18/10 instrucciones y los 317/304 bytes de clase.
- La instalación en Windows es una guía de procedimiento; no se ejecutó la GUI en Windows ni se comprobó visualmente la GUI de esta versión en Ubuntu durante la preparación de este manual. Conviene realizar una prueba completa en cada equipo antes de la exposición.

### Referencias técnicas para fundamentar la explicación del ensamblador

- [Java Virtual Machine Specification, Java SE 21 — Capítulo 4 (The `class` File Format)](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html)
- [Java Virtual Machine Specification, Java SE 21 — Capítulo 6 (The Java Virtual Machine Instruction Set)](https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-6.html)
