"""Plan de «Acerca de» (docs/PLAN-ACERCA.md), tarea A.3: la regla vigente viaja en `extra["acerca"]["regla"]` y sale en el informe de LinkedIn,
sin peso: `linkedin.acerca-de` y la nota no cambian. Casos sintéticos."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import escribir_export_linkedin

from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import linkedin as modulo_linkedin
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo import datos

TEXTOS = datos.inteligencia()["informe_acerca_regla"]


def perfil(acerca: str) -> str:
    return 'First Name,Last Name,Headline,Summary\nAna,Ruiz,"Desarrolladora backend junior · Java","' + acerca.replace('"', '""') + '"\n'


class TestAcercaEnSombra(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def analizar(self, acerca: str):
        return modulo_linkedin.analizar_ruta(escribir_export_linkedin(self.tmp / "e", sustituye={"Profile.csv": perfil(acerca)}))

    def test_con_tecnologias_usadas_pasa_y_lo_dice(self):
        informe = self.analizar("Desarrolladora backend junior. Trabajo con Java, Spring Boot y PostgreSQL en mis proyectos.")
        regla = informe.extra["acerca"]["regla"]
        self.assertTrue(regla["pasa"])
        self.assertEqual(["Java", "Spring Boot", "PostgreSQL"], regla["tecnologias"])
        md = informe_md.renderizar(informe)
        self.assertIn(TEXTOS["titulo"], md)
        self.assertIn("Java, Spring Boot, PostgreSQL", md)
        pie = TEXTOS["pie_puntua"] if datos.inteligencia()["puntua"].get("acerca_regla") else TEXTOS["pie"]
        self.assertIn(pie, md)

    def test_full_stack_sin_tecnologias_no_pasa(self):
        informe = self.analizar("Desarrollador Full Stack apasionado por la tecnología, el frontend y el backend.")
        regla = informe.extra["acerca"]["regla"]
        self.assertFalse(regla["pasa"])
        self.assertEqual([], regla["tecnologias"])
        self.assertIn(TEXTOS["sin_tecnologias"], informe_md.renderizar(informe))

    def test_en_ingles_solo_aprendiendo(self):
        informe = self.analizar("Computer science student. I'm currently learning React and Python.")
        regla = informe.extra["acerca"]["regla"]
        self.assertFalse(regla["pasa"])
        self.assertEqual(["Python", "React"], sorted(regla["aprendiendo"]))
        self.assertIn("Solo nombras lo que estás aprendiendo", informe_md.renderizar(informe))

    def test_lista_sin_rol_ni_uso(self):
        informe = self.analizar("Mis tecnologías favoritas. Lenguajes: Python, JavaScript. Bases: PostgreSQL.")
        regla = informe.extra["acerca"]["regla"]
        self.assertFalse(regla["pasa"])
        self.assertIn("pero no dices qué haces con ellas", informe_md.renderizar(informe))

    def test_sin_acerca_de_no_hay_seccion(self):
        informe = self.analizar("")
        self.assertNotIn("acerca", informe.extra)
        self.assertNotIn(TEXTOS["titulo"], informe_md.renderizar(informe))

    def test_la_nota_no_cambia_con_la_sombra_apagada(self):
        texto = "Desarrolladora backend junior. Trabajo con Java y Spring Boot."
        encendida = self.analizar(texto)
        sombra = {**datos.inteligencia()["sombra"], "acerca_regla": False}
        with mock.patch.dict(datos.inteligencia(), {"sombra": sombra}):
            apagada = modulo_linkedin.analizar_ruta(escribir_export_linkedin(self.tmp / "f", sustituye={"Profile.csv": perfil(texto)}))
        self.assertNotIn("acerca", apagada.extra)
        self.assertEqual(encendida.nota, apagada.nota)
        self.assertEqual([h.id for h in encendida.hallazgos], [h.id for h in apagada.hallazgos])


if __name__ == "__main__":
    unittest.main()
