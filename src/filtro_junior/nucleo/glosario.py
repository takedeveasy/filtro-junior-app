"""Glosario del modo «Estoy empezando»: explica las palabras técnicas la primera vez que salen (`datos/glosario.json`).

En el panel lo hace el navegador (`panel.js`, con botones que despliegan la definición); en los informes HTML que sirve el panel, `anotar_html`
envuelve la primera aparición de cada término en un `<abbr>` con su definición.
"""

from __future__ import annotations

import re
from functools import lru_cache
from html import escape
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Pattern, Set, Tuple

from . import datos

# Etiquetas y clases donde no se explica nada: títulos, enlaces, código, botones, la cabecera de marca y las etiquetas de colores.
ETIQUETAS_OMITIDAS = {"script", "style", "a", "button", "code", "pre", "h1", "h2", "h3", "h4", "mark", "abbr", "textarea", "select", "option", "title",
                      "summary", "label", "svg", "th"}
CLASES_OMITIDAS = {"cabecera", "ats", "ejemplo", "chip", "chips", "evidencia", "puntos", "crit-tag", "wm", "objetivo", "letra", "etiqueta", "etiq-mini"}
VACIAS = {"br", "hr", "img", "input", "meta", "link", "area", "base", "col", "embed", "source", "track", "wbr", "path", "circle", "rect", "line"}
ESTILO = "<style>abbr.termino{text-decoration:underline dotted;text-underline-offset:3px;cursor:help}abbr.termino:focus-visible{outline:2px solid currentColor;outline-offset:2px}</style>"


def terminos() -> List[Dict[str, Any]]:
    return list(datos.cargar("glosario")["terminos"])


@lru_cache(maxsize=None)
def _compilados() -> List[Tuple[Dict[str, Any], Pattern[str]]]:
    return [(t, re.compile(t["patron"], re.I if "i" in t.get("flags", "") else 0)) for t in terminos()]


def para_panel() -> List[Dict[str, str]]:
    """Lo que necesita el navegador para explicar los términos: nombre, patrón, opciones y definición."""
    return [{"nombre": t["nombre"], "patron": t["patron"], "flags": t.get("flags", ""), "definicion": t["definicion"]} for t in terminos()]


def _primera(resto: str, pendientes: List[Tuple[Dict[str, Any], Pattern[str]]]) -> Optional[Tuple[int, int, Dict[str, Any]]]:
    """La aparición más temprana (y, a igualdad, la más larga) de cualquiera de los términos que aún no se han explicado."""
    mejor: Optional[Tuple[int, int, Dict[str, Any]]] = None
    for t, rx in pendientes:
        m = rx.search(resto)
        if m and m.end() > m.start() and (mejor is None or (m.start(), -(m.end() - m.start())) < (mejor[0], -(mejor[1] - mejor[0]))):
            mejor = (m.start(), m.end(), t)
    return mejor


class _Anotador(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.salida: List[str] = []
        self.pila: List[Tuple[str, bool]] = []     # (etiqueta, ¿omitida?) de los elementos abiertos
        self.omitidas = 0
        self.crudo = 0                             # dentro de script o style el texto no se escapa
        self.explicados: Set[str] = set()
        self.cambios = 0

    def _abre(self, etiqueta: str, atributos: List[Tuple[str, Optional[str]]]) -> None:
        clases = set((dict(atributos).get("class") or "").split())
        omitir = etiqueta in ETIQUETAS_OMITIDAS or bool(clases & CLASES_OMITIDAS)
        self.pila.append((etiqueta, omitir))
        if omitir:
            self.omitidas += 1
        if etiqueta in ("script", "style"):
            self.crudo += 1

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self.salida.append(self.get_starttag_text() or "")
        if tag not in VACIAS:
            self._abre(tag, attrs)

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        self.salida.append(self.get_starttag_text() or "")

    def handle_endtag(self, tag: str) -> None:
        self.salida.append(f"</{tag}>")
        for i in range(len(self.pila) - 1, -1, -1):          # cierra hasta su etiqueta: tolera HTML mal anidado
            etiqueta, omitir = self.pila[i]
            if etiqueta == tag:
                for cerrada, om in self.pila[i:]:
                    self.omitidas -= 1 if om else 0
                    self.crudo -= 1 if cerrada in ("script", "style") else 0
                del self.pila[i:]
                break

    def handle_comment(self, data: str) -> None:
        self.salida.append(f"<!--{data}-->")

    def handle_decl(self, decl: str) -> None:
        self.salida.append(f"<!{decl}>")

    def handle_data(self, data: str) -> None:
        if self.crudo:
            self.salida.append(data)
            return
        if self.omitidas:
            self.salida.append(escape(data, quote=False))
            return
        resto = data
        while True:
            pendientes = [(t, rx) for t, rx in _compilados() if t["nombre"] not in self.explicados]
            hallada = _primera(resto, pendientes) if pendientes else None
            if hallada is None:
                self.salida.append(escape(resto, quote=False))
                return
            inicio, fin, t = hallada
            self.explicados.add(t["nombre"])
            self.cambios += 1
            self.salida.append(escape(resto[:inicio], quote=False)
                               + f'<abbr class="termino" tabindex="0" title="{escape(t["definicion"], quote=True)}">{escape(resto[inicio:fin], quote=False)}</abbr>')
            resto = resto[fin:]


def anotar_html(html: str) -> str:
    """El HTML con la primera aparición de cada término del glosario explicada en un `<abbr>`; sin cambios si no hay ninguno."""
    anotador = _Anotador()
    anotador.feed(html)
    anotador.close()
    if not anotador.cambios:
        return html
    resultado = "".join(anotador.salida)
    return resultado.replace("</head>", ESTILO + "</head>", 1) if "</head>" in resultado else ESTILO + resultado
