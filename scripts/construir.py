"""Construye el zip de Filtro Junior: ejecutable (PyInstaller, modo carpeta) + LEEME.txt + plantillas/ + mi-candidatura/ vacía.

    pip install -e ".[build]"
    python scripts/construir.py

Deja `dist/FiltroJunior/` (la carpeta lista para usar) y `dist/FiltroJunior-<versión>-<windows|macos|linux>.zip`.
Ese zip es el que se publica: es el mismo para todo el mundo.

`plantillas/mensajes.md` se genera siempre desde `src/filtro_junior/datos/mensajes.json` (la única fuente de los mensajes): al construir,
en la carpeta del zip, y con `--solo-mensajes`, en `plantillas/` del repositorio.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import math
import os
import shutil
import struct
import subprocess
import sys
import sysconfig
import zipfile
import zlib
from pathlib import Path
from typing import List, Tuple

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from filtro_junior import __version__  # noqa: E402
from filtro_junior.modulos.seguimiento.mensajes import generar_md  # noqa: E402
from filtro_junior.nucleo import contacto  # noqa: E402

NOMBRE = "FiltroJunior"
DIST = RAIZ / "dist"
BUILD = RAIZ / "build"
PLATAFORMA = "windows" if sys.platform.startswith("win") else "macos" if sys.platform == "darwin" else "linux"
EJECUTABLE = NOMBRE + (".exe" if PLATAFORMA == "windows" else "")

# Textos del LEEME.txt que cambian según el sistema. El resto está en scripts/LEEME.txt.
_PASOS = {
    "windows": (
        "  1. Descomprime el zip.\n"
        '     Haz clic derecho sobre el archivo .zip y elige "Extraer todo...".\n'
        "     Elige una carpeta de tus Documentos (por ejemplo, Documentos\\Filtro Junior).\n"
        "     No lo abras desde dentro del zip: no funcionaría.\n"
        "\n"
        "  2. Abre FiltroJunior.exe con doble clic.\n"
        "     Se abre una ventana negra y, en unos segundos, tu navegador con Filtro\n"
        "     Junior. La ventana negra tiene que seguir abierta mientras lo usas.\n"
        "\n"
        "  3. Sigue las pantallas.\n"
        '     En "Inicio" responde unas preguntas. Después sube tu CV, añade tus\n'
        '     proyectos y pulsa "Actualizar mi plan": te dice tu nota y qué hacer\n'
        "     cada semana. Después puedes subir los datos de tu LinkedIn, preparar la\n"
        "     entrevista de cada proyecto y apuntar tus candidaturas: el programa te\n"
        "     dice cada semana qué mensaje toca enviar."
    ),
    "macos": (
        "  1. Descomprime el zip.\n"
        "     Haz doble clic sobre el archivo .zip. Se crea una carpeta FiltroJunior.\n"
        "     Muévela a Documentos (por ejemplo, Documentos/Filtro Junior).\n"
        "     No lo abras desde dentro del zip: no funcionaría.\n"
        "\n"
        "  2. Abre FiltroJunior con doble clic.\n"
        "     Se abre una ventana negra y, en unos segundos, tu navegador con Filtro\n"
        "     Junior. La ventana negra tiene que seguir abierta mientras lo usas.\n"
        "\n"
        "  3. Sigue las pantallas.\n"
        '     En "Inicio" responde unas preguntas. Después sube tu CV, añade tus\n'
        '     proyectos y pulsa "Actualizar mi plan": te dice tu nota y qué hacer\n'
        "     cada semana. Después puedes subir los datos de tu LinkedIn, preparar la\n"
        "     entrevista de cada proyecto y apuntar tus candidaturas: el programa te\n"
        "     dice cada semana qué mensaje toca enviar."
    ),
    "linux": (
        "  1. Descomprime el zip.\n"
        '     Haz clic derecho sobre el archivo .zip y elige "Extraer" o "Extraer aquí".\n'
        "     Elige una carpeta de tus Documentos (por ejemplo, Documentos/Filtro Junior).\n"
        "     No lo abras desde dentro del zip: no funcionaría.\n"
        "\n"
        "  2. Abre FiltroJunior con doble clic.\n"
        "     Se abre una ventana negra y, en unos segundos, tu navegador con Filtro\n"
        "     Junior. La ventana negra tiene que seguir abierta mientras lo usas.\n"
        "\n"
        "  3. Sigue las pantallas.\n"
        '     En "Inicio" responde unas preguntas. Después sube tu CV, añade tus\n'
        '     proyectos y pulsa "Actualizar mi plan": te dice tu nota y qué hacer\n'
        "     cada semana. Después puedes subir los datos de tu LinkedIn, preparar la\n"
        "     entrevista de cada proyecto y apuntar tus candidaturas: el programa te\n"
        "     dice cada semana qué mensaje toca enviar."
    ),
}

_AVISO = {
    "windows": (
        'SI WINDOWS DICE "WINDOWS PROTEGIÓ SU PC"\n'
        "\n"
        "Es normal la primera vez. Filtro Junior es un programa nuevo y todavía no está\n"
        "firmado con un certificado de pago, así que Windows avisa con cualquier\n"
        "programa que no conoce. No significa que tenga ningún problema.\n"
        "\n"
        '  1. En la ventana azul, pulsa "Más información".\n'
        '  2. Pulsa "Ejecutar de todas formas".\n'
        "\n"
        "Windows solo te lo pregunta la primera vez. Si tu antivirus pregunta algo\n"
        "parecido, elige permitirlo.\n"
        "\n"
        "Si el aviso aparece muchas veces, haz esto antes de descomprimir: clic derecho\n"
        'sobre el .zip, "Propiedades", marca "Desbloquear" abajo del todo y pulsa\n'
        '"Aceptar". Después extrae el zip.'
    ),
    "macos": (
        "SI EL MAC DICE QUE NO SE PUEDE ABRIR\n"
        "\n"
        "Es normal la primera vez. Filtro Junior es un programa nuevo y todavía no está\n"
        "firmado con un certificado de pago, así que el Mac avisa con cualquier\n"
        "programa que no conoce. No significa que tenga ningún problema.\n"
        "\n"
        "  1. Clic derecho sobre FiltroJunior (no doble clic).\n"
        '  2. Elige "Abrir".\n'
        '  3. En el aviso, pulsa "Abrir".\n'
        "\n"
        "El Mac solo te lo pregunta la primera vez.\n"
        "\n"
        'Si el aviso vuelve a salir, abre Ajustes del Sistema, "Privacidad y seguridad",\n'
        'baja hasta el mensaje de FiltroJunior y pulsa "Abrir de todas formas".'
    ),
    "linux": (
        "SI AL HACER DOBLE CLIC NO SE ABRE\n"
        "\n"
        "En algunos ordenadores hay que marcar que FiltroJunior se puede ejecutar:\n"
        "\n"
        "  1. Clic derecho sobre FiltroJunior.\n"
        '  2. Elige "Propiedades".\n'
        '  3. En "Permisos", marca "Permitir ejecutar como un programa".\n'
        "  4. Cierra y haz doble clic otra vez.\n"
        "\n"
        'Si tu carpeta está en "Descargas", muévela a Documentos: algunos sistemas\n'
        "bloquean programas que se ejecutan desde ahí."
    ),
}

_FALLOS_ESCRITURA = {
    "windows": 'mueve la carpeta de Filtro Junior a Documentos. No la dejes en "Archivos de programa".',
    "macos": "mueve la carpeta de Filtro Junior a Documentos. No la dejes en Descargas.",
    "linux": "mueve la carpeta de Filtro Junior a Documentos. No la dejes en Descargas.",
}


def texto_leeme(version: str, plataforma: str) -> str:
    """LEEME.txt listo para el zip de esa plataforma (sin BOM ni saltos de Windows)."""
    if plataforma not in _PASOS:
        raise ValueError(f"Plataforma desconocida: {plataforma}")
    plantilla = (RAIZ / "scripts" / "LEEME.txt").read_text(encoding="utf-8")
    ejecutable = NOMBRE + (".exe" if plataforma == "windows" else "")
    texto = (
        plantilla.replace("{version}", version)
        .replace("{pasos}", _PASOS[plataforma])
        .replace("{aviso}", _AVISO[plataforma])
        .replace("{ejecutable}", ejecutable)
        .replace("{fallos_escritura}", _FALLOS_ESCRITURA[plataforma])
        .replace("{contacto}", contacto.texto_leeme())
    )
    if "{" in texto:
        raise ValueError("El LEEME.txt tiene un marcador sin sustituir.")
    return texto.replace("\r\n", "\n")


# El icono de la marca (marca/icono.svg), a 1024 px: cuadrado redondeado petróleo, chevron coral y guion crema.
PETROLEO, CORAL, CREMA = (20, 85, 107), (233, 117, 81), (250, 243, 231)
CHEVRON = [(368, 348), (578, 512), (368, 676)]
GUION = [(634, 665), (778, 665)]
GROSOR = 82
RADIO_ESQUINA = 245


# ---------------------------------------------------------------------------
# Icono .ico, dibujado con la biblioteca estándar (sin Pillow ni logos externos)
def _distancia_a_segmento(x: float, y: float, a: Tuple[int, int], b: Tuple[int, int]) -> float:
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - (ax + t * dx), y - (ay + t * dy))


def _color_en(x: float, y: float):
    """Color RGBA del icono en un punto (coordenadas 0-1024)."""
    medio = GROSOR / 2
    if min(_distancia_a_segmento(x, y, CHEVRON[0], CHEVRON[1]), _distancia_a_segmento(x, y, CHEVRON[1], CHEVRON[2])) <= medio:
        return CORAL
    if _distancia_a_segmento(x, y, GUION[0], GUION[1]) <= medio:
        return CREMA
    dx = max(abs(x - 512) - (512 - RADIO_ESQUINA), 0)
    dy = max(abs(y - 512) - (512 - RADIO_ESQUINA), 0)
    return PETROLEO if dx * dx + dy * dy <= RADIO_ESQUINA ** 2 else None


def _dibujar(tam: int, sobremuestreo: int) -> bytes:
    """Píxeles RGBA (con filtro 0 por fila, listos para PNG) del icono a `tam` px."""
    filas = bytearray()
    paso = 1024 / (tam * sobremuestreo)
    for py in range(tam):
        filas.append(0)
        for px in range(tam):
            r = g = b = n = 0
            for sy in range(sobremuestreo):
                for sx in range(sobremuestreo):
                    c = _color_en((px * sobremuestreo + sx + 0.5) * paso, (py * sobremuestreo + sy + 0.5) * paso)
                    if c:
                        r, g, b, n = r + c[0], g + c[1], b + c[2], n + 1
            total = sobremuestreo * sobremuestreo
            filas += bytes((r // n, g // n, b // n, round(255 * n / total))) if n else b"\x00\x00\x00\x00"
    return bytes(filas)


def _png(tam: int, crudo: bytes) -> bytes:
    def trozo(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", tam, tam, 8, 6, 0, 0, 0)) + trozo(b"IDAT", zlib.compress(crudo, 9))
            + trozo(b"IEND", b""))


def generar_ico(ruta: Path) -> Path:
    """Escribe un .ico con varios tamaños (PNG dentro del .ico, válido desde Windows Vista)."""
    imagenes: List[Tuple[int, bytes]] = [(t, _png(t, _dibujar(t, 4 if t <= 64 else 2))) for t in (16, 32, 48, 64, 256)]
    cabecera = struct.pack("<HHH", 0, 1, len(imagenes))
    posicion = 6 + 16 * len(imagenes)
    entradas, datos = b"", b""
    for tam, png in imagenes:
        entradas += struct.pack("<BBBBHHII", tam % 256, tam % 256, 0, 0, 1, 32, len(png), posicion + len(datos))
        datos += png
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(cabecera + entradas + datos)
    return ruta


# ---------------------------------------------------------------------------
def _comprobar_requisitos() -> None:
    faltan = []
    for modulo, pip in (("PyInstaller", "pyinstaller"), ("pypdf", "pypdf")):
        try:
            __import__(modulo)
        except ImportError:
            faltan.append(pip)
    if faltan:
        raise SystemExit(f"Faltan {', '.join(faltan)}. Instálalos con:  pip install -e \".[build]\"")


def _pyinstaller(ico: Path) -> Path:
    destino = DIST / NOMBRE
    shutil.rmtree(destino, ignore_errors=True)
    orden = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--console", "--name", NOMBRE,
             "--distpath", str(DIST), "--workpath", str(BUILD / "pyinstaller"), "--specpath", str(BUILD),
             "--paths", str(RAIZ / "src"), "--collect-data", "filtro_junior", "--collect-submodules", "filtro_junior",
             "--hidden-import", "pypdf", "--hidden-import", "tkinter", "--hidden-import", "tkinter.filedialog",
             "--exclude-module", "numpy", "--exclude-module", "PIL", "--exclude-module", "matplotlib",
             "--exclude-module", "pytest", "--exclude-module", "IPython"]
    if PLATAFORMA == "windows":
        orden += ["--icon", str(ico)]
    orden.append(str(RAIZ / "scripts" / "lanzador.py"))
    print("Ejecutando PyInstaller…", flush=True)
    subprocess.run(orden, check=True, cwd=RAIZ)
    if not (destino / EJECUTABLE).is_file():
        raise SystemExit(f"PyInstaller no ha creado {destino / EJECUTABLE}.")
    return destino


def escribir_mensajes(destino: Path) -> Path:
    """`mensajes.md` generado desde `datos/mensajes.json`."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8", newline="\n") as f:
        f.write(generar_md())
    return destino


