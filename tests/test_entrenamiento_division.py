"""Herramientas de entrenamiento: división por plantilla sin fugas y acuerdo entre etiquetadores."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "entrenamiento"))

import acuerdo
import division


class TestDivision(unittest.TestCase):
    def test_lo_propio_va_siempre_a_evaluacion_y_se_respeta_la_particion(self):
        self.assertTrue(division.es_evaluacion({"texto": "x", "origen": "propio", "particion": "entreno"}))
        self.assertFalse(division.es_evaluacion({"texto": "x", "particion": "entreno"}))
        self.assertTrue(division.es_evaluacion({"texto": "x", "particion": "evaluacion"}))
        self.assertEqual(division.es_evaluacion("hola"), division.es_evaluacion({"texto": "hola"}))

    def test_las_casi_copias_de_evaluacion_no_entran_al_entreno(self):
        entreno, evaluacion = division.dividir([
            {"texto": "Hice 24 tests con JUnit.", "particion": "evaluacion"},
            {"texto": "Hice 60 tests con JUnit", "particion": "entreno"},
            {"texto": "Otra cosa distinta", "particion": "entreno"}])
        self.assertEqual(["Otra cosa distinta"], [f["texto"] for f in entreno])
        self.assertEqual(1, len(evaluacion))


class TestAcuerdo(unittest.TestCase):
    def test_kappa(self):
        self.assertEqual(1.0, acuerdo.kappa([0, 1, 2, 3], [0, 1, 2, 3], range(4), True))
        self.assertLess(acuerdo.kappa([0, 1, 2, 3], [3, 2, 1, 0], range(4), True), 0)
        self.assertIsNone(acuerdo.kappa([], [], range(4), True))


if __name__ == "__main__":
    unittest.main()
