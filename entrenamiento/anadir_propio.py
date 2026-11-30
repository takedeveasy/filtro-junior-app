"""Añade textos reales tuyos al conjunto de oro (solo evaluación, nunca entreno), anonimizados.

Uso: python entrenamiento/anadir_propio.py <vineta|titular|acerca|readme> ARCHIVO.txt [--nombre "Tu Nombre"] [--prueba]
Un texto por bloque, separados por una línea en blanco (las viñetas, una por línea también vale si no hay líneas en blanco).
Se guardan en oro/<tipo>.jsonl con `etiqueta: null`: etiquétalos tú a mano siguiendo RUBRICA.md (ver oro/README.md).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ.parent / "src"))

from filtro_junior.modulos.profundo.prompt import anonimizar  # noqa: E402

TIPOS = ("vineta", "titular", "acerca", "readme")


def bloques(crudo: str, tipo: str) -> list:
    partes = [b.strip() for b in crudo.replace("\r\n", "\n").split("\n\n") if b.strip()]
    if tipo in ("vineta", "titular") and len(partes) == 1:
        partes = [ln.strip() for ln in partes[0].splitlines() if ln.strip()]
    return partes


def main(argv) -> int:
    if len(argv) < 2 or argv[0] not in TIPOS:
        print(__doc__)
        return 2
    tipo, origen = argv[0], Path(argv[1])
    nombre = argv[argv.index("--nombre") + 1] if "--nombre" in argv else ""
    # --prueba: lote aparte que no se mira para ajustar nada (ver oro/README.md)
    destino = RAIZ / "oro" / (f"{tipo}_prueba.jsonl" if "--prueba" in argv else f"{tipo}.jsonl")
    destino.parent.mkdir(exist_ok=True)
    existentes = {json.loads(ln)["texto"] for ln in destino.read_text(encoding="utf-8").splitlines() if ln.strip()} if destino.exists() else set()
    nuevas = []
    for texto in bloques(origen.read_text(encoding="utf-8"), tipo):
        limpio, _ = anonimizar(texto, nombre)
        if limpio in existentes:
            continue
        existentes.add(limpio)
        nuevas.append({"id": f"oro-{tipo}-{hashlib.sha256(limpio.encode('utf-8')).hexdigest()[:10]}", "texto": limpio, "etiqueta": None,
                       "etiqueta_2": None, "idioma": "en" if sum(w in limpio.lower().split() for w in ("the", "and", "with", "i")) >= 2 else "es",
                       "origen": "propio", "particion": "evaluacion"})
    with destino.open("a", encoding="utf-8", newline="\n") as fh:
        for f in nuevas:
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")
    print(f"{len(nuevas)} textos nuevos en {destino} (revisa que no quede ningún dato personal y etiquétalos).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
