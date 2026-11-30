"""Cómo cambia la nota de LinkedIn al activar la regla de «Acerca de» (docs/PLAN-ACERCA.md, A.5). Solo lectura: activa `puntua.acerca_regla` en memoria.

Uso: python entrenamiento/impacto_acerca.py <raíz>
1) El export de la huella (tests/fixtures.py). 2) El texto que propone la app para ese perfil. 3) Cada «Acerca de» real etiquetado de oro/acerca*.jsonl
puesto en ese mismo export: nota antes y después, agrupada por la etiqueta humana (dudas a la baja). No se publica ningún texto.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from unittest import mock

RAIZ = Path(sys.argv[1])
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "tests"))
from fixtures import LINKEDIN_BUENO, escribir_export_linkedin  # noqa: E402

from filtro_junior.modulos import linkedin as modulo_linkedin  # noqa: E402
from filtro_junior.nucleo import acerca, datos  # noqa: E402

CABECERA = "First Name,Last Name,Maiden Name,Address,Birth Date,Headline,Summary,Industry,Zip Code,Geo Location,Twitter Handles,Websites,Instant Messengers\n"


def perfil(resumen: str) -> str:
    return CABECERA + 'Ana,Pérez,,,,Desarrolladora backend junior · Java y Spring Boot,"' + resumen.replace('"', '""') + '",Software,,,,,\n'


def nota(carpeta: Path, activa: bool):
    puntua = {**datos.inteligencia()["puntua"], "acerca_regla": activa}
    with mock.patch.dict(datos.inteligencia(), {"puntua": puntua}):
        informe = modulo_linkedin.analizar_ruta(carpeta)
    return informe


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    try:
        base = escribir_export_linkedin(tmp / "huella")
        antes, despues = nota(base, False), nota(base, True)
        print(f"Export de la huella: {antes.nota} -> {despues.nota}")
        resumen = [ln for ln in LINKEDIN_BUENO["Profile.csv"].splitlines() if ln.startswith("Ana,")][0]
        print(f"  su «Acerca de» pasa la regla: {acerca.pasa(resumen)}")
        propuesta = next((x["texto"] for x in despues.extra.get("propuestas", []) if "Acerca" in x["titulo"]), "")
        print(f"  la propuesta de la app para «Acerca de» pasa la regla: {acerca.pasa(propuesta) if propuesta else 'no hay propuesta'}")

        grupos = defaultdict(list)
        for ruta in sorted((RAIZ / "entrenamiento" / "oro").glob("acerca*.jsonl")):
            for f in (json.loads(ln) for ln in ruta.read_text(encoding="utf-8").splitlines() if ln.strip()):
                raw = str(f.get("raw", f.get("etiqueta", ""))).strip()
                if not raw or raw.startswith("quitar") or raw == "None":
                    continue
                etiqueta = int(raw.rstrip("?")) - (1 if raw.endswith("?") else 0)
                carpeta = escribir_export_linkedin(tmp / f["id"], sustituye={"Profile.csv": perfil(f["texto"])})
                a, d = nota(carpeta, False).nota, nota(carpeta, True).nota
                grupos[min(etiqueta, 2)].append(d - a)
        print("\n«Acerca de» reales en el mismo export (etiqueta humana, dudas a la baja):")
        print(f"{'etiqueta':>9} {'textos':>6} {'bajan':>6} {'iguales':>8} {'suben':>6} {'cambio medio':>13} {'peor':>5}")
        for e in sorted(grupos):
            d = grupos[e]
            nombre = {0: "0", 1: "1", 2: "2 o 3"}[e]
            print(f"{nombre:>9} {len(d):6} {sum(x < 0 for x in d):6} {sum(x == 0 for x in d):8} {sum(x > 0 for x in d):6} {sum(d) / len(d):13.2f} {min(d):5}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
