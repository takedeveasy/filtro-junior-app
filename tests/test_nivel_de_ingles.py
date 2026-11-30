"""El nivel de inglés se lee solo del texto que habla del inglés (revisión del PR #6)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.oferta.encaje import fragmento_de_ingles, nivel_de_ingles


def nivel(texto: str) -> int:
    return nivel_de_ingles(fragmento_de_ingles(texto))


class TestNivelDeIngles(unittest.TestCase):
    def test_el_nivel_de_otro_idioma_no_es_el_del_ingles(self):
        self.assertEqual(nivel("Español nativo, Inglés B1"), 3)
        self.assertEqual(nivel("Spanish: native · English: B2 (Cambridge First)"), 4)
        self.assertEqual(nivel("Español e inglés: B2; francés nativo"), 4)

    def test_una_palabra_de_nivel_lejos_del_ingles_no_cuenta(self):
        self.assertEqual(nivel("Entorno de alto rendimiento, inglés"), 0)
        self.assertEqual(nivel("Equipo profesional y cercano. Se valora inglés"), 0)

    def test_lo_que_si_dice_el_nivel_del_ingles(self):
        self.assertEqual(nivel("Inglés fluido"), 5)
        self.assertEqual(nivel("Nivel alto de inglés"), 5)
        self.assertEqual(nivel("English: native"), 6)
        self.assertEqual(nivel("Inglés B2 (Cambridge First)"), 4)

    def test_sin_mencion_del_ingles_no_hay_nivel(self):
        self.assertEqual(nivel("Español nativo"), 0)


if __name__ == "__main__":
    unittest.main()


class TestCoberturaDelIngles(unittest.TestCase):
    """«Fluent» con un B2 solo se nombra; con un C1 (o más) se cubre."""

    def estado(self, nivel_del_cv: int) -> str:
        from filtro_junior.modulos.oferta.encaje import EvidenciaCV, cubrir
        from filtro_junior.modulos.oferta.requisitos import clasificar
        requisito = clasificar("Requisitos\n- Fluent English")[0]
        return cubrir(requisito, EvidenciaCV(niveles={"Inglés": "nombrado"}, nivel_ingles=nivel_del_cv)).estado

    def test_b2_solo_nombra_y_c1_cubre(self):
        self.assertEqual(self.estado(4), "nombrado")
        self.assertEqual(self.estado(5), "demostrado")
        self.assertEqual(self.estado(6), "demostrado")
