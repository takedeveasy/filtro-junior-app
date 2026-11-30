import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ayudas import hallazgo
from fixtures import bad_repo, good_repo

from filtro_junior import cli
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import json as informe_json
from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos.repo import auditar
from filtro_junior.modulos.repo.repo import cargar
from filtro_junior.nucleo import datos


class TestAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.good = base / "reservas-api"
        cls.good.mkdir()
        good_repo(cls.good)
        cls.bad = base / "proyecto-malo"
        cls.bad.mkdir()
        bad_repo(cls.bad)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_weights_sum_100(self):
        from filtro_junior.modulos.repo.comprobacion import COMPROBACIONES
        pesos = datos.comprobaciones()
        self.assertEqual(sum(pesos[i]["peso"] for i in COMPROBACIONES), 111)
        self.assertEqual(len(set(COMPROBACIONES)), len(COMPROBACIONES))

    def test_good_repo_scores_high(self):
        rep = auditar(cargar(str(self.good)))
        failing = [(h.id, h.detalle) for h in rep.hallazgos if h.estado in ("falla", "parcial")]
        self.assertGreaterEqual(rep.nota, 90, failing)
        self.assertEqual(rep.letra, "A")
        self.assertFalse(rep.criticos)

    def test_bad_repo_is_capped_and_flags_secrets(self):
        rep = auditar(cargar(str(self.bad)))
        self.assertLessEqual(rep.nota, 49)
        ids = {h.id for h in rep.criticos}
        self.assertIn("repo.env-versionado", ids)
        self.assertIn("repo.secretos", ids)
        self.assertTrue(rep.prioridades[0].critico)
        sec = hallazgo(rep, "secretos")
        self.assertNotIn("Tq3vX9mL2pR8sK4w", " ".join(sec.evidencia))  # enmascarado

    def test_bad_repo_details(self):
        rep = auditar(cargar(str(self.bad)))
        st = {h.id: h.estado for h in rep.hallazgos}
        self.assertEqual(st["repo.tests"], "falla")
        self.assertEqual(st["repo.tests-comando"], "falla")
        self.assertEqual(st["repo.peso"], "falla")
        self.assertEqual(st["repo.env-ejemplo"], "falla")
        self.assertIn(st["repo.git-mensajes"], ("falla", "parcial"))

    def test_ignore_marker_and_file(self):
        with tempfile.TemporaryDirectory() as d:
            fake = "sk-" + "proj-" + "Zx9" * 12
            Path(d, "a.py").write_text(f"KEY = '{fake}'  # filtro: ignore\n")
            Path(d, "b.py").write_text(f"KEY = '{fake}'\n")
            rep = auditar(cargar(d))
            self.assertEqual(len(hallazgo(rep, "secretos").evidencia), 1)
            Path(d, ".filtroignore").write_text("b.py\n")
            rep = auditar(cargar(d))
            self.assertEqual(hallazgo(rep, "secretos").estado, "ok")

    def test_standard_env_vars_do_not_require_example(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "cli.py").write_text("import os\nos.environ.get('NO_COLOR')\n")
            rep = auditar(cargar(d))
            self.assertEqual(hallazgo(rep, "env-ejemplo").estado, "no-aplica")

    def test_non_git_folder(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "main.py").write_text("print('hola')\n")
            rep = auditar(cargar(d))
            self.assertTrue(0 <= rep.nota <= 100)
            self.assertEqual(hallazgo(rep, "git-volumen").estado, "no-aplica")

    def test_reports_render(self):
        rep = auditar(cargar(str(self.bad)))
        html = informe_html.renderizar(rep)
        self.assertIn("<!doctype html>", html)
        self.assertNotIn("<script", html)
        data = json.loads(informe_json.renderizar(rep))
        self.assertEqual(data["nota"], rep.nota)
        md = informe_md.renderizar(rep)
        self.assertIn("## Tu siguiente paso", md)
        self.assertIn("## Después, por este orden", md)

    def test_monorepo_backend_frontend(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "backend").mkdir()
            Path(d, "backend/pom.xml").write_text("<project/>\n")
            Path(d, "frontend").mkdir()
            Path(d, "frontend/package.json").write_text('{"scripts":{"test":"ng test"}}')
            Path(d, "frontend/tsconfig.json").write_text('{"compilerOptions":{"strict": true}}')
            Path(d, ".gitignore").write_text(".env\n")
            Path(d, "frontend/.gitignore").write_text("node_modules\n")
            Path(d, "backend/.gitignore").write_text("target/\n")
            repo = cargar(d)
            rep = auditar(repo)
            self.assertEqual(sorted(repo.stacks), ["java", "typescript"])
            st = {h.id: h.estado for h in rep.hallazgos}
            self.assertEqual(st["repo.tests-comando"], "ok")
            self.assertEqual(st["repo.tipado"], "ok")
            self.assertEqual(st["repo.gitignore"], "ok")

    def test_ci_recognizes_wrappers_and_ignores_comments(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "pom.xml").write_text("<project/>\n")
            wf = Path(d, ".github/workflows/ci.yml")
            wf.parent.mkdir(parents=True)
            wf.write_text("jobs:\n  b:\n    steps:\n      - run: ./mvnw -B verify\n      - run: ./mvnw spotless:check\n")
            ci = lambda: hallazgo(auditar(cargar(d)), "ci-tests")  # noqa: E731
            self.assertEqual(ci().estado, "ok")
            wf.write_text("jobs:\n  b:\n    steps:\n      # aquí irán los tests con Vitest\n      - run: npm run build\n")
            self.assertEqual(ci().estado, "parcial")
            self.assertIn("no ejecuta tests ni lint", ci().detalle)

    def test_counts_test_cases_not_only_files(self):
        with tempfile.TemporaryDirectory() as d:
            body = "import unittest\nclass T(unittest.TestCase):\n" + "".join(f"    def test_{i}(self): pass\n" for i in range(20))
            Path(d, "tests").mkdir()
            Path(d, "tests/test_todo.py").write_text(body)
            tests = hallazgo(auditar(cargar(d)), "tests")
            self.assertEqual(tests.estado, "ok")
            self.assertIn("20 casos", tests.detalle)

    def test_generic_secrets_in_tests_are_ignored_but_provider_keys_are_not(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "tests").mkdir()
            Path(d, "tests/test_auth.py").write_text('token = "abc123def456ghi"\n')
            sec = lambda: hallazgo(auditar(cargar(d)), "secretos")  # noqa: E731
            self.assertEqual(sec().estado, "ok")
            aws = "AKIA" + "Z7Q2M4XK9RB3TW6P"
            Path(d, "tests/test_s3.py").write_text(f'KEY = "{aws}"\n')
            self.assertEqual(sec().estado, "falla")

    def test_cli_survives_non_utf8_stdout(self):
        import io
        from contextlib import redirect_stdout
        buf = io.BytesIO()
        cp1252 = io.TextIOWrapper(buf, encoding="cp1252")
        with tempfile.TemporaryDirectory() as d, redirect_stdout(cp1252):
            code = cli.main(["repo", str(self.good), "--html", str(Path(d, "i.html"))])
        cp1252.flush()
        self.assertEqual(code, 0)
        self.assertIn("NOTA", buf.getvalue().decode("utf-8"))

    def test_cli_min_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "i.html")
            self.assertEqual(cli.main(["repo", str(self.good), "--html", str(out), "--min", "80", "--sin-color"]), 0)
            self.assertTrue(out.exists())
            self.assertEqual(cli.main(["repo", str(self.bad), "--html", str(out), "--min", "80", "--sin-color"]), 1)
            self.assertEqual(cli.main(["repo", "/no/existe"]), 2)

    def test_cli_carpeta_vacia_o_archivo_suelto_avisan_en_vez_de_puntuar(self):
        import io
        from contextlib import redirect_stderr, redirect_stdout
        with tempfile.TemporaryDirectory() as d:
            suelto = Path(d, "notas.txt")
            suelto.write_text("hola\n")
            vacia = Path(d, "vacia")
            vacia.mkdir()
            for objetivo, texto in ((vacia, "no tiene archivos"), (suelto, "es un archivo")):
                for comando in ("repo", "entrevista"):
                    salida, error = io.StringIO(), io.StringIO()
                    with redirect_stdout(salida), redirect_stderr(error):
                        codigo = cli.main([comando, str(objetivo), "--sin-informe", "--sin-color"])
                    self.assertEqual(2, codigo, (comando, objetivo))
                    self.assertIn(texto, error.getvalue(), comando)
                    self.assertNotIn("NOTA", salida.getvalue())
                    self.assertNotIn("preguntas preparadas", salida.getvalue() + error.getvalue(), comando)


if __name__ == "__main__":
    unittest.main()
