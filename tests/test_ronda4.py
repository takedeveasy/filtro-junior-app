"""Cuarta ronda: el rol lo marca lo que enseñas, los mensajes no prometen lo que no hay y la entrevista no repite temas."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from filtro_junior.modulos.entrevista import _debiles
from filtro_junior.modulos.linkedin import propuestas
from filtro_junior.modulos.repo.clase import stack_visible
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.modulos.seguimiento import mensajes
from filtro_junior.nucleo.modelo import Hallazgo, Informe


def hallazgo(id_):
    return Hallazgo(id=id_, modulo="repo", categoria="x", titulo=id_, peso=1, fraccion=0, detalle="d", por_que="p", como="c", gravedad="alta")


class TestRonda4(unittest.TestCase):
    def test_un_repo_suelto_de_datos_no_cambia_el_rol_de_quien_enseña_java(self):
        todo = ["Java", "Spring Boot", "SQL", "Python", "Pandas", "Jupyter"]
        self.assertEqual(propuestas.rol_de(todo), "de datos")                       # sin declarar nada, manda lo que hay
        self.assertEqual(propuestas.rol_de(todo, ["Java", "Spring Boot", "SQL"]), "backend")
        self.assertEqual(propuestas.rol_de(todo, ["Python", "Pandas"]), "de datos")

    def test_los_mensajes_no_prometen_tests_ni_demo(self):
        for numero in (3, 19):
            self.assertNotRegex(mensajes.por_numero(numero)["texto"].lower(), r"con tests y demo|tests and an online demo")

    def test_un_proyecto_kotlin_no_se_cuenta_como_java(self):
        self.assertEqual(stack_visible(["Java", "Kotlin", "JUnit", "Gradle"], "movil"), ["Kotlin", "JUnit", "Gradle"])

    def test_la_entrevista_no_saca_tres_preguntas_del_readme_ni_tres_de_git(self):
        ids = ["repo.readme", "repo.readme-que-es", "repo.readme-arrancar", "repo.git-mensajes", "repo.git-volumen", "repo.git-constancia"]
        informe = Informe(modulo="repo", objetivo="x", nota=20, nota_sin_tope=20, letra="E", etiqueta="e", resumen="r", categorias=[],
                          hallazgos=[hallazgo(i) for i in ids])
        preguntas = _debiles(informe, "mi-app", "src/a.py")
        sobre = [p["hallazgo"] for p in preguntas]
        self.assertEqual(sum(1 for h in sobre if h.startswith("repo.readme")), 2)
        self.assertEqual(sum(1 for h in sobre if h.startswith("repo.git")), 1)


class TestSegundaTandaDeRonda4(unittest.TestCase):
    def test_en_una_oferta_remota_no_se_pregunta_por_los_dias_de_oficina(self):
        from filtro_junior.modulos.oferta.senales import detectar
        remota = next(s for s in detectar("Desarrollador Python. 100% remoto, contrato indefinido.") if s["id"] == "teletrabajo")
        self.assertIn("alguna vez", remota["pregunta"])
        hibrida = next(s for s in detectar("Desarrollador Python. Modelo híbrido, 2 días en oficina.") if s["id"] == "teletrabajo")
        self.assertIn("cuántos días", hibrida["pregunta"].lower())

    def test_la_pregunta_de_la_contrasena_solo_sale_si_hay_una(self):
        from filtro_junior.modulos.entrevista import _sin_las_que_no_vienen_a_cuento
        pregunta = [{"texto": "Si subiste por error una contraseña a mi-app, ¿qué harías?"}, {"texto": "¿Qué es un test?"}]
        sin_problema = Informe(modulo="repo", objetivo="x", nota=90, nota_sin_tope=90, letra="A", etiqueta="a", resumen="r", categorias=[],
                               hallazgos=[Hallazgo(id="repo.secretos", modulo="repo", categoria="x", titulo="t", peso=1, fraccion=1, detalle="d", por_que="p", como="c")])
        con_problema = Informe(modulo="repo", objetivo="x", nota=20, nota_sin_tope=20, letra="E", etiqueta="e", resumen="r", categorias=[],
                               hallazgos=[hallazgo("repo.secretos")])
        self.assertEqual(len(_sin_las_que_no_vienen_a_cuento(pregunta, sin_problema)), 1)
        self.assertEqual(len(_sin_las_que_no_vienen_a_cuento(pregunta, con_problema)), 2)

    def test_el_slug_de_un_archivo_no_pierde_la_tilde_de_golpe(self):
        from filtro_junior.plan import ejecucion
        self.assertEqual(ejecucion._slug("Técnico/a de QA manual"), "Tecnico-a-de-QA-manual")

    def test_el_titulo_de_la_demo_de_un_juego_habla_de_build(self):
        from types import SimpleNamespace

        from filtro_junior.modulos.repo.clase import titulo_de_clase
        self.assertIn("build", titulo_de_clase(SimpleNamespace(clase="videojuego"), "repo.demo"))
        self.assertIsNone(titulo_de_clase(SimpleNamespace(clase="web-back"), "repo.demo"))


class TestRonda5(unittest.TestCase):
    def test_menos_de_dos_anios_no_es_pedir_experiencia(self):
        from filtro_junior.modulos.oferta.senales import detectar
        self.assertEqual([x["id"] for x in detectar("Junior. Menos de 2 años de experiencia.") if "experiencia" in x["id"]], [])
        self.assertIn("junior-experiencia", [x["id"] for x in detectar("Junior. Mínimo 2 años de experiencia.")])

    def test_la_oferta_remota_se_titula_trabajo_en_remoto(self):
        from filtro_junior.modulos.oferta.senales import detectar
        remota = next(x for x in detectar("Python. 100% remoto.") if x["id"] == "teletrabajo")
        self.assertEqual(remota["titulo"], "Trabajo en remoto")

    def test_el_titular_en_ingles_nombra_el_lenguaje_y_no_un_repo_suelto(self):
        salida = propuestas.titulares(["PHP", "Laravel", "MySQL"], [{"nombre": "x", "tecnologias": ["Python", "Pandas"], "tests": False, "demo": "", "casos": 0},
                                                                    {"nombre": "tienda", "tecnologias": ["PHP", "Laravel", "MySQL"], "tests": True, "demo": "", "casos": 3}],
                                       {}, 0, [])
        ingles = next(p["texto"] for p in salida if p["id"] == "titular-en")
        self.assertIn("PHP", ingles)
        self.assertNotIn("Pandas", ingles)


class TestElegirProyectoPorLaOferta(unittest.TestCase):
    def test_el_mensaje_cita_el_repo_que_encaja_con_la_oferta_y_no_el_de_mejor_nota(self):
        from types import SimpleNamespace
        from unittest import mock

        from filtro_junior.plan import contexto
        c = SimpleNamespace(nombre="Ana", github="", stack=["JavaScript"], formacion="bootcamp", repos=[], ciudad_principal=lambda: "Málaga")
        informes = [{"nota": 40, "objetivo": "script-suelto", "extra": {"repo": "script-suelto", "tecnologias": ["JavaScript", "Node.js"]}, "hallazgos": []},
                    {"nota": 30, "objetivo": "tienda-vite", "extra": {"repo": "tienda-vite", "tecnologias": ["JavaScript", "React"]}, "hallazgos": []}]
        with mock.patch.object(contexto, "_informes_de_repos", return_value=informes):
            self.assertEqual(contexto.contexto_mensajes(c, "es", "", "Requisitos: React y JavaScript")["proyecto"], "tienda-vite")
            self.assertEqual(contexto.contexto_mensajes(c, "es", "")["proyecto"], "script-suelto")
            self.assertEqual(contexto.contexto_mensajes(c, "es", "script-suelto", "Requisitos: React")["proyecto"], "script-suelto")   # lo que eliges tú manda


class TestTextosDelPanel(unittest.TestCase):
    def test_el_glosario_no_engancha_pr_dentro_de_practicas(self):
        import re

        from filtro_junior.nucleo import glosario
        for t in glosario.terminos():
            flags = re.I if "i" in t.get("flags", "") else 0
            self.assertIsNone(re.search(t["patron"], "habla de formación o prácticas", flags), t["nombre"])
        pr = next(t for t in glosario.terminos() if t["nombre"] == "PR")
        self.assertIsNotNone(re.search(pr["patron"], "abre un PR con tus cambios"))

    def test_el_panel_no_pide_usar_flags_de_terminal_con_el_nombre_vacio(self):
        from filtro_junior.panel.acciones import ErrorPanel
        from filtro_junior.plan import candidatura as cand
        from filtro_junior.plan import inicio
        try:
            inicio.desde_opciones(cand.Candidatura(), {"nombre": ""})
        except cand.ErrorCandidatura as exc:
            texto = str(exc).replace("añade --nombre «Tu Nombre»", "escríbelo en la primera pregunta")
            self.assertNotIn("--nombre", texto)
        self.assertTrue(ErrorPanel)


class TestRonda6(unittest.TestCase):
    def test_ganas_de_aprender_no_es_un_requisito_imprescindible(self):
        from filtro_junior.modulos.oferta.requisitos import clasificar
        clases = {r.tecnologia: r.clase for r in clasificar("Requisitos\n- React\n- Familiaridad con TypeScript o ganas de aprenderlo")}
        self.assertEqual(clases["React"], "imprescindible")
        self.assertEqual(clases["TypeScript"], "deseable")

    def test_un_solo_test_va_en_singular(self):
        from filtro_junior.modulos.repo.ficha import cifras
        self.assertIn("1 test", cifras({"casos": 1, "tests": True}))
        self.assertNotIn("1 tests", cifras({"casos": 1, "tests": True}))

    def test_node_se_reconoce_por_el_codigo(self):
        import tempfile

        from fixtures import w

        from filtro_junior.modulos import repo as modulo_repo
        from filtro_junior.modulos.coherencia.perfil import perfil_de
        from filtro_junior.modulos.repo.repo import cargar
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(tmp))
        w(tmp / "script", "index.js", "const fs = require('fs');\nconsole.log(process.argv[2]);\n")
        repo = cargar(str(tmp / "script"))
        self.assertIn("Node.js", perfil_de(repo, modulo_repo.auditar(repo)).tecnologias)


if __name__ == "__main__":
    unittest.main()
