"""«Tus líneas, una a una»: la sombra de viñetas en el CV y en LinkedIn. Sale en el informe y no mueve la nota."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import escribir_export_linkedin
from test_cv import BUENO, MALO, revisar

from filtro_junior.informes import html as informe_html
from filtro_junior.informes import json as informe_json
from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import linkedin as modulo_linkedin
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo import datos

TITULO = datos.inteligencia()["informe_vinetas"]["titulo"]
FLOJO = BUENO.replace("• 24 tests y CI en cada PR; PostgreSQL impide las reservas solapadas.", "• Hice cosas variadas relacionadas con el proyecto en general.")


class TestVinetasEnElCV(unittest.TestCase):
    def test_el_cv_guarda_sus_lineas_puntuadas(self):
        v = revisar(BUENO).extra["vinetas"]
        self.assertGreaterEqual(v["total"], 3)
        self.assertTrue(0.0 <= v["media"] <= 1.0)
        self.assertEqual(sorted(x["puntos"] for x in v["lineas"]), [x["puntos"] for x in v["lineas"]])   # de la más floja a la mejor

    def test_la_seccion_sale_en_markdown_y_html_con_la_linea_floja(self):
        informe = revisar(FLOJO)
        for salida in (informe_md.renderizar(informe), informe_html.renderizar(informe)):
            self.assertIn(TITULO, salida)
            self.assertIn("Hice cosas variadas", salida)

    def test_sin_el_interruptor_no_hay_seccion_ni_extra(self):
        informe = revisar(FLOJO)
        informe.extra.pop("vinetas")
        self.assertNotIn(TITULO, informe_md.renderizar(informe))

    def test_la_sombra_no_mueve_la_nota(self):
        for texto in (BUENO, MALO, FLOJO):
            informe = revisar(texto)
            sin = revisar(texto)
            sin.extra.pop("vinetas", None)
            self.assertEqual(informe.nota, sin.nota)

    def test_el_json_no_lleva_las_lineas_del_cv_salvo_que_se_pida(self):
        informe = revisar(FLOJO)
        self.assertNotIn("vinetas", json.loads(informe_json.renderizar(informe))["extra"])
        self.assertIn("vinetas", json.loads(informe_json.renderizar(informe, incluir_texto=True))["extra"])


class TestVinetasEnLinkedIn(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def test_puestos_y_acerca_de_se_puntuan_y_salen_en_el_informe(self):
        posiciones = ("Company Name,Title,Description,Started On\n"
                      "\"Acme\",\"Desarrolladora\",\"Hice tareas variadas de desarrollo en el equipo. Desarrollé una API con Spring Boot que atiende 2.000 peticiones.\",Jan 2025\n")
        informe = modulo_linkedin.analizar_ruta(escribir_export_linkedin(self.tmp / "e", sustituye={"Positions.csv": posiciones}))
        v = informe.extra["vinetas"]
        self.assertGreaterEqual(v["total"], 2)
        md = informe_md.renderizar(informe)
        self.assertIn(TITULO, md)
        self.assertIn("Hice tareas variadas", md)

    def test_una_frase_de_presentacion_no_sale_como_linea_floja(self):
        posiciones = ("Company Name,Title,Description,Started On\n"
                      "\"Acme\",\"Desarrolladora\",\"Desarrolladora backend junior. Hice tareas variadas de desarrollo en el equipo.\",Jan 2025\n")
        informe = modulo_linkedin.analizar_ruta(escribir_export_linkedin(self.tmp / "e", sustituye={"Positions.csv": posiciones}))
        md = informe_md.renderizar(informe)
        self.assertIn("Hice tareas variadas", md)
        self.assertNotIn("«Desarrolladora backend junior.»", md)

    def test_la_nota_de_linkedin_no_cambia(self):
        carpeta = escribir_export_linkedin(self.tmp / "e")
        informe = modulo_linkedin.analizar_ruta(carpeta)
        notas = informe.nota
        informe.extra.pop("vinetas", None)
        self.assertEqual(notas, informe.nota)


if __name__ == "__main__":
    unittest.main()
