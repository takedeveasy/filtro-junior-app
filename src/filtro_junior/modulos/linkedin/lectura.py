"""Lectura del export oficial de LinkedIn («Obtener una copia de tus datos»): un zip o una carpeta con CSV.

Privacidad: solo se abren los siete archivos de `datos/linkedin.json` (Profile, Positions, Education, Skills, Projects, Certifications
y Languages). Cualquier otro (Connections.csv, messages.csv, Invitations.csv…) no se abre nunca: ni siquiera se lee su contenido.
"""

from __future__ import annotations

import csv
import io
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Dict, List, Optional, Tuple

from ...nucleo import datos


class ErrorLinkedIn(RuntimeError):
    """El export no se puede leer; el mensaje dice qué falla y cómo conseguir el archivo correcto."""


@dataclass
class Export:
    """Las filas de cada CSV permitido, con las columnas por nombre (en minúsculas) y no por posición."""

    tablas: Dict[str, List[Dict[str, str]]] = field(default_factory=dict)   # «Profile.csv» -> filas
    origen: str = ""

    def hay(self, archivo: str) -> bool:
        return archivo in self.tablas

    def filas(self, archivo: str) -> List[Dict[str, str]]:
        return self.tablas.get(archivo, [])

    @property
    def leidos(self) -> List[str]:
        return [a for a in datos.linkedin()["archivos"] if a in self.tablas]

    @property
    def faltan(self) -> List[str]:
        return [a for a in datos.linkedin()["archivos"] if a not in self.tablas]

    def perfil(self) -> Dict[str, str]:
        filas = self.filas("Profile.csv")
        return filas[0] if filas else {}


def permitidos() -> Dict[str, str]:
    """nombre en minúsculas -> nombre canónico de cada archivo que se puede leer."""
    return {a.lower(): a for a in datos.linkedin()["archivos"]}


def _nombre_permitido(nombre: str) -> Optional[str]:
    """El nombre canónico si el archivo (solo su nombre, sin carpetas) es uno de los siete permitidos."""
    base = PurePosixPath(nombre.replace("\\", "/")).name
    return permitidos().get(base.lower())


def _campo(texto: str) -> str:
    return re.sub(r"\s+", " ", texto.strip().lower())


def leer_csv(contenido: bytes, archivo: str) -> Optional[List[Dict[str, str]]]:
    """Filas de un CSV del export: ignora BOM, mayúsculas y las líneas «Notes:» (o cualquier texto) antes de la cabecera.

    Devuelve None si no encuentra la cabecera: el archivo no es el que se esperaba y se trata como si faltara.
    """
    # Sin bytes nulos: el csv de Python 3.9 y 3.10 se para en ellos («line contains NUL»).
    texto = contenido.decode("utf-8-sig", errors="replace").replace("\x00", "")
    filas = list(csv.reader(io.StringIO(texto)))
    esperadas = set(datos.linkedin()["columnas"][archivo])
    inicio = next((i for i, f in enumerate(filas) if esperadas & {_campo(c) for c in f}), None)
    if inicio is None:
        return None
    cabecera = [_campo(c) for c in filas[inicio]]
    salida: List[Dict[str, str]] = []
    for celdas in filas[inicio + 1:]:
        if not any(c.strip() for c in celdas):
            continue
        salida.append({nombre: (celdas[i].strip() if i < len(celdas) else "") for i, nombre in enumerate(cabecera) if nombre})
    return salida


def _desde_contenidos(contenidos: Dict[str, bytes], origen: str) -> Export:
    ex = Export(origen=origen)
    for archivo, crudo in contenidos.items():
        filas = leer_csv(crudo, archivo)
        if filas is not None:
            ex.tablas[archivo] = filas
    if not ex.tablas:
        raise ErrorLinkedIn(
            f"En «{origen}» no encuentro ninguno de los archivos que necesito ({', '.join(datos.linkedin()['archivos'])}). "
            "¿Es el export de LinkedIn? " + datos.linkedin()["como_pedir_el_export"])
    return ex


def leer_zip(ruta: Path) -> Export:
    """Lee solo los CSV permitidos de un zip; el resto de miembros no se abren."""
    limite = int(datos.linkedin()["max_bytes_por_archivo"])
    contenidos: Dict[str, bytes] = {}
    try:
        with zipfile.ZipFile(ruta) as z:
            for info in z.infolist():
                canonico = _nombre_permitido(info.filename) if not info.is_dir() else None
                if canonico is None or canonico in contenidos:
                    continue
                if info.file_size > limite:
                    raise ErrorLinkedIn(f"«{info.filename}» pesa demasiado para ser un archivo del export de LinkedIn.")
                contenidos[canonico] = z.read(info)
    except zipfile.BadZipFile:
        raise ErrorLinkedIn(f"«{ruta.name}» no es un zip válido. Descárgalo de nuevo desde LinkedIn: " + datos.linkedin()["como_pedir_el_export"]) from None
    except OSError as exc:
        raise ErrorLinkedIn(f"No puedo leer «{ruta}» ({exc.strerror or exc}).") from None
    return _desde_contenidos(contenidos, ruta.name)


