"""«Lo que vería un tech lead en tu código»: la sección sale en el HTML y el Markdown del repo, sin errores ni frases vacías."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.informes import html as informe_html
from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar
from filtro_junior.nucleo import datos

CORPUS = Path(__file__).resolve().parent / "corpus_agentes"
TITULO = datos.inteligencia()["informe_codigo"]["titulo"]
HUECO = re.compile(r"\{[a-z_]+\}|\bNone\b|\bnan\b")


class TestInformeDeCodigo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.informes = {}
        for carpeta in sorted(CORPUS.iterdir()):
            shutil.copytree(carpeta, cls.tmp / carpeta.name)
            cls.informes[carpeta.name] = modulo_repo.auditar(cargar(str(cls.tmp / carpeta.name)))

    @classmethod
    def tearDownClass(cls):
        borrar_temporal(Path(cls.tmp))

    def test_los_37_repos_generan_html_y_markdown_sin_errores(self):
        self.assertGreaterEqual(len(self.informes), 30)
        for nombre, informe in self.informes.items():
            with self.subTest(nombre):
                self.assertIn("codigo", informe.extra)
                self.assertTrue(informe_html.renderizar(informe))
                self.assertTrue(informe_md.renderizar(informe))

    def test_la_seccion_sale_en_algunos_repos_y_nunca_con_huecos(self):
        con_seccion = 0
        for nombre, informe in self.informes.items():
            with self.subTest(nombre):
                md = informe_md.renderizar(informe)
                if TITULO not in md:
                    continue
                con_seccion += 1
                seccion = md.split(TITULO, 1)[1].split("\n## ", 1)[0]
                self.assertIsNone(HUECO.search(seccion), seccion)
                self.assertIn(TITULO, informe_html.renderizar(informe))
                for linea in seccion.splitlines():
                    if linea.startswith("- "):
                        self.assertGreater(len(linea), 30, linea)
        self.assertGreater(con_seccion, 2, "el análisis debería encontrar algo que contar en bastantes repos del corpus")

    def test_sin_el_interruptor_no_hay_seccion(self):
        informe = next(iter(self.informes.values()))
        sin = type(informe)(**{**informe.__dict__, "extra": {k: v for k, v in informe.extra.items() if k != "codigo"}})
        self.assertNotIn(TITULO, informe_md.renderizar(sin))


class TestRecuentosCompletos(unittest.TestCase):
    def test_el_informe_cuenta_todos_los_nombres_vacios_y_no_solo_los_ejemplos(self):
        from test_entrevista import w

        from filtro_junior.informes.bloques import _tech_lead
        tmp = Path(tempfile.mkdtemp())
        try:
            w(tmp, "tests/test_x.py", "".join(f"def test_{i}():\n    assert 1\n\n" for i in range(13)))
            informe = modulo_repo.auditar(cargar(str(tmp)))
            self.assertEqual(13, informe.extra["codigo"]["tests"]["total_nombres_vacios"])
            frases = " ".join(i for b in _tech_lead(informe, None) if b.tipo == "lista" for i in b.items)
            self.assertIn("13 tests tienen un nombre", frases)
        finally:
            borrar_temporal(Path(tmp))

    def test_el_porcentaje_de_duplicado_sale_con_coma(self):
        from test_entrevista import w

        from filtro_junior.informes.bloques import _tech_lead
        tmp = Path(tempfile.mkdtemp())
        try:
            w(tmp, "src/a.py", "x = 1\n")
            informe = modulo_repo.auditar(cargar(str(tmp)))
            informe.extra["codigo"]["duplicado"] = {"porcentaje": 12.5, "lineas_duplicadas": 25, "lineas": 200,
                                                    "bloques": [{"donde": "src/a.py:3", "otro": "src/b.py:9", "lineas": 8}]}
            frases = " ".join(i for b in _tech_lead(informe, None) if b.tipo == "lista" for i in b.items)
            self.assertIn("12,5 %", frases)
            self.assertNotIn("12.5", frases)
        finally:
            borrar_temporal(Path(tmp))


if __name__ == "__main__":
    unittest.main()
