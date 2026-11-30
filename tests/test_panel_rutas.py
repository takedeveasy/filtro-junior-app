"""El panel encuentra un repo de la lista aunque la ruta llegue escrita de otra forma: relativa, con «..» o con el nombre corto de Windows."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.panel.acciones import Acciones


class TestRepoDeLaLista(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "pistalibre"
        self.repo.mkdir()
        self.c = SimpleNamespace(repos=[str(self.repo.resolve()), "https://github.com/ana/x"])

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def buscar(self, valor):
        return Acciones._repo_de_la_lista(self.c, valor)

    def test_misma_ruta_con_otras_barras_o_con_dos_puntos(self):
        self.assertEqual(self.c.repos[0], self.buscar(str(self.repo / ".." / "pistalibre")))
        self.assertEqual(self.c.repos[0], self.buscar(str(self.repo.resolve()).replace("\\", "/")))

    def test_ruta_relativa(self):
        antes = os.getcwd()
        os.chdir(self.tmp)
        try:
            self.assertEqual(self.c.repos[0], self.buscar("pistalibre"))
        finally:
            os.chdir(antes)

    @unittest.skipUnless(sys.platform == "win32", "nombres cortos 8.3 solo en Windows")
    def test_nombre_corto_de_windows(self):
        import ctypes
        largo = ctypes.create_unicode_buffer(32768)
        n = ctypes.windll.kernel32.GetShortPathNameW(str(self.repo.resolve()), largo, len(largo))
        corto = largo.value if n else str(self.repo)
        self.assertEqual(self.c.repos[0], self.buscar(corto))

    def test_otra_carpeta_y_url_desconocida_no_estan(self):
        self.assertIsNone(self.buscar(str(self.tmp / "otra")))
        self.assertIsNone(self.buscar("https://github.com/ana/y"))
        self.assertEqual("https://github.com/ana/x", self.buscar("https://github.com/ana/x"))


if __name__ == "__main__":
    unittest.main()
