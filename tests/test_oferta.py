"""Fase 4 · `filtro oferta`: requisitos imprescindibles y deseables, implicaciones, nombrado o demostrado, señales y encaje."""
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_cv import BUENO

from filtro_junior import cli
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import json as informe_json
from filtro_junior.informes import markdown as informe_md
from filtro_junior.informes import terminal
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.oferta import senales
from filtro_junior.modulos.oferta.requisitos import clasificar
from filtro_junior.nucleo import datos

CORPUS = Path(__file__).resolve().parent / "corpus" / "ofertas"

CV_SPRING = """Ana Pérez
Desarrolladora backend junior · Java
Proyecto
PistaLibre · API de reservas con Spring Boot y 24 tests · github.com/ana/pistalibre
Habilidades
Git, Docker
Formación
CFGS DAW · Inglés B2
"""


def evidencia(texto):
    return modulo_cv.evidencia(Documento(texto, 1, "pdf"))


def analizar(oferta, cv=None):
    return modulo_oferta.analizar(oferta, evidencia(cv) if cv is not None else None)


def estados(informe):
    return {r["tecnologia"]: r["estado"] for r in informe.extra["requisitos"]}


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class TestCorpus(unittest.TestCase):
    """Criterio 1: la clasificación y las señales coinciden con lo esperado en todas las ofertas del corpus."""

    def test_hay_al_menos_doce_ofertas_con_su_json_y_alguna_en_ingles(self):
        ofertas = sorted(CORPUS.glob("*.txt"))
        self.assertGreaterEqual(len(ofertas), 12)
        for o in ofertas:
            self.assertTrue(o.with_suffix(".json").is_file(), o.name)
        self.assertTrue(any("Requirements" in o.read_text(encoding="utf-8") for o in ofertas), "alguna oferta en inglés")
        # cubren lo que pide la spec
        todas = {s for o in ofertas for s in json.loads(o.with_suffix(".json").read_text(encoding="utf-8"))["senales"]}
        self.assertEqual(todas, {s["id"] for s in datos.senales_oferta()["senales"]} - {"experiencia-alta"})   # esta se prueba aparte, con textos cortos

    def test_clasificacion_y_senales_de_cada_oferta(self):
        for txt in sorted(CORPUS.glob("*.txt")):
            with self.subTest(oferta=txt.name):
                esperado = json.loads(txt.with_suffix(".json").read_text(encoding="utf-8"))
                informe = analizar(txt.read_text(encoding="utf-8"))
                reqs = informe.extra["requisitos"]
                for clave, clase in (("imprescindibles", "imprescindible"), ("deseables", "deseable"), ("sin_clasificar", "sin-clasificar")):
                    # «Django o FastAPI» es un requisito con una alternativa: la oferta nombra las dos.
                    nombradas = [t for r in reqs if r["clase"] == clase for t in [r["tecnologia"], *r["o_con"]]]
                    self.assertEqual(sorted(nombradas), sorted(esperado[clave]), clave)
                self.assertEqual(sorted(s["id"] for s in informe.extra["senales"]), sorted(esperado["senales"]))

    def test_las_ofertas_del_corpus_no_son_de_portales(self):
        for txt in CORPUS.glob("*.txt"):
            self.assertNotRegex(txt.read_text(encoding="utf-8"), r"(?i)infojobs|linkedin|indeed|tecnoempleo|glassdoor", txt.name)


