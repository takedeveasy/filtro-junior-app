"""Dónde está el programa: como ejecutable empaquetado (zip de Windows) o como paquete de Python."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional


def congelado() -> bool:
    """¿Se ejecuta como `FiltroJunior.exe` (PyInstaller)?"""
    return bool(getattr(sys, "frozen", False))


def carpeta_programa() -> Optional[Path]:
    """Carpeta que contiene `FiltroJunior.exe` (la raíz del zip descomprimido); None si no está empaquetado."""
    return Path(sys.executable).resolve().parent if congelado() else None


def carpeta_plantillas() -> Optional[Path]:
    """Carpeta `plantillas/` junto al ejecutable, o la del repositorio cuando se ejecuta desde el código."""
    base = carpeta_programa()
    if base is not None:
        return base / "plantillas"
    raiz = Path(__file__).resolve().parents[2] / "plantillas"
    return raiz if raiz.is_dir() else None
