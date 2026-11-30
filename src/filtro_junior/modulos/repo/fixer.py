"""--arreglar: crea los archivos que faltan a partir de plantillas. Nunca sobrescribe nada que ya exista."""

from __future__ import annotations

import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import List, Tuple

from ...nucleo.textos import plural
from .documentacion import variables_de_entorno
from .repo import Repo
from .seguridad import ARCHIVOS_SECRETOS

Cambio = Tuple[str, str]  # (ruta relativa, qué se ha hecho)

GITIGNORE_POR_STACK = {
    "javascript": ["node_modules/", "dist/", "coverage/"],
    "typescript": ["node_modules/", "dist/", "coverage/"],
    "python": ["__pycache__/", "*.pyc", ".venv/", "venv/", ".pytest_cache/", "dist/", "*.egg-info/"],
    "java": ["target/", "build/", ".gradle/"],
    "kotlin": ["target/", "build/", ".gradle/"],
    "go": ["bin/"],
    "rust": ["target/"],
    "php": ["vendor/"],
    "ruby": ["vendor/bundle/"],
    "dotnet": ["bin/", "obj/"],
}
IGNORAR_SIEMPRE = [".env", ".env.*", "!.env.example", ".DS_Store", ".idea/", ".vscode/", "*.log", "filtro-repo.html"]

ECOSISTEMAS_DEPENDABOT = {
    "package.json": "npm", "requirements.txt": "pip", "pyproject.toml": "pip", "Pipfile": "pip", "pom.xml": "maven",
    "build.gradle": "gradle", "build.gradle.kts": "gradle", "go.mod": "gomod", "Cargo.toml": "cargo",
    "composer.json": "composer", "Gemfile": "bundler",
}

LICENCIA_MIT = """MIT License

Copyright (c) {year} {author}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

PLANTILLA_ADR = """# ADR-0000: Plantilla (cópiala como 0001-<decision>.md y rellénala)

- Estado: propuesta | aceptada | sustituida por ADR-XXXX
- Fecha: AAAA-MM-DD

## Contexto

Qué problema había y qué restricciones pesaban (plazo, equipo, coste, rendimiento…).

## Decisión

Qué se decidió, en una o dos frases.

## Alternativas consideradas

- Opción A: por qué no.
- Opción B: por qué no.

## Consecuencias