def _contenidos_de_carpeta(ruta: Path) -> Dict[str, bytes]:
    contenidos: Dict[str, bytes] = {}
    try:
        candidatas: List[Path] = [ruta] + sorted(p for p in ruta.iterdir() if p.is_dir())
        for carpeta in candidatas:
            for p in sorted(carpeta.iterdir()):
                canonico = _nombre_permitido(p.name) if p.is_file() else None
                if canonico and canonico not in contenidos:
                    contenidos[canonico] = p.read_bytes()
    except OSError as exc:
        raise ErrorLinkedIn(f"No puedo leer la carpeta «{ruta}» ({exc.strerror or exc}).") from None
    return contenidos


def leer_carpeta(ruta: Path) -> Export:
    """Lee solo los CSV permitidos de una carpeta (también si el export está en una subcarpeta del primer nivel)."""
    return _desde_contenidos(_contenidos_de_carpeta(ruta), ruta.name)


def leer(ruta: Path) -> Export:
    """El export de LinkedIn como zip o como carpeta."""
    if ruta.is_dir():
        return leer_carpeta(ruta)
    if not ruta.is_file():
        raise ErrorLinkedIn(f"No encuentro «{ruta}». Pasa el zip que te envía LinkedIn o la carpeta donde lo has descomprimido. "
                            + datos.linkedin()["como_pedir_el_export"])
    if ruta.suffix.lower() != ".zip":
        raise ErrorLinkedIn(f"«{ruta.name}» no es un .zip ni una carpeta. Pasa el zip que te envía LinkedIn. " + datos.linkedin()["como_pedir_el_export"])
    return leer_zip(ruta)


def extraer_zip(contenido: bytes, destino: Path) -> List[str]:
    """Extrae del zip solo los siete CSV permitidos a `destino/`, con su nombre canónico (nunca el de la ruta del zip).

    Así una ruta como `../Profile.csv` o `a/b/../../x.csv` no puede escribir fuera de `destino`. El zip no se guarda.
    Devuelve los archivos extraídos.
    """
    limite = int(datos.linkedin()["max_bytes_por_archivo"])
    hechos: List[str] = []
    try:
        with zipfile.ZipFile(io.BytesIO(contenido)) as z:
            for info in z.infolist():
                canonico = _nombre_permitido(info.filename) if not info.is_dir() else None
                if canonico is None or canonico in hechos:
                    continue
                if info.file_size > limite:
                    raise ErrorLinkedIn(f"«{info.filename}» pesa demasiado para ser un archivo del export de LinkedIn.")
                destino.mkdir(parents=True, exist_ok=True)
                (destino / canonico).write_bytes(z.read(info))
                hechos.append(canonico)
    except zipfile.BadZipFile:
        raise ErrorLinkedIn("El archivo no es un zip válido. Descárgalo de nuevo desde LinkedIn: " + datos.linkedin()["como_pedir_el_export"]) from None
    if not hechos:
        raise ErrorLinkedIn("En el zip no hay ninguno de los archivos que necesito (" + ", ".join(datos.linkedin()["archivos"]) + "). "
                            "¿Es el export de LinkedIn? " + datos.linkedin()["como_pedir_el_export"])
    return hechos


def guardar_export(ruta: Path, destino: Path) -> List[str]:
    """Guarda en `destino/` los CSV permitidos de un export (zip o carpeta), como hace el panel, y borra los de un export anterior que no vengan ahora.

    No guarda el zip ni nada que no sea de los siete archivos. Devuelve los archivos guardados.
    """
    if ruta.is_dir():
        if ruta.resolve() == destino.resolve():
            return [a for a in datos.linkedin()["archivos"] if (destino / a).is_file()]
        hechos = []
        for archivo, crudo in _contenidos_de_carpeta(ruta).items():
            destino.mkdir(parents=True, exist_ok=True)
            (destino / archivo).write_bytes(crudo)
            hechos.append(archivo)
    else:
        try:
            hechos = extraer_zip(ruta.read_bytes(), destino)
        except OSError as exc:
            raise ErrorLinkedIn(f"No puedo leer «{ruta}» ({exc.strerror or exc}).") from None
    for viejo in destino.glob("*.csv"):
        if viejo.name not in hechos:
            viejo.unlink()
    return hechos


def hay_export(carpeta: Path) -> bool:
    """¿Hay algún CSV permitido en esta carpeta (la de `mi-candidatura/linkedin/`)?"""
    return carpeta.is_dir() and any((carpeta / a).is_file() for a in datos.linkedin()["archivos"])


# ---------------------------------------------------------------------------
# Fechas y textos
def _sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def normalizar(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _sin_acentos(texto.lower())).strip()


def parsear_fecha(texto: str) -> Optional[Tuple[int, Optional[int]]]:
    """(año, mes) de las fechas del export: «Mar 2024», «2024-03», «03/2024», «Mar 15, 2024», «15 marzo 2024», «2024»…"""
    t = _sin_acentos(str(texto).strip().lower())
    if not t:
        return None
    m = re.search(r"(?<!\d)((?:19|20)\d{2})(?!\d)", t)
    if not m:
        return None
    año = int(m.group(1))
    meses = datos.linkedin()["meses"]
    for palabra in re.findall(r"[a-z]+", t):
        if palabra in meses:
            return año, int(meses[palabra])
    numerico = re.search(r"(?<!\d)(\d{1,2})[/.-]((?:19|20)\d{2})|((?:19|20)\d{2})[/.-](\d{1,2})(?!\d)", t)
    if numerico:
        mes = int(numerico.group(1) or numerico.group(4))
        if 1 <= mes <= 12:
            return año, mes
    return año, None
