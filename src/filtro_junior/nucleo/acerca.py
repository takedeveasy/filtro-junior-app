"""Regla de «Acerca de» (docs/PLAN-ACERCA.md): ¿nombra tecnologías que ha usado, ligadas a un rol o a un uso? En sombra: no puntúa
(`datos/inteligencia.json` → `acerca_regla`; la vigente es `acerca_regla.vigente`, congelada en R.4)."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Dict, List

from . import datos, vinetas


@lru_cache(maxsize=None)
def _vigente() -> Dict[str, "re.Pattern[str]"]:
    v = datos.inteligencia()["acerca_regla"]["vigente"]
    return {clave: re.compile(v[clave], re.I) for clave in ("frase", "aprende", "rol", "uso")}


def tecnologias(texto: str) -> List[str]:
    """Las tecnologías de `vinetas.analizar` menos las que en un «Acerca de» no prueban nada («metodologías ágiles», «testing» suelto)."""
    regla = datos.inteligencia()["acerca_regla"]
    fuera = set(regla.get("no_cuentan", []))
    condiciones = regla.get("solo_si", {})
    return [t for t in vinetas.analizar(texto).tecnologias
            if t not in fuera and (t not in condiciones or re.search(condiciones[t], texto, re.I))]


def usadas(texto: str) -> List[str]:
    """Las tecnologías que no van en una frase de aprender o de interés: «I'm currently learning React» no es haberla usado (RUBRICA.md)."""
    rx, vistas = _vigente(), []
    for frase in rx["frase"].split(texto):
        if frase.strip() and not rx["aprende"].search(frase):
            vistas += [t for t in tecnologias(frase) if t not in vistas]
    return vistas


def pasa(texto: str) -> bool:
    """Bueno (etiqueta ≥ 2): nombra al menos `usadas_minimas` tecnologías usadas y, si la regla lo exige, un rol o un verbo de uso."""
    v, rx = datos.inteligencia()["acerca_regla"]["vigente"], _vigente()
    if len(usadas(texto)) < v["usadas_minimas"]:
        return False
    return not v["exige_rol_o_uso"] or bool(rx["rol"].search(texto) or rx["uso"].search(texto))


def revisar(texto: str) -> Dict[str, object]:
    """Lo que el informe enseña (A.3, en sombra): las tecnologías usadas, las que solo estás aprendiendo, si hay rol o uso y si pasa."""
    rx, con_uso = _vigente(), usadas(texto)
    return {"tecnologias": con_uso, "aprendiendo": [t for t in tecnologias(texto) if t not in con_uso],
            "rol_o_uso": bool(rx["rol"].search(texto) or rx["uso"].search(texto)), "pasa": pasa(texto)}
