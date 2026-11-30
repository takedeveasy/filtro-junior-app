"""Los cuatro formatos del motor de informes pintan los datos propios de cv (con oferta), github y empresas."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_cv
import test_empresas
import test_github
from fixtures import good_repo

from filtro_junior import red
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import json as informe_json
from filtro_junior.informes import markdown as informe_md
from filtro_junior.informes import terminal
from filtro_junior.modulos import empresas as modulo_empresas
from filtro_junior.modulos import github as modulo_github
from filtro_junior.modulos.empresas import radar

OFERTA = test_cv.TestOferta.OFERTA


def salidas(informe):
    return {
        "terminal": terminal.renderizar(informe, terminal.Color(False)),
        "html": informe_html.renderizar(informe),
        "md": informe_md.renderizar(informe),
        "json": informe_json.renderizar(informe),
    }


def sin_datos_incrustados(html):
    return re.sub(r"data:[^\"')]+", "", re.sub(r"<style>.*?</style>", "", html, flags=re.S))


class TestInformeDeCV(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.con_oferta = salidas(test_cv.revisar(test_cv.BUENO, oferta=OFERTA))
        cls.sin_oferta = salidas(test_cv.revisar(test_cv.BUENO))
        cls.malo = test_cv.revisar(test_cv.MALO, nombre="cv.pdf")

    def test_la_oferta_se_ve_en_los_cuatro_formatos(self):
        for formato in ("terminal", "html", "md"):
            with self.subTest(formato=formato):
                texto = self.con_oferta[formato]
                self.assertIn("Comparación con la oferta", texto)
                for tecnologia in ("React", "Docker", "Node.js"):
                    self.assertIn(tecnologia, texto)
        extra = json.loads(self.con_oferta["json"])["extra"]["oferta"]
        self.assertEqual(extra["faltan"], ["Docker", "React"])
        self.assertEqual(extra["reconocidos"], ["Node.js", "TypeScript", "SQL", "Inglés"])
        self.assertEqual(extra["nombrados"], ["Node.js", "TypeScript"])
        self.assertEqual(len(extra["requisitos"]), 6)

    def test_sin_oferta_no_hay_seccion_ni_datos(self):
        for formato in ("terminal", "html", "md"):
            with self.subTest(formato=formato):
                self.assertNotIn("Comparación con la oferta", self.sin_oferta[formato])
        self.assertNotIn("oferta", json.loads(self.sin_oferta["json"])["extra"])

    def test_cv_en_json_y_html_con_la_forma_comun(self):
        datos_json = json.loads(self.con_oferta["json"])
        self.assertEqual((datos_json["herramienta"], datos_json["esquema"], datos_json["modulo"]), ("filtro-junior", 2, "cv"))
        self.assertTrue(all(h["id"].startswith("cv.") for h in datos_json["hallazgos"]))
        self.assertIn("cv.oferta", [h["id"] for h in datos_json["hallazgos"]])
        html = self.con_oferta["html"]
        self.assertEqual(html.count("take<b>dev</b>easy"), 1)
        self.assertEqual(sin_datos_incrustados(html).count("Tu siguiente paso") <= 1, True)

    def test_cv_malo_explica_por_que_y_como_en_cada_formato(self):
        for formato, texto in salidas(self.malo).items():
            with self.subTest(formato=formato):
                self.assertTrue(self.malo.prioridades)
                if formato in ("html", "md"):
                    self.assertIn("Cómo arreglarlo", texto)
                    self.assertIn("Por qué importa", texto)


class TestInformeDeGitHub(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.escenario = test_github.TestPerfilDeGitHub()
        cls.escenario.good = Path(cls.tmp.name, "reservas-api")
        cls.escenario.good.mkdir()
        good_repo(cls.escenario.good)
        cls.informe = modulo_github.auditar("ana", obtener=cls.escenario.obtener_falso(), clonador=cls.escenario.clonador)
        cls.salidas = salidas(cls.informe)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_cada_repo_auditado_se_pinta_con_su_nota(self):
        nota = self.informe.extra["repos"][0]["informe"].nota
        for formato in ("terminal", "html", "md"):
            with self.subTest(formato=formato):
                texto = self.salidas[formato]
                self.assertIn("reservas-api", texto)
                self.assertIn("todo-app", texto)
                self.assertIn(str(nota), texto)
                self.assertIn("más recientes", texto)
        # el repo que no se pudo clonar lo dice en vez de desaparecer
        self.assertIn("repositorio no encontrado", self.salidas["html"])

    def test_json_con_los_repos_como_informes_de_repo(self):
        datos_json = json.loads(self.salidas["json"])
        self.assertEqual((datos_json["modulo"], datos_json["esquema"]), ("github", 2))
        self.assertTrue(all(h["id"].startswith("github.") for h in datos_json["hallazgos"]))
        self.assertEqual(datos_json["extra"]["repos"][0]["informe"]["modulo"], "repo")
        self.assertEqual([c["id"] for c in datos_json["categorias"]], ["proyectos", "perfil"])

    def test_html_con_marca_y_una_sola_vez_el_siguiente_paso(self):
        html = self.salidas["html"]
        self.assertEqual(html.count("take<b>dev</b>easy"), 1)
        self.assertEqual(html.count('class="siguiente"'), 1)
        self.assertNotRegex(html, r'src=["\']https?:')
        self.assertIn("@font-face", html)


class TestInformeDeEmpresas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.object(red, "github", side_effect=test_empresas.github_falso), mock.patch.object(radar.time, "sleep"):
            cls.informe = modulo_empresas.buscar(["valencia"], ["java"], "t", max_perfiles=10)
        cls.salidas = salidas(cls.informe)

    def test_las_empresas_salen_en_los_cuatro_formatos_sin_nota(self):
        for formato, texto in self.salidas.items():
            with self.subTest(formato=formato):
                self.assertIn("Acme Labs", texto)
                self.assertIn("Nube Software", texto)
                self.assertNotIn("Tu siguiente paso", texto)
        self.assertNotIn("NOTA", self.salidas["terminal"])
        self.assertNotIn('class="ring"', self.salidas["html"])

    def test_json_sin_nota(self):
        datos_json = json.loads(self.salidas["json"])
        self.assertEqual((datos_json["modulo"], datos_json["nota"], datos_json["letra"], datos_json["esquema"]), ("empresas", -1, "", 2))
        self.assertEqual(datos_json["hallazgos"], [])
        self.assertEqual(datos_json["prioridades"], [])
        self.assertIn("Acme Labs", [e["nombre"] for e in datos_json["extra"]["empresas"]])

    def test_html_solo_tiene_coral_en_el_wordmark(self):
        html = self.salidas["html"]
        self.assertEqual(html.count("take<b>dev</b>easy"), 1)
        self.assertNotIn('class="siguiente"', html)
        self.assertNotIn("Tu siguiente paso", html)
        self.assertIn("Acme Labs", html)
        self.assertIn("linkedin.com/search", html)  # enlace de cada empresa, viene del propio análisis

    def test_no_aparece_ninguna_persona(self):
        for formato, texto in self.salidas.items():
            for usuario in ("ana", "luis", "eva", "raul", "sara", "pau", "marta"):
                with self.subTest(formato=formato, usuario=usuario):
                    self.assertIsNone(re.search(rf"\"{usuario}\"|@{usuario}\b|github\.com/{usuario}\b", texto))


if __name__ == "__main__":
    unittest.main()
