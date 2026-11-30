"""G2 (parte del texto): la nota del CV dice que mide sobre todo el formato, no la calidad del contenido."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cv import BUENO, revisar

from filtro_junior.informes import terminal
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.nucleo import datos


class TestNotaDeFormato(unittest.TestCase):
    def test_el_informe_avisa_de_que_es_nota_de_formato(self):
        informe = revisar(BUENO)
        aviso = datos.ats()["nota_formato"]
        self.assertIn(aviso, informe.avisos)
        self.assertIn("contenido", aviso)
        self.assertIn("formato", aviso)

    def test_sin_texto_no_hay_nota_ni_aviso(self):
        informe = modulo_cv.analizar(Documento("", 1, "pdf"), "cv.pdf")
        self.assertNotIn(datos.ats()["nota_formato"], informe.avisos)

    def test_el_aviso_sale_en_la_terminal(self):
        texto = terminal.renderizar(revisar(BUENO), terminal.Color(False))
        self.assertIn(datos.ats()["nota_formato"][:40], texto)


if __name__ == "__main__":
    unittest.main()