def _licencia_de_python() -> Path:
    """El LICENSE.txt de la instalación de Python que se empaqueta (en Windows incluye también Tcl/Tk y OpenSSL)."""
    for base in (Path(sys.base_prefix), Path(sysconfig.get_path("stdlib"))):
        ruta = base / "LICENSE.txt"
        if ruta.is_file():
            return ruta
    raise SystemExit("No encuentro el LICENSE.txt de Python: sin él no se puede distribuir el ejecutable.")


def _licencia_de(distribucion: str) -> Path:
    paquete = importlib.metadata.distribution(distribucion)
    for archivo in paquete.files or []:
        if archivo.name.upper().startswith(("LICENSE", "COPYING")):
            return Path(paquete.locate_file(archivo))
    raise SystemExit(f"No encuentro la licencia de {distribucion}: sin ella no se puede distribuir el ejecutable.")


def copiar_licencias(carpeta: Path) -> None:
    """LICENSE.txt (la de Filtro Junior) y licencias/ con las de lo que viaja dentro del ejecutable."""
    shutil.copyfile(RAIZ / "LICENSE", carpeta / "LICENSE.txt")
    destino = carpeta / "licencias"
    shutil.rmtree(destino, ignore_errors=True)
    destino.mkdir()
    for fuente in sorted((RAIZ / "src" / "filtro_junior" / "marca" / "fuentes").glob("OFL-*.txt")):
        shutil.copyfile(fuente, destino / fuente.name)
    shutil.copyfile(_licencia_de_python(), destino / "Python.txt")
    shutil.copyfile(_licencia_de("pypdf"), destino / "pypdf.txt")
    shutil.copyfile(_licencia_de("pyinstaller"), destino / "PyInstaller.txt")


