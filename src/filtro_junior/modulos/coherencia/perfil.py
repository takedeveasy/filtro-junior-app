"""Lo que demuestra un repositorio: tests, CI, Docker, demo y tecnologías, a partir de sus archivos y de sus comprobaciones."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from ...nucleo import datos
from ...nucleo.modelo import Informe
from ..repo.calidad import TEST_DE_PLANTILLA, casos_en, es_ruta_de_test
from ..repo.repo import Repo, plataformas_flutter

MAX_MANIFIESTOS = 40
MAX_TESTS_LEIDOS = 200


@dataclass
class PerfilRepo:
    nombre: str
    origen: str = ""                  # ruta o URL que puso el usuario
    github: str = ""                  # «usuario/repo» en minúsculas si se conoce
    tecnologias: List[str] = field(default_factory=list)   # las que el repo usa, con las que implican (Spring Boot -> Java)
    tests: bool = False               # hay tests propios (aunque pocos)
    tests_solidos: bool = False       # varios archivos o casos de test
    casos: int = 0
    ci: bool = False
    ci_nombre: str = ""               # GitHub Actions, GitLab CI…
    docker: bool = False
    demo: bool = False                # enlace de demo desplegada en el README
    despliegue: bool = False          # demo o configuración de despliegue
    fuera_de_compose: List[str] = field(default_factory=list)   # las que se ven sin contar el docker-compose (una base solo ahí no es una decisión tuya)
    clase: str = ""                   # videojuego, movil, escritorio, datos, infra, web-*, otro o ""

    def a_dict(self) -> dict:
        return {"nombre": self.nombre, "origen": self.origen, "github": self.github, "tecnologias": self.tecnologias, "tests": self.tests,
                "casos": self.casos, "ci": self.ci, "ci_nombre": self.ci_nombre, "docker": self.docker, "demo": self.demo,
                "despliegue": self.despliegue, "clase": self.clase}


def _fraccion(informe: Informe, id_corto: str) -> Optional[float]:
    for h in informe.hallazgos:
        if h.id == "repo." + id_corto:
            return h.fraccion
    return None


def casos_de_test(repo: Repo) -> int:
    """Casos de test propios (sin contar los que crea la plantilla del framework)."""
    total = 0
    for f in sorted({f for f in repo.archivos if es_ruta_de_test(f)})[:MAX_TESTS_LEIDOS]:
        texto = repo.leer(f, 300_000)
        total += max(0, casos_en(texto) - len(TEST_DE_PLANTILLA.findall(texto)))
    return total


def _archivos_propios(repo: Repo) -> List[str]:
    generadas = plataformas_flutter(repo)
    return [f for f in repo.archivos if not f.startswith(generadas)] if generadas else repo.archivos


def _tecnologias(repo: Repo, sin_compose: bool = False) -> List[str]:
    cfg = datos.coherencia()
    verificables = set(cfg["tecnologias_verificables"])
    encontradas: Set[str] = set()
    propios = _archivos_propios(repo)      # en Flutter, sin lo que genera `flutter create` (android/, ios/…)
    manifiestos = [f for f in propios if re.search(cfg["manifiestos"], f, re.I)
                   and not (sin_compose and re.search(r"docker-compose|compose" + chr(92) + ".ya?ml", f, re.I))][:MAX_MANIFIESTOS]
    texto = "\n".join(repo.leer(f, 200_000) for f in manifiestos)
    encontradas |= set(datos.encontrar_tecnologias(texto)) & verificables
    for stack in repo.stacks:
        if stack in cfg["stacks"]:
            encontradas.add(cfg["stacks"][stack])
    for f in propios:
        tecnologia = cfg["extensiones"].get(Path(f).suffix.lower())
        if tecnologia:
            encontradas.add(tecnologia)
    if repo.buscar(cfg["plantillas_html"]):      # las vistas de un framework (Blade, Twig, ERB…) son HTML aunque no acaben en .html
        encontradas.add("HTML")
    if repo.buscar(cfg["docker"]):
        encontradas.add("Docker")
    encontradas |= _por_firma(repo, texto, cfg) & verificables
    encontradas |= datos.cubiertas_por(encontradas) & verificables
    orden = list(datos.tecnologias())
    return sorted(encontradas, key=orden.index)


ENTORNO = r"(^|/)(\.env(\.[\w.-]+)?|config/database\.php)$"      # donde un proyecto dice qué base de datos usa (Laravel: DB_CONNECTION)
MAX_FUENTES_FIRMA = 80    # archivos de código que se leen para buscar firmas (mysqli, etc.)


def _por_firma(repo: Repo, manifiestos: str, cfg: Dict[str, Any]) -> Set[str]:
    """Tecnologías por la forma en que aparecen en un repo (ruta o dependencia), no por cómo se nombran en un CV."""
    salida: Set[str] = set()
    codigo = [f for f in _archivos_propios(repo) if Path(f).suffix.lower() in (".php", ".py", ".js", ".ts", ".java", ".cs", ".kt")][:MAX_FUENTES_FIRMA]
    fuentes = chr(10).join(repo.leer(f, 60_000) for f in codigo) if any("codigo" in f for f in cfg["firmas_repo"].values()) else ""
    entorno = chr(10).join(repo.leer(f, 20_000) for f in _archivos_propios(repo) if re.search(ENTORNO, f)) if any("entorno" in f for f in cfg["firmas_repo"].values()) else ""
    for tecnologia, firma in cfg["firmas_repo"].items():
        if "archivos" in firma and repo.buscar(firma["archivos"]):
            salida.add(tecnologia)
        elif "entorno" in firma and re.search(firma["entorno"], entorno, re.I):
            salida.add(tecnologia)
        elif "dependencias" in firma and re.search(firma["dependencias"], manifiestos, re.I):
            salida.add(tecnologia)
        elif "codigo" in firma and re.search(firma["codigo"], fuentes, re.I):
            salida.add(tecnologia)
    return salida


def _ci(repo: Repo) -> str:
    for nombre, patron in datos.coherencia()["ci"].items():
        if repo.buscar(patron):
            return nombre
    return ""


def _github_de(repo: Repo, origen: str) -> str:
    """«usuario/repo» en minúsculas: de la URL que puso el usuario o del remoto `origin` del repo."""
    candidatos = [origen]
    remoto = repo.git("remote", "get-url", "origin")
    if remoto:
        candidatos.append(remoto.strip())
    for texto in candidatos:
        m = re.search(r"github\.com[/:]([A-Za-z0-9-]+)/([A-Za-z0-9._-]+?)(?:\.git)?/?$", texto.strip())
        if m:
            return f"{m.group(1)}/{m.group(2)}".lower()
    return ""


def perfil_de(repo: Repo, informe: Informe, origen: str = "") -> PerfilRepo:
    """Perfil de un repo ya cargado y auditado (`informe` es su informe de módulo repo)."""
    tests = _fraccion(informe, "tests")
    demo, despliegue = _fraccion(informe, "demo"), _fraccion(informe, "despliegue")
    ci = _ci(repo)
    return PerfilRepo(
        nombre=repo.nombre or Path(origen).name or "repositorio", origen=origen, github=_github_de(repo, origen),
        tecnologias=_tecnologias(repo), tests=bool(tests and tests >= 0.3), tests_solidos=bool(tests and tests >= 0.6),
        casos=casos_de_test(repo) if tests and tests >= 0.3 else 0, ci=bool(ci), ci_nombre=ci, docker=bool(repo.buscar(datos.coherencia()["docker"])),
        fuera_de_compose=_tecnologias(repo, sin_compose=True), clase=repo.clase, demo=bool(demo and demo >= 0.999), despliegue=bool((demo and demo >= 0.999) or (despliegue and despliegue >= 0.999)),
    )


def mejor_perfil(informes: List[Informe], perfiles: List[PerfilRepo]) -> Optional[PerfilRepo]:
    """El perfil del repo mejor puntuado (informes y perfiles van en el mismo orden); a igualdad, el primero."""
    pares = list(zip(informes, perfiles))
    if not pares:
        return None
    return max(pares, key=lambda p: p[0].nota)[1]
