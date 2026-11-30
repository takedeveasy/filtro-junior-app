"""A-5 (G9, G10, G17): el diccionario conoce lo que piden las ofertas de QA, .NET, Android y React, y el encaje no regala nada."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.oferta import menciones
from filtro_junior.nucleo import datos

NUEVAS = {
    "Room": ["Persistencia con Room y Flow", "Android con Kotlin, Room y Coroutines", "androidx.room"],
    "ISTQB": ["Certificación ISTQB", "Se valora ISTQB Foundation"],
    "ASP.NET Core": ["API con ASP.NET Core", "Experiencia en ASP.NET Core 8"],
    "Entity Framework Core": ["Entity Framework Core", "EF Core y SQL Server", "Entity Framework"],
    "xUnit": ["Tests con xUnit", "xUnit.net y Moq"],
    "Katalon": ["Katalon Studio o TestComplete", "Experiencia con Katalon"],
    "TestRail": ["Gestión de casos en TestRail"],
    "Zephyr": ["Jira con Zephyr Scale"],
    "Xray": ["Jira Xray", "Plugin Xray para Jira"],
    "Postman": ["Pruebas de API con Postman"],
    "Gherkin": ["Escenarios en Gherkin", "BDD con Cucumber"],
    "Appium": ["Automatización móvil con Appium"],
    "TanStack Query": ["Datos con TanStack Query", "React Query"],
    "Zustand": ["Estado con Zustand"],
    "Jetpack Compose": ["UI con Compose", "Kotlin y Compose", "Jetpack Compose"],
}


class TestTecnologiasNuevas(unittest.TestCase):
    def test_cada_una_se_reconoce(self):
        for nombre, frases in NUEVAS.items():
            for frase in frases:
                with self.subTest(tecnologia=nombre, frase=frase):
                    self.assertIn(nombre, datos.encontrar_tecnologias(frase))

    def test_no_se_confunden_con_palabras_comunes(self):
        for nombre, frase in (("Jetpack Compose", "Docker Compose para levantar la base de datos"), ("Jetpack Compose", "docker-compose up"),
                              ("Xray", "Radiografía y X-ray del paciente"), ("Zephyr", "Zephyr RTOS embebido")):
            with self.subTest(frase=frase):
                self.assertNotIn(nombre, datos.encontrar_tecnologias(frase))

    def test_lo_que_ya_se_reconocia_sigue_igual(self):
        self.assertEqual(datos.encontrar_tecnologias("JavaScript y Docker Compose"), ["JavaScript", "Docker"])
        self.assertIn(".NET", datos.encontrar_tecnologias("ASP.NET"))

    def test_implicaciones(self):
        imp = datos.implicaciones()
        self.assertLessEqual({".NET", "C#"}, set(imp["ASP.NET Core"]))
        self.assertLessEqual({".NET", "C#", "SQL"}, set(imp["Entity Framework Core"]))
        self.assertLessEqual({"C#", "Testing"}, set(imp["xUnit"]))
        for qa in ("Katalon", "TestRail", "Zephyr", "Xray", "Gherkin", "Appium"):
            self.assertIn("Testing", imp[qa], qa)
        self.assertIn("React", imp["Zustand"])
        self.assertIn("React", imp["TanStack Query"])


class TestMencionesXOY(unittest.TestCase):
    def test_una_linea_x_o_y_se_lee_entera(self):
        sin = menciones.sin_reconocer("Requisitos\n- Java\n- Katalon Studio o TestComplete\n")
        self.assertEqual(["TestComplete"], sin)

    def test_x_o_y_con_dos_desconocidas(self):
        sin = menciones.sin_reconocer("Requisitos\n- Experiencia con Java\n- Conocimientos de Helm o Pulumi\n")
        self.assertEqual(["Helm", "Pulumi"], sin)


class TestEncajeHonesto(unittest.TestCase):
    CV = "Ana\nProyecto\nApp con Java y Spring Boot, 24 tests\nFormación\nCFGS DAW · Inglés B1\nHabilidades\nJava, Scrum, Jira\n"

    def estados(self, oferta, cv=None):
        from filtro_junior.modulos import cv as modulo_cv
        from filtro_junior.modulos import oferta as modulo_oferta
        from filtro_junior.modulos.cv.lectura import Documento
        informe = modulo_oferta.analizar(oferta, modulo_cv.evidencia(Documento(cv or self.CV, 1, "pdf")))
        return {r["tecnologia"]: r["estado"] for r in informe.extra["requisitos"]}

    def test_ingles_fluido_con_b1_es_solo_nombrado(self):
        for pide in ("Inglés fluido", "Inglés avanzado (C1)", "Nivel alto de inglés: C1", "Fluent English"):
            with self.subTest(pide):
                self.assertEqual(self.estados(f"Requisitos\n- Java\n- {pide}")["Inglés"], "nombrado")

    def test_ingles_con_el_nivel_pedido_o_sin_nivel_pedido_sigue_demostrado(self):
        self.assertEqual(self.estados("Requisitos\n- Java\n- Inglés B1")["Inglés"], "demostrado")
        self.assertEqual(self.estados("Requisitos\n- Java\n- Inglés")["Inglés"], "demostrado")
        self.assertEqual(self.estados("Requisitos\n- Java\n- Inglés fluido", self.CV.replace("B1", "C1"))["Inglés"], "demostrado")

    def test_ingles_sin_nivel_en_el_cv_no_se_toca(self):
        self.assertEqual(self.estados("Requisitos\n- Java\n- Inglés fluido", self.CV.replace(" · Inglés B1", "").replace("Habilidades\n", "Habilidades\nInglés, "))["Inglés"],
                         "demostrado")

    def test_una_oferta_de_qa_con_herramientas_que_el_cv_no_tiene_ya_no_encaja_al_100(self):
        from filtro_junior.modulos import oferta as modulo_oferta
        oferta = "QA Tester junior\nRequisitos\n- Katalon, TestRail y Xray\n- Postman y Gherkin\n- Appium\n- Java\n"
        from filtro_junior.modulos import cv as modulo_cv
        from filtro_junior.modulos.cv.lectura import Documento
        informe = modulo_oferta.analizar(oferta, modulo_cv.evidencia(Documento(self.CV, 1, "pdf")))
        self.assertLess(informe.extra["encaje"], 60)

    def test_tecnico_de_sistemas_se_compara_y_cuenta_como_rol(self):
        from filtro_junior.modulos import oferta as modulo_oferta
        informe = modulo_oferta.analizar("Técnico de sistemas junior\nRequisitos\n- Linux, Docker y Python\n", None)
        self.assertNotEqual(informe.etiqueta, "No es un puesto de programación")
        from filtro_junior.modulos.cv.reglas import ROL
        self.assertTrue(ROL.search("Técnico de sistemas junior · Linux, Docker y Python"))


if __name__ == "__main__":
    unittest.main()
