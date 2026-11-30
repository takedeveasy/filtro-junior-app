"""Lo que se sabe del usuario y de sus candidaturas para rellenar mensajes y «Esta semana»: su mejor proyecto, su demo, su ciudad…"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from ..modulos import seguimiento
from ..modulos.seguimiento import Tabla
from ..nucleo import datos
from .candidatura import Candidatura, es_url
from .ejecucion import carpeta_historial, nombre_de_repo, oferta_guardada, ruta_de_oferta  # noqa: F401


def _unir(items: List[str], idioma: str = "es") -> str:
    return ", ".join(items[:-1]) + (" and " if idioma == "en" else " y ") + items[-1] if len(items) > 1 else "".join(items)


def ruta_seguimiento(c: Candidatura) -> Path:
    """`mi-candidatura/candidaturas.csv`."""
    return c.carpeta / seguimiento.ARCHIVO


def leer_seguimiento(c: Candidatura) -> Tabla:
    return seguimiento.leer(ruta_seguimiento(c))


def _informes_de_repos(c: Candidatura) -> List[Dict[str, Any]]:
    """El último informe guardado de cada repo del historial."""
    carpeta = carpeta_historial(c)
    if not carpeta.is_dir():
        return []
    ultimos: Dict[str, Dict[str, Any]] = {}
    for ruta in sorted(carpeta.glob("*-repo-*.json")):
        try:
            d = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and d.get("modulo") == "repo" and d.get("herramienta") == "filtro-junior":
            ultimos[str((d.get("extra") or {}).get("repo") or d.get("objetivo"))] = d
    return list(ultimos.values())


def nombre_de_informe(d: Dict[str, Any]) -> str:
    return str((d.get("extra") or {}).get("repo") or d.get("objetivo") or "")


def proyecto_principal(c: Candidatura, nombre: str = "") -> Tuple[str, str]:
    """(nombre, enlace) del repo mejor puntuado del historial; el enlace es su demo o, si no hay, su URL de GitHub.

    Sin historial, el primer repo de la candidatura (y su URL si lo es).
    """
    informes = _informes_de_repos(c)
    if informes:
        elegido = [d for d in informes if nombre and nombre_de_informe(d).lower() == nombre.lower()]
        mejor = elegido[0] if elegido else max(informes, key=lambda d: int(d.get("nota", 0)))
        nombre = str((mejor.get("extra") or {}).get("repo") or mejor.get("objetivo") or "")
        demo = next((e for h in mejor.get("hallazgos", []) if h.get("id") == "repo.demo" and h.get("estado") == "ok" for e in h.get("evidencia", [])
                     if str(e).startswith("http")), "")
        url = next((r for r in c.repos if es_url(r) and nombre_de_repo(c, r).lower() == nombre.lower()), "")
        return nombre, demo or url
    for repo in c.repos:
        return nombre_de_repo(c, repo), repo if es_url(repo) else ""
    return "", ""


def _tecnologias_de(c: Candidatura, proyecto: str) -> List[str]:
    """Las tecnologías que demuestra ese repo (sin las que otra ya implica), de su último informe; vacío si no se sabe."""
    for d in _informes_de_repos(c):
        if nombre_de_informe(d).lower() == proyecto.lower():
            todas = [str(t) for t in (d.get("extra") or {}).get("tecnologias", [])]
            implicadas = datos.cubiertas_por(todas)
            return [t for t in todas if t not in implicadas]
    return []


def texto_de_oferta(c: Candidatura, fila: Any) -> str:
    """El texto de la oferta guardada de esa candidatura ('' si no hay)."""
    encontrada = ruta_de_oferta(c, fila)
    return encontrada[1] if encontrada else ""


def _proyecto_que_encaja(c: Candidatura, oferta: str) -> str:
    """El repo cuyas tecnologías más coinciden con lo que pide la oferta ('' si ninguno coincide mejor que otro)."""
    from ..modulos.oferta.requisitos import clasificar
    pedidas = {n for r in clasificar(oferta) for n in [r.tecnologia, *r.alternativas]}
    puntos = [(len(pedidas & {str(t) for t in (d.get("extra") or {}).get("tecnologias", [])}), nombre_de_informe(d)) for d in _informes_de_repos(c)]
    puntos = [(n, nombre) for n, nombre in puntos if n > 0]
    if not puntos:
        return ""
    mejor = max(puntos)
    return mejor[1] if sum(1 for n, _ in puntos if n == mejor[0]) == 1 else ""


def contexto_mensajes(c: Candidatura, idioma: str = "es", destacado: str = "", oferta: str = "") -> Dict[str, str]:
    """Los datos del usuario con los que se rellenan los mensajes.

    El proyecto (y su enlace y sus tecnologías) es el destacado de la candidatura si lo hay, y si no el mejor repo; el stack son las
    tecnologías de ese repo, no las que el usuario puso en general. En inglés, la lista se une con «and»."""
    if not destacado and oferta:
        destacado = _proyecto_que_encaja(c, oferta)      # el repo que enseña lo que la oferta pide, no el de mejor nota
    proyecto, enlace = proyecto_principal(c, destacado)
    if not enlace and c.github:
        enlace = f"https://github.com/{c.github}"
    del_repo = _tecnologias_de(c, proyecto) if proyecto else []
    return {"usuario": c.nombre, "ciudad": c.ciudad_principal(), "formacion": c.formacion, "stack": _unir((del_repo or c.stack)[:3], idioma),
            "proyecto": proyecto, "enlace": enlace}


def informe_de_seguimiento(c: Candidatura, hoy) -> Any:
    """El informe del seguimiento de una candidatura (con la radiografía de las ofertas en estado «oferta»)."""
    tabla = leer_seguimiento(c)
    return tabla, seguimiento.analizar(tabla, hoy, lambda fila: oferta_guardada(c, fila))
