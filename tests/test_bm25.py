"""BM25 entre el CV y la oferta (nucleo/bm25.py): la línea que mejor responde a cada requisito. No cambia el encaje."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cv import BUENO, revisar
from test_oferta import CORPUS, CV_SPRING, evidencia

from filtro_junior.informes import html as informe_html
from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.nucleo import bm25, datos

TITULO = datos.inteligencia()["bm25"]["titulo"]
LINEAS = [
    "Construí una API REST con Spring Boot y PostgreSQL",
    "Desplegué la aplicación con Docker en un servidor propio",
    "Escribí 24 tests con JUnit y configuré CI en GitHub Actions",
    "Maqueté la interfaz con React y TypeScript",
]


class TestNucleoBM25(unittest.TestCase):
    def test_los_tokens_no_llevan_tildes_ni_palabras_vacias_y_las_tecnologias_son_un_token(self):
        t = bm25.tokens("Construí la API con Spring Boot")
        self.assertIn("construi", t)
        self.assertNotIn("la", t)
        self.assertTrue(any(x.startswith("tec:") and "spring" in x for x in t))

    def test_la_linea_que_habla_de_lo_mismo_gana(self):
        ind = bm25.Indice(LINEAS)
        self.assertEqual(LINEAS[0], bm25.mejor_linea("Spring Boot y bases de datos", ind)[0])
        self.assertEqual(LINEAS[1], bm25.mejor_linea("Experiencia con Docker", ind)[0])
        self.assertEqual(LINEAS[3], bm25.mejor_linea("React", ind)[0])

    def test_sin_nada_en_comun_no_hay_linea(self):
        self.assertIsNone(bm25.mejor_linea("Kubernetes y Terraform en AWS", bm25.Indice(LINEAS)))
        self.assertIsNone(bm25.mejor_linea("cualquier cosa", bm25.Indice([])))

    def test_la_formula_es_la_de_bm25(self):
        ind = bm25.Indice(["gato negro", "perro negro grande", "pez"], k1=1.5, b=0.75)
        puntos = ind.puntuar("gato")
        self.assertGreater(puntos[0], 0)
        self.assertEqual(0.0, puntos[1])
        n = datos.inteligencia()["bm25"]["coleccion_minima"]       # el idf usa al menos esta colección: un CV tiene pocas líneas
        self.assertAlmostEqual(math.log(1 + (n - 1 + 0.5) / (1 + 0.5)), ind.idf("gato"))

    def test_un_documento_mas_corto_puntua_mas_con_la_misma_frecuencia(self):
        ind = bm25.Indice(["gato", "gato negro grande peludo feo"])
        corto, largo = ind.puntuar("gato")
        self.assertGreater(corto, largo)


class TestMejorLineaEnLosInformes(unittest.TestCase):
    OFERTA = (CORPUS / "02-consultora-fullstack.txt").read_text(encoding="utf-8")

    def test_la_oferta_con_cv_lista_la_mejor_linea_de_cada_requisito(self):
        informe = modulo_oferta.analizar(self.OFERTA, evidencia(CV_SPRING))
        filas = {f["tecnologia"]: f for f in informe.extra["mejor_linea"]}
        self.assertEqual(len(informe.extra["requisitos"]), len(filas))
        self.assertIn("Spring Boot", filas["Spring Boot"]["linea"])
        sin = [f for f in filas.values() if f["linea"] is None]
        self.assertTrue(sin, "los requisitos que el CV no toca deben decir que ninguna línea responde")
        md = informe_md.renderizar(informe)
        self.assertIn(TITULO, md)
        self.assertIn(datos.inteligencia()["bm25"]["sin_respuesta"], md)
        self.assertIn(TITULO, informe_html.renderizar(informe))

    def test_el_encaje_y_la_nota_no_cambian(self):
        con = modulo_oferta.analizar(self.OFERTA, evidencia(CV_SPRING))
        sin = modulo_oferta.analizar(self.OFERTA, evidencia(CV_SPRING))
        sin.extra.pop("mejor_linea")
        self.assertEqual((con.nota, con.extra["encaje"]), (sin.nota, sin.extra["encaje"]))

    def test_las_lineas_del_cv_no_van_al_json_salvo_con_incluir_texto(self):
        import json

        from filtro_junior.informes import json as informe_json
        informe = modulo_oferta.analizar(self.OFERTA, evidencia(CV_SPRING))
        self.assertNotIn("mejor_linea", json.loads(informe_json.renderizar(informe))["extra"])
        self.assertIn("mejor_linea", json.loads(informe_json.renderizar(informe, incluir_texto=True))["extra"])

    def test_sin_cv_no_hay_mejor_linea(self):
        self.assertNotIn("mejor_linea", modulo_oferta.analizar(self.OFERTA).extra)

    def test_todas_las_ofertas_del_corpus_funcionan_con_la_plantilla_de_cv(self):
        for oferta in sorted(CORPUS.glob("*.txt")):
            with self.subTest(oferta.name):
                informe = modulo_oferta.analizar(oferta.read_text(encoding="utf-8"), evidencia(BUENO))
                for f in informe.extra.get("mejor_linea", []):
                    self.assertTrue(f["linea"] is None or f["puntuacion"] >= datos.inteligencia()["bm25"]["umbral"])
                self.assertTrue(informe_md.renderizar(informe))

    def test_filtro_cv_con_oferta_tambien_la_lleva(self):
        informe = revisar(BUENO, oferta=self.OFERTA)
        self.assertIn("mejor_linea", informe.extra)
        self.assertIn(TITULO, informe_md.renderizar(informe))


if __name__ == "__main__":
    unittest.main()