Qué ganas, qué pierdes y qué tendrás que vigilar a partir de ahora.
"""


def _escribir(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


JAVA_DEL_PROYECTO = re.compile(r"jvmTarget\s*=\s*['\"]?(?:JvmTarget\.JVM_)?([\d_.]+)|jvmToolchain\(\s*(\d+)|JavaVersion\.VERSION_([\d_]+)|"
                               r"(?:sourceCompatibility|targetCompatibility)\s*=\s*['\"]?([\d._]+)|"
                               r"<(?:java\.version|maven\.compiler\.(?:source|release|target))>\s*([\d._]+)")
ENV_CLAVE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", re.M)


def _java_del_proyecto(r: Repo, d: str) -> str:
    """El Java que pide el proyecto (jvmTarget, toolchain, sourceCompatibility, java.version); 21 si no lo dice."""
    for f in r.archivos:
        if f.startswith(d) and f.endswith(("build.gradle", "build.gradle.kts", "pom.xml")):
            m = JAVA_DEL_PROYECTO.search(r.leer(f, 200_000))
            if m:
                version = next(g for g in m.groups() if g).strip("._").replace("_", ".")
                return re.sub(r"^1\.(\d+)$", r"\1", version)
    return "21"


def _ci_job(stack: str, d: str, java: str = "21") -> List[str]:
    wd = ["    defaults:", "      run:", f"        working-directory: {d.rstrip('/')}"] if d else []
    name = re.sub(r"[^a-z0-9]+", "-", (d or stack).lower()).strip("-") or stack
    head = [f"  {name}:", "    runs-on: ubuntu-latest", *wd, "    steps:", "      - uses: actions/checkout@v5"]
    if stack in ("javascript", "typescript"):
        return head + ["      - uses: actions/setup-node@v5", "        with:", "          node-version: 22",
                       "      - run: npm ci",
                       "      - run: npm run lint --if-present", "      - run: npm test"]
    if stack == "python":
        return head + ["      - uses: actions/setup-python@v5", "        with:", "          python-version: \"3.12\"",
                       "      - run: pip install -e . pytest ruff",
                       "      - run: ruff check .", "      - run: pytest"]
    if stack in ("java", "kotlin"):
        return head + ["      - uses: actions/setup-java@v5", "        with:", "          distribution: temurin", f"          java-version: {java}"]
    if stack == "go":
        return head + ["      - uses: actions/setup-go@v5", "        with:", "          go-version: stable",
                       "      - run: go vet ./...", "      - run: go test ./..."]
    if stack == "rust":
        return head + ["      - run: cargo clippy -- -D warnings", "      - run: cargo test"]
    return []


def _ci(r: Repo) -> str:
    jobs: List[str] = []
    gradle_hecho = False
    for d in r.carpetas_proyecto:
        has = lambda name: (d + name) in r._conjunto or (r.raiz / d / name).exists()  # noqa: E731
        if has("package.json"):
            job = _ci_job("typescript", d)
            if not has("package-lock.json"):
                job = [ln.replace("npm ci", "npm install") for ln in job]
            jobs += job
        elif has("pyproject.toml") or has("requirements.txt"):
            job = _ci_job("python", d)
            if has("requirements.txt"):
                job = [ln.replace("pip install -e . pytest ruff", "pip install -r requirements.txt pytest ruff") for ln in job]
            jobs += job
        elif has("pom.xml"):
            wrapper = has("mvnw")
            jobs += _ci_job("java", d, _java_del_proyecto(r, d)) + [f"      - run: {'./mvnw' if wrapper else 'mvn'} -B verify"]
        elif not gradle_hecho and (has("build.gradle") or has("build.gradle.kts") or has("settings.gradle") or has("settings.gradle.kts")):
            gradle_hecho = True      # un proyecto Gradle (aunque tenga módulos) es un solo job, el de la carpeta más alta
            wrapper = has("gradlew")
            jobs += _ci_job("java", d, _java_del_proyecto(r, d)) + [f"      - run: {'./gradlew' if wrapper else 'gradle'} build"]
        elif has("go.mod"):
            jobs += _ci_job("go", d)
        elif has("Cargo.toml"):
            jobs += _ci_job("rust", d)
        if jobs and jobs[-1] != "":
            jobs.append("")
    if not jobs:
        return ""
    return "\n".join(["name: ci", "on: [push, pull_request]", "jobs:", *jobs]).rstrip() + "\n"


def _dependabot(r: Repo, with_actions: bool) -> str:
    entries = []
    for d in r.carpetas_proyecto:
        seen = set()
        for manifest, eco in ECOSISTEMAS_DEPENDABOT.items():
            if (d + manifest) in r._conjunto and eco not in seen:
                seen.add(eco)
                entries.append((eco, "/" + d.rstrip("/")))
    if with_actions:
        entries.append(("github-actions", "/"))
    if not entries:
        return ""
    lines = ["version: 2", "updates:"]
    for eco, directory in entries:
        lines += [f"  - package-ecosystem: {eco}", f"    directory: \"{directory}\"", "    schedule:", "      interval: weekly"]
    return "\n".join(lines) + "\n"


def _author(r: Repo, nombre: str = "") -> str:
    """El titular de la licencia: tu nombre de candidatura.json o, si no, quien más ha hecho commits en este repo (no el `user.name` de la máquina)."""
    if nombre.strip():
        return nombre.strip()
    autores = Counter(a.strip() for a in (r.git("log", "--format=%an") or "").splitlines() if a.strip() and "[bot]" not in a)
    return autores.most_common(1)[0][0] if autores else "[TU NOMBRE]"


def _claves_del_env(r: Repo) -> List[str]:
    """Las claves (sin valores) de los `.env` que hay en la carpeta, aunque estén fuera de git."""
    claves: List[str] = []
    for d in r.carpetas_proyecto:
        try:
            texto = (r.raiz / d / ".env").read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        claves += [c for c in ENV_CLAVE.findall(texto) if c not in claves]
    return claves


def aplicar(r: Repo, nombre: str = "") -> List[Cambio]:
    """Crea lo que falta y devuelve la lista de cambios. No toca archivos existentes salvo añadir líneas al .gitignore.

    `nombre` es el de `candidatura.json`: el titular de la LICENSE si se conoce."""
    root = r.raiz
    changes: List[Cambio] = []
    exists = lambda rel: (root / rel).exists()  # noqa: E731

    # .gitignore: se crea o se completa (solo se añaden líneas al final).
    need = list(IGNORAR_SIEMPRE)
    for s in r.stacks:
        need += [x for x in GITIGNORE_POR_STACK.get(s, []) if x not in need]
    current = (root / ".gitignore").read_text(encoding="utf-8", errors="ignore") if exists(".gitignore") else ""
    have = {ln.strip().rstrip("/") for ln in current.splitlines()}
    missing = [x for x in need if x.rstrip("/") not in have]
    if not exists(".gitignore"):
        _escribir(root, ".gitignore", "\n".join(need) + "\n")
        changes.append((".gitignore", "creado con las reglas de tu stack y .env"))
    elif missing:
        sep = "" if current.endswith("\n") or not current else "\n"
        with open(root / ".gitignore", "a", encoding="utf-8", newline="\n") as fh:
            fh.write(sep + "\n# Añadido por Filtro Junior\n" + "\n".join(missing) + "\n")
        changes.append((".gitignore", "añadidas " + ", ".join(missing)))

    # .env.example con las variables que usa el código.
    names = variables_de_entorno(r)
    names += [c for c in _claves_del_env(r) if c not in names]
    has_example = any(exists(d + n) for d in r.carpetas_proyecto for n in (".env.example", ".env.sample", ".env.template"))
    if names and not has_example:
        _escribir(root, ".env.example", "# Copia este archivo a .env y rellena los valores. Nunca subas el .env real.\n"
               + "".join(f"{n}=\n" for n in names))
        changes.append((".env.example", f"{plural(len(names), 'variable', 'variables')}: " + ", ".join(names[:6]) + ("…" if len(names) > 6 else "")))

    # LICENSE (MIT) salvo en repos de empresa.
    if r.tipo != "empresa" and not r.buscar(r"^(LICENSE|LICENCE|COPYING)(\.\w+)?$") and not exists("LICENSE"):
        author = _author(r, nombre)
        _escribir(root, "LICENSE", LICENCIA_MIT.format(year=date.today().year, author=author))
        changes.append(("LICENSE", "MIT a nombre de " + author + (" (cámbialo por tu nombre)" if author.startswith("[") else "")))

    # Plantilla de ADR (no cuenta como decisión documentada hasta que escribas una de verdad).
    if not r.buscar(r"(^|/)(docs/)?(adr|adrs|decisions)/") and not exists("docs/adr"):
        _escribir(root, "docs/adr/0000-plantilla.md", PLANTILLA_ADR)
        changes.append(("docs/adr/0000-plantilla.md", "plantilla de ADR: cópiala y escribe tus decisiones"))

    # CI y Dependabot en GitHub (si el repo usa GitLab u otra plataforma, no se inventa nada).
    other_ci = r.buscar(r"^(\.gitlab-ci\.yml|\.circleci/|azure-pipelines\.yml|bitbucket-pipelines\.yml|Jenkinsfile)")
    gh_workflows = r.buscar(r"^\.github/workflows/.+\.ya?ml$") or exists(".github/workflows")
    created_ci = False
    if not other_ci and not gh_workflows:
        ci = _ci(r)
        if ci:
            _escribir(root, ".github/workflows/ci.yml", ci)
            changes.append((".github/workflows/ci.yml", "lint y tests en cada push"))
            created_ci = True
    has_updates = r.buscar(r"^(\.github/dependabot\.ya?ml|(\.github/)?renovate\.json5?|\.renovaterc)") or exists(".github/dependabot.yml")
    if not other_ci and not has_updates:
        dep = _dependabot(r, with_actions=bool(gh_workflows) or created_ci)
        if dep:
            _escribir(root, ".github/dependabot.yml", dep)
            changes.append((".github/dependabot.yml", "actualizaciones semanales de dependencias"))

    # Nunca se crean archivos que puedan contener secretos.
    assert not any(ARCHIVOS_SECRETOS.search(path) for path, _ in changes)
    return changes
