"""Contacto para incidencias (`datos/contacto.json`) y el texto que el panel copia o mete en el correo.

El texto lleva la versión, el sistema, la pantalla y el último error. Del error se quitan las rutas con el nombre de usuario, los correos
y los tokens de GitHub, porque un mensaje de error puede nombrar el archivo del CV o la carpeta de casa.
"""

from __future__ import annotations

import platform
import re
from typing import Any, Dict
from urllib.parse import quote

from ..entorno import congelado
from . import datos

LARGO_ERROR = 500
LARGO_PANTALLA = 40

_TOKEN = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,})")
_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# C:\Users\ana\…, C:/Usuarios/ana/…, \\?\C:\Users\ana, /home/ana/…, /Users/ana/…: se deja la ruta y se quita el nombre.
_CASA_WINDOWS = re.compile(r"(?i)\b([a-z]:[\\/]+(?:users|usuarios|documents and settings)[\\/]+)[^\\/\s\"'<>|:*?]+")
_CASA_UNIX = re.compile(r"(?<![\w.])(/(?:home|Users)/)[^/\s\"'<>]+")


def _datos() -> Dict[str, Any]:
    return datos.cargar("contacto")


def correo() -> str:
    return str(_datos()["correo"])


def linea_terminal() -> str:
    return str(_datos()["terminal"]).replace("{correo}", correo())


def texto_leeme() -> str:
    return str(_datos()["leeme"]).replace("{correo}", correo())


def asunto(version: str) -> str:
    return str(_datos()["asunto"]).replace("{version}", version)


def limpiar(texto: str, largo: int = LARGO_ERROR) -> str:
    """Quita tokens, correos y el nombre de usuario de las rutas; recorta y deja una sola línea."""
    t = _TOKEN.sub("[token]", str(texto or ""))
    t = _CORREO.sub("[correo]", t)
    t = _CASA_WINDOWS.sub(r"\1[usuario]", t)
    t = _CASA_UNIX.sub(r"\1[usuario]", t)
    t = " ".join(t.split())
    return t if len(t) <= largo else t[: largo - 1].rstrip() + "…"


def sistema() -> str:
    """«Windows 10 (10.0.26300) · AMD64»: sin el nombre del equipo ni el del usuario."""
    nombre = " ".join(x for x in (platform.system(), platform.release()) if x) or "desconocido"
    version = platform.version()
    maquina = platform.machine()
    return nombre + (f" ({version})" if version and version != platform.release() else "") + (f" · {maquina}" if maquina else "")


def texto_incidencia(version: str, pantalla: str, error: str) -> str:
    d = _datos()
    instalacion = d["instalacion"]["congelado" if congelado() else "codigo"]
    if not congelado():
        instalacion += f", Python {platform.python_version()}"
    lineas = [
        str(d["cabecera_incidencia"]),
        f"Versión: Filtro Junior {version} ({instalacion})",
        f"Sistema: {sistema()}",
        f"Pantalla: {limpiar(pantalla, LARGO_PANTALLA) or 'inicio'}",
        f"Último error: {limpiar(error) or d['sin_error']}",
    ]
    return "\n".join(lineas)


def mailto(version: str, cuerpo: str = "") -> str:
    enlace = f"mailto:{correo()}?subject={quote(asunto(version))}"
    return enlace + (f"&body={quote(cuerpo)}" if cuerpo else "")


def para_panel(version: str) -> Dict[str, str]:
    d = _datos()
    return {"correo": correo(), "invitacion": str(d["invitacion"]), "boton": str(d["boton_copiar"]), "mailto": mailto(version)}
