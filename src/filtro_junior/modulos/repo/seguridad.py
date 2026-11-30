"""Seguridad: secretos, .gitignore, archivos pesados y dependencias al día."""

from __future__ import annotations

import re

from ...nucleo.textos import plural
from .calidad import es_test_o_fixture
from .comprobacion import Resultado, comprobacion
from .documentacion import variables_de_entorno
from .repo import Repo

ARCHIVOS_SECRETOS = re.compile(
    r"(^|/)(\.env(\.local|\.development|\.production|\.prod|\.dev)?|.*\.pem|id_rsa|id_ed25519|.*\.p12|.*\.pfx|"
    r"credentials\.json|service-account.*\.json|.*\.keystore|\.npmrc|\.pypirc)$",
    re.I,
)
PATRONES_SECRETOS = [
    ("Clave de AWS", r"AKIA[0-9A-Z]{16}"),
    ("Token de GitHub", r"gh[pousr]_[A-Za-z0-9]{36,}"),
    ("Clave de OpenAI", r"sk-(proj-)?[A-Za-z0-9_\-]{32,}"),
    ("Clave de Anthropic", r"sk-ant-[A-Za-z0-9_\-]{30,}"),
    ("Clave de Stripe", r"sk_live_[0-9a-zA-Z]{20,}"),
    ("Clave de Google", r"AIza[0-9A-Za-z_\-]{35}"),
    ("Token de Slack", r"xox[baprs]-[0-9A-Za-z\-]{10,}"),
    ("Clave privada", r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    ("Cadena de conexión con contraseña", r"(mongodb(\+srv)?|postgres(ql)?|mysql|redis)://[^\s:/]+:[^\s@/]{4,}@"),
    ("Contraseña en claro", r"(?i)\b(password|passwd|pwd|secret|api_?key|token)\b\s*[:=]\s*[\"'][^\"'\s$<{]{8,}[\"']"),
    # Sin (?i) ni \b: estos también se buscan en el historial con `git log -E`.
    ("Secreto JWT", r"[jJ][wW][tT][_.-]?([sS]ecret|[kK]ey)[ ]*[:=][ ]*[\"']?[A-Za-z0-9+/=_-]{32,}"),
    ("Token JWT", r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
]
# Genéricos: en tests y fixtures casi siempre son valores inventados. Los de proveedor
# (AKIA…, ghp_…, sk-…) tienen formato real y se buscan en todas partes.
SECRETOS_GENERICOS = {"Cadena de conexión con contraseña", "Contraseña en claro", "Token JWT"}
MARCA_IGNORAR = "filtro: ignore"
MARCADOR_FALSO = re.compile(r"(example|ejemplo|change_?me|changethis|changeit|your[_-]?|tu[_-]|xxx|placeholder|dummy|test|fake|<|\*\*\*|"
                         r"process\.env|os\.environ|\$\{|\{\{)", re.I)


# Valores inventados: abecedario o dígitos seguidos, o un carácter repetido (AKIAQQQQ…). Una clave real no los tiene.
VALOR_FALSO = re.compile(r"abcdefgh|ABCDEFGH|0123456789|(\w)\1{7,}")


# Contraseñas de desarrollo local que todo el mundo conoce (root/root, postgres/postgres…): no protegen nada, así que no son un secreto.
CREDENCIAL_LOCAL = {"root", "admin", "postgres", "password", "pass", "1234", "12345", "123456", "secret", "changeme", "sa", "user", "guest",
                    "mysql", "mariadb", "dev", "development", "local", "localhost", "demo", "default", "mongo", "redis", "rabbitmq"}
CONEXION = re.compile(r"^[A-Za-z+]+://([^\s:/]+):([^\s@/]+)@$")
HOST_LOCAL = re.compile(r"(localhost|127\.0\.0\.1|0\.0\.0\.0|host\.docker\.internal)\b", re.I)


def _es_local(value: str, despues: str = "") -> bool:
    """Credenciales de desarrollo evidentes: una contraseña típica o una conexión a un servidor de tu propio equipo.

    `despues` son los caracteres que siguen a la coincidencia: en una cadena de conexión, el servidor.
    """
    conexion = CONEXION.match(value)
    if conexion:
        return conexion.group(2).lower() in CREDENCIAL_LOCAL or bool(HOST_LOCAL.match(despues))
    ultimo = re.split(r"[:=]", value)[-1].strip().strip("\"';, ")
    return ultimo.lower() in CREDENCIAL_LOCAL


def _es_falso(value: str, despues: str = "") -> bool:
    return bool(MARCADOR_FALSO.search(value) or VALOR_FALSO.search(value) or _es_local(value, despues))


CARPETA_DEPENDENCIAS = re.compile(r"(^|/)(node_modules|vendor|\.venv|venv|site-packages|bower_components)/")
# Binarios de claves: se consideran expuestos sin mirar dentro (salvo certificados de prueba en tests).
ARCHIVOS_CLAVE = re.compile(r"\.(pem|p12|pfx|keystore|jks)$|(^|/)(id_rsa|id_ed25519|credentials\.json|service-account[^/]*\.json)$", re.I)
# [ \t]* y no \s*: con «APP_KEY=» vacío, \s* cruzaba el salto de línea y tomaba la línea siguiente como el secreto.
ASIGNACION_SENSIBLE = re.compile(
    r"^[ \t]*(export[ \t]+)?[\w.-]*(secret|key|token|pass|pwd|credential|auth|private)[\w.-]*[ \t]*[=:][ \t]*['\"]?([^\s'\"]{6,})",
    re.I | re.M)
AUTH_NPM = re.compile(r"_(authToken|auth|password)[ \t]*=[ \t]*['\"]?([^\s'\"]{6,})")


def _es_archivo_secreto(path: str) -> bool:
    return bool(ARCHIVOS_SECRETOS.search(path)) and not re.search(r"\.(example|sample|template|dist)$", path, re.I) \
        and not CARPETA_DEPENDENCIAS.search(path)


def _texto_sensible(text: str) -> bool:
    for label, pat in PATRONES_SECRETOS:
        if label == "Contraseña en claro":
            continue  # cubierto abajo con el formato CLAVE=valor de un .env
        if any(not _es_falso(m.group(0), text[m.end():m.end() + 40]) for m in re.finditer(pat, text)):
            return True
    if any(not _es_falso(m.group(2)) for m in AUTH_NPM.finditer(text)):
        return True
    return any(not _es_falso(m.group(3)) and not m.group(3).startswith("$") for m in ASIGNACION_SENSIBLE.finditer(text))


def _riesgo_archivo_secreto(path: str, text: str) -> str:
    """"clave", "credenciales", "prueba" (certificado de test) o "sin credenciales"."""
    if ARCHIVOS_CLAVE.search(path):
        return "prueba" if es_test_o_fixture(path) else "clave"
    return "credenciales" if _texto_sensible(text) else "sin credenciales"


def _enmascarar(s: str) -> str:
    s = s.strip()
    return s[:6] + "…" + s[-2:] if len(s) > 10 else "…"


@comprobacion("repo.env-versionado")
def _(r: Repo) -> Resultado:
    bad = [f for f in r.archivos if _es_archivo_secreto(f)]
    risky, harmless = [], []
    for f in bad:
        risk = _riesgo_archivo_secreto(f, r.leer(f, 500_000))
        (harmless if risk in ("prueba", "sin credenciales") else risky).append(f if risk == "clave" else f"{f} ({risk})")
    if risky:
        return Resultado(0, f"{plural(len(risky), 'archivo', 'archivos')} con secretos versionados.", (risky + harmless)[:10])
    if harmless:
        return Resultado(0.5, "Hay archivos de configuración sensibles versionados, aunque sin credenciales reales: "
                       "renómbralos a .example o sácalos del repo.", harmless[:10], critico=False)
    return Resultado(1, "No hay .env ni claves versionadas.")


# Archivos de configuración: ahí los secretos suelen ir sin comillas (`password=abc123`, `jwt.secret: ...`) y no los ve el patrón del código.
EXTENSIONES_CONFIG = (".properties", ".yml", ".yaml", ".json", ".config", ".ini", ".toml", ".cfg", ".conf", ".xml")
SIN_CONFIG = re.compile(r"(^|/)(package(-lock)?\.json|tsconfig[^/]*\.json|composer\.lock|(locales?|i18n|lang|translations?|messages?)/)|\.example$|\.sample$", re.I)
CLAVE_SECRETA = r"[\w.\-]*(?:password|passwd|pwd|secret|api[_-]?key|apikey|token|private[_-]?key|credential)s?"
CONFIG_SECRETO = re.compile(r"""^\s*["']?(""" + CLAVE_SECRETA + r""")["']?\s*[:=]\s*["']?([^\s"'#,}{$<>%@!][^\s"'#,}]{5,})["']?\s*,?\s*(?:#.*)?$""", re.I | re.M)
CLAVE_NO_SECRETA = re.compile(r"(file|path|name|url|uri|enabled|expir\w*|ttl|length|policy|type|field|header|param\w*|required|min|max|endpoint|prefix|"
                              r"timeout|time|hours|minutes|seconds|ref|encoder|algorithm|provider|class|salt\w*)$")
CADENA_CLAVE = re.compile(r"(?i)\b(?:password|pwd)\s*=\s*([^;\"'\s{}$%]{6,})")
VALOR_NO_SECRETO = {"true", "false", "null", "none", "required", "optional"}


def _secretos_de_configuracion(f: str, text: str) -> list:
    """Contraseñas, tokens y claves sin comillas de un archivo de configuración, salvo las de desarrollo local o las que vienen del entorno."""
    hallados = []
    for m in CONFIG_SECRETO.finditer(text):
        clave, valor = m.group(1), m.group(2)
        ultimo = re.split(r"[._-]", clave.lower())[-1]
        if CLAVE_NO_SECRETA.search(ultimo) or valor.lower() in VALOR_NO_SECRETO or _es_falso(valor):
            continue
        hallados.append(f"Contraseña en configuración en {f}:{text.count(chr(10), 0, m.start()) + 1} ({_enmascarar(valor)})")
        break
    if not hallados:   # «Server=db;Password=abc123;» dentro de una cadena de conexión
        for m in CADENA_CLAVE.finditer(text):
            if not _es_falso(m.group(1)):
                hallados.append(f"Contraseña en configuración en {f}:{text.count(chr(10), 0, m.start()) + 1} ({_enmascarar(m.group(1))})")
                break
    return hallados


@comprobacion("repo.secretos")
def _(r: Repo) -> Resultado:
    hits = []
    ignored = r.rutas_ignoradas()
    for f in r.archivos_de_texto():
        if r.tamano(f) > 500_000 or re.search(r"(lock|\.min\.js$|\.map$)", f) or ignored(f):
            continue
        text = r.leer(f, 500_000)
        in_tests = es_test_o_fixture(f)
        en_config = f.lower().endswith(EXTENSIONES_CONFIG) and not SIN_CONFIG.search(f)
        previos = len(hits)
        for label, pat in PATRONES_SECRETOS:
            if in_tests and label in SECRETOS_GENERICOS:
                continue
            for m in re.finditer(pat, text):
                val = m.group(0)
                if _es_falso(val, text[m.end():m.end() + 40]):
                    continue
                line_start = text.rfind("\n", 0, m.start()) + 1
                line_end = text.find("\n", m.end())
                if MARCA_IGNORAR in text[line_start:line_end if line_end != -1 else None]:
                    continue
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{label} en {f}:{line} ({_enmascarar(val)})")
                break
        if en_config and not in_tests and len(hits) == previos:
            hits += _secretos_de_configuracion(f, text)
        if len(hits) >= 15:
            break
    if hits:
        return Resultado(0, f"{plural(len(hits), 'posible secreto', 'posibles secretos')} en el código.", hits)
    return Resultado(1, "No encuentro claves ni contraseñas en el código.")


SECRETOS_PROVEEDOR = [(label, pat) for label, pat in PATRONES_SECRETOS if label not in SECRETOS_GENERICOS]


@comprobacion("repo.historial-secretos")
def _(r: Repo) -> Resultado:
    if not r.es_git:
        return Resultado(None, "No es un repositorio git.")
    ignored = r.rutas_ignoradas()
    current = set(r.archivos)
    hits, harmless = [], []
    # 1. Archivos de secretos que estuvieron versionados y ya no están.
    listed = r.git("log", "--all", "--format=", "--name-only", "--relative", "--diff-filter=AMR", "--", ".") or ""
    past = sorted({f for f in listed.splitlines() if f and f not in current and _es_archivo_secreto(f) and not ignored(f)})
    for f in past[:15]:
        if ARCHIVOS_CLAVE.search(f):
            if _riesgo_archivo_secreto(f, "") == "prueba":
                harmless.append(f"{f}: certificado de prueba que estuvo versionado.")
            else:
                hits.append(f"{f}: archivo de claves borrado, pero sigue en el historial.")
            continue
        shas = (r.git("log", "--all", "--format=%h", "--diff-filter=AM", "-n", "10", "--relative", "--", f) or "").split()
        leaked = next((sha for sha in shas if _texto_sensible(r.git("show", f"{sha}:./{f}") or "")), None)
        if leaked:
            hits.append(f"{f}: estuvo versionado con credenciales (commit {leaked}).")
        else:
            harmless.append(f"{f}: estuvo versionado, sin credenciales aparentes.")
    # 2. Claves con formato de proveedor que se añadieron en algún commit y ya no están en el código.
    rx = "|".join(p for _, p in SECRETOS_PROVEEDOR)
    log = r.git("log", "--all", "-E", f"-G{rx}", "-p", "-U0", "--no-color", "--no-ext-diff", "--relative", "--format=\x1e%h", "--", ".") or ""
    for block in log.split("\x1e")[1:]:
        sha, _, diff = block.partition("\n")
        path = ""
        for line in diff.splitlines():
            if line.startswith("+++ "):
                path = line[6:] if line.startswith("+++ b/") else ""
                continue
            if not line.startswith("+") or not path or ignored(path) or CARPETA_DEPENDENCIAS.search(path) or MARCA_IGNORAR in line:
                continue
            for label, pat in SECRETOS_PROVEEDOR:
                m = re.search(pat, line)
                if m and not _es_falso(m.group(0), line[m.end():m.end() + 40]) and m.group(0) not in r.leer(path, 500_000):
                    hits.append(f"{label} en {path} (commit {sha.strip()}), ya borrada del código ({_enmascarar(m.group(0))})")
                    break
        if len(hits) >= 15:
            break
    hits = list(dict.fromkeys(hits))
    if hits:
        return Resultado(0, f"{plural(len(hits), 'secreto borrado que sigue', 'secretos borrados que siguen')} en el historial.", hits + harmless)
    if harmless:
        return Resultado(0.5, "Hubo archivos de secretos versionados; no parecen tener credenciales, pero siguen en el historial.",
                       harmless, critico=False)
    return Resultado(1, "El historial no guarda archivos de secretos ni claves borradas.")


ENV_IGNORADO = {".env", "/.env", "**/.env", ".env*", "*.env", ".env/"}      # líneas que dejan fuera el .env (`.env.backup` no)


@comprobacion("repo.gitignore")
def _(r: Repo) -> Resultado:
    if not r.existe(".gitignore"):
        return Resultado(0, "No hay .gitignore.")
    # En un monorepo, backend/.gitignore y frontend/.gitignore también cuentan.
    gi = "\n".join(r.leer(d + ".gitignore") for d in r.carpetas_proyecto)
    # `.env` solo se pide si el proyecto lo usa (hay un .env*, lo lee el código o es Laravel), y como línea completa: `.env.backup` no lo cubre.
    usa_env = bool(r.buscar(r"(^|/)\.env(\.[\w.-]+)?$") or r.existe("artisan") or variables_de_entorno(r, first=True))
    need = [".env"] if usa_env else []
    if any(s in r.stacks for s in ("javascript", "typescript")):
        need.append("node_modules")
    if "python" in r.stacks:
        need.append("__pycache__")
    if any(s in r.stacks for s in ("java", "kotlin", "rust")):
        maven = any(r.existe(d + "pom.xml") for d in r.carpetas_proyecto)
        need.append("target" if "rust" in r.stacks or maven else "build")
    lineas = {ln.strip() for ln in gi.splitlines()}
    missing = [n for n in need if (not lineas & ENV_IGNORADO if n == ".env" else n not in gi)]
    if not missing:
        return Resultado(1, ".gitignore cubre dependencias, builds y .env." if usa_env else ".gitignore cubre dependencias y builds.")
    return Resultado(max(0.3, 1 - 0.35 * len(missing)), "Al .gitignore le falta: " + ", ".join(missing))


@comprobacion("repo.peso")
def _(r: Repo) -> Resultado:
    heavy_dirs = sorted({f.split("/")[0] + "/" for f in r.archivos if re.match(r"^(node_modules|venv|\.venv|env|__pycache__|target|dist|build|\.next)/", f)})
    big = [f"{f} ({r.tamano(f) // 1_048_576} MB)" for f in r.archivos if r.tamano(f) > 5 * 1_048_576]
    found = heavy_dirs + big
    if found:
        return Resultado(0, "Versionados: " + ", ".join(found[:5]), found[:10])
    return Resultado(1, "Nada pesado versionado.")


@comprobacion("repo.dependencias-auto")
def _(r: Repo) -> Resultado:
    if not (r.stacks or r.clase or r.ecosistema):
        return Resultado(None, "Stack no detectado.")
    cfg = r.buscar(r"^(\.github/dependabot\.ya?ml|(\.github/|\.gitlab/)?renovate\.json5?|\.renovaterc(\.json5?)?)$")
    if cfg or (isinstance(r.package_json, dict) and "renovate" in r.package_json):
        return Resultado(1, "Actualizaciones automáticas: " + (cfg[0] if cfg else "renovate en package.json") + ".")
    return Resultado(0, "Ni Dependabot ni Renovate configurados.")
