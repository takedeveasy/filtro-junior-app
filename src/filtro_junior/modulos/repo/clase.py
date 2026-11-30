"""Clase de proyecto (móvil, datos, infraestructura…) y ecosistema (Maven, .NET, pip…) de un repositorio.

Con ellos el informe deja de dar a todos los consejos de una web con Node: cada clase dice qué cuenta como demo y como
despliegue, y cada ecosistema trae sus comandos. Reglas y textos en `datos/clases_proyecto.json`.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from ...nucleo import datos

if TYPE_CHECKING:
    from .repo import Repo

MAX_ARCHIVOS = 8          # archivos de cada tipo que se leen para decidir (manifiestos, yaml…)
LIMITE_LECTURA = 200_000


def cfg() -> Dict[str, Any]:
    return datos.cargar("clases_proyecto")


def _cumple(repo: "Repo", clase: Dict[str, Any]) -> bool:
    detectar = clase.get("detectar") or {}
    if any(repo.buscar(rx) for rx in detectar.get("archivos", [])):
        return True
    for ruta, patron in detectar.get("contenido", []):
        rx = re.compile(patron)
        if any(rx.search(repo.leer(f, LIMITE_LECTURA)) for f in repo.buscar(ruta)[:MAX_ARCHIVOS]):
            return True
    return False


def clase_de(repo: "Repo") -> str:
    """Clase del proyecto: videojuego, movil, escritorio, datos, infra, web-back, web-front, web-full, otro (programa sin web) o '' si no se sabe."""
    c = cfg()
    cumplidas = [n for n in c["orden_clases"] if _cumple(repo, c["clases"][n])]
    for n in list(cumplidas):      # una app Django con pandas es una web, no un proyecto de datos (G7)
        for vencida, reglas in c["clases"][n].get("gana_a", {}).items():
            if vencida in cumplidas and _cumple(repo, {"detectar": {"contenido": reglas}}):
                cumplidas.remove(vencida)
    otras = [n for n in cumplidas if not n.startswith("web-")]
    if otras:
        return otras[0]
    web = [n for n in cumplidas if n.startswith("web-")]
    if web:
        return "web-full" if len(web) == 2 else web[0]
    return "otro" if ecosistema_de(repo) in c["otro_ecosistemas"] else ""   # un programa, script o librería sin web ni nada más concreto


def ecosistema_de(repo: "Repo") -> str:
    """Gestor de dependencias principal (maven, gradle, dotnet, python, npm…) o ''. El primero que aparece en el orden del fichero de datos."""
    ecosistemas = sorted(cfg()["ecosistemas"].items(), key=lambda par: not par[1].get("primero"))   # un juego trae .csproj, pero manda su motor
    for nombre, eco in ecosistemas:
        if any(repo.buscar(rx) for rx in eco["detectar"]):
            return nombre
    return ""


def nombre_de_clase(clase: str) -> str:
    return cfg()["clases"].get(clase, {}).get("nombre", "")


def _bloque(repo: "Repo", clave: str) -> Dict[str, Any]:
    return cfg()["clases"].get(repo.clase, {}).get(clave) or {}


def demo_propia(repo: "Repo", enlaces: List[str]) -> Optional[Tuple[str, str]]:
    """(texto, url) de la demo que cuenta para esta clase de proyecto (un APK, un notebook publicado, un diagrama…), o None.
    La url va vacía cuando la demo está en el propio README (un diagrama, un GIF) y no hay nada que sondear."""
    demo = _bloque(repo, "demo")
    if not demo.get("ok"):
        return None
    if demo.get("enlaces"):
        for url in enlaces:
            if re.search(demo["enlaces"], url, re.I):
                return f"{demo['ok']}: {url}", url
    if demo.get("readme") and re.search(demo["readme"], repo.readme or ""):
        return f"{demo['ok']} en el README.", ""
    return None


def demo_valida(repo: "Repo", enlaces: List[str]) -> Optional[str]:
    """Qué demo cuenta para esta clase de proyecto, o None."""
    propia = demo_propia(repo, enlaces)
    return propia[0] if propia else None


def stack_visible(tecnologias: List[str], clase: str = "", maximo: int = 5) -> List[str]:
    """Lo que se cuenta del stack: el lenguaje primero y luego frameworks y herramientas, sin lo que otra ya implica ni HTML/CSS/SQL sueltos.

    HTML y CSS solo cuentan en un proyecto web (en uno de infraestructura o Android son archivos de documentación)."""
    catalogo = list(datos.tecnologias())
    web = clase in ("", "web-front", "web-full", "web-back")
    util = [t for t in tecnologias if (web or t not in ("HTML", "CSS")) and not (t == "JavaScript" and "TypeScript" in tecnologias)]
    if "Kotlin" in util:
        util = [t for t in util if t != "Java"]      # JUnit o Gradle traen Java de rebote; un proyecto Kotlin se cuenta en Kotlin
    lenguajes = [t for t in util if t in catalogo[:catalogo.index("Spring Boot")] and t not in ("HTML", "CSS", "SQL")][:2]
    implicadas = datos.cubiertas_por(util) - set(lenguajes)
    otras = [t for t in util if t not in implicadas and t not in lenguajes]
    return (lenguajes + otras)[:maximo]


def titulo_de_clase(repo: "Repo", id: str) -> Optional[str]:
    """El título de «demo» o «despliegue» propio de esta clase («Tiene una build jugable enlazada» en un juego), o None."""
    bloque = {"repo.demo": "demo", "repo.despliegue": "despliegue"}.get(id)
    return _bloque(repo, bloque).get("titulo") if bloque else None


def etiqueta_demo(clase: str, ingles: bool = False) -> str:
    """Cómo llamar a la demo de esta clase: «demo online» para una web, «APK descargable» para una app móvil…"""
    demo = cfg()["clases"].get(clase, {}).get("demo") or {}
    return demo.get("etiqueta_en" if ingles else "etiqueta") or ("live demo" if ingles else "demo online")


def frase_demo(clase: str, url: str = "") -> str:
    """«Está desplegado y se puede probar en…» solo para una web; para el resto, lo que de verdad es su demo."""
    frase = (cfg()["clases"].get(clase, {}).get("demo") or {}).get("frase")
    if frase:
        return frase.format(en=f" en {url}" if url else "")
    return f"Está desplegado y se puede probar en {url}." if url else "Está desplegado y se puede probar online."


def es_readme_de_plantilla(readme: str) -> bool:
    """¿El README es el que deja Vite, Create React App, Spring Initializr o similar, sin tocar?"""
    return bool(re.search(cfg()["readme_plantilla"], readme or "", re.M))


def despliegue_valido(repo: "Repo") -> Optional[str]:
    """Qué cuenta como despliegue para esta clase (fastlane, un instalador, un workflow de terraform…), o None."""
    from .ci import archivos_ci  # aquí y no arriba: ci importa las comprobaciones
    despliegue = _bloque(repo, "despliegue")
    if despliegue.get("archivos"):
        archivos = repo.buscar(despliegue["archivos"])
        if archivos:
            return "Configuración de despliegue: " + ", ".join(archivos[:3])
    if despliegue.get("ci"):
        flujo = "\n".join(repo.leer(f) for f in archivos_ci(repo))
        if re.search(despliegue["ci"], flujo, re.I):
            return "El CI ejecuta el despliegue o la build de la entrega."
    return None


def consejo(repo: "Repo", id: str) -> Optional[Dict[str, str]]:
    """«Cómo arreglarlo» y ejemplo de esta clase o ecosistema para la comprobación `id`, en lugar del genérico (que supone web con Node)."""
    c = cfg()
    # Lo más concreto primero: clase y ecosistema («movil/gradle»: nada de «gradlew run»), luego la clase sola («infra»: nada de «lógica de negocio»).
    for clave in (f"{repo.clase}/{repo.ecosistema}", repo.clase):
        propio = c.get("consejos_clase", {}).get(clave, {}).get(id)
        if propio:
            return dict(propio)
    bloque = {"repo.demo": "demo", "repo.despliegue": "despliegue"}.get(id)
    if bloque:
        propio = _bloque(repo, bloque)
        return {"como": propio["como"], "ejemplo": propio["ejemplo"]} if propio.get("como") else None
    propio = c["consejos"].get(repo.ecosistema, {}).get(id)
    if propio:
        return dict(propio)
    eco = c["ecosistemas"].get(repo.ecosistema) or {}
    plantilla = c["plantillas"].get(id)
    if not plantilla or "test" not in eco or (id == "repo.lockfile" and "lockfile" not in eco):
        return None      # Node, o un ecosistema sin comandos propios: vale el consejo genérico
    return {k: v.format(**eco) for k, v in plantilla.items()}
