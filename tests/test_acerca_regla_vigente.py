"""Plan de «Acerca de» (docs/PLAN-ACERCA.md), tarea R.4: la regla vigente queda congelada antes de medirla en el lote ciego de R.5.

Sustituye a la de A.0 (tests/test_acerca_regla.py, que se conserva como registro). Si este test falla porque alguien cambió la regla,
el lote de R.5 ya no es ciego: hay que rehacerlo, no cambiar el test. Los casos son sintéticos.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import acerca, datos


class TestReglaAcercaVigente(unittest.TestCase):
    def test_parametros_de_la_fecha_de_congelacion(self):
        v = datos.inteligencia()["acerca_regla"]["vigente"]
        self.assertEqual("2026-11-07", v["congelada"])
        self.assertEqual(1, v["usadas_minimas"])
        self.assertTrue(v["exige_rol_o_uso"])

    def test_una_tecnologia_con_rol_basta(self):
        self.assertTrue(acerca.pasa("Desarrolladora backend con Java."))
        self.assertTrue(acerca.pasa("Junior Software Engineer | Laravel | Vue.js"))
        self.assertTrue(acerca.pasa("I build web apps with React and TypeScript."))

    def test_aprender_no_es_usar(self):
        self.assertFalse(acerca.pasa("🌱 I'm currently learning React and Python - 👯 Looking to collaborate"))
        self.assertFalse(acerca.pasa("Estudiante de DAW. Aprendiendo Java y Spring Boot."))
        self.assertEqual(["Java"], acerca.usadas("Backend con Java. Aprendiendo Kotlin."))

    def test_relleno_sin_rol_ni_uso(self):
        self.assertFalse(acerca.pasa("Lenguajes: JavaScript, HTML, CSS. Frameworks: Bootstrap."))

    def test_sin_tecnologia_con_nombre(self):
        self.assertFalse(acerca.pasa("Desarrollador Full Stack apasionado por la tecnología y el aprendizaje continuo."))
        self.assertFalse(acerca.pasa("Frontend developer focused on clean, responsive web experiences."))

    def test_texto_vacio(self):
        self.assertEqual([], acerca.usadas(""))
        self.assertFalse(acerca.pasa(""))


if __name__ == "__main__":
    unittest.main()
