"""Prepara una carpeta con material inventado para las pruebas manuales (docs/pruebas/PRUEBAS-MANUALES.md).

    python scripts/kit_pruebas.py                       # ../filtro-junior-pruebas
    python scripts/kit_pruebas.py --destino C:/kit      # otra carpeta (si existe y no está vacía, se para)

Todo son datos de prueba: CVs, ofertas, repos con historial de git, export de LinkedIn, offerscan y una respuesta de IA.
Necesita git. No toca el repositorio ni ninguna carpeta mi-candidatura.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "tests"))

import fixtures  # noqa: E402
from test_cv import BUENO, MALO  # noqa: E402

CORPUS_REPOS = {"laravel-con-env": "e2e2__agente-10__tiendalaravel", "flutter": "e2e3__agente-10__app-flutter",
                "android": "e2e3__agente-01__repo-android", "python-flask": "e2e3__agente-08__tienda-flask"}
RESPUESTA_IA = {"esquema": 1, "tipo": "cv", "puntos_fuertes": ["El proyecto destacado va antes que la experiencia y tiene enlace."],
                "mejoras": [{"donde": "Experiencia", "problema": "No dice qué cambió gracias a tu trabajo.", "propuesta": "Añade una cifra real."}],
                "reescrituras": [{"original": "Corregí 6 incidencias", "nueva": "Corregí 6 incidencias de [módulo] y añadí sus tests."}]}


def _repo_desde_corpus(origen: Path, destino: Path) -> None:
    shutil.copytree(origen, destino)
    fixtures.git(destino, "init", "-q")
    fixtures.commit(destino, "feat: primera versión", "2026-09-01T10:00:00+02:00")
    fixtures.commit(destino, "docs: README", "2026-09-08T10:00:00+02:00")


def construir(destino: Path) -> None:
    cv = destino / "cv"
    cv.mkdir(parents=True)
    for nombre in ("Nombre-Apellido-CV-FP.pdf", "Nombre-Apellido-CV-FP.docx", "First-Last-CV-english.pdf"):
        shutil.copy2(RAIZ / "plantillas" / nombre, cv / nombre)
    (cv / "Lucia-Ramos-CV.txt").write_text(BUENO, encoding="utf-8")
    (cv / "cv.txt").write_text(MALO, encoding="utf-8")
    (cv / "cv-danado.pdf").write_bytes(b"%PDF-1.4\n esto no es un PDF de verdad")
    (cv / "cv-danado.docx").write_bytes(b"PK\x03\x04 roto")

    ofertas = destino / "ofertas"
    ofertas.mkdir()
    for txt in sorted((RAIZ / "tests" / "corpus" / "ofertas").glob("*.txt")):
        shutil.copy2(txt, ofertas / txt.name)
    (destino / "oferta-vacia.txt").write_text("", encoding="utf-8")

    repos = destino / "repos"
    for nombre, constructor in (("bueno", fixtures.good_repo), ("malo-con-secreto", fixtures.bad_repo)):
        (repos / nombre).mkdir(parents=True)
        constructor(repos / nombre)
    for nombre, carpeta in CORPUS_REPOS.items():
        origen = RAIZ / "tests" / "corpus_agentes" / carpeta
        if origen.is_dir():
            _repo_desde_corpus(origen, repos / nombre)
    (repos / "vacio").mkdir()
    (repos / "un-archivo.txt").write_text("No soy una carpeta.\n", encoding="utf-8")

    linkedin = destino / "linkedin"
    linkedin.mkdir()
    fixtures.zip_de_export_linkedin(linkedin / "export-linkedin.zip")
    fixtures.zip_de_export_linkedin(linkedin / "export-sin-perfil.zip", sin=("Profile.csv",))
    fixtures.escribir_export_linkedin(linkedin / "export-carpeta")
    fixtures.zip_de_export_linkedin(linkedin / "no-es-linkedin.zip", miembros={"foto.txt": "nada"},
                                    sin=tuple(fixtures.LINKEDIN_BUENO))

    offerscan = destino / "offerscan"
    offerscan.mkdir()
    fixtures.base_offerscan(offerscan / "offerscan.sqlite")
    fixtures.informe_offerscan(offerscan / "report.jsonl")
    fixtures.informe_offerscan(offerscan / "report.csv", formato="csv")

    ia = destino / "respuesta-ia"
    ia.mkdir()
    (ia / "respuesta-valida.json").write_text("Aquí tienes mi análisis:\n```json\n" + json.dumps(RESPUESTA_IA, ensure_ascii=False, indent=2)
                                              + "\n```\n", encoding="utf-8")
    (ia / "respuesta-rota.txt").write_text('{"puntos_fuertes": [', encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--destino", default=str(RAIZ.parent / "filtro-junior-pruebas"))
    args = p.parse_args()
    destino = Path(args.destino).expanduser().resolve()
    if destino.exists() and any(destino.iterdir()):
        print(f"{destino} ya existe y no está vacía: bórrala o elige otra con --destino.", file=sys.stderr)
        return 2
    if shutil.which("git") is None:
        print("Hace falta git para crear los repos con historial.", file=sys.stderr)
        return 2
    try:
        construir(destino)
    except subprocess.CalledProcessError as e:
        print(f"git ha fallado: {e}", file=sys.stderr)
        return 2
    print(f"Kit de pruebas listo en {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
