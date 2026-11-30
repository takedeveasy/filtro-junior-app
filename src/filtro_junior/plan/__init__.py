"""Plan de acción: carpeta `mi-candidatura/`, asistente de inicio, ejecución de los módulos, nota global y plan semanal."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from ..informes import html as informe_html
from ..informes import json as informe_json
from ..informes import markdown as informe_md
from ..nucleo.modelo import Informe
from ..nucleo.puntuacion import puntos_que_sube
from . import calculo, ejecucion
from .candidatura import Candidatura


def generar(c: Candidatura, sin_red: bool = False, progreso: Callable[[str], None] = lambda s: None,
            auditar_github: Optional[Callable[..., Informe]] = None, clonador: Optional[Callable[[str], Path]] = None,
            ahora: Optional[datetime] = None, informes_html: bool = False) -> Tuple[Informe, List[Path]]:
    """Ejecuta los módulos, guarda cada informe y el plan en `historial/` y escribe `plan.html` y `plan.md`.

    Devuelve el informe del plan y las rutas guardadas en el historial.
    """
    ahora = ahora or datetime.now()
    previos = ejecucion.planes_anteriores(c)
    ej = ejecucion.ejecutar(c, sin_red, progreso, auditar_github, clonador, ahora.date())
    informe = calculo.construir(c, ej, previos[-1] if previos else None, ahora)
    guardados = ejecucion.guardar_historial(c, ej, ahora)
    guardados.append(ejecucion.guardar_informe(c, "plan", informe, ahora))
    c.carpeta.mkdir(parents=True, exist_ok=True)
    (c.carpeta / "plan.html").write_text(informe_html.renderizar(informe), encoding="utf-8")
    (c.carpeta / "plan.md").write_text(informe_md.renderizar(informe), encoding="utf-8")
    if informes_html:
        escribir_informes_html(c, ej)
    return informe, guardados


def resumen_de_repo(informe: Informe, n: int = 5) -> dict:
    """Lo que enseña la tarjeta de un proyecto en el panel: su nota y sus primeras prioridades, con lo que ganaría arreglándolas."""
    return {"nota": informe.nota, "letra": informe.letra, "etiqueta": informe.etiqueta, "fecha": informe.fecha,
            "pendientes": [{"titulo": h.titulo, "detalle": h.detalle, "gravedad": h.gravedad, "critico": h.urgente, "puntos": puntos_que_sube(informe, h)}
                           for h in informe.prioridades[:n]],
            "total_pendientes": len(informe.prioridades),
            "en_tu_codigo": [{k: r[k] for k in ("titulo", "donde", "gravedad")} for r in (informe.extra.get("revision_codigo") or [])[:3]]}


def escribir_informes_html(c: Candidatura, ej: ejecucion.Ejecucion) -> List[Path]:
    """Escribe en `informes/` el informe HTML de cada cosa analizada (lo que muestra el panel)."""
    carpeta = c.ruta("informes")
    carpeta.mkdir(parents=True, exist_ok=True)
    escritos: List[Path] = []

    def escribir(nombre: str, informe: Informe) -> None:
        ruta = carpeta / f"{nombre}.html"
        ruta.write_text(informe_html.renderizar(informe), encoding="utf-8")
        escritos.append(ruta)

    if ej.cv:
        escribir("cv", ej.cv)
    resumen_ofertas = {}
    for nombre, informe in ej.ofertas:
        clave = "oferta-" + ejecucion._slug(nombre)
        escribir(clave, informe)
        senales = informe.extra.get("senales", [])
        resumen_ofertas[clave] = {"encaje": informe.extra.get("encaje"), "no_programacion": bool(informe.extra.get("no_programacion")), "requisitos": len(informe.extra.get("requisitos", [])),
                                  "senales": {t: sum(1 for x in senales if x["tipo"] == t) for t in ("alerta", "info", "positiva")}}
    if resumen_ofertas:
        archivo = carpeta / "ofertas.json"
        try:
            previo = json.loads(archivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previo = {}
        previo.update(resumen_ofertas)
        archivo.write_text(json.dumps(previo, ensure_ascii=False, indent=2), encoding="utf-8")
    resumen_repos = {}
    for cfg, informe in zip(ej.repos_origen, ej.repos):
        clave = ejecucion.clave_repo(c, cfg)
        escribir(clave, informe)
        resumen_repos[clave] = resumen_de_repo(informe)
    if resumen_repos:
        archivo = carpeta / "repos.json"
        try:
            previo = json.loads(archivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previo = {}
        previo.update(resumen_repos)
        archivo.write_text(json.dumps(previo, ensure_ascii=False, indent=2), encoding="utf-8")
    if ej.github:
        escribir("github", ej.github)
    if ej.coherencia:
        escribir("coherencia", ej.coherencia)
    if ej.linkedin:
        escribir("linkedin", ej.linkedin)
        (carpeta / "linkedin.json").write_text(informe_json.renderizar(ej.linkedin), encoding="utf-8")
    if ej.demanda:
        escribir("demanda", ej.demanda)
    if ej.seguimiento:
        escribir("seguimiento", ej.seguimiento)
    return escritos


def evolucion(c: Candidatura) -> List[Tuple[str, int, int]]:
    """(fecha, nota global, tareas pendientes) de cada plan guardado, del más antiguo al más reciente."""
    return [(str(p["fecha"])[:16].replace("T", " "), int(p["nota"]), len(p["extra"]["plan"]["tareas"])) for p in ejecucion.planes_anteriores(c)]
