"""Calibración con repositorios públicos reales.

Audita cada repo de calibracion.json y compara la nota con la de referencia. Si alguna se
mueve más de la tolerancia, algo ha cambiado en las comprobaciones: revisa si el cambio es
el que buscabas antes de actualizar la referencia con --actualizar.

    python scripts/calibrar.py              # compara
    python scripts/calibrar.py --actualizar # guarda las notas actuales como referencia
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from filtro_junior.modulos.repo import auditar  # noqa: E402
from filtro_junior.modulos.repo.repo import cargar, clonar  # noqa: E402

DATA = ROOT / "scripts" / "calibracion.json"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--actualizar", action="store_true", help="guarda las notas actuales como referencia")
    args = p.parse_args()
    data = json.loads(DATA.read_text(encoding="utf-8"))
    tol = data["tolerancia"]
    fails = 0
    for item in data["repos"]:
        t = time.time()
        path = clonar(item["url"])
        try:
            repo = cargar(str(path))
            repo.nombre = item["url"].rstrip("/").split("/")[-1]
            repo.tipo = item.get("perfil", "portfolio")
            rep = auditar(repo)
        finally:
            shutil.rmtree(path.parent, ignore_errors=True)
        ref = item.get("nota")
        diff = None if ref is None else rep.nota - ref
        mark = "·" if diff is None else "✓" if abs(diff) <= tol else "✗"
        if mark == "✗":
            fails += 1
        top = ", ".join(h.id.split(".", 1)[1] for h in rep.prioridades[:4])
        print(f"{mark} {repo.nombre:40} {rep.nota:3}  ref {ref if ref is not None else '—':>3}  ({time.time() - t:.0f} s)  {top}")
        if args.actualizar:
            item["nota"] = rep.nota
            item["pendientes"] = [h.id.split(".", 1)[1] for h in rep.prioridades[:5]]
    if args.actualizar:
        DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Referencia actualizada en {DATA.relative_to(ROOT)}.")
        return 0
    if fails:
        print(f"{fails} repo(s) se han movido más de {tol} puntos.")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