class TestRequisitos(unittest.TestCase):
    def clases(self, texto):
        return {r.tecnologia: r.clase for r in clasificar(texto)}

    def test_un_encabezado_fija_la_clase_hasta_el_siguiente(self):
        c = self.clases("Requisitos\n- Java\n- SQL\nSe valorará\n- Docker\nQué ofrecemos\n- Teletrabajo con Kafka")
        self.assertEqual(c, {"Java": "imprescindible", "SQL": "imprescindible", "Docker": "deseable", "Kafka": "sin-clasificar"})

    def test_fuera_de_un_bloque_es_sin_clasificar_y_cuenta_como_deseable(self):
        c = self.clases("Buscamos junior con Python y Docker.")
        self.assertEqual(c, {"Python": "sin-clasificar", "Docker": "sin-clasificar"})
        self.assertEqual(datos.oferta()["pesos"]["sin-clasificar"], datos.oferta()["pesos"]["deseable"])

    def test_los_marcadores_de_la_spec(self):
        for marcador, clase in (("Requisitos", "imprescindible"), ("Imprescindible", "imprescindible"), ("Mínimos", "imprescindible"),
                                ("Obligatorio", "imprescindible"), ("Must have", "imprescindible"), ("Se valorará", "deseable"),
                                ("Valorable", "deseable"), ("Deseable", "deseable"), ("Plus", "deseable"), ("Nice to have", "deseable")):
            with self.subTest(marcador=marcador):
                self.assertEqual(self.clases(f"{marcador}:\n- Docker"), {"Docker": clase})

    def test_requisitos_deseables_es_deseable_y_no_imprescindible(self):
        self.assertEqual(self.clases("Requisitos deseables:\n- Docker"), {"Docker": "deseable"})
        self.assertEqual(self.clases("Requisitos mínimos:\n- Docker"), {"Docker": "imprescindible"})

    def test_la_clase_mas_importante_gana_y_los_imprescindibles_van_primero(self):
        reqs = clasificar("Se valorará\n- Docker\n- Git\nRequisitos\n- Docker")
        self.assertEqual([(r.tecnologia, r.clase) for r in reqs], [("Docker", "imprescindible"), ("Git", "deseable")])

    def test_una_frase_con_experiencia_previa_no_cambia_el_bloque(self):
        c = self.clases("Requisitos\n- No es necesaria experiencia previa\n- Java")
        self.assertEqual(c, {"Java": "imprescindible"})


class TestImplicaciones(unittest.TestCase):
    """Criterio 2: si el CV demuestra la tecnología de la izquierda, cubre las de la derecha."""

    def test_reglas_de_la_spec(self):
        im = datos.implicaciones()
        self.assertIn("Java", im["Spring Boot"])
        self.assertEqual(im["Next.js"], {"React", "JavaScript"})
        self.assertEqual(im["NestJS"], {"Node.js", "TypeScript", "JavaScript"})
        self.assertIn("TypeScript", im["Angular"])
        self.assertIn("Python", im["Django"])
        self.assertIn("Python", im["FastAPI"])
        self.assertIn("PHP", im["Laravel"])
        self.assertIn("PHP", im["Symfony"])
        self.assertTrue({"Java", "Testing"} <= im["JUnit"])
        for t in ("Jest", "Vitest"):
            self.assertTrue({"JavaScript", "Testing"} <= im[t])
        for origen, cubiertas in im.items():
            for t in cubiertas:
                self.assertIn(t, datos.tecnologias(), t)
            self.assertIn(origen, datos.tecnologias(), origen)
            self.assertNotIn(origen, cubiertas)

    def test_un_cv_con_spring_boot_demostrado_cubre_java(self):
        informe = analizar("Requisitos\n- Java\n- Docker\n- Kubernetes", CV_SPRING.replace("Desarrolladora backend junior · Java", "Desarrolladora backend junior"))
        java = next(r for r in informe.extra["requisitos"] if r["tecnologia"] == "Java")
        self.assertEqual((java["estado"], java["por"]), ("demostrado", "Spring Boot"))
        self.assertEqual(estados(informe), {"Java": "demostrado", "Docker": "nombrado", "Kubernetes": "falta"})

    def test_solo_lo_demostrado_implica_lo_nombrado_no(self):
        cv = "Ana\nProyecto\nPistaLibre · reservas de pistas con TypeScript\nHabilidades\nSpring Boot, JavaScript"
        self.assertEqual(estados(analizar("Requisitos\n- Java", cv)), {"Java": "falta"})
        # TypeScript demostrado cubre JavaScript aunque el CV no lo nombre
        cv2 = "Ana\nProyecto\nPistaLibre · reservas con Angular y 24 tests\nHabilidades\nGit"
        self.assertEqual(estados(analizar("Requisitos\n- TypeScript\n- JavaScript", cv2)), {"TypeScript": "demostrado", "JavaScript": "demostrado"})

    def test_las_implicaciones_se_encadenan(self):
        cv = "Ana\nProyecto\nTienda con Next.js y 12 tests\n"
        self.assertEqual(estados(analizar("Requisitos\n- React\n- JavaScript", cv)), {"React": "demostrado", "JavaScript": "demostrado"})


