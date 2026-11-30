"""Ejecuta los módulos que tienen datos para una candidatura y guarda cada informe en `historial/`."""

from __future__ import annotations

import re
import shutil
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .. import red
from ..informes import json as informe_json
from ..modulos import buscador as modulo_buscador
from ..modulos import coherencia as modulo_coherencia
from ..modulos import cv as modulo_cv
from ..modulos import demanda as modulo_demanda
from ..modulos import github as modulo_github
from ..modulos import linkedin as modulo_linkedin
from ..modulos import oferta as modulo_oferta
from ..modulos import repo as modulo_repo
from ..modulos import seguimiento as modulo_seguimiento
from ..modulos.coherencia.perfil import PerfilRepo, mejor_perfil, perfil_de
from ..modulos.oferta.encaje import EvidenciaCV
from ..modulos.repo.ficha import ficha as ficha_de_repo
from ..modulos.repo.repo import AVISO_SIN_HISTORIAL, borrar_temporal, cargar, es_url, obtener
from ..modulos.seguimiento import Fila
from ..nucleo import datos, puntuacion
from ..nucleo.modelo import Informe
from .candidatura import Candidatura

INSTALAR_GIT = (
    "Windows: winget install --id Git.Git · macOS: xcode-select --install · Linux: sudo apt install git"
)


@dataclass
class Problema:
    """Algo que ha impedido analizar una parte: qué ha pasado y cómo se arregla."""

    area: str          # cv | proyectos | github | encaje | coherencia
    objetivo: str      # el repo, el CV, la oferta…
    motivo: str
    arreglo: str


@dataclass
class Ejecucion:
    cv: Optional[Informe] = None
    documento: Optional[modulo_cv.Documento] = None          # el CV leído (para compararlo con las ofertas y con los repos)
    ofertas: List[Tuple[str, Informe]] = field(default_factory=list)   # (nombre de la oferta, su informe; con nota si hay CV)
    repos: List[Informe] = field(default_factory=list)
    repos_origen: List[str] = field(default_factory=list)   # lo que puso el usuario para cada informe de `repos` (ruta o URL)
    perfiles: List[PerfilRepo] = field(default_factory=list)  # lo que demuestra cada repo de `repos`, en el mismo orden
    fichas: List[Dict[str, Any]] = field(default_factory=list)   # lo que se puede contar de cada repo (repo/ficha.py), en el mismo orden
    github: Optional[Informe] = None
    coherencia: Optional[Informe] = None
    linkedin: Optional[Informe] = None
    demanda: Optional[Informe] = None                        # mapa de demanda (con 5 ofertas o más)
    seguimiento: Optional[Informe] = None                    # tus candidaturas y «Esta semana» (no puntúa)
    textos_ofertas: List[Tuple[str, str]] = field(default_factory=list)   # (nombre, texto) de cada oferta leída
    problemas: List[Problema] = field(default_factory=list)
    avisos: List[str] = field(default_factory=list)

    def informes(self) -> List[Tuple[str, Informe]]:
        """(nombre de archivo del historial sin fecha ni extensión, informe) de todo lo que se ha analizado."""
        salida: List[Tuple[str, Informe]] = []
        if self.cv:
            salida.append(("cv", self.cv))
        salida += [("oferta-" + _slug(nombre), inf) for nombre, inf in self.ofertas]
        salida += [("repo-" + _slug(str(inf.extra.get("repo", inf.objetivo))), inf) for inf in self.repos]
        if self.github:
            salida.append(("github-" + _slug(self.github.objetivo), self.github))
        if self.coherencia:
            salida.append(("coherencia", self.coherencia))
        if self.linkedin:
            salida.append(("linkedin", self.linkedin))
        if self.demanda:
            salida.append(("demanda", self.demanda))
        return salida


def _slug(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9]+", "-", sin_tildes).strip("-")[:60] or "x"


def nombre_desde_url(url: str) -> str:
    m = re.search(r"([^/:]+?)(\.git)?/?$", url)
    return m.group(1) if m else "repositorio"


def nombre_de_repo(c: Candidatura, repo_cfg: str) -> str:
    """Nombre corto de un repo de la candidatura: el de la URL o el de su carpeta."""
    return nombre_desde_url(repo_cfg) if es_url(repo_cfg) else Path(c.ruta_de_repo(repo_cfg)).name


