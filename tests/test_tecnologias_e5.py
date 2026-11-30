"""E5 (A2 + D5): las tecnologías no salen de las URLs, y se reconocen las que faltaban sin confundir las que ya estaban."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.nucleo import datos


def cv(texto):
    return modulo_cv.evidencia(Documento(texto, 1, "pdf"))


class TestSinEnlaces(unittest.TestCase):
    def test_un_enlace_no_nombra_tecnologias_y_conserva_las_posiciones(self):
        texto = "Código en https://github.com/ana/git-tools y www.docker.com/ana, mira ana@git.com"
        limpio = datos.sin_enlaces(texto)
        self.assertEqual(len(limpio), len(texto))
        self.assertEqual(datos.encontrar_tecnologias_sin_enlaces(texto), [])
        self.assertEqual(datos.encontrar_tecnologias_sin_enlaces("Uso Git y Docker. Repo: github.com/ana/pistalibre"), ["Git", "Docker"])

    def test_no_se_come_las_tecnologias_con_punto(self):
        for texto, esperado in (("ASP.NET Core y Node.js", {".NET", "Node.js"}), ("Next.js y Vue.js", {"Next.js", "Vue"})):
            self.assertTrue(esperado <= set(datos.encontrar_tecnologias_sin_enlaces(texto)), texto)

    def test_el_cv_no_demuestra_git_por_un_enlace(self):
        evidencia = cv("Ana\nDesarrolladora junior\nProyecto\nPistaLibre · API de reservas · github.com/ana/pistalibre\nHabilidades\nJava\n")
        self.assertNotIn("Git", evidencia.niveles)
        evidencia = cv("Ana\nDesarrolladora junior\nProyecto\nPistaLibre · API de reservas con Git y GitHub Actions\nHabilidades\nJava\n")
        self.assertEqual(evidencia.niveles["Git"], "demostrado")

    def test_una_oferta_con_un_enlace_no_pide_git(self):
        informe = modulo_oferta.analizar("Requisitos\n- Java\n- Conoce nuestro código en github.com/empresa/api\n")
        self.assertEqual([r["tecnologia"] for r in informe.extra["requisitos"]], ["Java"])


class TestTecnologiasNuevas(unittest.TestCase):
    def assertReconoce(self, texto, tecnologia):
        self.assertIn(tecnologia, datos.encontrar_tecnologias(texto), texto)

    def assertNoReconoce(self, texto, tecnologia):
        self.assertNotIn(tecnologia, datos.encontrar_tecnologias(texto), texto)

    def test_las_que_faltaban(self):
        casos = {
            "Shopify": ["Tienda en Shopify con Liquid", "shopify"], "Rails": ["Ruby on Rails", "API con Rails 7"], "Vite": ["React con Vite"],
            "Stripe": ["Pagos con Stripe"], "OAuth/JWT": ["Login con OAuth2", "autenticación JWT", "OAuth 2.0"],
            "Excel": ["Informes en Excel", "Microsoft Excel avanzado"], "NLP": ["Proyecto de NLP", "Natural Language Processing"],
            "C++": ["C++ moderno", "C/C++", "Python y C++."], "Firebase": ["Firebase Auth"], "Sass": ["Estilos con SASS", "SCSS"],
            "Airflow": ["Pipelines con Airflow"], "Celery": ["Tareas con Celery y Redis"], "UIKit": ["App iOS con UIKit"],
            "R": ["Análisis en lenguaje R", "tidyverse y ggplot2", "RStudio"], "JUnit": ["JUnit5", "JUnit 5", "tests con JUnit"],
        }
        for tecnologia, textos in casos.items():
            for texto in textos:
                self.assertReconoce(texto, tecnologia)

    def test_no_se_confunden_con_palabras_comunes(self):
        for texto, tecnologia in (("You excel at communication", "Excel"), ("la R de Real Madrid", "R"), ("C y C#", "C++"), ("Rule 5 rails guard", "Rails"),
                                  ("a stripe of paint", "Stripe"), ("vitesse", "Vite"), ("tickets de soporte", "Excel")):
            self.assertNoReconoce(texto, tecnologia)

    def test_spring_a_secas_no_es_spring_boot(self):
        self.assertEqual([t for t in datos.encontrar_tecnologias("Spring Boot") if t.startswith("Spring")], ["Spring Boot"])
        self.assertEqual([t for t in datos.encontrar_tecnologias("Spring Security y Spring Data") if t.startswith("Spring")], ["Spring"])
        self.assertEqual([t for t in datos.encontrar_tecnologias("<artifactId>spring-boot-starter-web</artifactId>") if t.startswith("Spring")], ["Spring Boot"])
        self.assertTrue({"Spring", "Java"} <= datos.cubiertas_por(["Spring Boot"]))
        self.assertTrue("Java" in datos.cubiertas_por(["Spring"]))

    def test_go_con_contexto(self):
        for texto in ("Golang", "go.mod", "Python, Go, Rust", "- Go\n- Docker", "Experiencia con Go", "Microservicios en Go", "Go y Rust", "Go developer",
                      "python, go, rust"):
            self.assertReconoce(texto, "Go")
        for texto in ("Let's go, team!", "Go to market", "Go ahead", "let it go", "ir a go-live"):
            self.assertNoReconoce(texto, "Go")

    def test_las_ofertas_piden_lo_nuevo_y_go_no_se_lee_como_microservicios(self):
        piden = lambda texto: [r["tecnologia"] for r in modulo_oferta.analizar(texto).extra["requisitos"]]  # noqa: E731
        self.assertEqual(piden("Requisitos\n- Java y JUnit5\n- Firebase"), ["Java", "JUnit", "Firebase"])
        self.assertEqual(sorted(piden("Requisitos\n- Microservicios en Go")), ["Go", "Microservicios"])
        self.assertEqual(piden("Requisitos\n- Go"), ["Go"])


if __name__ == "__main__":
    unittest.main()
