"""Calidad del código: tests, linter, tipado, lockfile y versiones con soporte."""

from __future__ import annotations

import re
from typing import List, Optional

from ...nucleo.textos import plural
from .ci import archivos_ci
from .comprobacion import Resultado, comprobacion
from .repo import Repo

PATRONES_TEST = [
    r"(^|/)test_[^/]+\.py$", r"_test\.py$", r"\.(test|spec)\.(t|j)sx?$", r"\.(test|spec)\.m?js$",
    r"(^|/)src/(?:test|androidTest)/.+\.(java|kt)$", r"_test\.go$", r"(^|/)tests?/.+\.(py|js|ts|rb|php|rs)$",
    r"(^|/)__tests__/", r"Tests?\.cs$", r"_spec\.rb$", r"(^|/)cypress/.+\.(cy|spec)\.", r"(^|/)e2e/",
    r"_test\.dart$", r"(^|/)test/.+\.dart$",                                  # Dart y Flutter
    r"Tests?\.swift$", r"(^|/)[^/]*Tests?/.+\.swift$",                         # XCTest: `RecetaTests.swift` o la carpeta `RecetasTests/`
    r"\.tftest\.(hcl|json)$",                                                  # `terraform test`
]
# Ayudas que viven en la carpeta de tests pero no son tests: la base de Laravel y los dobles (fakes, mocks, stubs) sin ningún caso.
APOYO_DE_TEST = re.compile(r"(^|/)(?:TestCase|CreatesApplication)\.php$|(^|/)(?:Fake|Mock|Stub)\w*\.(?:kt|java|cs|swift|dart|py|js|ts)$")
CASO_DE_TEST = re.compile(r"(^\s*(async\s+)?def test_|@Test\b|@ParameterizedTest\b|\b(it|test)\(\s*['\"`]|^func Test\w*\(|#\[test\]|\[(Fact|Test)\]|\[(TestCase|InlineData)\(|function\s+test[_A-Z]\w*\s*\(|^\s*func test[A-Z_]\w*\s*\(|\btestWidgets\(\s*['\"]|^\s*run\s+\"[^\"\n]+\"\s*\{)",
                       re.M)
# Tests que crean Angular CLI, Spring Initializr, NestJS, CRA o Vue sin que escribas nada.
TEST_DE_PLANTILLA = re.compile(
    r"(\b(it|test)\(\s*['\"`](should create( the app)?|should have (the )?['\"]?[\w-]+['\"]? title|should render title|"
    r"renders learn react link|should be defined|should return \"Hello World!\"|renders properly)['\"`]|void contextLoads\(\))"
)

# Tests con tabla literal: cada fila es un caso aunque el nombre del test salga una sola vez.
TABLA_EACH = re.compile(r"\b(?:it|test)\.each\(\s*[\[]")
TABLA_PARAMETRIZE = re.compile(r"\.parametrize\(.{0,200}?,\s*([\[(])", re.S)
TABLA_CSV = re.compile(r"@CsvSource\(\s*(?:value\s*=\s*)?\{")
TABLA_PROVIDER = re.compile(r"@dataProvider\s+(\w+)")
MAX_TABLA = 5_000


def _filas(texto: str, inicio: int) -> int:
    """Elementos de primer nivel de la lista literal que abre en `inicio` (texto[inicio] es «[», «(» o «{»). 0 si no cierra."""
    cierres = {"[": "]", "(": ")", "{": "}"}
    profundidad, filas, hay = 0, 0, False
    comilla = ""
    for i in range(inicio, min(len(texto), inicio + MAX_TABLA)):
        c = texto[i]
        if comilla:
            if c == "\\":
                continue
            if c == comilla and texto[i - 1] != "\\":
                comilla = ""
            continue
        if c in ("'", '"', "`"):
            comilla, hay = c, True
        elif c in cierres:
            profundidad += 1
        elif c in "])}":
            profundidad -= 1
            if profundidad == 0:
                return filas + (1 if hay else 0)
        elif c == "," and profundidad == 1:
            filas += 1
            hay = False
        elif not c.isspace() and profundidad >= 1 and c not in cierres:
            hay = True
    return 0


