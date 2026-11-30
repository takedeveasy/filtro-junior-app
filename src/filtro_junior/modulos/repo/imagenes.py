"""¿Una imagen del README es una captura de verdad? Descarta las diminutas y las de un solo color (solo biblioteca estándar)."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path
from typing import Optional
from urllib.parse import unquote

from ...nucleo import datos
from .repo import Repo

_CANALES = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else (b if pb <= pc else c)


def _png_de_un_color(contenido: bytes) -> Optional[bool]:
    """True si todos los píxeles son iguales, False si no, None si no se puede decidir (entrelazado, 16 bits, datos rotos…)."""
    if contenido[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos, ihdr, idat = 8, None, []
    while pos + 8 <= len(contenido):
        largo, tipo = struct.unpack(">I4s", contenido[pos:pos + 8])
        cuerpo = contenido[pos + 8:pos + 8 + largo]
        if tipo == b"IHDR":
            ihdr = cuerpo
        elif tipo == b"IDAT":
            idat.append(cuerpo)
        elif tipo == b"IEND":
            break
        pos += 12 + largo
    if not ihdr or len(ihdr) < 13 or not idat:
        return None
    ancho, alto, profundidad, color, _, _, entrelazado = struct.unpack(">IIBBBBB", ihdr[:13])
    if profundidad != 8 or entrelazado or color not in _CANALES or not ancho or not alto:
        return None
    canales = _CANALES[color]
    paso = ancho * canales
    try:
        crudo = zlib.decompressobj().decompress(b"".join(idat), (paso + 1) * alto + 1)
    except zlib.error:
        return None
    if len(crudo) < (paso + 1) * alto:
        return None
    anterior = bytearray(paso)
    primera: Optional[bytearray] = None
    for y in range(alto):
        filtro = crudo[y * (paso + 1)]
        fila = bytearray(crudo[y * (paso + 1) + 1:(y + 1) * (paso + 1)])
        for i in range(paso):
            izq = fila[i - canales] if i >= canales else 0
            arr = anterior[i]
            diag = anterior[i - canales] if i >= canales else 0
            if filtro == 1:
                fila[i] = (fila[i] + izq) & 255
            elif filtro == 2:
                fila[i] = (fila[i] + arr) & 255
            elif filtro == 3:
                fila[i] = (fila[i] + (izq + arr) // 2) & 255
            elif filtro == 4:
                fila[i] = (fila[i] + _paeth(izq, arr, diag)) & 255
            elif filtro != 0:
                return None
        if primera is None:
            primera = fila
            if bytes(fila) != bytes(fila[:canales]) * ancho:
                return False
        elif fila != primera:
            return False
        anterior = fila
    return True


def es_captura(repo: Repo, ref: str, base: str = "") -> bool:
    """Una imagen enlazada vale como captura salvo que sea un archivo del repo de trama que pese menos de 2 KB o tenga un solo color.
    Las remotas, los SVG y las que no se encuentran no se pueden juzgar y cuentan."""
    cfg = datos.cargar("demo_y_capturas")
    ref = unquote(ref.strip().split("#")[0].split("?")[0])
    if not ref or ref.startswith(("http://", "https://", "//", "data:")):
        return True
    ruta = ref.lstrip("/") if ref.startswith("/") else (Path(base) / ref).as_posix()
    partes = []
    for p in ruta.split("/"):
        if p == "..":
            if partes:
                partes.pop()
        elif p not in ("", "."):
            partes.append(p)
    ruta = "/".join(partes)
    if Path(ruta).suffix.lower().lstrip(".") not in cfg["extensiones_de_trama"]:
        return True
    peso = repo.tamano(ruta)
    if peso == 0 and not (repo.raiz / ruta).is_file():
        return True
    if peso < cfg["imagen_minima_bytes"]:
        return False
    if ruta.lower().endswith(".png") and peso <= cfg["imagen_maxima_a_decodificar"]:
        try:
            return _png_de_un_color((repo.raiz / ruta).read_bytes()) is not True
        except OSError:
            return True
    return True
