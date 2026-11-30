"""Hoja para reetiquetar con la rúbrica aclarada (R.1 de docs/PLAN-ACERCA.md) los «Acerca de» en duda o en la frontera. Solo lectura del oro.

Uso: python entrenamiento/reetiquetar_acerca.py <raíz del repo>  →  entrenamiento/oro/REETIQUETAR.md (no versionado).
Entra un texto si su etiqueta es una duda (`2?`, `1?`), si nombra una sola tecnología con nombre y tiene un rol, o si nombra 3 o más (posible relleno).
La hoja no enseña la etiqueta anterior ni lo que dice la regla: se etiqueta a ciegas, como la primera vez.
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
FICHEROS = ("acerca.jsonl", "acerca_prueba.jsonl", "acerca_ciego.jsonl")
ROL = re.compile(r"\b(?:developer|desarrollador[a]?|engineer|ingenier[oa]|dev|programador[a]?|backend|back[\s-]end|frontend|front[\s-]end|"
                 r"full[\s-]?stack|devops|qa|analista|data)\b", re.I)


def en_frontera(fila: dict) -> bool:
    raw = str(fila.get("raw", fila.get("etiqueta", "")))
    if raw.startswith("quitar"):
        return False
    n = len(acerca.tecnologias(fila["texto"]))
    return raw.endswith("?") or (n == 1 and bool(ROL.search(fila["texto"]))) or n >= 3


def main() -> None:
    filas = []
    for nombre in FICHEROS:
        ruta = ORO / nombre
        if not ruta.exists():
            print(f"(falta {nombre})")
            continue
        filas += [f for f in (json.loads(ln) for ln in ruta.read_text(encoding="utf-8").splitlines() if ln.strip()) if en_frontera(f)]
    random.Random(7).shuffle(filas)             # sin el orden de origen, para no anclar a la etiqueta de antes
    partes = ["# Reetiquetar (0-3) · «Acerca de» con la rúbrica aclarada\n",
              "Lee las aclaraciones de la sección «acerca» de entrenamiento/RUBRICA.md. Escribe 0, 1, 2 o 3 tras «Etiqueta:» "
              "(`2?` = duda, `quitar` = no es un «Acerca de»). En la duda, la más baja.\n"]
    for i, f in enumerate(filas, 1):
        partes.append(f"### {i} · {f['id']}\n\n{f['texto']}\n\nEtiqueta:\n")
    (ORO / "REETIQUETAR.md").write_text("\n".join(partes), encoding="utf-8")
    print(f"{len(filas)} textos en {ORO / 'REETIQUETAR.md'}")


if __name__ == "__main__":
    main()
