"""Fase 5 · `filtro linkedin`: export oficial (zip o carpeta), privacidad, lectura tolerante, nueve comprobaciones y textos propuestos."""
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import (
    LINKEDIN_BUENO,
    LINKEDIN_PROHIBIDOS,
    escribir_export_linkedin,
    good_repo,
    zip_de_export_linkedin,
)

from filtro_junior import cli, red
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import linkedin as modulo_linkedin
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.linkedin import lectura, propuestas
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar
from filtro_junior.nucleo import datos

IDS = ["linkedin.titular", "linkedin.acerca-de", "linkedin.aptitudes", "linkedin.proyecto", "linkedin.enlaces", "linkedin.ubicacion",
       "linkedin.formacion", "linkedin.experiencia", "linkedin.coherencia-cv"]

CV_ANA = """Ana Pérez
Desarrolladora backend junior · Java
Proyectos
PistaLibre · API de reservas con Spring Boot y 24 tests · github.com/ana-perez/pistalibre
Experiencia
Taller Norte · Desarrolladora en prácticas · 2026
Corregí incidencias en Java y añadí tests.
Formación
Técnico Superior en Desarrollo de Aplicaciones Web · IES Ejemplo · 2024 - 2026
Habilidades
Java, Spring Boot, PostgreSQL, Docker, Git
Idiomas
Inglés B2
"""


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


def analizar(carpeta, cv=None, **kw):
    doc = Documento(cv, 1, "txt") if cv is not None else None
    return modulo_linkedin.analizar(lectura.leer(Path(carpeta)), cv=doc, **kw)


def hallazgo(informe, id_corto):
    return next(h for h in informe.hallazgos if h.id == "linkedin." + id_corto)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))


class TestPrivacidad(Base):
    def test_solo_se_leen_los_siete_csv_permitidos(self):
        self.assertEqual(datos.linkedin()["archivos"], ["Profile.csv", "Positions.csv", "Education.csv", "Skills.csv", "Projects.csv", "Certifications.csv", "Languages.csv"])

    def test_connections_y_messages_no_se_abren_nunca_desde_un_zip(self):
        zip_ruta = zip_de_export_linkedin(self.tmp / "export.zip")
        abiertos = []
        original = zipfile.ZipFile.open

        def espia(self_, nombre, *a, **k):   # `read` también pasa por `open`: así se ve todo lo que se abre
            abiertos.append(nombre.filename if hasattr(nombre, "filename") else nombre)
            return original(self_, nombre, *a, **k)

        with mock.patch.object(zipfile.ZipFile, "open", espia):
            export = lectura.leer(zip_ruta)
        self.assertEqual(sorted(abiertos), sorted(LINKEDIN_BUENO))
        for prohibido in LINKEDIN_PROHIBIDOS:
            self.assertNotIn(prohibido, abiertos)
            self.assertFalse(export.hay(prohibido))

    def test_connections_y_messages_no_se_abren_nunca_desde_una_carpeta(self):
        carpeta = escribir_export_linkedin(self.tmp / "export")
        leidos = []
        original = Path.read_bytes

        def espia(self_):
            leidos.append(self_.name)
            return original(self_)

        with mock.patch.object(Path, "read_bytes", espia), mock.patch.object(Path, "read_text", side_effect=AssertionError("no se lee como texto")), \
                mock.patch("builtins.open", side_effect=AssertionError("no se usa open")):
            lectura.leer(carpeta)
        self.assertEqual(sorted(leidos), sorted(LINKEDIN_BUENO))

    def test_ni_los_nombres_en_otro_sitio_del_zip_ni_en_subcarpetas_cuentan(self):
        zip_ruta = zip_de_export_linkedin(self.tmp / "e.zip", miembros={"Basic/Connections.csv": "x", "messages/messages.csv": "y", "Basic/Skills.csv": "Name\nRust\n"},
                                          sin=("Skills.csv",))
        export = lectura.leer(zip_ruta)
        self.assertEqual([f["name"] for f in export.filas("Skills.csv")], ["Rust"])   # en una subcarpeta del zip sí se reconoce por su nombre
        self.assertFalse(export.hay("Connections.csv"))

    def test_extraer_del_zip_solo_los_siete_y_nunca_fuera_de_la_carpeta(self):
        zip_ruta = zip_de_export_linkedin(self.tmp / "e.zip", miembros={"../Profile.csv": "First Name,Headline\nMalo,Intruso\n", "../../fuera.csv": "x",
                                                                         "a/../../Skills.csv": "Name\nIntruso\n", "/abs/Languages.csv": "Name\nx\n"})
        destino = self.tmp / "mi-candidatura" / "linkedin"
        hechos = lectura.extraer_zip(zip_ruta.read_bytes(), destino)
        self.assertEqual(sorted(hechos), sorted(LINKEDIN_BUENO))
        self.assertEqual(sorted(p.name for p in destino.iterdir()), sorted(LINKEDIN_BUENO))
        # nada se ha escrito fuera de linkedin/
        self.assertEqual(sorted(p.name for p in (self.tmp / "mi-candidatura").iterdir()), ["linkedin"])
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ["e.zip", "mi-candidatura"])
        self.assertFalse((self.tmp / "fuera.csv").exists())

    def test_zip_sin_ningun_archivo_permitido_o_corrupto_se_explica(self):
        solo_prohibidos = self.tmp / "p.zip"
        with zipfile.ZipFile(solo_prohibidos, "w") as z:
            z.writestr("Connections.csv", "x")
        with self.assertRaises(lectura.ErrorLinkedIn) as cm:
            lectura.extraer_zip(solo_prohibidos.read_bytes(), self.tmp / "d")
        self.assertIn("Profile.csv", str(cm.exception))
        with self.assertRaises(lectura.ErrorLinkedIn):
            lectura.extraer_zip(b"no soy un zip", self.tmp / "d")
        self.assertFalse((self.tmp / "d").exists())


