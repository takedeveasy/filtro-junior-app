"""El léxico de los analizadores de texto (datos/lexico.json): todo compila y no hay entradas repetidas."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import datos

LISTAS = ("verbos_pasado", "verbos_infinitivo", "verbos_ingles", "unidades_cifra", "palabras_vacias", "decisiones", "roles")


class TestLexico(unittest.TestCase):
    def test_todas_las_listas_existen_y_tienen_contenido(self):
        for nombre in LISTAS:
            with self.subTest(nombre):
                self.assertGreaterEqual(len(datos.lexico()[nombre]), 10 if nombre in ("unidades_cifra", "decisiones") else 20)

    def test_todo_compila(self):
        for nombre in LISTAS:
            for entrada in datos.lexico()[nombre]:
                with self.subTest(nombre=nombre, entrada=entrada):
                    re.compile(entrada)

    def test_no_hay_duplicados(self):
        for nombre in LISTAS:
            with self.subTest(nombre):
                vistas = [e.lower() for e in datos.lexico()[nombre]]
                self.assertEqual(len(vistas), len(set(vistas)), sorted({v for v in vistas if vistas.count(v) > 1}))

    def test_ninguna_entrada_vacia_ni_con_espacios_en_los_bordes(self):
        for nombre in LISTAS:
            for entrada in datos.lexico()[nombre]:
                self.assertEqual(entrada, entrada.strip())
                self.assertTrue(entrada)


if __name__ == "__main__":
    unittest.main()
