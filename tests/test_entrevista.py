"""Fase 5 · `filtro entrevista`: preguntas deterministas a partir del repo, la oferta y el CV."""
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
from fixtures import good_repo

from filtro_junior import cli
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import entrevista as modulo_entrevista
from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar
from filtro_junior.nucleo import datos


def w(raiz, rel, texto):
    """Escribe en UTF-8 (el `w` de fixtures usa la codificación del sistema)."""
    ruta = Path(raiz, rel)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


CAMPOS = {"texto", "por_que_te_la_hacen", "como_responder", "fuente", "fuente_nombre", "evidencia", "probabilidad"}
OFERTA_DOCKER = """Desarrollador/a Java junior
Requisitos
- Java y Spring Boot
- Docker
- Git
Se valorará Kubernetes.
Ofrecemos salario competitivo y proyecto en cliente final.
"""


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def repo_flojo(self, nombre="pistalibre"):
        """Un repo mínimo: README pobre, sin tests, sin CI y sin Docker."""
        ruta = self.tmp / nombre
        ruta.mkdir()
        w(ruta, "README.md", "# proyecto\n")
        w(ruta, "package.json", '{"name":"x","dependencies":{"express":"4"}}')
        w(ruta, "src/reservas/ReservaService.js", "module.exports = function reservar() {\n" + "  console.log('x');\n" * 40 + "};\n")
        w(ruta, "src/index.js", "const r = require('./reservas/ReservaService');\nr();\n")
        return ruta

    def repo_java(self, nombre="turnos"):
        ruta = self.tmp / nombre
        ruta.mkdir()
        w(ruta, "README.md", "# Turnos\n\nAplicación para repartir turnos de trabajo entre el personal de una tienda pequeña sin solapes.\n\n## Tecnologías\n\nJava, Spring Boot, PostgreSQL.\n")
        w(ruta, "pom.xml", "<project><dependencies><dependency><artifactId>spring-boot-starter-web</artifactId></dependency>"
                           "<dependency><artifactId>spring-boot-starter-security</artifactId></dependency>"
                           "<dependency><artifactId>postgresql</artifactId></dependency></dependencies></project>")
        w(ruta, "src/main/resources/application.yml", "spring:\n  datasource:\n    url: jdbc:postgresql://localhost/turnos\n")
        for capa in ("controller", "service", "repository"):
            w(ruta, f"src/main/java/es/turnos/{capa}/Turno{capa.capitalize()}.java", f"package es.turnos.{capa};\npublic class Turno{capa.capitalize()} {{\n}}\n")
        w(ruta, "src/main/java/es/turnos/security/JwtFilter.java", "package es.turnos.security;\npublic class JwtFilter {}\n")
        return ruta

    def entrevista(self, ruta, oferta=None, evidencia=None):
        repo = cargar(str(ruta))
        informe_repo = modulo_repo.auditar(repo)
        perfil = perfil_de(repo, informe_repo, str(ruta))
        informe_oferta = modulo_oferta.analizar(oferta, evidencia) if oferta else None
        return modulo_entrevista.analizar(repo, informe_repo, perfil, informe_oferta)

    @staticmethod
    def preguntas(informe, fuente=None):
        return [p for p in informe.extra["preguntas"] if fuente is None or p["fuente"] == fuente]


