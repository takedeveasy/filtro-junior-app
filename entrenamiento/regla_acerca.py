"""Línea base por reglas para 'acerca' sobre los reales etiquetados: ¿nombra tecnologías concretas? Solo lectura."""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(sys.argv[1])
sys.path.insert(0, str(RAIZ / "src"))
from filtro_junior.nucleo import vinetas  # noqa: E402

oro = RAIZ / "entrenamiento" / "oro"
reales = []
for n in ("acerca.jsonl", "acerca_prueba.jsonl"):
    reales += [f for f in (json.loads(ln) for ln in (oro / n).read_text(encoding="utf-8").splitlines() if ln.strip()) if f.get("etiqueta") is not None]


def f1(pred):
    vp = sum(p and f["etiqueta"] >= 2 for p, f in zip(pred, reales))
    fp = sum(p and f["etiqueta"] < 2 for p, f in zip(pred, reales))
    fn = sum((not p) and f["etiqueta"] >= 2 for p, f in zip(pred, reales))
    pr = vp / (vp + fp) if vp + fp else 0.0
    rc = vp / (vp + fn) if vp + fn else 0.0
    return (2 * pr * rc / (pr + rc) if pr + rc else 0.0), pr, rc, vp, fp, fn


techs = [vinetas.analizar(f["texto"]).tecnologias for f in reales]
print("reales:", len(reales), "buenos:", sum(f["etiqueta"] >= 2 for f in reales))
for k in (1, 2, 3):
    r = f1([len(t) >= k for t in techs])
    print(f">= {k} tecnologias: F1 {r[0]:.3f} prec {r[1]:.2f} rec {r[2]:.2f}  (vp {r[3]}, fp {r[4]}, fn {r[5]})")
# desglose por etiqueta: cuántas tecnologías detecta de media
for e in range(4):
    ts = [len(t) for t, f in zip(techs, reales) if f["etiqueta"] == e]
    if ts:
        print(f"etiqueta {e}: n={len(ts)}, tecnologias medias {sum(ts) / len(ts):.2f}, con >=1: {sum(x >= 1 for x in ts)}")