def hay_tabla_sin_contar(texto: str) -> bool:
    """¿Hay `test.each(variable)` o `parametrize` sobre algo que no es una lista escrita ahí mismo?"""
    literales = sum(1 for m in TABLA_EACH.finditer(texto)) + sum(1 for m in TABLA_PARAMETRIZE.finditer(texto))
    return len(re.findall(r"(?:it|test)" + chr(92) + ".each" + chr(92) + "(|" + chr(92) + ".parametrize" + chr(92) + "(", texto)) > literales


def casos_en(texto: str) -> int:
    """Casos de test de un archivo: cada test cuenta uno y las tablas literales (`test.each`, `parametrize`, `@CsvSource`) cuentan una por fila."""
    total = len(CASO_DE_TEST.findall(texto))
    for m in TABLA_EACH.finditer(texto):
        total += _filas(texto, m.end() - 1)                     # el propio each no se contaba como test
    for m in TABLA_PARAMETRIZE.finditer(texto):
        total += max(0, _filas(texto, m.end() - 1) - 1)         # el def test_ ya contaba uno
    for m in TABLA_PROVIDER.finditer(texto):        # PHPUnit: las filas del método que devuelve los datos
        sitio = re.search(r"function" + chr(92) + r"s+" + re.escape(m.group(1)) + chr(92) + r"s*" + chr(92) + "(", texto)
        lista = re.compile(r"return" + chr(92) + r"s*" + chr(92) + r"[").search(texto, sitio.end()) if sitio else None
        if lista:
            total += max(0, _filas(texto, lista.end() - 1) - 1)
    for m in TABLA_CSV.finditer(texto):
        total += max(0, _filas(texto, m.end() - 1) - 1)         # el @ParameterizedTest ya contaba uno
    return total


def es_ruta_de_test(path: str) -> bool:
    return any(re.search(p, path, re.I) for p in PATRONES_TEST)


def es_test_o_fixture(path: str) -> bool:
    return es_ruta_de_test(path) or bool(re.search(r"(^|/)(fixtures?|testdata|__mocks__)/", path, re.I))


def _rust_con_tests_en_linea(r: Repo) -> List[str]:
    """En Rust los tests unitarios van dentro del propio archivo de `src/` (`#[cfg(test)] mod tests`), no en una carpeta aparte."""
    return [f for f in r.archivos if f.endswith(".rs") and not es_ruta_de_test(f) and "#[test]" in r.leer(f, 300_000)]


@comprobacion("repo.tests")
def _(r: Repo) -> Resultado:
    found = sorted({f for f in r.archivos if es_ruta_de_test(f)} | set(_rust_con_tests_en_linea(r)))
    # Un solo archivo puede tener 40 tests: cuenta también los casos.
    cases = 0
    varios = False        # hay tests con tabla de casos que no es literal (no se pueden contar)
    scaffold: List[str] = []
    real: List[str] = []
    for f in found[:200]:
        text = r.leer(f, 300_000)
        c, s = casos_en(text), len(TEST_DE_PLANTILLA.findall(text))
        if not c and APOYO_DE_TEST.search(f):
            continue
        varios = varios or hay_tabla_sin_contar(text)
        if c and s >= c:
            scaffold.append(f)  # solo tiene los tests que generó la plantilla
        else:
            real.append(f)
            cases += max(0, c - s)
    real += found[200:]
    n = len(real)
    resumen = f"{plural(n, 'archivo', 'archivos')} de test, {plural(cases, 'caso', 'casos')}."
    if varios:
        resumen = resumen[:-1] + ", algunos con varios casos que no puedo contar."
    if scaffold:
        resumen += f" No cuento {plural(len(scaffold), 'archivo', 'archivos')} con solo los tests de plantilla («should create», contextLoads…)."
    if not n and scaffold:
        return Resultado(0.1, "Solo hay los tests que generó la plantilla: comprueban que el proyecto arranca, no tu lógica.", scaffold[:5])
    found = real + scaffold
    if n >= 5 or cases >= 15:
        return Resultado(1, resumen, found[:5])
    if n >= 2 or cases >= 6:
        return Resultado(0.6, f"Pocos tests: {resumen}", found)
    if n == 1:
        return Resultado(0.3, f"Casi sin tests: {resumen}", found)
    return Resultado(0, "No encuentro tests.")


