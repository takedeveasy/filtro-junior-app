"""Nota, tope por secretos, prioridades y comparación con un informe anterior."""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Set, Tuple

from . import datos
from .modelo import Categoria, Comparacion, Hallazgo, Informe

RANGO = {"falla": 0, "parcial": 1, "ok": 2}


def tramo(nota: int) -> Tuple[str, str, str]:
    """(letra, etiqueta, resumen) del tramo al que pertenece la nota."""
    tramos = datos.tramos_de_nota()
    for t in tramos:
        if nota >= t["desde"]:
            return t["letra"], t["etiqueta"], t["resumen"]
    ultimo = tramos[-1]
    return ultimo["letra"], ultimo["etiqueta"], ultimo["resumen"]


def puntuar(hallazgos: Iterable[Hallazgo], categorias: Dict[str, str]) -> Tuple[int, int, List[Categoria]]:
    """Devuelve (nota con tope, nota sin tope, categorías) sobre las comprobaciones que aplican."""
    aplicables = [h for h in hallazgos if h.aplica]
    maximo = sum(h.peso for h in aplicables) or 1
    obtenido = sum(h.puntos for h in aplicables)
    bruta = round(100 * obtenido / maximo)
    nota = min(bruta, datos.tope_secretos()) if any(h.critico for h in aplicables) else bruta
    cats = {k: Categoria(k, v, 0, 0) for k, v in categorias.items()}
    for h in aplicables:
        c = cats[h.categoria]
        c.puntos += h.puntos
        c.max += h.peso
    return nota, bruta, [c for c in cats.values() if c.max]


def tramo_plan(nota: int) -> Tuple[str, str, str]:
    """(letra, etiqueta, resumen) de la nota global: mismos tramos que el resto, con el resumen propio del plan."""
    letra, etiqueta, _ = tramo(nota)
    return letra, etiqueta, datos.resumenes_plan()[letra]


def bruta_con_arreglos(hallazgos: Iterable[Hallazgo], arreglados: Set[str]) -> Tuple[int, bool]:
    """(nota, queda un crítico sin arreglar) si los hallazgos de `arreglados` estuvieran resueltos del todo.

    La nota es la bruta con tope por secretos (sin mezcla con otras partes del informe).
    """
    aplicables = [h for h in hallazgos if h.aplica]
    maximo = sum(h.peso for h in aplicables) or 1
    obtenido = sum(h.peso if h.id in arreglados else h.puntos for h in aplicables)
    sigue_critico = any(h.critico and h.id not in arreglados for h in aplicables)
    valor = round(100 * obtenido / maximo)
    return valor, sigue_critico


def nota_potencial(informe: Informe, n: int = 5) -> int:
    """Nota que tendría arreglando las n primeras prioridades."""
    return nota_arreglando(informe, {h.id for h in informe.prioridades[:n]})


def puntos_que_sube(informe: Informe, hallazgo: Hallazgo) -> int:
    """Puntos de la nota (sobre 100) que ganas al arreglar solo este hallazgo: la «nota subiría a» menos la nota de hoy."""
    return max(0, nota_arreglando(informe, {hallazgo.id}) - informe.nota)


def nota_arreglando(informe: Informe, arreglados: Set[str]) -> int:
    """Nota que tendría el informe con los hallazgos de `arreglados` resueltos del todo (con el tope por secretos si queda alguno sin arreglar)."""
    valor, sigue_critico = bruta_con_arreglos(informe.hallazgos, arreglados)
    mezcla = informe.extra.get("mezcla")
    if mezcla:
        # La nota del informe mezcla sus hallazgos con otra parte ya fija (en github, los proyectos).
        valor = round(mezcla["fijo"] + mezcla["peso"] * valor)
    if sigue_critico:
        valor = min(valor, datos.tope_secretos())
    return valor


def comparar(informe: Informe, anterior: dict) -> Comparacion:
    """Compara con un JSON de esquema 2 generado antes por el mismo módulo."""
    antes = {h["id"]: h["estado"] for h in anterior.get("hallazgos", [])}
    mejorados, empeorados = [], []
    for h in informe.hallazgos:
        previo = antes.get(h.id)
        if previo in RANGO and h.estado in RANGO and RANGO[h.estado] != RANGO[previo]:
            (mejorados if RANGO[h.estado] > RANGO[previo] else empeorados).append(h.titulo)
    mismo = anterior.get("objetivo") == informe.objetivo
    if informe.modulo in ("cv", "linkedin") and anterior.get("modulo") == informe.modulo:
        mismo = True      # el CV o el LinkedIn de la misma persona, aunque cambie el nombre del archivo o de la carpeta
    propio, previo_extra = informe.extra.get("repo"), (anterior.get("extra") or {}).get("repo")
    if propio and previo_extra:
        mismo = mismo or propio == previo_extra
    return Comparacion(int(anterior.get("nota", 0)), str(anterior.get("fecha", ""))[:10], mejorados, empeorados, mismo)


def es_json_de_informe(anterior: object, modulo: Optional[str] = None) -> bool:
    """¿Es un JSON de esquema 2 de Filtro Junior (y del módulo pedido)?"""
    if not isinstance(anterior, dict):
        return False
    if anterior.get("herramienta") != "filtro-junior" or anterior.get("esquema") != 2:
        return False
    return modulo is None or anterior.get("modulo") == modulo
