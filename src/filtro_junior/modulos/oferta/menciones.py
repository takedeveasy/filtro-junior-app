"""Menciones de una oferta que parecen tecnologías y no están en el diccionario (`datos/tecnologias.json`): se avisan, no puntúan."""

from __future__ import annotations

import re
from typing import List

from ...nucleo import datos
from .requisitos import unidades

SEPARADOR = re.compile(r"\s*(?:[,;/:()]|\s(?:y|o|e|u|and|or)\s)\s*", re.I)
NOMBRE = re.compile(r"[A-ZÁÉÍÓÚÑ][\w.+#-]{2,29}|[a-z]{1,3}[A-Z][\w.+#-]{1,26}")     # «Helm» y también «tRPC», «iOS», «gRPC»
# «Experiencia con Elixir», «API con tRPC»: el nombre que va justo detrás de «con», «en», «de», «usando»…
TRAS_PREPOSICION = re.compile(r"\b(?:con|en|de|usando|sobre|with|using|in)\s+(\S+)", re.I)
PIDE_EXPERIENCIA = re.compile(r"\b(?:experiencia|conocimientos?|dominio|manejo|experience|knowledge)\s+(?:con|en|de|with|in|of)\b", re.I)


def sin_reconocer(texto: str) -> List[str]:
    """Nombres propios de las enumeraciones de la oferta («Java, Helm y Pulumi») que el diccionario no conoce, sin repetir y en orden.

    Solo cuentan las frases que ya nombran una tecnología conocida o que son una lista de nombres sueltos; una palabra
    capitalizada en mitad de una frase («Madrid», «Experiencia») se ignora.
    """
    ignorar = {palabra.lower() for palabra in datos.oferta()["menciones"]["ignorar"]}
    salida: List[str] = []
    for unidad in unidades(texto):
        limpia = datos.sin_enlaces(unidad)
        trozos = [t.strip().rstrip(".") for t in SEPARADOR.split(limpia) if t.strip().rstrip(".")]
        solo_nombres = len(trozos) >= 2 and all(NOMBRE.fullmatch(t) for t in trozos)
        if not (solo_nombres or datos.encontrar_tecnologias(limpia) or PIDE_EXPERIENCIA.search(limpia)):
            continue
        for trozo in trozos:
            candidatos = [trozo] if NOMBRE.fullmatch(trozo) else [m.group(1).rstrip(".") for m in TRAS_PREPOSICION.finditer(trozo)]
            for nombre in candidatos:
                if (NOMBRE.fullmatch(nombre) and nombre.lower() not in ignorar and not datos.encontrar_tecnologias(nombre)
                        and nombre not in salida):
                    salida.append(nombre)
    return salida