class TestPreguntas(Base):
    def test_sin_nota_y_con_las_preguntas_en_extra(self):
        informe = self.entrevista(self.repo_flojo())
        self.assertEqual((informe.modulo, informe.nota, informe.letra), ("entrevista", -1, ""))
        self.assertFalse(informe.puntua)
        self.assertGreater(len(informe.extra["preguntas"]), 10)

    def test_cada_pregunta_tiene_sus_campos_y_cita_su_evidencia(self):
        informe = self.entrevista(self.repo_flojo(), OFERTA_DOCKER)
        self.assertTrue(informe.extra["preguntas"])
        for p in informe.extra["preguntas"]:
            self.assertLessEqual(CAMPOS, set(p), p["texto"])
            for campo in ("texto", "por_que_te_la_hacen", "como_responder"):
                self.assertTrue(p[campo].strip(), (campo, p["texto"]))
            self.assertIn(p["fuente"], datos.entrevista()["fuentes"])
            self.assertTrue(p["evidencia"], f"sin evidencia: {p['texto']}")
            self.assertTrue(all(isinstance(e, str) and e for e in p["evidencia"]))
            self.assertNotRegex(p["texto"] + p["como_responder"], r"\{[a-z_]+\}", "queda un hueco de plantilla sin rellenar")

    def test_orden_de_las_fuentes_debiles_oferta_decisiones_codigo_stack_siempre(self):
        informe = self.entrevista(self.repo_java(), OFERTA_DOCKER)
        orden = datos.entrevista()["orden_fuentes"]
        self.assertEqual(orden, ["puntos-debiles", "oferta", "decisiones", "codigo", "stack", "siempre"])
        indices = [orden.index(p["fuente"]) for p in informe.extra["preguntas"]]
        self.assertEqual(indices, sorted(indices))
        self.assertEqual(set(p["fuente"] for p in informe.extra["preguntas"]), set(orden))

    def test_repo_sin_tests_incluye_la_pregunta_incomoda_con_su_respuesta_honesta(self):
        informe = self.entrevista(self.repo_flojo())
        tests = [p for p in self.preguntas(informe, "puntos-debiles") if p.get("hallazgo") == "repo.tests"]
        self.assertEqual(len(tests), 1)
        p = tests[0]
        self.assertIn("tests", p["texto"].lower())
        self.assertIn("pistalibre", p["texto"])
        self.assertIn("ReservaService.js", p["texto"])   # el archivo más grande, no un ejemplo genérico
        self.assertIn("Reconócelo", p["como_responder"])
        self.assertIn("tarea «Tiene tests automatizados» de tu plan", p["como_responder"])
        self.assertTrue(any("tests" in e.lower() for e in p["evidencia"]))
        self.assertFalse(any(e.startswith("repo.") for e in p["evidencia"]))      # sin claves internas
        # y es de las primeras: los puntos débiles van antes que todo lo demás
        self.assertLess([q["texto"] for q in informe.extra["preguntas"]].index(p["texto"]), 5)

    def test_repo_con_tests_no_tiene_esa_pregunta(self):
        carpeta = self.tmp / "bueno"
        carpeta.mkdir()
        good_repo(carpeta)
        informe = self.entrevista(carpeta)
        self.assertFalse([p for p in self.preguntas(informe, "puntos-debiles") if p.get("hallazgo") == "repo.tests"])

    def test_oferta_que_pide_docker_con_repo_sin_docker(self):
        informe = self.entrevista(self.repo_flojo(), OFERTA_DOCKER)
        docker = [p for p in self.preguntas(informe, "oferta") if p.get("tecnologia") == "Docker"]
        self.assertEqual(len(docker), 1)
        p = docker[0]
        self.assertIn("imprescindible", p["texto"])
        self.assertIn("No lo he usado en un proyecto", p["como_responder"])
        self.assertIn("Dockerfile", p["como_responder"])
        self.assertTrue(any("La oferta dice" in e for e in p["evidencia"]))
        # lo deseable (Kubernetes) no genera pregunta; lo que el repo ya tiene (Git no, pero Java sí en otro repo) tampoco duplica
        self.assertFalse([q for q in self.preguntas(informe, "oferta") if q.get("tecnologia") == "Kubernetes"])

    def test_la_respuesta_no_pone_en_la_boca_algo_que_la_persona_no_ha_hecho(self):
        # Cuarta ronda: «he hecho un Dockerfile para X» salía aunque X no tuviera Dockerfile. Ahora es algo que hacer, no algo que afirmar.
        informe = self.entrevista(self.repo_flojo(), OFERTA_DOCKER)
        docker = next(p for p in self.preguntas(informe, "oferta") if p.get("tecnologia") == "Docker")
        como = docker["como_responder"]
        self.assertNotRegex(como, r"he hecho|lo he ejecutado|he ejecutado")
        self.assertIn("No lo he usado en un proyecto", como)
        self.assertRegex(como, r"intenta (crear|escribir|añadir)")
        self.assertIn("no digas que lo has hecho si no es verdad", como)
        acciones = datos.entrevista()["oferta"]["imprescindible"]
        for tecnologia, accion in [*acciones["acciones"].items(), ("genérica", acciones["accion_generica"])]:
            self.assertRegex(accion.split()[0], r"(ar|er|ir)$", f"{tecnologia}: la acción debe ir en infinitivo: {accion!r}")
            self.assertNotRegex(accion, r"\b(he|hice|desplegué|lo he)\b", f"{tecnologia}: {accion!r}")

    def test_la_pregunta_del_ci_dice_lo_que_de_verdad_le_falta(self):
        # Cuarta ronda: «Tu CI no ejecuta los tests o el lint» salía también cuando el CI sí ejecutaba los tests.
        def pregunta_ci(workflow):
            ruta = self.repo_flojo(f"ci{abs(hash(workflow))}")
            w(ruta, ".github/workflows/ci.yml", workflow)
            informe = self.entrevista(ruta)
            return [p for p in self.preguntas(informe, "puntos-debiles") if p.get("hallazgo") == "repo.ci-tests"]
        solo_tests = pregunta_ci("name: ci\non: push\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - run: npm test\n")
        self.assertEqual(1, len(solo_tests))
        self.assertIn("ejecuta tests pero no lint", solo_tests[0]["texto"])
        self.assertNotIn("no ejecuta los tests", solo_tests[0]["texto"])
        nada = pregunta_ci("name: ci\non: push\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hola\n")
        self.assertEqual(1, len(nada))
        self.assertIn("no ejecuta tests ni lint", nada[0]["texto"])

    def test_si_el_repo_ya_demuestra_docker_no_hay_pregunta_de_docker_de_la_oferta(self):
        carpeta = self.tmp / "bueno"
        carpeta.mkdir()
        good_repo(carpeta)
        informe = self.entrevista(carpeta, "Requisitos\n- Docker\n- Kafka\n")
        tecnologias = [p.get("tecnologia") for p in self.preguntas(informe, "oferta")]
        self.assertNotIn("Docker", tecnologias)
        self.assertIn("Kafka", tecnologias)

    def test_con_cv_lo_solo_nombrado_se_pregunta_distinto(self):
        from filtro_junior.modulos.cv.lectura import Documento
        cv = Documento("Ana\nProyectos\nTurnos · API con Spring Boot\nHabilidades\nDocker, Kafka\n", 1, "txt")
        evidencia = __import__("filtro_junior.modulos.cv", fromlist=["evidencia"]).evidencia(cv)
        informe = self.entrevista(self.repo_flojo(), OFERTA_DOCKER, evidencia)
        docker = next(p for p in self.preguntas(informe, "oferta") if p.get("tecnologia") == "Docker")
        self.assertIn("solo lo nombras", docker["texto"])
        self.assertIn("qué has hecho exactamente", docker["texto"])

    def test_preguntas_para_hacer_salen_de_la_radiografia_de_la_oferta(self):
        informe = self.entrevista(self.repo_flojo(), OFERTA_DOCKER)
        para_hacer = informe.extra["preguntas_para_hacer"]
        self.assertTrue(para_hacer)
        senales = {s["id"] for s in modulo_oferta.analizar(OFERTA_DOCKER).extra["senales"]}
        self.assertTrue({p["senal"] for p in para_hacer} <= senales)
        self.assertIn("consultora", {p["senal"] for p in para_hacer})
        self.assertTrue(all(p["texto"].startswith("Pregunta para hacer tú") for p in para_hacer))
        self.assertEqual(self.entrevista(self.repo_flojo("otro")).extra["preguntas_para_hacer"], [])

    def test_decisiones_base_de_datos_estructura_y_autenticacion(self):
        informe = self.entrevista(self.repo_java())
        decisiones = {p["clave"]: p for p in self.preguntas(informe, "decisiones")}
        self.assertLessEqual({"base-de-datos", "estructura", "autenticacion"}, set(decisiones))
        self.assertIn("¿Por qué PostgreSQL y no MongoDB en turnos?", decisiones["base-de-datos"]["texto"])
        self.assertTrue(any("controller" in e for e in decisiones["estructura"]["evidencia"]))
        self.assertTrue(any("JwtFilter" in e or "pom.xml" in e for e in decisiones["autenticacion"]["evidencia"]))

    def test_preguntas_de_tecnologia_con_el_nombre_del_proyecto(self):
        informe = self.entrevista(self.repo_java())
        stack = self.preguntas(informe, "stack")
        textos = " ".join(p["texto"] for p in stack)
        # Sin @Transactional en el código, la pregunta «¿dónde lo has usado?» daría por hecho algo falso (ver TestPremisas).
        self.assertNotIn("@Transactional", textos)
        self.assertIn("turnos", textos)
        self.assertTrue(all(p["tecnologia"] for p in stack))
        por_tecnologia = {}
        for p in stack:
            por_tecnologia[p["tecnologia"]] = por_tecnologia.get(p["tecnologia"], 0) + 1
        self.assertTrue(all(1 <= n <= 3 for n in por_tecnologia.values()))

    def test_codigo_concreto_los_tres_archivos_mas_grandes(self):
        informe = self.entrevista(self.repo_flojo())
        codigo = self.preguntas(informe, "codigo")
        self.assertEqual(len(codigo), 2)   # el repo solo tiene dos archivos de código
        self.assertIn("src/reservas/ReservaService.js", codigo[0]["texto"])
        self.assertIn("línea a línea", codigo[0]["texto"])
        self.assertEqual([a["ruta"] for a in informe.extra["archivos_clave"]][0], "src/reservas/ReservaService.js")

    def test_preguntas_de_siempre_con_guia_situacion_que_hice_y_resultado(self):
        informe = self.entrevista(self.repo_java())
        siempre = {p["id"]: p for p in self.preguntas(informe, "siempre")}
        self.assertIn("proyecto-2-minutos", siempre)
        self.assertIn("ia", siempre)
        self.assertIn("mas-tiempo", siempre)
        for p in siempre.values():
            self.assertEqual(set(p["guia"]), {"situacion", "hice", "resultado"})
            self.assertIn("situación", p["como_responder"])
        guia = siempre["proyecto-2-minutos"]["guia"]
        self.assertIn("turnos", guia["situacion"])
        self.assertIn("Aplicación para repartir turnos", guia["situacion"])
        self.assertIn("Spring Boot", guia["hice"])
        self.assertIn("«¿Cómo usas la IA", "«" + siempre["ia"]["texto"])

    def test_pitch_y_chuleta(self):
        informe = self.entrevista(self.repo_java())
        pitch = informe.extra["pitch"]
        for trozo in ("turnos", "Spring Boot", "Aplicación para repartir turnos"):
            self.assertIn(trozo, pitch)
        self.assertEqual(len(informe.extra["chuleta"]), 5)
        self.assertNotIn("¿Háblame de tu proyecto en 2 minutos", " ".join(informe.extra["chuleta"]))
        self.assertTrue(all(p in [q["texto"] for q in informe.extra["preguntas"]] for p in informe.extra["chuleta"]))

    def test_es_determinista(self):
        a = self.entrevista(self.repo_java())
        b = self.entrevista(self.tmp / "turnos")
        self.assertEqual([p["texto"] for p in a.extra["preguntas"]], [p["texto"] for p in b.extra["preguntas"]])


