"""Cuántas notas de la huella cambiarían si se añadieran tecnologías al léxico (docs/PLAN-ACERCA.md, R.3). Solo lectura: no toca datos/tecnologias.json.

Uso: python entrenamiento/impacto_lexico.py   (desde la raíz del repo; tarda ~1 min por candidata)
"""
from __future__ import annotations

import functools
import json
import sys
import time

sys.path.insert(0, "src")
sys.path.insert(0, "scripts")
import huella  # noqa: E402

from filtro_junior.nucleo import datos, vinetas  # noqa: E402

# Candidatas vistas en los «Acerca de» de A.2 que el detector no reconoce.
CAND = {
    "Three.js": r"\bthree\.?js\b",
    "WooCommerce": r"\bwoocommerce\b",
    "Inertia": r"\binertia\.?js\b|\+\s*inertia\b|\blaravel\s+inertia\b",
    "MCP": r"\bmcp\b",
}


def limpiar():
    for f in vars(datos).values():
        if hasattr(f, "cache_clear"):
            f.cache_clear()
    vinetas._compilados.cache_clear()


def con(extra):
    limpiar()
    real = datos.cargar.__wrapped__
    def falso(n):
        d = real(n)
        return {**d, **extra} if n == "tecnologias" else d
    datos.cargar = falso
    try:
        return json.loads(huella.serializar(huella.calcular()))
    finally:
        datos.cargar = functools.lru_cache(maxsize=None)(real)
        limpiar()


t = time.time()
base = con({})
print(f"base {time.time() - t:.0f}s")
for nombre, rx in list(CAND.items()) + [("TODAS", None)]:
    extra = CAND if rx is None else {nombre: rx}
    d = huella.diferencias(base, con(extra))
    notas = [x for x in d if "/nota:" in x]
    print(f"{nombre}: {len(d)} diferencias, {len(notas)} notas")
    for x in notas[:8]:
        print("   ", x)