class TestEncaje(unittest.TestCase):
    """Criterio 3: nombrado vale la mitad que demostrado; los imprescindibles pesan el doble."""

    CV = ("Ana\nDesarrolladora junior recién titulada que busca su primera oportunidad profesional\n"
          "Proyecto\nPistaLibre · API con Kafka y 24 tests\nHabilidades\nDocker")

    def test_nombrado_vale_la_mitad_y_demostrado_uno(self):
        informe = analizar("Se valorará\n- Docker\n- Kafka", self.CV)
        self.assertEqual(estados(informe), {"Docker": "nombrado", "Kafka": "demostrado"})
        self.assertEqual(informe.extra["encaje"], 75.0)
        self.assertEqual(informe.nota, 75)
        docker = next(h for h in informe.hallazgos if h.id == "oferta.docker")
        kafka = next(h for h in informe.hallazgos if h.id == "oferta.kafka")
        self.assertEqual((docker.fraccion, kafka.fraccion), (0.5, 1.0))

    def test_pedir_tres_anios_de_experiencia_limita_el_encaje(self):
        informe = analizar("Requisitos\n- Docker\n- Kafka\nMínimo 3 años de experiencia", self.CV)
        self.assertLessEqual(informe.extra["encaje"], 60.0)
        self.assertIn("experiencia-alta", [x["id"] for x in informe.extra["senales"]])

    def test_los_imprescindibles_pesan_el_doble(self):
        informe = analizar("Requisitos\n- Docker\n- Kafka\nSe valorará\n- Redis", self.CV)
        # Docker nombrado (2 x 0,5) + Kafka demostrado (2 x 1) + Redis falta (1 x 0) = 3 de 5
        self.assertEqual(informe.extra["encaje"], 60.0)
        self.assertEqual({h.id: h.peso for h in informe.hallazgos}, {"oferta.docker": 2.0, "oferta.kafka": 2.0, "oferta.redis": 1.0})

    def test_un_requisito_nombrado_genera_la_tarea_nombralo_en_la_linea_del_proyecto(self):
        informe = analizar("Requisitos\n- Docker\n- Redis", self.CV)
        docker = next(h for h in informe.prioridades if h.id == "oferta.docker")
        self.assertIn("nómbralo en la línea del proyecto", docker.titulo)
        self.assertIn("Nómbralo en la línea del proyecto", docker.como)
        self.assertEqual((docker.estado, docker.esfuerzo), ("parcial", "rapido"))
        redis = next(h for h in informe.prioridades if h.id == "oferta.redis")
        self.assertEqual(redis.titulo, "Demuestra Redis en tu proyecto")
        self.assertEqual(redis.estado, "falla")
        # lo que falta de un imprescindible es más grave que lo que solo está nombrado
        self.assertEqual([h.id for h in informe.prioridades], ["oferta.redis", "oferta.docker"])

    def test_idiomas_y_metodologias_basta_con_nombrarlos(self):
        informe = analizar("Requisitos\n- Inglés\n- Scrum", "Ana\nProyecto\nApp con Java\nFormación\nInglés B2\nHabilidades\nScrum")
        self.assertEqual(estados(informe), {"Inglés": "demostrado", "Scrum/Agile": "nombrado"})      # A-5: Scrum solo en Habilidades se nombra, no se demuestra
        informe = analizar("Requisitos\n- Inglés", "Ana\nProyecto\nApp con Java")
        h = informe.hallazgos[0]
        self.assertEqual(h.titulo, "Nombra Inglés en tu CV")
        self.assertIn("Idiomas", h.ejemplo)

    def test_cv_oferta_usa_este_encaje(self):
        oferta = "Requisitos\n- Docker\n- Kafka\nSe valorará\n- Redis"
        informe = modulo_cv.analizar(Documento(self.CV, 1, "pdf"), "cv.pdf", oferta)
        regla = next(h for h in informe.hallazgos if h.id == "cv.oferta")
        self.assertEqual(regla.fraccion, 0.6)
        self.assertEqual(informe.extra["oferta"]["encaje"], 60.0)
        self.assertEqual(informe.extra["oferta"]["nombrados"], ["Docker"])
        self.assertEqual(informe.extra["oferta"]["demostrados"], ["Kafka"])
        self.assertEqual(informe.extra["oferta"]["faltan"], ["Redis"])

    def test_un_cv_sin_oferta_no_cambia_de_nota(self):
        self.assertEqual(modulo_cv.analizar(Documento(BUENO, 1, "pdf"), "Lucia-Ramos-CV.pdf").nota, 100)

    def test_sin_cv_no_hay_nota_ni_hallazgos_pero_si_requisitos_y_senales(self):
        informe = analizar("Requisitos\n- Java\nSalario competitivo.")
        self.assertEqual((informe.nota, informe.hallazgos, informe.letra), (-1, [], ""))
        self.assertEqual([r["clase"] for r in informe.extra["requisitos"]], ["imprescindible"])
        self.assertEqual([s["id"] for s in informe.extra["senales"]], ["salario-sin-banda"])
        self.assertIsNone(informe.extra["encaje"])

    def test_una_oferta_sin_tecnologias_avisa(self):
        informe = analizar("Buscamos a una persona con ganas de crecer.", BUENO)
        self.assertEqual(informe.nota, -1)
        self.assertTrue(any("No reconozco" in a for a in informe.avisos))

    def test_un_cv_sin_secciones_de_proyecto_avisa_de_que_nada_cuenta_como_demostrado(self):
        informe = analizar("Requisitos\n- Java", "Ana\nSé Java y SQL")
        self.assertEqual(estados(informe), {"Java": "nombrado"})
        self.assertTrue(any("sección de proyectos" in a for a in informe.avisos))


