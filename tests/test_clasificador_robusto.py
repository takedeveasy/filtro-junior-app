"""El clasificador va en sombra: un modelo estropeado o un texto enorme no pueden tumbar el CV ni LinkedIn."""
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import clasificador, datos


class TestClasificadorRobusto(unittest.TestCase):
    def setUp(self):
        clasificador._modelo.cache_clear()
        clasificador._frases.cache_clear()

    def tearDown(self):
        clasificador._modelo.cache_clear()
        clasificador._frases.cache_clear()

    def _con_modelo(self, contenido):
        original = datos.cargar
        def falso(nombre):
            return contenido() if nombre == "modelo_vineta" else original(nombre)
        return mock.patch.object(datos, "cargar", side_effect=falso)

    def test_un_modelo_con_json_roto_es_como_si_no_hubiera_modelo(self):
        import json
        def roto():
            return json.loads("{no es json")
        with self._con_modelo(roto):
            self.assertIsNone(clasificador.puntuar("vineta", "Desarrollé una API con FastAPI y 24 tests"))

    def test_un_modelo_sin_pesos_o_de_otro_tipo_se_ignora(self):
        for malo in ({}, [], {"pesos": [], "sesgo": 0}, {"pesos": {}, "sesgo": "x"}):
            clasificador._modelo.cache_clear()
            with self.subTest(malo), self._con_modelo(lambda m=malo: m):
                self.assertIsNone(clasificador.puntuar("vineta", "Desarrollé una API"))

    def test_un_texto_enorme_se_puntua_igual_que_su_comienzo_y_rapido(self):
        limite = datos.inteligencia()["clasificador"]["max_caracteres"]
        base = "Desarrollé una API con FastAPI y 24 tests. " * (limite // 40)
        grande = base + "relleno " * 200_000
        t = time.perf_counter()
        puntos = clasificador.puntuar("vineta", grande)
        self.assertLess(time.perf_counter() - t, 1.5)
        self.assertEqual(puntos, clasificador.puntuar("vineta", grande[:limite]))

    def test_una_frase_no_cruza_un_guion_largo_ni_una_barra(self):
        with mock.patch.object(clasificador, "_frases", return_value=("busco nuevos retos open to work", "open to work")):
            frases = clasificador.frases_que_restan("titular", "Busco nuevos retos — open to work / Team player")
        self.assertEqual(["open to work"], frases)
