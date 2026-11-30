"""Saca 50 ejemplos al azar (semilla fija) de un tipo para que una persona los etiquete a mano contra RUBRICA.md.

Uso: python entrenamiento/revisar.py <vineta|titular|acerca|readme> [--con-etiqueta]
Escribe entrenamiento/revision-<tipo>.md. Por defecto a ciegas (sin la etiqueta del generador, para no anclar al revisor): se rellena
«tu etiqueta» y `python entrenamiento/acuerdo.py revision <tipo>` calcula el acuerdo. `--con-etiqueta` la muestra, solo para depurar.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
TIPOS = ("vineta", "titular", "acerca", "readme")
MUESTRA = 50


def muestra(tipo: str) -> list:
    filas = [json.loads(ln) for ln in (RAIZ / "datos" / f"{tipo}.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    return random.Random(2026).sample(filas, MUESTRA)


def main(argv) -> int:
    if not argv or argv[0] not in TIPOS:
        print(__doc__)
        return 2
    tipo = argv[0]
    visible = "--con-etiqueta" in argv
    salida = [f"# Revisión de {tipo} · {MUESTRA} ejemplos", "",
              "Etiqueta cada texto de 0 a 3 según `RUBRICA.md` escribiendo el número tras «tu etiqueta:». No mires la etiqueta del generador:",
              f"luego `python entrenamiento/acuerdo.py revision {tipo}` dice cuánto coincides. ⏎ marca un salto de línea.", ""]
    for i, f in enumerate(muestra(tipo), 1):
        texto = f["texto"].replace("\n", " ⏎ ")
        pista = f"etiqueta {f['etiqueta']} · " if visible else ""
        salida.append(f"{i}. `{f['id']}` · {pista}{f['idioma']} · «{texto}» → tu etiqueta: ")
    destino = RAIZ / f"revision-{tipo}.md"
    destino.write_text("\n".join(salida) + "\n", encoding="utf-8")
    print(f"Escrito {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
