"""Los datos de «Análisis profundo con tu IA» (datos/analisis_profundo.json) tienen la forma esperada."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import datos


class TestDatosDelAnalisisProfundo(unittest.TestCase):
    def test_los_tres_tipos_tienen_rubrica_y_material(self):
        d = datos.analisis_profundo()
        self.assertEqual({"cv", "linkedin", "repo"}, set(d["tipos"]))
        for t in d["tipos"].values():
            self.assertGreaterEqual(len(t["rubrica"]), 4)
            self.assertTrue(t["titulo"] and t["material"])

    def test_las_instrucciones_piden_json_y_usan_solo_marcadores_conocidos(self):
        d = datos.analisis_profundo()
        self.assertIn("SOLO con un bloque JSON", d["instrucciones"])
        for marcador in ("{tipo}", "{max_fuertes}", "{max_mejoras}", "{max_reescrituras}"):
            self.assertIn(marcador, d["instrucciones"])

    def test_los_limites_son_positivos_y_el_prompt_cabe_en_un_chat_gratuito(self):
        d = datos.analisis_profundo()
        self.assertLessEqual(d["max_prompt"], 12000)
        for grupo in d["limites"].values():
            for valor in grupo.values():
                self.assertGreater(valor, 0)

    def test_hay_una_marca_por_dato_sensible(self):
        self.assertEqual({"correo", "telefono", "dni", "nombre", "direccion", "nacimiento"}, set(datos.analisis_profundo()["marcas"]))


if __name__ == "__main__":
    unittest.main()
