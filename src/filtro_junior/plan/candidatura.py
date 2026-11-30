"""La carpeta `mi-candidatura/` y su `candidatura.json`: dónde está, qué contiene y si es válido."""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .. import entorno, red
from ..nucleo import datos

NOMBRE_CARPETA = "mi-candidatura"
ARCHIVO = "candidatura.json"
ESQUEMA = 1
SUBCARPETAS = ("cv", "ofertas", "historial")
REMOTO = ("remoto", "remote", "teletrabajo")
MAX_TECNOLOGIA = 40
MAX_STACK = 25


class ErrorCandidatura(ValueError):
    """La candidatura no existe o no es válida; el mensaje dice qué falla y cómo arreglarlo."""


@dataclass
class Candidatura:
    nombre: str = ""
    formacion: str = "fp"
    stack: List[str] = field(default_factory=list)
    ciudad: str = ""
    github: str = ""
    repos: List[str] = field(default_factory=list)
    horas_semana: int = 10
    # Cómo te nombran los textos de LinkedIn: ambos (Desarrollador/a), masculino, femenino o neutro (Perfil de desarrollo).
    tratamiento: str = "ambos"
    # «Estoy empezando»: el panel explica las palabras técnicas, empieza por lo que ya está bien y propone metas pequeñas.
    novato: bool = False
    # Solo vive en candidatura.json de este ordenador: nunca entra en informes, historial ni JSON de salida.
    token_github: str = ""
    carpeta: Path = field(default_factory=lambda: Path(NOMBRE_CARPETA))

    def a_dict(self) -> Dict[str, Any]:
        crudo: Dict[str, Any] = {"esquema": ESQUEMA, "nombre": self.nombre, "formacion": self.formacion, "stack": self.stack,
                                 "ciudad": self.ciudad, "github": self.github, "repos": self.repos, "horas_semana": self.horas_semana}
        if self.tratamiento != "ambos":
            crudo["tratamiento"] = self.tratamiento
        if self.novato:
            crudo["novato"] = True
        if self.token_github:
            crudo["token_github"] = self.token_github
        return crudo

    def token(self) -> Optional[str]:
        """Token de GitHub: el de esta candidatura o, si no hay, el de GITHUB_TOKEN / GH_TOKEN."""
        return self.token_github or red.token_github(usar_gh=False)

    def ruta(self, sub: str) -> Path:
        return self.carpeta / sub

    def ciudades(self) -> List[str]:
        """Las ciudades donde buscas (en `ciudad`, separadas por comas): «Madrid, Remoto» -> ["Madrid", "Remoto"]."""
        return dividir_ciudades(self.ciudad)

    def ciudad_principal(self) -> str:
        """La primera ciudad que no es «Remoto» (la que va en los textos de LinkedIn y en los mensajes), o '' si no hay."""
        return next((x for x in self.ciudades() if x.lower() not in REMOTO), "")

    def cv(self) -> Optional[Path]:
        """El CV más reciente por fecha de modificación de `cv/`."""
        return cv_mas_reciente(self.ruta("cv"))

    def ofertas(self) -> List[Path]:
        carpeta = self.ruta("ofertas")
        return sorted(carpeta.glob("*.txt")) if carpeta.is_dir() else []

    def ruta_de_repo(self, repo: str) -> str:
        """Una ruta relativa se entiende desde la carpeta que contiene a `mi-candidatura/`."""
        if es_url(repo):
            return repo
        p = Path(repo).expanduser()
        return str(p if p.is_absolute() else (self.carpeta.resolve().parent / p).resolve())


# ---------------------------------------------------------------------------
# Validación de valores
def es_url(texto: str) -> bool:
    return bool(re.match(r"^(https?://|git@)", texto))


def formaciones() -> Dict[str, str]:
    return datos.plan()["formaciones"]


def validar_formacion(valor: str) -> str:
    v = str(valor).strip().lower()
    validas = formaciones()
    if v not in validas:
        raise ErrorCandidatura(f"La formación «{valor}» no es válida. Usa una de estas: {', '.join(validas)}.")
    return v


def validar_stack(valor: Any) -> List[str]:
    """Tecnologías sin repetidos y en el orden dado. Las de `tecnologias.json` se escriben como allí; las demás se guardan tal cual."""
    if isinstance(valor, str):
        valor = [x for x in re.split(r"[,;]", valor)]
    if not isinstance(valor, list):
        raise ErrorCandidatura("El stack debe ser una lista de tecnologías, por ejemplo: Java, Spring Boot.")
    conocidas = {n.lower(): n for n in datos.cargar("tecnologias")}
    salida: List[str] = []
    for x in valor:
        nombre = re.sub(r"\s+", " ", str(x)).strip()
        if not nombre:
            continue
        if len(nombre) > MAX_TECNOLOGIA:
            raise ErrorCandidatura(f"«{nombre[:MAX_TECNOLOGIA]}…» es demasiado largo para ser una tecnología (máximo {MAX_TECNOLOGIA} letras).")
        canon = conocidas.get(nombre.lower(), nombre)
        if canon.lower() not in (s.lower() for s in salida):
            salida.append(canon)
    if len(salida) > MAX_STACK:
        raise ErrorCandidatura(f"Has puesto {len(salida)} tecnologías. Quédate con las {MAX_STACK} que de verdad quieres enseñar (mejor menos).")
    return salida


