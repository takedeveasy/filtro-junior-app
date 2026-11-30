"""Importar ofertas de otras herramientas al seguimiento: hoy, `offerscan` (su base de datos o su informe)."""

from __future__ import annotations

from .offerscan import MAX_POR_DEFECTO, ErrorImportar, importar, perfiles  # noqa: F401
