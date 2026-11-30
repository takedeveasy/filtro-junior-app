"""Lo que se encuentra leyendo el código del repo, convertido en preguntas de entrevista sobre ese código concreto.

Sin IA: cada detector busca un patrón (un endpoint, una excepción tragada, un TODO, una consulta dentro de un bucle, una
librería…) y guarda dónde está. Cada hallazgo se convierte en una pregunta con la plantilla de `datos/entrevista_codigo.json`,
que cita el archivo y la línea. Así dos proyectos distintos no reciben las mismas preguntas.
"""

from __future__ import annotations

import json
import random
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ...nucleo import datos
from ..codigo.fuentes import ES_TEST, EXCLUIR, FUENTE, MAX_ARCHIVOS, MAX_BYTES, _fuentes, _linea_de  # noqa: F401  (alias: lo usan los detectores de aquí)
from ..codigo.funciones import funciones
from ..codigo.hechos import Hecho
from ..repo.repo import Repo


def cfg() -> Dict[str, Any]:
    return datos.cargar("entrevista_codigo")


def consejo_de_stack(clave: str, tecnologias: Iterable[str]) -> str:
    """La herramienta propia de la primera tecnología del repo que la tiene (`por_stack` en los datos); '' si ninguna."""
    presentes = {t.lower() for t in tecnologias}
    return next((consejo for tecnologia, consejo in cfg()["por_stack"][clave].items() if tecnologia in presentes), "")


def valor_de_stack(clave: str, tecnologias: Iterable[str]) -> str:
    """Lo mismo, pero con el texto neutro del stack desconocido en lugar de ''."""
    return consejo_de_stack(clave, tecnologias) or cfg()["por_stack"]["sin_stack"][clave]


def _corta(texto: str, n: int = 90) -> str:
    t = " ".join(texto.split())
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


# ---------------------------------------------------------------------------
# Detectores sobre el código de producción
ENDPOINTS = [
    # Spring: @PostMapping("/x") o @RequestMapping(value = "/x", method = POST)
    (re.compile(r"@(Get|Post|Put|Delete|Patch)Mapping\s*\(\s*(?:value\s*=\s*|path\s*=\s*)?\"([^\"]*)\""), lambda m: (m.group(1).upper(), m.group(2))),
    # Express / Fastify: router.post('/x', ...). La ruta empieza por «/» para no confundirlo con un dict.get('clave') de Python.
    (re.compile(r"\b(?:app|router|server|api|routes?)\.(get|post|put|delete|patch)\s*\(\s*['\"`](/[^'\"`]*)['\"`]"), lambda m: (m.group(1).upper(), m.group(2))),
    # NestJS: @Post('x')
    (re.compile(r"@(Get|Post|Put|Delete|Patch)\(\s*['\"]([^'\"]*)['\"]\s*\)"), lambda m: (m.group(1).upper(), "/" + m.group(2).lstrip("/"))),
    # FastAPI / Flask moderno: @app.post("/x") o @router.get("/x")
    (re.compile(r"@\w+\.(get|post|put|delete|patch)\(\s*['\"]([^'\"]+)['\"]"), lambda m: (m.group(1).upper(), m.group(2))),
    # Flask clásico: @app.route("/x", methods=["POST"])
    (re.compile(r"@\w+\.route\(\s*['\"]([^'\"]+)['\"](?:[^)]*methods\s*=\s*\[\s*['\"](\w+)['\"])?"), lambda m: ((m.group(2) or "GET").upper(), m.group(1))),
    # Laravel: Route::post('/x', ...)
    (re.compile(r"Route::(get|post|put|delete|patch)\(\s*['\"]([^'\"]+)['\"]"), lambda m: (m.group(1).upper(), m.group(2))),
]
VALIDACION = re.compile(r"@Valid\b|@NotNull|@NotBlank|@Size\(|\bz\.object\(|\bJoi\.|class-validator|@IsString|\bBaseModel\)|pydantic|express-validator|"
                        r"\byup\.|Validator::make|\$request->validate|forms?\.(?:Model)?Form\b|serializers\.\w*Serializer|"
                        # validación a mano: se responde 400/422 o se lanza un error de entrada inválida
                        r"status\(\s*4(?:00|22)\s*\)|BAD_REQUEST|status_code\s*=\s*4(?:00|22)|abort\(\s*400|\bajv\b|"
                        r"throw new \w*Validation\w*\(", re.I)
