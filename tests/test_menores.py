"""Pequeños arreglos: la carta se lee sin Markdown en el panel y --ciudad se acumula."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior import cli
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.panel.acciones import texto_legible
from filtro_junior.plan import candidatura as cand

CARTA = Path(__file__).resolve().parents[1] / "plantillas" / "carta-presentacion.md"


class TestMenores(unittest.TestCase):
    def test_la_carta_no_enseña_signos_de_markdown(self):
        texto = texto_legible(CARTA.read_text(encoding="utf-8"))
        for signo in ("**", "## ", "```", "> "):
            self.assertNotIn(signo, texto)
        self.assertTrue(texto.startswith("CARTA DE PRESENTACIÓN"))

    def test_listas_y_casillas(self):
        self.assertEqual(texto_legible("- uno\n- [ ] dos\n1. tres"), "• uno\n☐ dos\n1. tres")

    def test_ciudad_repetida_se_acumula(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(tmp))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            cli.main(["inicio", "--no-interactivo", "--carpeta", str(tmp / "mi-candidatura"), "--nombre", "Ana", "--ciudad", "Valencia", "--ciudad", "Madrid"])
        c = cand.leer(tmp / "mi-candidatura")
        self.assertEqual(c.ciudades(), ["Valencia", "Madrid"])


if __name__ == "__main__":
    unittest.main()


class TestInicioH6(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def test_h6_la_entrada_redirigida_se_lee_en_utf8(self):
        entrada = io.TextIOWrapper(io.BytesIO("Lucía\n".encode("utf-8")), encoding="cp1252")
        with mock.patch.object(sys, "stdin", entrada):
            cli._utf8_streams()
            self.assertEqual("Lucía", sys.stdin.readline().strip())

    def test_h6_cv_propone_nombre_ciudad_y_stack(self):
        from filtro_junior.plan import inicio
        cvs = self.tmp / "cv.txt"
        cvs.write_text("Lucía Ramos García\nValencia · lucia@correo.com\n\nBackend junior con Python, Django y PostgreSQL.\n", encoding="utf-8")
        base = inicio.valores_por_defecto(self.tmp / "mi-candidatura")
        propuesta = inicio.propuesta_desde_cv(base, cvs)
        self.assertEqual("Lucía Ramos García", propuesta.nombre)
        self.assertEqual("Valencia", propuesta.ciudad)
        self.assertIn("Python", propuesta.stack)
        self.assertIn("Django", propuesta.stack)

    def test_h6_no_pisa_lo_que_ya_hay_y_un_cv_ilegible_no_falla(self):
        from filtro_junior.plan import inicio
        cvs = self.tmp / "cv.txt"
        cvs.write_text("Lucía Ramos García\nValencia\nPython\n", encoding="utf-8")
        base = inicio.valores_por_defecto(self.tmp / "mi-candidatura")
        base.nombre, base.ciudad = "Otra", "Madrid"
        propuesta = inicio.propuesta_desde_cv(base, cvs)
        self.assertEqual(("Otra", "Madrid"), (propuesta.nombre, propuesta.ciudad))
        self.assertIs(base, inicio.propuesta_desde_cv(base, self.tmp / "no-existe.pdf"))
