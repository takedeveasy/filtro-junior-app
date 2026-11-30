"""Plan de «Acerca de» (docs/PLAN-ACERCA.md), tarea A.0: la regla queda congelada antes de medirla en un lote ciego nuevo.

Si este test falla porque alguien cambió el umbral, el lote de A.2 ya no es ciego: hay que rehacerlo, no cambiar el test.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import datos, vinetas


class TestReglaAcercaCongelada(unittest.TestCase):
    def test_el_umbral_es_el_de_la_fecha_de_congelacion(self):
        regla = datos.inteligencia()["acerca_regla"]
        self.assertEqual(2, regla["tecnologias_minimas"])
        self.assertEqual("2026-11-06", regla["congelada"])

    def test_el_detector_distingue_tecnologias_con_nombre_de_palabras_genericas(self):
        generico = vinetas.analizar("Soy desarrollador full stack, frontend y backend, con web y programación")
        concreto = vinetas.analizar("Trabajo con Java, Spring Boot y PostgreSQL")
        minimas = datos.inteligencia()["acerca_regla"]["tecnologias_minimas"]
        self.assertLess(len(generico.tecnologias), minimas)
        self.assertGreaterEqual(len(concreto.tecnologias), minimas)


if __name__ == "__main__":
    unittest.main()
