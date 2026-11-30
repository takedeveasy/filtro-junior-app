"""Afinidades entre tecnologías (datos/afinidades.json): bien formadas, sin pisar las implicaciones y visibles en el informe de la oferta."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cv import revisar
from test_oferta import CV_SPRING, evidencia

from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.modulos.oferta.afinidades import afines
from filtro_junior.nucleo import datos

TITULO = datos.inteligencia()["afinidades"]["titulo"]
PARES = datos.cargar("afinidades")["pares"]
CV_VUE = """Ana Pérez
Desarrolladora web junior · Vue
Proyecto
Tienda · SPA con Vue y 20 tests · github.com/ana/tienda
Habilidades
Git
"""
OFERTA_REACT = "Buscamos junior frontend.\nRequisitos imprescindibles:\n- React\n- Git\n"


class TestDatosDeAfinidades(unittest.TestCase):
    def test_los_nombres_existen_y_los_factores_son_validos(self):
        conocidas = set(datos.cargar("tecnologias"))
        for p in PARES:
            with self.subTest(p):
                self.assertIn(p["a"], conocidas)
                self.assertIn(p["b"], conocidas)
                self.assertNotEqual(p["a"], p["b"])
                self.assertTrue(0 < p["factor"] < 1)
                self.assertIn(p.get("sentido", "ambos"), ("ambos", "ida"))

    def test_ningun_par_esta_repetido(self):
        vistos = set()
        for p in PARES:
            clave = frozenset((p["a"], p["b"])) if p.get("sentido") != "ida" else (p["a"], p["b"])
            self.assertNotIn(clave, vistos, p)
            vistos.add(clave)

    def test_una_afinidad_no_repite_una_implicacion(self):
        # Por sentido: «tienes X, te piden Y». Si X ya cubre Y del todo (implicación), no es una afinidad. Lo contrario (Kubernetes cubre Docker, Docker cuenta
        # en parte para Kubernetes) es complementario, no una repetición.
        implica = datos.implicaciones()
        for tengo, destinos in datos.afinidades().items():
            for pide in destinos:
                with self.subTest(tengo=tengo, pide=pide):
                    self.assertNotIn(pide, implica.get(tengo, ()))

    def test_las_simetricas_valen_en_los_dos_sentidos_y_las_de_ida_en_uno(self):
        tabla = datos.afinidades()
        self.assertEqual(tabla["React"]["Vue"], tabla["Vue"]["React"])
        self.assertIn("Kubernetes", tabla["Docker"])
        self.assertNotIn("Docker", tabla.get("Kubernetes", {}))


class TestAfinidadesEnLosInformes(unittest.TestCase):
    def test_afines_elige_el_pariente_mas_cercano(self):
        r = afines(["React"], {"Vue": "nombrado", "Angular": "demostrado"})
        self.assertEqual("Vue", r[0]["tienes"])           # el factor manda (0,5 contra 0,4)
        r = afines(["React"], {"Vue": "nombrado", "Angular": "nombrado"})
        self.assertEqual(0.5, r[0]["factor"])
        r = afines(["React"], {"Vue": "demostrado"})
        self.assertEqual((("React", "Vue", 0.5, True)), (r[0]["requisito"], r[0]["tienes"], r[0]["factor"], r[0]["demostrada"]))

    def test_sin_pariente_no_sale(self):
        self.assertEqual([], afines(["Rust"], {"Vue": "demostrado"}))
        self.assertEqual([], afines([], {"Vue": "demostrado"}))

    def test_la_oferta_dice_que_tu_vue_cuenta_a_medias_y_el_encaje_no_cambia(self):
        informe = modulo_oferta.analizar(OFERTA_REACT, evidencia(CV_VUE))
        self.assertEqual("Vue", informe.extra["afinidades"][0]["tienes"])
        self.assertEqual("React", informe.extra["afinidades"][0]["requisito"])
        self.assertIn("React", informe.extra["faltan"])             # sigue faltando: la sombra no suma
        md = informe_md.renderizar(informe)
        self.assertIn(TITULO, md)
        self.assertIn("No tienes React, pero tu Vue cuenta a medias", md)
        sin = modulo_oferta.analizar(OFERTA_REACT, evidencia(CV_VUE))
        sin.extra.pop("afinidades")
        self.assertEqual((informe.nota, informe.extra["encaje"]), (sin.nota, sin.extra["encaje"]))

    def test_sin_afinidades_no_hay_seccion(self):
        informe = modulo_oferta.analizar(OFERTA_REACT, evidencia(CV_SPRING))
        self.assertNotIn("afinidades", informe.extra)
        self.assertNotIn(TITULO, informe_md.renderizar(informe))

    def test_filtro_cv_con_oferta_tambien(self):
        informe = revisar(CV_VUE, oferta=OFERTA_REACT)
        self.assertEqual("Vue", informe.extra["afinidades"][0]["tienes"])
        self.assertIn(TITULO, informe_md.renderizar(informe))


if __name__ == "__main__":
    unittest.main()