def clave_repo(c: Candidatura, repo_cfg: str) -> str:
    """Nombre de archivo (sin extensión) del informe HTML de un repo en `informes/`."""
    return "repo-" + _slug(nombre_de_repo(c, repo_cfg))


def _repos(c: Candidatura, ej: Ejecucion, sin_red: bool, progreso: Callable[[str], None], clonador: Callable[[str], Path]) -> None:
    if not c.repos:
        ej.problemas.append(Problema("proyectos", "repos", "No has indicado ningún repositorio.",
                                     "Añádelos con: filtro inicio (o escribe sus rutas en «repos» de candidatura.json)."))
        return
    sin_git = shutil.which("git") is None
    for repo_cfg in c.repos:
        ruta_o_url = c.ruta_de_repo(repo_cfg)
        nombre = nombre_desde_url(repo_cfg) if es_url(repo_cfg) else Path(ruta_o_url).name
        if es_url(repo_cfg) and sin_red:
            ej.problemas.append(Problema("proyectos", nombre, "Se ha omitido porque es una URL y has usado --sin-red.",
                                         "Ejecuta filtro plan sin --sin-red, o clónalo y pon su carpeta en candidatura.json."))
            continue
        tmp = None
        try:
            progreso(f"Revisando el repositorio {nombre}…")
            if es_url(repo_cfg):
                ruta = clonador(repo_cfg)
                tmp = ruta.parent
                repo = cargar(str(ruta))
                repo.nombre = nombre
            else:
                repo = cargar(ruta_o_url)
            if not repo.archivos:          # como `filtro repo`: sin nada que analizar no hay nota que inventar
                ej.problemas.append(Problema("proyectos", nombre, f"«{nombre}» no tiene archivos que analizar: está vacía o todo lo que hay se ignora.",
                                             "Comprueba que es la carpeta del proyecto y no una carpeta vacía o la de fuera."))
                continue
            informe = modulo_repo.auditar(repo, ruta_o_url)
            perfil = perfil_de(repo, informe, repo_cfg)
            if es_url(repo_cfg) and not repo.es_git:
                informe.avisos.append(AVISO_SIN_HISTORIAL)
            elif sin_git and not repo.es_git:
                informe.avisos.append("No encuentro git en este ordenador, así que no he podido leer el historial de commits. Instálalo: " + INSTALAR_GIT)
            ej.repos.append(informe)
            ej.repos_origen.append(repo_cfg)
            ej.perfiles.append(perfil)
            ej.fichas.append(ficha_de_repo(repo, perfil, informe))
        except FileNotFoundError:
            ej.problemas.append(Problema("proyectos", nombre, f"No encuentro la carpeta «{ruta_o_url}».",
                                         "Corrige la ruta en candidatura.json (o ejecuta de nuevo filtro inicio)."))
        except Exception as exc:  # un repo roto no tumba el plan
            ej.problemas.append(Problema("proyectos", nombre, f"No se pudo revisar: {exc or exc.__class__.__name__}.",
                                         "Comprueba que la carpeta es un repositorio y que se puede leer."))
        finally:
            if tmp:
                borrar_temporal(tmp)


def _cv(c: Candidatura, ej: Ejecucion, progreso: Callable[[str], None]) -> None:
    ruta = c.cv()
    if ruta is None:
        ej.problemas.append(Problema("cv", "cv", f"No hay ningún CV en «{c.ruta('cv')}».",
                                     "Copia tu CV (.pdf, .docx, .txt o .md) en esa carpeta, o ejecuta: filtro inicio --cv RUTA"))
        return
    progreso(f"Revisando tu CV ({ruta.name})…")
    try:
        doc = modulo_cv.leer(ruta)
    except modulo_cv.ErrorCV as exc:
        ej.problemas.append(Problema("cv", ruta.name, "No se pudo leer el CV.", str(exc)))
        return
    ej.documento = doc
    ej.cv = modulo_cv.analizar(doc, ruta.name)
    aviso = c.ruta("informes") / "cv-problema.txt"      # el panel lo enseña fijo en Mi CV y en Inicio
    if not ej.cv.puntua:
        ej.documento = None      # un CV que no se pudo leer no vale para decir qué nombra o qué le falta
        motivo = "No puedo leer tu CV: no tiene texto (es una imagen o un escaneo)."
        arreglo = "Expórtalo como PDF con texto (desde Word, Google Docs o Canva con «PDF estándar») y súbelo de nuevo."
        ej.problemas.append(Problema("cv", ruta.name, motivo, arreglo))
        try:
            aviso.parent.mkdir(parents=True, exist_ok=True)
            aviso.write_text(f"{motivo} {arreglo}", encoding="utf-8")
        except OSError:
            pass
    else:
        aviso.unlink(missing_ok=True)