def dividir_ciudades(valor: Any) -> List[str]:
    """Una lista o un texto separado por comas, sin vacíos ni repetidos."""
    partes = valor if isinstance(valor, list) else re.split(r"[,;]", str(valor or ""))
    salida: List[str] = []
    for x in partes:
        nombre = re.sub(r"\s+", " ", str(x)).strip()
        if nombre and nombre.lower() not in (s.lower() for s in salida):
            salida.append(nombre)
    return salida


def validar_novato(valor: Any) -> bool:
    if isinstance(valor, bool):
        return valor
    v = str(valor if valor is not None else "").strip().lower()
    if v in ("true", "si", "sí", "1", "on", "yes"):
        return True
    if v in ("false", "no", "0", "off", ""):
        return False
    raise ErrorCandidatura(f"«novato» debe ser verdadero o falso y has puesto «{valor}».")


def tratamientos() -> Dict[str, str]:
    return {id_: t["nombre"] for id_, t in datos.linkedin()["tratamientos"].items()}


def validar_tratamiento(valor: Any) -> str:
    v = str(valor or "ambos").strip().lower()
    if v not in tratamientos():
        raise ErrorCandidatura(f"No conozco el tratamiento «{valor}». Elige uno de: {', '.join(tratamientos())}.")
    return v


def validar_horas(valor: Any) -> int:
    maximo = int(datos.plan()["horas_semana_max"])
    try:
        horas = int(str(valor).strip())
    except ValueError:
        raise ErrorCandidatura(f"Las horas por semana deben ser un número entero (entre 1 y {maximo}) y has puesto «{valor}».") from None
    if not 1 <= horas <= maximo:
        raise ErrorCandidatura(f"Las horas por semana deben estar entre 1 y {maximo} y has puesto {horas}.")
    return horas


def validar_repo(valor: str, base: Optional[Path] = None) -> str:
    """URL de git o carpeta que existe; las carpetas se guardan con su ruta completa."""
    v = str(valor).strip()
    if not v:
        raise ErrorCandidatura("Un repositorio no puede estar vacío.")
    if es_url(v):
        return v
    if v.startswith(("\\\\", "//")):     # ruta de red (UNC): con un host ajeno, solo comprobar que existe ya abre una conexión SMB (K115)
        raise ErrorCandidatura("No se admiten carpetas de red. Copia el proyecto a una carpeta de tu ordenador o usa la URL de GitHub.")
    p = Path(v).expanduser()
    if not p.is_absolute() and base is not None:
        p = base / p
    if not p.is_dir():
        raise ErrorCandidatura(f"No encuentro la carpeta del repositorio «{v}». Escribe su ruta completa o la URL de GitHub.")
    p = p.resolve()
    if _es_carpeta_del_sistema(p):
        raise ErrorCandidatura(f"«{v}» es una carpeta del sistema, no un proyecto. Elige la carpeta de tu proyecto.")
    return str(p)