@comprobacion("repo.tests-comando")
def _(r: Repo) -> Resultado:
    t = ""
    for d, pj in r.package_jsons.items():
        scripts = pj.get("scripts", {})
        cmd = scripts.get("test", "") if isinstance(scripts, dict) else ""
        if cmd and "no test specified" not in cmd:
            return Resultado(1, f"npm test{' en ' + d.rstrip('/') if d else ''} → {cmd}")
        t = t or cmd
    py = "\n".join(r.leer(d + "pyproject.toml") for d in r.carpetas_proyecto)
    if r.existe("pytest.ini") or r.existe("conftest.py") or "[tool.pytest" in py or r.existe("tox.ini") or r.buscar(r"(^|/)conftest\.py$"):
        return Resultado(1, "pytest configurado.")
    if any(s in r.stacks for s in ("java", "kotlin", "go", "rust", "dotnet")):
        return Resultado(1, "El sistema de build del stack trae comando de tests.")
    if "python" in r.stacks and any(re.search(r"^\s*(import\s+[\w, ]*\bunittest\b|from\s+unittest\b)", r.leer(f), re.M) for f in r.buscar(r"(^|/)tests?/test_[^/]+\.py$")[:10]):
        return Resultado(1, "Tests con unittest: python -m unittest.")
    mk = r.leer("Makefile")
    if re.search(r"^test:", mk, re.M):
        return Resultado(1, "make test")
    if t:
        return Resultado(0, "El script \"test\" es el que viene por defecto y no ejecuta nada.")
    if not r.stacks:
        return Resultado(None, "Este tipo de proyecto no tiene un comando de tests que pueda reconocer." if r.clase or r.ecosistema else "Stack no detectado.")
    return Resultado(0, "No hay un comando de tests configurado.")


@comprobacion("repo.linter")
def _(r: Repo) -> Resultado:
    py = r.leer("pyproject.toml")
    signals = []
    if r.buscar(r"(^|/)(\.eslintrc(\.\w+)?|eslint\.config\.\w+|biome\.jsonc?|\.prettierrc(\.\w+)?|prettier\.config\.\w+)$"):
        signals.append("JS/TS")
    if isinstance(r.package_json, dict) and ("eslintConfig" in r.package_json or "prettier" in r.package_json):
        signals.append("JS/TS")
    if re.search(r"\[tool\.(ruff|black|isort|flake8|pylint)", py) or r.buscar(r"(^|/)(\.flake8|ruff\.toml|\.ruff\.toml|\.pylintrc|setup\.cfg)$"):
        signals.append("Python")
    if r.buscar(r"(checkstyle|spotless|ktlint|detekt|\.golangci\.ya?ml|rustfmt\.toml|clippy\.toml|\.rubocop\.yml|phpcs\.xml|\.php-cs-fixer|\.swiftlint\.ya?ml|analysis_options\.ya?ml)"):
        signals.append("otros")
    if r.existe(".pre-commit-config.yaml"):
        signals.append("pre-commit")
    if r.buscar(r"(^|/)pint\.json$") or re.search(r"laravel/pint|friendsofphp/php-cs-fixer|squizlabs/php_codesniffer", "\n".join(r.leer(d + "composer.json") for d in r.carpetas_proyecto)):
        signals.append("PHP")
    if any(re.search(r"dotnet\s+format", r.leer(f)) for f in archivos_ci(r)):
        signals.append(".NET")
    # Plugins declarados en el build o en las dependencias, sin archivo de configuración propio.
    build = "\n".join(r.leer(d + f) for d in r.carpetas_proyecto for f in ("pom.xml", "build.gradle", "build.gradle.kts"))
    if re.search(r"(spotless|checkstyle|ktlint|detekt|\bpmd\b|spotbugs|errorprone|palantir-java-format)", build, re.I):
        signals.append("Java/Kotlin")
    for pj in r.package_jsons.values():
        deps = {**(pj.get("dependencies") or {}), **(pj.get("devDependencies") or {})} if isinstance(pj, dict) else {}
        if any(k in deps for k in ("eslint", "@biomejs/biome", "prettier", "oxlint", "standard", "xo", "@angular-eslint/builder")):
            signals.append("JS/TS")
    if signals:
        return Resultado(1, "Configuración de linter/formateador: " + ", ".join(sorted(set(signals))) + ".")
    if re.search(r"sonarqube|org\.sonarsource|sonar-maven-plugin", build, re.I) or r.existe("sonar-project.properties"):
        return Resultado(0.6, "Análisis estático con SonarQube, pero sin linter ni formateador que se ejecute en local.")
    if r.existe(".editorconfig"):
        return Resultado(0.3, "Solo hay .editorconfig.")
    if "go" in r.stacks or "rust" in r.stacks:
        return Resultado(0.6, "El stack trae formateador oficial; añade también un linter configurado.")
    return Resultado(0, "No hay linter ni formateador configurado.")


