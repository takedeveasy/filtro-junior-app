"""filtro github: perfil de GitHub y repos destacados."""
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
from fixtures import good_repo

from filtro_junior import cli, red
from filtro_junior.informes import json as informe_json
from filtro_junior.modulos import github as modulo_github
from filtro_junior.modulos.repo.repo import clonar
from filtro_junior.nucleo import puntuacion


class TestPerfilDeGitHub(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.good = Path(cls.tmp.name, "reservas-api")
        cls.good.mkdir()
        good_repo(cls.good)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def obtener_falso(self, fijados=False):
        repos = [
            {"name": "reservas-api", "html_url": "https://github.com/ana/reservas-api", "description": "API de reservas", "fork": False, "stargazers_count": 3},
            {"name": "todo-app", "html_url": "https://github.com/ana/todo-app", "description": "", "fork": False, "stargazers_count": 1},
            {"name": "curso-react", "html_url": "https://github.com/ana/curso-react", "description": "", "fork": True},
            {"name": "ana", "html_url": "https://github.com/ana/ana", "description": "", "fork": False},
        ]

        def obtener(ruta, token=None, cuerpo=None, crudo=False):
            if ruta == "/users/ana":
                return {"login": "ana", "name": "Ana Pérez", "bio": "", "blog": ""}
            if ruta == "/repos/ana/ana/readme":
                return "# Hola\n\nSoy Ana. " + "Backend junior con Java y Spring. " * 12 + "\n[LinkedIn](https://linkedin.com/in/ana)\n"
            if ruta.startswith("/users/ana/repos"):
                return repos
            if ruta == "/graphql":
                return {"data": {"user": {"pinnedItems": {"nodes": [
                    {"name": "reservas-api", "url": "https://github.com/ana/reservas-api", "isFork": False, "isPrivate": False,
                     "description": "API"}]}}}} if fijados else {"data": {"user": {"pinnedItems": {"nodes": []}}}}
            return None
        return obtener

    def clonador(self, url):
        # Clona el repo de ejemplo local en vez de GitHub.
        if "reservas-api" in url:
            return clonar(str(self.good))
        raise RuntimeError("repositorio no encontrado")

    def test_perfil_sin_token(self):
        informe = modulo_github.auditar("https://github.com/ana/", obtener=self.obtener_falso(), clonador=self.clonador)
        ex = informe.extra
        self.assertEqual((informe.modulo, ex["usuario"], ex["fijados"]), ("github", "ana", False))
        self.assertEqual([r["nombre"] for r in ex["repos"]], ["reservas-api", "todo-app"])  # sin forks ni el repo de perfil
        self.assertIsNotNone(ex["repos"][0]["informe"])
        self.assertEqual(ex["repos"][0]["informe"].modulo, "repo")
        self.assertTrue(ex["repos"][1]["error"])
        estado = {h.id: h for h in informe.hallazgos}
        self.assertEqual(estado["github.readme"].estado, "ok")
        self.assertEqual(estado["github.fijados"].estado, "no-aplica")
        self.assertIn("todo-app", estado["github.tutoriales"].evidencia)
        self.assertEqual(estado["github.bio"].estado, "parcial")
        self.assertEqual(ex["nota_repos"], ex["repos"][0]["informe"].nota)

    def test_la_nota_mezcla_proyectos_75_y_perfil_25(self):
        informe = modulo_github.auditar("ana", obtener=self.obtener_falso(), clonador=self.clonador)
        ex = informe.extra
        self.assertEqual(informe.nota, round(0.75 * ex["nota_repos"] + 0.25 * ex["nota_perfil"]))
        # A-3: sin --online la demo de reservas-api es «posible» (0,5 de 5): proyectos 96 → 94, total 89 → 87 (el perfil no cambia).
        self.assertEqual((informe.nota, ex["nota_repos"], ex["nota_perfil"]), (87, 94, 67))

    def test_sin_repos_el_perfil_solo_pesa_el_25(self):
        def obtener(ruta, token=None, cuerpo=None, crudo=False):
            if ruta == "/users/ana":
                return {"login": "ana", "name": "Ana", "bio": "Backend junior", "blog": "https://ana.dev"}
            return [] if ruta.startswith("/users/ana/repos") else None
        informe = modulo_github.auditar("ana", obtener=obtener, clonador=self.clonador)
        self.assertEqual(informe.extra["repos"], [])
        self.assertEqual(informe.nota, round(0.25 * informe.extra["nota_perfil"]))
        self.assertEqual(informe.extra["nota_repos"], 0)

    def test_perfil_con_token_usa_los_fijados(self):
        informe = modulo_github.auditar("ana", token="t", obtener=self.obtener_falso(fijados=True), clonador=self.clonador)
        self.assertTrue(informe.extra["fijados"])
        self.assertEqual([r["nombre"] for r in informe.extra["repos"]], ["reservas-api"])
        self.assertEqual({h.id: h.estado for h in informe.hallazgos}["github.fijados"], "parcial")
        self.assertEqual((informe.nota, informe.extra["nota_perfil"]), (91, 83))      # A-3: antes 93

    def test_con_token_pero_sin_fijados_lo_dice(self):
        informe = modulo_github.auditar("ana", token="t", obtener=self.obtener_falso(), clonador=self.clonador)
        self.assertFalse(informe.extra["fijados"])
        self.assertEqual({h.id: h.estado for h in informe.hallazgos}["github.fijados"], "falla")
        self.assertEqual((informe.nota, informe.extra["nota_perfil"]), (84, 53))      # A-3: antes 85

    def test_usuario_inexistente(self):
        with self.assertRaises(red.ErrorGitHub):
            modulo_github.auditar("nadie", obtener=lambda *a, **k: None, clonador=self.clonador)

    def test_cada_hallazgo_explica_por_que_y_como_y_las_prioridades_salen_del_perfil(self):
        informe = modulo_github.auditar("ana", obtener=self.obtener_falso(), clonador=self.clonador)
        self.assertTrue(all(h.id.startswith("github.") and h.por_que and h.como for h in informe.hallazgos))
        self.assertIn("ana/ana", {h.id: h for h in informe.hallazgos}["github.readme"].como)
        self.assertEqual([h.id for h in informe.prioridades][0], "github.tutoriales")
        # la nota potencial mezcla con los proyectos, no solo con el perfil
        potencial = puntuacion.nota_potencial(informe, 99)
        self.assertGreater(potencial, informe.nota)
        self.assertGreaterEqual(potencial, round(0.75 * informe.extra["nota_repos"] + 0.25 * 100) - 1)

    def test_json_incluye_cada_repo_como_informe_de_repo(self):
        informe = modulo_github.auditar("ana", obtener=self.obtener_falso(), clonador=self.clonador)
        datos_json = json.loads(informe_json.renderizar(informe))
        repos = datos_json["extra"]["repos"]
        self.assertEqual(repos[0]["informe"]["modulo"], "repo")
        self.assertEqual(repos[0]["informe"]["esquema"], 2)
        self.assertIsNone(repos[1]["informe"])
        self.assertTrue(repos[1]["error"])
        self.assertNotIn("mezcla", datos_json["extra"]["repos"][0])


class TestComandoGitHub(unittest.TestCase):
    def ejecutar(self, *argv):
        salida, error = io.StringIO(), io.StringIO()
        with redirect_stdout(salida), redirect_stderr(error):
            codigo = cli.main(list(argv))
        return codigo, salida.getvalue(), error.getvalue()

    def test_usuario_inexistente_sale_con_2_sin_traceback(self):
        with mock.patch("filtro_junior.red.github", return_value=None):
            codigo, _, error = self.ejecutar("github", "nadie", "--sin-informe")
        self.assertEqual(codigo, 2)
        self.assertIn("No existe el usuario", error)
        self.assertNotIn("Traceback", error)

    def test_sin_git_ya_no_es_un_error_y_sigue_con_el_zip_de_github(self):
        with mock.patch("shutil.which", return_value=None), mock.patch.object(modulo_github, "auditar", side_effect=red.ErrorGitHub("sin conexión")):
            codigo, _, error = self.ejecutar("github", "ana")
        self.assertEqual(codigo, 2)
        self.assertIn("sin conexión", error)
        self.assertNotIn("winget install", error)

    def test_limita_repos_a_6_y_lee_el_token_del_entorno(self):
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "abc"}), mock.patch("shutil.which", return_value="git"), \
                mock.patch.object(modulo_github, "auditar", side_effect=red.ErrorGitHub("sin conexión")) as auditar:
            codigo, _, error = self.ejecutar("github", "ana", "--repos", "40")
        self.assertEqual(codigo, 2)
        self.assertIn("sin conexión", error)
        self.assertEqual((auditar.call_args.kwargs["token"], auditar.call_args.kwargs["n"]), ("abc", 6))

    def test_ayuda_con_ejemplos_y_opciones_comunes(self):
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
            cli.main(["github", "--help"])
        self.assertEqual(cm.exception.code, 0)
        for opcion in ("--repos", "--comparar", "--min", "--top", "--html", "--md", "--json", "--sin-informe", "--abrir", "--sin-color"):
            self.assertIn(opcion, salida.getvalue())
        self.assertIn("ejemplos:", salida.getvalue())
        self.assertIn("GITHUB_TOKEN", salida.getvalue())


if __name__ == "__main__":
    unittest.main()