class TestLecturaTolerante(Base):
    def test_notas_bom_mayusculas_y_columnas_en_otro_orden(self):
        carpeta = escribir_export_linkedin(self.tmp / "e", sustituye={
            "Skills.csv": "Notes:\nesto es una nota\n\nNAME\nJava\nGit\n",
            "Projects.csv": "URL,TITLE,Description\nhttps://github.com/a/b,Mi proyecto,Algo\n",
            "Education.csv": "degree name,end date,school name\nGrado en Informática,2025,Universidad Ejemplo\n"})
        export = lectura.leer(carpeta)
        self.assertEqual([f["name"] for f in export.filas("Skills.csv")], ["Java", "Git"])
        proyecto = export.filas("Projects.csv")[0]
        self.assertEqual((proyecto["title"], proyecto["url"]), ("Mi proyecto", "https://github.com/a/b"))
        self.assertEqual(export.filas("Education.csv")[0]["degree name"], "Grado en Informática")
        informe = modulo_linkedin.analizar(export)
        self.assertEqual(hallazgo(informe, "proyecto").estado, "ok")

    def test_un_csv_que_falta_deja_sus_comprobaciones_como_no_aplica(self):
        for faltante, ids in (("Profile.csv", ["titular", "acerca-de", "enlaces", "ubicacion"]), ("Skills.csv", ["aptitudes"]), ("Projects.csv", ["proyecto"]),
                              ("Education.csv", ["formacion"]), ("Positions.csv", ["experiencia"])):
            carpeta = escribir_export_linkedin(self.tmp / ("sin-" + faltante), sin=(faltante,))
            informe = analizar(carpeta, CV_ANA)
            for id_corto in ids:
                self.assertEqual(hallazgo(informe, id_corto).estado, "no-aplica", f"{faltante} -> {id_corto}")
            self.assertTrue(informe.puntua)
            self.assertIn(faltante, informe.extra["archivos_faltan"])
            self.assertTrue(any(faltante in a for a in informe.avisos))

    def test_sin_cv_formacion_y_coherencia_no_se_pueden_comparar(self):
        informe = analizar(escribir_export_linkedin(self.tmp / "e"))
        self.assertEqual(hallazgo(informe, "coherencia-cv").estado, "no-aplica")
        self.assertEqual(hallazgo(informe, "formacion").estado, "ok")
        self.assertTrue(any("CV" in a for a in informe.avisos))

    def test_export_vacio_o_ajeno_da_error_claro_y_codigo_2(self):
        vacia = self.tmp / "vacia"
        vacia.mkdir()
        (vacia / "Connections.csv").write_text("a,b\n", encoding="utf-8")
        codigo, _, error = ejecutar("linkedin", str(vacia), "--sin-informe")
        self.assertEqual(codigo, 2)
        self.assertIn("Profile.csv", error)
        self.assertEqual(ejecutar("linkedin", str(self.tmp / "no-existe.zip"), "--sin-informe")[0], 2)
        no_zip = self.tmp / "e.txt"
        no_zip.write_text("x", encoding="utf-8")
        self.assertIn("zip", ejecutar("linkedin", str(no_zip), "--sin-informe")[2])

    def test_fechas_del_export(self):
        for texto, esperado in (("Mar 2024", (2024, 3)), ("2024-03", (2024, 3)), ("03/2024", (2024, 3)), ("Mar 15, 2024", (2024, 3)), ("15 marzo 2024", (2024, 3)),
                                ("2024", (2024, None)), ("Sept 2023", (2023, 9)), ("", None), ("sin fecha", None)):
            self.assertEqual(lectura.parsear_fecha(texto), esperado, texto)


