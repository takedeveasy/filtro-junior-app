"""Errores de la regla de «Acerca de» sobre los reales etiquetados, por tipo (docs/PLAN-ACERCA.md, R.0). Solo lectura.

Uso: python entrenamiento/errores_acerca.py <raíz del repo> [--textos]
Sin --textos solo saca recuentos (lo que se puede publicar); con --textos, el detalle por texto para revisarlo en local.

Tipos, en este orden: c = el detector contó algo que no es una tecnología (acerca_regla.no_cuentan); d = relleno (≥ 3 tecnologías
sin decir cómo se usan: «con», «with», «building»…); a = la etiqueta es una duda (`2?`, `1?`): frontera de la rúbrica; otro = a mano (suele ser una laguna del léxico, tipo b).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(sys.argv[1])
sys.path.insert(0, str(RAIZ / "src"))
from filtro_junior.nucleo import datos, vinetas  # noqa: E402

ORO = RAIZ / "entrenamiento" / "oro"
FICHEROS = ("acerca.jsonl", "acerca_prueba.jsonl", "acerca_ciego.jsonl")
# Uso de las tecnologías: sin esto, una lista es relleno («Laravel, Node.js & AWS» suelto) aunque el texto tenga verbo en otra parte.
USO = re.compile(r"\b(?:with|using|con|usando|utilizando|mediante|building|built|construyendo|trabajo|works?)\b", re.I)


def etiqueta(fila: dict):
    """(etiqueta, duda). `raw` es la hoja de etiquetado: en la duda, la más baja (RUBRICA.md); «quitar» descarta."""
    if "raw" not in fila:
        return fila.get("etiqueta"), False
    raw = fila["raw"].strip()
    if raw.startswith("quitar"):
        return None, False
    duda = raw.endswith("?")
    n = int(raw.rstrip("?"))
    return (n - 1 if duda else n), duda


def main() -> None:
    regla = datos.inteligencia()["acerca_regla"]
    minimas, no_cuentan = regla["tecnologias_minimas"], set(regla.get("no_cuentan", []))
    tipos, total, textos = Counter(), Counter(), "--textos" in sys.argv
    for nombre in FICHEROS:
        ruta = ORO / nombre
        if not ruta.exists():
            print(f"(falta {nombre})")
            continue
        for fila in (json.loads(ln) for ln in ruta.read_text(encoding="utf-8").splitlines() if ln.strip()):
            e, duda = etiqueta(fila)
            if e is None:
                continue
            v = vinetas.analizar(fila["texto"])
            pred, bueno = len(v.tecnologias) >= minimas, e >= 2
            total[nombre] += 1
            if pred == bueno:
                continue
            if no_cuentan & set(v.tecnologias):
                tipo = "c"
            elif pred and len(v.tecnologias) >= 3 and not USO.search(v.texto):
                tipo = "d"
            elif duda:
                tipo = "a"
            else:
                tipo = "otro"
            tipos[(nombre, "fp" if pred else "fn", tipo)] += 1
            if textos:
                print(f"{nombre} {fila.get('id', '')} etiqueta {e}{'?' if duda else ''} {'fp' if pred else 'fn'} {tipo} {v.tecnologias}")
    for nombre, n in total.items():
        print(f"{nombre}: {n} etiquetados")
    for (nombre, error, tipo), n in sorted(tipos.items()):
        print(f"  {nombre} {error} {tipo}: {n}")


if __name__ == "__main__":
    main()