# Indicios de que se comprueba algo, pero que no dicen que sea la entrada: no bastan para afirmar «validas la entrada» (ni para negarlo).
VALIDACION_FLOJA = re.compile(r"BadRequest|IllegalArgumentException|raise\s+ValueError|throw new Error\(|ResponseStatusException|\.isBlank\(\)|\.isEmpty\(\)|== null|is None|empty\(\$", re.I)
# El endpoint recibe un cuerpo (solo entonces tiene sentido hablar de validar su entrada).
CUERPO = re.compile(r"@RequestBody|@ModelAttribute|@Valid\b|req\.body|request\.(?:json|form|data|body|get_json)|\$request\b|Request\b|Body\(|BaseModel|Schema\b|\bDto\b|\bbody\b")
# «localhost» como valor por defecto de una variable de entorno no es una URL puesta a mano.
POR_DEFECTO_DE_ENTORNO = re.compile(r"(?:env|getenv|environ\.get)\s*\([^()\n]*,\s*$|process\.env\.\w+\s*(?:\|\||\?\?)\s*$", re.I)
# Modelo de usuario o inicio de sesión: sin él, «password» suele ser la de la base de datos.
USUARIO = re.compile(r"(?i)\bclass\s+\w*(?:user|usuario)\w*|\bmodel\s+User\b|create\s+table\s+\w*(?:users?|usuarios?)\b|['\"]/(?:login|signin|register|registro|auth)\b|\blogin\s*\(|\$table\s*=\s*['\"]users")
TRANSACCION = re.compile(r"@Transactional\b|transaction\.atomic|\$transaction\(|\.transaction\(|BEGIN\s+TRANSACTION|session\.begin\(|DB::transaction")
CAPTURA_VACIA = [
    re.compile(r"catch\s*\(\s*[\w.|\s]+\s+\w+\s*\)\s*\{\s*(?://[^\n]*\s*)?\}"),                                  # Java/C#: catch (Exception e) {}
    re.compile(r"catch\s*\(\s*\w*\s*\)\s*\{\s*(?:console\.(?:log|error)\([^)]*\);?\s*)?\}"),                       # JS: catch (e) { console.log(e) }
    re.compile(r"catch\s*\(\s*[\w.|\s]+\s+(\w+)\s*\)\s*\{\s*\1\.printStackTrace\(\);?\s*\}"),                       # Java: e.printStackTrace()
    re.compile(r"except(?:\s+(?:Exception|BaseException))?(?:\s+as\s+\w+)?\s*:\s*\n\s*(?:pass|print\([^)]*\))\s*\n"),  # Python: except: pass
]
TODO = re.compile(r"(?://|#|/\*|\*)\s*(TODO|FIXME|HACK|XXX)\b[:\s-]*([^\n*]{4,})")
LOCALHOST = re.compile(r"['\"`](https?://(?:localhost|127\.0\.0\.1)(?::\d+)?[^'\"`]*)['\"`]")
SQL_CONCATENADO = re.compile(r"['\"`]\s*(SELECT|INSERT|UPDATE|DELETE)\b[^'\"`\n]*['\"`]\s*\+\s*\w|"
                             r"\bf['\"]\s*(SELECT|INSERT|UPDATE|DELETE)\b[^'\"\n]*\{|`\s*(SELECT|INSERT|UPDATE|DELETE)\b[^`]*\$\{|"
                             # C#: $"SELECT … {id}"; Java: String.format("SELECT … %s", id); la cadena partida en varias líneas con + variable.
                             r"\$@?\"\s*(SELECT|INSERT|UPDATE|DELETE)\b[^\"\n]*\{|"
                             r"\bString\.format\(\s*\"\s*(SELECT|INSERT|UPDATE|DELETE)\b[^\"\n]*%[sd]|"
                             r"['\"]\s*(SELECT|INSERT|UPDATE|DELETE)\b[^;]{0,200}?['\"]\s*\+\s*[A-Za-z_]", re.I)