def _evidencia(ej: Ejecucion) -> Optional[EvidenciaCV]:
    """Lo que demuestra el CV, más las tecnologías que tus repos usan de verdad aunque el CV no las cuente."""
    if ej.documento is None:
        return None
    evidencia = modulo_cv.evidencia(ej.documento)
    for perfil in ej.perfiles:
        for t in perfil.tecnologias:
            evidencia.repos.setdefault(t, perfil.nombre)
    return evidencia


def _ofertas(c: Candidatura, ej: Ejecucion, progreso: Callable[[str], None]) -> None:
    """Radiografía de cada oferta guardada y, si hay CV, su encaje (demostrado, nombrado o falta)."""
    ofertas = c.ofertas()
    if not ofertas:
        ej.problemas.append(Problema("encaje", "ofertas", "No hay ninguna oferta guardada.",
                                     f"Copia el texto de una oferta que te interese en un .txt dentro de «{c.ruta('ofertas')}»."))
        return
    evidencia = _evidencia(ej)
    nombre_cv = ej.cv.objetivo if ej.cv is not None else ""
    for oferta in ofertas:
        try:
            texto = modulo_cv.leer_oferta(str(oferta))
        except modulo_cv.ErrorCV as exc:
            ej.problemas.append(Problema("encaje", oferta.name, "No se pudo leer la oferta.", str(exc)))
            continue
        progreso(f"Leyendo la oferta {oferta.name}…")
        ej.textos_ofertas.append((oferta.stem, texto))
        # El encaje es el de tu CV, como en `filtro oferta --cv` y `filtro cv --oferta`: quien recluta lee el CV, no tus repos.
        solo_cv = replace(evidencia, repos={}) if evidencia is not None else None
        informe = modulo_oferta.analizar(texto, solo_cv, objetivo=oferta.name, cv=nombre_cv)
        informe.extra["oferta_archivo"] = oferta.name
        if evidencia is not None and evidencia.repos and informe.extra.get("encaje") is not None:
            # lo que tus repos demuestran y el CV no dice: se enseña aparte, no puntúa
            con_repos = modulo_oferta.analizar(texto, evidencia, objetivo=oferta.name, cv=nombre_cv)
            informe.extra["encaje_con_repos"] = con_repos.extra["encaje"]
        if not informe.extra["requisitos"] and not informe.extra.get("no_programacion"):
            ej.problemas.append(Problema("encaje", oferta.name, "No reconozco ninguna tecnología en la oferta.",
                                         "Pega el texto completo de la oferta, con la lista de requisitos."))
        ej.ofertas.append((oferta.stem, informe))   # sin requisitos no cuenta para el encaje, pero su radiografía sigue siendo útil
    if evidencia is None and not any(p.area == "encaje" and p.objetivo == "cv" for p in ej.problemas):
        ej.problemas.append(Problema("encaje", "cv", "Para saber cuánto encajas con las ofertas necesito tu CV.",
                                     f"Copia tu CV en «{c.ruta('cv')}» y vuelve a ejecutar."))


TOPE_CV_INCOHERENTE = 89      # lo más alto de «Casi listo»


def aplicar_tope_de_coherencia(cv: Informe, coherencia: Informe) -> None:
    """Un CV con afirmaciones que ningún repo demuestra no pasa de «Casi listo»; la nota sin tope se conserva."""
    if coherencia.extra.get("dices_sin_demostrar") and cv.nota > TOPE_CV_INCOHERENTE:
        cv.nota = TOPE_CV_INCOHERENTE
        cv.letra, cv.etiqueta, cv.resumen = puntuacion.tramo(cv.nota)
        cv.avisos.append(datos.coherencia()["tope_cv"])


