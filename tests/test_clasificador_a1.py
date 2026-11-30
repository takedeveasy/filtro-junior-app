"""A1: el clasificador de viñetas no penaliza el inglés, no premia el relleno de palabras clave y la división no deja fugas."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "entrenamiento"))

import division

from filtro_junior.nucleo import clasificador


def puntuar(texto):
    return clasificador.puntuacion_cruda(clasificador._modelo("vineta"), texto)


class TestSesgoYRelleno(unittest.TestCase):
    def test_la_misma_vineta_buena_puntua_parecido_en_ingles_y_en_espanol(self):
        en = puntuar("Built a REST API with FastAPI serving 500 requests per minute, covered by 35 tests.")
        es = puntuar("Desarrollé una API REST con FastAPI que atiende 500 peticiones por minuto, con 35 tests.")
        self.assertGreater(en, 0.5)
        self.assertGreater(es, 0.5)
        self.assertLess(abs(en - es), 0.25)

    def test_repetir_palabras_clave_no_sube_la_puntuacion(self):
        self.assertLess(puntuar("python " * 5000), 0.5)
        self.assertLess(puntuar("python java react docker " * 50), 0.5)


class TestDivisionSinFugas(unittest.TestCase):
    def test_los_que_empiezan_igual_que_uno_de_evaluacion_no_entran_al_entreno(self):
        entreno, _ = division.dividir([
            {"texto": "Desarrollé una API con Flask para reservas", "particion": "evaluacion"},
            {"texto": "Desarrollé una API con Django para pedidos", "particion": "entreno"},
            {"texto": "Aprendí Rust por mi cuenta", "particion": "entreno"}])
        self.assertEqual(["Aprendí Rust por mi cuenta"], [f["texto"] for f in entreno])

    def test_los_duplicados_del_entreno_se_quedan_en_uno(self):
        entreno, _ = division.dividir([{"texto": "Aprendí Rust por mi cuenta", "particion": "entreno"},
                                       {"texto": "Aprendí Rust, por mi cuenta.", "particion": "entreno"}])
        self.assertEqual(1, len(entreno))


if __name__ == "__main__":
    unittest.main()
