"""Calibración: arquetipos de repositorio con la nota que un tech lead les daría.

Si cambias pesos o comprobaciones y un arquetipo se sale de su rango, la nota ha dejado de
decir lo mismo: revisa el cambio antes de tocar el rango.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import captura_real, commit, git, good_repo, w, wb

from filtro_junior.modulos.repo import auditar
from filtro_junior.modulos.repo.repo import cargar

README_BUENO = """# Turnos

Gestión de turnos de un centro de salud que evita solapamientos y respeta los descansos del convenio, pensada para centros pequeños.

## Tecnologías

Java 21, Spring Boot 3.5, PostgreSQL, JUnit, Testcontainers.

## Cómo ejecutarlo

```bash
./mvnw spring-boot:run
```

## Decisiones

Bloqueo optimista para las reservas concurrentes (ver docs/adr). Validación en el dominio, no en el controlador.
""" + "Texto adicional del proyecto con contexto y ejemplos de uso de la API. " * 10


def _init(d):
    git(d, "init", "-q")
    git(d, "config", "core.autocrlf", "false")


def tutorial_cra(d):
    """App de tareas de un tutorial: README de Create React App y el test que genera."""
    _init(d)
    w(d, "README.md", "# Getting Started with Create React App\n\nThis project was bootstrapped with "
                      "[Create React App](https://create-react-app.dev).\n\n## Available Scripts\n\n### `npm start`\n")
    w(d, "package.json", '{"dependencies":{"react":"^17.0.2"},"scripts":{"start":"react-scripts start","test":"react-scripts test"}}')
    w(d, "src/App.js", "export default function App() { return null }\n")
    w(d, "src/App.test.js", "test('renders learn react link', () => {});\n")
    commit(d, "Initial commit", "2026-02-01T10:00:00+02:00")
    w(d, "src/Todo.js", "export const Todo = () => null\n")
    commit(d, "update", "2026-02-01T11:00:00+02:00")


def clase_con_env(d):
    """Proyecto de clase razonable, pero con el .env subido."""
    tutorial_cra(d)
    w(d, "README.md", README_BUENO)
    w(d, ".env", "DATABASE_URL=postgres://admin:Xk29fLq7Rt@db.example-prod.io/app\n")
    commit(d, "feat: añade conexión a base de datos", "2026-02-03T10:00:00+02:00")


def junior_medio(d):
    """README propio y algunos tests, pero sin CI, demo ni documentación técnica."""
    _init(d)
    w(d, "README.md", README_BUENO)
    w(d, "pom.xml", "<project><properties><java.version>21</java.version></properties></project>")
    w(d, ".gitignore", "target/\n.env\n")
    for i in range(3):
        w(d, f"src/test/java/T{i}Test.java", "class T {\n  @Test void a() {}\n  @Test void b() {}\n}\n")
    msgs = ["feat: crea turnos", "fix", "feat: valida solapes", "update", "test: cubre descansos", "cambios"]
    for i in range(12):
        w(d, f"src/main/java/F{i}.java", f"class F{i} {{}}\n")
        commit(d, msgs[i % len(msgs)] + (f" {i}" if len(msgs[i % len(msgs)]) > 8 else ""), f"2026-03-{1 + i // 3:02d}T10:00:00+02:00")


def junior_bueno(d):
    """Tests, CI, demo y linter. Le faltan ADR, spec, licencia y Dependabot: roza la A, pero no llega a excelente."""
    _init(d)
    w(d, "README.md", README_BUENO.replace("## Decisiones", "Demo: https://turnos.onrender.com\n\n![Panel](docs/panel.png)\n\n## Decisiones"))
    wb(d, "docs/panel.png", captura_real())
    w(d, "pom.xml", "<project><properties><java.version>21</java.version></properties><build>spotless</build></project>")
    w(d, "mvnw", "#!/bin/sh\n")
    w(d, "Dockerfile", "FROM eclipse-temurin:21-jre\n")
    w(d, ".gitignore", "target/\n.env\n")
    w(d, ".github/workflows/ci.yml", "jobs:\n  b:\n    steps:\n      - run: ./mvnw -B verify\n      - run: ./mvnw spotless:check\n")
    for i in range(6):
        w(d, f"src/test/java/T{i}Test.java", "class T {\n  @Test void a() {}\n  @Test void b() {}\n  @Test void c() {}\n}\n")
    msgs = ["feat(turnos): crea turnos", "test(turnos): cubre solapes", "fix(turnos): respeta descansos", "ci: añade workflow",
            "docs: explica cómo arrancarlo", "refactor: separa dominio"]
    for i in range(26):
        w(d, f"src/main/java/F{i}.java", f"class F{i} {{}}\n")
        commit(d, f"{msgs[i % len(msgs)]} ({i})", f"2026-03-{1 + i // 3:02d}T10:00:00+02:00")


def empresa_gitlab(d):
    """Servicio de empresa: CI con plantilla corporativa, sin licencia ni demo."""
    junior_bueno(d)
    git(d, "rm", "-q", "-r", "--cached", ".github")
    import shutil
    shutil.rmtree(Path(d, ".github"))
    w(d, ".gitlab-ci.yml", "include:\n  - project: 'plataforma/ci'\n    file: '/springboot.gitlab-ci.yml'\n")
    w(d, "renovate.json", "{}")
    w(d, "pom.xml", "<project><parent><artifactId>spring-boot-starter-parent</artifactId>\n<version>3.5.4</version></parent>"
                    "<properties><java.version>21</java.version></properties><build>spotless</build></project>")
    commit(d, "ci: usa la plantilla corporativa de GitLab", "2026-03-20T10:00:00+02:00")


# (arquetipo, constructor, tipo, nota mínima, nota máxima)
ARQUETIPOS = [
    ("tutorial sin tocar", tutorial_cra, "portfolio", 0, 39),
    ("proyecto con .env subido", clase_con_env, "portfolio", 30, 49),
    ("junior a medias", junior_medio, "portfolio", 40, 64),
    ("junior bueno", junior_bueno, "portfolio", 80, 92),
    ("junior excelente", good_repo, "portfolio", 93, 100),
    ("empresa con GitLab", empresa_gitlab, "empresa", 75, 95),
]


class TestCalibracion(unittest.TestCase):
    def test_arquetipos(self):
        notas = {}
        for nombre, build, tipo, lo, hi in ARQUETIPOS:
            with self.subTest(arquetipo=nombre), tempfile.TemporaryDirectory() as d:
                build(d)
                repo = cargar(d)
                repo.tipo = tipo
                rep = auditar(repo)
                notas[nombre] = rep.nota
                pend = [(h.id, h.estado) for h in rep.prioridades]
                self.assertTrue(lo <= rep.nota <= hi, f"{nombre}: {rep.nota} fuera de [{lo}, {hi}]. Pendientes: {pend}")
        # El orden importa más que el número exacto.
        orden = [n for n, *_ in ARQUETIPOS if n != "empresa con GitLab"]
        self.assertEqual(sorted(orden, key=lambda n: notas.get(n, 0)), orden, notas)


if __name__ == "__main__":
    unittest.main()
