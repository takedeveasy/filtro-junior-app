"""Diálogos nativos de tkinter (Windows) con pywinauto."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Iterable, Optional


def _desktop():
    from pywinauto import Desktop
    return Desktop(backend="uia")


def _buscar_ventana(patrones: Iterable[str], timeout: float = 15):
    desk = _desktop()
    deadline = time.time() + timeout
    ultimo = None
    while time.time() < deadline:
        for w in desk.windows():
            try:
                titulo = w.window_text() or ""
            except Exception:
                continue
            for pat in patrones:
                if pat.lower() in titulo.lower() or __import__("re").search(pat, titulo, __import__("re").I):
                    return w
        time.sleep(0.3)
    raise TimeoutError(f"No apareció el diálogo ({patrones}). Último: {ultimo}")


def _edits(dlg):
    try:
        return list(dlg.descendants(control_type="Edit"))
    except Exception:
        return []


def _boton(dlg, nombres: Iterable[str]) -> bool:
    for nombre in nombres:
        try:
            b = dlg.child_window(title=nombre, control_type="Button")
            if b.exists(timeout=1):
                b.click()
                return True
        except Exception:
            continue
        try:
            for c in dlg.descendants(control_type="Button"):
                t = (c.window_text() or "")
                if t.lower() == nombre.lower():
                    c.click()
                    return True
        except Exception:
            continue
    return False


def _escribir_ruta(dlg, ruta: str) -> None:
    edits = _edits(dlg)
    if edits:
        try:
            edits[-1].set_edit_text(ruta)
            time.sleep(0.2)
            return
        except Exception:
            pass
    try:
        dlg.type_keys("^l")
        time.sleep(0.2)
        dlg.type_keys(ruta, with_spaces=True, pause=0.02)
    except Exception:
        dlg.type_keys(ruta, with_spaces=True, pause=0.02)


def elegir_archivo(ruta: str, intentos: int = 3, timeout: float = 15) -> bool:
    """Rellena el diálogo de archivo de tkinter. True si parece que se cerró."""
    ruta = str(Path(ruta).resolve())
    ultimo = None
    for _ in range(intentos):
        try:
            dlg = _buscar_ventana(
                ["Elige offerscan", "Open", "Abrir", "File name", "Nombre de archivo"],
                timeout=timeout,
            )
            time.sleep(0.4)
            _escribir_ruta(dlg, ruta)
            time.sleep(0.2)
            dlg.type_keys("{ENTER}")
            time.sleep(0.4)
            if not _boton(dlg, ["Abrir", "Open", "Aceptar", "OK"]):
                try:
                    dlg.type_keys("{ENTER}")
                except Exception:
                    pass
            time.sleep(0.8)
            try:
                if not dlg.exists(timeout=0.5):
                    return True
            except Exception:
                return True
        except Exception as exc:
            ultimo = exc
            time.sleep(0.5)
    if ultimo:
        raise ultimo
    return False


def elegir_carpeta(ruta: str, intentos: int = 3, timeout: float = 15) -> bool:
    """Rellena el diálogo de carpeta de tkinter. True si parece que se cerró."""
    ruta = str(Path(ruta).resolve())
    ultimo = None
    for _ in range(intentos):
        try:
            dlg = _buscar_ventana(
                ["Elige la carpeta de tu proyecto", "Seleccionar carpeta", "Select Folder", "Browse For Folder"],
                timeout=timeout,
            )
            time.sleep(0.4)
            _escribir_ruta(dlg, ruta)
            time.sleep(0.2)
            dlg.type_keys("{ENTER}")
            time.sleep(0.4)
            if not _boton(dlg, ["Seleccionar carpeta", "Select Folder", "Aceptar", "OK", "Seleccionar"]):
                try:
                    dlg.type_keys("{ENTER}")
                except Exception:
                    pass
            time.sleep(0.8)
            try:
                if not dlg.exists(timeout=0.5):
                    return True
            except Exception:
                return True
        except Exception as exc:
            ultimo = exc
            time.sleep(0.5)
    if ultimo:
        raise ultimo
    return False


def cerrar_dialogo_escape(timeout: float = 5) -> None:
    try:
        dlg = _buscar_ventana(
            ["Elige la carpeta", "Elige offerscan", "Select Folder", "Seleccionar carpeta", "Open", "Abrir"],
            timeout=timeout,
        )
        dlg.type_keys("{ESC}")
        time.sleep(0.3)
        try:
            dlg.type_keys("{ESC}")
        except Exception:
            pass
    except Exception:
        pass


def capturar_dialogo(destino: Path, timeout: float = 3) -> Optional[Path]:
    """Intenta una captura del diálogo (PrintWindow no siempre funciona; se guarda un screenshot de pantalla si hay PIL)."""
    try:
        dlg = _buscar_ventana(
            ["Elige la carpeta", "Elige offerscan", "Select Folder", "Seleccionar carpeta"],
            timeout=timeout,
        )
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            img = dlg.capture_as_image()
            img.save(str(destino))
            return destino
        except Exception:
            pass
    except Exception:
        pass
    return None