SQL_PHP = re.compile(r"\"\s*(SELECT|INSERT|UPDATE|DELETE)\b[^\"\n]*\$\w|\"\s*(SELECT|INSERT|UPDATE|DELETE)\b[^\"\n]*\"\s*\.\s*\$\w|['\"]\s*(SELECT|INSERT|UPDATE|DELETE)\b[^'\"\n]*['\"]\s*\.\s*\$\w", re.I)
BUCLE = re.compile(r"^\s*(?:for\s*\(|for\s+\w+(?:\s*,\s*\w+)?\s+in\s|while\s*\(|.*\.(?:forEach|map)\(\s*(?:async\s*)?\(?\w*\)?\s*=>)", re.M)
CONSULTA = re.compile(r"\b\w*(?:Repository|Repo|repository|repo|Dao|dao)\.(?:find|get|save|delete|exists|count)\w*\(|\bawait\s+(?:fetch|axios)|"
                      r"\.objects\.(?:get|filter)\(|\bsession\.query\(|\.query\(\s*['\"`]|\bprisma\.\w+\.find")
USE_EFFECT = re.compile(r"useEffect\(\s*\(\)\s*=>\s*\{(?P<cuerpo>.{0,700}?)\}\s*,\s*\[(?P<deps>[^\]]*)\]\s*\)", re.S)
CONTRASENA = re.compile(r"(?i)\bpassword\b|\bcontrase(?:ñ|n)a\b")
HASH = re.compile(r"(?i)bcrypt|argon2|passlib|PasswordEncoder|make_password|password_hash|Hash::make|scrypt|pbkdf2")
JWT = re.compile(r"(?i)jsonwebtoken|\bjjwt\b|io\.jsonwebtoken|PyJWT|\bjwt\.(?:sign|encode)|JwtService|firebase/php-jwt")
ALMACEN_TOKEN = re.compile(r"localStorage\.setItem\(\s*['\"`]\w*token", re.I)

def _cierre(texto: str, abre: int, par: str) -> int:
    """Posición donde se cierra el paréntesis o la llave que se abre en `abre`; -1 si no se cierra."""
    cierra = ")" if par == "(" else "}"
    nivel = 0
    for i in range(abre, len(texto)):
        if texto[i] == par:
            nivel += 1
        elif texto[i] == cierra:
            nivel -= 1
            if nivel == 0:
                return i
    return -1


def _cuerpo_del_bucle(texto: str, m: "re.Match[str]") -> Tuple[int, str]:
    """(posición, texto) del cuerpo del bucle que casó `BUCLE`. Si no se sabe delimitar, los 400 caracteres siguientes, como antes."""
    pie = (m.end(), texto[m.end(): m.end() + 400])
    fin_de_linea = texto.find("\n", m.end())
    cabecera = texto[m.start(): len(texto) if fin_de_linea < 0 else fin_de_linea]
    if cabecera.rstrip().endswith(":"):                    # Python: el cuerpo son las líneas más sangradas que el bucle
        sangria = len(cabecera) - len(cabecera.lstrip())
        cuerpo = []
        for linea in texto[fin_de_linea + 1:].split("\n"):
            if linea.strip() and len(linea) - len(linea.lstrip()) <= sangria:
                break
            cuerpo.append(linea)
        return fin_de_linea + 1, "\n".join(cuerpo)
    flecha = list(re.finditer(r"\.(?:forEach|map)\(", texto[m.start(): m.end()]))
    if flecha:                                             # forEach/map: lo que hay dentro de sus paréntesis
        abre = m.start() + flecha[-1].end() - 1
        cierre = _cierre(texto, abre, "(")
        return (abre, texto[abre: cierre]) if cierre > 0 else pie
    cierre = _cierre(texto, m.end() - 1, "(")              # for (...) / while (...)
    if cierre < 0:
        return pie
    resto = texto[cierre + 1:]
    inicio = cierre + 1 + (len(resto) - len(resto.lstrip()))
    if texto[inicio: inicio + 1] == "{":
        fin = _cierre(texto, inicio, "{")
        return (inicio, texto[inicio: fin]) if fin > 0 else pie
    fin = texto.find(";", inicio)                          # sin llaves: una sola sentencia
    return (inicio, texto[inicio: fin if fin > 0 else inicio + 400])