class TestPremisas(Base):
    """La pregunta no pone en la boca lo que el repo no tiene (@Transactional, JOIN, relaciones entre entidades)."""

    def _textos(self, ruta):
        repo = cargar(str(ruta))
        informe_repo = modulo_repo.auditar(repo)
        perfil = perfil_de(repo, informe_repo, str(ruta))
        salida = []
        for semilla in range(12):
            salida += [p["texto"] for p in modulo_entrevista.analizar(repo, informe_repo, perfil, semilla=semilla).extra["preguntas"]]
        return " ".join(salida)

    def test_sin_transactional_ni_join_ni_relaciones_no_se_preguntan(self):
        w(self.repo_java(), "src/main/java/es/turnos/repository/TurnoDao.java", "class TurnoDao { void a(java.sql.Connection c) {} }")
        todo = self._textos(self.tmp / "turnos")
        for tema in ("@Transactional", "JOIN", "relación entre entidades", "LAZY"):
            self.assertNotIn(tema, todo, tema)

    def test_con_transactional_join_y_relaciones_si_se_pueden_preguntar(self):
        ruta = self.repo_java()
        w(ruta, "src/main/java/es/turnos/service/TurnoServicio.java", "@Transactional class TurnoServicio {}")
        w(ruta, "src/main/java/es/turnos/model/Turno.java", "@Entity class Turno { @OneToMany(fetch = FetchType.LAZY) java.util.List<X> xs; }")
        w(ruta, "src/main/resources/consulta.sql", "SELECT * FROM turno t INNER JOIN persona p ON p.id = t.persona_id;")
        todo = self._textos(ruta)
        for tema in ("@Transactional", "JOIN"):
            self.assertIn(tema, todo, tema)


