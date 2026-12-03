"""Backend real Kotlin/JVM. No usa el IR educativo como entrada."""
from dataclasses import dataclass
from pathlib import Path
import os, shutil, subprocess, tempfile, zipfile
from analizador import analyze_kotlin

@dataclass
class ProcessResult:
    ok: bool
    output: str
    jar: Path | None = None
    runnable: bool = False


def tool(name, env=None):
    configured = os.getenv(env) if env else None
    return shutil.which(configured or name) or (shutil.which(name+'.bat') if os.name == 'nt' else None)


def process(args, *, timeout, input_text='', cwd=None):
    try:
        p = subprocess.run(args, input=input_text, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, encoding='utf-8', errors='replace',
                           timeout=timeout, cwd=cwd)
        return ProcessResult(p.returncode == 0, f'{p.stdout}\n[Código de salida: {p.returncode}]')
    except subprocess.TimeoutExpired as e:
        output = e.stdout or ''
        if isinstance(output, bytes): output = output.decode('utf-8', 'replace')
        return ProcessResult(False, f'{output}\n[Tiempo límite: {timeout} s]')
    except OSError as e:
        return ProcessResult(False, str(e))


def compile_kotlin(source, destination, filename='programa.kt'):
    check = analyze_kotlin(source)
    if not check.ok: return ProcessResult(False, 'Corrige los errores del análisis educativo antes de compilar.')
    compiler = tool('kotlinc', 'KOTLINC')
    if not compiler: return ProcessResult(False, 'No se encontró kotlinc. Instala Kotlin/JVM y agrega kotlinc al PATH o define KOTLINC.')
    if not tool('java'): return ProcessResult(False, 'No se encontró Java en PATH. Instala un JDK compatible.')
    destination = Path(destination).resolve()
    try:
        with tempfile.TemporaryDirectory(prefix='nexo-kotlin-') as directory:
            work = Path(directory)
            name = Path(filename).name
            if not name.endswith('.kt'): name = 'programa.kt'
            code = work / name
            code.write_text(source, encoding='utf-8')
            jar = work / 'programa.jar'
            result = process([compiler, str(code), '-include-runtime', '-d', str(jar)], timeout=120, cwd=work)
            if not result.ok: return result
            if not jar.is_file(): return ProcessResult(False, 'El compilador no generó el JAR.\n'+result.output)
            with zipfile.ZipFile(jar) as z:
                manifest = z.read('META-INF/MANIFEST.MF').decode('utf-8', 'replace')
                runnable = any(line.startswith('Main-Class:') for line in manifest.splitlines())
            # Publish only a successful build; preserve old destination on failure.
            with tempfile.NamedTemporaryFile(dir=destination.parent, suffix='.jar', delete=False) as f:
                staging = Path(f.name)
            try:
                shutil.copyfile(jar, staging); os.replace(staging, destination)
            finally: staging.unlink(missing_ok=True)
            return ProcessResult(True, result.output+f'\nJAR: {destination}\n'+('Punto de entrada main disponible.' if runnable else 'Sin punto de entrada ejecutable (main).'), destination, runnable)
    except (OSError, zipfile.BadZipFile, KeyError) as e:
        return ProcessResult(False, str(e))


def run_jar(jar, input_text='', timeout=10):
    java = tool('java')
    if not java: return ProcessResult(False, 'Java no está disponible en PATH.')
    with tempfile.TemporaryDirectory(prefix='nexo-run-') as work:
        return process([java, '-jar', str(Path(jar).resolve())], timeout=timeout, input_text=input_text, cwd=work)
