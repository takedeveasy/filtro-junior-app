"""Piezas comunes a todas las salidas del motor de informes."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from ..nucleo import datos
from ..nucleo.modelo import Hallazgo, Informe
from ..nucleo.textos import plural

NOMBRE_PRODUCTO = "Filtro Junior"
AUTOR = "takedeveasy"
PIE_HTML = "Filtro Junior · takedeveasy"
PIE_TERMINAL = "takedeveasy · tus datos no salen de tu ordenador"

ETIQUETA_ESTADO = {"ok": "Correcto", "parcial": "Mejorable", "falla": "Falta", "no-aplica": "No aplica"}
# Estado de un requisito de la oferta -> clase del chip y texto
ESTADO_REQUISITO = {"demostrado": "ok", "nombrado": "parcial", "falta": "falla", None: "no-aplica"}
TEXTO_REQUISITO = {"demostrado": "demostrado", "nombrado": "solo nombrado", "falta": "falta", None: "sin CV"}
CLASE_REQUISITO = {"imprescindible": "Imprescindibles", "deseable": "Deseables", "sin-clasificar": "Sin clasificar (cuentan como deseables)"}
INTRO_ATS = ("Así lee tu CV un sistema de selección (ATS): texto plano, línea a línea, sin columnas, colores ni diseño. "
             "Si algo sale desordenado, mezclado o no aparece aquí, el ATS tampoco lo ve.")
ICONO_MD = {"ok": "✅", "parcial": "🟡", "falla": "❌", "no-aplica": "➖"}


def titulo(informe: Informe) -> str:
    """Nombre corto del objetivo: el repo, el archivo de CV, el usuario…"""
    return str(informe.extra.get("repo") or informe.extra.get("titulo") or informe.objetivo)


def plan_de(informe: Informe) -> Optional[Dict[str, Any]]:
    """Datos del plan de acción si el informe es de módulo «plan»."""
    plan = informe.extra.get("plan")
    return plan if informe.modulo == "plan" and isinstance(plan, dict) else None


def hay_tope(informe: Informe) -> bool:
    """¿La nota está limitada por un secreto expuesto?"""
    plan = plan_de(informe)
    return bool(plan["tope"]) if plan else bool(informe.criticos)


def causa_del_tope(informe: Informe) -> str:
    """Qué provoca el tope, para que se sepa qué arreglar: «Lo provoca: repo (comprobación, comprobación)». '' si no hay tope."""
    if not hay_tope(informe):
        return ""
    plan = plan_de(informe)
    if plan:
        partes = [f"{t['repo']} ({', '.join(t['que'])})" for t in plan.get("tope_por", [])]
    else:
        partes = [", ".join(h.titulo for h in informe.criticos)]
    return f"Lo provoca: {'; '.join(partes)}." if partes else ""


def tarea_siguiente(plan: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return next((t for t in plan.get("tareas", []) if t["id"] == plan.get("siguiente")), None)


def tareas_de(plan: Dict[str, Any], ids: List[str]) -> List[Dict[str, Any]]:
    por_id = {t["id"]: t for t in plan.get("tareas", [])}
    return [por_id[i] for i in ids if i in por_id]


def en_tus_candidaturas(n: int) -> str:
    """«en tu única candidatura» o «en tus 5 candidaturas»."""
    return "en tu única candidatura" if n == 1 else f"en tus {n} candidaturas"


def horas_texto(horas: float) -> str:
    return f"{horas:g} h"


def _stack_legible(ex: dict) -> str:
    """Las tecnologías que demuestra el repo (sin las que otra ya implica) o, si no hay, sus lenguajes: «Next.js, Tailwind, TypeScript»."""
    from ..modulos.repo.clase import stack_visible  # aquí y no arriba: los informes no dependen de los módulos al importarse
    return ", ".join(stack_visible([str(t) for t in ex.get("tecnologias", [])], str(ex.get("clase", "")))) or ", ".join(ex.get("stacks", []))


def meta(informe: Informe) -> List[str]:
    """Datos de contexto del análisis, según el módulo."""
    ex = informe.extra
    if informe.modulo == "plan":
        plan = ex["plan"]
        salida = [f"{plan['horas_semana']} h por semana", f"{len(plan['tareas'])} tareas"]
        pendientes = (plan.get("candidaturas") or {}).get("mensajes_por_enviar", 0)
        return salida + ([f"{pendientes} mensaje{'s' if pendientes != 1 else ''} que enviar"] if pendientes else [])
    if informe.modulo == "repo":
        out = ["stack: " + (_stack_legible(ex) or "no detectado")]
        if ex.get("tipo", "portfolio") != "portfolio":
            out.append(f"tipo: {ex['tipo']}")
        if "archivos" in ex:
            out.append(f"{plural(ex['archivos'], 'archivo', 'archivos')} · {plural(ex.get('commits', 0), 'commit', 'commits')}")
        return out
    if informe.modulo == "cv":
        paginas = [f"{ex['paginas']} pág."] if ex.get("paginas") else []
        return [" · ".join([str(ex.get("formato", "")).upper(), *paginas, plural(ex.get('palabras', 0), 'palabra', 'palabras')])]
    if informe.modulo == "github":
        return [f"{len(ex.get('repos') or [])} repos auditados", "repos fijados" if ex.get("fijados") else "repos más recientes"]
    if informe.modulo == "empresas":
        return ["lenguajes: " + (", ".join(ex.get("lenguajes") or []) or "todos")]
    if informe.modulo == "oferta":
        out = [f"{len(ex.get('requisitos') or [])} requisitos reconocidos", plural(len(ex.get('senales') or []), 'señal', 'señales')]
        return out + ([f"CV: {ex['cv']}"] if ex.get("cv") else ["sin CV"])
    if informe.modulo == "coherencia":
        return [f"{len(ex.get('repos_comparados') or [])} repos", f"CV: {ex.get('cv', '')}"]
    if informe.modulo == "linkedin":
        return [f"{len(ex.get('archivos_leidos') or [])} archivos del export leídos", "con CV" if ex.get("con_cv") else "sin CV"]
    if informe.modulo == "entrevista":
        return [f"{len(ex.get('preguntas') or [])} preguntas", "con oferta" if ex.get("oferta") else "sin oferta"]
    if informe.modulo == "demanda":
        return [f"{len(ex.get('ofertas') or [])} ofertas", "con CV" if ex.get("con_cv") else "sin CV"]
    if informe.modulo == "seguimiento":
        n, m = len(ex.get("candidaturas") or []), ex.get("mensajes_por_enviar", 0)
        return [f"{n} candidatura{'s' if n != 1 else ''}", f"{m} mensaje{'s' if m != 1 else ''} que enviar"]
    return []


def texto_celda(valor: Any) -> str:
    """Valor de una fila de empresas listo para mostrar: las listas se unen con comas."""
    if isinstance(valor, (list, tuple, set)):
        return ", ".join(str(v) for v in valor)
    return "" if valor is None else str(valor)


def oferta_de(informe: Informe) -> Optional[Dict[str, List[str]]]:
    """Encaje con la oferta (requisitos, reconocidos, faltan) si el informe lo tiene y reconoce algún requisito."""
    oferta = informe.extra.get("oferta")
    return oferta if isinstance(oferta, dict) and oferta.get("requisitos") else None


def repos_de(informe: Informe) -> List[Dict[str, Any]]:
    """Repos auditados de un informe de perfil, listos para pintar: nota, letra, avisos y lo primero que arreglar."""
    salida = []
    for r in informe.extra.get("repos") or []:
        inf = r.get("informe")
        salida.append({
            "nombre": r["nombre"], "url": r.get("url", ""), "descripcion": r.get("descripcion", ""), "error": r.get("error", ""),
            "nota": inf.nota if inf else None, "letra": inf.letra if inf else "", "critico": bool(inf and inf.criticos),
            "prioridades": [(h.titulo, h.perdidos) for h in inf.prioridades[:3]] if inf else [],
        })
    return salida


def empresas_de(informe: Informe) -> List[Dict[str, Any]]:
    return [f for f in informe.extra.get("empresas") or [] if isinstance(f, dict)]


def grupos(informe: Informe) -> List[Tuple[str, List[Hallazgo]]]:
    """Hallazgos agrupados por categoría, en el orden de los datos del módulo."""
    try:
        nombres: Dict[str, str] = datos.categorias(informe.modulo)
    except KeyError:
        nombres = {}
    orden = list(nombres)
    for h in informe.hallazgos:
        if h.categoria not in nombres:
            nombres[h.categoria] = h.categoria.capitalize()
            orden.append(h.categoria)
    salida = []
    for cid in orden:
        filas = [h for h in informe.hallazgos if h.categoria == cid]
        if filas:
            salida.append((nombres[cid], filas))
    return salida



def requisitos_de(informe: Informe) -> List[Dict[str, Any]]:
    """Requisitos de un informe de oferta con su clase y su estado en el CV (None si no se pasó CV)."""
    return [r for r in informe.extra.get("requisitos") or [] if isinstance(r, dict)] if informe.modulo == "oferta" else []


def senales_de(informe: Informe) -> List[Dict[str, Any]]:
    return [x for x in informe.extra.get("senales") or [] if isinstance(x, dict)] if informe.modulo == "oferta" else []


def repos_comparados_de(informe: Informe) -> List[Dict[str, Any]]:
    """Lo que demuestra cada repo en un informe de coherencia."""
    return [r for r in informe.extra.get("repos_comparados") or [] if isinstance(r, dict)] if informe.modulo == "coherencia" else []


def ats_de(informe: Informe) -> Optional[Dict[str, Any]]:
    """Vista ATS de un informe de CV: las líneas con su sección, los requisitos a resaltar y qué secciones faltan."""
    lineas = informe.extra.get("texto_ats")
    if informe.modulo != "cv" or not isinstance(lineas, list) or not lineas:
        return None
    cfg = datos.ats()
    detectadas = list(informe.extra.get("secciones") or [])
    return {"lineas": lineas, "resaltados": list(informe.extra.get("resaltados_ats") or []), "detectadas": detectadas,
            "faltan": [cfg["secciones"][s] for s in cfg["secciones_esperadas"] if s not in detectadas],
            "nombres": {s: cfg["secciones"].get(s, s.capitalize()) for s in detectadas}}


def agrupar_requisitos(informe: Informe) -> List[Tuple[str, List[Dict[str, Any]]]]:
    """Requisitos agrupados por clase, en orden de importancia."""
    filas = requisitos_de(informe)
    return [(CLASE_REQUISITO[c], [r for r in filas if r["clase"] == c]) for c in CLASE_REQUISITO if any(r["clase"] == c for r in filas)]
