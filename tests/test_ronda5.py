"""Quinta ronda de pruebas (F6): una oferta vacía no se acepta y los contadores no dicen «1 palabras»."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixtures import good_repo

from filtro_junior import cli
from filtro_junior.informes import comun
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo.modelo import Informe


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue() + error.getvalue()


class TestOfertaVacia(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))
        self.vacia = self.tmp / "oferta.txt"
        self.vacia.write_text("  \n\n", encoding="utf-8")

    def test_leer_una_oferta_pasada_vacia_es_un_error(self):
        with self.assertRaises(modulo_cv.ErrorCV) as ctx:
            modulo_cv.leer_oferta_pasada(str(self.vacia))
        self.assertIn("vacía", str(ctx.exception))
        self.assertEqual("  \n\n", modulo_cv.leer_oferta(str(self.vacia)))      # el plan la sigue leyendo igual: no cambia sus notas

    def test_entrevista_con_una_oferta_vacia_para_con_un_error(self):
        repo = self.tmp / "repo"
        repo.mkdir()
        good_repo(repo)
        codigo, texto = ejecutar("entrevista", str(repo), "--oferta", str(self.vacia), "--sin-informe")
        self.assertNotEqual(0, codigo)
        self.assertIn("vacía", texto)

    def test_oferta_con_una_oferta_vacia_para_con_un_error(self):
        codigo, texto = ejecutar("oferta", str(self.vacia))
        self.assertNotEqual(0, codigo)
        self.assertIn("vacía", texto)


class TestContadores(unittest.TestCase):
    def test_una_palabra_y_un_commit_van_en_singular(self):
        cv = Informe("cv", "cv.txt", 50, 50, "C", "", "", [], [], extra={"formato": "txt", "palabras": 1})
        self.assertTrue(comun.meta(cv)[0].endswith("1 palabra"), comun.meta(cv))
        repo = Informe("repo", "r", 50, 50, "C", "", "", [], [], extra={"archivos": 1, "commits": 1})
        self.assertIn("1 archivo · 1 commit", comun.meta(repo))


if __name__ == "__main__":
    unittest.main()
