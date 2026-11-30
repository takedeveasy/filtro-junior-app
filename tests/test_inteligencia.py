"""Los interruptores de los analizadores de inteligencia sin IA (datos/inteligencia.json)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import datos


class TestInteligencia(unittest.TestCase):
    def test_carga_y_tiene_la_forma_esperada(self):
        d = datos.inteligencia()
        self.assertEqual(1, d["esquema"])
        self.assertTrue(set(d["puntua"]) <= set(d["sombra"]))
        for valor in list(d["sombra"].values()) + list(d["puntua"].values()):
            self.assertIsInstance(valor, bool)

    def test_hasta_una_activacion_aprobada_nada_puntua(self):
        # Se cambia solo en 1.9, 2.6, 3.8 y A.5, con el visto bueno de takedeveasy y la huella regenerada en su propio commit.
        # A.5 (docs/PLAN-ACERCA.md), aprobada el 7-11-2026: la regla de «Acerca de» puntúa dentro de linkedin.acerca-de.
        self.assertEqual({"acerca_regla", "codigo", "vinetas", "afinidades", "clasificador"}, {k for k, v in datos.inteligencia()["puntua"].items() if v})


if __name__ == "__main__":
    unittest.main()
