"""Plan de «Acerca de» (docs/PLAN-ACERCA.md), tarea R.2: lo que el detector general cuenta pero en un «Acerca de» no es una tecnología con nombre."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import acerca


class TestFiltroAcerca(unittest.TestCase):
    def test_testing_suelto_no_cuenta(self):
        self.assertNotIn("Testing", acerca.tecnologias("QA en formación: learning, testing and breaking software"))
        self.assertNotIn("Testing", acerca.tecnologias("Me gusta el testing y aprender cada día"))

    def test_un_metodo_comprobable_si_cuenta(self):
        self.assertIn("Testing", acerca.tecnologias("Escribo tests de integración con JUnit para mis APIs"))
        self.assertIn("Testing", acerca.tecnologias("I write unit tests for every endpoint"))
        self.assertIn("JUnit", acerca.tecnologias("Escribo tests de integración con JUnit para mis APIs"))

    def test_metodologias_agiles_no_cuentan(self):
        self.assertEqual([], acerca.tecnologias("Desarrollador junior con experiencia en metodologías ágiles"))
        self.assertEqual([], acerca.tecnologias("Agile and Scrum enthusiast"))

    def test_un_idioma_no_es_una_tecnologia(self):
        self.assertEqual([], acerca.tecnologias("Estudiante de DAW con nivel de inglés B2"))

    def test_github_a_secas_es_la_plataforma_del_perfil(self):
        self.assertEqual([], acerca.tecnologias("¡Bienvenida a mi perfil de GitHub!"))
        self.assertIn("Git", acerca.tecnologias("Trabajo con Git y ramas por funcionalidad"))
        self.assertIn("Git", acerca.tecnologias("Despliego con GitHub Actions"))

    def test_la_regla_usa_el_filtro(self):
        self.assertFalse(acerca.pasa("Trabajo con metodologías ágiles y testing"))
        self.assertTrue(acerca.pasa("Backend con Java y Spring Boot, y tests de integración"))

    def test_texto_vacio(self):
        self.assertEqual([], acerca.tecnologias(""))
        self.assertFalse(acerca.pasa(""))


if __name__ == "__main__":
    unittest.main()
