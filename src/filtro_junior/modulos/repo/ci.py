"""CI y despliegue."""

from __future__ import annotations

import re
from typing import List

from ...nucleo.textos import plural
from .clase import consejo, despliegue_valido
from .comprobacion import Resultado, comprobacion, enlaces
from .primera_impresion import SERVIDORES_DEMO, es_enlace_inventado
from .repo import Repo


def archivos_ci(r: Repo) -> List[str]:
    return r.buscar(r"^(\.github/workflows/.+\.ya?ml|\.gitlab-ci\.yml|\.circleci/config\.yml|azure-pipelines\.yml|"
                  r"bitbucket-pipelines\.yml|\.travis\.yml|Jenkinsfile|\.woodpecker\.ya?ml)$")


@comprobacion("repo.ci")
def _(r: Repo) -> Resultado:
    ci = archivos_ci(r)
    if ci:
        return Resultado(1, f"{plural(len(ci), 'pipeline', 'pipelines')} de CI.", ci)
    return Resultado(0, "No hay CI configurado.")


def _ci_externo(content: str) -> List[str]:
    """Plantillas que el CI trae de fuera: include: de GitLab, workflows reutilizables de GitHub, librerías de Jenkins."""
    found = []
    if re.search(r"^include\s*:", content, re.M):
        found += [f"include: {m}" for m in re.findall(r"^\s*-?\s*(?:project|template|remote|component|file)\s*:\s*['\"]?([^\s'\"]+)", content, re.M)]
        found = found or ["include: (plantilla de GitLab)"]
    found += [f"uses: {m}" for m in re.findall(r"^\s*uses\s*:\s*['\"]?([\w.-]+/[\w.-]+/\.github/workflows/[^@\s'\"]+)", content, re.M)]
    found += [f"@Library {m}" for m in re.findall(r"@Library\(\s*['\"]([^'\"]+)", content)]
    return found


@comprobacion("repo.ci-tests")
def _(r: Repo) -> Resultado:
    ci = archivos_ci(r)
    if not ci:
        # Sin CI ya resta «Integración continua configurada»: no se cobra dos veces la misma falta.
        res = Resultado(None, "Sin CI: lo cuenta «Integración continua configurada».")
        propio = consejo(r, "repo.ci-tests")      # al crear el CI, que ya ejecute los comandos de su stack
        if propio:
            res.como, res.ejemplo = propio["como"], propio.get("ejemplo") or res.ejemplo
        return res
    # Sin comentarios: un "# los tests (Vitest)…" no significa que el CI los ejecute.
    content = "\n".join(re.sub(r"(^|\s)#.*$", "", r.leer(f), flags=re.M) for f in ci)
    # include: local: y workflows reutilizables del propio repo están aquí: se leen.
    local = re.findall(r"^\s*-?\s*local\s*:\s*['\"]?/?([^\s'\"]+)", content, re.M)
    local += re.findall(r"^\s*uses\s*:\s*['\"]?\./([^\s'\"@]+\.ya?ml)", content, re.M)
    content += "\n" + "\n".join(re.sub(r"(^|\s)#.*$", "", r.leer(f), flags=re.M) for f in local)
    runs_tests = re.search(r"(unittest|nox|make test|npm (run )?test|pnpm (run )?test|yarn test|bun test|pytest|tox|vitest|jest|"
                           r"\bng test|deno test|mvnw? .*\b(test|verify)|gradlew? .*\b(test|check|build)|go test|cargo test|"
                           r"dotnet test|phpunit|rspec|flutter test|swift test|xcodebuild.* test|ctest|game-ci/unity-test-runner|"
                           r"terraform test|terraform validate|terraform plan|ansible-playbook.*--check|molecule test|gut_cmdln)", content, re.I)
    runs_lint = re.search(r"(lint|ruff|eslint|biome|flake8|pylint|checkstyle|spotless|ktlint|detekt|golangci|clippy|mypy|pyright|"
                          r"tsc|prettier --check|terraform (fmt|validate)|tflint|ansible-lint|dotnet format|rubocop|\bblack\b|swiftlint|"
                          r"staticcheck|shellcheck|hadolint|yamllint|dart analyze|flutter analyze|gdlint|gdformat)", content, re.I)
    if runs_tests and runs_lint:
        return Resultado(1, "El CI ejecuta tests y lint.")
    external = _ci_externo(content)
    if external:
        # Plantillas de empresa o workflows reutilizables: lo que ejecutan no está en este repo.
        seen = ("ejecuta " + ("tests" if runs_tests else "lint") + " y ") if (runs_tests or runs_lint) else ""
        return Resultado(None, f"El CI {seen}usa plantillas externas: no puedo comprobar si ejecutan tests o lint.", external[:5])
    if runs_tests or runs_lint:
        return Resultado(0.6, "El CI ejecuta " + ("tests" if runs_tests else "lint") + " pero no " + ("lint." if runs_tests else "tests."))
    return Resultado(0.2, "Hay CI pero no ejecuta tests ni lint.")


@comprobacion("repo.despliegue")
def _(r: Repo) -> Resultado:
    files = r.buscar(r"(^|/)(Dockerfile|docker-compose\.ya?ml|compose\.ya?ml|vercel\.json|netlify\.toml|render\.yaml|fly\.toml|"
                   r"Procfile|app\.yaml|railway\.json|serverless\.yml|amplify\.yml|firebase\.json|\.platform\.app\.yaml)$")
    if files:
        return Resultado(1, "Configuración de despliegue: " + ", ".join(files[:3]))
    propio = despliegue_valido(r)
    if propio:
        return Resultado(1, propio)
    wf = "\n".join(r.leer(f) for f in archivos_ci(r))
    if re.search(r"(deploy|pages|vercel|netlify|render|fly|heroku|docker/build-push)", wf, re.I):
        return Resultado(1, "El CI tiene un paso de despliegue.")
    if r.es_cli_o_libreria() and re.search(r"(pypa/gh-action-pypi-publish|twine upload|npm publish|cargo publish|goreleaser|uv publish|action-gh-release|gh release create)", wf, re.I):
        return Resultado(1, "Publicación automática del paquete en el CI.")
    if r.es_cli_o_libreria():
        return Resultado(0.5, "Herramienta empaquetada, pero sin publicación automática (release en el CI).",
                       como="Añade un workflow que, al crear un tag, construya el paquete y lo publique (PyPI, npm, crates.io o una release de GitHub).",
                       ejemplo="on:\n  push:\n    tags: [\"v*\"]\njobs:\n  publicar:\n    runs-on: ubuntu-latest\n    steps:\n"
                               "      - uses: actions/checkout@v5\n      - uses: pypa/gh-action-pypi-publish@release/v1")
    texto = r.readme or ""
    for url in enlaces(texto):
        if es_enlace_inventado(url):
            texto = texto.replace(url, "")      # un enlace de ejemplo o de plantilla no es una demo publicada
    if SERVIDORES_DEMO.search(texto):
        return Resultado(0.6, "Hay demo publicada, aunque sin configuración de despliegue en el repo.")
    return Resultado(0, "Sin configuración de despliegue.")
