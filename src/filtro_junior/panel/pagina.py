"""Página del panel: HTML, CSS y JS propios, con las fuentes y el logo de la marca incrustados (nada se carga de fuera)."""

from __future__ import annotations

import re
from functools import lru_cache
from html import escape

from ..informes.html import _favicon, _fuentes_css, _icono_inline
from ..nucleo.datos import leer_recurso

PANTALLAS = [("inicio", "Inicio"), ("perfil", "Perfil"), ("cv", "Mi CV"), ("ofertas", "Ofertas"), ("proyectos", "Mis proyectos"), ("linkedin", "LinkedIn"), ("github", "GitHub"),
             ("empresas", "Empresas"), ("candidaturas", "Candidaturas"), ("plantillas", "Plantillas")]


# Iconos de línea del menú (SVG en la propia página: nada se carga de fuera). Decorativos: el nombre de la pantalla va en texto.
ICONOS = {
    "inicio": '<path d="M3 10.5 12 3l9 7.5"/><path d="M5.5 9v11h13V9"/><path d="M10 20v-5h4v5"/>',
    "perfil": '<circle cx="12" cy="8" r="4"/><path d="M4 20.5c0-4 3.6-6.5 8-6.5s8 2.5 8 6.5"/>',
    "cv": '<path d="M6 3h8.5L19 7.5V21H6z"/><path d="M14 3v5h5"/><path d="M9 12.5h7M9 16.5h5"/>',
    "ofertas": '<circle cx="11" cy="11" r="6.5"/><path d="m20.5 20.5-4.8-4.8"/>',
    "proyectos": '<path d="m8.5 7.5-5 4.5 5 4.5"/><path d="m15.5 7.5 5 4.5-5 4.5"/><path d="m13.5 5-3 14"/>',
    "linkedin": '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 10.5V17M8 7.25v.01"/><path d="M12 17v-6.5M12 13.5c0-2 1.2-3 2.6-3s2.4 1 2.4 3V17"/>',
    "github": '<circle cx="6.5" cy="5.5" r="2.25"/><circle cx="6.5" cy="18.5" r="2.25"/><circle cx="17.5" cy="7.5" r="2.25"/><path d="M6.5 7.75v8.5"/><path d="M17.5 9.75c0 4.5-5 4-11 6.5"/>',
    "empresas": '<path d="M4 21V4.5L13 3v18"/><path d="M13 9h7v12"/><path d="M2.5 21h19"/><path d="M7.5 8h2M7.5 12h2M7.5 16h2M16 13h1.5M16 17h1.5"/>',
    "candidaturas": '<path d="M21 3 3 10.5l7 2.5 2.5 7z"/><path d="m10 13 5-5"/>',
    "plantillas": '<rect x="3.5" y="3.5" width="17" height="17" rx="2.5"/><path d="M3.5 9h17M9.5 9v11.5"/>',
}


def _icono_menu(id: str) -> str:
    return ('<svg class="ico" viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONOS[id]}</svg>')


@lru_cache(maxsize=None)
def css() -> str:
    marca = re.sub(r"@import[^;]*;", "", leer_recurso("marca/colores.css").decode("utf-8"))
    propio = leer_recurso("panel/panel.css").decode("utf-8")
    return re.sub(r"/\*.*?\*/", "", marca + "\n" + propio, flags=re.S).strip() + "\n" + _fuentes_css()


@lru_cache(maxsize=None)
def js() -> str:
    return leer_recurso("panel/panel.js").decode("utf-8")


@lru_cache(maxsize=None)
def tema_js() -> str:
    return leer_recurso("panel/tema.js").decode("utf-8")


def pagina(token: str, version: str) -> str:
    menu = "".join(f'<a href="#{id}" data-pantalla="{id}">{_icono_menu(id)}<span>{escape(nombre)}</span></a>' for id, nombre in PANTALLAS)
    # Con 10 pantallas, en una ventana de menos de 1200 px los enlaces pasan a un menú desplegable, a la derecha de la marca.
    opciones = "".join(f'<option value="{id}">{escape(nombre)}</option>' for id, nombre in PANTALLAS)
    pantallas = "".join(f'<section class="pantalla" id="p-{id}" aria-label="{escape(nombre)}"></section>' for id, nombre in PANTALLAS)
    return (
        '<!doctype html>\n<html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<meta name="filtro-token" content="{escape(token)}">'
        "<title>Filtro Junior · takedeveasy</title>"
        f'<link rel="icon" type="image/svg+xml" href="{_favicon()}">'
        '<script src="/static/tema.js"></script>'
        '<link rel="stylesheet" href="/static/panel.css"></head><body>'
        '<a class="saltar" href="#contenido">Saltar al contenido</a>'
        # Con 1200 px o más, la cabecera es una barra lateral fija (marca arriba, menú y nota de privacidad); con menos, una barra arriba.
        f'<header class="cabecera"><div class="wrap"><div class="identidad">{_icono_inline()}'
        '<div class="marca"><h1 class="producto">Filtro Junior</h1>'
        '<p class="por"><span class="wm" aria-label="takedeveasy">take<b>dev</b>easy</span></p></div></div>'
        f'<nav class="menu" aria-label="Pantallas"><div class="enlaces">{menu}</div>'
        f'<label class="visualmente-oculto" for="menu-movil">Ir a la pantalla</label><select id="menu-movil" class="menu-movil">{opciones}</select></nav>'
        '<p class="lateral-nota"><span class="punto" aria-hidden="true"></span>En local · tus datos no salen de tu ordenador</p>'
        '</div></header>'
        '<div class="cuerpo"><main class="wrap" id="contenido" tabindex="-1"><div id="aviso-global" class="aviso oculto"></div>'
        f"{pantallas}</main>"
        f'<footer><div class="wrap"><div id="pie"><span>Filtro Junior v{escape(version)}</span></div>'
        '<div class="tema"><label for="tema">Tema</label><select id="tema">'
        '<option value="auto">Como el sistema</option><option value="claro">Claro</option><option value="oscuro">Oscuro</option></select></div>'
        '</div></footer></div>'
        '<script src="/static/panel.js" defer></script></body></html>'
    )
