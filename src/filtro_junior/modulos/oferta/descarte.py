"""¿Es una oferta de programación? Lo comparten el buscador y el análisis de una oferta pegada a mano."""

from __future__ import annotations

import re
from typing import List

LINEAS_DE_CABECERA = 3     # además del título, las primeras líneas con contenido del anuncio


def _cabecera(titulo: str, texto: str) -> List[str]:
    lineas = [ln.strip() for ln in texto.splitlines() if ln.strip()][:LINEAS_DE_CABECERA]
    return [titulo] + lineas


def _buscar(terminos: List[str], cadena: str) -> str:
    from ..buscador.motor import _regex_titulo, plano  # aquí y no arriba: el buscador importa este paquete
    limpia = re.sub(r"/(?:a|as|o|os)\b", "", plano(cadena))
    for termino in terminos:
        clausulas = [_regex_titulo(alt.split("|")) for alt in termino.split("&")]
        encontradas = [cl.search(limpia) for cl in clausulas if cl is not None]
        if encontradas and all(encontradas):
            return f"No es un puesto de programación («{encontradas[0].group(0)}»)."
    return ""


def motivo(titulo: str, texto: str = "") -> str:
    """Por qué no es un puesto de programación (QA manual, preventa, comercial, soporte…), o '' si lo parece.

    El título se compara con todos los términos; las primeras líneas del anuncio, solo con los que no se prestan a confusión
    («soporte» aparece en muchas ofertas de desarrollo; «pruebas manuales» o «preventa» al principio, no)."""
    from ..buscador.motor import cfg
    c = cfg()
    encontrado = _buscar(c["no_es_desarrollo"], titulo)
    for linea in _cabecera("", texto)[1:]:
        encontrado = encontrado or _buscar(c["no_es_desarrollo_cuerpo"], linea)
    return encontrado
