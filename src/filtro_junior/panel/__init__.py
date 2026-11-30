"""Panel web local de Filtro Junior: las mismas funciones que la terminal, en pantallas y botones."""

from __future__ import annotations

import sys
import webbrowser
from pathlib import Path
from typing import Optional

from ..plan import candidatura as cand
from .servidor import PanelHTTP, crear_servidor  # noqa: F401


def carpeta_del_panel(carpeta: Optional[str]) -> Path:
    """`--carpeta`; si no, la candidatura que ya existe (junto al programa si está empaquetado) o la que se creará."""
    if carpeta:
        return Path(carpeta).expanduser().resolve()
    encontrada, _ = cand.buscar(None)
    return (encontrada or cand.carpeta_por_defecto()).resolve()


def arrancar(carpeta: Optional[str] = None, puerto: int = 0, abrir_navegador: bool = True) -> int:
    """Arranca el panel y lo mantiene abierto hasta que se cierra la ventana (o Ctrl+C)."""
    from .. import entorno
    ruta = carpeta_del_panel(carpeta)
    if entorno.congelado() and not carpeta:
        ruta = (cand.carpeta_por_defecto()).resolve()   # empaquetado: siempre la de junto al ejecutable
    try:
        servidor = crear_servidor(ruta, puerto)
    except OSError as exc:
        print(f"filtro panel: no he podido abrir el panel ({exc.strerror or exc}). Prueba con otro puerto: filtro panel --puerto 8765", file=sys.stderr)
        return 2
    url = servidor.url()
    if abrir_navegador:
        print("Filtro Junior está abierto en tu navegador. Cierra esta ventana para salir.")
        print(f"Si no se ha abierto, copia esta dirección en tu navegador:\n  {url}")
    else:
        print("Filtro Junior está en marcha. Cierra esta ventana para salir.")
        print(f"Ábrelo copiando esta dirección en tu navegador:\n  {url}")
    print(f"Tus datos se guardan en: {ruta}", flush=True)
    if abrir_navegador:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrando Filtro Junior…")
    finally:
        servidor.server_close()
    return 0