@comprobacion("repo.tipado")
def _(r: Repo) -> Resultado:
    if "typescript" in r.stacks:
        # tsconfig.json, o el base que extiende (tsconfig.base.json, tsconfig.app.json…), en la raíz o en cada subproyecto.
        configs = [f for f in r.buscar(r"(^|/)tsconfig(\.[\w-]+)?\.json$") if any(f == d + f.split("/")[-1] for d in r.carpetas_proyecto)]
        if any(re.search(r"\"strict\"\s*:\s*true", r.leer(f)) for f in configs):
            return Resultado(1, "TypeScript con strict activado.")
        return Resultado(0.4, "TypeScript sin \"strict\": true.")
    if "javascript" in r.stacks and "php" in r.stacks and "typescript" not in r.stacks:
        return Resultado(None, "El JavaScript es el de las plantillas del backend (Laravel y similares): no es un proyecto de JavaScript.")
    if "javascript" in r.stacks and "python" not in r.stacks:
        return Resultado(0, "JavaScript sin tipos. Considera TypeScript o JSDoc con checkJs.")
    if "python" in r.stacks:
        py = r.leer("pyproject.toml")
        if re.search(r"\[tool\.(mypy|pyright)", py) or r.existe("mypy.ini") or r.existe("pyrightconfig.json") or r.buscar(r"py\.typed$"):
            return Resultado(1, "Comprobación de tipos configurada.")
        pyfiles = r.buscar(r"\.py$")[:40]
        hinted = sum(1 for f in pyfiles if re.search(r"def \w+\([^)]*:\s*\w+|\)\s*->\s*\w+", r.leer(f)))
        if pyfiles and hinted / len(pyfiles) >= 0.5:
            return Resultado(0.6, "Usa type hints, pero sin mypy/pyright que los compruebe.")
        return Resultado(0.1, "Apenas hay type hints.")
    return Resultado(None, "El stack ya es tipado o no aplica.")