def _coherencia(c: Candidatura, ej: Ejecucion, progreso: Callable[[str], None]) -> None:
    if ej.documento is None or ej.cv is None or not ej.cv.puntua:
        ej.problemas.append(Problema("coherencia", "cv", "Para comparar tu CV con tus repos necesito leer tu CV.",
                                     "Sube tu CV y vuelve a ejecutar."))
        return
    if not ej.perfiles:
        ej.problemas.append(Problema("coherencia", "repos", "Para comparar tu CV con tus repos necesito al menos un repositorio revisado.",
                                     "Añade tus proyectos (filtro inicio o la pantalla Mis proyectos)."))
        return
    progreso("Comparando lo que dice tu CV con lo que demuestran tus repos…")
    ej.coherencia = modulo_coherencia.analizar(ej.documento, ej.cv.objetivo, ej.perfiles, c.github)
    aplicar_tope_de_coherencia(ej.cv, ej.coherencia)
    if not ej.coherencia.puntua:
        ej.problemas.append(Problema("coherencia", "cv", "Tu CV no afirma nada que un repo pueda demostrar, así que no hay coherencia que medir.",
                                     datos.coherencia()["sin_afirmaciones"]["arreglo"]))


def _ejemplo_de_la_bio(c: Candidatura, informe: Informe) -> None:
    """El ejemplo de bio con el stack y la ciudad de la persona (o `[tu stack]`), no el de un perfil inventado."""
    plantilla = datos.plan()["ejemplo_bio_github"]
    ejemplo = plantilla["plantilla"].format(stack=" y ".join(c.stack[:2]) or plantilla["stack_vacio"],
                                            ciudad=c.ciudad_principal() or plantilla["ciudad_vacia"])
    for h in informe.hallazgos:
        if h.id == "github.bio":
            h.ejemplo = ejemplo


def _github(c: Candidatura, ej: Ejecucion, sin_red: bool, progreso: Callable[[str], None],
            auditar: Callable[..., Informe], clonador: Callable[[str], Path]) -> None:
    if not c.github:
        ej.problemas.append(Problema("github", "github", "No has indicado tu usuario de GitHub.", "Añádelo con: filtro inicio"))
        return
    if sin_red:
        ej.problemas.append(Problema("github", c.github, "Se ha omitido porque has usado --sin-red.",
                                     "Ejecuta filtro plan sin --sin-red para incluir tu perfil de GitHub."))
        return
    try:
        progreso(f"Leyendo el perfil de {c.github} en GitHub…")
        ej.github = auditar(c.github, token=c.token(), n=4, progreso=progreso)
        _ejemplo_de_la_bio(c, ej.github)
    except red.ErrorGitHub as exc:
        ej.problemas.append(Problema("github", c.github, "No se pudo leer GitHub.", str(exc)))
    except Exception as exc:  # sin red, límite de la API…
        ej.problemas.append(Problema("github", c.github, f"No se pudo revisar el perfil: {exc or exc.__class__.__name__}.",
                                     "Comprueba tu conexión y vuelve a probar, o ejecuta filtro plan --sin-red."))


def ruta_de_oferta(c: Candidatura, fila: Fila) -> Optional[Tuple[Path, str]]:
    """(ruta, texto) de la oferta de `ofertas/` que corresponde a una candidatura (por su enlace o por el nombre de la empresa)."""
    enlace = fila.get("enlace").strip().lower().rstrip("/")
    clave = re.sub(r"[^a-z0-9]+", "", fila.empresa.lower())
    for ruta in c.ofertas():
        try:
            texto = ruta.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        coincide = bool(enlace) and enlace in texto.lower()
        coincide = coincide or (len(clave) >= 3 and clave in re.sub(r"[^a-z0-9]+", "", ruta.stem.lower()))
        if coincide:
            return ruta, texto
    return None


def oferta_guardada(c: Candidatura, fila: Fila) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    """La oferta de `ofertas/` que corresponde a una candidatura y su radiografía."""
    encontrada = ruta_de_oferta(c, fila)
    if encontrada is None:
        return None
    ruta, texto = encontrada
    informe = modulo_oferta.analizar(texto, None, objetivo=ruta.name)
    return ruta.name, [{"titulo": s["titulo"], "tipo": s["tipo"], "pregunta": s["pregunta"]} for s in informe.extra.get("senales", [])]


