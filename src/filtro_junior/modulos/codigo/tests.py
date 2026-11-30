"""Tests que no prueban nada: sin aserción, con un nombre que no dice qué comprueban, y cuántas líneas de test hay por cada línea de producción."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, List, Pattern, Tuple

from ...nucleo import datos
from ..repo.repo import Repo
from .fuentes import ES_TEST, EXCLUIR, FUENTE, MAX_BYTES, _linea_de, es_texto
from .funciones import funciones
from .hechos import Hecho
from .limpiar import sin_comentarios_ni_cadenas

MAX_TESTS = 40
JS_CASO = re.compile(
    r"\b(?:it|test)(?:\.(?:only|skip|concurrent|fails))?(?:\.each\s*(?:\((?:[^()]|\([^()]*\))*\)|`[^`]*`))?"      # it, it.only, it.skip, it.each(tabla), it.each`tabla`
    r"\s*\(\s*(['\"`])((?:\\.|(?!\1).)*)\1\s*,\s*"
    r"(?:(?:async\s*)?function\s*\w*\s*\([^)]*\)\s*(\{)|(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>\s*(\{)?)"        # `=> {` o flecha sin llaves
)


@lru_cache(maxsize=None)
def _rx(clave: str) -> Tuple[Pattern[str], ...]:
    cfg = datos.inteligencia()["tests"][clave]
    return tuple(re.compile(r, re.I if clave.startswith("nombres") else 0) for r in ([cfg] if isinstance(cfg, str) else cfg))


def _cuerpo_de_llaves(limpio: str, abre: int) -> Tuple[str, int]:
    """Texto entre la llave que abre en `abre` y su cierre, y la posición de este."""
    nivel, i = 0, abre
    while i < len(limpio):
        if limpio[i] == "{":
            nivel += 1
        elif limpio[i] == "}":
            nivel -= 1
            if nivel == 0:
                break
        i += 1
    return limpio[abre + 1: i], i


def _hasta_cierre_de_llamada(limpio: str, desde: int) -> str:
    """Cuerpo de una flecha sin llaves: lo que va hasta el paréntesis que cierra el `it(`."""
    nivel, i = 1, desde
    while i < len(limpio):
        if limpio[i] == "(":
            nivel += 1
        elif limpio[i] == ")":
            nivel -= 1
            if nivel == 0:
                break
        i += 1
    return limpio[desde:i]


def _tiene_asercion(cuerpo: str) -> bool:
    return any(rx.search(cuerpo) for rx in _rx("aserciones"))


def _nombre_vacio(nombre: str, js: bool = False) -> bool:
    return any(rx.fullmatch(nombre.strip()) or rx.search(nombre.strip()) for rx in _rx("nombres_vacios_js" if js else "nombres_vacios"))


def _casos(ruta: str, texto: str) -> List[Dict[str, Any]]:
    """Los casos de test de un archivo: nombre, línea y cuerpo (sin comentarios ni cadenas)."""
    ext = ruta.rsplit(".", 1)[-1].lower()
    limpio = sin_comentarios_ni_cadenas(texto, ext)
    casos: List[Dict[str, Any]] = []
    if ext in ("js", "jsx", "ts", "tsx", "vue"):
        for m in JS_CASO.finditer(texto):
            if limpio[m.start()] != texto[m.start()]:
                continue                    # dentro de un comentario: un test comentado no es un test
            if m.group(3) or m.group(4):
                cuerpo, _ = _cuerpo_de_llaves(limpio, m.end() - 1)
            else:
                cuerpo = _hasta_cierre_de_llamada(limpio, m.end())
            casos.append({"nombre": m.group(2), "linea": _linea_de(texto, m.start()), "cuerpo": cuerpo, "js": True})
        return casos
    marca = re.compile(datos.inteligencia()["tests"]["marca_de_test"])
    lineas = limpio.split("\n")
    fin_anterior = 0                    # línea donde acaba la última función ya vista: lo que hay antes no es de ésta (un auxiliar tras un test no es test)
    for f in sorted(funciones(ruta, texto), key=lambda g: g.linea):
        previas = "\n".join(lineas[max(0, f.linea - 4, fin_anterior): f.linea - 1] + [lineas[f.linea - 1].split("(")[0]])      # `@Test void f() {` en una sola línea
        fin_anterior = max(fin_anterior, f.linea + f.lineas - 1)
        es_test = f.nombre.startswith("test") if ext in ("py", "php") else bool(marca.search(previas)) or (ext == "go" and f.nombre.startswith("Test"))
        if not es_test:
            continue
        anotaciones = "\n".join(ln for ln in previas.split("\n") if "@" in ln)       # `@Test(expected = X.class)` es la aserción y va fuera del cuerpo
        cuerpo = "\n".join(lineas[f.linea - 1: f.linea - 1 + f.lineas]) + "\n" + anotaciones
        casos.append({"nombre": f.nombre, "linea": f.linea, "cuerpo": cuerpo, "js": False})
    return casos


def _archivos_de_test(repo: Repo) -> List[str]:
    return [a for a in repo.archivos if ES_TEST.search(a) and FUENTE.search(a) and not EXCLUIR.search(a) and es_texto(repo, a)][:MAX_TESTS]


LLAMADA = re.compile(r"\b(\w+)\s*\(")


def _llamadas(cuerpo: str) -> set:
    return set(LLAMADA.findall(cuerpo))


def _auxiliares_con_asercion(repo: Repo, archivos: List[str]) -> set:
    """Nombres de los métodos de los archivos de test (un Page Object, un helper) que comprueban algo: llamarlos desde un test cuenta como una aserción."""
    nombres = set()
    for ruta in archivos:
        texto = repo.leer(ruta, MAX_BYTES)
        lineas = sin_comentarios_ni_cadenas(texto, ruta.rsplit(".", 1)[-1].lower()).split("\n")
        for f in funciones(ruta, texto):
            if _tiene_asercion("\n".join(lineas[f.linea - 1: f.linea - 1 + f.lineas])):
                nombres.add(f.nombre)
    return nombres


def analizar(repo: Repo) -> Dict[str, Any]:
    """`sin_asercion` y `nombres_vacios` (listas de `Hecho`), `casos`, `lineas_test`, `lineas_produccion` y `proporcion` (test ÷ producción)."""
    sin_asercion: List[Hecho] = []
    vacios: List[Hecho] = []
    con_espera: List[Hecho] = []
    total = 0
    de_test = _archivos_de_test(repo)
    auxiliares = _auxiliares_con_asercion(repo, de_test)
    espera = re.compile(datos.inteligencia()["tests"]["espera_fija"])
    for ruta in de_test:
        texto = repo.leer(ruta, MAX_BYTES)
        for caso in _casos(ruta, texto):
            total += 1
            if not _tiene_asercion(caso["cuerpo"]) and not (_llamadas(caso["cuerpo"]) - {caso["nombre"]}) & auxiliares:
                sin_asercion.append(Hecho("test-sin-asercion", ruta, caso["linea"], {"test": caso["nombre"]}))
            if espera.search(caso["cuerpo"]):
                con_espera.append(Hecho("test-con-espera", ruta, caso["linea"], {"test": caso["nombre"]}))
            if _nombre_vacio(caso["nombre"], caso["js"]):
                vacios.append(Hecho("test-sin-nombre", ruta, caso["linea"], {"test": caso["nombre"]}))
    lineas_test = sum(repo.leer(a, MAX_BYTES).count("\n") + 1 for a in de_test if repo.leer(a, MAX_BYTES))
    produccion = [a for a in repo.archivos if FUENTE.search(a) and not EXCLUIR.search(a) and not ES_TEST.search(a) and es_texto(repo, a)]
    lineas_prod = sum(repo.leer(a, MAX_BYTES).count("\n") + 1 for a in produccion if repo.leer(a, MAX_BYTES))
    return {"casos": total, "sin_asercion": sin_asercion, "con_espera": con_espera, "nombres_vacios": vacios, "lineas_test": lineas_test, "lineas_produccion": lineas_prod,
            "proporcion": round(lineas_test / lineas_prod, 2) if lineas_prod else None}