def _es_carpeta_del_sistema(p: Path) -> bool:
    """Windows, Archivos de programa y ProgramData (o `/etc`, `/proc`… fuera de Windows), con todo lo que cuelga de ellas."""
    prohibidas = [os.environ.get(k) for k in ("SystemRoot", "WINDIR", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")]
    prohibidas += ["/etc", "/proc", "/sys", "/dev", "/boot"]
    for x in prohibidas:
        if not x:
            continue
        try:
            raiz = Path(x).resolve()
            p.relative_to(raiz)
        except (ValueError, OSError):
            continue
        return True
    return False


def validar_repos(valor: Any, base: Optional[Path] = None) -> List[str]:
    if isinstance(valor, str):
        valor = [x for x in re.split(r"[,;]", valor) if x.strip()]
    if not isinstance(valor, list):
        raise ErrorCandidatura("Los repos deben ser una lista de rutas o URLs.")
    return [validar_repo(x, base) for x in valor]


def limpiar_github(valor: str) -> str:
    return str(valor).strip().lstrip("@").rstrip("/").split("/")[-1]


# ---------------------------------------------------------------------------
# Lectura y escritura
def cv_mas_reciente(carpeta: Path) -> Optional[Path]:
    if not carpeta.is_dir():
        return None
    validas = set(datos.plan()["extensiones_cv"])
    cvs = [p for p in carpeta.iterdir() if p.is_file() and p.suffix.lower() in validas]
    return max(cvs, key=lambda p: (p.stat().st_mtime_ns, p.name), default=None)


def _desde_dict(crudo: Any, carpeta: Path) -> Candidatura:
    if not isinstance(crudo, dict):
        raise ErrorCandidatura(f"«{carpeta / ARCHIVO}» no tiene el formato esperado. Vuelve a crearlo con: filtro inicio")
    if crudo.get("esquema") != ESQUEMA:
        raise ErrorCandidatura(f"«{carpeta / ARCHIVO}» no es de esquema {ESQUEMA} (tiene «{crudo.get('esquema')}»). Vuelve a crearlo con: filtro inicio")
    try:
        horas = validar_horas(crudo.get("horas_semana", datos.plan()["horas_semana_defecto"]))
        return Candidatura(
            nombre=str(crudo.get("nombre", "")).strip(), formacion=validar_formacion(crudo.get("formacion", "fp")),
            stack=validar_stack(crudo.get("stack", [])), ciudad=str(crudo.get("ciudad", "")).strip(),
            github=limpiar_github(crudo.get("github", "")), repos=[str(r).strip() for r in crudo.get("repos", []) if str(r).strip()],
            horas_semana=horas, tratamiento=validar_tratamiento(crudo.get("tratamiento", "ambos")), novato=validar_novato(crudo.get("novato", False)),
            token_github=str(crudo.get("token_github", "")).strip(), carpeta=carpeta,
        )
    except ErrorCandidatura as exc:
        raise ErrorCandidatura(f"{carpeta / ARCHIVO}: {exc}") from None


def leer(carpeta: Path) -> Candidatura:
    """Lee y valida `candidatura.json` de una carpeta."""
    ruta = carpeta / ARCHIVO
    try:
        crudo = json.loads(ruta.read_text(encoding="utf-8"))
    except OSError:
        raise ErrorCandidatura(f"No encuentro «{ruta}». Créalo con: filtro inicio") from None
    except ValueError as exc:
        raise ErrorCandidatura(f"«{ruta}» no es un JSON válido ({exc}). Corrígelo o vuelve a crearlo con: filtro inicio") from None
    return _desde_dict(crudo, carpeta)


def carpeta_por_defecto() -> Path:
    """Dónde se crea la candidatura si no se indica otra: junto al ejecutable si está empaquetado y, si no, en la carpeta actual."""
    base = entorno.carpeta_programa()
    return base / NOMBRE_CARPETA if base is not None else Path(NOMBRE_CARPETA)


def buscar(carpeta: Optional[str] = None) -> Tuple[Optional[Path], List[Path]]:
    """Carpeta de la candidatura: `--carpeta`, la de junto al ejecutable (si está empaquetado), `./mi-candidatura` o `~/mi-candidatura`.

    Devuelve (la encontrada, las probadas).
    """
    if carpeta:
        p = Path(carpeta).expanduser()
        return (p if (p / ARCHIVO).is_file() else None), [p]
    if (Path.cwd() / ARCHIVO).is_file():      # ya estás dentro de la carpeta de la candidatura
        return Path.cwd(), [Path.cwd()]
    probadas = [Path.cwd() / NOMBRE_CARPETA, Path.home() / NOMBRE_CARPETA]
    junto_al_exe = entorno.carpeta_programa()
    if junto_al_exe is not None:
        probadas.insert(0, junto_al_exe / NOMBRE_CARPETA)
    for p in probadas:
        if (p / ARCHIVO).is_file():
            return p, probadas
    return None, probadas


def guardar(c: Candidatura) -> Path:
    """Crea la estructura si falta (sin tocar lo que ya hay) y escribe `candidatura.json`."""
    c.carpeta.mkdir(parents=True, exist_ok=True)
    for sub in SUBCARPETAS:
        (c.carpeta / sub).mkdir(exist_ok=True)
    ruta = c.carpeta / ARCHIVO
    ruta.write_text(json.dumps(c.a_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    proteger_candidatura(c.carpeta)
    return ruta


def proteger_candidatura(carpeta: Path) -> None:
    """`candidatura.json` puede llevar el token de GitHub en claro: se añade a un `.gitignore` de la carpeta (sin tocar el resto de sus líneas)."""
    ruta = carpeta / ".gitignore"
    try:
        actual = ruta.read_text(encoding="utf-8") if ruta.is_file() else ""
        if ARCHIVO not in [ln.strip() for ln in actual.splitlines()]:
            ruta.write_text(actual + ("" if not actual or actual.endswith("\n") else "\n") + ARCHIVO + "\n", encoding="utf-8")
    except OSError:
        pass      # una carpeta de solo lectura no debe impedir guardar la candidatura


def en_repo_git(carpeta: Path) -> bool:
    """¿La carpeta está dentro de un repositorio git (algún directorio por encima tiene `.git`)?"""
    return any((p / ".git").exists() for p in [carpeta.resolve(), *carpeta.resolve().parents])


def copiar_cv(origen: Path, c: Candidatura) -> Path:
    """Copia el CV a `cv/`; al ser una copia nueva, pasa a ser el más reciente."""
    if not origen.is_file():
        raise ErrorCandidatura(f"No encuentro el CV «{origen}».")
    if origen.suffix.lower() not in datos.plan()["extensiones_cv"]:
        raise ErrorCandidatura(f"El CV «{origen.name}» debe ser {', '.join(datos.plan()['extensiones_cv'])}.")
    destino = c.carpeta / "cv" / origen.name
    if destino.exists() and destino.samefile(origen):
        return destino
    shutil.copyfile(origen, destino)
    return destino
