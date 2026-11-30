"""Carga de los ficheros de datos (`datos/*.json`): textos, pesos, notas y diccionarios."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib import resources
from typing import Any, Dict, FrozenSet, List, Pattern


def leer_recurso(ruta: str) -> bytes:
    """Lee un archivo del paquete (datos/, marca/…), también si está instalado dentro de un zip."""
    recurso = resources.files("filtro_junior")
    for parte in ruta.split("/"):
        recurso = recurso.joinpath(parte)
    return recurso.read_bytes()


@lru_cache(maxsize=None)
def cargar(nombre: str) -> Any:
    """Contenido de `datos/<nombre>.json`."""
    return json.loads(leer_recurso(f"datos/{nombre}.json").decode("utf-8"))


def comprobaciones() -> Dict[str, Dict[str, Any]]:
    return cargar("comprobaciones")["comprobaciones"]


def categorias(modulo: str) -> Dict[str, str]:
    """id -> nombre de las categorías de un módulo, en orden."""
    return {c["id"]: c["nombre"] for c in cargar("comprobaciones")["categorias_" + modulo]}


def tramos_de_nota() -> List[Dict[str, Any]]:
    return cargar("notas")["tramos"]


def tope_secretos() -> int:
    return int(cargar("notas")["tope_secretos"])


def plan() -> Dict[str, Any]:
    """Configuración del plan: horas por esfuerzo, pesos de las áreas, formaciones admitidas…"""
    return cargar("plan")


def resumenes_plan() -> Dict[str, str]:
    """letra -> resumen propio del plan."""
    return cargar("notas")["plan"]


def tipos_repo() -> Dict[str, Dict[str, Any]]:
    return cargar("tipos_repo")


def columnas_tracker() -> List[str]:
    return list(cargar("tracker")["columnas"])


@lru_cache(maxsize=None)
def tecnologias() -> Dict[str, Pattern[str]]:
    """Nombre visible -> expresión regular compilada, en el orden del diccionario."""
    return {nombre: re.compile(rx, re.IGNORECASE) for nombre, rx in cargar("tecnologias").items()}


def encontrar_tecnologias(texto: str) -> List[str]:
    """Tecnologías del diccionario que aparecen en el texto, en el orden del diccionario."""
    return [nombre for nombre, rx in tecnologias().items() if rx.search(texto)]


_DOMINIOS = r"com|es|io|dev|app|org|me|site|page"      # sin .net: «ASP.NET» no es un enlace
ENLACE = re.compile(rf"https?://\S+|\bwww\.\S+|\b[\w-]+\.(?:{_DOMINIOS})(?:/\S*)?\b", re.I)


def sin_enlaces(texto: str) -> str:
    """El texto con cada enlace o dominio cambiado por espacios (misma longitud, así las posiciones no se mueven)."""
    return ENLACE.sub(lambda m: " " * len(m.group(0)), texto)


def encontrar_tecnologias_sin_enlaces(texto: str) -> List[str]:
    """Como `encontrar_tecnologias`, pero el nombre de un usuario o de un repo en una URL no es una tecnología (github.com ≠ Git)."""
    return encontrar_tecnologias(sin_enlaces(texto))


def oferta() -> Dict[str, Any]:
    """Marcadores, pesos y textos para leer una oferta (`datos/oferta.json`)."""
    return cargar("oferta")


def senales_oferta() -> Dict[str, Any]:
    """Señales de la radiografía de una oferta (`datos/senales_oferta.json`)."""
    return cargar("senales_oferta")


@lru_cache(maxsize=None)
def implicaciones() -> Dict[str, FrozenSet[str]]:
    """Tecnología -> todas las que cubre si se demuestra (en cadena: Next.js cubre React y JavaScript)."""
    reglas = cargar("implicaciones")["reglas"]
    cierre: Dict[str, FrozenSet[str]] = {}
    for origen in reglas:
        vistas: List[str] = []
        pendientes = list(reglas[origen])
        while pendientes:
            t = pendientes.pop()
            if t not in vistas and t != origen:
                vistas.append(t)
                pendientes.extend(reglas.get(t, []))
        cierre[origen] = frozenset(vistas)
    return cierre


def cubiertas_por(tecnologias: Any) -> FrozenSet[str]:
    """Tecnologías que quedan cubiertas, por implicación, al demostrar las dadas (sin incluir las propias)."""
    salida = set()
    for t in tecnologias:
        salida |= implicaciones().get(t, frozenset())
    return frozenset(salida)


def coherencia() -> Dict[str, Any]:
    """Qué afirma un CV y cómo se comprueba en un repo (`datos/coherencia.json`)."""
    return cargar("coherencia")


def etiquetas(modulo: str) -> Dict[str, str]:
    """letra -> etiqueta propia de un módulo (oferta, coherencia) en lugar de la genérica del tramo."""
    return cargar("notas")["etiquetas"][modulo]


def ats() -> Dict[str, Any]:
    """Umbrales del texto oculto y secciones de la vista ATS (`datos/ats.json`)."""
    return cargar("ats")


def mensajes() -> Dict[str, Any]:
    """Los mensajes para cada momento de la búsqueda y las variables con que se rellenan (`datos/mensajes.json`)."""
    return cargar("mensajes")


def seguimiento() -> Dict[str, Any]:
    """Estados de una candidatura, plazos de «Esta semana» y mensaje de cada estado (`datos/seguimiento.json`)."""
    return cargar("seguimiento")


def linkedin() -> Dict[str, Any]:
    """Archivos del export de LinkedIn que se leen, frases vacías y textos de las propuestas (`datos/linkedin.json`)."""
    return cargar("linkedin")


def entrevista() -> Dict[str, Any]:
    """Plantillas de preguntas de entrevista (`datos/entrevista.json`)."""
    return cargar("entrevista")


def demanda() -> Dict[str, Any]:
    """Umbrales y textos del mapa de demanda (`datos/demanda.json`)."""
    return cargar("demanda")


def inteligencia() -> Dict[str, Any]:
    """Interruptores y umbrales de los analizadores nuevos (`datos/inteligencia.json`): `sombra` se calcula y se enseña; `puntua` cuenta para la nota."""
    return cargar("inteligencia")


def lexico() -> Dict[str, Any]:
    """Verbos de acción, unidades de cifra y palabras vacías de los analizadores de texto (`datos/lexico.json`). Cada entrada es un trozo de expresión regular."""
    return cargar("lexico")


@lru_cache(maxsize=None)
def afinidades() -> Dict[str, Dict[str, float]]:
    """Tecnología que tiene el CV -> {tecnología que pide la oferta: factor} (`datos/afinidades.json`). Las simétricas valen en los dos sentidos."""
    salida: Dict[str, Dict[str, float]] = {}
    for par in cargar("afinidades")["pares"]:
        salida.setdefault(par["a"], {})[par["b"]] = float(par["factor"])
        if par.get("sentido") != "ida":
            salida.setdefault(par["b"], {})[par["a"]] = float(par["factor"])
    return salida


def analisis_profundo() -> Dict[str, Any]:
    """Rúbricas, instrucciones del prompt, límites y esquema de «Análisis profundo con tu IA» (`datos/analisis_profundo.json`)."""
    return cargar("analisis_profundo")
