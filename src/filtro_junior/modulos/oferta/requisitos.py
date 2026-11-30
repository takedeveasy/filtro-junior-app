"""Lee una oferta y clasifica las tecnologías que pide: imprescindibles, deseables o sin clasificar.

La oferta se divide en frases y líneas. Un encabezado o marcador («Requisitos», «Se valorará»…, en `datos/oferta.json`)
fija la clase de lo que viene después hasta que otro encabezado la cambia; fuera de un bloque reconocible, las
tecnologías quedan «sin clasificar» (cuentan como deseables).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Dict, List, Optional, Pattern, Tuple

from ...nucleo import datos

CLASES = ("imprescindible", "deseable", "sin-clasificar")
INICIO_DE_LINEA = re.compile(r"^[\s\-–—•·▪◦*#>✓✔☑→➤●■□|_]+")
LISTA_NUMERADA = re.compile(r"^\d+[.)]\s+")
SEPARADOR_O = re.compile(r"\s*,?\s*(?:o|u|or)\s+(?:bien\s+)?", re.I)
SEPARADOR_COMA = re.compile(r"\s*,\s*")
FIN_DE_FRASE = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])")


@dataclass
class Requisito:
    tecnologia: str
    clase: str                 # imprescindible | deseable | sin-clasificar
    linea: str = ""            # la frase de la oferta donde aparece con esa clase
    menciones: int = 1
    alternativas: List[str] = field(default_factory=list)   # «Java o Kotlin»: con cualquiera de ellas se cumple el requisito


@lru_cache(maxsize=None)
def _marcadores() -> Dict[str, Tuple[Pattern[str], Pattern[str]]]:
    """clase -> (marcador al inicio de la frase, marcador en cualquier sitio de una frase corta)."""
    d = datos.oferta()["marcadores"]
    salida = {}
    for clase, expresiones in d.items():
        alt = "|".join(expresiones)
        salida[clase] = (re.compile(rf"^(?:{alt})\b", re.I), re.compile(rf"\b(?:{alt})\b", re.I))
    return salida


APRENDER = re.compile(r"ganas\s+de\s+aprend|dispuest[oa]\s+a\s+aprend|willing(?:ness)?\s+to\s+learn|eager\s+to\s+learn|a\s+aprender", re.I)


@lru_cache(maxsize=None)
def _parentesis() -> Dict[str, Pattern[str]]:
    return {clase: re.compile(rx, re.I) for clase, rx in datos.oferta()["parentesis"].items()}


@lru_cache(maxsize=None)
def _otros() -> Pattern[str]:
    return re.compile(r"^(?:" + "|".join(datos.oferta()["otros_encabezados"]) + r")\b", re.I)


def limpiar(linea: str) -> str:
    """La frase sin viñetas, numeración ni negritas de Markdown."""
    s = INICIO_DE_LINEA.sub("", linea.strip())
    s = LISTA_NUMERADA.sub("", s)
    return s.replace("**", "").replace("__", "").strip()


def unidades(texto: str) -> List[str]:
    """Líneas de la oferta partidas en frases, sin vacíos."""
    salida: List[str] = []
    for linea in texto.splitlines():
        for frase in FIN_DE_FRASE.split(linea):
            frase = limpiar(frase)
            if frase:
                salida.append(frase)
    return salida


def _marcador(unidad: str, tiene_tecnologias: bool) -> Optional[Tuple[str, bool]]:
    """(clase, persistente) si la frase lleva un marcador de imprescindible o deseable."""
    corta = len(unidad) <= int(datos.oferta()["max_encabezado"])
    marcadores = _marcadores()
    if corta:
        # En un encabezado corto manda lo más suave: «Requisitos deseables» es deseable.
        for clase in ("deseable", "imprescindible"):
            inicio, cualquiera = marcadores[clase]
            if cualquiera.search(unidad):
                return clase, bool(inicio.search(unidad)) or not tiene_tecnologias
        return None
    for clase in ("deseable", "imprescindible"):
        if marcadores[clase][0].search(unidad):
            return clase, True
    return None


def _es_otro_encabezado(unidad: str) -> bool:
    if not _otros().search(unidad):
        return False
    return len(unidad) <= int(datos.oferta()["max_encabezado"]) or ":" in unidad[:45]


@lru_cache(maxsize=None)
def _negacion() -> Tuple[Pattern[str], Pattern[str]]:
    d = datos.oferta()["negacion"]
    return re.compile(d["corte"], re.I), re.compile(d["patron"], re.I)


def _negada(unidad: str, inicio: int) -> bool:
    """«Kotlin (no Java)», «no buscamos perfiles PHP», «sin Python»: la tecnología se nombra para descartarla."""
    corte, patron = _negacion()
    prefijo = unidad[:inicio]
    ultimo = None
    for ultimo in corte.finditer(prefijo):
        pass
    return bool(patron.search(prefijo[ultimo.end():] if ultimo else prefijo))


def _spans(unidad: str) -> List[Tuple[int, int, str]]:
    """(inicio, fin, tecnología) de cada tecnología que la frase pide, sin enlaces ni las que descarta."""
    unidad = datos.sin_enlaces(unidad)
    spans = [(m.start(), m.end(), nombre) for nombre, rx in datos.tecnologias().items() for m in [rx.search(unidad)] if m]
    return sorted(s for s in spans if not _negada(unidad, s[0]))


def _tecnologias_en(unidad: str) -> List[str]:
    """Tecnologías de una frase en el orden en que aparecen."""
    return [nombre for _, _, nombre in _spans(unidad)]


def _grupos_en(unidad: str) -> List[List[str]]:
    """Tecnologías de la frase agrupadas: «Java, Python o Go» es un grupo de alternativas; «Java, Python y Go», tres sueltas."""
    unidad = datos.sin_enlaces(unidad)
    spans = _spans(unidad)
    grupos: List[List[str]] = []
    cadena: List[str] = []
    con_o = False

    def cerrar() -> None:
        if cadena:
            grupos.extend([list(cadena)] if con_o else [[t] for t in cadena])

    previo_fin = 0
    for inicio, fin, nombre in spans:
        entre = unidad[previo_fin:inicio]
        if cadena and SEPARADOR_O.fullmatch(entre):
            con_o = True
        elif cadena and SEPARADOR_COMA.fullmatch(entre) and not con_o:
            pass     # «Java, Python…»: la lista sigue
        else:
            cerrar()     # «Docker, Terraform o Ansible, Linux»: tras la «o» y una coma empieza otro requisito
            cadena, con_o = [], False
        cadena.append(nombre)
        previo_fin = fin
    cerrar()
    return grupos


def clasificar(texto: str) -> List[Requisito]:
    """Tecnologías de la oferta con su clase, de más a menos importantes."""
    bloque = "sin-clasificar"
    halladas: Dict[str, Requisito] = {}
    orden: Dict[str, int] = {}
    for unidad in unidades(texto):
        grupos = _grupos_en(unidad)
        tecnologias = [t for g in grupos for t in g]
        clase = bloque
        parentesis = _parentesis()
        if tecnologias and (parentesis["deseable"].search(unidad) or APRENDER.search(unidad)):
            clase = "deseable"      # «familiaridad con TypeScript o ganas de aprenderlo»: se valora, no se exige
        elif tecnologias and parentesis["imprescindible"].search(unidad):
            clase = "imprescindible"
        else:
            marca = _marcador(unidad, bool(tecnologias))
            if marca:
                clase = marca[0]
                if marca[1]:
                    bloque = marca[0]
            elif _es_otro_encabezado(unidad):
                bloque = clase = "sin-clasificar"
        for t, *otras in grupos:
            previo = halladas.get(t)
            if previo is None:
                halladas[t] = Requisito(t, clase, unidad[:160], alternativas=otras)
                orden[t] = len(orden)
                continue
            previo.menciones += 1
            previo.alternativas += [o for o in otras if o not in previo.alternativas]
            if CLASES.index(clase) < CLASES.index(previo.clase):
                previo.clase, previo.linea = clase, unidad[:160]
    # Primero los imprescindibles; deseables y sin clasificar pesan igual, así que van juntos por menciones y orden de aparición.
    return sorted(halladas.values(), key=lambda r: (r.clase != "imprescindible", -r.menciones, orden[r.tecnologia]))
