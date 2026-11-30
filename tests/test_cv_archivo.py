"""A-7 (G19): el nombre del CV acepta sufijos de versión y no pide .pdf/.docx a un .md o .txt."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cv import BUENO, regla, revisar

from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos.cv.lectura import Documento


class TestNombreDeArchivo(unittest.TestCase):
    def test_sufijos_de_version_son_validos(self):
        for nombre in ("Lucia-Ramos-CV.pdf", "Lucia-Ramos-CV-v2.pdf", "Lucia-Ramos-CV-final.pdf", "Lucia-Ramos-CV_2026.pdf",
                       "Lucia-Ramos-CV-2026-v3.docx"):
            with self.subTest(nombre=nombre):
                self.assertEqual("ok", regla(revisar(BUENO, nombre), "archivo").estado)

    def test_un_nombre_sin_nombre_ni_cv_sigue_avisando(self):
        for nombre in ("cv final2.pdf", "CV.pdf", "documento.pdf", "Lucia-Ramos-CVs.pdf"):
            with self.subTest(nombre=nombre):
                self.assertEqual("parcial", regla(revisar(BUENO, nombre), "archivo").estado)

    def test_un_md_o_txt_con_el_nombre_correcto_no_pide_pdf(self):
        for nombre in ("Lucia-Ramos-CV.md", "Lucia-Ramos-CV-v2.txt"):
            with self.subTest(nombre=nombre):
                informe = modulo_cv.analizar(Documento(BUENO, None, "txt"), nombre)
                self.assertEqual("ok", regla(informe, "archivo").estado)


if __name__ == "__main__":
    unittest.main()
