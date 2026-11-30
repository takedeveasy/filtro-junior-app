"""Lectura del repositorio: archivos, README, stack e historial de git."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from .clase import clase_de, ecosistema_de

CARPETAS_IGNORADAS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", ".mypy_cache",
    ".pytest_cache", ".ruff_cache", "dist", "build", "target", ".next", ".nuxt",
    ".idea", ".vscode", ".gradle", "vendor", "coverage", ".turbo", ".cache",
}

EXTENSIONES_DE_TEXTO = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".kt", ".go", ".rs",
    ".rb", ".php", ".cs", ".swift", ".scala", ".sh", ".bash", ".zsh", ".ps1", ".yml",
    ".yaml", ".json", ".toml", ".ini", ".cfg", ".conf", ".env", ".properties", ".xml",
    ".md", ".txt", ".html", ".css", ".scss", ".vue", ".svelte", ".sql", ".tf", ".gradle",
    ".dockerfile", "",
}


@dataclass
class Commit:
    sha: str
    fecha: datetime
    asunto: str
    lineas_nuevas: int = 0
    lineas_borradas: int = 0


@dataclass
class Repo:
    raiz: Path
    archivos: List[str]
    es_git: bool
    commits: List[Commit] = field(default_factory=list)
    ruta_readme: Optional[str] = None
    readme: str = ""
    stacks: List[str] = field(default_factory=list)
    # Qué clase de proyecto es (movil, datos, infra, escritorio, videojuego, web-back…) y su gestor de dependencias; '' si no se sabe.
    clase: str = ""
    ecosistema: str = ""
    package_json: Dict = field(default_factory=dict)
    # Carpetas con proyecto propio: "" (raíz) y, en monorepos, "backend/", "frontend/", "apps/web/"…
    carpetas_proyecto: List[str] = field(default_factory=lambda: [""])
    package_jsons: Dict[str, Dict] = field(default_factory=dict)
    nombre: str = ""
    # Carpeta (relativa a la raíz de git) que se está analizando cuando es una subcarpeta de un repositorio mayor; '' si es la raíz.
    subcarpeta_de_git: str = ""
    # Archivos de la raíz de git que una subcarpeta hereda (licencia, CI, README): ruta relativa -> ruta real.
    heredados: Dict[str, Path] = field(default_factory=dict)
    # portfolio (por defecto), empresa o libreria: cambia qué comprobaciones cuentan.
    tipo: str = "portfolio"
    # Con --online se comprueba que la demo responde.
    online: bool = False
    _cache: Dict[str, str] = field(default_factory=dict)

    # -- utilidades -----------------------------------------------------
    def _ruta(self, rel: str) -> Path:
        return self.heredados.get(rel) or self.raiz / rel

    def existe(self, rel: str) -> bool:
        return rel in self._conjunto or self._ruta(rel).exists()

    @property
    def _conjunto(self):
        if not hasattr(self, "_fs"):
            self._fs = set(self.archivos)
        return self._fs

    def leer(self, rel: str, limite: int = 1_000_000) -> str:
        if rel in self._cache:
            return self._cache[rel]
        path = self._ruta(rel)
        try:
            if path.stat().st_size > limite:
                return ""
            texto = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            texto = ""
        self._cache[rel] = texto
        return texto

    def tamano(self, rel: str) -> int:
        try:
            return self._ruta(rel).stat().st_size
        except OSError:
            return 0

    def buscar(self, patron: str) -> List[str]:
        rx = re.compile(patron, re.IGNORECASE)
        return [f for f in self.archivos if rx.search(f)]

    def git(self, *args: str) -> Optional[str]:
        return _git(self.raiz, *args) if self.es_git else None

    def es_cli_o_libreria(self) -> bool:
        if self.tipo == "libreria":
            return True
        py = self.leer("pyproject.toml")
        if "[project.scripts]" in py or "[tool.poetry.scripts]" in py or "entry_points" in self.leer("setup.py"):
            return True
        pj = self.package_json if isinstance(self.package_json, dict) else {}
        if pj.get("bin") or pj.get("main") and not pj.get("scripts", {}).get("start") and not self.buscar(r"(^|/)(index\.html|pages/|app/)"):
            return True
        return self.existe("Cargo.toml") and "[[bin]]" in self.leer("Cargo.toml")

    def rutas_ignoradas(self):
        """Rutas a ignorar en el escaneo de secretos (.filtroignore, una ruta o patrón glob por línea)."""
        import fnmatch
        pats = [ln.strip() for ln in self.leer(".filtroignore").splitlines() if ln.strip() and not ln.startswith("#")]
        return lambda f: any(fnmatch.fnmatch(f, p) or f.startswith(p.rstrip("/") + "/") for p in pats)

    def archivos_de_texto(self) -> List[str]:
        out = []
        for f in self.archivos:
            ext = Path(f).suffix.lower()
            if ext in EXTENSIONES_DE_TEXTO or Path(f).name.lower().startswith(".env"):
                out.append(f)
        return out


# ---------------------------------------------------------------------------
def _git(raiz: Path, *args: str) -> Optional[str]:
    try:
        res = subprocess.run(
            ["git", "-C", str(raiz), *args],
            capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0:
        return None
    return res.stdout


def _es_enlace_de_carpeta(ruta: str) -> bool:
    """Enlace simbólico o «junction» de Windows (desde Python 3.12 `os.walk` ya no trata el junction como enlace y entraría en bucle)."""
    if os.path.islink(ruta):
        return True
    try:
        reparse = os.lstat(ruta).st_file_attributes & 0x400      # FILE_ATTRIBUTE_REPARSE_POINT (solo existe en Windows)
    except (OSError, AttributeError):
        return False
    return bool(reparse) and os.path.realpath(ruta) != os.path.abspath(ruta)


def _recorrer(raiz: Path) -> List[str]:
    out = []
    for dirpath, dirnames, filenames in os.walk(raiz):
        dirnames[:] = [d for d in dirnames if d not in CARPETAS_IGNORADAS and not _es_enlace_de_carpeta(os.path.join(dirpath, d))]
        for name in filenames:
            out.append(str(Path(dirpath, name).relative_to(raiz)).replace(os.sep, "/"))
    return sorted(out)


def fecha_git(texto: str) -> Optional[datetime]:
    """Fecha de `git log --date=iso-strict`. En UTC git escribe «Z» (`2026-01-01T10:00:00Z`), que `fromisoformat` no acepta hasta Python 3.11."""
    texto = texto.strip()
    if texto.endswith("Z"):
        texto = texto[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(texto)
    except ValueError:
        return None


def _leer_commits(raiz: Path, limite: int = 400) -> List[Commit]:
    raw = _git(raiz, "log", f"-n{limite}", "--no-merges", "--date=iso-strict",
               "--pretty=format:\x1e%H\x1f%ad\x1f%s", "--numstat", "--", ".")
    if not raw:
        return []
    commits = []
    for block in raw.split("\x1e"):
        block = block.strip("\n")
        if not block:
            continue
        head, *rest = block.split("\n")
        parts = head.split("\x1f")
        if len(parts) < 3:
            continue
        date = fecha_git(parts[1])
        if date is None:
            continue
        c = Commit(parts[0], date, parts[2].strip())
        for line in rest:
            cols = line.split("\t")
            if len(cols) != 3:
                continue
            fname = cols[2]
            if re.search(r"(lock|\.min\.|\.snap$|\.svg$)", fname, re.I):
                continue
            if cols[0].isdigit():
                c.lineas_nuevas += int(cols[0])
            if cols[1].isdigit():
                c.lineas_borradas += int(cols[1])
        commits.append(c)
    return commits


MANIFIESTOS = ("package.json", "pyproject.toml", "requirements.txt", "setup.py", "Pipfile", "pom.xml",
             "build.gradle", "build.gradle.kts", "go.mod", "Cargo.toml", "composer.json", "Gemfile")
# Carpetas de primer nivel que no son un subproyecto aunque tengan un manifiesto.
NO_ES_PROYECTO = {"docs", "doc", "examples", "example", "samples", "test", "tests", "fixtures", "scripts", "tools", ".github"}
PADRES_MONOREPO = {"apps", "packages", "services", "modules", "libs"}


def carpetas_proyecto(archivos: List[str]) -> List[str]:
    """Raíz y subproyectos: backend/, frontend/, o apps/*/ y packages/*/ en monorepos."""
    dirs = {""}
    for f in archivos:
        parts = f.split("/")
        if parts[-1] not in MANIFIESTOS:
            continue
        if len(parts) == 2 and parts[0].lower() not in NO_ES_PROYECTO:
            dirs.add(parts[0] + "/")
        elif len(parts) == 3 and parts[0].lower() in PADRES_MONOREPO:
            dirs.add(parts[0] + "/" + parts[1] + "/")
    return sorted(dirs)


def plataformas_flutter(repo: Repo) -> Tuple[str, ...]:
    """Carpetas que `flutter create` genera (android/, ios/…) si el proyecto es Flutter (`pubspec.yaml` con `flutter`); si no, ninguna.

    Su Kotlin, Swift o Gradle no lo ha escrito el autor: no cuentan como stack suyo."""
    if "pubspec.yaml" not in repo._conjunto or not re.search(r"\bflutter\b", repo.leer("pubspec.yaml", 100_000), re.I):
        return ()
    from ...nucleo import datos
    return tuple(c + "/" for c in datos.coherencia()["flutter_plataformas"])


def detectar_stacks(repo: Repo) -> List[str]:
    stacks: List[str] = []
    generadas = plataformas_flutter(repo)

    def add(s):
        if s not in stacks:
            stacks.append(s)

    for d in repo.carpetas_proyecto:
        if d.startswith(generadas):
            continue
        has = lambda name: (d + name) in repo._conjunto  # noqa: E731
        under = re.escape(d)
        if has("package.json"):
            add("typescript" if (has("tsconfig.json") or repo.buscar("^" + under + r".*\.tsx?$")) else "javascript")
        if has("pyproject.toml") or has("requirements.txt") or has("setup.py") or has("Pipfile"):
            add("python")
        if has("pom.xml") or has("build.gradle") or has("build.gradle.kts"):
            add("kotlin" if repo.buscar("^" + under + r".*\.kt$") else "java")
        if has("go.mod"):
            add("go")
        if has("Cargo.toml"):
            add("rust")
        if has("composer.json"):
            add("php")
        if has("Gemfile"):
            add("ruby")
    if not stacks and repo.buscar(r"\.py$"):
        add("python")
    if repo.buscar(r"\.csproj$") or repo.buscar(r"\.sln$"):
        add("dotnet")
    # JavaScript y TypeScript juntos: basta con TypeScript.
    if "typescript" in stacks and "javascript" in stacks:
        stacks.remove("javascript")
    return stacks


def cargar(objetivo: str, incluir_sin_seguimiento: bool = False) -> Repo:
    """Carga un repositorio desde una ruta local o una URL de git.

    incluir_sin_seguimiento cuenta también los archivos nuevos sin commit (no ignorados), p. ej. tras --arreglar.
    """
    raiz = Path(objetivo).expanduser()
    if not raiz.exists():
        raise FileNotFoundError(objetivo)
    raiz = raiz.resolve()
    es_git = _git(raiz, "rev-parse", "--is-inside-work-tree") is not None
    archivos: List[str] = []
    if es_git:
        # Si te pasan una subcarpeta de un repo más grande (monorepo), se analiza solo esa carpeta y su historial.
        # (Carpeta ignorada por git o sin seguimiento: se queda como está y recorre el disco.)
        listados = _git(raiz, "ls-files", "-z")
        if listados is not None:
            if incluir_sin_seguimiento:
                listados += _git(raiz, "ls-files", "-z", "--others", "--exclude-standard") or ""
            archivos = sorted({f for f in listados.split("\0") if f})
    if not archivos:
        archivos = _recorrer(raiz)
    repo = Repo(raiz=raiz, archivos=archivos, es_git=es_git, nombre=raiz.name)
    if es_git:
        repo.commits = _leer_commits(raiz)
        repo.subcarpeta_de_git = (_git(raiz, "rev-parse", "--show-prefix") or "").strip()
        if repo.subcarpeta_de_git:
            _heredar_de_la_raiz(repo)
    for cand in ("README.md", "readme.md", "Readme.md", "README.MD", "README.rst", "README.txt", "README"):
        if cand in repo._conjunto:
            repo.ruta_readme = cand
            repo.readme = repo.leer(cand)
            break
    repo.carpetas_proyecto = carpetas_proyecto(repo.archivos)
    for d in repo.carpetas_proyecto:
        if (d + "package.json") in repo._conjunto:
            try:
                pj = json.loads(repo.leer(d + "package.json") or "{}")
            except ValueError:
                pj = {}
            repo.package_jsons[d] = pj if isinstance(pj, dict) else {}
    repo.package_json = repo.package_jsons.get("", {})
    repo.stacks = detectar_stacks(repo)
    repo.clase, repo.ecosistema = clase_de(repo), ecosistema_de(repo)
    return repo


HEREDABLES = re.compile(
    r"^(?:(?:LICEN[CS]E|COPYING)(?:\.\w+)?|\.github/workflows/[^/]+\.ya?ml|\.github/dependabot\.ya?ml|\.gitlab-ci\.yml)$", re.I)
README_RAIZ = re.compile(r"^README(?:\.(?:md|rst|txt))?$", re.I)


def _heredar_de_la_raiz(repo: Repo) -> None:
    """Una subcarpeta de un monorepo hereda la licencia, el CI y, si no tiene el suyo, el README de la raíz de git."""
    superior = (_git(repo.raiz, "rev-parse", "--show-toplevel") or "").strip()
    if not superior:
        return
    raiz_git = Path(superior)
    listados = _git(raiz_git, "ls-files", "-z") or ""
    tiene_readme = any(README_RAIZ.search(f) for f in repo.archivos)
    for f in sorted({f for f in listados.split("\0") if f}):
        es_readme = bool(README_RAIZ.search(f)) and not tiene_readme
        if f in repo._conjunto or not (HEREDABLES.search(f) or es_readme):
            continue
        repo.heredados[f] = raiz_git / f
        repo.archivos.append(f)
    repo.archivos.sort()
    repo._fs = set(repo.archivos)


def borrar_temporal(carpeta: Path) -> None:
    """Borra la carpeta temporal de un clon sin lanzar errores.

    En Windows git deja los packs de `.git` en solo lectura y `rmtree(ignore_errors=True)` los dejaba atrás en silencio:
    se les quita el atributo y se reintenta.
    """
    def quitar_solo_lectura(funcion: Callable[[str], None], ruta: str, _error: object) -> None:
        try:
            os.chmod(ruta, stat.S_IWRITE)
            funcion(ruta)
        except OSError:
            pass

    if sys.version_info >= (3, 12):
        shutil.rmtree(carpeta, onexc=quitar_solo_lectura)
    else:
        shutil.rmtree(carpeta, onerror=quitar_solo_lectura)


def clonar(url: str) -> Path:
    """Clona un repositorio remoto en una carpeta temporal (historial completo, sin blobs grandes)."""
    tmp = Path(tempfile.mkdtemp(prefix="filtro-"))
    res = subprocess.run(
        ["git", "clone", "--quiet", "--filter=blob:limit=5m", url, str(tmp / "repo")],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        borrar_temporal(tmp)
        raise RuntimeError(res.stderr.strip() or "No se pudo clonar el repositorio")
    return tmp / "repo"


def es_url(objetivo: str) -> bool:
    return bool(re.match(r"^(https?://|git@)", objetivo))


AVISO_SIN_HISTORIAL = (
    "He descargado el código desde GitHub sin git, así que las comprobaciones del historial de commits (volumen, mensajes, constancia y "
    "tamaño) no aplican y no cuentan en la nota. Para tenerlas, instala git (Windows: winget install --id Git.Git) y vuelve a ejecutarlo."
)


def _propietario_y_nombre(url: str) -> Optional[Tuple[str, str]]:
    m = re.match(r"^(?:https?://(?:www\.)?github\.com/|git@github\.com:)([^/\s]+)/([^/\s#?]+?)(?:\.git)?/?(?:[#?].*)?$", url.strip())
    return (m.group(1), m.group(2)) if m else None


def descargar_zip(url: str, token: Optional[str] = None, descargar: Optional[Callable[[str, Optional[str]], bytes]] = None) -> Path:
    """Descarga el código de un repositorio de GitHub como zip con la API (sin git) y lo extrae en una carpeta temporal.

    Devuelve la ruta de la carpeta del repositorio; su carpeta madre es temporal y la borra quien llama, igual que con `clonar`.
    No hay historial de git. `descargar(url, token)` sustituye a la red (para probar sin conexión).
    """
    partes = _propietario_y_nombre(url)
    if partes is None:
        raise RuntimeError("Sin git solo puedo descargar repositorios de github.com. Instala git o usa la carpeta del repositorio.")
    if descargar is None:
        from ... import red
        descargar = red.descargar
    try:
        datos = descargar(f"https://api.github.com/repos/{partes[0]}/{partes[1]}/zipball", token)
    except Exception as exc:
        raise RuntimeError(str(exc) or "No se pudo descargar el repositorio.") from exc
    tmp = Path(tempfile.mkdtemp(prefix="filtro-"))
    destino = tmp / "repo"
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            raiz = (tmp / "x").resolve().parent
            for info in z.infolist():
                nombre = info.filename.split("/", 1)[1] if "/" in info.filename else ""   # sin la carpeta «usuario-repo-sha/»
                if not nombre:
                    continue
                objetivo = (destino / nombre).resolve()
                if raiz not in objetivo.parents:           # nada fuera de la carpeta temporal
                    continue
                if info.is_dir():
                    objetivo.mkdir(parents=True, exist_ok=True)
                else:
                    objetivo.parent.mkdir(parents=True, exist_ok=True)
                    objetivo.write_bytes(z.read(info))
    except (zipfile.BadZipFile, OSError) as exc:
        borrar_temporal(tmp)
        raise RuntimeError("GitHub ha devuelto un archivo que no es un zip válido.") from exc
    destino.mkdir(exist_ok=True)
    return destino


def obtener(url: str, token: Optional[str] = None) -> Path:
    """Código de un repositorio remoto: con git si está instalado y, si no, descargando el zip de GitHub."""
    if shutil.which("git"):
        return clonar(url)
    return descargar_zip(url, token)
