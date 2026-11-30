"""Analizador de viñetas (nucleo/vinetas.py): verbo, tecnología, cifra con sentido y enlace o decisión."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import datos, vinetas

# (línea, ¿verbo?, ¿tecnología?, ¿cifra?, ¿enlace o decisión?)
CASOS = [
    ("Desarrollé una API REST con Spring Boot que atiende 2.000 peticiones al día", 1, 1, 1, 0),
    ("• Reduje el tiempo de carga un 40% usando caché con Redis", 1, 1, 1, 0),
    ("- Implementé 35 tests con JUnit y los integré en GitHub Actions (CI)", 1, 1, 1, 1),
    ("Migré la base de datos de MySQL a PostgreSQL sin perder ningún registro", 1, 1, 0, 0),
    ("Automaticé el despliegue en Docker; el repo está en https://github.com/ana/app", 1, 1, 0, 1),
    ("Diseñé la interfaz en React con 12 pantallas y accesibilidad AA", 1, 1, 1, 0),
    ("Built a REST API in Node.js serving 500 requests per minute", 1, 1, 1, 0),
    ("Reduced response time by 35% after adding an index in PostgreSQL", 1, 1, 1, 0),
    ("Deployed the app on Vercel, demo at https://app.vercel.app", 1, 0, 0, 1),
    ("Optimicé una consulta SQL y bajó de 800 ms a 90 ms", 1, 1, 1, 0),
    ("Lideré un equipo de 4 personas durante el hackathon", 1, 0, 1, 0),
    ("Creé un bot de Telegram en Python que ahorra 3 horas a la semana", 1, 1, 1, 0),
    ("Participé en el desarrollo de una aplicación web", 1, 0, 0, 0),
    ("Responsable de tareas varias en el proyecto", 0, 0, 0, 0),
    ("Trabajo en equipo y ganas de aprender", 0, 0, 0, 0),
    ("Proyecto fin de grado sobre aplicaciones móviles", 0, 0, 0, 0),
    ("Aplicación de gestión de tareas hecha con Angular", 0, 1, 0, 0),
    ("Uso de Git y metodologías ágiles", 0, 1, 0, 0),
    ("Escribí tests unitarios con Jest para el módulo de pagos", 1, 1, 0, 1),
    ("Documenté las decisiones de arquitectura en un ADR", 1, 0, 0, 1),
    ("Prácticas en una empresa de software, 2022", 0, 0, 0, 0),
    ("Java 21 y Spring Boot 3", 0, 1, 0, 0),
    ("Trabajé con Python 3.11 y Django", 0, 1, 0, 0),
    ("Curso de 2023 sobre programación web", 0, 0, 0, 0),
    ("Versión v2.3 publicada el 12/05/2024", 0, 0, 0, 0),
    ("Desarrollé una app con Flutter publicada en la tienda", 1, 1, 0, 0),
    ("Colaboré con 3 compañeros usando Git y revisiones de código", 1, 1, 1, 0),
    ("Entrené un modelo de clasificación con scikit-learn, 92% de acierto", 1, 1, 1, 0),
    ("Configuré un pipeline de CI que ejecuta los tests en cada push", 1, 1, 0, 1),
    ("Modelé la base de datos con 9 tablas en PostgreSQL", 1, 1, 1, 0),
    ("Conocimientos de programación orientada a objetos", 0, 0, 0, 0),
    ("Led the migration of 20 endpoints from Express to Fastify", 1, 1, 1, 0),
    ("Fixed 15 bugs reported by users in the Android app", 1, 1, 1, 0),
    ("Added unit tests with Vitest", 1, 1, 0, 1),
    ("Hackathon 2024: segundo puesto", 0, 0, 0, 0),
    ("Integré la API de pagos de Stripe en el checkout", 1, 1, 0, 0),
    ("Aprendí Rust por mi cuenta", 1, 1, 0, 0),
    ("Mejoré la cobertura de tests del 20% al 78%", 1, 1, 1, 1),
    ("Contenedoricé la aplicación con Docker Compose", 1, 1, 0, 0),
    ("Publiqué el proyecto con una demo en línea", 1, 0, 0, 1),
    ("Dirigí la web de la asociación de estudiantes con más de 1.500 visitas al mes", 1, 0, 1, 0),
]


class TestVinetas(unittest.TestCase):
    def test_hay_al_menos_40_casos(self):
        self.assertGreaterEqual(len(CASOS), 40)

    def test_cada_caso(self):
        for linea, verbo, tec, cifra, enlace in CASOS:
            with self.subTest(linea):
                v = vinetas.analizar(linea)
                self.assertEqual(bool(verbo), bool(v.verbo), f"verbo: {v.verbo!r}")
                self.assertEqual(bool(tec), bool(v.tecnologias), f"tecnologías: {v.tecnologias}")
                self.assertEqual(bool(cifra), bool(v.cifra), f"cifra: {v.cifra!r}")
                self.assertEqual(bool(enlace), v.enlace or v.decision)

    def test_un_ano_una_fecha_o_una_version_no_son_una_cifra(self):
        for linea in ("Curso de 2023 sobre web", "Publicado el 12/05/2024", "Usé Java 21 y Spring Boot 3", "Subí la v2.3", "Python 3.11"):
            with self.subTest(linea):
                self.assertEqual("", vinetas.analizar(linea).cifra)

    def test_porcentaje_y_unidades_son_cifra(self):
        for linea in ("Reduje un 40% el tiempo", "Bajó de 800 ms a 90 ms", "Atiende 2.000 peticiones", "Hasta 3x más rápido", "Ahorra 5 horas"):
            with self.subTest(linea):
                self.assertTrue(vinetas.analizar(linea).cifra)

    def test_puntos_entre_0_y_1_y_la_falta_cuadra(self):
        completa = vinetas.analizar("Desarrollé una API con Spring Boot que atiende 2.000 peticiones, demo en https://x.dev")
        self.assertEqual(1.0, completa.puntos)
        self.assertEqual([], completa.falta)
        vacia = vinetas.analizar("Trabajo en equipo")
        self.assertEqual(0.0, vacia.puntos)
        self.assertEqual(4, len(vacia.falta))
        for linea, *_ in CASOS:
            v = vinetas.analizar(linea)
            self.assertTrue(0.0 <= v.puntos <= 1.0)
            self.assertEqual(4 - len(v.falta), sum(map(bool, (v.verbo, v.tecnologias, v.cifra, v.enlace or v.decision))))

    def test_quita_la_vineta_del_principio(self):
        self.assertEqual("Desarrollé una app", vinetas.analizar("  • Desarrollé una app").texto)
        self.assertEqual("Desarrollé una app", vinetas.analizar("1) Desarrollé una app").texto)

    def test_linea_vacia(self):
        v = vinetas.analizar("")
        self.assertEqual((0.0, 0), (v.puntos, v.longitud))


class TestVinetasCasosReales(unittest.TestCase):
    """Líneas que la prueba con agentes puntuó mal."""

    def test_verbos_que_faltaban(self):
        for linea in ("Aumenté un 100% las ventas de la tienda con Shopify", "Gestioné 200 tickets de soporte al mes con Zendesk", "Handled 1.5M requests/day with Go",
                      "Desarrollamos una API con FastAPI y 24 tests", "Realicé la migración de la base de datos a PostgreSQL"):
            with self.subTest(linea):
                self.assertTrue(vinetas.analizar(linea).verbo, linea)

    def test_cifras_que_se_perdian(self):
        for linea in ("Procesé 1.5M requests al día", "Alcancé 2023 usuarios activos en la app", "Participé en 3 proyectos reales con Django", "Gestioné 200 tickets"):
            with self.subTest(linea):
                self.assertTrue(vinetas.analizar(linea).cifra, linea)

    def test_dedicacion_no_es_resultado(self):
        for linea in ("Curso de 300 horas de Java en Udemy", "Dediqué 100 horas a estudiar Python por mi cuenta", "Calificación 9,5 puntos en el TFG con Java",
                      "Trabajé 40 horas semanales en Odoo"):
            with self.subTest(linea):
                self.assertEqual("", vinetas.analizar(linea).cifra, linea)

    def test_un_enlace_a_github_no_es_la_tecnologia_git(self):
        self.assertNotIn("Git", vinetas.analizar("Código y demo en github.com/lucia/pista-de-baile con README").tecnologias)

    def test_demostracion_o_documente_no_son_una_decision(self):
        for linea in ("Realicé una demostración al equipo de dirección", "Documenté el código de todo el módulo de reservas", "Participé en un contest de programación"):
            with self.subTest(linea):
                self.assertFalse(vinetas.analizar(linea).decision, linea)
        self.assertTrue(vinetas.analizar("Preparé una demo con datos reales para el cliente").decision)

    def test_las_cabeceras_con_fecha_no_son_lineas_flojas(self):
        lineas = ["2023 - 2024 Prácticas en Acme SL Madrid", "Hackathon 2024: segundo puesto de 40 equipos", "Intern, Foo Inc. 2022 - 2023 (remoto)",
                  "Desarrollé una API con FastAPI que atiende 500 peticiones por minuto"]
        textos = [v.texto for v in vinetas.analizar_todas(lineas)]
        self.assertEqual(["Desarrollé una API con FastAPI que atiende 500 peticiones por minuto"], textos)

    def test_el_resumen_acota_las_lineas_que_enseña(self):
        tope = datos.inteligencia()["vinetas"]["max_lineas_en_resumen"]
        resumen = vinetas.resumen([f"Línea número {i} que no dice nada concreto de verdad" for i in range(tope + 50)])
        self.assertEqual(tope + 50, resumen["total"])
        self.assertEqual(tope, len(resumen["lineas"]))


if __name__ == "__main__":
    unittest.main()
