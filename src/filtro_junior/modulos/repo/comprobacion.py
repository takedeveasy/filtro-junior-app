"""Registro de comprobaciones del módulo repo.

Cada comprobación recibe el `Repo` y devuelve un `Resultado`: una fracción de 0 a 1 de sus puntos, lo
que ha encontrado y, si hace falta, un consejo propio. Las que no aplican al stack devuelven ``None``
y no cuentan para la nota. Título, peso, textos, gravedad y esfuerzo viven en `datos/comprobaciones.json`.
"""

from __future__ import annotations

import re
from typing import Callable, Dict, List

from ...nucleo.modelo import Resultado  # noqa: F401  (se reexporta para las comprobaciones)
from .repo import Repo

# id con espacio de nombres ("repo.tests") -> función, en el orden de registro.
COMPROBACIONES: Dict[str, Callable[[Repo], Resultado]] = {}


def comprobacion(id: str):
    def deco(fn):
        if id in COMPROBACIONES:
            raise ValueError(f"Comprobación duplicada: {id}")
        COMPROBACIONES[id] = fn
        return fn
    return deco


# ---------------------------------------------------------------------------
# utilidades de README
def secciones(readme: str) -> List[str]:
    return [h.strip().lower() for h in re.findall(r"^#{1,6}\s+(.+)$", readme, re.M)]


def enlaces(readme: str) -> List[str]:
    md = re.findall(r"\]\((https?://[^)\s]+)\)", readme)
    crudos = re.findall(r"(?<![\(\"'])\bhttps?://[^\s)<>\"']+", readme)
    html = re.findall(r"href=[\"'](https?://[^\"']+)", readme)
    return md + crudos + html
