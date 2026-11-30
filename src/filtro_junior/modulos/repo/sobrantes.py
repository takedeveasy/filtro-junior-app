"""Archivos que sobran en un repo (.DS_Store, Thumbs.db, «copia de…», «… (1)»): solo informan, no puntúan."""

from __future__ import annotations

import re
from typing import Dict, List

from ...nucleo import datos
from .repo import Repo


def archivos_que_sobran(repo: Repo) -> List[Dict[str, str]]:
    """[{archivo, motivo}] de los archivos del repo que no son parte del proyecto, por orden de ruta."""
    cfg = datos.cargar("archivos_sobrantes")
    patrones = [(motivo, re.compile(rx, re.I)) for motivo, rx in cfg["patrones"].items()]
    salida: List[Dict[str, str]] = []
    for archivo in sorted(repo.archivos):
        for motivo, rx in patrones:
            if rx.search(archivo):
                salida.append({"archivo": archivo, "motivo": cfg["motivos"][motivo]})
                break
    return salida


def aviso(sobran: List[Dict[str, str]]) -> str:
    """La frase del informe ('' si no sobra ninguno); lista los primeros y cuenta el resto."""
    if not sobran:
        return ""
    cfg = datos.cargar("archivos_sobrantes")
    tope = int(cfg["max_listados"])
    nombres = [s["archivo"] for s in sobran[:tope]]
    lista = ", ".join(nombres) + (f" y {len(sobran) - tope} más" if len(sobran) > tope else "")
    return cfg["aviso"].format(n=len(sobran), lista=lista, consejo=cfg["consejo"])
