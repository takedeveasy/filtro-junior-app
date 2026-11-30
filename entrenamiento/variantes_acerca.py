"""Variantes de la regla de «Acerca de» sobre los textos de desarrollo (docs/PLAN-ACERCA.md, R.4). Solo lectura.

Uso: python entrenamiento/variantes_acerca.py <raíz> [--textos]
Lee oro/acerca*.jsonl salvo los lotes ciegos que se indiquen en CIEGOS (nunca se mira un lote ciego para elegir). Etiquetas: `etiqueta` o
`raw` de la hoja; en la duda, la más baja (principal) o la alta (sensibilidad). F1 de «bueno» (≥ 2) con intervalo bootstrap del 95 % (semilla fija).
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

RAIZ = Path(sys.argv[1])
sys.path.insert(0, str(RAIZ / "src"))
from filtro_junior.nucleo import acerca  # noqa: E402

ORO = RAIZ / "entrenamiento" / "oro"
CIEGOS = {"acerca_ciego2.jsonl"}                 # lotes reservados para validar (R.5): nunca se miran para elegir
ROL = re.compile(r"\b(?:developer|desarrollador[a]?|engineer|ingenier[oa]|dev|programador[a]?|programmer|back[\s-]?end|front[\s-]?end|"
                 r"full[\s-]?stack|devops|mobile|móvil|web)\b", re.I)
USO = re.compile(r"\b(?:con|with|using|usando|utilizando|mediante|en\s+el\s+ecosistema|trabajo|trabajando|work(?:s|ing)?|build(?:ing|s)?|built|"
                 r"construyo|construyendo|desarroll[oé]|developing|developed|hice|made|cre[oé]|created|experiencia\s+(?:en|con)|experience\s+(?:in|with)|"
                 r"especializad[oa]\s+en|specializ(?:ed|ing)\s+in|enfocad[oa]\s+en|focused\s+on|programo\s+en)\b", re.I)
# Frases sueltas de un perfil: punto, barra, viñeta, guion entre espacios o emoji. Una tecnología en una frase de «aprendiendo» o «me interesa» no se ha usado.
FRASE = re.compile(r"[!?;|\n•·]|\.(?=\s|$)|\s[-–—]\s|[\U0001F300-\U0001FAFF☀-➿]")
APRENDE = re.compile(r"\b(?:learning|aprendiendo|estudiando|studying|exploring|explorando|interested\s+in|interesad[oa]\s+en|passionate\s+about)\b", re.I)


def leer():
    filas = []
    for ruta in sorted(ORO.glob("acerca*.jsonl")):
        if ruta.name in CIEGOS:
            continue
        for f in (json.loads(ln) for ln in ruta.read_text(encoding="utf-8").splitlines() if ln.strip()):
            raw = str(f.get("raw", f.get("etiqueta", ""))).strip()
            if not raw or raw.startswith("quitar") or raw == "None":
                continue
            n = int(raw.rstrip("?"))
            f["baja"], f["alta"], f["duda"] = (n - 1, n, True) if raw.endswith("?") else (n, n, False)
            f["origen_lote"] = ruta.stem
            filas.append(f)
    return filas


def senales(texto: str) -> dict:
    t = acerca.tecnologias(texto)
    usadas = {x for frase in FRASE.split(texto) if frase.strip() and not APRENDE.search(frase) for x in acerca.tecnologias(frase)}
    return {"n": len(t), "u": len(usadas), "rol": bool(ROL.search(texto)), "uso": bool(USO.search(texto)), "aprende": bool(APRENDE.search(texto)), "tec": t}


VARIANTES = {
    "≥1 tecnología": lambda s: s["n"] >= 1,
    "≥2 tecnologías (A.0)": lambda s: s["n"] >= 2,
    "≥1 y rol o uso": lambda s: s["n"] >= 1 and (s["rol"] or s["uso"]),
    "≥1 y rol o uso, sin solo aprender": lambda s: s["n"] >= 1 and (s["rol"] or s["uso"]) and not (s["aprende"] and not s["uso"]),
    "≥2, o ≥1 con rol o uso": lambda s: s["n"] >= 2 or (s["n"] >= 1 and (s["rol"] or s["uso"])),
    "≥1 usada": lambda s: s["u"] >= 1,
    "≥2 usadas": lambda s: s["u"] >= 2,
    "≥1 usada y rol o uso": lambda s: s["u"] >= 1 and (s["rol"] or s["uso"]),
}


def metricas(pred, verdad):
    vp = sum(p and v for p, v in zip(pred, verdad))
    fp = sum(p and not v for p, v in zip(pred, verdad))
    fn = sum(v and not p for p, v in zip(pred, verdad))
    pr = vp / (vp + fp) if vp + fp else 0.0
    rc = vp / (vp + fn) if vp + fn else 0.0
    return (2 * pr * rc / (pr + rc) if pr + rc else 0.0), pr, rc, vp, fp, fn


def intervalo(pred, verdad, veces=2000):
    rnd, n, f1s = random.Random(20261107), len(pred), []
    for _ in range(veces):
        idx = [rnd.randrange(n) for _ in range(n)]
        f1s.append(metricas([pred[i] for i in idx], [verdad[i] for i in idx])[0])
    f1s.sort()
    return f1s[int(0.025 * veces)], f1s[int(0.975 * veces)]


def main() -> None:
    filas = leer()
    sen = [senales(f["texto"]) for f in filas]
    for lectura in ("baja", "alta"):
        verdad = [f[lectura] >= 2 for f in filas]
        print(f"\nLectura de dudas «{lectura}»: {len(filas)} textos, {sum(verdad)} buenos")
        print(f"{'variante':38} {'F1':>5} {'IC95':>11} {'prec':>5} {'rec':>5}  vp fp fn")
        for nombre, regla in VARIANTES.items():
            pred = [regla(s) for s in sen]
            f1, pr, rc, vp, fp, fn = metricas(pred, verdad)
            a, b = intervalo(pred, verdad)
            print(f"{nombre:38} {f1:5.3f} {a:5.2f}-{b:4.2f} {pr:5.2f} {rc:5.2f}  {vp:2} {fp:2} {fn:2}")
    if "--textos" in sys.argv:
        regla = VARIANTES[sys.argv[sys.argv.index("--textos") + 1]] if len(sys.argv) > sys.argv.index("--textos") + 1 else VARIANTES["≥1 y rol o uso"]
        for f, s in zip(filas, sen):
            p, v = regla(s), f["baja"] >= 2
            if p != v:
                print(f"{'fp' if p else 'fn'} {f['origen_lote']} {f['id']} etiqueta {f['baja']}{'?' if f['duda'] else ''} {s['tec']} rol={s['rol']} uso={s['uso']}"
                      f" aprende={s['aprende']} :: {f['texto'][:140]}")


if __name__ == "__main__":
    main()
