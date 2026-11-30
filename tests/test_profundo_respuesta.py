"""Lector de la respuesta del análisis profundo (modulos/profundo/respuesta.py): tolera formatos, recorta y nunca confía en el contenido."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.profundo import respuesta
from filtro_junior.modulos.profundo.respuesta import ErrorRespuesta
from filtro_junior.nucleo import datos

BUENA = {
    "esquema": 1, "tipo": "cv",
    "puntos_fuertes": ["El proyecto va arriba y se puede abrir."],
    "mejoras": [{"donde": "Experiencia", "problema": "Línea sin resultado.", "propuesta": "Añade cuántos tests o usuarios."}],
    "reescrituras": [{"original": "Hice una API", "nueva": "Construí una API con [tecnología] y [N] tests."}],
}
LIM = datos.analisis_profundo()["limites"]


class TestLeerRespuesta(unittest.TestCase):
    def test_json_correcto(self):
        o = respuesta.leer(json.dumps(BUENA), "cv")
        self.assertEqual(BUENA, o.a_dict())

    def test_envuelto_en_markdown(self):
        o = respuesta.leer("Claro, aquí tienes:\n```json\n" + json.dumps(BUENA, indent=2) + "\n```\nEspero que ayude.", "cv")
        self.assertEqual(1, len(o.mejoras))

    def test_con_texto_alrededor_sin_valla(self):
        o = respuesta.leer("Mi análisis: " + json.dumps(BUENA) + " Fin.", "cv")
        self.assertEqual(BUENA["puntos_fuertes"], o.puntos_fuertes)

    def test_roto_da_un_error_claro_sin_traceback(self):
        for texto in ('{"puntos_fuertes": ["a", ', "no es json", "[1, 2, 3]", '{"hola": 1}'):
            with self.subTest(texto):
                with self.assertRaises(ErrorRespuesta) as cm:
                    respuesta.leer(texto, "cv")
                self.assertIn("pega solo el bloque JSON", str(cm.exception))

    def test_vacia(self):
        with self.assertRaises(ErrorRespuesta) as cm:
            respuesta.leer("   \n", "cv")
        self.assertIn("No has pegado", str(cm.exception))

    def test_de_otro_tipo(self):
        with self.assertRaises(ErrorRespuesta) as cm:
            respuesta.leer(json.dumps(dict(BUENA, tipo="linkedin")), "cv")
        self.assertIn("linkedin", str(cm.exception))
        self.assertIn("cv", str(cm.exception))

    def test_html_y_script_se_quedan_como_texto_para_que_quien_pinte_lo_escape(self):
        sucia = dict(BUENA, puntos_fuertes=["<script>alert(1)</script> bien"])
        o = respuesta.leer(json.dumps(sucia), "cv")
        self.assertEqual("<script>alert(1)</script> bien", o.puntos_fuertes[0])        # no se interpreta: es una cadena

    def test_demasiado_largo_se_recorta_y_se_limita_el_numero(self):
        larga = dict(BUENA, puntos_fuertes=["x" * 5000] * 20,
                     mejoras=[{"donde": "d" * 999, "problema": "p" * 9999, "propuesta": "q" * 9999}] * 30,
                     reescrituras=[{"original": "o" * 9999, "nueva": "n" * 9999}] * 30)
        o = respuesta.leer(json.dumps(larga), "cv")
        self.assertEqual(LIM["puntos_fuertes"]["max"], len(o.puntos_fuertes))
        self.assertLessEqual(max(len(x) for x in o.puntos_fuertes), LIM["puntos_fuertes"]["largo"])
        self.assertEqual(LIM["mejoras"]["max"], len(o.mejoras))
        self.assertLessEqual(len(o.mejoras[0]["problema"]), LIM["mejoras"]["problema"])
        self.assertEqual(LIM["reescrituras"]["max"], len(o.reescrituras))
        self.assertLessEqual(len(o.reescrituras[0]["nueva"]), LIM["reescrituras"]["nueva"])

    def test_campos_desconocidos_y_tipos_raros_se_descartan(self):
        raro = dict(BUENA, nota=100, ejecutar="rm -rf /", puntos_fuertes=["ok", 5, None, {"a": 1}],
                    mejoras=[{"donde": "x", "problema": "y", "propuesta": "z", "ruta": "../../etc/passwd"}, "texto", {"donde": "solo"}])
        o = respuesta.leer(json.dumps(raro), "cv")
        self.assertEqual(["ok"], o.puntos_fuertes)
        self.assertEqual([{"donde": "x", "problema": "y", "propuesta": "z"}], o.mejoras)
        self.assertNotIn("nota", o.a_dict())
        self.assertNotIn("ejecutar", o.a_dict())

    def test_caracteres_de_control_fuera(self):
        o = respuesta.leer(json.dumps(dict(BUENA, puntos_fuertes=["bien\x00\x07hecho"])), "cv")
        self.assertEqual("bienhecho", o.puntos_fuertes[0])


class TestRespuestaHostil(unittest.TestCase):
    """Texto pegado que antes colgaba el programa o lo tumbaba con un traceback."""

    def _formato(self, texto):
        with self.assertRaises(respuesta.ErrorRespuesta):
            respuesta.leer(texto, "cv")

    def test_muchas_llaves_no_cuelgan(self):
        import time
        t = time.time()
        self._formato("{ " * 40000)
        self.assertLess(time.time() - t, 2)

    def test_anidamiento_extremo_da_error_claro(self):
        self._formato("[" * 200000)
        self._formato('{"a":' * 20000)

    def test_una_mitad_de_par_suplente_no_llega_a_guardarse(self):
        o = respuesta.leer('{"puntos_fuertes":["\ud800 hola"]}', "cv")
        o.a_dict()["puntos_fuertes"][0].encode("utf-8")
        self.assertEqual(o.puntos_fuertes, ["hola"])

    def test_el_bloque_bueno_se_lee_tras_mucha_basura(self):
        o = respuesta.leer("{ " * 100 + '```json\n{"puntos_fuertes":["Buen README"]}\n```', "cv")
        self.assertEqual(o.puntos_fuertes, ["Buen README"])


if __name__ == "__main__":
    unittest.main()
