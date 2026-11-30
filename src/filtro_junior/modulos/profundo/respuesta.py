"""Lee la respuesta que la persona pega del chat de su IA.

Es **texto no fiable**: aquí solo se extrae, se valida y se recorta; nunca se ejecuta, se evalúa ni se usa como ruta. Quien lo pinte
(HTML, panel) lo escapa siempre. Los campos desconocidos se descartan. La respuesta no cambia la nota.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ...nucleo import datos

BLOQUE = re.compile(r"```(?:json|JSON)?\s*(\{.*?\})\s*```", re.S)
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]")      # control y mitades de par suplente (no se pueden guardar en UTF-8)
MAX_INTENTOS = 200      # llaves «{» probadas con texto alrededor: cada fallo de json cuenta saltos de línea sobre todo el texto, así que sin tope sería cuadrático


class ErrorRespuesta(ValueError):
    """La respuesta no se puede usar; el mensaje dice por qué y cómo arreglarlo, sin traceback."""


@dataclass
class Opinion:
    tipo: str
    puntos_fuertes: List[str] = field(default_factory=list)
    mejoras: List[Dict[str, str]] = field(default_factory=list)
    reescrituras: List[Dict[str, str]] = field(default_factory=list)

    def a_dict(self) -> Dict[str, Any]:
        return {"esquema": 1, "tipo": self.tipo, "puntos_fuertes": self.puntos_fuertes, "mejoras": self.mejoras, "reescrituras": self.reescrituras}


def _error(clave: str, **valores: str) -> ErrorRespuesta:
    return ErrorRespuesta(datos.analisis_profundo()["opinion"]["errores"][clave].format(**valores))


def _candidatos(texto: str) -> List[str]:
    """Posibles bloques JSON: el texto entero, los bloques ```json y cualquier objeto `{…}` que se pueda leer con texto alrededor."""
    salida = [texto.strip()]
    salida += [m.group(1) for m in BLOQUE.finditer(texto)]
    decodificador = json.JSONDecoder()
    for intento, m in enumerate(re.finditer(r"\{", texto)):
        if intento >= MAX_INTENTOS:
            break
        try:
            _, fin = decodificador.raw_decode(texto, m.start())
        except (ValueError, RecursionError):
            continue
        salida.append(texto[m.start():fin])
    return salida


def _extraer(texto: str) -> Dict[str, Any]:
    hubo_json = False
    for candidato in _candidatos(texto):
        try:
            valor = json.loads(candidato)
        except (ValueError, RecursionError):
            continue
        hubo_json = hubo_json or isinstance(valor, (dict, list))
        if isinstance(valor, dict) and ("puntos_fuertes" in valor or "mejoras" in valor or "reescrituras" in valor):
            return valor
    raise _error("esquema" if hubo_json else "no_json")


def _texto(valor: Any, largo: int) -> str:
    """Una cadena limpia y recortada; lo que no sea texto se descarta (vacío)."""
    if not isinstance(valor, str):
        return ""
    limpio = CONTROL.sub("", valor).strip()
    return limpio if len(limpio) <= largo else limpio[: largo - 1].rstrip() + "…"


def _filas(valor: Any, campos: Dict[str, int], maximo: int) -> List[Dict[str, str]]:
    if not isinstance(valor, list):
        return []
    salida = []
    for fila in valor:
        if not isinstance(fila, dict):
            continue
        limpia = {c: _texto(fila.get(c), largo) for c, largo in campos.items()}      # los campos desconocidos no pasan
        if all(limpia.values()):
            salida.append(limpia)
        if len(salida) >= maximo:
            break
    return salida


def leer(texto: str, tipo: str) -> Opinion:
    """`Opinion` validada y recortada a los límites de `datos/analisis_profundo.json`. `ErrorRespuesta` si no se puede usar."""
    if not (texto or "").strip():
        raise _error("vacia")
    cfg = datos.analisis_profundo()
    if tipo not in cfg["tipos"]:
        raise ValueError(f"Tipo desconocido: {tipo}.")
    crudo = _extraer(texto)
    otro: Optional[Any] = crudo.get("tipo")
    if otro is not None and otro != tipo:
        raise _error("tipo", tipo=_texto(otro, 20) or "?", esperado=tipo)
    lim = cfg["limites"]
    fuertes = crudo.get("puntos_fuertes")
    puntos = [t for t in (_texto(x, lim["puntos_fuertes"]["largo"]) for x in (fuertes if isinstance(fuertes, list) else [])) if t][: lim["puntos_fuertes"]["max"]]
    mejoras = _filas(crudo.get("mejoras"), {c: lim["mejoras"][c] for c in ("donde", "problema", "propuesta")}, lim["mejoras"]["max"])
    reescrituras = _filas(crudo.get("reescrituras"), {c: lim["reescrituras"][c] for c in ("original", "nueva")}, lim["reescrituras"]["max"])
    if not (puntos or mejoras or reescrituras):
        raise _error("formato")
    return Opinion(tipo, puntos, mejoras, reescrituras)