class TestEjemploDelEncaje(unittest.TestCase):
    """E4b (D8): el ejemplo de «El CV demuestra lo que pide la oferta» nombra lo que falta en esa oferta, no un stack fijo."""

    CV = "Ana Pérez\nDesarrolladora junior de datos\nProyecto\nPrecios · limpieza de datos con Pandas y Python, 12 tests\nHabilidades\nPython, SQL, Git\n"

    def ejemplo(self, oferta):
        with tempfile.TemporaryDirectory() as tmp:
            cv, of = Path(tmp) / "cv.txt", Path(tmp) / "oferta.txt"
            cv.write_text(self.CV, encoding="utf-8")
            of.write_text(oferta, encoding="utf-8")
            codigo, salida, error = ejecutar("cv", str(cv), "--oferta", str(of), "--sin-informe", "--sin-color", "--json", "-")
        self.assertEqual(codigo, 0, error)
        return next(h for h in json.loads(salida)["hallazgos"] if h["id"] == "cv.oferta")["ejemplo"]

    def test_una_oferta_de_datos_no_recibe_el_ejemplo_de_node(self):
        ejemplo = self.ejemplo("Buscamos junior de datos\nRequisitos\n- Python\n- Airflow\n- Docker\nSe valora\n- Kubernetes")
        self.assertNotIn("Node.js", ejemplo)
        self.assertNotIn("TypeScript", ejemplo)
        self.assertIn("Docker", ejemplo)

    def test_una_oferta_de_otro_stack_nombra_sus_propias_faltas(self):
        ejemplo = self.ejemplo("Buscamos junior\nRequisitos\n- Java\n- Spring Boot\n- PostgreSQL")
        self.assertIn("Spring Boot", ejemplo)
        self.assertNotIn("Node.js", ejemplo)


