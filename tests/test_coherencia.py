"""Fase 4 · `filtro coherencia`: lo que dices y no demuestras, lo que demuestras y no dices, y los enlaces CV ↔ repos. Sin red."""
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior import cli
from filtro_junior.modulos import coherencia
from filtro_junior.modulos.coherencia import PerfilRepo
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.repo.repo import borrar_temporal

CV = """Ana Pérez
Desarrolladora backend junior · Java
Proyecto
PistaLibre · API de reservas con Spring Boot y tests · CI en GitHub Actions · github.com/ana/pistalibre
Habilidades
Java, Spring Boot, TypeScript, Git
Formación
CFGS DAW · Inglés B2
"""

# Un repo que demuestra casi todo lo que dice el CV (todo salvo TypeScript).
PISTALIBRE = PerfilRepo(nombre="PistaLibre", github="ana/pistalibre", tecnologias=["Java", "Spring Boot", "Docker"], tests=True,
                        tests_solidos=True, casos=24, ci=True, ci_nombre="GitHub Actions", docker=True)
# Un repo con cosas que el CV no dice.
TIENDA = PerfilRepo(nombre="MiTienda", github="ana/mitienda", tecnologias=["Java", "Spring Boot", "Docker"], tests=True, tests_solidos=True,
                    casos=18, ci=True, ci_nombre="GitHub Actions", docker=True, demo=True, despliegue=True)
POBRE = PerfilRepo(nombre="apuntes", github="ana/apuntes", tecnologias=["Python"])


def analizar(texto, *perfiles, usuario=""):
    return coherencia.analizar(Documento(texto, 1, "pdf"), "cv.pdf", list(perfiles), usuario)


def por_id(informe, prefijo):
    return [h for h in informe.hallazgos if h.id.startswith("coherencia." + prefijo)]


class TestLoQueDicesYNoDemuestras(unittest.TestCase):
    def test_afirma_tests_ci_y_tecnologia_que_ningun_repo_tiene(self):
        informe = analizar(CV, POBRE)
        titulos = " | ".join(informe.extra["dices_sin_demostrar"])
        self.assertIn("tests", titulos)
        self.assertIn("CI", titulos)
        self.assertIn("Spring Boot", titulos)
        self.assertIn("TypeScript", titulos)
        suspensos = [h for h in por_id(informe, "dices-") if h.fraccion == 0]
        self.assertGreaterEqual(len(suspensos), 4)
        for h in suspensos:
            self.assertEqual(h.gravedad, "alta")
            self.assertTrue(h.evidencia, h.id)       # cita la línea del CV
        self.assertEqual(informe.nota, 0)

    def test_lo_que_respalda_un_repo_no_es_fallo_y_la_nota_es_el_porcentaje(self):
        informe = analizar(CV, PISTALIBRE)
        sin = informe.extra["dices_sin_demostrar"]
        self.assertEqual(len(sin), 1)
        self.assertIn("TypeScript", sin[0])               # lo único que ningún repo usa
        a = informe.extra["afirmaciones"]
        self.assertEqual(a["respaldadas"], a["total"] - 1)
        self.assertEqual(informe.nota, round(100 * a["respaldadas"] / a["total"]))

    def test_demo_en_un_correo_o_en_un_usuario_no_es_afirmar_una_demo(self):
        # Cuarta ronda: «demo» dentro de demo@correo.com o github.com/demo-user entraba al plan como demo sin enlazar.
        for linea in ("Contacto: demo.ana@correo.com", "github.com/demo-ana/proyecto", "linkedin.com/in/ana-demo", "ana@demo.es"):
            informe = analizar(f"Ana Pérez\nJava, Git\n{linea}\n", POBRE)
            self.assertNotIn("una demo", " | ".join(informe.extra["dices_sin_demostrar"]), linea)
        for linea in ("Demo: https://ana.vercel.app", "Proyecto con demo desplegada", "Mira la demo."):
            informe = analizar(f"Ana Pérez\nJava, Git\n{linea}\n", POBRE)
            self.assertIn("una demo", " | ".join(informe.extra["dices_sin_demostrar"]), linea)

    def test_un_cv_sin_afirmaciones_no_tiene_nota(self):
        informe = analizar("Ana Pérez\nBusco mi primer empleo\n", POBRE)
        self.assertEqual(informe.extra["afirmaciones"]["total"], 0)
        self.assertFalse(informe.puntua)       # un 100 sería regalado: no hay nada que comprobar
        self.assertEqual(informe.nota, -1)
        self.assertIn("no le pongo nota", informe.resumen)
        self.assertIn("Nombra tus tecnologías", informe.resumen)

    def test_cualquiera_de_los_repos_basta_para_respaldar(self):
        con_ts = PerfilRepo(nombre="front", tecnologias=["TypeScript"])
        informe = analizar(CV, PISTALIBRE, con_ts)
        self.assertEqual(informe.extra["dices_sin_demostrar"], [])
        self.assertEqual(informe.nota, 85)   # todo respaldado, pero el CV no enlaza los repos: no llega a 100


