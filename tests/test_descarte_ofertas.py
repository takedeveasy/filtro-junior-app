"""Las ofertas que no son de programación se descartan igual en el buscador y en una oferta pegada a mano."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.modulos.buscador import motor

NO_ES_PROGRAMACION = {
    "QA manual": ("Tester QA manual junior · Acme", "Ejecutarás casos de prueba en Java y SQL.\nExperiencia con Jira."),
    "preventa": ("Ingeniero/a de preventa", "Apoyarás al equipo comercial con demos. Conocimientos de Python y SQL."),
    "comercial": ("Técnico comercial IT junior", "Buscamos perfil con Java."),
    "soporte": ("Técnico de soporte junior", "Atención a usuarios. Python deseable."),
    "pruebas manuales en la cabecera": ("Junior en calidad", "Realizarás pruebas manuales de la aplicación.\nJava y SQL."),
}
SI_ES_PROGRAMACION = {
    "QA automation": ("QA Automation Engineer junior", "Automatizarás pruebas con Java, Selenium y SQL.\nExperiencia con Jira."),
    "backend con soporte": ("Desarrollador backend junior", "Desarrollarás APIs con Java y Spring Boot y darás soporte a producción."),
}


def bruta(titulo, descripcion):
    return {"portal": "test", "id": "1", "titulo": titulo, "descripcion": descripcion, "empresa": "Acme", "url": "https://example.com/1", "ciudad": "Valencia"}


class TestDescarte(unittest.TestCase):
    def test_oferta_pegada_a_mano(self):
        for nombre, (titulo, texto) in NO_ES_PROGRAMACION.items():
            with self.subTest(nombre):
                informe = modulo_oferta.analizar(f"{titulo}\n{texto}", None)
                self.assertEqual(informe.etiqueta, "No es un puesto de programación")
                self.assertEqual(informe.nota, -1)
                self.assertIsNone(informe.extra["encaje"])
                self.assertEqual(informe.hallazgos[0].id, "oferta.no-programacion")
                self.assertEqual(informe.extra["requisitos"], [])
                self.assertNotIn("No reconozco", " ".join(informe.avisos))
        for nombre, (titulo, texto) in SI_ES_PROGRAMACION.items():
            with self.subTest(nombre):
                informe = modulo_oferta.analizar(f"{titulo}\n{texto}", None)
                self.assertNotEqual(informe.etiqueta, "No es un puesto de programación")
                self.assertFalse(informe.extra["no_programacion"])

    def test_buscador(self):
        ahora = datetime.now(timezone.utc)
        for nombre, (titulo, texto) in NO_ES_PROGRAMACION.items():
            with self.subTest(nombre):
                o = motor.normalizar(bruta(titulo, texto), ahora)
                self.assertIn("No es un puesto de programación", motor.motivo_de_descarte(o, ahora))
        for nombre, (titulo, texto) in SI_ES_PROGRAMACION.items():
            with self.subTest(nombre):
                o = motor.normalizar(bruta(titulo, texto), ahora)
                self.assertNotIn("programación", motor.motivo_de_descarte(o, ahora))


class TestLecturaDeAlternativas(unittest.TestCase):
    def test_la_o_solo_une_lo_que_tiene_al_lado(self):
        from filtro_junior.modulos.oferta.requisitos import clasificar
        pedidos = {r.tecnologia: r.alternativas for r in clasificar("Requisitos: Docker, Terraform o Ansible, Linux, Git")}
        self.assertEqual(pedidos, {"Docker": ["Terraform", "Ansible"], "Linux": [], "Git": []})
        self.assertEqual({r.tecnologia: r.alternativas for r in clasificar("Java, Python o Kotlin")}, {"Java": ["Python", "Kotlin"]})


class TestEncaje(unittest.TestCase):
    def encaje(self, titulo, texto):
        o = motor.normalizar(bruta(titulo, texto), datetime.now(timezone.utc))
        return motor.encaje(o, ["Python", "SQL"], ["Valencia"])[0]

    def test_una_oferta_devops_que_nombra_python_de_pasada_no_encaja_como_una_de_python(self):
        devops = self.encaje("DevOps Engineer junior", "Requisitos: Docker, Kubernetes, AWS, Terraform y Jenkins. Se valora Python para scripts.")
        python = self.encaje("Desarrollador Python junior", "Requisitos: Python, SQL y Git. Se valora Docker.")
        self.assertLess(devops, 65)
        self.assertGreater(python, devops + 15)


if __name__ == "__main__":
    unittest.main()