@comprobacion("repo.lockfile")
def _(r: Repo) -> Resultado:
    locks = r.buscar(r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|poetry\.lock|uv\.lock|Pipfile\.lock|"
                   r"Cargo\.lock|go\.sum|composer\.lock|Gemfile\.lock|gradle\.lockfile)$")
    if locks:
        return Resultado(1, "Lockfile: " + locks[0])
    py = r.leer("pyproject.toml")
    no_py_deps = "python" in r.stacks and not r.existe("requirements.txt") and not r.existe("Pipfile") and (
        re.search(r"^dependencies\s*=\s*\[\s*\]", py, re.M) or ("dependencies" not in py and "[tool.poetry" not in py))
    js_deps = isinstance(r.package_json, dict) and (r.package_json.get("dependencies") or r.package_json.get("devDependencies"))
    if no_py_deps and not js_deps and not any(s in r.stacks for s in ("javascript", "typescript", "go", "rust", "php", "ruby")):
        return Resultado(None, "El proyecto no tiene dependencias externas.")
    # Un proyecto de Go o de JavaScript que no declara ninguna dependencia no tiene nada que fijar.
    go_sin_deps = "go" in r.stacks and r.existe("go.mod") and not re.search(r"^\s*require\b", r.leer("go.mod"), re.M)
    js_sin_deps = bool(r.package_jsons) and not any(
        pj.get("dependencies") or pj.get("devDependencies") for pj in r.package_jsons.values() if isinstance(pj, dict))
    otros = [s for s in r.stacks if s not in ("go", "javascript", "typescript")]
    if (go_sin_deps or js_sin_deps) and not otros and (go_sin_deps or not r.existe("go.mod")):
        return Resultado(None, "El proyecto no tiene dependencias externas.")
    if "python" in r.stacks and r.existe("requirements.txt"):
        req = [ln for ln in r.leer("requirements.txt").splitlines() if ln.strip() and not ln.startswith("#")]
        pinned = [ln for ln in req if "==" in ln]
        if req and len(pinned) / len(req) >= 0.8:
            return Resultado(1, "requirements.txt con versiones fijadas.")
        return Resultado(0.4, "requirements.txt sin versiones fijadas.")
    if any(s in r.stacks for s in ("java", "kotlin", "dotnet")):
        return Resultado(None, "El stack gestiona versiones en el propio build.")
    if not r.stacks:
        return Resultado(None, "Este tipo de proyecto gestiona sus dependencias de otra forma." if r.clase or r.ecosistema else "Stack no detectado.")
    return Resultado(0, "No hay lockfile.")


# Versión mínima con soporte oficial (revisado: septiembre de 2026). Actualízalo al revisar los calendarios:
# endoflife.date/{java,nodejs,python,angular,spring-boot,django}.
VERSION_MINIMA = {
    "Java": "17",          # Spring Boot 3+ exige 17; 8 y 11 solo tienen soporte de pago
    "Node.js": "22",       # Node 20 salió de soporte en abril de 2026
    "Python": "3.10",      # 3.9 salió de soporte en octubre de 2025
    "Spring Boot": "3.5",  # 2.x y 3.0-3.4 sin soporte open source
    "Angular": "20",       # cada versión mayor tiene 18 meses de soporte
    "React": "18",
    "Vue": "3",            # Vue 2 salió de soporte en diciembre de 2023
    "Django": "5.2",       # 4.2 LTS terminó en abril de 2026
}


def _num(s: str) -> Optional[tuple]:
    """'3.10' → (3, 10); '^19.2.0' → (19, 2); '1.8' → (8, 0)."""
    m = re.search(r"(\d+)(?:\.(\d+))?", s or "")
    if not m:
        return None
    major, minor = int(m.group(1)), int(m.group(2) or 0)
    return (minor, 0) if major == 1 and 5 <= minor <= 8 else (major, minor)


def _min_tuple(v: str) -> tuple:
    major, _, minor = v.partition(".")
    return int(major), int(minor or 0)


