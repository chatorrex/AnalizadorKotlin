# Explicación de los 5 botones superiores en `interfaz.py`

En la barra superior derecha de la ventana principal (`NexoApp._header` en `interfaz.py`), hay cinco botones numerados del **01** al **05** que representan el flujo completo de trabajo de la aplicación: desde abrir un archivo Kotlin hasta compilarlo y ejecutarlo en la JVM.

> **Nota general:** Mientras una compilación o ejecución está en curso (`self.busy == True`), todos estos botones quedan temporalmente deshabilitados para evitar operaciones simultáneas.

---

## 1. `01  Cargar` (`_open_file`)
- **Atajo de teclado:** `Ctrl + O`
- **Qué hace:** Permite abrir un archivo Kotlin existente desde el disco para cargarlo en el editor.
- **Comportamiento detallado:**
  1. Verifica si el código actual tiene cambios sin guardar (`_confirm_discard`); si los hay, pregunta si deseas guardarlos, descartarlos o cancelar.
  2. Abre el explorador de archivos filtrado para extensiones `*.kt` y `*.kts` (o todos los archivos).
  3. Lee el archivo con codificación `utf-8-sig` (mostrando una alerta si ocurre un error de lectura o codificación).
  4. Carga el contenido en el editor con resaltado de sintaxis, actualiza el título de la ventana/panel con el nombre del archivo y reinicia los resultados de análisis anteriores (`_reset_analysis`), volviendo a deshabilitar el botón `05  Ejecutar`.

---

## 2. `02  Analizar` (`_run_analysis`)
- **Atajo de teclado:** `Ctrl + Enter` (es el botón principal resaltado).
- **Qué hace:** Ejecuta el analizador educativo (`analyze_kotlin` en `analizador.py`) sobre el código actual del editor, pasando por las fases **Léxica**, **Sintáctica** y **Semántica**.
- **Comportamiento detallado:**
  1. **Control de errores:** Si detecta errores, los lista en tarjetas (hasta 100) indicando fase, línea, columna y un botón **«Ir»** para saltar al punto exacto; además subraya en rojo las líneas afectadas en el editor. Si no hay errores, marca el estado como *«Análisis correcto»*.
  2. **Explorador del análisis:** Llena las pestañas **Símbolos** (tabla de variables/funciones y ámbitos), **Tokens** (lista de tokens excepto saltos de línea y fin de archivo) y **AST** (árbol de sintaxis abstracta en formato texto mediante `ast_text`, siempre que la fase sintáctica sea correcta).
  3. **Panel inferior:** Actualiza el registro por fases, las métricas (`Símbolos`, `Errores`, `Duración` en ms) y el estado general.

---

## 3. `03  Traducir` (`_translate`)
- **Qué hace:** Genera una **representación intermedia (IR) didáctica de tres direcciones** a partir del AST del programa (`Translator().translate` en `traduccion.py`).
- **Comportamiento detallado:**
  1. Ejecuta automáticamente `02  Analizar` (`_run_analysis`) primero.
  2. Si el análisis contiene errores (`not result.ok`), bloquea la traducción y muestra una advertencia pidiendo corregirlos primero.
  3. Si el análisis es válido, traduce el AST a código intermedio simbólico (con temporales `%tN`, etiquetas `LN` y símbolos `nombre#N`), lo muestra en la pestaña **IR**, cambia automáticamente a dicha pestaña y actualiza el estado a *«IR generado»*.
  4. Este IR es únicamente educativo (no ejecutable) y puede guardarse desde el botón **«Exportar IR»** dentro de esa pestaña.

---

## 4. `04  Compilar` (`_compile`)
- **Qué hace:** Compila el código fuente de Kotlin a un archivo **`.jar` ejecutable para la JVM** usando el compilador oficial `kotlinc` (`compile_kotlin` en `compilador.py`).
- **Comportamiento detallado:**
  1. Primero ejecuta `03  Traducir` (`_translate`), por lo que valida el análisis educativo y genera el IR antes de continuar; si hay errores, se detiene.
  2. Abre un diálogo para elegir dónde guardar el `.jar` resultante (por defecto `programa.jar`).
  3. Ejecuta la compilación en un hilo en segundo plano (`ThreadPoolExecutor`) para no congelar la interfaz, bloqueando temporalmente el editor y los botones mientras cambia a la pestaña **Consola**.
  4. Invoca `kotlinc <archivo.kt> -include-runtime -d programa.jar` (requiere `kotlinc` y `java` disponibles en el sistema, con un tiempo límite de 120 s). Nota: `kotlinc` compila directamente el código Kotlin del editor, no el IR didáctico.
  5. Al terminar, muestra la salida en **Consola**. Si la compilación tuvo éxito y el `.jar` contiene un `Main-Class` en su manifiesto, guarda su ruta y **habilita el botón `05  Ejecutar`**.

---

## 5. `05  Ejecutar` (`_execute`)
- **Estado inicial:** Deshabilitado hasta que `04  Compilar` genere correctamente un `.jar` con punto de entrada `main`.
- **Qué hace:** Ejecuta el archivo `.jar` recién compilado mediante `java -jar` (`run_jar` en `compilador.py`).
- **Comportamiento detallado:**
  1. Muestra un cuadro de confirmación advirtiendo que el programa se ejecutará con los permisos de Java del usuario, sin aislamiento.
  2. Toma el texto opcional escrito en la caja de entrada de la pestaña **Consola** (`readLine()`) y lo envía como entrada estándar (`stdin`) al proceso.
  3. Lanza la ejecución en segundo plano con un tiempo límite de 10 segundos (`timeout=10`), mostrando la salida del programa y el código de salida en la pestaña **Consola**.