class TestSenales(unittest.TestCase):
    def ids(self, texto):
        return [s["id"] for s in senales.detectar(texto)]

    def test_cada_senal_tiene_tipo_explicacion_corta_y_pregunta(self):
        cfg = datos.senales_oferta()
        self.assertEqual(len({s["id"] for s in cfg["senales"]}), len(cfg["senales"]))
        esperadas = {"consultora": "info", "junior-experiencia": "alerta", "experiencia-alta": "alerta", "salario-sin-banda": "alerta", "obra-y-servicio": "alerta",
                     "practicas": "info", "viajar": "info", "banda-salarial": "positiva", "teletrabajo": "positiva", "formacion": "positiva",
                     "jornada-intensiva": "positiva",
                     "idioma-exigido": "info", "titulacion": "info"}
        self.assertEqual({s["id"]: s["tipo"] for s in cfg["senales"]}, esperadas)
        for s in cfg["senales"]:
            self.assertLessEqual(len(s["explicacion"]), 200, s["id"])          # dos líneas como máximo
            self.assertTrue(s["pregunta"].strip().endswith("?"), s["id"])
            self.assertIn(s["tipo"], cfg["tipos"])

    def test_junior_que_pide_experiencia(self):
        self.assertEqual(self.ids("Desarrollador junior. Mínimo 2 años de experiencia."), ["junior-experiencia"])
        self.assertEqual(self.ids("Perfil junior con 3 años de experiencia en Java"), ["junior-experiencia"])
        self.assertEqual(self.ids("Junior developer, 2+ years of experience with Python"), ["junior-experiencia"])
        self.assertEqual(self.ids("Junior con experiencia de dos años en PHP"), ["junior-experiencia"])
        for texto in ("Junior con 1 año de experiencia", "Junior, 1-2 años de experiencia", "Junior con 0 a 2 años de experiencia",
                      "Junior sin experiencia previa"):
            self.assertEqual(self.ids(texto), [], texto)
        # sin decir «junior», 3 años o más es otro nivel: señal propia
        self.assertEqual(self.ids("Senior con 5 años de experiencia"), ["experiencia-alta"])
        self.assertEqual(self.ids("Mínimo 3 años de experiencia en Java"), ["experiencia-alta"])
        self.assertEqual(self.ids("Con 2 años de experiencia en Java"), [])

    def test_salario_sin_banda_solo_si_no_hay_cifras(self):
        self.assertEqual(self.ids("Salario competitivo según valía."), ["salario-sin-banda"])
        self.assertEqual(self.ids("Retribución a convenir."), ["salario-sin-banda"])
        self.assertEqual(self.ids("Salario competitivo: 24.000 € brutos."), [])
        self.assertEqual(self.ids("Contrato indefinido."), [])

    def test_banda_publicada_pide_un_rango_en_euros(self):
        for texto in ("Banda de 24.000 a 28.000 € brutos", "Entre 26.000 y 30.000 euros", "24.000 € - 28.000 €", "Salario 24-28k €"):
            self.assertEqual(self.ids(texto), ["banda-salarial"], texto)
        self.assertEqual(self.ids("Salario de 26.000 €/año"), [])

    def test_falsos_positivos_conocidos(self):
        self.assertEqual(self.ids("Aplicamos buenas prácticas de desarrollo."), [])
        self.assertEqual(self.ids("Tienes buen desplazamiento al trabajo en metro."), [])
        self.assertEqual(self.ids("Presencial 100%, sin teletrabajo."), [])
        self.assertEqual(self.ids("Prácticas de código limpio."), [])
        self.assertEqual(self.ids("Jornada completa."), [])

    def test_resto_de_senales(self):
        self.assertEqual(self.ids("Contrato por obra y servicio."), ["obra-y-servicio"])
        self.assertEqual(self.ids("Se trata de una beca."), ["practicas"])
        self.assertEqual(self.ids("Proyecto en cliente final con incorporación a proyecto."), ["consultora"])
        self.assertEqual(self.ids("Disponibilidad para viajar."), ["viajar"])
        self.assertEqual(self.ids("Trabajo remoto o híbrido."), ["teletrabajo"])
        self.assertEqual(self.ids("Tendrás un mentor."), ["formacion"])
        self.assertEqual(self.ids("Jornada intensiva en verano."), ["jornada-intensiva"])

    def test_alertas_antes_que_informacion_y_buenas_senales(self):
        orden = [s["tipo"] for s in senales.detectar("Teletrabajo. Salario competitivo. Proyectos en cliente. Obra y servicio.")]
        self.assertEqual(orden, sorted(orden, key=["alerta", "info", "positiva"].index))

    def test_cada_senal_trae_la_linea_de_la_oferta_que_la_activa(self):
        s = senales.detectar("Algo.\nSalario competitivo según valía\nOtra cosa.")[0]
        self.assertEqual(s["evidencia"], "Salario competitivo según valía")


