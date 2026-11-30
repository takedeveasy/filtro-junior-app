"""Documentación técnica: licencia, decisiones, especificación y variables de entorno."""

from __future__ import annotations

import re
from typing import List

from ...nucleo.textos import plural
from .comprobacion import Resultado, comprobacion, secciones
from .repo import Repo

ENV_ESTANDAR = {"NO_COLOR", "COLORTERM", "TERM", "HOME", "PATH", "CI", "DEBUG", "NODE_ENV", "PWD", "USER",
                "LANG", "SHELL", "TMPDIR", "TZ", "PYTHONPATH", "VIRTUAL_ENV", "GITHUB_ACTIONS", "EDITOR", "BASE_URL", "MODE", "DEV", "PROD", "SSR",
                "GITHUB_TOKEN", "GH_TOKEN"}


RX_ENV = re.compile(r"(?:process\.env\.|import\.meta\.env\.|os\.environ\[[\"']|os\.environ\.get\([\"']|os\.getenv\([\"']|"
                    r"getenv\([\"']|System\.getenv\([\"']|ENV\[[\"'])([A-Z][A-Z0-9_]*)")
# Spring y similares: ${DB_PASSWORD} o ${DB_URL:valor-por-defecto} en application.properties/yml.
RX_ENV_PLANTILLA = re.compile(r"\$\{([A-Z][A-Z0-9_]*)(?::[^}]*)?\}")


def variables_de_entorno(r: Repo, first: bool = False) -> List[str]:
    """Variables de entorno que usa el código (sin las estándar como PATH o NODE_ENV)."""
    found: List[str] = []
    for f in r.archivos_de_texto()[:400]:
        if re.search(r"(^|/)tests?/", f):
            continue
        if re.search(r"\.(py|js|jsx|ts|tsx|mjs|go|rb|php|java|kt)$", f):
            names = RX_ENV.findall(r.leer(f, 300_000))
        elif re.search(r"(^|/)application[\w-]*\.(properties|ya?ml)$", f):
            names = RX_ENV_PLANTILLA.findall(r.leer(f, 300_000))
        else:
            continue
        for n in names:
            if n not in ENV_ESTANDAR and n not in found:
                found.append(n)
        if found and first:
            break
    return found


@comprobacion("repo.licencia")
def _(r: Repo) -> Resultado:
    if r.buscar(r"^(LICENSE|LICENCE|COPYING)(\.\w+)?$"):
        return Resultado(1, "Archivo de licencia presente.")
    if isinstance(r.package_json, dict) and r.package_json.get("license"):
        return Resultado(0.5, "Licencia declarada en package.json pero sin archivo LICENSE.")
    return Resultado(0, "Sin licencia.")


@comprobacion("repo.decisiones")
def _(r: Repo) -> Resultado:
    adrs = [f for f in r.buscar(r"(^|/)(docs/)?(adr|adrs|decisions|architecture/decisions)/.+\.md$")
            if not re.search(r"(plantilla|template|readme)[^/]*\.md$", f, re.I)]
    arch = r.buscar(r"(^|/)(ARCHITECTURE|arquitectura|DESIGN|diseno|diseño|decisiones|decisions)\.md$")
    if len(adrs) >= 2 or (adrs and arch):
        return Resultado(1, f"{len(adrs)} ADR" + (" y documento de arquitectura." if arch else "."))
    if adrs or arch:
        return Resultado(0.6, "Hay " + ("un ADR" if adrs else "documento de arquitectura") + "; añade las decisiones clave.")
    if re.search(r"(arquitectura|architecture|decisiones|decisions|por qu[eé])", " ".join(secciones(r.readme))):
        return Resultado(0.4, "El README comenta decisiones, pero sin documentación propia.")
    return Resultado(0, "No hay decisiones técnicas documentadas.")


@comprobacion("repo.spec")
def _(r: Repo) -> Resultado:
    specs = r.buscar(r"(^|/)(specs?/.+\.md|\.specify/.+|SPEC\.md|spec\.md|requirements\.md|PRD\.md|openspec/.+\.md)$")
    if specs:
        return Resultado(1, f"{plural(len(specs), 'archivo', 'archivos')} de especificación.")
    return Resultado(0, "No hay especificación.")


@comprobacion("repo.env-ejemplo")
def _(r: Repo) -> Resultado:
    uses_env = bool(variables_de_entorno(r, first=True))
    has_example = bool(r.buscar(r"(^|/)\.env\.(example|sample|template|dist)$|(^|/)example\.env$"))
    if not uses_env:
        return Resultado(None if not has_example else 1, "El código no usa variables de entorno." if not has_example else ".env.example presente.")
    if has_example:
        return Resultado(1, ".env.example presente.")
    return Resultado(0, "El código usa variables de entorno pero no hay .env.example.")