class TestComprobaciones(Base):
    def test_nueve_comprobaciones_con_su_gravedad(self):
        informe = analizar(escribir_export_linkedin(self.tmp / "e"), CV_ANA, stack=["Java", "Spring Boot"], ciudad="Valencia", github="ana-perez")
        self.assertEqual([h.id for h in informe.hallazgos], IDS)
        self.assertEqual({h.id: h.gravedad for h in informe.hallazgos}, {
            "linkedin.titular": "alta", "linkedin.acerca-de": "alta", "linkedin.aptitudes": "media", "linkedin.proyecto": "media", "linkedin.enlaces": "media",
            "linkedin.ubicacion": "media", "linkedin.formacion": "media", "linkedin.experiencia": "baja", "linkedin.coherencia-cv": "media"})
        self.assertEqual({h.id: h.estado for h in informe.hallazgos if h.estado != "ok"}, {}, [(h.id, h.detalle) for h in informe.hallazgos if h.estado != "ok"])
        self.assertEqual(informe.nota, 100)
        self.assertEqual(informe.modulo, "linkedin")

    def test_titular(self):
        def estado(titular, stack=("Java",)):
            carpeta = escribir_export_linkedin(self.tmp / ("t" + str(abs(hash(titular)))), sustituye={
                "Profile.csv": f"First Name,Headline,Geo Location\nAna,\"{titular}\",Valencia\n"})
            return hallazgo(analizar(carpeta, stack=list(stack)), "titular")

        self.assertEqual(estado("Desarrollador backend junior · Java · Proyecto con 24 tests").estado, "ok")
        vacio = estado("Estudiante en busca de nuevos retos")
        self.assertEqual(vacio.estado, "parcial")
        self.assertIn("frase vacía", vacio.detalle)
        self.assertIn("rol", vacio.detalle)
        self.assertIn("open to work", estado("Open to work").detalle)
        self.assertEqual(estado("Open to work").estado, "parcial")
        self.assertEqual(estado("Desarrollador Python junior · Python · Proyectos", stack=("Java",)).estado, "parcial")   # no nombra tecnología del stack
        largo = "Desarrollador backend junior · Java · " + "con muchas palabras " * 10
        self.assertIn("caracteres", estado(largo).detalle)
        self.assertEqual(estado("").estado, "falla")

    def test_acerca_de(self):
        corto = hallazgo(analizar(escribir_export_linkedin(self.tmp / "c", sustituye={"Profile.csv": "First Name,Summary\nAna,Soy apasionada de la tecnología\n"})), "acerca-de")
        self.assertEqual(corto.estado, "falla")
        for trozo in ("caracteres", "proyecto", "cifra"):
            self.assertIn(trozo, corto.detalle)
        sin_cifra = "Me gusta programar y aprender cada día. Trabajo en equipo y escucho. " * 6
        h = hallazgo(analizar(escribir_export_linkedin(self.tmp / "s", sustituye={"Profile.csv": f"First Name,Summary\nAna,\"{sin_cifra} Mi proyecto es una web.\"\n"})), "acerca-de")
        self.assertEqual(h.estado, "parcial")
        self.assertIn("cifra", h.detalle)
        self.assertNotIn("proyecto", h.detalle.replace("un proyecto", ""))

    def test_aptitudes_exigen_cinco_y_las_del_stack(self):
        pocas = escribir_export_linkedin(self.tmp / "p", sustituye={"Skills.csv": "Name\nJava\nGit\n"})
        h = hallazgo(analizar(pocas, stack=["Java", "Spring Boot", "Docker"]), "aptitudes")
        self.assertEqual(h.estado, "parcial")
        self.assertIn("Spring Boot", h.detalle)
        self.assertIn("Docker", h.ejemplo)
        self.assertEqual(hallazgo(analizar(escribir_export_linkedin(self.tmp / "b"), stack=["Java", "Spring Boot"]), "aptitudes").estado, "ok")

    def test_proyecto_con_enlace(self):
        sin_enlace = escribir_export_linkedin(self.tmp / "s", sustituye={"Projects.csv": "Title,Description,Url\nPistaLibre,Algo,\n"})
        self.assertEqual(hallazgo(analizar(sin_enlace), "proyecto").estado, "parcial")
        ninguno = escribir_export_linkedin(self.tmp / "n", sustituye={"Projects.csv": "Title,Description,Url\n"})
        self.assertEqual(hallazgo(analizar(ninguno), "proyecto").estado, "falla")

    def test_enlaces_github_o_portfolio(self):
        def estado(websites):
            carpeta = escribir_export_linkedin(self.tmp / ("w" + str(abs(hash(websites)))), sustituye={"Profile.csv": f"First Name,Websites\nAna,\"{websites}\"\n"})
            return hallazgo(analizar(carpeta, github="ana"), "enlaces")

        self.assertEqual(estado("[OTHER:https://github.com/ana]").estado, "ok")
        self.assertEqual(estado("[PORTFOLIO:https://mi-sitio.example]").estado, "ok")
        self.assertEqual(estado("[OTHER:https://blog.example]").estado, "parcial")
        h = estado("")
        self.assertEqual(h.estado, "falla")
        self.assertIn("https://github.com/ana", h.como)

    def test_ubicacion(self):
        sin = escribir_export_linkedin(self.tmp / "s", sustituye={"Profile.csv": "First Name,Geo Location\nAna,\n"})
        self.assertEqual(hallazgo(analizar(sin), "ubicacion").estado, "falla")
        otra = escribir_export_linkedin(self.tmp / "o", sustituye={"Profile.csv": "First Name,Geo Location\nAna,\"Sevilla, España\"\n"})
        self.assertEqual(hallazgo(analizar(otra, ciudad="Valencia"), "ubicacion").estado, "parcial")
        self.assertEqual(hallazgo(analizar(otra), "ubicacion").estado, "ok")

    def test_formacion_coincide_con_el_cv(self):
        coincide = hallazgo(analizar(escribir_export_linkedin(self.tmp / "a"), CV_ANA), "formacion")
        self.assertEqual(coincide.estado, "ok")
        otro = escribir_export_linkedin(self.tmp / "b", sustituye={"Education.csv": "School Name,Start Date,End Date,Degree Name\nUniversidad X,2019,2023,Grado en Química\n"})
        h = hallazgo(analizar(otro, CV_ANA), "formacion")
        self.assertEqual(h.estado, "parcial")
        self.assertIn("no aparece", h.detalle)
        self.assertIn("fechas", h.detalle)
        vacia = escribir_export_linkedin(self.tmp / "c", sustituye={"Education.csv": "School Name,Degree Name\n"})
        self.assertEqual(hallazgo(analizar(vacia, CV_ANA), "formacion").estado, "falla")

    def test_experiencia_pide_una_accion_concreta(self):
        sin = escribir_export_linkedin(self.tmp / "s", sustituye={"Positions.csv": "Company Name,Title,Description\nAcme,Dev,\nBeta,Dev,Responsable de cosas variadas\n"})
        h = hallazgo(analizar(sin), "experiencia")
        self.assertEqual(h.estado, "falla")
        self.assertEqual(len(h.evidencia), 2)
        ninguno = escribir_export_linkedin(self.tmp / "n", sustituye={"Positions.csv": "Company Name,Title,Description\n"})
        self.assertEqual(hallazgo(analizar(ninguno), "experiencia").estado, "no-aplica")

    def test_coherencia_con_el_cv_lista_las_diferencias(self):
        cv = CV_ANA + "Kafka, Redis, Kubernetes\n"
        h = hallazgo(analizar(escribir_export_linkedin(self.tmp / "a"), cv, proyectos=["PistaLibre", "Turnos"]), "coherencia-cv")
        self.assertIn(h.estado, ("parcial", "falla"))
        self.assertIn("Kafka", h.detalle)
        self.assertIn("En tu CV pero no en LinkedIn", h.detalle)
        extra = hallazgo(analizar(escribir_export_linkedin(self.tmp / "b"), CV_ANA.replace("Java, Spring Boot, PostgreSQL, Docker, Git", "Java"), proyectos=["PistaLibre"]),
                         "coherencia-cv")
        self.assertIn("En LinkedIn pero no en tu CV", extra.detalle)

    def test_cada_hallazgo_que_falla_propone_un_texto(self):
        vacio = escribir_export_linkedin(self.tmp / "v", sustituye={"Profile.csv": "First Name,Headline,Summary,Geo Location,Websites\nAna,,,,\n", "Skills.csv": "Name\n",
                                                                     "Projects.csv": "Title,Url\n"})
        informe = analizar(vacio, CV_ANA, stack=["Java", "Spring Boot"], ciudad="Valencia", github="ana-perez")
        for id_corto in ("titular", "acerca-de", "aptitudes", "proyecto", "enlaces", "ubicacion"):
            h = hallazgo(informe, id_corto)
            self.assertEqual(h.estado, "falla", id_corto)
            self.assertTrue(h.ejemplo.strip(), id_corto)
        self.assertIn("https://github.com/ana-perez", hallazgo(informe, "enlaces").como)