def _funciones_largas(ruta: str, texto: str) -> List[Hecho]:
    """Todas las funciones del archivo con su tamaño (las mide modulos/codigo/funciones.py)."""
    return [Hecho("funcion-larga", ruta, f.linea, {"funcion": f.nombre, "lineas": f.lineas}) for f in funciones(ruta, texto)]


def _en_el_codigo(repo: Repo, ruta: str, texto: str) -> List[Hecho]:
    hechos: List[Hecho] = []
    for rx, partes in ENDPOINTS:
        for m in rx.finditer(texto):
            metodo, camino = partes(m)
            hechos.append(Hecho("endpoint", ruta, _linea_de(texto, m.start()), {"metodo": metodo, "ruta": camino or "/"}))
    m = TRANSACCION.search(texto)
    if m:
        hechos.append(Hecho("transaccion", ruta, _linea_de(texto, m.start()), {"codigo": _corta(m.group(0), 40)}))
    for rx in CAPTURA_VACIA:
        for m in rx.finditer(texto):
            hechos.append(Hecho("captura-vacia", ruta, _linea_de(texto, m.start()), {"codigo": _corta(m.group(0), 70)}))
    for m in TODO.finditer(texto):
        hechos.append(Hecho("todo", ruta, _linea_de(texto, m.start()), {"marca": m.group(1).upper(), "texto": _corta(m.group(2).strip(), 80)}))
    for m in LOCALHOST.finditer(texto):
        if POR_DEFECTO_DE_ENTORNO.search(texto[texto.rfind("\n", 0, m.start()) + 1:m.start()]):
            continue
        hechos.append(Hecho("localhost", ruta, _linea_de(texto, m.start()), {"url": _corta(m.group(1), 60)}))
    consultas = list(SQL_CONCATENADO.finditer(texto))
    if ruta.lower().endswith(".php"):
        consultas += list(SQL_PHP.finditer(texto))
    vistas = set()
    for m in sorted(consultas, key=lambda x: x.start()):
        linea = _linea_de(texto, m.start())
        if linea not in vistas:   # una misma consulta la pueden detectar dos patrones
            vistas.add(linea)
            hechos.append(Hecho("sql-concatenado", ruta, linea, {"codigo": _corta(m.group(0), 70)}))
    for m in BUCLE.finditer(texto):
        desde, bloque = _cuerpo_del_bucle(texto, m)
        bloque = bloque[:400]
        c = CONSULTA.search(bloque)
        if c and bloque[: c.start()].count("\n") <= 6:
            hechos.append(Hecho("consulta-en-bucle", ruta, _linea_de(texto, desde + c.start()), {"codigo": _corta(c.group(0), 50)}))
    for m in USE_EFFECT.finditer(texto):
        cuerpo = m.group("cuerpo")
        if re.search(r"\bfetch\(|axios\.|\.get\(|\.post\(", cuerpo) and not re.search(r"\breturn\s*\(?\s*\(\)\s*=>|AbortController|ignore\s*=\s*true", cuerpo):
            hechos.append(Hecho("efecto-sin-limpieza", ruta, _linea_de(texto, m.start()), {"deps": m.group("deps").strip() or "ninguna"}))
    if ALMACEN_TOKEN.search(texto):
        m = ALMACEN_TOKEN.search(texto)
        hechos.append(Hecho("token-en-localstorage", ruta, _linea_de(texto, m.start()), {}))
    largas = [h for h in _funciones_largas(ruta, texto) if h.valores["lineas"] >= int(cfg()["funcion_larga_lineas"])]
    hechos += largas
    return hechos


# ---------------------------------------------------------------------------
# Tests, librerías e historial
NOMBRE_TEST = [
    re.compile(r"@DisplayName\(\s*\"([^\"]{8,})\"\s*\)"),
    re.compile(r"\b(?:it|test)\(\s*['\"`]([^'\"`]{8,})['\"`]"),
    re.compile(r"^\s*(?:async\s+)?def\s+(test_\w{4,})\s*\(", re.M),
    re.compile(r"@Test[\s\S]{0,80}?void\s+(\w{6,})\s*\("),
]


