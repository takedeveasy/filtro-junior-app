"""Resumen del análisis estático de un repo: las métricas agregadas y lo peor de cada cosa, listo para ir en `Informe.extra["codigo"]`."""

from __future__ import annotations

from typing import Any, Dict, List

from ...nucleo import datos
from ..repo.repo import Repo
from . import duplicado, olores
from . import tests as tests_vacios
from .fuentes import ES_TEST, MAX_BYTES, _fuentes
from .funciones import Funcion, funciones
from .hechos import Hecho

PEORES = 5
EJEMPLOS = 5


def _hecho(h: Hecho) -> Dict[str, Any]:
    return {"tipo": h.tipo, "donde": h.donde, "archivo": h.archivo, "linea": h.linea, **h.valores}


def _motivos(f: Funcion, umbrales: Dict[str, int]) -> List[str]:
    motivos = []
    if f.lineas >= umbrales["funcion_larga"]:
        motivos.append("larga")
    if f.complejidad > umbrales["complejidad_alta"]:
        motivos.append("compleja")
    if f.parametros > umbrales["parametros"]:
        motivos.append("parametros")
    if f.anidamiento > umbrales["anidamiento"]:
        motivos.append("anidada")
    return motivos


def _todas_las_funciones(repo: Repo) -> List[Funcion]:
    todas: List[Funcion] = []
    for ruta in _fuentes(repo):
        if ES_TEST.search(ruta):
            continue
        texto = repo.leer(ruta, MAX_BYTES)
        if texto:
            todas.extend(funciones(ruta, texto))
    return todas


def _calculo(repo: Repo) -> Dict[str, Any]:
    """Lo que sale de analizar el repo, una sola vez (lo usan el resumen del informe y las preguntas de la entrevista)."""
    guardado = repo._cache.get("__estatico__")
    if guardado is None:
        guardado = repo._cache["__estatico__"] = {   # type: ignore[assignment]
            "funciones": _todas_las_funciones(repo), "tests": tests_vacios.analizar(repo), "duplicado": duplicado.analizar(repo), "olores": olores.analizar(repo)}
    return guardado    # type: ignore[return-value]


def hechos(repo: Repo) -> List[Hecho]:
    """Lo encontrado, como `Hecho`s para que la entrevista haga preguntas sobre ello."""
    c = _calculo(repo)
    umbrales = datos.inteligencia()["codigo"]
    salida: List[Hecho] = []
    for f in c["funciones"]:
        if f.complejidad > umbrales["complejidad_alta"]:
            salida.append(Hecho("funcion-compleja", f.archivo, f.linea, {"funcion": f.nombre, "lineas": f.lineas, "codigo": f"{f.complejidad} caminos posibles"}))
    salida += c["tests"]["sin_asercion"][:3]
    salida += [Hecho(h.tipo, h.archivo, h.linea, {**h.valores, "texto": h.valores["otro"]}) for h in c["duplicado"]["bloques"][:3]]
    salida += [Hecho(h.tipo, h.archivo, h.linea, {"funcion": h.valores["controlador"], "codigo": h.valores["acceso"]}) for h in c["olores"]["capas_saltadas"][:3]]
    salida += c["olores"]["codigo_comentado"][:3]
    return salida


def _de_funciones(repo: Repo) -> Dict[str, Any]:
    umbrales = datos.inteligencia()["codigo"]
    todas = _calculo(repo)["funciones"]
    con_motivo = [(f, _motivos(f, umbrales)) for f in todas]
    malas = sorted((p for p in con_motivo if p[1]), key=lambda p: (-len(p[1]), -p[0].complejidad, -p[0].lineas, p[0].archivo, p[0].linea))
    return {
        "total": len(todas),
        "largas": sum("larga" in m for _, m in con_motivo),
        "complejas": sum("compleja" in m for _, m in con_motivo),
        "con_muchos_parametros": sum("parametros" in m for _, m in con_motivo),
        "anidadas": sum("anidada" in m for _, m in con_motivo),
        "peores": [{"nombre": f.nombre, "donde": f"{f.archivo}:{f.linea}", "lineas": f.lineas, "complejidad": f.complejidad, "parametros": f.parametros,
                    "anidamiento": f.anidamiento, "motivos": m} for f, m in malas[:PEORES]],
    }


def analizar(repo: Repo) -> Dict[str, Any]:
    """Métricas agregadas de funciones, tests, duplicado y olores. Es un diccionario de datos simples (va tal cual al JSON del informe)."""
    from ..coherencia.perfil import casos_de_test  # aquí y no arriba: coherencia importa el paquete repo
    c = _calculo(repo)
    pruebas, repetido, huele = c["tests"], c["duplicado"], c["olores"]
    return {
        "funciones": _de_funciones(repo),
        # «casos» es la misma cifra que el texto («N archivos de test, M casos»); «funciones_de_test», las que lee este análisis.
        "tests": {"casos": casos_de_test(repo), "funciones_de_test": pruebas["casos"], "sin_asercion": len(pruebas["sin_asercion"]), "proporcion": pruebas["proporcion"],
                  "total_nombres_vacios": len(pruebas["nombres_vacios"]),      # las listas de abajo se recortan a unos ejemplos: el recuento sale de aquí
                  "ejemplos_sin_asercion": [_hecho(h) for h in pruebas["sin_asercion"][:EJEMPLOS]],
                  "con_espera": len(pruebas["con_espera"]), "ejemplos_con_espera": [_hecho(h) for h in pruebas["con_espera"][:EJEMPLOS]],
                  "nombres_vacios": [_hecho(h) for h in pruebas["nombres_vacios"][:EJEMPLOS]]},
        "duplicado": {"porcentaje": repetido["porcentaje"], "lineas_duplicadas": repetido["lineas_duplicadas"], "lineas": repetido["lineas"],
                      "bloques": [_hecho(h) for h in repetido["bloques"][:3]]},
        "olores": {
            "numeros_magicos": sum(h.valores["cantidad"] for h in huele["numeros_magicos"]),
            "archivos_con_numeros_magicos": [_hecho(h) for h in huele["numeros_magicos"][:3]],
            "total_nombres_de_una_letra": len(huele["nombres_de_una_letra"]),
            "nombres_de_una_letra": [_hecho(h) for h in huele["nombres_de_una_letra"][:EJEMPLOS]],
            "codigo_comentado": [_hecho(h) for h in huele["codigo_comentado"][:EJEMPLOS]],
            "capturas_vacias": [_hecho(h) for h in huele["capturas_vacias"][:EJEMPLOS]],
            "capas_saltadas": [_hecho(h) for h in huele["capas_saltadas"][:EJEMPLOS]],
        },
    }