def _versiones_detectadas(r: Repo) -> dict:
    """Versión detectada por tecnología (la mayor si aparece varias veces, p. ej. en una matriz de CI)."""
    seen: dict = {}

    def add(tech, raw):
        v = _num(raw)
        if v and (tech not in seen or v > seen[tech][0]):
            seen[tech] = (v, raw.strip())

    for d in r.carpetas_proyecto:
        pom = r.leer(d + "pom.xml")
        gradle = r.leer(d + "build.gradle") + r.leer(d + "build.gradle.kts")
        for m in re.finditer(r"<(java\.version|maven\.compiler\.(release|source))>\s*([\d.]+)", pom):
            add("Java", m.group(3))
        for m in re.finditer(r"(sourceCompatibility\s*=\s*['\"]?(JavaVersion\.VERSION_)?([\d._]+)|JavaLanguageVersion\.of\((\d+)\))", gradle):
            add("Java", (m.group(3) or m.group(4)).replace("_", "."))
        m = re.search(r"<artifactId>spring-boot-starter-parent</artifactId>\s*<version>([\d.]+)", pom)
        if m:
            add("Spring Boot", m.group(1))
        m = re.search(r"org\.springframework\.boot['\"]?\)?\s*version\s*['\"]([\d.]+)", gradle)
        if m:
            add("Spring Boot", m.group(1))
        pj = r.package_jsons.get(d, {})
        deps = {**(pj.get("dependencies") or {}), **(pj.get("devDependencies") or {})} if isinstance(pj, dict) else {}
        for pkg, tech in (("@angular/core", "Angular"), ("react", "React"), ("vue", "Vue")):
            if isinstance(deps.get(pkg), str) and re.search(r"\d", deps[pkg]):
                add(tech, deps[pkg])
        for f in (d + ".nvmrc", d + ".node-version"):
            if r.leer(f).strip():
                add("Node.js", r.leer(f).strip())
        for f in (d + ".python-version", d + "runtime.txt"):
            if re.search(r"\d", r.leer(f)):
                add("Python", r.leer(f).strip())
        reqs = r.leer(d + "requirements.txt") + r.leer(d + "pyproject.toml")
        m = re.search(r"^\s*[\"']?django\s*(==|~=)\s*([\d.]+)", reqs, re.M | re.I)
        if m:
            add("Django", m.group(2))
    for f in r.buscar(r"(^|/)Dockerfile[^/]*$"):
        for m in re.finditer(r"^FROM\s+(\S+)", r.leer(f), re.M | re.I):
            img = m.group(1).lower()
            tag = img.partition(":")[2]
            if re.match(r"(docker\.io/)?(library/)?node:", img):
                add("Node.js", tag)
            elif re.match(r"(docker\.io/)?(library/)?python:", img):
                add("Python", tag)
            elif re.search(r"(eclipse-temurin|openjdk|amazoncorretto|maven:[^:]*jdk|gradle:[^:]*jdk)", img):
                jdk = re.search(r"(?:jdk-?|temurin-?|corretto-?)(\d+)", tag) or re.match(r"(\d+)", tag)
                if jdk:
                    add("Java", jdk.group(1))
    ci = "\n".join(re.sub(r"(^|\s)#.*$", "", r.leer(f), flags=re.M) for f in archivos_ci(r))
    for key, tech in (("node-version", "Node.js"), ("python-version", "Python"), ("java-version", "Java")):
        for m in re.finditer(key + r"\s*:\s*(\[[^\]]*\]|[\"']?[\d.]+x?[\"']?)", ci):
            for v in re.findall(r"[\d.]+", m.group(1)):
                add(tech, v)
    return seen


@comprobacion("repo.versiones")
def _(r: Repo) -> Resultado:
    seen = _versiones_detectadas(r)
    if not seen:
        return Resultado(None, "No encuentro versiones declaradas de runtime o framework.")
    old = [f"{tech} {raw} (con soporte: {VERSION_MINIMA[tech]} o superior)"
           for tech, (v, raw) in sorted(seen.items()) if v < _min_tuple(VERSION_MINIMA[tech])]
    ok = ", ".join(f"{tech} {raw}" for tech, (v, raw) in sorted(seen.items()))
    if not old:
        return Resultado(1, f"Versiones con soporte: {ok}.")
    return Resultado(max(0.0, 1 - 0.5 * len(old)), f"{plural(len(old), 'versión', 'versiones')} sin soporte oficial.", old)