class TestInformeYComando(unittest.TestCase):
    OFERTA = (CORPUS / "02-consultora-fullstack.txt")

    @classmethod
    def setUpClass(cls):
        cls.informe = analizar(cls.OFERTA.read_text(encoding="utf-8"), CV_SPRING)
        cls.sin_cv = analizar(cls.OFERTA.read_text(encoding="utf-8"))

    def test_las_cuatro_salidas_pintan_requisitos_senales_y_preguntas(self):
        for nombre, texto in (("html", informe_html.renderizar(self.informe)), ("md", informe_md.renderizar(self.informe)),
                              ("terminal", terminal.renderizar(self.informe, terminal.Color(False)))):
            with self.subTest(formato=nombre):
                self.assertIn("Radiografía de la oferta", texto)
                self.assertIn("Consultora u outsourcing", texto)
                self.assertIn("Pregunta", texto)
                self.assertIn("Spring Boot", texto)
        datos_json = json.loads(informe_json.renderizar(self.informe))
        self.assertEqual((datos_json["modulo"], datos_json["esquema"]), ("oferta", 2))
        self.assertEqual({s["id"] for s in datos_json["extra"]["senales"]}, {"consultora", "viajar", "salario-sin-banda"})
        self.assertTrue(all(s["pregunta"] and s["explicacion"] for s in datos_json["extra"]["senales"]))
        self.assertIn("Spring Boot", datos_json["extra"]["demostrados"])
        self.assertEqual(datos_json["nota"], round(datos_json["extra"]["encaje"]))

    def test_sin_cv_los_informes_se_pintan_sin_nota(self):
        html = informe_html.renderizar(self.sin_cv)
        self.assertIn("Qué pide la oferta", html)
        self.assertIn("--cv", html)
        self.assertNotIn("Tu siguiente paso", html)
        self.assertIn("Radiografía de la oferta", html)
        self.assertEqual(html.count("take<b>dev</b>easy"), 1)
        self.assertIn("Pasa tu CV", terminal.renderizar(self.sin_cv, terminal.Color(False)))

    def test_html_autocontenido_y_el_coral_solo_en_el_siguiente_paso(self):
        html = informe_html.renderizar(self.informe)
        self.assertEqual(re.findall(r"<link\b[^>]*href=.(?!data:)", html), [])
        self.assertNotRegex(html, r'(href|src)=["\']https?://')
        self.assertEqual(html.count('class="siguiente"'), 1)
        cuerpo = html.split("</style>")[1]
        self.assertNotIn("coral", cuerpo.replace("<b>dev</b>", ""))
        self.assertNotRegex(re.sub(r"<svg.*?</svg>", "", cuerpo, flags=re.S), r"#[0-9a-fA-F]{6}\b")

    def test_comando_con_y_sin_cv(self):
        with tempfile.TemporaryDirectory() as d:
            cv = Path(d, "Ana-Perez-CV.txt")
            cv.write_text(CV_SPRING, encoding="utf-8")
            codigo, salida, error = ejecutar("oferta", str(self.OFERTA), "--cv", str(cv), "--sin-color", "--sin-informe", "--json", str(Path(d, "o.json")))
            self.assertEqual((codigo, error), (0, ""))
            self.assertIn("NOTA", salida)
            self.assertIn("Radiografía de la oferta", salida)
            self.assertEqual(json.loads(Path(d, "o.json").read_text(encoding="utf-8"))["extra"]["cv"], "Ana-Perez-CV.txt")
            codigo, salida, _ = ejecutar("oferta", str(self.OFERTA), "--sin-color", "--sin-informe")
            self.assertEqual(codigo, 0)
            self.assertNotIn("NOTA", salida)
            self.assertIn("Pasa tu CV con --cv", salida)
            codigo, salida, _ = ejecutar("oferta", str(self.OFERTA), "--json", "-")
            self.assertEqual(json.loads(salida)["nota"], -1)

    def test_min_comparar_y_errores(self):
        with tempfile.TemporaryDirectory() as d:
            cv = Path(d, "cv.txt")
            cv.write_text(CV_SPRING, encoding="utf-8")
            base = ["oferta", str(self.OFERTA), "--cv", str(cv), "--sin-informe", "--sin-color"]
            codigo, _, error = ejecutar(*base, "--min", "99")
            self.assertEqual(codigo, 1)
            self.assertIn("no llega al mínimo", error)
            self.assertEqual(ejecutar(*base, "--min", "10")[0], 0)
            antes = Path(d, "antes.json")
            ejecutar(*base, "--json", str(antes))
            codigo, salida, _ = ejecutar(*base, "--comparar", str(antes))
            self.assertEqual(codigo, 0)
            self.assertIn("Antes", salida)
            otro = Path(d, "otro.json")
            ejecutar("cv", str(cv), "--sin-informe", "--json", str(otro))
            codigo, _, error = ejecutar(*base, "--comparar", str(otro))
            self.assertEqual(codigo, 2)
            self.assertIn("filtro oferta", error)
            codigo, _, error = ejecutar("oferta", str(Path(d, "no-existe.txt")))
            self.assertEqual(codigo, 2)
            self.assertIn("No encuentro la oferta", error)
            codigo, _, error = ejecutar("oferta", str(self.OFERTA), "--cv", str(Path(d, "no-existe.pdf")))
            self.assertEqual(codigo, 2)
            self.assertIn("No encuentro", error)

    def test_oferta_pegada_entre_comillas(self):
        codigo, salida, _ = ejecutar("oferta", "Requisitos: Java y Docker. Teletrabajo y salario competitivo.", "--sin-informe", "--sin-color", "--json", "-")
        self.assertEqual(codigo, 0)
        self.assertEqual({r["tecnologia"] for r in json.loads(salida)["extra"]["requisitos"]}, {"Java", "Docker"})

    def test_ayuda_y_portada_listan_oferta(self):
        codigo, portada, _ = ejecutar()
        self.assertEqual(codigo, 0)
        self.assertIn("filtro oferta", portada)
        self.assertIn("filtro coherencia", portada)
        _, ayuda, _ = ejecutar("--help")
        filas = [ln.split()[0] for ln in ayuda.split("comandos:")[1].split("opciones:")[0].splitlines() if ln.strip()]
        self.assertEqual(filas, ["inicio", "plan", "repo", "cv", "oferta", "coherencia", "linkedin", "entrevista", "demanda", "seguimiento", "importar", "github", "empresas",
                                "panel"])
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
            cli.main(["oferta", "--help"])
        self.assertEqual(cm.exception.code, 0)
        for texto in ("--cv", "--min", "--comparar", "--json", "ejemplos:", "demostrado"):
            self.assertIn(texto, salida.getvalue())


