"""Qué archivos de un repo se leen como código y cómo se localiza una posición dentro de ellos."""

from __future__ import annotations

import re
from typing import List

from ...nucleo import datos
from ..repo.repo import Repo, plataformas_flutter

MAX_ARCHIVOS = 120
MAX_BYTES = 300_000
FUENTE = re.compile(r"\.(java|kt|py|js|jsx|ts|tsx|php|cs|go|rb|vue|dart|swift)$", re.I)
EXCLUIR = re.compile(r"(^|/)(node_modules|vendor|dist|build|target|\.next|\.nuxt|coverage|migrations?|generated|out|bin|obj|third[_-]?party|site-packages|bower_components|jspm_packages|Pods|Carthage|\.venv|venv|wwwroot/lib|\.claude|\.cursor|\.windsurf|\.codex|\.gemini|\.agents|\.idea|\.vscode)(/|$)|\.min\.|\.d\.ts$", re.I)
ES_TEST = re.compile(r"(^|/)(tests?|__tests__|spec|src/test|src/androidTest)(/|$)|(\.|_)(test|spec)\.[a-z]+$|(^|/)test_[^/]+\.py$|(^|/)tests\.py$|\.cy\.[jt]sx?$|(?-i:(?:^|/|[a-z0-9_])Tests?\.(?:java|kt|cs)$)", re.I)


MUESTRA = 8192
CONTROL = bytes(b for b in range(32) if b not in (9, 10, 12, 13)) + b"\x7f"


def es_texto(repo: Repo, rel: str) -> bool:
    """Falso si el archivo parece binario o UTF-16: un byte nulo o demasiados caracteres de control en los primeros 8 KB."""
    vistos = repo._cache.setdefault("__es_texto__", {})   # type: ignore[arg-type]
    if rel not in vistos:
        try:
            with (repo.raiz / rel).open("rb") as f:
                muestra = f.read(MUESTRA)
        except OSError:
            muestra = b""
        control = len(muestra) - len(muestra.translate(None, CONTROL))
        vistos[rel] = b"\x00" not in muestra and control <= len(muestra) * datos.inteligencia()["codigo"]["binario_max_control"]   # type: ignore[index]
    return vistos[rel]   # type: ignore[index,return-value]


def _fuentes(repo: Repo) -> List[str]:
    """Los archivos que se analizan (el mismo resultado para todos los análisis de un repo: se calcula una vez)."""
    guardado = repo._cache.get("__fuentes__")
    if guardado is None:
        generadas = plataformas_flutter(repo)      # el Kotlin y el Swift que crea `flutter create` no es código del autor
        candidatos = [f for f in repo.archivos if FUENTE.search(f) and not EXCLUIR.search(f) and not f.startswith(generadas)]
        candidatos.sort(key=lambda f: (bool(ES_TEST.search(f)), -repo.tamano(f), f))
        presupuesto = datos.inteligencia()["codigo"]["presupuesto_bytes"]      # tope de bytes de código por repo: el coste crece con lo que se lee
        elegidos: List[str] = []
        total = 0
        for f in candidatos:
            if len(elegidos) == MAX_ARCHIVOS:
                break
            if not es_texto(repo, f):
                continue
            total += min(repo.tamano(f), MAX_BYTES)
            if total > presupuesto:
                break
            elegidos.append(f)
        guardado = repo._cache["__fuentes__"] = elegidos   # type: ignore[assignment]
    return list(guardado)


def _linea_de(texto: str, pos: int) -> int:
    return texto.count("\n", 0, pos) + 1
