"""División fija entrenamiento/evaluación, estable aunque se añadan ejemplos.

Orden de preferencia: los textos propios (`origen: "propio"`) siempre a evaluación; si la fila trae `particion` (por plantilla, la fija
`generar.py`), esa; si no, 20 % por hash del texto.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Iterable, List, Set, Tuple, Union


def es_evaluacion(fila: Union[dict, str]) -> bool:
    if isinstance(fila, str):
        fila = {"texto": fila}
    if fila.get("origen") == "propio":
        return True
    if fila.get("particion") in ("entreno", "entrenamiento", "evaluacion"):
        return fila["particion"] == "evaluacion"
    return int(hashlib.sha256(fila["texto"].encode("utf-8")).hexdigest(), 16) % 5 == 0


def _huella(texto: str) -> str:
    """Texto sin tildes, cifras ni signos: dos frases que solo cambian en un número o una coma son la misma."""
    plano = unicodedata.normalize("NFKD", texto.lower())
    plano = "".join(c for c in plano if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z]+", plano))


def _arranque(texto: str) -> str:
    """Las cuatro primeras palabras: dos textos que empiezan igual suelen venir de la misma plantilla aunque cambie el resto."""
    return " ".join(_huella(texto).split()[:4])


def dividir(filas: Iterable[dict]) -> Tuple[List[dict], List[dict]]:
    """(entreno, evaluacion). Del entreno se quitan, para que no se cuele por la puerta de atrás: las casi copias de un texto de
    evaluación, los que empiezan con las mismas cuatro palabras que uno de evaluación (misma plantilla) y los duplicados entre sí."""
    entreno, evaluacion = [], []
    for f in filas:
        (evaluacion if es_evaluacion(f) else entreno).append(f)
    vistas: Set[str] = {_huella(f["texto"]) for f in evaluacion}
    arranques: Set[str] = {_arranque(f["texto"]) for f in evaluacion}
    limpio = []
    for f in entreno:
        h = _huella(f["texto"])
        if h in vistas or _arranque(f["texto"]) in arranques:
            continue
        vistas.add(h)      # el segundo igual al primero se descarta
        limpio.append(f)
    return limpio, evaluacion
