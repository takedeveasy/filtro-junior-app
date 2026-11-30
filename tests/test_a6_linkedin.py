"""A-6 (G16, G20): «Acerca de» reconoce QA y verbos de uso, «me interesa» es aprender, y los idiomas de Languages.csv cuentan como texto del perfil."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import escribir_export_linkedin

from filtro_junior.modulos.linkedin import Contexto, lectura
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo import acerca


class TestAcercaA6(unittest.TestCase):
    def test_un_rol_de_qa_con_verbos_de_uso_pasa(self):
        self.assertTrue(acerca.pasa("Configuro GitHub Actions para lanzar los tests y uso Git cada día. Soy QA junior."))
        self.assertTrue(acerca.pasa("Analista de sistemas junior. Automatizo pruebas con Selenium."))
        self.assertTrue(acerca.pasa("Tester junior con Postman y Jira."))

    def test_me_interesa_es_aprender_no_usar(self):
        self.assertFalse(acerca.pasa("Me interesa JavaScript y todo lo que se pueda hacer con él."))
        self.assertEqual(["Java"], acerca.usadas("Backend con Java. Me interesa Kotlin."))

    def test_lo_que_ya_pasaba_sigue_igual(self):
        self.assertTrue(acerca.pasa("Desarrolladora backend con Java."))
        self.assertFalse(acerca.pasa("Lenguajes: JavaScript, HTML, CSS. Frameworks: Bootstrap."))
        self.assertFalse(acerca.pasa("Estudiante de DAW. Aprendiendo Java y Spring Boot."))


class TestLanguagesEnElTexto(unittest.TestCase):
    def test_los_idiomas_forman_parte_del_texto_del_perfil(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(tmp))
        carpeta = escribir_export_linkedin(tmp / "export", sustituye={"Languages.csv": "Name,Proficiency\nEuskera,Native or bilingual proficiency\n"})
        ctx = Contexto(export=lectura.leer(carpeta))
        self.assertIn("Euskera", ctx.texto_linkedin())


if __name__ == "__main__":
    unittest.main()
