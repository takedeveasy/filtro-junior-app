"""Salida JSON con esquema versionado y común a todos los módulos."""

from __future__ import annotations

import json
from typing import Any, Dict

from ..nucleo.modelo import Hallazgo, Informe
from ..nucleo.puntuacion import nota_potencial

ESQUEMA = 2
HERRAMIENTA = "filtro-junior"
# Lo que sale del CV del usuario (su texto): no va al JSON ni al historial salvo que se pida con --incluir-texto.
CLAVES_DE_TEXTO = ("texto_ats", "resaltados_ats", "vinetas", "mejor_linea")


def _hallazgo(h: Hallazgo) -> Dict[str, Any]:
    return {
        "id": h.id,
        "modulo": h.modulo,
        "categoria": h.categoria,
        "titulo": h.titulo,
        "estado": h.estado,
        "peso": h.peso,
        "puntos": h.puntos,
        "perdidos": h.perdidos,
        "gravedad": h.gravedad,
        "esfuerzo": h.esfuerzo,
        "critico": h.critico,
        "detalle": h.detalle,
        "por_que": h.por_que,
        "como": h.como,
        "ejemplo": h.ejemplo,
        "evidencia": h.evidencia,
    }


def _plano(valor: Any) -> Any:
    """Convierte lo que haya en `extra` (informes anidados, conjuntos…) en algo que JSON entienda."""
    if isinstance(valor, Informe):
        return a_dict(valor)
    if isinstance(valor, dict):
        return {str(k): _plano(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_plano(v) for v in valor]
    if isinstance(valor, (set, frozenset)):
        return sorted(_plano(v) for v in valor)
    return valor


def a_dict(informe: Informe, incluir_texto: bool = False) -> Dict[str, Any]:
    extra = {k: v for k, v in informe.extra.items() if incluir_texto or k not in CLAVES_DE_TEXTO}
    datos: Dict[str, Any] = {
        "herramienta": HERRAMIENTA,
        "esquema": ESQUEMA,
        "version": informe.version,
        "modulo": informe.modulo,
        "objetivo": informe.objetivo,
        "fecha": informe.fecha,
        "nota": informe.nota,
        "nota_sin_tope": informe.nota_sin_tope,
        "letra": informe.letra,
        "etiqueta": informe.etiqueta,
        "resumen": informe.resumen,
        "categorias": [{"id": c.id, "nombre": c.nombre, "puntos": round(c.puntos, 1), "max": c.max, "porcentaje": c.porcentaje}
                       for c in informe.categorias],
        "hallazgos": [_hallazgo(h) for h in informe.hallazgos],
        "prioridades": [h.id for h in informe.prioridades],
        "avisos": informe.avisos,
        "extra": _plano(extra),
    }
    plan = informe.extra.get("plan") if informe.modulo == "plan" else None
    if plan:
        datos["prioridades"] = [t["id"] for t in plan["tareas"]]
        datos["nota_potencial"] = plan["nota_final_estimada"] if informe.puntua else None
    else:
        datos["nota_potencial"] = nota_potencial(informe) if informe.puntua else None
    cmp = informe.comparacion
    if cmp:
        datos["comparacion"] = {"nota_anterior": cmp.nota_anterior, "fecha_anterior": cmp.fecha_anterior, "delta": cmp.delta(informe.nota),
                                "mejorados": cmp.mejorados, "empeorados": cmp.empeorados, "mismo_objetivo": cmp.mismo_objetivo}
    return datos


def renderizar(informe: Informe, incluir_texto: bool = False) -> str:
    return json.dumps(a_dict(informe, incluir_texto), ensure_ascii=False, indent=2)