class TestSinRepetidas(unittest.TestCase):
    def test_preguntas_casi_iguales_se_quedan_en_una(self):
        from filtro_junior.modulos.entrevista import _sin_parecidas
        a = {"texto": "Intento arrancar mi-app y no sé cómo: ¿qué comandos hay que ejecutar y qué necesito instalar?"}
        b = {"texto": "Intento arrancar mi-app y no sé cómo: ¿qué comandos hay que ejecutar y qué hay que instalar?"}
        c = {"texto": "¿Qué diferencia hay entre una lista y un conjunto en tu proyecto?"}
        self.assertEqual(_sin_parecidas([a, b, c]), [a, c])
        # sobre archivos distintos se mantienen
        x = {"texto": "Explícame qué hace la función de Reserva.java y por qué la separaste", "archivo": "Reserva.java"}
        y = {"texto": "Explícame qué hace la función de Pista.java y por qué la separaste", "archivo": "Pista.java"}
        self.assertEqual(_sin_parecidas([x, y]), [x, y])


class TestSalidasYComando(Base):
    def test_terminal_muestra_como_mucho_quince_y_el_html_las_lleva_todas(self):
        ruta = self.repo_flojo()
        html = self.tmp / "e.html"
        codigo, salida, error = ejecutar("entrevista", str(ruta), "--html", str(html), "--sin-color")
        self.assertEqual(codigo, 0, error)
        total = json.loads(ejecutar("entrevista", str(ruta), "--sin-informe", "--json", "-")[1])["extra"]["preguntas"]
        self.assertGreater(len(total), 15)
        numeradas = re.findall(r"^  (\d+)\. ", salida, re.M)
        self.assertEqual(len(numeradas), 15)
        self.assertIn(f"y {len(total) - 15} preguntas más en el informe completo", salida)
        pagina = html.read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"<b>\d+\. ", pagina)), len(total))
        _, corta, _ = ejecutar("entrevista", str(ruta), "--sin-informe", "--sin-color", "--top", "4")
        self.assertEqual(len(re.findall(r"^  (\d+)\. ", corta, re.M)), 4)

    def test_html_con_chuleta_imprimible_autocontenido_y_marca(self):
        ruta = self.repo_java()
        html = self.tmp / "e.html"
        self.assertEqual(ejecutar("entrevista", str(ruta), "--html", str(html), "--oferta", str(self.oferta()))[0], 0)
        pagina = html.read_text(encoding="utf-8")
        self.assertIn("Chuleta para imprimir", pagina)
        self.assertIn("Tu presentación de 2 minutos", pagina)
        self.assertEqual(pagina.count("class=\"lista-simple\"") >= 1, True)
        chuleta = pagina[pagina.index("<section class=\"card chuleta\">"):]
        chuleta = chuleta[:chuleta.index("</section>")]
        self.assertEqual(chuleta.count("<li>"), 5)
        self.assertIn("@media print", pagina)
        self.assertIn("break-before:page", pagina)
        self.assertNotRegex(pagina, r'(?:<link[^>]+href="https?://|@import|src="https?://)')
        self.assertIn("Preguntas para hacer tú al final", pagina)
        # coral solo en el wordmark (dev) y, si lo hubiera, en el siguiente paso: aquí no hay «siguiente paso»
        css = pagina[pagina.index("<style>"):pagina.index("</style>")]
        usos = re.findall(r"[^{}]*\{[^{}]*var\(--tde-coral\)[^{}]*\}", css)
        for regla in usos:
            self.assertRegex(regla, r"\.wm b|\.siguiente")
        self.assertNotIn("Tu siguiente paso", pagina)

    def oferta(self):
        ruta = self.tmp / "oferta.txt"
        ruta.write_text(OFERTA_DOCKER, encoding="utf-8")
        return ruta

    def test_markdown_y_json(self):
        ruta = self.repo_java()
        md = self.tmp / "e.md"
        codigo, salida, _ = ejecutar("entrevista", str(ruta), "--sin-informe", "--md", str(md), "--json", "-")
        self.assertEqual(codigo, 0)
        d = json.loads(salida)
        self.assertEqual((d["herramienta"], d["esquema"], d["modulo"], d["nota"]), ("filtro-junior", 2, "entrevista", -1))
        self.assertEqual(d["hallazgos"], [])
        texto = md.read_text(encoding="utf-8")
        self.assertIn("## Preguntas que te pueden hacer", texto)
        self.assertIn("Cómo responder", texto)
        self.assertIn("Tu presentación de 2 minutos", texto)

    def test_con_oferta_y_cv_por_la_linea_de_comandos(self):
        cv = self.tmp / "cv.txt"
        cv.write_text("Ana\nProyectos\nTurnos · API con Spring Boot\nHabilidades\nDocker\n", encoding="utf-8")
        codigo, salida, error = ejecutar("entrevista", str(self.repo_flojo()), "--oferta", str(self.oferta()), "--cv", str(cv), "--sin-informe", "--json", "-")
        self.assertEqual(codigo, 0, error)
        d = json.loads(salida)
        self.assertEqual(d["extra"]["oferta"], "oferta.txt")
        self.assertEqual(d["extra"]["cv"], "cv.txt")
        docker = next(p for p in d["extra"]["preguntas"] if p.get("tecnologia") == "Docker")
        self.assertIn("solo lo nombras", docker["texto"])

    def test_errores_claros(self):
        codigo, _, error = ejecutar("entrevista", str(self.tmp / "no-existe"), "--sin-informe")
        self.assertEqual(codigo, 2)
        self.assertIn("no encuentro la ruta", error)
        codigo, _, error = ejecutar("entrevista", str(self.repo_flojo()), "--oferta", "no-existe.txt", "--sin-informe")
        self.assertEqual(codigo, 2)
        self.assertIn("oferta", error)

    def test_ayuda_con_ejemplos(self):
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
            cli.main(["entrevista", "--help"])
        self.assertEqual(cm.exception.code, 0)
        for trozo in ("ejemplos:", "--oferta", "--cv", "--top", "chuleta", "No usa inteligencia artificial"):
            self.assertIn(trozo, salida.getvalue())

    def test_markdown_y_html_sin_oferta_no_tienen_preguntas_para_hacer(self):
        informe = self.entrevista(self.repo_java())
        self.assertNotIn("Preguntas para hacer tú", informe_html.renderizar(informe))
        self.assertNotIn("Preguntas para hacer tú", informe_md.renderizar(informe))

    def test_el_detalle_que_falta_no_deja_un_hueco_en_la_pregunta(self):
        from filtro_junior.modulos.entrevista import _rellenar
        sin = _rellenar("{detalle} ¿Qué comprueba entonces tu CI?", {"proyecto": "P"})
        self.assertNotIn("[completa", sin)
        self.assertEqual(sin, "¿Qué comprueba entonces tu CI?")
        con = _rellenar("{detalle} ¿Qué comprueba entonces tu CI?", {"detalle": "Tu CI no ejecuta tests."})
        self.assertEqual(con, "Tu CI no ejecuta tests. ¿Qué comprueba entonces tu CI?")
        self.assertIn("[completa", _rellenar("{archivo}", {}))       # lo demás sigue marcando el hueco


if __name__ == "__main__":
    unittest.main()
