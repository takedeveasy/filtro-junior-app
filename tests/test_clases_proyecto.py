"""Punto 3 del plan de mejoras · clase de proyecto y ecosistema: nada de consejos de Node donde no tocan."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixtures import commit, git, w

from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.linkedin import propuestas
from filtro_junior.modulos.repo import clase
from filtro_junior.modulos.repo.repo import cargar
from filtro_junior.nucleo import datos
from filtro_junior.plan import candidatura as cand
from filtro_junior.plan import inicio

NODE = re.compile(r"\b(npm|pnpm|yarn|node|vercel|netlify|vite|package\.json|package-lock|eslint|vitest|jest|biome)\b", re.I)


def _movil(r):
    w(r, "README.md", "# NotasApp\n\nApp Android para tomar notas rápidas.\n\n## Tecnologías\n\nKotlin, Jetpack Compose.\n")
    w(r, "app/src/main/AndroidManifest.xml", "<manifest/>")
    w(r, "app/build.gradle.kts", 'plugins { id("com.android.application") }\n')
    w(r, "app/src/main/java/App.kt", "class App")


def _datos(r):
    w(r, "README.md", "# Ventas\n\nAnálisis de ventas con pandas.\n\n## Tecnologías\n\nPython, pandas, Jupyter.\n")
    w(r, "requirements.txt", "pandas\nscikit-learn\njupyter\n")
    w(r, "notebooks/analisis.ipynb", '{"cells":[]}')


def _infra(r):
    w(r, "README.md", "# Infra\n\nInfraestructura de una web en AWS con Terraform.\n\n## Tecnologías\n\nTerraform, AWS.\n")
    w(r, "main.tf", 'provider "aws" {}\n')


def _escritorio(r):
    w(r, "README.md", "# Inventario\n\nApp de escritorio para gestionar inventario.\n\n## Tecnologías\n\nC#, WPF.\n")
    w(r, "Inventario.csproj", '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><UseWPF>true</UseWPF></PropertyGroup></Project>')
    w(r, "MainWindow.xaml", "<Window/>")


def _java(r):
    w(r, "README.md", "# Biblioteca\n\nAPI REST de una biblioteca con Spring Boot.\n\n## Tecnologías\n\nJava, Spring Boot, JUnit.\n")
    w(r, "pom.xml", "<project><dependencies><dependency><artifactId>spring-boot-starter-web</artifactId></dependency></dependencies></project>")
    w(r, "src/main/java/App.java", "class App {}")


def _juego(r):
    w(r, "README.md", "# Plataformas\n\nJuego de plataformas 2D con Unity.\n\n## Tecnologías\n\nC#, Unity.\n")
    w(r, "ProjectSettings/ProjectVersion.txt", "m_EditorVersion: 2022.3.10f1")
    w(r, "Assets/Scripts/Player.cs", "class Player {}")
    w(r, "Plataformas.csproj", "<Project/>")


def _web(r):
    w(r, "README.md", "# Tienda\n\nTienda online con React.\n")
    w(r, "package.json", '{"name":"tienda","dependencies":{"react":"18.0.0"}}')


MUESTRAS = {
    "movil": (_movil, "movil", "gradle"), "datos": (_datos, "datos", "python"), "infra": (_infra, "infra", "terraform"),
    "escritorio": (_escritorio, "escritorio", "dotnet"), "java": (_java, "web-back", "maven"), "juego": (_juego, "videojuego", "unity"),
    "web": (_web, "web-front", "npm"),
}


def auditar(preparar, extra=None):
    with tempfile.TemporaryDirectory() as t:
        git(t, "init", "-q")
        preparar(t)
        if extra:
            extra(t)
        commit(t, "init", "2026-10-01T10:00:00")
        r = cargar(t)
        return r, modulo_repo.auditar(r)


class ClaseYEcosistemaTest(unittest.TestCase):
    def test_se_detectan(self):
        for nombre, (preparar, esperada, ecosistema) in MUESTRAS.items():
            with self.subTest(nombre):
                r, informe = auditar(preparar)
                self.assertEqual((r.clase, r.ecosistema), (esperada, ecosistema))
                self.assertEqual((informe.extra["clase"], informe.extra["ecosistema"]), (esperada, ecosistema))

    def test_front_y_back_juntos_son_full_stack(self):
        def preparar(r):
            w(r, "README.md", "# App\n")
            w(r, "frontend/package.json", '{"dependencies":{"react":"18"}}')
            w(r, "backend/package.json", '{"dependencies":{"express":"4"}}')
        self.assertEqual(auditar(preparar)[0].clase, "web-full")

    def test_electron_y_react_native_no_son_webs(self):
        def electron(r):
            w(r, "package.json", '{"dependencies":{"electron":"30","react":"18"}}')
        def native(r):
            w(r, "package.json", '{"dependencies":{"react-native":"0.74","react":"18"}}')
        self.assertEqual(auditar(electron)[0].clase, "escritorio")
        self.assertEqual(auditar(native)[0].clase, "movil")

    def test_un_repo_sin_pistas_no_tiene_clase(self):
        r, _ = auditar(lambda r: w(r, "README.md", "# Cosas\n"))
        self.assertEqual((r.clase, r.ecosistema), ("", ""))


class SinConsejosDeNodeTest(unittest.TestCase):
    def test_lo_que_falla_no_habla_de_node_en_proyectos_que_no_lo_usan(self):
        for nombre, (preparar, _, ecosistema) in MUESTRAS.items():
            if ecosistema == "npm":
                continue
            with self.subTest(nombre):
                _, informe = auditar(preparar)
                for h in informe.hallazgos:
                    if h.fraccion is not None and h.fraccion < 0.99:
                        self.assertIsNone(NODE.search(f"{h.como} {h.ejemplo}"), f"{h.id}: {h.como} / {h.ejemplo}")

    def test_cada_ecosistema_da_sus_comandos(self):
        _, java = auditar(_java)
        ci = next(h for h in java.hallazgos if h.id == "repo.ci-tests")
        self.assertIn("mvn test", ci.como)
        _, datos = auditar(_datos)
        self.assertIn("pytest", next(h for h in datos.hallazgos if h.id == "repo.tests-comando").como)
        _, infra = auditar(_infra)
        self.assertIn("terraform fmt", next(h for h in infra.hallazgos if h.id == "repo.linter").ejemplo)

    def test_una_web_con_node_conserva_el_consejo_generico(self):
        _, informe = auditar(_web)
        ci = next(h for h in informe.hallazgos if h.id == "repo.ci-tests")
        self.assertIn("npm", ci.como)

    def test_el_consejo_de_la_demo_es_el_de_su_clase(self):
        _, movil = auditar(_movil)
        demo = next(h for h in movil.hallazgos if h.id == "repo.demo")
        self.assertIn("APK", demo.como)
        _, back = auditar(_java)
        self.assertNotRegex(next(h for h in back.hallazgos if h.id == "repo.demo").como, r"Vercel|Netlify")


class DemoPorClaseTest(unittest.TestCase):
    def demo(self, preparar, readme_extra):
        def extra(r):
            w(r, "README.md", Path(r, "README.md").read_text() + "\n" + readme_extra + "\n")   # sin encoding: `w` escribe con el del sistema
        _, informe = auditar(preparar, extra)
        return next(h for h in informe.hallazgos if h.id == "repo.demo")

    def test_un_apk_en_las_releases_es_la_demo_de_una_app_movil(self):
        self.assertEqual(self.demo(_movil, "**Descarga:** https://github.com/ana/notasapp/releases").fraccion, 0.5)      # A-3: sin --online es «posible»

    def test_un_notebook_publicado_es_la_demo_de_un_proyecto_de_datos(self):
        self.assertEqual(self.demo(_datos, "Notebook: https://nbviewer.org/github/ana/ventas/blob/main/notebooks/analisis.ipynb").fraccion, 0.5)      # A-3

    def test_el_diagrama_y_el_plan_son_la_demo_de_infraestructura(self):
        self.assertEqual(self.demo(_infra, "![Diagrama de la arquitectura](docs/arquitectura.png)").fraccion, 1)

    def test_una_release_es_la_demo_de_una_app_de_escritorio(self):
        self.assertEqual(self.demo(_escritorio, "[Descarga](https://github.com/ana/inventario/releases)").fraccion, 0.5)      # A-3

    def test_sin_demo_sigue_en_cero(self):
        self.assertEqual(self.demo(_movil, "").fraccion, 0)

    def test_una_release_no_vale_como_demo_de_una_web(self):
        self.assertEqual(self.demo(_web, "[Descarga](https://github.com/ana/tienda/releases)").fraccion, 0)


class DespliegueTest(unittest.TestCase):
    def despliegue(self, preparar, extra):
        _, informe = auditar(preparar, extra)
        return next(h for h in informe.hallazgos if h.id == "repo.despliegue")

    def test_terraform_cuenta_como_despliegue_de_infraestructura(self):
        self.assertEqual(self.despliegue(_infra, None).fraccion, 1)

    def test_fastlane_cuenta_como_despliegue_de_una_app_movil(self):
        self.assertEqual(self.despliegue(_movil, lambda r: w(r, "fastlane/Fastfile", "lane :beta do\nend\n")).fraccion, 1)

    def test_sin_nada_no_hay_despliegue(self):
        self.assertEqual(self.despliegue(_movil, None).fraccion, 0)


class ConsejoTest(unittest.TestCase):
    def test_el_consejo_se_formatea_con_los_comandos_del_ecosistema(self):
        r, _ = auditar(_datos)
        c = clase.consejo(r, "repo.gitignore")
        self.assertIn("__pycache__", c["ejemplo"])

    def test_cada_clase_recibe_consejos_de_su_stack_y_no_de_otro(self):
        def como(preparar, id_):
            _, informe = auditar(preparar)
            h = next(h for h in informe.hallazgos if h.id == id_)
            return f"{h.como} {h.ejemplo}"
        tests_infra = como(_infra, "repo.tests")
        self.assertNotIn("lógica de negocio", tests_infra)
        self.assertIn("terraform test", tests_infra)
        arrancar_android = como(_movil, "repo.readme-arrancar")
        self.assertNotIn("gradlew run", arrancar_android)
        self.assertIn("installDebug", arrancar_android)

        def laravel(r):
            w(r, "README.md", "# Reservas\n\nWeb de reservas con Laravel.\n\n## Tecnologías\n\nPHP, Laravel.\n")
            w(r, "composer.json", '{"require": {"laravel/framework": "^11.0"}}')
            w(r, "app/Http/Controllers/ReservaController.php", "<?php class ReservaController {}")
        demo_laravel = como(laravel, "repo.demo")
        self.assertNotIn("la API", demo_laravel)
        self.assertNotIn("/docs", demo_laravel)
        self.assertIn("API", como(_java, "repo.demo"))      # Spring Boot sigue con el consejo de una API

    def test_los_ecosistemas_con_lockfile_propio_dan_su_comando(self):
        r, _ = auditar(_datos)
        self.assertIn("uv lock", clase.consejo(r, "repo.lockfile")["ejemplo"])


class RolDeLinkedInTest(unittest.TestCase):
    def test_el_rol_sigue_al_tipo_de_proyecto(self):
        casos = {("Python", "Pandas"): "de datos", ("Terraform", "Docker"): "de infraestructura", ("C#", "WPF"): "de escritorio",
                 ("C#", "Unity"): "de videojuegos", ("Kotlin", "Android"): "móvil", ("Java", "Spring Boot"): "backend",
                 ("Django", "Pandas"): "de datos"}
        for tecnologias, rol in casos.items():
            self.assertEqual(propuestas.rol_de(list(tecnologias)), rol, tecnologias)

    def test_el_titular_usa_el_rol(self):
        self.assertTrue(propuestas.titular(["Python", "Pandas"], None).startswith("Analista de datos junior"))


class TratamientoTest(unittest.TestCase):
    def test_cada_tratamiento_nombra_al_usuario_como_prefiere(self):
        base = "Desarrollador/a backend junior. Busco mi primer puesto como desarrollador/a backend."
        esperado = {"ambos": base, "masculino": "Desarrollador backend junior. Busco mi primer puesto como desarrollador backend.",
                    "femenino": "Desarrolladora backend junior. Busco mi primer puesto como desarrolladora backend.",
                    "neutro": "Perfil de desarrollo backend junior. Busco mi primer puesto como perfil de desarrollo backend."}
        for tratamiento, texto in esperado.items():
            self.assertEqual(propuestas.con_tratamiento(base, tratamiento), texto)

    def test_las_propuestas_completas_lo_aplican(self):
        todas = propuestas.todas("Ana", "fp", ["Java"], "Madrid", "", None, [], [], tratamiento="femenino")
        textos = " ".join(p["texto"] for p in todas)
        self.assertIn("Desarrolladora", textos)
        self.assertNotIn("Desarrollador/a", textos)

    def test_se_guarda_en_la_candidatura_y_el_valor_por_defecto_no_ensucia_el_archivo(self):
        with tempfile.TemporaryDirectory() as t:
            actual = inicio.valores_por_defecto(Path(t))
            actual.nombre = "Ana"
            self.assertNotIn("tratamiento", actual.a_dict())
            nueva = inicio.desde_opciones(actual, {"tratamiento": "neutro"})
            self.assertEqual(nueva.tratamiento, "neutro")
            self.assertEqual(nueva.a_dict()["tratamiento"], "neutro")

    def test_un_tratamiento_desconocido_se_rechaza(self):
        with self.assertRaises(cand.ErrorCandidatura):
            cand.validar_tratamiento("otro")


class TecnologiasNuevasTest(unittest.TestCase):
    def test_se_reconocen_en_las_ofertas(self):
        for texto, esperada in (("Python con pandas", "Pandas"), ("Terraform y AWS", "Terraform"), ("Desarrollo en WPF", "WPF"),
                                ("Motor Unity", "Unity"), ("scikit-learn", "Scikit-learn")):
            self.assertIn(esperada, datos.encontrar_tecnologias(texto), texto)

    def test_cada_tecnologia_con_preguntas_existe_en_el_diccionario(self):
        conocidas = set(datos.tecnologias())
        self.assertEqual(set(datos.cargar("entrevista")["stack"]) - conocidas, set())

    def test_los_repos_verifican_pandas_y_terraform(self):
        for preparar, esperada in ((_datos, "Pandas"), (_infra, "Terraform")):
            with tempfile.TemporaryDirectory() as t:
                git(t, "init", "-q")
                preparar(t)
                commit(t, "init", "2026-10-01T10:00:00")
                r = cargar(t)
                self.assertIn(esperada, perfil_de(r, modulo_repo.auditar(r)).tecnologias)


class WebGanaADatosTest(unittest.TestCase):
    """G7 (ronda 6): una app con Django/Flask/FastAPI/Laravel que usa pandas es una web, no un proyecto de datos."""

    def _app(self, requisitos, extra=None):
        def preparar(r):
            w(r, "README.md", "# App\n\nPanel de ventas.\n")
            w(r, "requirements.txt", requisitos)
            w(r, "app/main.py", "x = 1\n")
            if extra:
                extra(r)
        return preparar

    def test_django_flask_fastapi_con_pandas_son_web_back(self):
        for marco in ("django", "flask", "fastapi"):
            with self.subTest(marco):
                r, informe = auditar(self._app(f"{marco}\npandas\nmatplotlib\n"))
                self.assertEqual(r.clase, "web-back")
                self.assertEqual(informe.extra["clase"], "web-back")
                texto = " ".join(f"{h.como} {h.ejemplo}" for h in informe.hallazgos)
                self.assertNotRegex(texto, r"(?i)notebook")

    def test_laravel_con_un_notebook_es_web_back(self):
        def preparar(r):
            w(r, "README.md", "# Tienda\n")
            w(r, "composer.json", '{"require":{"laravel/framework":"^11.0"}}')
            w(r, "analisis/prueba.ipynb", '{"cells":[]}')
        self.assertEqual(auditar(preparar)[0].clase, "web-back")

    def test_django_con_front_en_node_es_full_stack(self):
        def extra(r):
            w(r, "frontend/package.json", '{"dependencies":{"react":"18"}}')
        self.assertEqual(auditar(self._app("django\npandas\n", extra))[0].clase, "web-full")

    def test_un_proyecto_de_datos_sin_web_sigue_siendo_datos(self):
        self.assertEqual(auditar(_datos)[0].clase, "datos")
        self.assertEqual(auditar(self._app("streamlit\npandas\n"))[0].clase, "datos")

    def test_otras_clases_no_se_ven_afectadas_por_una_web(self):
        def extra(r):
            w(r, "app/src/main/AndroidManifest.xml", "<manifest/>")
        self.assertEqual(auditar(self._app("flask\npandas\n", extra))[0].clase, "movil")


if __name__ == "__main__":
    unittest.main()