class TestPropuestas(Base):
    def repo_bueno(self):
        carpeta = self.tmp / "pistalibre"
        carpeta.mkdir()
        good_repo(carpeta)
        repo = cargar(str(carpeta))
        repo.online = True      # A-3: sin --online la demo solo es «posible»; aquí se da por comprobada
        with mock.patch.object(red, "probe", return_value="ok"):
            informe = modulo_repo.auditar(repo)
        return perfil_de(repo, informe, "https://github.com/ana-perez/pistalibre"), informe

    def test_titular_con_el_rol_el_stack_y_una_cifra_real_del_mejor_repo(self):
        perfil, _ = self.repo_bueno()
        self.assertTrue(perfil.tests and perfil.casos and perfil.demo)
        titular = propuestas.titular(["Java", "Spring Boot"], perfil)
        self.assertIn("backend", titular)
        self.assertIn("Java y Spring Boot", titular)
        self.assertIn(f"{perfil.casos} tests", titular)
        self.assertIn("demo online", titular)
        self.assertIn(perfil.nombre, titular)
        self.assertLessEqual(len(titular), 120)

    def _propuesta(self, informe, id_):
        return next(p["texto"] for p in informe.extra["propuestas"] if p["id"] == id_)

    def test_sin_candidatura_la_formacion_sale_del_export_o_del_cv_y_no_se_inventa(self):
        grado = "School Name,Start Date,End Date,Degree Name\n\"Universidad de Sevilla\",2020,2024,\"Grado en Ingeniería Informática\"\n"
        con_grado = escribir_export_linkedin(self.tmp / "g", sustituye={"Education.csv": grado})
        self.assertIn("un grado universitario", self._propuesta(analizar(con_grado, CV_ANA, formacion=""), "acerca-de"))
        sin_nada = escribir_export_linkedin(self.tmp / "n", sustituye={"Education.csv": "School Name,Degree Name\n\"Academia\",\"Curso\"\n"})
        acerca = self._propuesta(analizar(sin_nada, "Ana Pérez\nDesarrolladora backend junior", formacion=""), "acerca-de")
        self.assertIn("[tu formación]", acerca)
        self.assertNotIn("ciclo de FP", acerca)
        self.assertIn("ciclo de FP", self._propuesta(analizar(con_grado, CV_ANA, formacion="fp"), "acerca-de"))     # lo que dice tu candidatura manda

    def test_sin_stack_el_acerca_de_nombra_lo_que_cuenta_el_cv(self):
        acerca = self._propuesta(analizar(escribir_export_linkedin(self.tmp / "e"), CV_ANA, formacion=""), "acerca-de")
        self.assertIn("Spring Boot", acerca)

    def test_unas_practicas_de_quien_tiene_stack_no_llevan_la_plantilla_de_cuadrar_caja(self):
        practicas = propuestas.puesto("Prácticas", "Tecnoval", ["Python", "Django"])
        self.assertNotIn("cuadrar caja", practicas)
        self.assertIn("Python y Django", practicas)
        self.assertIn("cuadrar caja", propuestas.puesto("Dependienta", "Zara", ["Python"]))
        self.assertIn("cuadrar caja", propuestas.puesto("Prácticas", "Zara", []))

    def test_el_titular_propuesto_pasa_su_propia_comprobacion_y_el_acerca_de_tambien(self):
        perfil, _ = self.repo_bueno()
        vacio = escribir_export_linkedin(self.tmp / "v", sustituye={"Profile.csv": "First Name,Headline,Summary,Geo Location\nAna,,,Valencia\n"})
        informe = analizar(vacio, CV_ANA, stack=["Java", "Spring Boot"], ciudad="Valencia", formacion="fp", proyecto=perfil, proyectos=[perfil.nombre])
        titular = next(p["texto"] for p in informe.extra["propuestas"] if p["id"] == "titular")
        acerca = next(p["texto"] for p in informe.extra["propuestas"] if p["id"] == "acerca-de")
        self.assertIn("Java", titular)
        completo = escribir_export_linkedin(self.tmp / "c", sustituye={"Profile.csv": f"First Name,Headline,Summary,Geo Location\nAna,\"{titular}\",\"{acerca}\",Valencia\n"})
        otra = analizar(completo, CV_ANA, stack=["Java", "Spring Boot"], ciudad="Valencia", proyecto=perfil, proyectos=[perfil.nombre])
        self.assertEqual(hallazgo(otra, "titular").estado, "ok", hallazgo(otra, "titular").detalle)
        self.assertEqual(hallazgo(otra, "acerca-de").estado, "ok", hallazgo(otra, "acerca-de").detalle)
        self.assertGreaterEqual(len(acerca), 300)

    def test_sin_repo_los_huecos_quedan_entre_corchetes(self):
        titular = propuestas.titular(["Python"], None)
        self.assertIn("[", titular)
        self.assertIn("Python", titular)
        self.assertEqual(propuestas.rol_de(["React", "Spring Boot"]), "full stack")
        self.assertEqual(propuestas.rol_de(["React"]), "frontend")
        self.assertEqual(propuestas.rol_de(["Android"]), "móvil")

    def test_el_rol_de_datos_es_analista_no_desarrollador(self):
        with mock.patch.object(propuestas, "rol_de", return_value="de datos"):
            salida = propuestas.titulares(["Python"], [], {"Python": 2}, 3, [])
        self.assertTrue(any("Analista de datos junior" in p["texto"] for p in salida if p["id"] == "titular-demanda"))
        self.assertFalse(any("Desarrollador/a de datos" in p["texto"] for p in salida))

    def test_titular_en_ingles_para_todos_los_roles(self):
        roles = ["backend", "frontend", "full stack", "móvil", "de software", "de datos", "de infraestructura", "de escritorio", "de videojuegos"]
        for rol in roles:
            with mock.patch.object(propuestas, "rol_de", return_value=rol):
                salida = propuestas.titulares(["Python"], [], {"Python": 2}, 3, [])
            ingles = next(p for p in salida if p["id"] == "titular-en")
            self.assertIn("Data Analyst" if rol == "de datos" else "Developer", ingles["texto"], rol)

    def test_titular_en_ingles_con_stack_vacio_o_solo_git_para_todos_los_roles(self):
        roles = ["backend", "frontend", "full stack", "móvil", "de software", "de datos", "de infraestructura", "de escritorio", "de videojuegos"]
        for stack in ([], ["Git"]):
            for rol in roles:
                with self.subTest(stack=stack, rol=rol), mock.patch.object(propuestas, "rol_de", return_value=rol):
                    ingles = [p["texto"] for p in propuestas.titulares(stack, [], {}, 0, []) if p["id"] == "titular-en"]
                    self.assertEqual(1, len(ingles))
                    self.assertIn("[your stack]", ingles[0])

    def test_el_titular_en_ingles_nombra_el_stack_en_el_mismo_orden_que_en_espanol(self):
        stack = ["React", "Node.js", "PostgreSQL"]
        fichas = [{"nombre": "tienda", "tecnologias": ["PostgreSQL", "Node.js"], "tests": True, "demo": "", "casos": 4}]
        ingles = next(p["texto"] for p in propuestas.titulares(stack, fichas, {"PostgreSQL": 5, "Node.js": 3}, 3, []) if p["id"] == "titular-en")
        self.assertIn("React, Node.js & PostgreSQL", ingles)
        self.assertIn("React y Node.js", propuestas.titular(stack, None, []))

    def test_g2_el_rol_de_qa_sistemas_y_datos_no_es_backend(self):
        self.assertEqual(propuestas.rol_de(["Selenium", "Postman", "Python"]), "de QA")
        self.assertEqual(propuestas.rol_de(["Katalon", "Java"]), "de QA")
        self.assertEqual(propuestas.rol_de(["Ansible", "Linux", "Python"]), "de infraestructura")
        self.assertEqual(propuestas.rol_de(["Pandas", "Python", "FastAPI"]), "de datos")
        self.assertIn("QA", propuestas.puesto_de("de QA"))
        self.assertNotIn("backend", propuestas.titular(["Selenium", "Python"], None))

    def test_g2_api_con_solo_en_proyectos_web(self):
        self.assertIn("API con", propuestas.proyecto_linea("tienda", ["FastAPI"], 5, "", "web-back"))
        for clase in ("movil", "web-front", "infra", "otro"):
            linea = propuestas.proyecto_linea("app", ["Flutter"], 5, "", clase)
            self.assertNotIn("API con", linea, clase)
            self.assertIn("proyecto con", linea, clase)

    def test_g2_nada_afirma_de_la_ia_sin_hueco(self):
        acerca = propuestas.acerca_de("Ana", "grado", ["Java"], "Valencia", None)
        self.assertNotIn("reviso cada cambio", re.sub(r"\[[^\]]*\]", "", acerca))      # solo como ejemplo dentro del hueco
        self.assertIn("IA", acerca)
        self.assertRegex(acerca, r"\[[^\]]*IA")

    def test_lista_de_comprobacion_manual_sin_puntuar(self):
        informe = analizar(escribir_export_linkedin(self.tmp / "e"))
        manual = informe.extra["manual"]
        self.assertGreaterEqual(len(manual), 5)
        texto = " ".join(manual).lower()
        for palabra in ("foto", "banner", "destacados", "open to work"):
            self.assertIn(palabra, texto)
        self.assertEqual(len(informe.hallazgos), 9)   # la lista manual no cuenta


