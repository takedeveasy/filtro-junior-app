"""El resumen del análisis estático (modulos/codigo/resumen.py) en modo sombra: está en `extra["codigo"]` y no toca la nota."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_entrevista import w

from filtro_junior.modulos import codigo
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar
from filtro_junior.nucleo import datos

CORPUS = Path(__file__).resolve().parent / "corpus_agentes"
LARGA = "def enorme(a, b, c, d, e, f):\n" + "".join(f"    if a == {i}:\n        b += {i}\n" for i in range(40)) + "    return b\n"


class TestResumen(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def test_encuentra_la_peor_funcion(self):
        w(self.tmp, "src/app.py", LARGA)
        resumen = codigo.analizar(cargar(str(self.tmp)))
        peor = resumen["funciones"]["peores"][0]
        self.assertEqual("enorme", peor["nombre"])
        self.assertEqual({"larga", "compleja", "parametros"}, set(peor["motivos"]))
        self.assertEqual("src/app.py:1", peor["donde"])
        self.assertEqual(1, resumen["funciones"]["largas"])

    def test_repo_vacio_no_falla(self):
        w(self.tmp, "README.md", "# nada\n")
        resumen = codigo.analizar(cargar(str(self.tmp)))
        self.assertEqual(0, resumen["funciones"]["total"])
        self.assertEqual([], resumen["funciones"]["peores"])

    def test_los_37_repos_del_corpus_dan_un_resumen_serializable(self):
        for carpeta in sorted(CORPUS.iterdir()):
            with self.subTest(carpeta.name):
                destino = self.tmp / carpeta.name
                shutil.copytree(carpeta, destino)
                resumen = codigo.analizar(cargar(str(destino)))
                json.dumps(resumen, ensure_ascii=False)
                self.assertEqual({"funciones", "tests", "duplicado", "olores"}, set(resumen))

    def test_auditar_lo_guarda_en_sombra_y_apagado_no_lo_guarda(self):
        w(self.tmp, "src/app.py", LARGA)
        w(self.tmp, "README.md", "# app\n")
        repo = cargar(str(self.tmp))
        self.assertIn("codigo", modulo_repo.auditar(repo).extra)
        apagado = dict(datos.inteligencia(), sombra=dict(datos.inteligencia()["sombra"], codigo=False))
        with mock.patch.object(modulo_repo.datos, "inteligencia", return_value=apagado):
            self.assertNotIn("codigo", modulo_repo.auditar(repo).extra)

    def test_la_nota_es_la_misma_con_y_sin_el_analisis(self):
        w(self.tmp, "src/app.py", LARGA)
        w(self.tmp, "README.md", "# app\n")
        repo = cargar(str(self.tmp))
        con = modulo_repo.auditar(repo)
        apagado = dict(datos.inteligencia(), sombra=dict(datos.inteligencia()["sombra"], codigo=False))
        with mock.patch.object(modulo_repo.datos, "inteligencia", return_value=apagado):
            sin = modulo_repo.auditar(repo)
        self.assertEqual((sin.nota, sin.nota_sin_tope, [h.id for h in sin.hallazgos]), (con.nota, con.nota_sin_tope, [h.id for h in con.hallazgos]))


if __name__ == "__main__":
    unittest.main()
