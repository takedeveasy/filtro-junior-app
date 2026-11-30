"""¿Es el repo de un principiante? Una página o un ejercicio pequeño, sin manifiesto ni tests.

Solo informa (modo sombra, D8): dice qué consejos de CI/ADR se le ocultarían, pero no oculta nada ni cambia las prioridades.
"""

from __future__ import annotations

import re
from typing import Any, Dict

from ...nucleo import datos
from .repo import Repo


def evaluar(repo: Repo) -> Dict[str, Any]:
    """{es, motivos, consejos_que_se_ocultarian}; los consejos van vacíos si el repo no es de principiante."""
    cfg = datos.cargar("principiante")
    archivos = [a for a in repo.archivos if "node_modules/" not in a]
    manifiestos = re.compile(cfg["manifiestos"], re.I)
    tests = re.compile(cfg["tests"], re.I)
    motivos = cfg["motivos"]
    cumple = {
        "pequeno": 0 < len(archivos) <= int(cfg["max_archivos"]),
        "sin_manifiesto": not any(manifiestos.search(a) for a in archivos),
        "sin_tests": not any(tests.search(a) for a in archivos),
    }
    es = all(cumple.values())
    return {
        "es": es,
        "motivos": [motivos[k].format(n=len(archivos), max=cfg["max_archivos"]) for k, ok in cumple.items() if ok],
        "consejos_que_se_ocultarian": list(cfg["consejos_que_se_ocultarian"]) if es else [],
    }
