"""Acuerdo entre dos etiquetados de 0 a 3: kappa de Cohen ponderado cuadrático y kappa binario (bueno = etiqueta >= 2).

Uso:
  python entrenamiento/acuerdo.py revision <tipo>          tu revision-<tipo>.md frente a la etiqueta del generador
  python entrenamiento/acuerdo.py oro <tipo>               oro/<tipo>.jsonl: `etiqueta` frente a `etiqueta_2` (segunda persona)
Lectura habitual: kappa > 0,6 es acuerdo bueno; por debajo, la rúbrica es ambigua o las plantillas mienten.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

RAIZ = Path(__file__).resolve().parent
TIPOS = ("vineta", "titular", "acerca", "readme")


def kappa(a: Sequence[int], b: Sequence[int], categorias: Sequence[int], cuadratico: bool) -> Optional[float]:
    n = len(a)
    if n == 0:
        return None
    k = len(categorias)
    peso = (lambda i, j: ((i - j) / (k - 1)) ** 2) if cuadratico else (lambda i, j: 0.0 if i == j else 1.0)
    pa, pb = Counter(a), Counter(b)
    observado = sum(peso(x, y) for x, y in zip(a, b)) / n
    esperado = sum(peso(i, j) * pa[i] * pb[j] for i in categorias for j in categorias) / (n * n)
    return None if esperado == 0 else round(1 - observado / esperado, 3)


def informe(pares: List[Tuple[int, int]]) -> str:
    a, b = [x for x, _ in pares], [y for _, y in pares]
    ba, bb = [int(x >= 2) for x in a], [int(y >= 2) for y in b]
    iguales = sum(x == y for x, y in pares)
    discrepan = sum(x != y for x, y in zip(ba, bb))
    return (f"{len(pares)} pares · idénticos {iguales} · discrepan en bueno/malo {discrepan}\n"
            f"kappa ponderado (0-3): {kappa(a, b, range(4), True)} · kappa binario (>=2): {kappa(ba, bb, (0, 1), False)}")


def pares_revision(tipo: str) -> List[Tuple[int, int]]:
    generador = {}
    for ln in (RAIZ / "datos" / f"{tipo}.jsonl").read_text(encoding="utf-8").splitlines():
        if ln.strip():
            f = json.loads(ln)
            generador[f["id"]] = f["etiqueta"]
    pares = []
    for ln in (RAIZ / f"revision-{tipo}.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"\d+\. `([^`]+)`.*tu etiqueta:\s*([0-3])\s*$", ln)
        if m and m.group(1) in generador:
            pares.append((int(m.group(2)), generador[m.group(1)]))
    return pares


def pares_oro(tipo: str) -> List[Tuple[int, int]]:
    filas = [json.loads(ln) for ln in (RAIZ / "oro" / f"{tipo}.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [(f["etiqueta"], f["etiqueta_2"]) for f in filas if f.get("etiqueta") is not None and f.get("etiqueta_2") is not None]


def main(argv) -> int:
    if len(argv) != 2 or argv[0] not in ("revision", "oro") or argv[1] not in TIPOS:
        print(__doc__)
        return 2
    pares = pares_revision(argv[1]) if argv[0] == "revision" else pares_oro(argv[1])
    if not pares:
        print("No hay pares etiquetados todavía.")
        return 1
    print(informe(pares))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