def _tests(repo: Repo, archivos: List[str]) -> List[Hecho]:
    salida: List[Hecho] = []
    for f in [a for a in repo.archivos if ES_TEST.search(a) and FUENTE.search(a) and not EXCLUIR.search(a)][:40]:
        texto = repo.leer(f, MAX_BYTES)
        for rx in NOMBRE_TEST:
            for m in rx.finditer(texto):
                nombre = m.group(1)
                legible = nombre.replace("_", " ") if " " not in nombre else nombre
                salida.append(Hecho("test", f, _linea_de(texto, m.start(1)), {"test": _corta(legible, 80)}))     # la línea del nombre, no la de un hueco o una anotación anteriores
    return salida


def dependencias(repo: Repo) -> List[Hecho]:
    """Dependencias declaradas (package.json, pom.xml, build.gradle, requirements, pyproject, composer.json) que tienen pregunta propia."""
    conocidas: Dict[str, Any] = cfg()["librerias"]
    vistas: Dict[str, Hecho] = {}

    def anotar(nombre: str, archivo: str) -> None:
        clave = nombre.strip().lower()
        for patron, datos_lib in conocidas.items():
            if re.fullmatch(patron, clave) and datos_lib["nombre"] not in vistas:
                vistas[datos_lib["nombre"]] = Hecho("libreria", archivo, 0, {"libreria": nombre.strip(), "clave": patron})

    for f in repo.archivos:
        base = f.rsplit("/", 1)[-1].lower()
        if EXCLUIR.search(f):
            continue
        if base == "package.json":
            try:
                pj = json.loads(repo.leer(f, MAX_BYTES) or "{}")
            except ValueError:
                continue
            for seccion in ("dependencies", "devDependencies"):
                for nombre in (pj.get(seccion) or {}):
                    anotar(nombre, f)
        elif base == "pom.xml":
            for nombre in re.findall(r"<artifactId>([^<]+)</artifactId>", repo.leer(f, MAX_BYTES)):
                anotar(nombre, f)
        elif base in ("build.gradle", "build.gradle.kts"):
            for nombre in re.findall(r"['\"][\w.-]+:([\w.-]+)(?::[^'\"]*)?['\"]", repo.leer(f, MAX_BYTES)):
                anotar(nombre, f)
        elif base.startswith("requirements") and base.endswith(".txt") or base == "pyproject.toml":
            for nombre in re.findall(r"^\s*['\"]?([A-Za-z][\w.-]+)", repo.leer(f, MAX_BYTES), re.M):
                anotar(nombre, f)
        elif base == "composer.json":
            try:
                cj = json.loads(repo.leer(f, MAX_BYTES) or "{}")
            except ValueError:
                continue
            for nombre in (cj.get("require") or {}):
                anotar(nombre.split("/")[-1], f)
    return list(vistas.values())


ESQUELETO = re.compile(r"(?i)\b(scaffold|initial|init|first commit|esqueleto|primer commit|bootstrap|boilerplate)\b")


def _historial(repo: Repo) -> List[Hecho]:
    salida: List[Hecho] = []
    if not repo.commits:
        return salida
    for c in repo.commits:
        if re.match(r"(?i)(fix|bug|arregl|correg|hotfix)", c.asunto) and len(c.asunto) > 10:
            salida.append(Hecho("commit-arreglo", c.sha[:7], 0, {"commit": _corta(c.asunto, 80), "sha": c.sha[:7]}))
    # El primer commit (el último de la lista: git log va del más nuevo al más antiguo) suele ser el esqueleto del proyecto: no cuenta.
    posteriores = [c for c in repo.commits[:-1] if not ESQUELETO.search(c.asunto)]
    if not posteriores:
        return salida
    grande = max(posteriores, key=lambda c: c.lineas_nuevas + c.lineas_borradas)
    total = grande.lineas_nuevas + grande.lineas_borradas
    if total >= int(cfg()["commit_grande_lineas"]):
        salida.append(Hecho("commit-grande", grande.sha[:7], 0, {"commit": _corta(grande.asunto, 80), "sha": grande.sha[:7], "lineas": total}))
    return salida


