"""Radiografía de la oferta: señales que un revisor con experiencia leería entre líneas (`datos/senales_oferta.json`)."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, List, Optional, Pattern

from ...nucleo import datos
from ...nucleo.textos import años_de_la_empresa

NUMEROS = {"un": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6}
JUNIOR = re.compile(r"\bjunior\b|\bjr\b\.?|\btrainee\b", re.I)
AÑOS_ANTES = re.compile(
    r"(?<![\d.,])(\d{1,2}|un|uno|dos|tres|cuatro|cinco|seis)\s*\+?\s*(?:a[ñn]os?|years?)\s*(?:\+\s*)?(?:de\s+|of\s+)?(?:experiencia|experience)", re.I)
AÑOS_DESPUES = re.compile(
    r"(?:experiencia|experience)(?:\s+(?:previa|laboral|profesional|m[ií]nima|minimum|demostrable|comprobable))*\s*(?:de|of|:|-|–)?\s*"
    r"(?:m[ií]nim\w+\s+(?:de\s+)?|al\s+menos\s+|at\s+least\s+)?(?<![\d.,])(\d{1,2}|un|uno|dos|tres|cuatro|cinco|seis)\s*\+?\s*(?:a[ñn]os?|years?)", re.I)
AÑOS_MINIMO = re.compile(r"m[ií]nimo\s+(?:de\s+)?(\d{1,2}|dos|tres|cuatro|cinco)\s+a[ñn]os", re.I)
RANGO_BAJO = re.compile(r"[01]\s*(?:-|–|a|to)\s*$", re.I)


@lru_cache(maxsize=None)
def _compilar(expresiones: tuple) -> List[Pattern[str]]:
    return [re.compile(x, re.I) for x in expresiones]


def _fragmento(texto: str, inicio: int, fin: int) -> str:
    """La línea de la oferta donde está la coincidencia, recortada."""
    ini = texto.rfind("\n", 0, inicio) + 1
    f = texto.find("\n", fin)
    linea = " ".join(texto[ini:f if f >= 0 else len(texto)].split())
    return linea if len(linea) <= 160 else linea[:157].rstrip() + "…"


def _numero(valor: str) -> int:
    return int(valor) if valor.isdigit() else NUMEROS.get(valor.lower(), 0)


def años_de_experiencia(texto: str) -> Optional[Dict[str, Any]]:
    """Mayor número de años de experiencia que exige la oferta («2 años de experiencia»), sin contar rangos que empiezan en 0 o 1."""
    mejor: Optional[Dict[str, Any]] = None
    for rx in (AÑOS_ANTES, AÑOS_DESPUES, AÑOS_MINIMO):
        for m in rx.finditer(texto):
            if RANGO_BAJO.search(texto[max(0, m.start(1) - 6):m.start(1)]):
                continue          # «1-2 años», «0 a 2 años»: sigue siendo para junior
            if re.search(r"(?:menos\s+de|hasta|m[aá]ximo|up\s+to|less\s+than)\s*(?:de\s+)?$", texto[max(0, m.start(1) - 16):m.start(1)], re.I):
                continue          # «menos de 2 años de experiencia»: no se pide, se descarta
            if años_de_la_empresa(texto, m.start()):
                continue          # «somos una empresa con 20 años de experiencia»: es la empresa, no lo que te piden
            n = _numero(m.group(1))
            if mejor is None or n > mejor["años"]:
                mejor = {"años": n, "linea": _fragmento(texto, m.start(), m.end())}
    return mejor


def _primera(patrones: List[str], texto: str, excluir: List[str]) -> Optional[str]:
    if any(rx.search(texto) for rx in _compilar(tuple(excluir))):
        return None
    for rx in _compilar(tuple(patrones)):
        m = rx.search(texto)
        if m:
            return _fragmento(texto, m.start(), m.end())
    return None


def _dispara(senal: Dict[str, Any], texto: str) -> Optional[str]:
    """La línea de la oferta que activa la señal, o None."""
    cfg = datos.senales_oferta()
    detector = senal["detector"]
    if detector == "patrones":
        return _primera(senal["patrones"], texto, senal.get("excluir", []))
    if detector == "experiencia-alta":
        exigidos = años_de_experiencia(texto)
        if not JUNIOR.search(texto) and exigidos and exigidos["años"] >= 3:      # con «junior» en el título ya salta la señal de arriba
            return exigidos["linea"]
        return None
    if detector == "junior-experiencia":
        m = JUNIOR.search(texto)
        exigidos = años_de_experiencia(texto)
        if m and exigidos and exigidos["años"] >= int(cfg["experiencia_minima"]):
            return exigidos["linea"]
        return None
    cifra = re.search(cfg["cifra_euros"], texto, re.I)
    if detector == "salario-sin-banda":
        return None if cifra else _primera(senal["patrones"], texto, [])
    if detector == "banda-salarial":
        m = re.search(cfg["rango_euros"], texto, re.I)
        return _fragmento(texto, m.start(), m.end()) if m else None
    return None


def detectar(texto: str) -> List[Dict[str, Any]]:
    """Señales de la oferta, en el orden del fichero de datos: alertas, información y buenas señales."""
    cfg = datos.senales_oferta()
    salida = []
    for senal in cfg["senales"]:
        linea = _dispara(senal, texto)
        if linea is not None:
            explicacion, pregunta = senal["explicacion"], senal["pregunta"]
            if senal.get("remoto_total") and re.search(senal["remoto_total"], texto, re.I | re.S) and not re.search(r"h[ií]brid|hybrid", texto, re.I):
                explicacion, pregunta = senal["explicacion_remoto"], senal["pregunta_remoto"]      # en remoto no se pregunta por los días de oficina
            titulo = senal.get("titulo_remoto", senal["titulo"]) if explicacion != senal["explicacion"] else senal["titulo"]
            salida.append({"id": senal["id"], "tipo": senal["tipo"], "titulo": titulo, "explicacion": explicacion,
                           "pregunta": pregunta, "evidencia": linea})
    orden = list(cfg["tipos"])
    return sorted(salida, key=lambda s: orden.index(s["tipo"]))
