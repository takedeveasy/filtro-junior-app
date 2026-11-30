"""Puntúa una línea de proyecto o experiencia: verbo de acción, tecnología, cifra con sentido y enlace o decisión (`datos/lexico.json`, `datos/inteligencia.json`)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import List

from . import datos

VINETA = re.compile(r"^\s*(?:[-*•·▪‣◦►>]+|\d+[.)])\s*")
PALABRA = re.compile(r"[\wáéíóúüñÁÉÍÓÚÜÑ'’-]+")
URL = re.compile(r"https?://|www\.|\b[a-z0-9-]+\.(?:com|es|io|dev|app|net|org|me|site|page)\b|github\.com", re.I)
ANO = re.compile(r"(?:19|20)\d\d")
ENLACE_ENTERO = re.compile(r"https?://\S+|\bwww\.\S+|\b[\w-]+\.(?:com|es|io|dev|app|net|org|me|site|page)\b\S*", re.I)


@dataclass
class Vineta:
    texto: str
    verbo: str = ""
    tecnologias: List[str] = field(default_factory=list)
    cifra: str = ""
    enlace: bool = False
    decision: bool = False
    longitud: int = 0
    puntos: float = 0.0
    falta: List[str] = field(default_factory=list)


@lru_cache(maxsize=None)
def _compilados() -> dict:
    lx = datos.lexico()

    def junto(nombres: List[str]) -> str:
        return "|".join(f"(?:{e})" for e in nombres)

    verbos = junto(lx["verbos_pasado"] + lx["verbos_infinitivo"] + lx["verbos_ingles"])
    unidades = junto(sorted(lx["unidades_cifra"], key=len, reverse=True))
    return {
        "verbo": re.compile(rf"^(?:{verbos})$", re.I),
        "cifra": re.compile(rf"(?<![\w./,-])(\d+(?:[.,]\d+)*)\s?(?:{unidades})(?![\wáéíóúñ])", re.I),
        "decision": re.compile("|".join(f"(?:{e})" for e in lx["decisiones"]), re.I),
        "dedicacion": re.compile("|".join(f"(?:{e})" for e in lx["cifra_no_resultado_unidades"]), re.I),
        "no_resultado_antes": re.compile("|".join(f"(?:{e})" for e in lx["cifra_no_resultado_antes"]), re.I),
        "no_resultado_despues": re.compile("|".join(f"(?:{e})" for e in lx["cifra_no_resultado_despues"]), re.I),
    }


@lru_cache(maxsize=None)
def _contexto_tecnico() -> "re.Pattern[str]":
    return re.compile(datos.inteligencia()["vinetas"]["contexto_tecnico"], re.I)


def _cifra(texto: str) -> str:
    """Primera cifra con sentido: número + unidad, o porcentaje. No cuenta un año, una fecha, una versión ni lo que dura un curso."""
    rx = _compilados()
    for m in rx["cifra"].finditer(texto):
        numero = m.group(1)
        antes = texto[max(0, m.start() - 12): m.start()].lower()
        if numero.count(".") > 1 or re.search(r"(?:\bv|versi[oó]n|version|python|java|node|php|\.net|\bx)\s*$", antes):
            continue                        # Python 3.11, v2.3, versión 21
        unidad = m.group(0)[len(m.group(1)):].strip()
        if ANO.fullmatch(numero) and "%" not in m.group(0) and len(unidad) < 4:
            continue                        # un año, no un resultado («2023 usuarios» sí lo es)
        if rx["dedicacion"].fullmatch(unidad) and (rx["no_resultado_antes"].search(texto[max(0, m.start() - 40): m.start()])
                                                   or rx["no_resultado_despues"].search(texto[m.end():m.end() + 40])):
            continue                        # «Curso de 300 horas», «40 horas semanales»: dedicación, no resultado («ahorra 3 horas a la semana» sí lo es)
        if re.search(r"\d\s*[/-]\s*$", antes) or re.match(r"\s?[/-]\d", texto[m.end():]):
            continue                        # parte de una fecha
        return m.group(0).strip()
    return ""


def _verbo(texto: str) -> str:
    palabras = PALABRA.findall(texto)[:3]           # el verbo va al principio: «Desarrollé…», «Lideré…», «Built…»
    rx = _compilados()["verbo"]
    return next((p for p in palabras if rx.match(p)), "")


def analizar(linea: str) -> Vineta:
    """`Vineta` con lo que tiene la línea, sus `puntos` (0 a 1) y lo que le `falta` para que sea una prueba."""
    ajustes = datos.inteligencia()["vinetas"]
    texto = VINETA.sub("", linea).strip()
    v = Vineta(texto=texto, longitud=len(texto))
    v.verbo = _verbo(texto)
    v.tecnologias = datos.encontrar_tecnologias(ENLACE_ENTERO.sub(" ", texto))      # el nombre de un usuario o de un repo en una URL no es una tecnología (github.com ≠ Git)
    v.cifra = _cifra(texto)
    v.enlace = bool(URL.search(texto))
    v.decision = bool(_compilados()["decision"].search(texto))
    pesos = ajustes["pesos"]
    tiene = {"verbo": bool(v.verbo), "tecnologia": bool(v.tecnologias), "cifra": bool(v.cifra), "enlace": v.enlace or v.decision}
    v.puntos = round(sum(pesos[k] for k, ok in tiene.items() if ok), 2)
    v.falta = [ajustes["falta"][k] for k, ok in tiene.items() if not ok]
    return v


def falta_visible(v: Vineta) -> List[str]:
    """Lo que se le dice a quien lee el informe: `falta` sin «nombra la tecnología» si la línea no tiene relación con programar (un barista no la necesita; la rúbrica ignora lo no técnico)."""
    if v.tecnologias or _contexto_tecnico().search(v.texto):
        return list(v.falta)
    return [f for f in v.falta if f != datos.inteligencia()["vinetas"]["falta"]["tecnologia"]]


def propuesta(v: Vineta) -> str:
    """Qué le añadiría: las dos primeras cosas que le faltan, ya escritas (de `datos/inteligencia.json`)."""
    return " ".join(falta_visible(v)[:2])


def analizar_todas(lineas: List[str]) -> List[Vineta]:
    """Las líneas con texto suficiente para ser una viñeta, analizadas; las muy cortas (nombres, fechas, encabezados) se descartan."""
    ajustes = datos.inteligencia()["vinetas"]
    return [v for v in (analizar(ln) for ln in lineas) if v.longitud >= ajustes["min_caracteres"] and not _es_cabecera(v, ajustes["cabecera_max_caracteres"])]


def _es_cabecera(v: Vineta, maximo: int) -> bool:
    """Una línea corta con año y sin verbo ni cifra («2023 - 2024 Prácticas en Acme SL», «Hackathon 2024: segundo puesto») es un dato, no un logro."""
    return v.longitud <= maximo and not v.verbo and not v.cifra and bool(ANO.search(v.texto))


def resumen(lineas: List[str]) -> dict:
    """`extra["vinetas"]`: media de puntos, número de líneas y todas las líneas con lo que les falta, de la más floja a la mejor."""
    from . import clasificador  # aquí y no arriba: el clasificador usa este módulo para sus rasgos
    todas = sorted(analizar_todas(lineas), key=lambda v: (v.puntos, -v.longitud))
    # Sombra (3.7): la probabilidad de «buena» según el modelo entrenado, o None si no hay modelo. No toca `puntos` ni el orden.
    con_modelo = datos.inteligencia()["sombra"]["clasificador"]
    return {
        "total": len(todas),
        "media": round(sum(v.puntos for v in todas) / len(todas), 2) if todas else 0.0,
        "lineas": [{"texto": v.texto if v.longitud <= 160 else v.texto[:157].rstrip() + "…", "puntos": v.puntos, "falta": falta_visible(v), "propuesta": propuesta(v),
                    "modelo": clasificador.puntuar("vineta", v.texto) if con_modelo else None}
                   for v in todas[: datos.inteligencia()["vinetas"]["max_lineas_en_resumen"]]],
    }
