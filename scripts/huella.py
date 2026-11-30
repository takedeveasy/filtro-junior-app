"""Huella de notas: fotografía determinista de lo que la app puntúa, para detectar cambios no queridos.

Sin opciones compara con `tests/huella/notas.json` y sale con código 1 si algo cambia. Con `--actualizar` la regenera
(solo en una tarea de activación aprobada; nunca para «hacer pasar» un test). No usa la red.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "tests"))

DESTINO = RAIZ / "tests" / "huella" / "notas.json"
FECHA = "2026-01-15T10:00:00"


def _entorno_git() -> Dict[str, str]:
    return {**os.environ, "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@a", "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@a",
            "GIT_AUTHOR_DATE": FECHA, "GIT_COMMITTER_DATE": FECHA}


def _repos() -> Dict[str, Any]:
    from filtro_junior.modulos import repo as modulo_repo
    from filtro_junior.modulos.repo.repo import cargar
    salida: Dict[str, Any] = {}
    tmp = Path(tempfile.mkdtemp())
    try:
        for carpeta in sorted((RAIZ / "tests" / "corpus_agentes").iterdir()):
            destino = tmp / carpeta.name
            shutil.copytree(carpeta, destino)
            for argumentos in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "init"]):
                subprocess.run(["git", *argumentos], cwd=destino, env=_entorno_git(), capture_output=True)
            informe = modulo_repo.auditar(cargar(str(destino)))
            salida[carpeta.name] = {"nota": informe.nota, "nota_sin_tope": informe.nota_sin_tope,
                                    "prioridades": [h.id for h in informe.prioridades[:5]]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return salida


def _cvs_y_ofertas() -> Dict[str, Any]:
    from filtro_junior.modulos import cv as modulo_cv
    from filtro_junior.modulos import oferta as modulo_oferta
    ofertas = {p.stem: p.read_text(encoding="utf-8") for p in sorted((RAIZ / "tests" / "corpus" / "ofertas").glob("*.txt"))}
    cvs: Dict[str, Any] = {}
    for plantilla in sorted((RAIZ / "plantillas").glob("*.docx")):
        doc = modulo_cv.leer(plantilla)
        fila = {"sin_oferta": modulo_cv.analizar(doc, plantilla.name).nota}
        for nombre, texto in ofertas.items():
            informe = modulo_cv.analizar(doc, plantilla.name, oferta=texto)
            fila[nombre] = {"nota": informe.nota, "encaje": (informe.extra.get("oferta") or {}).get("encaje")}
        cvs[plantilla.name] = fila
    doc = modulo_cv.leer(RAIZ / "plantillas" / "Nombre-Apellido-CV-FP.docx")
    evidencia = modulo_cv.evidencia(doc)
    encajes = {}
    for nombre, texto in ofertas.items():
        informe = modulo_oferta.analizar(texto, evidencia)
        encajes[nombre] = {"nota": informe.nota, "encaje": informe.extra.get("encaje")}
    return {"cv": cvs, "oferta_vs_cv_fp": encajes}


def _linkedin() -> Dict[str, Any]:
    from fixtures import escribir_export_linkedin

    from filtro_junior.modulos import linkedin as modulo_linkedin
    tmp = Path(tempfile.mkdtemp())
    try:
        carpeta = escribir_export_linkedin(tmp / "export")
        informe = modulo_linkedin.analizar_ruta(carpeta)
        return {"nota": informe.nota, "nota_sin_tope": informe.nota_sin_tope}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def calcular() -> Dict[str, Any]:
    huella = {"repos": _repos(), "linkedin": _linkedin()}
    huella.update(_cvs_y_ofertas())
    return huella


def serializar(huella: Dict[str, Any]) -> str:
    return json.dumps(huella, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def diferencias(esperado: Any, actual: Any, ruta: str = "") -> list:
    if isinstance(esperado, dict) and isinstance(actual, dict):
        salida = []
        for clave in sorted(set(esperado) | set(actual)):
            if clave not in esperado:
                salida.append(f"{ruta}/{clave}: nuevo")
            elif clave not in actual:
                salida.append(f"{ruta}/{clave}: ya no está")
            else:
                salida += diferencias(esperado[clave], actual[clave], f"{ruta}/{clave}")
        return salida
    return [] if esperado == actual else [f"{ruta}: era {esperado!r} y ahora es {actual!r}"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--actualizar", action="store_true", help="regenera la huella (solo en una activación aprobada)")
    args = ap.parse_args(argv)
    actual = calcular()
    if args.actualizar:
        DESTINO.parent.mkdir(parents=True, exist_ok=True)
        with DESTINO.open("w", encoding="utf-8", newline="\n") as f:
            f.write(serializar(actual))
        print(f"Huella escrita en {DESTINO}")
        return 0
    if not DESTINO.exists():
        print("No hay huella: ejecuta scripts/huella.py --actualizar")
        return 1
    esperado = json.loads(DESTINO.read_text(encoding="utf-8"))
    cambios = diferencias(esperado, json.loads(serializar(actual)))
    for linea in cambios:
        print(linea)
    print("La huella de notas no ha cambiado." if not cambios else f"{len(cambios)} cambio(s) en la huella.")
    return 1 if cambios else 0


if __name__ == "__main__":
    sys.exit(main())
