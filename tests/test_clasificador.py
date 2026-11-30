"""Clasificador entrenado, parte 3.5: un modelo solo se integra (en sombra) si demuestra que sirve.

Las cifras que deciden son las de textos reales (`metricas.prueba` dentro del JSON del modelo): un lote que no se ha usado para ajustar nada
y que no está en el repositorio (son textos de terceros, ver `entrenamiento/oro/README.md`). README se queda fuera hasta que pase el listón.
"""
import json
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import clasificador

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "src" / "filtro_junior" / "datos"
CORPUS = RAIZ / "tests" / "corpus" / "clasificador"
INTEGRADOS = ("vineta", "titular", "acerca")


def modelo(tipo: str) -> dict:
    return json.loads((DATOS / f"modelo_{tipo}.json").read_text(encoding="utf-8"))


class TestModelosIntegrados(unittest.TestCase):
    def test_estan_los_integrados_y_readme_no(self):
        for tipo in INTEGRADOS:
            self.assertTrue((DATOS / f"modelo_{tipo}.json").exists(), tipo)
        self.assertFalse((DATOS / "modelo_readme.json").exists(), "README no pasa el listón de F1 en textos reales")

    def test_f1_en_textos_reales_de_al_menos_0_80(self):
        for tipo in INTEGRADOS:
            with self.subTest(tipo):
                prueba = modelo(tipo)["metricas"]["prueba"]
                self.assertGreaterEqual(prueba["ejemplos"], 20)
                self.assertGreaterEqual(prueba["f1"], 0.80)

    def test_la_vineta_supera_a_la_regla_actual_en_10_puntos(self):
        m = modelo("vineta")["metricas"]
        self.assertGreaterEqual(m["prueba"]["exactitud"] - m["prueba_regla_actual"]["exactitud"], 0.10)

    def test_son_modelos_en_sombra(self):
        for tipo in INTEGRADOS:
            self.assertTrue(modelo(tipo)["estado"].startswith("sombra"), tipo)


class TestCorpusSintetico(unittest.TestCase):
    """Una muestra pequeña de la evaluación sintética, copiada aquí para no depender de `entrenamiento/`."""

    def test_acierta_mas_que_tirar_una_moneda_y_siempre_igual(self):
        for tipo in INTEGRADOS:
            with self.subTest(tipo):
                m = modelo(tipo)
                filas = [json.loads(ln) for ln in (CORPUS / f"{tipo}.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
                primera = [clasificador.puntuacion_cruda(m, f["texto"]) for f in filas]
                self.assertEqual(primera, [clasificador.puntuacion_cruda(m, f["texto"]) for f in filas])
                aciertos = sum((p >= m["umbral"]) == (f["etiqueta"] >= 2) for p, f in zip(primera, filas))
                self.assertGreater(aciertos / len(filas), 0.6)


class TestSesgosConocidos(unittest.TestCase):
    """Los dos fallos que motivaron A1: el sesgo contra el inglés y el relleno de palabras clave."""

    def test_la_misma_vineta_en_espanol_y_en_ingles_puntua_parecido(self):
        es = clasificador.puntuar("vineta", "Reduje el tiempo de carga un 40% cacheando consultas con Redis en una API de 3 endpoints")
        en = clasificador.puntuar("vineta", "Cut page load time by 40% by caching queries with Redis in a 3-endpoint API")
        self.assertIsNotNone(es)
        self.assertIsNotNone(en)
        self.assertGreaterEqual(en, 0.8)
        self.assertLess(abs(es - en), 0.2)

    def test_el_relleno_de_palabras_clave_no_pasa_por_vineta_buena(self):
        for texto in ("python " * 5000, "Python, Java, SQL, Git, Docker, React, Node, AWS, Linux, Spring"):
            with self.subTest(texto[:20]):
                nota = clasificador.puntuar("vineta", texto)
                self.assertIsNotNone(nota)
                self.assertLess(nota, 0.5)


class TestCoste(unittest.TestCase):
    def test_pesa_menos_de_600_kb_y_puntua_1000_lineas_en_menos_de_medio_segundo(self):
        lineas = [f"Desarrollé una API de reservas número {i} con Spring Boot y PostgreSQL" for i in range(1000)]
        for tipo in INTEGRADOS:
            with self.subTest(tipo):
                self.assertLess((DATOS / f"modelo_{tipo}.json").stat().st_size, 600 * 1024)
                m = modelo(tipo)
                inicio = time.perf_counter()
                for linea in lineas:
                    clasificador.puntuacion_cruda(m, linea)
                self.assertLess(time.perf_counter() - inicio, 0.5)


if __name__ == "__main__":
    unittest.main()