class TestComandoYSalidas(Base):
    def test_cli_con_zip_y_con_carpeta_puntua_las_nueve(self):
        zip_ruta = zip_de_export_linkedin(self.tmp / "export.zip")
        carpeta = escribir_export_linkedin(self.tmp / "carpeta")
        for entrada in (zip_ruta, carpeta):
            codigo, salida, error = ejecutar("linkedin", str(entrada), "--sin-informe", "--json", "-", "--cv", self._cv())
            self.assertEqual(codigo, 0, error)
            d = json.loads(salida)
            self.assertEqual((d["herramienta"], d["esquema"], d["modulo"]), ("filtro-junior", 2, "linkedin"))
            self.assertEqual([h["id"] for h in d["hallazgos"]], IDS)
            self.assertTrue(all(h["estado"] != "no-aplica" for h in d["hallazgos"]))
            self.assertGreaterEqual(d["nota"], 0)
        self.assertNotIn("SECRETO", salida)

    def _cv(self):
        ruta = self.tmp / "cv.txt"
        ruta.write_text(CV_ANA, encoding="utf-8")
        return str(ruta)

    def test_cli_terminal_html_y_markdown(self):
        carpeta = escribir_export_linkedin(self.tmp / "e", sustituye={"Profile.csv": "First Name,Headline,Summary\nAna,Estudiante en busca de nuevos retos,Hola\n"})
        html = self.tmp / "li.html"
        md = self.tmp / "li.md"
        codigo, salida, error = ejecutar("linkedin", str(carpeta), "--html", str(html), "--md", str(md), "--sin-color", "--cv", self._cv())
        self.assertEqual(codigo, 0, error)
        for trozo in ("NOTA", "Arregla esto primero", "Titular con rol, stack y una prueba"):
            self.assertIn(trozo, salida)
        pagina = html.read_text(encoding="utf-8")
        for trozo in ("Tu siguiente paso", "Textos que te propongo", "Lo que el export no trae: revísalo tú", "Foto:"):
            self.assertIn(trozo, pagina)
        self.assertNotRegex(pagina, r'(?:src|href)="https?://')
        self.assertIn("Textos que te propongo", md.read_text(encoding="utf-8"))
        self.assertNotIn("SECRETO", pagina)

    def test_min_y_comparar(self):
        carpeta = escribir_export_linkedin(self.tmp / "e", sustituye={"Profile.csv": "First Name,Headline\nAna,Apasionada\n"})
        self.assertEqual(ejecutar("linkedin", str(carpeta), "--sin-informe", "--min", "99")[0], 1)
        antes = self.tmp / "antes.json"
        self.assertEqual(ejecutar("linkedin", str(carpeta), "--sin-informe", "--json", str(antes))[0], 0)
        codigo, salida, _ = ejecutar("linkedin", str(escribir_export_linkedin(self.tmp / "mejor")), "--sin-informe", "--comparar", str(antes), "--sin-color")
        self.assertEqual(codigo, 0)
        self.assertIn("Antes", salida)
        self.assertEqual(ejecutar("linkedin", str(carpeta), "--sin-informe", "--comparar", str(self.tmp / "no.json"))[0], 2)

    def test_ayuda_con_ejemplos_y_listado(self):
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
            cli.main(["linkedin", "--help"])
        self.assertEqual(cm.exception.code, 0)
        for trozo in ("ejemplos:", "--cv", "--repo", "Profile.csv", "tus mensajes", "no se abre nunca"):
            self.assertIn(trozo, salida.getvalue())
        self.assertIn("linkedin", ejecutar("--help")[1])

    def test_usa_la_candidatura_y_la_carpeta_linkedin(self):
        carpeta = self.tmp / "mi-candidatura"
        ejecutar("inicio", "--no-interactivo", "--carpeta", str(carpeta), "--nombre", "Ana Pérez", "--formacion", "fp", "--stack", "Java,Spring Boot", "--ciudad", "Valencia")
        (carpeta / "cv" / "cv.txt").write_text(CV_ANA, encoding="utf-8")
        self.assertEqual(ejecutar("linkedin", "--carpeta", str(carpeta), "--sin-informe")[0], 2)   # todavía no hay export
        escribir_export_linkedin(carpeta / "linkedin")
        codigo, salida, error = ejecutar("linkedin", "--carpeta", str(carpeta), "--sin-informe", "--json", "-")
        self.assertEqual(codigo, 0, error)
        d = json.loads(salida)
        self.assertTrue(d["extra"]["con_cv"])
        self.assertEqual(d["hallazgos"][0]["estado"], "ok")

    def test_el_informe_no_trae_los_csv_ni_su_contenido_en_el_json_del_historial(self):
        informe = analizar(escribir_export_linkedin(self.tmp / "e"), CV_ANA)
        crudo = json.dumps(informe.extra, ensure_ascii=False)
        self.assertNotIn("Taller Norte", crudo)
        self.assertNotIn("Valencia, Comunidad", crudo)
        self.assertEqual(informe_html.renderizar(informe).count("<mark>"), 0)
        self.assertIn("## Textos que te propongo", informe_md.renderizar(informe))