# ---------------------------------------------------------------------------
def hechos_del_repo(repo: Repo) -> List[Hecho]:
    """Todo lo que se encuentra en el código, los tests, las dependencias y el historial (se calcula una vez por repo)."""
    guardados = repo._cache.get("__hechos__")
    if guardados is None:
        guardados = repo._cache["__hechos__"] = _hechos(repo)   # type: ignore[assignment]
    return list(guardados)  # type: ignore[arg-type]


def revision(repo: Repo) -> List[Dict[str, Any]]:
    """Lo que un revisor de código te marcaría, de lo más grave a lo menos, con el archivo, la línea y cómo arreglarlo.
    No puntúa: es la parte concreta que acompaña a la nota del repo."""
    c = cfg()
    plantillas: Dict[str, Any] = c["revision"]
    orden = {"alta": 0, "media": 1, "baja": 2}
    vistos: Dict[str, int] = {}
    salida: List[Dict[str, Any]] = []
    for h in sorted((h for h in hechos_del_repo(repo) if h.tipo in plantillas), key=lambda h: (orden[plantillas[h.tipo]["gravedad"]], -h.valores.get("lineas", 0), h.archivo, h.linea)):
        vistos[h.tipo] = vistos.get(h.tipo, 0) + 1
        if vistos[h.tipo] > 2:     # dos ejemplos de cada cosa bastan; el resto se cuenta
            continue
        p = plantillas[h.tipo]
        detalle = h.valores.get("codigo") or h.valores.get("texto") or h.valores.get("url") or ""
        if h.tipo == "funcion-larga":
            detalle = f"{h.valores['funcion']}: {h.valores['lineas']} líneas"
        elif h.tipo == "sin-validacion":
            detalle = f"{h.valores['metodo']} {h.valores['ruta']}"
        como = p["como"].replace("{validacion}", valor_de_stack("validacion", repo.stacks))
        salida.append({"tipo": h.tipo, "titulo": p["titulo"], "gravedad": p["gravedad"], "donde": h.donde, "detalle": detalle, "como": como})
    for s in salida:
        s["veces"] = vistos[s["tipo"]]
    return salida[: int(c["max_revision"])]


TIPOS_ESTATICOS = {"funcion-compleja", "test-sin-asercion", "bloque-duplicado", "capa-saltada", "codigo-comentado"}


def _estaticos(repo: Repo) -> List[Hecho]:
    """Lo que encuentra el análisis estático de modulos/codigo (funciones complejas, tests sin aserción, duplicado, capas saltadas…)."""
    if not datos.inteligencia()["sombra"]["codigo"]:
        return []
    from ..codigo.resumen import hechos as del_analisis  # aquí y no arriba: ese módulo importa este
    try:
        return del_analisis(repo)
    except Exception:    # un extra: si falla, las demás preguntas salen igual
        return []


def _con_cuerpo(endpoint: Hecho, texto: str) -> bool:
    """¿El endpoint recibe un cuerpo? Se mira su firma y las líneas siguientes (un `PUT …/cancelar` con solo `@PathVariable` no lo tiene)."""
    lineas = texto.splitlines()[max(0, endpoint.linea - 1):endpoint.linea + 11]
    resto = "\n".join(lineas[1:])
    corte = min((m.start() for rx, _ in ENDPOINTS for m in [rx.search(resto)] if m), default=len(resto))      # hasta el siguiente endpoint
    return bool(CUERPO.search(lineas[0] + "\n" + resto[:corte])) if lineas else False