def _completar(carpeta: Path) -> None:
    """LEEME.txt, licencias, plantillas/ y mi-candidatura/ vacía junto al ejecutable."""
    texto = texto_leeme(__version__, PLATAFORMA)
    if PLATAFORMA == "windows":
        (carpeta / "LEEME.txt").write_bytes(b"\xef\xbb\xbf" + texto.replace("\n", "\r\n").encode("utf-8"))
    else:
        with (carpeta / "LEEME.txt").open("w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        exe = carpeta / EJECUTABLE
        exe.chmod(exe.stat().st_mode | 0o755)
    copiar_licencias(carpeta)
    plantillas = carpeta / "plantillas"
    shutil.rmtree(plantillas, ignore_errors=True)
    shutil.copytree(RAIZ / "plantillas", plantillas)
    escribir_mensajes(plantillas / "mensajes.md")      # una sola fuente: datos/mensajes.json
    shutil.rmtree(carpeta / "mi-candidatura", ignore_errors=True)
    (carpeta / "mi-candidatura").mkdir()


def _comprobar_ejecutable(carpeta: Path) -> None:
    """El ejecutable arranca con un PATH sin Python ni git."""
    if PLATAFORMA == "windows":
        entorno = {"PATH": r"C:\Windows\System32;C:\Windows", "SystemRoot": os.environ.get("SystemRoot", r"C:\Windows")}
    else:
        entorno = {"PATH": "/usr/bin:/bin"}
    res = subprocess.run([str(carpeta / EJECUTABLE), "--version"], capture_output=True, text=True, env=entorno, timeout=120, encoding="utf-8")
    if res.returncode != 0 or __version__ not in res.stdout:
        raise SystemExit(f"El ejecutable no arranca con un PATH vacío:\n{res.stdout}\n{res.stderr}")
    print(f"Comprobado: {res.stdout.strip()}")


def _comprimir(carpeta: Path) -> Path:
    destino = DIST / f"{NOMBRE}-{__version__}-{PLATAFORMA}.zip"
    destino.unlink(missing_ok=True)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for ruta in sorted(carpeta.rglob("*")):
            nombre = f"{NOMBRE}/{ruta.relative_to(carpeta).as_posix()}"
            if ruta.is_dir():
                z.writestr(nombre + "/", "")
            else:
                z.write(ruta, nombre)
    return destino


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--solo-icono", action="store_true", help="solo genera build/icono.ico y termina")
    p.add_argument("--solo-mensajes", action="store_true", help="solo regenera plantillas/mensajes.md desde datos/mensajes.json y termina")
    args = p.parse_args()
    if args.solo_mensajes:
        print(f"Mensajes: {escribir_mensajes(RAIZ / 'plantillas' / 'mensajes.md')}")
        return 0
    ico = generar_ico(BUILD / "icono.ico")
    if args.solo_icono:
        print(f"Icono: {ico}")
        return 0
    _comprobar_requisitos()
    carpeta = _pyinstaller(ico)
    _completar(carpeta)
    _comprobar_ejecutable(carpeta)
    zip_final = _comprimir(carpeta)
    megas = zip_final.stat().st_size / 1_000_000
    print(f"\nListo: {zip_final} ({megas:.1f} MB)")
    if megas >= 40:
        print("AVISO: el zip pesa 40 MB o más.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
