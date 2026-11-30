"""Sombra del clasificador (3.7): la nota del modelo viaja en `extra` y elige las líneas flojas del informe, sin mover ninguna nota."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import escribir_export_linkedin
from test_cv import BUENO, MALO, revisar

from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import linkedin as modulo_linkedin
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo import datos

FLOJO = BUENO.replace("• 24 tests y CI en cada PR; PostgreSQL impide las reservas solapadas.", "• Hice cosas variadas relacionadas con el proyecto en general.")


class TestSombraEnElCV(unittest.TestCase):
    def test_cada_linea_lleva_la_nota_del_modelo(self):
        for x in revisar(BUENO).extra["vinetas"]["lineas"]:
            self.assertIsNotNone(x["modelo"])
            self.assertTrue(0.0 <= x["modelo"] <= 1.0)

    def test_la_linea_floja_sale_en_el_informe(self):
        md = informe_md.renderizar(revisar(FLOJO))
        self.assertIn(datos.inteligencia()["informe_vinetas"]["titulo"], md)
        self.assertIn("Hice cosas variadas", md)

    def test_una_linea_floja_sin_nada_que_le_falte_lleva_igualmente_un_consejo(self):
        informe = revisar(BUENO)
        lineas = informe.extra["vinetas"]["lineas"]
        completa = lineas[-1]
        completa.update(modelo=0.1, falta=[], propuesta="")     # cumple las cuatro reglas, pero el modelo la ve floja
        md = informe_md.renderizar(informe)
        self.assertIn(datos.inteligencia()["informe_vinetas"]["sin_propuesta"], md)

    def test_quitar_el_modelo_no_cambia_la_nota(self):
        for texto in (BUENO, MALO, FLOJO):
            informe = revisar(texto)
            for x in informe.extra.get("vinetas", {}).get("lineas", []):
                x["modelo"] = None
            self.assertEqual(revisar(texto).nota, informe.nota)


class TestSombraEnLinkedIn(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def test_titular_y_acerca_llevan_su_nota_y_las_frases_salen_en_el_informe(self):
        perfil = "First Name,Last Name,Headline,Summary\nAna,Ruiz,\"Desarrolladora junior | Busco nuevos retos\",\"Soy una persona proactiva con ganas de crecer profesionalmente.\"\n"
        informe = modulo_linkedin.analizar_ruta(escribir_export_linkedin(self.tmp / "e", sustituye={"Profile.csv": perfil}))
        self.assertLess(informe.extra["modelo"]["titular"], 0.5)
        self.assertNotIn("acerca", informe.extra["modelo"])       # A.6: el «Acerca de» lo juzga la regla validada, no el modelo
        md = informe_md.renderizar(informe)
        self.assertIn(datos.inteligencia()["informe_frases"]["titulo"], md)
        self.assertIn("«busco nuevos retos»", md)

    def test_un_titular_concreto_puntua_alto_y_no_tiene_frases(self):
        perfil = "First Name,Last Name,Headline,Summary\nAna,Ruiz,\"Desarrolladora backend junior · Java y Spring Boot\",\"\"\n"
        informe = modulo_linkedin.analizar_ruta(escribir_export_linkedin(self.tmp / "e", sustituye={"Profile.csv": perfil}))
        self.assertGreaterEqual(informe.extra["modelo"]["titular"], 0.5)
        self.assertNotIn("frases_que_restan", informe.extra)


if __name__ == "__main__":
    unittest.main()
