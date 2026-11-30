"""Afinidades: lo que pide la oferta y el CV no tiene, pero se parece a algo que el CV sí tiene (`datos/afinidades.json`). En sombra: no mueve el encaje."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List

from ...nucleo import datos


def afines(faltan: Iterable[str], niveles: Dict[str, str]) -> List[Dict[str, Any]]:
    """Para cada tecnología que falta, la del CV (demostrada antes que nombrada) que más se le parece y su factor. Las que no tienen pariente no salen."""
    tabla = datos.afinidades()
    salida: List[Dict[str, Any]] = []
    for pedida in faltan:
        candidatas = [(factor, niveles[tengo] == "demostrado", tengo) for tengo, destinos in tabla.items()
                      if tengo in niveles and (factor := destinos.get(pedida))]
        if candidatas:
            factor, demostrada, tengo = max(candidatas)
            salida.append({"requisito": pedida, "tienes": tengo, "factor": factor, "demostrada": demostrada})
    return salida