def _perfil_mejor(ej: Ejecucion) -> Optional[PerfilRepo]:
    return mejor_perfil(ej.repos, ej.perfiles)


def _linkedin(c: Candidatura, ej: Ejecucion, progreso: Callable[[str], None]) -> None:
    carpeta = c.ruta("linkedin")
    if not modulo_linkedin.lectura.hay_export(carpeta):
        ej.problemas.append(Problema("linkedin", "linkedin", "Todavía no has subido el export de tu LinkedIn.",
                                     "Pídelo en LinkedIn (Ajustes → Privacidad de datos → Obtener una copia de tus datos, con la descarga rápida) y súbelo en la "
                                     "pantalla LinkedIn del panel, o ejecuta: filtro linkedin export.zip"))
        return
    progreso("Revisando tu LinkedIn…")
    try:
        export = modulo_linkedin.leer(carpeta)
    except modulo_linkedin.ErrorLinkedIn as exc:
        ej.problemas.append(Problema("linkedin", "linkedin", "No se pudo leer el export de LinkedIn.", str(exc)))
        return
    demanda, total = modulo_buscador.demanda(c.carpeta)
    fichas = sorted(ej.fichas, key=lambda f: -f["nota"])
    informe = modulo_linkedin.analizar(
        export, objetivo="linkedin", stack=c.stack, ciudad=c.ciudad_principal(), github=c.github, formacion=c.formacion, nombre=c.nombre, cv=ej.documento,
        proyecto=_perfil_mejor(ej), proyectos=[p.nombre for p in ej.perfiles], fichas=fichas, demanda=demanda, total_ofertas=total,
        tratamiento=c.tratamiento)
    if informe.puntua:
        ej.linkedin = informe
    else:
        ej.problemas.append(Problema("linkedin", "linkedin", "El export de LinkedIn no trae los archivos con los que puntúo tu perfil.", informe.resumen))


def _demanda(c: Candidatura, ej: Ejecucion, progreso: Callable[[str], None]) -> None:
    """El mapa de demanda de las ofertas guardadas, si hay las suficientes. Es el mismo recuento que usa el plan para agrupar tareas."""
    if len(ej.textos_ofertas) < modulo_demanda.minimo_ofertas():
        return
    progreso("Haciendo el mapa de demanda de tus ofertas…")
    evidencia = _evidencia(ej)
    proyecto = (_perfil_mejor(ej).nombre if _perfil_mejor(ej) else "") or (nombre_de_repo(c, c.repos[0]) if c.repos else "")
    ej.demanda = modulo_demanda.analizar(ej.textos_ofertas, evidencia, proyecto, ej.cv.objetivo if ej.cv else "", objetivo=f"{len(ej.textos_ofertas)} ofertas")


def _seguimiento(c: Candidatura, ej: Ejecucion, hoy: date) -> None:
    """Lo que toca esta semana en tus candidaturas (no suma horas ni nota)."""
    ruta = c.carpeta / modulo_seguimiento.ARCHIVO
    if not ruta.is_file():
        return
    try:
        tabla = modulo_seguimiento.leer(ruta)
        ej.seguimiento = modulo_seguimiento.analizar(tabla, hoy, lambda fila: oferta_guardada(c, fila))
    except modulo_seguimiento.ErrorSeguimiento as exc:
        ej.avisos.append(f"No he podido leer tus candidaturas: {exc}")


def ejecutar(c: Candidatura, sin_red: bool = False, progreso: Callable[[str], None] = lambda s: None,
             auditar_github: Optional[Callable[..., Informe]] = None, clonador: Optional[Callable[[str], Path]] = None,
             hoy: Optional[date] = None) -> Ejecucion:
    """Pasa a cada área que tenga datos su módulo. Nada de lo que falle detiene el resto."""
    ej = Ejecucion()
    clonador = clonador or (lambda url: obtener(url, c.token()))
    _cv(c, ej, progreso)
    _repos(c, ej, sin_red, progreso, clonador)
    _ofertas(c, ej, progreso)
    _github(c, ej, sin_red, progreso, auditar_github or modulo_github.auditar, clonador)
    _coherencia(c, ej, progreso)
    _linkedin(c, ej, progreso)
    _demanda(c, ej, progreso)
    _seguimiento(c, ej, hoy or date.today())
    if sin_red:
        ej.avisos.append("Has usado --sin-red: no se ha mirado GitHub ni los repos por URL, y no se comprueban demos ni enlaces.")
    return ej


