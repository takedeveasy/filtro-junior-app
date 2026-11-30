"""Arreglos que pidieron los usuarios de prueba: el panel sin comandos de terminal, el plan que avisa de que está viejo,
las ofertas con su título, el mensaje de una candidatura por enviar y una entrevista que no se contradice."""
import json
import os
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_entrevista import Base as BaseEntrevista
from test_panel import w
from test_panel_fase5 import BasePanel

from filtro_junior.nucleo import datos
from filtro_junior.nucleo.textos import para_panel


class TestParaPanel(unittest.TestCase):
    def test_los_comandos_se_cambian_por_la_pantalla(self):
        casos = {
            "Revisa tu candidatura con: filtro inicio": "Revisa tus datos en Perfil",
            "No encuentro «x». Créalo con: filtro inicio": "No encuentro «x». Créalo desde Perfil",
            "Hola. Cambia su estado con: filtro seguimiento estado 3 ESTADO": "Hola. Cambia su estado en la lista",
            "Crea el workflow. «filtro repo --arreglar» te genera uno.": "Crea el workflow.",
            "Comprueba tu conexión y vuelve a probar, o ejecuta filtro plan --sin-red.": "Comprueba tu conexión y vuelve a probar.",
        }
        for antes, despues in casos.items():
            self.assertEqual(para_panel(antes), despues)

    def test_ningun_texto_de_datos_deja_un_comando_en_el_panel(self):
        for nombre in ("comprobaciones", "mensajes", "seguimiento", "entrevista"):
            texto = para_panel(json.dumps(datos.cargar(nombre), ensure_ascii=False))
            self.assertNotRegex(texto, r"filtro (inicio|repo|plan|seguimiento|linkedin)\b", nombre)

    def test_h3_el_panel_no_habla_de_online_ni_de_filtro_profundo(self):
        for nombre in ("ats", "demo_y_capturas"):
            texto = para_panel(json.dumps(datos.cargar(nombre), ensure_ascii=False))
            self.assertNotIn("--online", texto, nombre)
            self.assertNotIn("filtro profundo", texto, nombre)
        self.assertIn("«Preparar el texto»", para_panel("pide la opinión con «filtro profundo cv tu-cv.pdf --prompt» (los datos)"))


class TestPanel(BasePanel):
    def test_ofertas_con_su_titulo_y_no_con_el_nombre_del_archivo(self):
        self.iniciar()
        c = self.servidor.acciones.exigir()
        c.ruta("ofertas").mkdir(parents=True, exist_ok=True)
        (c.ruta("ofertas") / "junior-backend-acme-1234.txt").write_text("Desarrollador backend junior · Acme\nMadrid\n\nBuscamos…\n", encoding="utf-8")
        _, e = self.api("/api/estado")
        o = next(x for x in e["ofertas"] if x["nombre"] == "junior-backend-acme-1234")
        self.assertEqual(o["titulo"], "Desarrollador backend junior · Acme")

    def test_el_plan_avisa_si_has_cambiado_algo_despues(self):
        self.iniciar()
        self.trabajo("/api/plan/actualizar")
        _, e = self.api("/api/estado")
        self.assertFalse(e["plan"]["desactualizado"])
        self.subir_cv()
        c = self.servidor.acciones.exigir()
        despues = time.time() + 5
        for cv in c.ruta("cv").iterdir():
            os.utime(cv, (despues, despues))
        _, e = self.api("/api/estado")
        self.assertTrue(e["plan"]["desactualizado"])
        self.assertNotIn("cv", [f["area"] for f in e["plan"]["falta"]])

    def test_sin_plan_dice_solo_lo_que_falta(self):
        self.iniciar()
        _, e = self.api("/api/estado")
        self.assertIn("cv", [f["area"] for f in e["falta_sin_plan"]])
        self.subir_cv()
        _, e = self.api("/api/estado")
        self.assertNotIn("cv", [f["area"] for f in e["falta_sin_plan"]])

    def test_las_respuestas_del_panel_no_llevan_comandos(self):
        self.iniciar()
        _, e = self.api("/api/candidaturas")
        self.assertNotRegex(json.dumps(e, ensure_ascii=False), r"filtro (inicio|seguimiento)")


class TestEntrevistaSinContradicciones(BaseEntrevista):
    def repo_con_tests(self):
        ruta = self.repo_flojo("contests")
        w(ruta, "test/reservas.test.js", "test('no solapa', () => { expect(1).toBe(1); });\n")
        w(ruta, "package.json", '{"name":"x","scripts":{"test":"jest"},"dependencies":{"express":"4"},"devDependencies":{"jest":"29"}}')
        return ruta

    def test_sin_tests_la_guia_de_la_ia_no_dice_que_escribes_tests(self):
        siempre = {p["id"]: p for p in self.preguntas(self.entrevista(self.repo_flojo()), "siempre")}
        self.assertNotIn("escribo el test", siempre["ia"]["guia"]["hice"])
        self.assertIn("lo pruebo a mano", siempre["ia"]["guia"]["hice"])

    def test_con_tests_no_pregunta_por_que_no_hay_tests(self):
        textos = [p["texto"] for p in self.preguntas(self.entrevista(self.repo_con_tests()))]
        self.assertFalse([t for t in textos if t.startswith("No veo tests")])

    def test_no_repite_mejor_aun(self):
        for p in self.preguntas(self.entrevista(self.repo_flojo()), "puntos-debiles"):
            self.assertLessEqual(p["como_responder"].lower().count("mejor aún"), 1, p["como_responder"])

    def test_el_resumen_suma_lo_mismo_que_el_total(self):
        informe = self.entrevista(self.repo_flojo())
        self.assertEqual(sum(informe.extra["por_fuente"].values()), len(informe.extra["preguntas"]))
        for fuente, n in informe.extra["por_fuente"].items():
            if n:
                self.assertIn(str(n), informe.resumen)


if __name__ == "__main__":
    unittest.main()

    def test_h7_el_agradecimiento_cierra_sin_marcar_genero(self):
        textos = json.dumps(datos.cargar("mensajes"), ensure_ascii=False)
        self.assertNotIn("Quedo atento", textos)
        self.assertIn("Quedo pendiente de los siguientes pasos", textos)
