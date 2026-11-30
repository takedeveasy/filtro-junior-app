"""Comprobaciones y opciones del módulo repo: README, tests, versiones, CI, historial, tipos, --online, --comparar y --arreglar."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ayudas import resultado
from fixtures import commit, git, w

from filtro_junior import cli, red
from filtro_junior.informes import json as informe_json
from filtro_junior.modulos.repo import auditar, fixer
from filtro_junior.modulos.repo.repo import cargar
from filtro_junior.nucleo.puntuacion import comparar

AWS = "AKIA" + "Z7Q2M4XK9RB3TW6P"


def new_git(d):
    git(d, "init", "-q")
    git(d, "config", "core.autocrlf", "false")


class TestReadmeAndTests(unittest.TestCase):
    def test_template_readme(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "README.md", "# Getting Started with Create React App\n\nThis project was bootstrapped with "
                              "[Create React App](https://create-react-app.dev).\n")
            res, _ = resultado(d, "readme-plantilla")
            self.assertEqual(res.estado, "falla")
            self.assertIn("Create React App", res.detalle)
            w(d, "README.md", "# Reservas\n\n" + "Texto propio del proyecto. " * 120 +
                              "\n\nThis project was generated using [Angular CLI](https://github.com/angular/angular-cli) version 20.\n")
            self.assertEqual(resultado(d, "readme-plantilla")[0].estado, "parcial")
            w(d, "README.md", "# Reservas\n\nAPI de reservas.\n")
            self.assertEqual(resultado(d, "readme-plantilla")[0].estado, "ok")

    def test_spring_help_md(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "README.md", "# Turnos\n\nAPI de turnos.\n")
            w(d, "HELP.md", "# Getting Started\n\n### Reference Documentation\nFor further reference, please consider the following sections:\n")
            self.assertEqual(resultado(d, "readme-plantilla")[0].estado, "parcial")

    def test_scaffold_tests_do_not_count(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "package.json", '{"scripts":{"test":"ng test"}}')
            w(d, "src/app/app.spec.ts", "describe('App', () => {\n  it('should create the app', () => {});\n"
                                        "  it(`should have the 'reservas' title`, () => {});\n  it('should render title', () => {});\n});\n")
            w(d, "src/app/home.spec.ts", "it('should create', () => {});\n")
            w(d, "src/test/java/AppTests.java", "class AppTests {\n  @Test\n  void contextLoads() {}\n}\n")
            res, _ = resultado(d, "tests")
            self.assertEqual(res.estado, "parcial")
            self.assertAlmostEqual(res.fraccion, 0.1)
            self.assertIn("plantilla", res.detalle)
            w(d, "src/app/reserva.spec.ts", "".join(f"it('rechaza el solape {i}', () => {{}});\n" for i in range(16)))
            res, _ = resultado(d, "tests")
            self.assertEqual(res.estado, "ok")
            self.assertIn("16 casos", res.detalle)
            self.assertIn("No cuento 3", res.detalle)


class TestVersions(unittest.TestCase):
    def test_old_java_and_spring(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "pom.xml", "<project><parent><artifactId>spring-boot-starter-parent</artifactId>\n<version>2.7.18</version></parent>"
                            "<properties><java.version>1.8</java.version></properties></project>")
            res, _ = resultado(d, "versiones")
            self.assertEqual(res.estado, "falla")
            self.assertEqual(len(res.evidencia), 2)
            self.assertTrue(any("Java 1.8" in e for e in res.evidencia))

    def test_current_versions_and_ci_matrix(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "frontend/package.json", '{"dependencies":{"@angular/core":"^21.0.3"}}')
            w(d, ".nvmrc", "24\n")
            w(d, "pyproject.toml", "[project]\nname='x'\n")
            w(d, ".github/workflows/ci.yml", "jobs:\n  t:\n    strategy:\n      matrix:\n        python-version: ['3.9', '3.13']\n"
                                             "    steps:\n      - uses: actions/setup-python@v5\n        with:\n          python-version: ${{ matrix.python-version }}\n")
            res, _ = resultado(d, "versiones")
            self.assertEqual(res.estado, "ok", res.evidencia)
            self.assertIn("Angular", res.detalle)
            w(d, "Dockerfile", "FROM node:18-alpine\n")
            self.assertEqual(resultado(d, "versiones")[0].estado, "ok")  # la mayor declarada (24) manda
            w(d, ".nvmrc", "18\n")
            self.assertEqual(resultado(d, "versiones")[0].estado, "parcial")

    def test_no_versions_is_not_applicable(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "main.py", "print(1)\n")
            self.assertEqual(resultado(d, "versiones")[0].estado, "no-aplica")


class TestCI(unittest.TestCase):
    def test_gitlab_include_is_not_penalized(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "pom.xml", "<project/>")
            w(d, ".gitlab-ci.yml", "include:\n  - project: 'plataforma/plantillas'\n    ref: main\n"
                                   "    file: '/templates/springboot-devsecops-v3.gitlab-ci.yml'\n")
            res, rep = resultado(d, "ci-tests")
            self.assertEqual(res.estado, "no-aplica")
            self.assertIn("plantillas externas", res.detalle)
            self.assertIn("include: plataforma/plantillas", res.evidencia)
            self.assertTrue(any("--tipo empresa" in a for a in rep.avisos))

    def test_github_reusable_workflow(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "package.json", "{}")
            w(d, ".github/workflows/ci.yml", "jobs:\n  ci:\n    uses: mi-org/plantillas/.github/workflows/node.yml@v2\n")
            self.assertEqual(resultado(d, "ci-tests")[0].estado, "no-aplica")

    def test_local_include_is_read(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "pom.xml", "<project/>")
            w(d, ".gitlab-ci.yml", "include:\n  - local: '/ci/build.yml'\n")
            w(d, "ci/build.yml", "test:\n  script:\n    - ./mvnw -B verify\n    - ./mvnw spotless:check\n")
            self.assertEqual(resultado(d, "ci-tests")[0].estado, "ok")


class TestHistory(unittest.TestCase):
    def test_deleted_env_with_credentials_is_critical(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, "app.py", "print(1)\n")
            w(d, ".env", "DB_PASSWORD=Xk29fLq7Rt\n")
            commit(d, "feat: primera versión", "2026-03-01T10:00:00+02:00")
            git(d, "rm", "-q", "--cached", ".env")
            Path(d, ".env").unlink()
            w(d, ".gitignore", ".env\n")
            commit(d, "fix: saca el .env del repo", "2026-03-02T10:00:00+02:00")
            res, rep = resultado(d, "historial-secretos")
            self.assertEqual(res.estado, "falla")
            self.assertTrue(res.critico)
            self.assertLessEqual(rep.nota, 49)
            self.assertIn(".env", res.evidencia[0])

    def test_deleted_env_without_credentials_is_not_critical(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, ".env", "PORT=3000\nNODE_ENV=development\n")
            commit(d, "feat: configuración", "2026-03-01T10:00:00+02:00")
            git(d, "rm", "-q", ".env")
            commit(d, "fix: quita el .env", "2026-03-02T10:00:00+02:00")
            res, rep = resultado(d, "historial-secretos")
            self.assertEqual(res.estado, "parcial")
            self.assertFalse(res.critico)
            self.assertNotIn(res, rep.criticos)

    def test_g4_env_sin_credenciales_no_sale_urgente_ni_primero(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, ".env", "PORT=3000\nNODE_ENV=development\n")
            commit(d, "feat: configuración", "2026-03-01T10:00:00+02:00")
            git(d, "rm", "-q", ".env")
            commit(d, "fix: quita el .env", "2026-03-02T10:00:00+02:00")
            res, rep = resultado(d, "historial-secretos")
            self.assertFalse(res.urgente)
            self.assertNotEqual("critica", res.gravedad)
            self.assertNotIn("repo.historial-secretos", [h.id for h in rep.prioridades[:1]])

    def test_g4_env_con_clave_real_sigue_siendo_urgente(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, ".env", "DB_PASSWORD=Xk29fLq7Rt\n")
            commit(d, "feat: primera versión", "2026-03-01T10:00:00+02:00")
            git(d, "rm", "-q", ".env")
            commit(d, "fix: saca el .env", "2026-03-02T10:00:00+02:00")
            res, _ = resultado(d, "historial-secretos")
            self.assertTrue(res.urgente)
            self.assertEqual("critica", res.gravedad)

    def test_removed_provider_key_stays_in_history(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, "s3.py", f'KEY = "{AWS}"\n')
            commit(d, "feat: sube a S3", "2026-03-01T10:00:00+02:00")
            w(d, "s3.py", 'import os\nKEY = os.environ["AWS_KEY"]\n')
            commit(d, "fix: lee la clave del entorno", "2026-03-02T10:00:00+02:00")
            res, _ = resultado(d, "historial-secretos")
            self.assertEqual(res.estado, "falla")
            self.assertIn("Clave de AWS en s3.py", res.evidencia[0])
            self.assertNotIn(AWS, " ".join(res.evidencia))  # enmascarada
            # Sigue en el código: eso lo cuenta la comprobación «secretos», no esta.
            w(d, "s3.py", f'KEY = "{AWS}"\n')
            commit(d, "revert: vuelve la clave", "2026-03-03T10:00:00+02:00")
            self.assertEqual(resultado(d, "historial-secretos")[0].estado, "ok")

    def test_fake_values_are_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, "t.py", 'KEY = "' + "AKIA" + "Q" * 16 + '"\nOPENAI = "sk-proj-abcdefghijklmnopqrstuvwxyz0123456789"\n')
            commit(d, "test: claves de ejemplo", "2026-03-01T10:00:00+02:00")
            git(d, "rm", "-q", "t.py")
            commit(d, "test: borra", "2026-03-02T10:00:00+02:00")
            self.assertEqual(resultado(d, "historial-secretos")[0].estado, "ok")


class TestTiposYOnline(unittest.TestCase):
    def test_dependabot(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "package.json", "{}")
            self.assertEqual(resultado(d, "dependencias-auto")[0].estado, "falla")
            w(d, "renovate.json", "{}")
            self.assertEqual(resultado(d, "dependencias-auto")[0].estado, "ok")

    def test_empresa_type_skips_portfolio_checks(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "README.md", "# Servicio interno\n")
            w(d, "pom.xml", "<project/>")
            _, rep = resultado(d, "demo", tipo="empresa")
            st = {h.id: h for h in rep.hallazgos}
            for cid in ("demo", "capturas", "licencia"):
                self.assertEqual(st["repo." + cid].estado, "no-aplica")
                self.assertIn("empresa", st["repo." + cid].detalle)
            self.assertEqual(rep.extra["tipo"], "empresa")

    def test_libreria_type_accepts_package_instead_of_demo(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "README.md", "# utilidad\n\nInstala con pip: https://pypi.org/project/utilidad\n")
            w(d, "pyproject.toml", "[project]\nname='utilidad'\n")
            self.assertEqual(resultado(d, "demo", tipo="libreria")[0].estado, "ok")

    def test_online_demo_probe(self):
        with tempfile.TemporaryDirectory() as d:
            w(d, "README.md", "# App\n\nDemo: https://reservas.vercel.app\n")
            self.assertEqual(resultado(d, "demo")[0].estado, "parcial")  # sin --online no usa la red y la demo solo es «posible» (A-3)
            with mock.patch.object(red, "probe", return_value="HTTP 404") as probe:
                res, _ = resultado(d, "demo", online=True)
            probe.assert_called_once_with("https://reservas.vercel.app")
            self.assertEqual(res.estado, "parcial")
            self.assertIn("no responde", res.detalle)
            with mock.patch.object(red, "probe", return_value="lento"):
                self.assertIn("dormido", resultado(d, "demo", online=True)[0].detalle)
            with mock.patch.object(red, "probe", return_value="ok"):
                self.assertEqual(resultado(d, "demo", online=True)[0].estado, "ok")


class TestCompararYArreglar(unittest.TestCase):
    def test_compare_with_previous_json(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d, "app")
            w(repo, "package.json", '{"scripts":{"test":"vitest"}}')
            before = Path(d, "antes.json")
            with redirect_stdout(io.StringIO()):
                cli.main(["repo", str(repo), "--sin-informe", "--json", str(before)])
            w(repo, "LICENSE", "MIT\n")
            w(repo, "renovate.json", "{}")
            rep = auditar(cargar(str(repo)))
            cmp = comparar(rep, json.loads(before.read_text(encoding="utf-8")))
            self.assertGreater(cmp.delta(rep.nota), 0)
            self.assertIn("Tiene licencia", cmp.mejorados)
            self.assertEqual(cmp.empeorados, [])
            out = io.StringIO()
            with redirect_stdout(out):
                code = cli.main(["repo", str(repo), "--sin-informe", "--sin-color", "--comparar", str(before)])
            self.assertEqual(code, 0)
            self.assertIn("Arreglado:", out.getvalue())
            data = json.loads(informe_json.renderizar(rep))
            self.assertEqual(data["hallazgos"][0]["id"], "repo.readme")

    def test_compare_rejects_other_files(self):
        with tempfile.TemporaryDirectory() as d:
            otros = {
                "vacio.json": "{}",
                "formato-antiguo.json": json.dumps({"tool": "otra-herramienta", "score": 80, "checks": []}),
                "esquema1.json": json.dumps({"herramienta": "filtro-junior", "esquema": 1, "modulo": "repo"}),
                "otro-modulo.json": json.dumps({"herramienta": "filtro-junior", "esquema": 2, "modulo": "cv"}),
                "roto.json": "esto no es json",
            }
            for nombre, texto in otros.items():
                Path(d, nombre).write_text(texto)
                with self.subTest(archivo=nombre), redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(cli.main(["repo", d, "--comparar", str(Path(d, nombre))]), 2)
                    self.assertIn("esquema 2", err.getvalue())
            with redirect_stderr(io.StringIO()):
                self.assertEqual(cli.main(["repo", d, "--comparar", str(Path(d, "no-existe.json"))]), 2)

    def test_arreglar_creates_missing_files_without_overwriting(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, "backend/pom.xml", "<project/>")
            w(d, "backend/mvnw", "#!/bin/sh\n")
            w(d, "frontend/package.json", '{"scripts":{"test":"vitest run"}}')
            w(d, "frontend/src/api.ts", "export const url = import.meta.env.VITE_API_URL;\n")
            w(d, ".gitignore", "node_modules\n")
            commit(d, "feat: estructura inicial", "2026-03-01T10:00:00+02:00")
            before = auditar(cargar(d)).nota
            changes = dict(fixer.aplicar(cargar(d)))
            for path in (".env.example", "LICENSE", "docs/adr/0000-plantilla.md", ".github/workflows/ci.yml", ".github/dependabot.yml"):
                self.assertIn(path, changes)
            gi = Path(d, ".gitignore").read_text()
            self.assertTrue(gi.startswith("node_modules\n"))  # lo existente no se toca
            self.assertIn(".env\n", gi)
            self.assertIn("VITE_API_URL=", Path(d, ".env.example").read_text())
            ci = Path(d, ".github/workflows/ci.yml").read_text()
            self.assertIn("working-directory: backend", ci)
            self.assertIn("./mvnw -B verify", ci)
            self.assertIn("npm install", ci)  # sin package-lock.json, npm ci fallaría
            dep = Path(d, ".github/dependabot.yml").read_text()
            for eco in ("maven", "npm", "github-actions"):
                self.assertIn(eco, dep)
            after = auditar(cargar(d, incluir_sin_seguimiento=True))
            self.assertGreater(after.nota, before)
            st = {h.id: h.estado for h in after.hallazgos}
            self.assertEqual(st["repo.decisiones"], "falla")  # la plantilla de ADR no cuenta como decisión
            self.assertEqual(fixer.aplicar(cargar(d, incluir_sin_seguimiento=True)), [])  # segunda pasada: nada que hacer

    def test_g5_licencia_a_nombre_de_la_candidatura_o_del_autor_del_repo_no_de_la_maquina(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            git(d, "config", "user.name", "Maquina Global")
            w(d, "app.py", "print(1)\n")
            commit(d, "feat: primera versión", "2026-03-01T10:00:00+02:00")      # el autor del commit es «Ana»
            fixer.aplicar(cargar(d))
            licencia = Path(d, "LICENSE").read_text()
            self.assertIn("Ana", licencia)
            self.assertNotIn("Maquina Global", licencia)
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, "app.py", "print(1)\n")
            commit(d, "feat: primera versión", "2026-03-01T10:00:00+02:00")
            fixer.aplicar(cargar(d), nombre="Lucía Ramos")
            self.assertIn("Lucía Ramos", Path(d, "LICENSE").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, "app.py", "print(1)\n")
            git(d, "config", "user.name", "Maquina Global")
            fixer.aplicar(cargar(d))
            self.assertIn("[TU NOMBRE]", Path(d, "LICENSE").read_text())      # sin commits ni candidatura

    def test_g5_ci_de_gradle_un_solo_job_con_wrapper_y_el_java_del_proyecto(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, "settings.gradle.kts", "include(\":app\")\n")
            w(d, "build.gradle.kts", "plugins { id(\"com.android.application\") apply false }\n")
            w(d, "gradlew", "#!/bin/sh\n")
            w(d, "app/build.gradle.kts", "android { kotlinOptions { jvmTarget = \"17\" } }\n")
            commit(d, "feat: app", "2026-03-01T10:00:00+02:00")
            fixer.aplicar(cargar(d))
            ci = Path(d, ".github/workflows/ci.yml").read_text()
            self.assertEqual(1, ci.count("runs-on:"), ci)
            self.assertIn("./gradlew build", ci)
            self.assertIn("java-version: 17", ci)

    def test_g5_env_example_con_todas_las_claves_del_env_sin_valores(self):
        with tempfile.TemporaryDirectory() as d:
            new_git(d)
            w(d, "app.js", "const a = process.env.API_URL;\n")
            w(d, ".gitignore", ".env\n")
            w(d, ".env", "API_URL=http://x\nDB_PASSWORD=secreto123\n# comentario\nexport JWT_SECRET=abc\n")
            commit(d, "feat: app", "2026-03-01T10:00:00+02:00")
            fixer.aplicar(cargar(d))
            ejemplo = Path(d, ".env.example").read_text()
            for clave in ("API_URL=", "DB_PASSWORD=", "JWT_SECRET="):
                self.assertIn(clave + "\n", ejemplo)
            self.assertNotIn("secreto123", ejemplo)

    def test_arreglar_needs_local_folder(self):
        with redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["repo", "https://github.com/usuario/repo", "--arreglar"]), 2)


if __name__ == "__main__":
    unittest.main()