# ---------------------------------------------------------------------------
# Historial
def carpeta_historial(c: Candidatura) -> Path:
    return c.ruta("historial")


def _ruta_libre(carpeta: Path, base: str) -> Path:
    ruta = carpeta / f"{base}.json"
    n = 2
    while ruta.exists():
        ruta = carpeta / f"{base}-{n}.json"
        n += 1
    return ruta


def guardar_informe(c: Candidatura, nombre: str, informe: Informe, ahora: datetime) -> Path:
    """Guarda un informe de esquema 2 como AAAA-MM-DD-HHMM-<módulo>[-<objetivo>].json."""
    carpeta = carpeta_historial(c)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = _ruta_libre(carpeta, f"{ahora:%Y-%m-%d-%H%M}-{nombre}")
    ruta.write_text(informe_json.renderizar(informe), encoding="utf-8")
    return ruta


def guardar_historial(c: Candidatura, ej: Ejecucion, ahora: datetime) -> List[Path]:
    return [guardar_informe(c, nombre, informe, ahora) for nombre, informe in ej.informes()]


def planes_anteriores(c: Candidatura) -> List[Dict]:
    """Planes guardados en `historial/`, del más antiguo al más reciente."""
    import json
    carpeta = carpeta_historial(c)
    if not carpeta.is_dir():
        return []
    planes = []
    for ruta in carpeta.glob("*-plan*.json"):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(datos, dict) and datos.get("herramienta") == "filtro-junior" and datos.get("esquema") == 2 and datos.get("modulo") == "plan":
            planes.append(datos)
    return sorted(planes, key=lambda d: str(d.get("fecha", "")))


# ---------------------------------------------------------------------------
# Revisar una sola cosa (lo usa el panel; es lo mismo que hace el plan para cada área)
def revisar_cv(c: Candidatura, progreso: Callable[[str], None] = lambda s: None) -> Ejecucion:
    """El CV más reciente y la radiografía y el encaje de cada oferta guardada."""
    ej = Ejecucion()
    _cv(c, ej, progreso)
    _ofertas(c, ej, progreso)
    _demanda(c, ej, progreso)
    return ej


def revisar_repo(c: Candidatura, repo_cfg: str, sin_red: bool = False, progreso: Callable[[str], None] = lambda s: None,
                 clonador: Optional[Callable[[str], Path]] = None) -> Ejecucion:
    """Un solo repositorio de la candidatura (ruta o URL)."""
    from dataclasses import replace
    ej = Ejecucion()
    _repos(replace(c, repos=[repo_cfg]), ej, sin_red, progreso, clonador or (lambda url: obtener(url, c.token())))
    return ej


def revisar_repos(c: Candidatura, repos: List[str], sin_red: bool = False, progreso: Callable[[str], None] = lambda s: None,
                  clonador: Optional[Callable[[str], Path]] = None) -> Ejecucion:
    """Varios repositorios (ruta o URL) a la vez; cada informe y su perfil quedan en el mismo orden."""
    from dataclasses import replace
    ej = Ejecucion()
    _repos(replace(c, repos=list(repos)), ej, sin_red, progreso, clonador or (lambda url: obtener(url, c.token())))
    return ej


def revisar_github(c: Candidatura, progreso: Callable[[str], None] = lambda s: None, auditar_github: Optional[Callable[..., Informe]] = None,
                   clonador: Optional[Callable[[str], Path]] = None) -> Ejecucion:
    ej = Ejecucion()
    _github(c, ej, False, progreso, auditar_github or modulo_github.auditar, clonador or (lambda url: obtener(url, c.token())))
    return ej


def revisar_linkedin(c: Candidatura, progreso: Callable[[str], None] = lambda s: None, clonador: Optional[Callable[[str], Path]] = None) -> Ejecucion:
    """Tu LinkedIn (el export de `linkedin/`) comparado con tu CV y tus repos; es lo que hace el plan para esta área."""
    ej = Ejecucion()
    _cv(c, ej, progreso)
    _repos(c, ej, False, progreso, clonador or (lambda url: obtener(url, c.token())))
    _linkedin(c, ej, progreso)
    return ej
