"""¿Ayuda entrenar 'acerca' con textos reales? Validación cruzada de 5 particiones sobre los reales etiquetados, sintético + reales (con peso).
Solo lectura: no escribe en el repo."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

RAIZ = Path(sys.argv[1])
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "entrenamiento"))
sys.path.insert(0, str(RAIZ / "src"))
import entrenar  # noqa: E402
from division import dividir  # noqa: E402

from filtro_junior.nucleo import clasificador  # noqa: E402

TIPO = "acerca"
sint, _ = entrenar.cargar(TIPO)
sint, _ = dividir(f for f in sint if f.get("etiqueta") is not None)
oro = RAIZ / "entrenamiento" / "oro"
reales = []
for n in ("acerca.jsonl", "acerca_prueba.jsonl"):
    reales += [f for f in (json.loads(ln) for ln in (oro / n).read_text(encoding="utf-8").splitlines() if ln.strip()) if f.get("etiqueta") is not None]
print("sintetico entreno:", len(sint), "| reales etiquetados:", len(reales), "| buenos:", sum(f["etiqueta"] >= 2 for f in reales))


def modelo_de(filas):
    pesos, sesgo = entrenar.entrenar(filas, TIPO)
    return {"dimension": clasificador.DIMENSION, "umbral": entrenar.UMBRAL, "sesgo": sesgo, "pesos": {str(k): v for k, v in pesos.items()}}


def f1(pares):
    vp = sum(p and r for p, r in pares)
    fp = sum(p and not r for p, r in pares)
    fn = sum((not p) and r for p, r in pares)
    pr = vp / (vp + fp) if vp + fp else 0.0
    rc = vp / (vp + fn) if vp + fn else 0.0
    return (2 * pr * rc / (pr + rc) if pr + rc else 0.0), pr, rc


def cv(peso, semilla):
    azar = random.Random(semilla)
    idx = list(range(len(reales)))
    azar.shuffle(idx)
    pares = []
    for k in range(5):
        test = [reales[i] for i in idx[k::5]]
        entreno_real = [reales[i] for i in idx if i not in set(idx[k::5])]
        filas = sint + entreno_real * peso
        m = modelo_de(filas)
        for f in test:
            pares.append((clasificador.puntuacion_cruda(m, f["texto"]) >= m["umbral"], f["etiqueta"] >= 2))
    return f1(pares)


for peso in (0, 1, 3, 6, 10):
    res = [cv(peso, s) for s in (1, 2, 3)]
    media = [sum(x[i] for x in res) / 3 for i in range(3)]
    print(f"peso real x{peso:2d}: F1 {media[0]:.3f} (prec {media[1]:.2f} rec {media[2]:.2f})  por semilla: " + " ".join(f"{x[0]:.2f}" for x in res))
