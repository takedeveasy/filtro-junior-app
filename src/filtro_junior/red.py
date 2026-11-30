"""Acceso a la red, solo con --online o con `filtro github`. Todo lo demás funciona sin conexión."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

from . import __version__

TIMEOUT = 20
USER_AGENT = f"filtro-junior/{__version__}"


def probe(url: str) -> str:
    """Devuelve "ok", "lento" o el motivo del fallo ("HTTP 404", "sin conexión"…)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            return "ok" if res.status < 400 else f"HTTP {res.status}"
    except urllib.error.HTTPError as exc:
        # 401/403/429: la web existe y responde, aunque bloquee a clientes automáticos.
        return "ok" if exc.code in (401, 403, 429) else f"HTTP {exc.code}"
    except (socket.timeout, TimeoutError):
        return "lento"
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            return "lento"
        return "sin conexión o dominio inexistente"
    except (OSError, ValueError):
        return "sin conexión o dominio inexistente"


class ErrorGitHub(RuntimeError):
    pass


def _sin_respuesta(exc: BaseException) -> "ErrorGitHub":
    """«GitHub no responde» si se agotó el tiempo; «No hay conexión» si ni siquiera se pudo llegar."""
    if isinstance(exc, (TimeoutError, socket.timeout)) or isinstance(getattr(exc, "reason", None), (TimeoutError, socket.timeout)):
        return ErrorGitHub("GitHub no responde (se agotó el tiempo de espera). Vuelve a probar en unos minutos.")
    return ErrorGitHub("No hay conexión con GitHub.")


def github(ruta: str, token: Optional[str] = None, cuerpo: Optional[Dict[str, Any]] = None, crudo: bool = False) -> Any:
    """Llamada a la API de GitHub. Devuelve None si el recurso no existe (404)."""
    url = ruta if ruta.startswith("https://") else "https://api.github.com" + ruta
    cabeceras = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github.raw" if crudo else "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, headers=cabeceras, method="POST" if datos else "GET")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            contenido = res.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        if exc.code in (403, 429):
            raise ErrorGitHub("GitHub ha limitado las peticiones. Espera unos minutos o define GITHUB_TOKEN.") from exc
        if exc.code == 401:
            raise ErrorGitHub("El token de GITHUB_TOKEN no es válido.") from exc
        raise ErrorGitHub(f"GitHub respondió HTTP {exc.code}.") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise _sin_respuesta(exc) from exc
    return contenido if crudo else json.loads(contenido or "null")


def descargar(url: str, token: Optional[str] = None, limite: int = 150_000_000) -> bytes:
    """Descarga un archivo (el zip de un repositorio de GitHub). Lanza ErrorGitHub con un mensaje claro si no se puede."""
    cabeceras = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=cabeceras), timeout=TIMEOUT * 3) as res:
            contenido = res.read(limite + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise ErrorGitHub("No encuentro ese repositorio en GitHub (¿es privado o está mal escrita la dirección?).") from exc
        if exc.code in (403, 429):
            raise ErrorGitHub("GitHub ha limitado las peticiones. Espera unos minutos y vuelve a probar, o añade tu token de GitHub.") from exc
        raise ErrorGitHub(f"GitHub respondió HTTP {exc.code} al descargar el repositorio.") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise _sin_respuesta(exc) from exc
    if len(contenido) > limite:
        raise ErrorGitHub("El repositorio es demasiado grande para descargarlo así. Clónalo con git y elige su carpeta.")
    return contenido


def token_github(usar_gh: bool = True) -> Optional[str]:
    """Token de GitHub: GITHUB_TOKEN o GH_TOKEN y, si no hay, el de la sesión de `gh auth login`."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token
    if usar_gh and shutil.which("gh"):
        try:
            salida = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=10)
            return salida.stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            return None
    return None