class TestOfertaConCodigoPegado(unittest.TestCase):
    def test_el_contenido_de_script_y_style_no_son_requisitos(self):
        from unittest import mock
        sucia = "Desarrollador backend junior\nRequisitos: Python y Docker.\n<script>var java = 1; var react = 2;</script>\n<STYLE type='x'>.spring { color: red }</STYLE>\n"
        vistos = []

        def espia(texto):
            vistos.append(texto)
            return clasificar(texto)

        with mock.patch.object(modulo_oferta, "clasificar", espia):
            modulo_oferta.analizar(sucia)
        self.assertEqual(1, len(vistos))
        for ajeno in ("java", "react", "spring", "<script", "<STYLE"):
            self.assertNotIn(ajeno, vistos[0])
        self.assertIn("Python y Docker", vistos[0])


class TestAvisosG6(unittest.TestCase):
    """G-6 (G18): avisos sin peso que faltaban o sobraban; el encaje y la nota no cambian."""

    def ids(self, texto):
        return [s["id"] for s in senales.detectar(texto)]

    def avisos(self, texto):
        return analizar(texto, BUENO).avisos

    def test_sueldo_a_negociar_y_depending_on_experience_avisan_de_salario_sin_banda(self):
        for texto in ("Sueldo a negociar.", "Sueldo a convenir según valía.", "Salary depending on experience.", "Salary DOE", "Compensation: DOE"):
            self.assertEqual(self.ids(texto), ["salario-sin-banda"], texto)
        self.assertEqual(self.ids("Sueldo a negociar: 22.000 € brutos."), [])

    def test_el_reclamo_de_academia_avisa_y_no_es_unas_practicas(self):
        oferta = "Curso de programación con empleo garantizado. Pagas solo la matrícula y te damos una beca de ayuda."
        self.assertTrue(any("reclamo" in a for a in self.avisos(oferta)))
        self.assertNotIn("practicas", self.ids(oferta))
        self.assertIn("practicas", self.ids("Programa de prácticas curriculares. Beca de 600 € al mes."))

    def test_el_tono_rockstar_avisa(self):
        self.assertTrue(any("rockstar" in a.lower() for a in self.avisos("Buscamos un rockstar de Java para nuestro equipo ninja.\nRequisitos\n- Java")))
        self.assertFalse(any("tono" in a.lower() for a in self.avisos("Buscamos una persona de Java para nuestro equipo.\nRequisitos\n- Java")))

    def test_todo_en_verde_no_se_dice_con_la_nota_topada_por_la_experiencia(self):
        oferta = "Desarrollador Java.\nRequisitos\n- Java\n- Mínimo 3 años de experiencia"
        informe = analizar(oferta, BUENO)
        self.assertTrue(any(a.startswith("Pide experiencia") for a in informe.avisos))
        self.assertFalse(informe.prioridades)
        self.assertNotIn("Todo en verde", terminal.renderizar(informe, terminal.Color(False)))


if __name__ == "__main__":
    unittest.main()
