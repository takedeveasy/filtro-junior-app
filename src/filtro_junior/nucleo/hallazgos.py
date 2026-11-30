"""Construcción de un `Hallazgo` a partir de lo que devuelve una comprobación y de su entrada en los datos."""

from __future__ import annotations

from . import datos
from .modelo import Hallazgo, Resultado


def construir(id: str, modulo: str, resultado: Resultado) -> Hallazgo:
    """Une el `Resultado` (lo encontrado) con los textos, el peso, la gravedad y el esfuerzo de `datos/comprobaciones.json`."""
    d = datos.comprobaciones()[id]
    h = Hallazgo(
        id=id, modulo=modulo, categoria=d["categoria"], titulo=d["titulo"], peso=d["peso"] if resultado.peso is None else resultado.peso, fraccion=resultado.fraccion,
        detalle=resultado.detalle, por_que=d["por_que"], como=resultado.como or d["como"], evidencia=list(resultado.evidencia),
        gravedad="media" if resultado.critico is False and d["gravedad"] == "critica" else d["gravedad"], esfuerzo=d["esfuerzo"], ejemplo=resultado.ejemplo or d.get("ejemplo", ""),
    )
    # Solo activa el tope si es crítica por naturaleza, no está bien y el caso concreto no la rebaja.
    h.critico = bool(d["critico"]) and h.estado in ("falla", "parcial") and resultado.critico is not False
    return h