class TestLoQueDemuestrasYNoDices(unittest.TestCase):
    CV_CORTO = "Ana Pérez\nProyecto\nMiTienda · tienda online\nHabilidades\nGit\n"

    def test_propone_la_linea_concreta_de_cv(self):
        informe = analizar(self.CV_CORTO, TIENDA)
        h = por_id(informe, "no-dices-")[0]
        self.assertEqual((h.gravedad, h.esfuerzo, h.fraccion), ("media", "rapido", 0.0))
        self.assertTrue(h.ejemplo.startswith("MiTienda: API en Spring Boot con "), h.ejemplo)
        for cosa in ("18 tests", "CI en GitHub Actions", "Docker", "demo desplegada"):
            self.assertIn(cosa, h.ejemplo)
        self.assertIn(h.ejemplo, h.como)
        self.assertEqual(informe.extra["demuestras_sin_decir"], [h.titulo])

    def test_no_propone_lo_que_el_cv_ya_dice(self):
        cv = "Ana Pérez\nProyecto\nPistaLibre · API con Spring Boot, tests, CI en GitHub Actions y Docker\nHabilidades\nGit\n"
        informe = analizar(cv, PISTALIBRE)
        self.assertEqual(por_id(informe, "no-dices-")[0].fraccion, 1.0)
        self.assertEqual(informe.extra["demuestras_sin_decir"], [])

    def test_solo_propone_lo_que_falta(self):
        cv = "Ana Pérez\nProyecto\nMiTienda · API con Spring Boot y tests, desplegada en Render\nHabilidades\nGit\n"
        h = por_id(analizar(cv, TIENDA), "no-dices-")[0]
        self.assertIn("CI en GitHub Actions", h.ejemplo)
        self.assertIn("Docker", h.ejemplo)
        self.assertNotIn("demo desplegada", h.ejemplo)
        self.assertNotIn("18 tests", h.ejemplo)

    def test_un_repo_pobre_sin_nada_que_decir_no_genera_fallo(self):
        informe = analizar("Ana Pérez\nHabilidades\nPython\n", POBRE)
        self.assertEqual([h for h in por_id(informe, "no-dices-") if h.fraccion == 0], [])


class TestEnlaces(unittest.TestCase):
    def test_repo_enlazado_en_el_cv_que_no_esta_en_la_candidatura_se_propone(self):
        cv = CV + "Más: github.com/ana/recetario y github.com/ana/pistalibre.git\n"
        informe = analizar(cv, PISTALIBRE, usuario="ana")
        propuestos = informe.extra["enlaces_propuestos"]
        self.assertEqual(len(propuestos), 1)
        self.assertIn("recetario", propuestos[0])
        self.assertIn("ana/recetario", por_id(informe, "propuesto-")[0].como)

    def test_repo_de_la_candidatura_que_el_cv_no_enlaza_se_senala(self):
        informe = analizar(CV, PISTALIBRE, TIENDA, usuario="ana")
        sin_poner = informe.extra["enlaces_sin_poner"]
        self.assertEqual(len(sin_poner), 1)
        self.assertIn("MiTienda", sin_poner[0])
        self.assertIn("github.com/ana/mitienda", por_id(informe, "enlace-")[0].ejemplo.lower())
        self.assertEqual(informe.extra["enlaces_propuestos"], [])

    def test_enlaces_de_otros_usuarios_no_se_proponen(self):
        informe = analizar(CV + "Admiro github.com/otra/libreria\n", PISTALIBRE, usuario="ana")
        self.assertEqual(informe.extra["enlaces_propuestos"], [])

    def test_enlaces_del_cv(self):
        self.assertEqual(coherencia.enlaces_del_cv("github.com/Ana/Repo-1.git, https://github.com/ana/otro."),
                         {("ana", "repo-1"), ("ana", "otro")})


