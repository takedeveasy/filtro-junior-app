"""Módulo codigo: análisis estático del código de un repo, sin IA y solo con la biblioteca estándar."""

from __future__ import annotations

from typing import Any, Dict


def analizar(repo) -> Dict[str, Any]:
    """Resumen del análisis estático de un repo (ver `resumen.analizar`). Se importa aquí dentro porque la entrevista importa este paquete."""
    from .resumen import analizar as resumen
    return resumen(repo)
