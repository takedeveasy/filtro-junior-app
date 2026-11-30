"""Ayudas para los textos que ve el usuario."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Pattern

from . import datos


def plural(n: int, singular: str, plural: str) -> str:
    """«1 señal», «3 señales»: el número con la forma que toca, en vez de «señal(es)»."""
    return f"{n} {singular if n == 1 else plural}"


@lru_cache(maxsize=None)
def _de_empresa() -> Pattern[str]:
    return re.compile(datos.oferta()["años_de_empresa"], re.I)


def años_de_la_empresa(texto: str, inicio: int) -> bool:
    """¿Los años que empiezan en `inicio` hablan de la empresa («más de 20 años de experiencia en el sector») y no de lo que se te exige?

    Se mira la frase hasta ese punto: si presenta a la empresa («somos», «fundada», «nuestra trayectoria»…), no es un requisito.
    """
    frase = texto[max(texto.rfind(c, 0, inicio) for c in (".", "!", "?", "\n")) + 1:inicio]
    return bool(_de_empresa().search(frase))


# Los mensajes los comparten la terminal y el panel. En el panel, cada comando se cambia por la pantalla donde se hace.
_PARA_PANEL = [
    (r"\s*«?filtro repo --arreglar»? (?:te genera uno|lo genera)\.", ""),
    (r"Añade la primera con «filtro seguimiento añadir», desde la pantalla Candidaturas o importando ofertas\.",
     "Apunta la primera con «Apuntar a mano» o desde Ofertas con «Ya me he presentado»."),
    (r"Añade la primera con: filtro seguimiento añadir --empresa «Nombre»", "Apunta la primera con «Apuntar a mano»."),
    (r"Cambia su estado con: filtro seguimiento estado \d+ ESTADO", "Cambia su estado en la lista"),
    (r"Mira la lista con: filtro seguimiento", "Mira la lista en Candidaturas"),
    (r"Revisa tu candidatura con: filtro inicio", "Revisa tus datos en Perfil"),
    (r"Añádelos con: filtro inicio \(o escribe sus rutas en «repos» de candidatura\.json\)\.", "Añádelos en Perfil."),
    (r"Ejecuta filtro plan sin --sin-red, o clónalo y pon su carpeta en candidatura\.json\.", "Clónalo y añade su carpeta en Perfil."),
    (r"Corrige la ruta en candidatura\.json \(o ejecuta de nuevo filtro inicio\)\.", "Corrige la ruta en Perfil."),
    (r"Copia tu CV \(\.pdf, \.docx, \.txt o \.md\) en esa carpeta, o ejecuta: filtro inicio --cv RUTA", "Súbelo en la pantalla Mi CV (.pdf, .docx, .txt o .md)."),
    (r"Añade tus proyectos \(filtro inicio o la pantalla Mis proyectos\)\.", "Añade tus proyectos en Perfil o en Mis proyectos."),
    (r"Ejecuta filtro plan sin --sin-red para incluir tu perfil de GitHub\.", "Vuelve a pulsar «Actualizar mi plan» con conexión a internet."),
    (r", o ejecuta filtro plan --sin-red\.", "."),
    (r"pantalla LinkedIn del panel, o ejecuta: filtro linkedin export\.zip", "pantalla LinkedIn."),
    (r"(Vuelve a crearlo|Créalo|Corrígelo o vuelve a crearlo) con: filtro inicio", r"\1 desde Perfil"),
    (r"[Aa]ñádelo con: filtro inicio", "Añádelo en Perfil"),
    (r" del panel \(o con filtro seguimiento mensaje\)", ""),
    (r" \(filtro seguimiento mensaje \d+\)", ""),
    (r"«?filtro inicio»?", "la pantalla Perfil"),
    (r" Usa --online para ver si responde\.", ""),
    (r"«filtro profundo (?:cv|repo|linkedin) [^»]*--prompt»", "el botón «Preparar el texto» de «Análisis profundo con tu IA»"),
]


def para_panel(texto: str) -> str:
    """El mismo texto, sin comandos de terminal: en el panel se dice la pantalla o el botón."""
    import re
    for patron, cambio in _PARA_PANEL:
        texto = re.sub(patron, cambio, texto)
    return texto
