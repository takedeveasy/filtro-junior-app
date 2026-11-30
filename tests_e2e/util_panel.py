"""Arranca y para el panel del exe, y helpers de Playwright."""
from __future__ import annotations

import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import requests
from util_exe import PIDS_LANZADOS, lanzar

URL_RE = re.compile(r"(http://127\.0\.0\.1:\d+/\?t=[^\s]+)")
PANTALLAS = ["inicio", "perfil", "cv", "ofertas", "proyectos", "linkedin", "github", "empresas", "candidaturas", "plantillas"]


class Panel:
    def __init__(self, proc, url: str, token: str, puerto: int, stdout: List[str], stderr: List[str]):
        self.proc = proc
        self.url = url
        self.token = token
        self.puerto = puerto
        self.stdout = stdout
        self.stderr = stderr
        self.errores_consola: List[str] = []
        self.http_malos: List[str] = []


def _drenar(stream, buf: List[str]) -> None:
    try:
        for linea in iter(stream.readline, b""):
            buf.append(linea.decode("utf-8", errors="replace"))
    except Exception:
        pass


def arrancar_panel(carpeta: Optional[Path] = None, extra_env: Optional[Dict[str, str]] = None,
                   timeout: int = 30, binario: Optional[Path] = None,
                   cwd: Optional[Path] = None) -> Panel:
    args: List[str] = ["panel", "--sin-navegador"]
    if carpeta is not None:
        args += ["--carpeta", str(carpeta)]
    proc = lanzar(args, extra_env=extra_env, binario=binario, cwd=cwd)
    stdout: List[str] = []
    stderr: List[str] = []
    threading.Thread(target=_drenar, args=(proc.stdout, stdout), daemon=True).start()
    threading.Thread(target=_drenar, args=(proc.stderr, stderr), daemon=True).start()
    deadline = time.time() + timeout
    url = ""
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("El panel se cerró al arrancar.\n" + "".join(stdout + stderr))
        texto = "".join(stdout) + "".join(stderr)
        m = URL_RE.search(texto)
        if m:
            url = m.group(1).rstrip(".,;)")
            break
        time.sleep(0.15)
    if not url:
        try:
            proc.kill()
        except OSError:
            pass
        raise RuntimeError("No apareció la URL del panel en %s s.\n%s" % (timeout, "".join(stdout + stderr)))
    partes = urlparse(url)
    token = (parse_qs(partes.query).get("t") or [""])[0]
    puerto = partes.port or 80
    return Panel(proc, url, token, puerto, stdout, stderr)


def parar_panel(panel: Optional[Panel], timeout: int = 10) -> bool:
    """Termina el proceso. Devuelve True si el puerto queda libre."""
    if panel is None:
        return True
    proc = panel.proc
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=timeout)
        except Exception:
            try:
                proc.kill()
            except OSError:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
    PIDS_LANZADOS.discard(proc.pid or 0)
    time.sleep(0.4)
    return _puerto_libre(panel.puerto)


def _puerto_libre(puerto: int) -> bool:
    import socket
    s = socket.socket()
    try:
        s.settimeout(1)
        s.connect(("127.0.0.1", puerto))
        s.close()
        return False
    except OSError:
        return True


def cabeceras(token: str, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    h = {"X-Filtro-Token": token}
    if extra:
        h.update(extra)
    return h


def api(panel: Panel, ruta: str, metodo: str = "GET", cuerpo: Any = None, timeout: int = 30,
        extra_headers: Optional[Dict[str, str]] = None, crudo: Optional[bytes] = None) -> requests.Response:
    url = f"http://127.0.0.1:{panel.puerto}{ruta}"
    sep = "&" if "?" in ruta else "?"
    url += f"{sep}t={panel.token}"
    h = cabeceras(panel.token, extra_headers)
    if crudo is not None:
        return requests.request(metodo, url, headers=h, data=crudo, timeout=timeout)
    if cuerpo is not None:
        return requests.request(metodo, url, headers=h, json=cuerpo, timeout=timeout)
    return requests.request(metodo, url, headers=h, timeout=timeout)


def ir_a(page, pantalla: str) -> None:
    page.evaluate(f"location.hash = '#{pantalla}'")
    page.wait_for_selector(f"section#p-{pantalla}.activa", timeout=10000)
    abrir_plegables(page, pantalla)


def abrir_plegables(page, pantalla: str) -> None:
    """El panel pliega los formularios secundarios en `<details>` («¿Has visto una oferta…? Pégala»): se abren para poder rellenarlos."""
    page.evaluate(f"document.querySelectorAll('section#p-{pantalla} details').forEach(d => {{ d.open = true; }})")


def esperar_trabajo(page, timeout: int = 90) -> None:
    """Espera a que desaparezca el indicador de progreso (.progreso), máximo `timeout` s."""
    try:
        page.wait_for_selector(".progreso", timeout=4000)
    except Exception:
        return
    page.wait_for_selector(".progreso", state="hidden", timeout=timeout * 1000)


def espera_texto(page, texto: str, timeout: int = 90) -> None:
    page.get_by_text(texto, exact=False).first.wait_for(timeout=timeout * 1000)


def captura(page, nombre: str, carpeta: Path, ancho: int = 1280, alto: int = 800) -> Path:
    page.set_viewport_size({"width": ancho, "height": alto})
    time.sleep(0.25)
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{nombre}.png"
    page.screenshot(path=str(destino), full_page=True)
    return destino


def enganchar_red(page, panel: Panel) -> None:
    def on_console(msg):
        if msg.type in ("error", "warning"):
            panel.errores_consola.append(f"{msg.type}: {msg.text}")

    def on_response(resp):
        try:
            url = resp.url
            if "/api/" not in url and "/informe/" not in url:
                return
            if resp.status >= 400:
                panel.http_malos.append(f"{resp.status} {resp.request.method} {url}")
        except Exception:
            pass

    page.on("console", on_console)
    page.on("response", on_response)


def texto_visible(page, pantalla: Optional[str] = None) -> str:
    if pantalla:
        loc = page.locator(f"section#p-{pantalla}")
        return loc.inner_text()
    return page.locator("body").inner_text()
