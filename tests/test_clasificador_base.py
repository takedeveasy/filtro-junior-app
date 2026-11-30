"""Clasificador entrenado, partes 3.3 y 3.4: rasgos estables, entrenamiento determinista e inferencia que no se rompe sin modelo."""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo import clasificador

RAIZ = Path(__file__).resolve().parents[1]


def cargar_entrenar():
    spec = importlib.util.spec_from_file_location("entrenar_script", RAIZ / "scripts" / "entrenar.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


class TestRasgos(unittest.TestCase):
    def test_son_deterministas_y_estan_dentro_del_espacio(self):
        a = clasificador.rasgos("Desarrollé una API con Spring Boot que atiende 2.000 peticiones")
        self.assertEqual(a, clasificador.rasgos("Desarrollé una API con Spring Boot que atiende 2.000 peticiones"))
        self.assertTrue(all(0 <= k < clasificador.DIMENSION for k in a))
        self.assertAlmostEqual(1.0, sum(v * v for v in a.values()), places=6)

    def test_las_tildes_y_las_mayusculas_no_cambian_los_rasgos(self):
        self.assertEqual(clasificador.rasgos("Diseñé la interfaz"), clasificador.rasgos("DISEÑÉ LA INTERFAZ"))

    def test_la_posicion_no_depende_de_la_semilla_de_hash_de_python(self):
        # blake2b, no hash(): el mismo texto cae en las mismas posiciones en cualquier ejecución.
        self.assertEqual(clasificador._posicion("u:api"), clasificador._posicion("u:api"))
        self.assertNotEqual(clasificador._posicion("u:api"), clasificador._posicion("u:apk"))

    def test_texto_vacio(self):
        self.assertIsInstance(clasificador.rasgos(""), dict)


class TestInferencia(unittest.TestCase):
    def test_sin_modelo_devuelve_none_y_nadie_se_rompe(self):
        clasificador._modelo.cache_clear()
        with mock.patch("filtro_junior.nucleo.datos.cargar", side_effect=FileNotFoundError):
            self.assertIsNone(clasificador.puntuar("vineta", "Desarrollé una API"))
        clasificador._modelo.cache_clear()

    def test_con_modelo_da_un_numero_entre_0_y_1_con_dos_decimales(self):
        modelo = {"sesgo": 0.0, "pesos": {str(k): 0.7 for k in clasificador.rasgos("API con tests")}}
        with mock.patch.object(clasificador, "_modelo", return_value=modelo):
            p = clasificador.puntuar("vineta", "API con tests")
            self.assertTrue(0.0 <= p <= 1.0)
            self.assertEqual(p, round(p, 2))
            self.assertEqual(p, clasificador.puntuar("vineta", "API con tests"))


class TestEntrenamiento(unittest.TestCase):
    def test_dos_ejecuciones_dan_el_mismo_archivo_byte_a_byte(self):
        entrenar = cargar_entrenar()
        tmp = Path(tempfile.mkdtemp())
        try:
            a, b = tmp / "a.json", tmp / "b.json"
            for destino in (a, b):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(0, entrenar.main(["titular", "--salida", str(destino)]))
            self.assertEqual(a.read_bytes(), b.read_bytes())
            modelo = json.loads(a.read_text(encoding="utf-8"))
            self.assertEqual({"esquema", "tipo", "version", "estado", "dataset_sha256", "dimension", "epocas", "semilla", "umbral", "sesgo", "pesos", "metricas"}, set(modelo))
            self.assertLess(a.stat().st_size, 600_000)
        finally:
            borrar_temporal(Path(tmp))


if __name__ == "__main__":
    unittest.main()
