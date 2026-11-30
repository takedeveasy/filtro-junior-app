"""Módulo empresas: empresas con equipo técnico en tu ciudad, a partir de los perfiles públicos de GitHub.

No puntúa: devuelve un `Informe` sin nota (`nota = -1`) con las empresas en `extra["empresas"]`.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any, Callable, Dict, List

from ... import __version__
from ...nucleo import datos
from ...nucleo.modelo import Informe
from . import radar
from .radar import Empresa, ResultadoRadar, ejecutar  # noqa: F401

MODULO = "empresas"
TIPO_EMPRESA = "Empresa"


def _fila(e: Empresa) -> Dict[str, Any]:
    return {"nombre": e.nombre, "tipo": e.tipo, "perfiles": e.perfiles, "lenguajes": sorted(e.lenguajes),
            "web": e.web, "github": e.github, "linkedin": e.linkedin}


def _a_informe(res: ResultadoRadar) -> Informe:
    empresas = [e for e in res.empresas if e.tipo == TIPO_EMPRESA]
    resumen = (f"{len(empresas)} empresas · {res.perfiles_revisados} perfiles revisados, {res.perfiles_con_empresa} con empresa · "
               f"{res.organizaciones} organizaciones. La cifra de perfiles es cuántos desarrolladores de tu ciudad dicen trabajar allí. "
               "Son pistas a partir de perfiles públicos de GitHub, no un censo: confirma cada empresa en su web antes de escribir. "
               "Solo se guardan empresas, nunca personas.")
    avisos: List[str] = []
    if res.truncado:
        avisos.append("Hay más perfiles de los revisados: sube --max para ampliar la búsqueda.")
    if not res.empresas:
        avisos.append("No he encontrado empresas. Prueba otra forma de escribir la ciudad o quita --lenguaje.")
    ciudades = ", ".join(res.ciudades)
    return Informe(
        modulo=MODULO, objetivo=ciudades, nota=-1, nota_sin_tope=-1, letra="", etiqueta="", resumen=resumen,
        categorias=[], hallazgos=[], avisos=avisos,
        extra={"titulo": f"Empresas · {ciudades}", "ciudades": res.ciudades, "lenguajes": res.lenguajes,
               "perfiles_revisados": res.perfiles_revisados, "perfiles_con_empresa": res.perfiles_con_empresa,
               "organizaciones": res.organizaciones, "truncado": res.truncado, "empresas": [_fila(e) for e in res.empresas]},
        version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )


def buscar(ciudades: List[str], lenguajes: List[str], token: str, max_perfiles: int = 300, max_orgs: int = 100,
           progreso: Callable[[str], None] = lambda s: None) -> Informe:
    """Busca empresas y devuelve el informe sin nota. Lanza `red.ErrorGitHub` si no se puede leer GitHub."""
    return _a_informe(ejecutar(ciudades, lenguajes, token, max_perfiles, max_orgs, progreso))


def a_csv(informe: Informe) -> str:
    """CSV con las columnas del tracker de candidaturas (`datos/tracker.json`): una fila por empresa, lista para seguirla."""
    columnas = datos.columnas_tracker()
    salida = io.StringIO()
    escritor = csv.DictWriter(salida, fieldnames=columnas, lineterminator="\n")
    escritor.writeheader()
    for e in informe.extra.get("empresas", []):
        langs = ", ".join(e["lenguajes"])
        perfiles = f"{e['perfiles']} perfil" + ("" if e["perfiles"] == 1 else "es")
        notas = f"{perfiles} en GitHub" + (f" con {langs}" if langs else "") if e["perfiles"] else "Organización en GitHub"
        fila = {c: "" for c in columnas}
        fila.update({"empresa": e["nombre"], "tipo": e["tipo"], "canal": "GitHub", "enlace": e["web"] or e["github"] or e["linkedin"],
                     "estado": "Por investigar", "proxima_accion": "Mirar su web, sus ofertas y quién lleva el equipo", "notas": notas})
        escritor.writerow(fila)
    return salida.getvalue()


__all__ = ["buscar", "a_csv", "radar", "ejecutar"]