def _hechos(repo: Repo) -> List[Hecho]:
    hechos: List[Hecho] = []
    produccion = [f for f in _fuentes(repo) if not ES_TEST.search(f)]
    textos = {f: repo.leer(f, MAX_BYTES) for f in produccion}
    for f, texto in textos.items():
        if texto:
            hechos += _en_el_codigo(repo, f, texto)
    todo_el_codigo = "\n".join(textos.values())
    endpoints = [h for h in hechos if h.tipo == "endpoint"]
    escrituras = [h for h in endpoints if h.valores["metodo"] in ("POST", "PUT", "PATCH") and _con_cuerpo(h, textos.get(h.archivo, ""))]
    if escrituras and VALIDACION.search(todo_el_codigo):
        e = escrituras[0]
        hechos.append(Hecho("validacion", e.archivo, e.linea, dict(e.valores)))
    elif escrituras and not VALIDACION_FLOJA.search(todo_el_codigo):
        e = escrituras[0]
        hechos.append(Hecho("sin-validacion", e.archivo, e.linea, dict(e.valores)))
    if CONTRASENA.search(todo_el_codigo) and USUARIO.search(todo_el_codigo) and endpoints:
        hechos.append(Hecho("contrasenas-con-hash" if HASH.search(todo_el_codigo) else "contrasenas-sin-hash", next(iter(textos), ""), 0, {}))
    if JWT.search(todo_el_codigo) or any(JWT.search(repo.leer(f, 100_000)) for f in repo.archivos if f.endswith(("package.json", "pom.xml", "requirements.txt"))):
        hechos.append(Hecho("jwt", next((f for f, t in textos.items() if JWT.search(t)), "dependencias"), 0, {}))
    return hechos + _tests(repo, produccion) + dependencias(repo) + _historial(repo) + _estaticos(repo)


def preguntas(repo: Repo, proyecto: str, rng: Any, crear: Any, rellenar: Any, max_por_tipo: Optional[Dict[str, int]] = None) -> List[Dict[str, Any]]:
    """Las preguntas sobre el código concreto. `rng` elige qué ejemplo de cada tipo se pregunta (para que cada tanda sea distinta)."""
    c = cfg()
    plantillas: Dict[str, Any] = c["hechos"]
    por_tipo: Dict[str, List[Hecho]] = {}
    for h in hechos_del_repo(repo):
        por_tipo.setdefault(h.tipo, []).append(h)
    salida: List[Dict[str, Any]] = []
    # Los tipos del análisis estático eligen con una copia del generador: así no cambian las preguntas de siempre ni su orden.
    aparte = random.Random()
    aparte.setstate(rng.getstate())
    for tipo, lista in por_tipo.items():
        if tipo in TIPOS_ESTATICOS:
            rng_de_tipo = aparte
        else:
            rng_de_tipo = rng
        if tipo == "libreria":
            elegidos = rng.sample(lista, min(len(lista), int(c["max_librerias"])))
            for h in elegidos:
                lib = c["librerias"][h.valores["clave"]]
                valores = {"proyecto": proyecto, "libreria": h.valores["libreria"], "archivo": h.archivo}
                salida.append(crear(rellenar(lib["texto"], valores), lib["por_que"], rellenar(lib["como"], valores), "codigo",
                                    [f"{h.archivo} declara {h.valores['libreria']}"], lib.get("probabilidad", 6), repregunta=rellenar(lib.get("repregunta", ""), valores),
                                    nivel=lib.get("nivel", "medio"), hecho=tipo))
            continue
        p = plantillas.get(tipo)
        if not p:
            continue
        if tipo == "funcion-larga":
            lista = sorted(lista, key=lambda h: -h.valores["lineas"])[:3]
        n = (max_por_tipo or {}).get(tipo, int(p.get("max", 1)))
        for h in rng_de_tipo.sample(lista, min(n, len(lista))):
            valores = {"proyecto": proyecto, "archivo": h.archivo, "linea": h.linea, "donde": h.donde,
                       "validacion": valor_de_stack("validacion", repo.stacks), **h.valores}
            validas = [v for v in p.get("variantes", []) if h.valores.get("metodo") in v.get("metodos", [h.valores.get("metodo")])]
            variante = rng_de_tipo.choice(validas) if validas else p
            texto = rellenar(variante["texto"], valores)
            evidencia = [f"{h.donde}" + (f": {h.valores['codigo']}" if h.valores.get("codigo") else "")]
            salida.append(crear(texto, rellenar(p["por_que"], valores), rellenar(p["como"], valores), "codigo", evidencia, int(p["probabilidad"]),
                                repregunta=rellenar(variante.get("repregunta", p.get("repregunta", "")), valores), nivel=p.get("nivel", "medio"),
                                hecho=tipo, archivo=h.archivo))
    return salida


def resumen_de_hechos(repo: Repo) -> Dict[str, int]:
    cuenta: Dict[str, int] = {}
    for h in hechos_del_repo(repo):
        cuenta[h.tipo] = cuenta.get(h.tipo, 0) + 1
    return cuenta


