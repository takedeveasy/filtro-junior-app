"""2.6: las viñetas y las afinidades puntúan (docs/PLAN-INTELIGENCIA.md)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.cv import reglas
from filtro_junior.modulos.oferta.encaje import EvidenciaCV, cubrir
from filtro_junior.modulos.oferta.requisitos import clasificar
from filtro_junior.nucleo import datos, vinetas


class TestVinetasPuntuan(unittest.TestCase):
    def test_un_ano_o_una_version_no_son_una_cifra(self):
        for linea in ("Desarrollé una web con Java 21 y Spring Boot 3 en 2023.", "Hice una app con Python 3.11 durante 2024."):
            self.assertEqual(vinetas.analizar(linea).cifra, "", linea)

    def test_unidades_en_ingles(self):
        for linea in ("Automated a weekly report: from 2 hours to 5 minutes.", "Served 12 customers per shift and trained 3 colleagues."):
            self.assertTrue(vinetas.analizar(linea).cifra, linea)

    def test_dedicacion_en_ingles_no_es_resultado(self):
        for linea in ("Completed a 300 hours course on Java.", "Studied 40 hours weekly to learn Java."):
            self.assertEqual(vinetas.analizar(linea).cifra, "", linea)

    def test_pruebas_del_cv_usa_el_analisis(self):
        self.assertTrue(datos.inteligencia()["puntua"]["vinetas"])
        self.assertTrue(hasattr(reglas, "vinetas"))


class TestAfinidadesPuntuan(unittest.TestCase):
    def cubrir(self, pedida: str, tengo: str, nivel: str = "demostrado"):
        req = clasificar(f"Requisitos\n- {pedida}")[0]
        return cubrir(req, EvidenciaCV(niveles={tengo: nivel}, lineas={tengo: "x"}))

    def test_una_afinidad_cuenta_en_parte_sin_pasar_de_nombrado(self):
        c = self.cubrir("Vue", "React")
        self.assertEqual(c.estado, "falta")
        self.assertGreater(c.valor, 0)
        self.assertLessEqual(c.valor, float(datos.oferta()["valores"]["nombrado"]))

    def test_sin_parentesco_no_suma(self):
        self.assertEqual(self.cubrir("Docker", "React").valor, 0.0)

    def test_lo_tenido_de_verdad_vale_mas_que_una_afinidad(self):
        self.assertEqual(self.cubrir("React", "React").valor, 1.0)
        self.assertLess(self.cubrir("Vue", "React").valor, 1.0)


if __name__ == "__main__":
    unittest.main()
