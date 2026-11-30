"""Repos grandes o con carpetas ajenas: el análisis estático no se pierde en librerías vendorizadas ni en enlaces en bucle, y su coste está acotado."""
import os
import random
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_entrevista import w

from filtro_junior.modulos.codigo import fuentes, resumen
from filtro_junior.modulos.codigo.limpiar import sin_comentarios_ni_cadenas
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar
from filtro_junior.nucleo import datos

CODIGO = "function f(a) {\n  if (a) { return 1; }\n  return 0;\n}\n"


class TestEscala(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def test_las_librerias_vendorizadas_no_desplazan_tu_codigo(self):
        w(self.tmp, "src/main.js", CODIGO)
        for carpeta in ("third_party", "site-packages", "bower_components", "Pods", "wwwroot/lib"):
            for i in range(3):
                w(self.tmp, f"{carpeta}/lib{i}.js", CODIGO * 200)
        self.assertEqual(["src/main.js"], fuentes._fuentes(cargar(str(self.tmp))))

    def test_el_tope_de_bytes_deja_fuera_lo_que_sobra(self):
        for i in range(10):
            w(self.tmp, f"src/m{i}.js", CODIGO * 100)
        tamano = (self.tmp / "src/m0.js").stat().st_size
        real = datos.inteligencia()
        recortada = {**real, "codigo": {**real["codigo"], "presupuesto_bytes": tamano * 4 + 1}}
        with mock.patch.object(datos, "inteligencia", return_value=recortada):
            self.assertEqual(4, len(fuentes._fuentes(cargar(str(self.tmp)))))
        self.assertEqual(10, len(fuentes._fuentes(cargar(str(self.tmp)))))

    def test_las_fuentes_se_calculan_una_vez_por_repo(self):
        w(self.tmp, "src/main.js", CODIGO)
        repo = cargar(str(self.tmp))
        with mock.patch.object(type(repo), "tamano", return_value=10) as tamano:
            fuentes._fuentes(repo)
            llamadas = tamano.call_count
            fuentes._fuentes(repo)
            self.assertEqual(llamadas, tamano.call_count)

    @unittest.skipUnless(os.name == "nt", "los junction solo existen en Windows")
    def test_un_junction_en_bucle_no_cuenta_el_mismo_archivo_varias_veces(self):
        w(self.tmp, "src/a.py", "x = 1\n")
        resultado = subprocess.run(["cmd", "/c", "mklink", "/J", str(self.tmp / "src" / "bucle"), str(self.tmp)], capture_output=True)
        if resultado.returncode != 0:
            self.skipTest("no se pudo crear el junction en este equipo")
        self.assertEqual(["src/a.py"], cargar(str(self.tmp)).archivos)

    def test_limpiar_recuerda_lo_ya_limpiado_y_devuelve_lo_mismo(self):
        texto = "a = 1  # nota\n" * 50
        primera = sin_comentarios_ni_cadenas(texto, "py")
        t = time.perf_counter()
        segunda = sin_comentarios_ni_cadenas(texto + "", "py")
        self.assertEqual(primera, segunda)
        self.assertLess(time.perf_counter() - t, 0.5)

    def test_un_archivo_binario_con_extension_de_codigo_no_se_analiza(self):
        w(self.tmp, "src/ok.py", "def g(b):\n    return b + 1\n")
        azar = random.Random(1)
        (self.tmp / "tests").mkdir()
        (self.tmp / "tests" / "test_x.py").write_bytes(bytes(azar.randrange(256) for _ in range(20000)))
        repo = cargar(str(self.tmp))
        self.assertEqual(["src/ok.py"], fuentes._fuentes(repo))
        tests = resumen.analizar(repo)["tests"]
        self.assertEqual(0, tests["casos"])
        self.assertEqual(0, tests["proporcion"])

    def test_un_archivo_en_utf16_no_se_lee_como_si_fuera_utf8(self):
        w(self.tmp, "src/ok.py", "def g(b):\n    return b + 1\n")
        (self.tmp / "src" / "otro.py").write_bytes("def f(a):\n    return a\n".encode("utf-16"))
        self.assertEqual(["src/ok.py"], fuentes._fuentes(cargar(str(self.tmp))))

    def test_el_codigo_con_tildes_emojis_y_tabuladores_sigue_contando(self):
        w(self.tmp, "src/a.py", "def saludo():\n\treturn \"¡Hola, señoría! 🎉\"\n")
        self.assertEqual(["src/a.py"], fuentes._fuentes(cargar(str(self.tmp))))


if __name__ == "__main__":
    unittest.main()