class TestPlantillasDeVistas(unittest.TestCase):
    """E3 (D4): las vistas Blade (y otras plantillas) son HTML; sin ellas el repo no lo demuestra."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def comparar(self, vista):
        repo = self.tmp / "tienda"
        repo.mkdir()
        (repo / "README.md").write_text("# tienda\n", encoding="utf-8")
        (repo / "composer.json").write_text('{"require":{"laravel/framework":"^11"}}', encoding="utf-8")
        (repo / "app").mkdir()
        (repo / "app" / "Pedido.php").write_text("<?php class Pedido {}\n", encoding="utf-8")
        if vista:
            (repo / "resources" / "views").mkdir(parents=True)
            (repo / "resources" / "views" / vista).write_text("<h1>Pedidos</h1>\n", encoding="utf-8")
        cv = self.tmp / "cv.txt"
        cv.write_text("Ana Pérez\nProyecto\nTienda · tienda web con Laravel, HTML y CSS\nHabilidades\nPHP, HTML, Git\n", encoding="utf-8")
        salida, error = io.StringIO(), io.StringIO()
        with redirect_stdout(salida), redirect_stderr(error):
            codigo = cli.main(["coherencia", "--cv", str(cv), "--repo", str(repo), "--sin-informe", "--sin-color", "--sin-red", "--json", "-"])
        self.assertEqual(codigo, 0, error.getvalue())
        return salida.getvalue()

    def test_sin_vistas_el_repo_no_demuestra_html(self):
        self.assertIn("Dices HTML y ningún repo lo usa", self.comparar(None))

    def test_las_vistas_blade_y_otras_plantillas_cuentan_como_html(self):
        for vista in ("home.blade.php", "home.twig", "home.html.erb", "home.cshtml"):
            self.assertNotIn("Dices HTML y ningún repo lo usa", self.comparar(vista), vista)
            shutil.rmtree(self.tmp / "tienda")


class TestComandoSinRed(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def ejecutar(self, *argv):
        salida, error = io.StringIO(), io.StringIO()
        with redirect_stdout(salida), redirect_stderr(error):
            codigo = cli.main(list(argv))
        return codigo, salida.getvalue(), error.getvalue()

    def test_con_cv_y_repo_locales_compara_sin_red(self):
        repo = self.tmp / "tienda"
        repo.mkdir()
        (repo / "README.md").write_text("# tienda\n", encoding="utf-8")
        (repo / "package.json").write_text('{"name":"x","dependencies":{"express":"4"}}', encoding="utf-8")
        (repo / "Dockerfile").write_text("FROM node:20\n", encoding="utf-8")
        cv = self.tmp / "cv.txt"
        cv.write_text("Ana Pérez\nProyecto\nTienda · web con tests y CI\nHabilidades\nGit\n", encoding="utf-8")
        codigo, salida, error = self.ejecutar("coherencia", "--cv", str(cv), "--repo", str(repo), "--sin-informe", "--sin-color", "--sin-red",
                                              "--json", "-")
        self.assertEqual(codigo, 0, error)
        self.assertIn('"modulo": "coherencia"', salida)
        self.assertIn("Docker", salida)
        self.assertIn("tests", salida)

    def test_sin_cv_ni_candidatura_da_error_claro(self):
        codigo, _, error = self.ejecutar("coherencia", "--carpeta", str(self.tmp / "no-existe"), "--sin-informe")
        self.assertEqual(codigo, 2)
        self.assertIn("necesito tu CV", error)


if __name__ == "__main__":
    unittest.main()