if __name__ == "__main__":
    unittest.main()


FICHA_TURNOS = {"nombre": "turnos", "github": "ana/turnos", "url": "https://github.com/ana/turnos", "demo": "",
                "que_es": "Aplicación para repartir turnos entre el personal de una tienda pequeña.", "tecnologias": ["Java", "Spring Boot", "Docker", "Git", "REST"],
                "principales": ["Spring Boot", "PostgreSQL"], "casos": 48, "tests": True, "endpoints": 12, "practicas": ["transacciones para no dejar datos a medias"],
                "librerias": ["lombok"], "arreglos": ["fix: no se podían solapar dos turnos del mismo empleado"], "commits": 40, "nota": 80, "pendientes": []}


class TestKitConTusDatos(Base):
    """Los textos salen de la ficha de tus repos y de lo que piden tus ofertas, no de una plantilla igual para todos."""

    def informe(self, **kw):
        carpeta = escribir_export_linkedin(self.tmp / "k", sustituye={"Positions.csv": "Company Name,Title,Description\nTienda Sol,Dependiente,\n"})
        return analizar(carpeta, CV_ANA, stack=["Java", "Spring Boot"], ciudad="Valencia", fichas=[FICHA_TURNOS],
                        demanda={"Docker": 18, "Java": 12, "Kubernetes": 9, "Git": 30}, total_ofertas=31, **kw)

    def test_los_textos_cuentan_el_proyecto_real(self):
        props = {p["id"]: p for p in self.informe().extra["propuestas"]}
        self.assertIn("repartir turnos", props["acerca-de"]["texto"])
        self.assertIn("48 tests", props["acerca-de"]["texto"])
        self.assertIn("transacciones", props["proyecto"]["texto"])
        self.assertIn("12 endpoints", props["proyecto"]["texto"])
        self.assertIn("Docker", props["titular-demanda"]["texto"])          # la más pedida que demuestras
        self.assertNotIn("Git", props["titular-demanda"]["texto"])          # lo que se da por supuesto no te presenta
        self.assertIn("18", props["titular-demanda"]["nota"])
        self.assertTrue(props["titular-en"]["texto"].startswith("Junior Backend Developer"))
        self.assertNotIn("Docker", props["aptitudes"]["texto"])            # ya la tienes en LinkedIn
        self.assertIn("REST", props["aptitudes"]["texto"])                 # la demuestras (12 endpoints) y no está
        self.assertIn("Dependiente · Tienda Sol", props["puesto"]["texto"])
        publicaciones = [p for p in self.informe().extra["propuestas"] if p["id"] == "publicacion"]
        self.assertTrue(any("solapar dos turnos" in p["texto"] for p in publicaciones))

    def test_lo_que_buscan_los_reclutadores(self):
        filas = {f["tecnologia"]: f for f in self.informe().extra["palabras_clave"]}
        self.assertEqual(filas["Git"]["ofertas"], 30)
        self.assertEqual(filas["Docker"]["repos"], ["turnos"])
        self.assertEqual(filas["Kubernetes"]["repos"], [])
        self.assertIsNone(analizar(escribir_export_linkedin(self.tmp / "x"), "Ana", fichas=[FICHA_TURNOS], demanda={"Docker": 3},
                                   total_ofertas=3).extra["palabras_clave"][0]["en_cv"])   # un CV sin texto no dice «no»

    def test_sin_fichas_ni_ofertas_sigue_como_antes(self):
        informe = analizar(escribir_export_linkedin(self.tmp / "s"), CV_ANA, stack=["Java"])
        self.assertEqual(informe.extra["palabras_clave"], [])
        self.assertNotIn("titular-demanda", [p["id"] for p in informe.extra["propuestas"]])
