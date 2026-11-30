"""Comprobaciones con peso que salen del análisis estático del código (`modulos/codigo`). Interruptor: `puntua.codigo` en `datos/inteligencia.json`."""

from __future__ import annotations

from typing import Any, Dict, Optional

from ...nucleo import datos
from ...nucleo.textos import plural
from .comprobacion import Resultado, comprobacion
from .repo import Repo


def analisis(r: Repo) -> Optional[Dict[str, Any]]:
    """El análisis estático del repo, calculado una sola vez; None si falla."""
    from ..codigo import analizar  # aquí y no arriba: codigo importa este paquete
    if "__analisis_estatico__" not in r._cache:      # las cuatro comprobaciones y el resumen del informe comparten un solo análisis
        try:
            r._cache["__analisis_estatico__"] = analizar(r)    # type: ignore[assignment]
        except Exception:
            r._cache["__analisis_estatico__"] = None           # type: ignore[assignment]
    return r._cache["__analisis_estatico__"]    # type: ignore[return-value]


def _con_peso(r: Repo) -> Optional[Dict[str, Any]]:
    return analisis(r) if datos.inteligencia()["puntua"]["codigo"] else None


def _bajando(valor: float, bueno: float, malo: float) -> float:
    """1 si `valor` ≤ `bueno`, 0 si ≥ `malo`, lineal entre los dos."""
    return max(0.0, min(1.0, (malo - valor) / (malo - bueno)))


@comprobacion("repo.tests-utiles")
def _(r: Repo) -> Resultado:
    a = _con_peso(r)
    u = datos.inteligencia()["peso_codigo"]["tests_utiles"]
    if not a or a["tests"]["funciones_de_test"] < u["minimo_de_tests"]:
        return Resultado(None, "No hay tests que leer.")
    t = a["tests"]
    con = 1 - t["sin_asercion"] / t["funciones_de_test"]
    ejemplos = [f"{e['archivo']}:{e['linea']}" for e in t["ejemplos_sin_asercion"]]
    if con >= u["con_asercion"]:
        return Resultado(1.0, f"{round(100 * con)} % de tus tests comprueban algo.")
    return Resultado(round(con / u["con_asercion"], 2), f"{plural(t['sin_asercion'], 'test', 'tests')} de {t['funciones_de_test']} no comprueban nada.", ejemplos)


@comprobacion("repo.funciones")
def _(r: Repo) -> Resultado:
    a = _con_peso(r)
    u = datos.inteligencia()["peso_codigo"]["funciones"]
    f = a["funciones"] if a else None
    if not f or f["total"] < u["minimo_de_funciones"]:
        return Resultado(None, "Hay muy pocas funciones para medirlas.")
    malas = [p for p in f["peores"] if "larga" in p["motivos"] or "compleja" in p["motivos"]]
    n = max(f["largas"], f["complejas"])
    proporcion = n / f["total"]
    fraccion = round(_bajando(proporcion, 0.0, u["proporcion_maxima"]), 2)
    if not n:
        return Resultado(1.0, "Ninguna función es muy larga ni muy compleja.")
    return Resultado(fraccion, f"{plural(n, 'función larga o compleja', 'funciones largas o complejas')} de {f['total']}.",
                     [f"{p['nombre']} ({p['donde']}): {p['lineas']} líneas, {p['complejidad']} caminos" for p in malas[:3]])


@comprobacion("repo.duplicado")
def _(r: Repo) -> Resultado:
    a = _con_peso(r)
    u = datos.inteligencia()["peso_codigo"]["duplicado"]
    d = a["duplicado"] if a else None
    if not d or d["lineas"] < u["minimo_de_lineas"]:
        return Resultado(None, "Hay muy poco código para medir repeticiones.")
    p = d["porcentaje"]
    if p < u["bueno"]:
        return Resultado(1.0, f"{p} % de líneas repetidas.")
    return Resultado(round(_bajando(p, u["bueno"], u["malo"]), 2), f"{p} % de líneas repetidas.", [f"{b['archivo']}:{b['linea']}" for b in d["bloques"][:3]])


@comprobacion("repo.capas")
def _(r: Repo) -> Resultado:
    from ..codigo.olores import CAPAS_DE_BACK
    a = _con_peso(r)
    if not a or r.clase not in CAPAS_DE_BACK:
        return Resultado(None, "Solo se mira en proyectos de back con controladores.")
    saltadas = a["olores"]["capas_saltadas"]
    if not saltadas:
        return Resultado(1.0, "Los controladores no acceden a la base de datos directamente.")
    return Resultado(0.5 if len(saltadas) == 1 else 0.0, f"{plural(len(saltadas), 'controlador accede', 'controladores acceden')} a la base de datos sin pasar por un servicio.",
                     [f"{s['archivo']}:{s['linea']}" for s in saltadas[:3]])
