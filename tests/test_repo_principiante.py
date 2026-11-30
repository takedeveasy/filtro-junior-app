"""D8 (en sombra): `filtro repo` anota si el repo es de principiante, sin ocultar consejos ni cambiar la nota."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import w

from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.repo import principiante
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar


class TestPrincipiante(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def repo(self, **archivos):
        ruta = self.tmp / "web"
        w(ruta, "README.md", "# web\n")
        for nombre, texto in archivos.items():
            w(ruta, nombre.replace("__", "/").replace("_punto_", "."), texto)
        return cargar(str(ruta))

    def test_una_pagina_suelta_es_de_principiante_y_oculta_ci_y_adr(self):
        r = principiante.evaluar(self.repo(index_punto_html="<html></html>\n", style_punto_css="body{}\n"))
        self.assertTrue(r["es"])
        self.assertEqual(["repo.ci", "repo.ci-tests", "repo.decisiones"], r["consejos_que_se_ocultarian"])

    def test_con_manifiesto_o_con_tests_no_lo_es(self):
        self.assertFalse(principiante.evaluar(self.repo(package_punto_json="{}\n"))["es"])
        con_tests = principiante.evaluar(self.repo(index_punto_html="<html></html>\n", tests__test_a_punto_py="x = 1\n"))
        self.assertFalse(con_tests["es"])
        self.assertEqual([], con_tests["consejos_que_se_ocultarian"])

    def test_un_repo_grande_no_lo_es(self):
        archivos = {f"pagina{i}_punto_html": "<html></html>\n" for i in range(45)}
        self.assertFalse(principiante.evaluar(self.repo(**archivos))["es"])

    def test_va_a_extra_y_no_cambia_la_nota_ni_oculta_hallazgos(self):
        r = self.repo(index_punto_html="<html></html>\n")
        informe = modulo_repo.auditar(r)
        self.assertTrue(informe.extra["principiante"]["es"])
        ids = {h.id for h in informe.hallazgos}
        self.assertTrue({"repo.ci", "repo.ci-tests", "repo.decisiones"} <= ids)


if __name__ == "__main__":
    unittest.main()
