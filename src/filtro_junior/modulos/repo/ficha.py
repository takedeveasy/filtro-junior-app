"""La ficha de un proyecto: lo concreto y comprobable que se puede contar de él (qué es, cuántos tests y endpoints, qué prácticas usa,
qué fallos ha arreglado), sacado de leer el repo. La usan LinkedIn y el resto de textos propuestos para no escribir frases genéricas."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from ...nucleo import datos
from ...nucleo.modelo import Informe
from ..coherencia.perfil import PerfilRepo
from .clase import es_readme_de_plantilla, etiqueta_demo
from .repo import Repo

# Lo que se cuenta de cada hecho del código, en el orden en que se cuenta.
PRACTICAS = [
    ("transaccion", "transacciones para no dejar datos a medias"),
    ("validacion", "validación de todo lo que entra en la API"),
    ("contrasenas-con-hash", "contraseñas guardadas con hash"),
    ("jwt", "autenticación con JWT"),
]
# Librerías (por su nombre en datos/entrevista_codigo.json) que dicen algo de cómo trabajas.
LIBRERIAS = {
    "Testcontainers": "tests de integración contra una base de datos real con Testcontainers",
    "migraciones de base de datos": "migraciones de base de datos versionadas",
    "OpenAPI/Swagger": "API documentada con OpenAPI",
    "Spring Security": "seguridad con Spring Security",
    "tests de extremo a extremo": "tests de extremo a extremo",
    "Testing Library": "tests de componentes con Testing Library",
    "TanStack Query/SWR": "datos del servidor con caché y reintentos",
    "Celery": "tareas en segundo plano con Celery",
    "WebSockets": "tiempo real con WebSockets",
}


SECUNDARIAS = {"HTML", "CSS"}


def primera_frase(readme: str) -> str:
    """La primera frase con contenido del README (sin títulos, insignias ni enlaces sueltos); vacía si no hay.

    Un párrafo de Markdown puede ocupar varias líneas: se juntan antes de cortar la frase. Si es muy larga se corta en una palabra."""
    parrafo: List[str] = []
    for linea in readme.splitlines() + [""]:
        t = linea.strip()
        if t and not t.startswith(("#", "![", "[![", "|", "```", "<", "- ", "* ", ">", "---", "===")):
            parrafo.append(t)
            continue
        texto = " ".join(parrafo)
        parrafo = []
        if len(texto) < 30:
            continue
        texto = re.sub(r"(?<!\w)[*_]+|[*_]+(?!\w)|`", "", re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", texto))
        frase = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])", texto)[0].strip()
        if len(frase) > 180:
            return frase[:180].rsplit(" ", 1)[0].rstrip(",;:(") + "…"
        return frase.rstrip(".") + "."
    return ""


def url_demo(informe: Optional[Informe]) -> str:
    for h in (informe.hallazgos if informe else []):
        if h.id == "repo.demo" and h.estado == "ok":
            return next((e for e in h.evidencia if e.startswith("http")), "")
    return ""


def ficha(repo: Repo, perfil: PerfilRepo, informe: Optional[Informe] = None) -> Dict[str, Any]:
    """Los datos de un proyecto para escribir sobre él. Todo sale del repo: si algo no se encuentra, no se cuenta."""
    from ..entrevista import codigo  # aquí y no arriba: entrevista también usa este módulo

    try:
        hechos = codigo.hechos_del_repo(repo)
    except Exception:  # leer el código es un extra: si falla, la ficha sale con lo básico
        hechos = []
    tipos = {h.tipo for h in hechos}
    endpoints = sorted({(h.valores["metodo"], h.valores["ruta"]) for h in hechos if h.tipo == "endpoint"})
    librerias = [h.valores["libreria"] for h in hechos if h.tipo == "libreria"]
    nombres_lib = {datos.cargar("entrevista_codigo")["librerias"][h.valores["clave"]]["nombre"] for h in hechos if h.tipo == "libreria"}
    practicas = [frase for tipo, frase in PRACTICAS if tipo in tipos] + [frase for nombre, frase in LIBRERIAS.items() if nombre in nombres_lib]
    if perfil.ci:
        practicas.append(f"integración continua en {perfil.ci_nombre or 'CI'}")
    if perfil.docker:
        practicas.append("arranque con Docker")
    arreglos = [h.valores["commit"] for h in hechos if h.tipo == "commit-arreglo"][:3]
    hojas = [t for t in perfil.tecnologias if t not in datos.cubiertas_por(perfil.tecnologias)] or list(perfil.tecnologias)
    # HTML y CSS no dicen nada si hay algo más: se nombran solo cuando son todo lo que hay.
    principales = [t for t in hojas if t not in SECUNDARIAS] or hojas
    # Lo que el repo demuestra, también lo que no es una tecnología del código: git, tests, CI, Docker y una API REST.
    demuestra = list(perfil.tecnologias) + [t for t, si in (("Git", len(repo.commits) >= 5), ("Testing", perfil.tests), ("CI/CD", perfil.ci),
                                                             ("Docker", perfil.docker), ("REST", len(endpoints) >= 3)) if si and t not in perfil.tecnologias]
    return {
        "nombre": perfil.nombre or repo.nombre, "github": perfil.github, "url": f"https://github.com/{perfil.github}" if perfil.github else "",
        "demo": url_demo(informe), "que_es": "" if es_readme_de_plantilla(repo.readme) else primera_frase(repo.readme), "tecnologias": demuestra, "principales": principales[:4],
        "clase": perfil.clase, "casos": perfil.casos, "tests": perfil.tests, "endpoints": len(endpoints), "practicas": practicas, "librerias": librerias[:8],
        "arreglos": arreglos, "commits": len(repo.commits), "nota": informe.nota if informe is not None else -1,
        "pendientes": [h.titulo for h in (informe.prioridades if informe is not None else [])][:3],
    }


def cifras(f: Dict[str, Any]) -> List[str]:
    """«48 tests», «12 endpoints», «demo online»: lo que se puede comprobar, de más a menos convincente."""
    salida: List[str] = []
    if f.get("demo"):
        salida.append(etiqueta_demo(f.get("clase", "")))
    if f.get("casos"):
        salida.append(f"{f['casos']} test" if f["casos"] == 1 else f"{f['casos']} tests")
    elif f.get("tests"):
        salida.append("tests automáticos")
    if f.get("endpoints", 0) >= 3:
        salida.append(f"{f['endpoints']} endpoints")
    return salida
