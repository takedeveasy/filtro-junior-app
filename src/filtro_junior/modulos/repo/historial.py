"""Historial de git: volumen, mensajes, constancia y tamaño de los commits."""

from __future__ import annotations

import re

from ...nucleo.textos import plural
from .comprobacion import Resultado, comprobacion
from .repo import Repo

MENSAJE_MALO = re.compile(
    r"^(update[sd]?|fix(es|ed)?|wip|changes?|cambios?|commit|asdf+|test|prueba|arreglos?|\.+|-+|misc|stuff|"
    r"final|final ?final|ya|ahora si|ahora sí|subo|subida|up|save|guardar|minor|more|mas|más|temp|tmp|"
    r"update readme(\.md)?|add files via upload|initial commit|first commit|primer commit)\s*$",
    re.I,
)
CONVENCIONAL = re.compile(r"^(feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)(\([^)]+\))?!?:\s+\S", re.I)


@comprobacion("repo.git-volumen")
def _(r: Repo) -> Resultado:
    if not r.es_git:
        return Resultado(None, "No es un repositorio git.")
    n = len(r.commits)
    if n >= 25:
        return Resultado(1, f"{n} commits.")
    if n >= 10:
        return Resultado(0.6, f"{n} commits: bien, pero un poco justo.")
    return Resultado(0.2 if n else 0, f"Solo {plural(n, 'commit', 'commits')}.")


@comprobacion("repo.git-mensajes")
def _(r: Repo) -> Resultado:
    if not r.es_git or not r.commits:
        return Resultado(None, "Sin historial.")
    msgs = [c.asunto for c in r.commits]
    bad = [m for m in msgs if MENSAJE_MALO.match(m) or len(m) < 10]
    initial = [m for m in bad if re.match(r"(initial|first|primer) commit", m, re.I)]
    bad_count = len(bad) - min(len(initial), 1)
    good_ratio = 1 - bad_count / len(msgs)
    conv = sum(1 for m in msgs if CONVENCIONAL.match(m)) / len(msgs)
    frac = min(1.0, good_ratio + (0.1 if conv >= 0.5 else 0))
    frac = 1.0 if frac >= 0.9 else round(max(0.0, (frac - 0.4) / 0.5), 2)
    ejemplos = [f"\"{m}\"" for m in bad if not re.match(r"(initial|first|primer) commit", m, re.I)][:5]
    detail = f"{round(good_ratio * 100)} % de mensajes descriptivos"
    detail += "; usas Conventional Commits." if conv >= 0.5 else "."
    return Resultado(frac, detail, ejemplos)


@comprobacion("repo.git-constancia")
def _(r: Repo) -> Resultado:
    if not r.es_git or not r.commits:
        return Resultado(None, "Sin historial.")
    days = len({c.fecha.date() for c in r.commits})
    if days >= 7:
        return Resultado(1, f"Commits en {days} días distintos.")
    if days >= 3:
        return Resultado(0.6, f"Commits en {days} días distintos.")
    return Resultado(0.1 if days == 2 else 0, f"Todo el trabajo en {plural(days, 'día', 'días')}.")


@comprobacion("repo.git-tamano")
def _(r: Repo) -> Resultado:
    if not r.es_git or len(r.commits) < 3:
        return Resultado(None, "Historial insuficiente.")
    rest = r.commits[:-1] if len(r.commits) > 1 else r.commits  # el primero suele ser grande
    huge = [c for c in rest if c.lineas_nuevas + c.lineas_borradas > 1000]
    ratio = len(huge) / len(rest)
    if ratio <= 0.1:
        return Resultado(1, "Commits de tamaño revisable.")
    return Resultado(max(0.0, 1 - ratio * 2), f"{plural(len(huge), 'commit', 'commits')} de más de 1.000 líneas.",
                   [f"{c.sha[:7]} \"{c.asunto}\" (+{c.lineas_nuevas}/-{c.lineas_borradas})" for c in huge[:5]])
