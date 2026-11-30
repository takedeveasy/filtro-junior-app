"""G-15 (G32): con un `pdftotext` anterior a la versión mínima se prefiere pypdf, y si no está se avisa de la versión."""
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cv import BUENO

from filtro_junior.modulos import cv as modulo_cv


def pypdf_falso():
    falso = types.ModuleType("pypdf")

    class Pagina:
        def extract_text(self, **kw):
            return "texto de pypdf " + BUENO

    class PdfReader:
        def __init__(self, ruta):
            self.pages = [Pagina()]

    falso.PdfReader = PdfReader
    return falso


def ejecutar_falso(version):
    def ejecutar(orden, *a, **kw):
        if orden[:2] == ["pdftotext", "-v"]:
            return subprocess.CompletedProcess(orden, 0, stdout="", stderr=f"pdftotext version {version}\nCopyright 1996-2017 Glyph & Cog, LLC\n")
        return subprocess.CompletedProcess(orden, 0, stdout="texto de pdftotext " + BUENO, stderr="")
    return ejecutar


class TestPdftotextAntiguo(unittest.TestCase):
    def leer(self, version, con_pypdf):
        modulos = {"pypdf": pypdf_falso() if con_pypdf else None}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "Lucia-Ramos-CV.pdf")
            p.write_bytes(b"%PDF-1.4\n")
            with mock.patch("shutil.which", side_effect=lambda n: "/usr/bin/pdftotext" if n == "pdftotext" else None), \
                    mock.patch("subprocess.run", ejecutar_falso(version)), mock.patch.dict(sys.modules, modulos):
                return modulo_cv.leer(p)

    def test_con_pdftotext_antiguo_y_pypdf_se_lee_con_pypdf(self):
        self.assertIn("texto de pypdf", self.leer("4.00", True).texto)

    def test_con_pdftotext_antiguo_sin_pypdf_se_lee_y_se_avisa_de_la_version(self):
        doc = self.leer("4.00", False)
        self.assertIn("texto de pdftotext", doc.texto)
        self.assertTrue([a for a in doc.avisos if "4.00" in a and "pdftotext" in a], doc.avisos)

    def test_con_pdftotext_reciente_se_usa_y_no_se_avisa(self):
        doc = self.leer("24.02.0", True)
        self.assertIn("texto de pdftotext", doc.texto)
        self.assertEqual([], [a for a in doc.avisos if "pdftotext" in a])


if __name__ == "__main__":
    unittest.main()
