"""3.8: el modelo entrenado puntúa cv.pruebas y linkedin.titular (docs/PLAN-INTELIGENCIA.md)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos.cv.lectura import leer
from filtro_junior.nucleo import clasificador, datos

PLANTILLAS = Path(__file__).resolve().parents[1] / "plantillas"


class TestClasificadorPuntua(unittest.TestCase):
    def test_interruptores(self):
        ajustes = datos.inteligencia()
        self.assertTrue(ajustes["puntua"]["clasificador"])
        self.assertEqual(ajustes["clasificador"]["peso_en_pruebas"], 0.5)
        self.assertEqual(ajustes["clasificador"]["peso_en_titular"], 0.5)

    def test_las_plantillas_de_cv_siguen_en_lo_mas_alto(self):
        """Condición del plan: si el modelo las baja, se mejora la plantilla, no el analizador."""
        for plantilla in sorted(PLANTILLAS.glob("*.docx")):
            with self.subTest(plantilla.name):
                self.assertGreaterEqual(modulo_cv.analizar(leer(plantilla), plantilla.name).nota, 98)

    def test_un_logro_con_cifra_puntua_mas_que_una_frase_hecha(self):
        logro = clasificador.puntuar("vineta", "Reduje de 1,8 s a 220 ms la búsqueda con índices y una consulta reescrita (medido con EXPLAIN).")
        hueca = clasificador.puntuar("vineta", "Responsable y proactivo, con muchas ganas de aprender y trabajar en equipo.")
        self.assertGreater(logro, hueca)


if __name__ == "__main__":
    unittest.main()
