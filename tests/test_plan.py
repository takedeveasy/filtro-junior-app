"""Fase 2: carpeta mi-candidatura, `filtro inicio`, `filtro plan`, nota global, plan semanal y progreso."""
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import bad_repo, good_repo, w
from test_cv import BUENO

from filtro_junior import cli
from filtro_junior import plan as modulo_plan
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import markdown as informe_md
from filtro_junior.informes import terminal
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo import datos
from filtro_junior.nucleo.hallazgos import construir
from filtro_junior.nucleo.modelo import Informe, Resultado
from filtro_junior.plan import calculo, ejecucion, inicio
from filtro_junior.plan import candidatura as cand

OFERTA = "Buscamos junior con Java, Spring Boot, PostgreSQL y Docker. Se valora Angular y Kubernetes."


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


def repo_simple(ruta):
    """Repo mínimo sin git: README pobre y sin tests."""
    Path(ruta).mkdir(parents=True, exist_ok=True)
    w(ruta, "README.md", "# proyecto\n")
    w(ruta, "package.json", '{"name":"x"}')


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))
        self.carpeta = self.tmp / "mi-candidatura"

    def inicio(self, *repos, extra=(), horas="10"):
        args = ["inicio", "--no-interactivo", "--carpeta", str(self.carpeta), "--nombre", "Lucía Ramos", "--formacion", "fp",
                "--stack", "Java,Spring Boot", "--ciudad", "Valencia", "--horas-semana", horas]
        for r in repos:
            args += ["--repo", str(r)]
        codigo, salida, error = ejecutar(*args, *extra)
        self.assertEqual(codigo, 0, error)
        return salida

    def poner_cv(self, texto=BUENO):
        (self.carpeta / "cv").mkdir(parents=True, exist_ok=True)
        (self.carpeta / "cv" / "Lucia-Ramos-CV.txt").write_text(texto, encoding="utf-8")

    def poner_oferta(self, nombre="oferta1.txt", texto=OFERTA):
        (self.carpeta / "ofertas").mkdir(parents=True, exist_ok=True)
        (self.carpeta / "ofertas" / nombre).write_text(texto, encoding="utf-8")

    def repos(self, *nombres):
        rutas = []
        for n in nombres:
            r = self.tmp / n
            repo_simple(r)
            rutas.append(r)
        return rutas

    def generar(self, sin_red=True, **kw):
        return modulo_plan.generar(cand.leer(self.carpeta), sin_red=sin_red, **kw)[0]


class TestCandidatura(Base):
    def test_inicio_no_interactivo_crea_carpeta_y_json_valido(self):
        cv = self.tmp / "mi-cv.txt"
        cv.write_text(BUENO, encoding="utf-8")
        repo = self.repos("pistalibre")[0]
        self.inicio(repo, extra=["--stack", "PostgreSQL", "--github", "@lucia-ramos", "--cv", str(cv)])
        for sub in ("cv", "ofertas", "historial"):
            self.assertTrue((self.carpeta / sub).is_dir(), sub)
        crudo = json.loads((self.carpeta / "candidatura.json").read_text(encoding="utf-8"))
        self.assertEqual(crudo["esquema"], 1)
        self.assertEqual((crudo["nombre"], crudo["formacion"], crudo["ciudad"], crudo["github"], crudo["horas_semana"]),
                         ("Lucía Ramos", "fp", "Valencia", "lucia-ramos", 10))
        self.assertEqual(crudo["stack"], ["Java", "Spring Boot", "PostgreSQL"])
        self.assertEqual(crudo["repos"], [str(repo.resolve())])
        self.assertTrue((self.carpeta / "cv" / "mi-cv.txt").is_file())
        c = cand.leer(self.carpeta)
        self.assertEqual(c.cv().name, "mi-cv.txt")

    def test_repetir_inicio_no_borra_nada_y_conserva_lo_no_cambiado(self):
        self.inicio()
        self.poner_cv()
        self.poner_oferta()
        (self.carpeta / "historial" / "antiguo.json").write_text("{}", encoding="utf-8")
        codigo, _, error = ejecutar("inicio", "--no-interactivo", "--carpeta", str(self.carpeta), "--horas-semana", "6")
        self.assertEqual(codigo, 0, error)
        for ruta in ("cv/Lucia-Ramos-CV.txt", "ofertas/oferta1.txt", "historial/antiguo.json"):
            self.assertTrue((self.carpeta / ruta).is_file(), ruta)
        c = cand.leer(self.carpeta)
        self.assertEqual((c.horas_semana, c.nombre, c.stack), (6, "Lucía Ramos", ["Java", "Spring Boot"]))

    def test_validacion_de_formacion_stack_horas_y_repos(self):
        base = ["inicio", "--no-interactivo", "--carpeta", str(self.carpeta), "--nombre", "Ana"]
        for opciones, texto in ([["--formacion", "master"], "fp, bootcamp, grado, autodidacta"], [["--stack", "x" * 60], "demasiado largo"],
                                [["--horas-semana", "mucho"], "número entero"], [["--horas-semana", "0"], "entre 1 y"],
                                [["--repo", str(self.tmp / "no-existe")], "No encuentro la carpeta"]):
            codigo, _, error = ejecutar(*base, *opciones)
            self.assertEqual(codigo, 2, opciones)
            self.assertIn(texto, error)
        self.assertFalse((self.carpeta / "candidatura.json").exists())
        codigo, _, error = ejecutar("inicio", "--no-interactivo", "--carpeta", str(self.carpeta))
        self.assertEqual(codigo, 2)
        self.assertIn("--nombre", error)

    def test_candidatura_con_valores_no_validos_da_mensaje_claro(self):
        self.inicio()
        archivo = self.carpeta / "candidatura.json"
        crudo = json.loads(archivo.read_text(encoding="utf-8"))
        crudo["formacion"] = "master"
        archivo.write_text(json.dumps(crudo), encoding="utf-8")
        codigo, _, error = ejecutar("plan", "--carpeta", str(self.carpeta), "--sin-red")
        self.assertEqual(codigo, 2)
        self.assertIn("master", error)
        archivo.write_text("no es json", encoding="utf-8")
        self.assertEqual(ejecutar("plan", "--carpeta", str(self.carpeta))[0], 2)

    def test_asistente_hace_siete_preguntas_con_defectos_y_valida(self):
        repo = self.repos("pistalibre")[0]
        respuestas = iter(["", "Lucía", "master", "bootcamp", "x" * 60, "Python, React", "Valencia", "@ana", str(repo), "", ""])
        preguntas, mensajes = [], []

        def preguntar(texto):
            preguntas.append(texto)
            return next(respuestas)

        # la primera respuesta (vacía) a la pregunta obligatoria del nombre se repite
        nuevo = inicio.asistente(inicio.valores_por_defecto(self.carpeta), preguntar, mensajes.append)
        self.assertEqual((nuevo.nombre, nuevo.formacion, nuevo.stack, nuevo.ciudad, nuevo.github, nuevo.horas_semana),
                         ("Lucía", "bootcamp", ["Python", "React"], "Valencia", "ana", 10))
        self.assertEqual(nuevo.repos, [str(repo.resolve())])
        validas = {p[:3] for p in preguntas if re.match(r"\d/7", p)}
        self.assertEqual(validas, {f"{i}/7" for i in range(1, 8)})
        self.assertTrue(any("necesaria" in m for m in mensajes))
        self.assertTrue(any("master" in m for m in mensajes))
        self.assertTrue(any("demasiado largo" in m for m in mensajes))

    def test_inicio_interactivo_propone_lo_actual_si_ya_existe(self):
        self.inicio()
        self.poner_cv()
        with mock.patch("builtins.input", side_effect=[""] * 7):
            codigo, salida, _ = ejecutar("inicio", "--carpeta", str(self.carpeta))
        self.assertEqual(codigo, 0)
        self.assertIn("respuestas actuales", salida)
        self.assertEqual(cand.leer(self.carpeta).nombre, "Lucía Ramos")
        self.assertTrue((self.carpeta / "cv" / "Lucia-Ramos-CV.txt").is_file())

    def test_orden_de_busqueda_carpeta_cwd_y_home(self):
        casa, trabajo = self.tmp / "casa", self.tmp / "trabajo"
        for base in (casa, trabajo, self.tmp / "otra"):
            (base / "mi-candidatura").mkdir(parents=True)
            (base / "mi-candidatura" / "candidatura.json").write_text("{}", encoding="utf-8")
        antes = os.getcwd()
        self.addCleanup(os.chdir, antes)
        os.chdir(trabajo)
        with mock.patch.object(Path, "home", return_value=casa):
            self.assertEqual(cand.buscar(str(self.tmp / "otra" / "mi-candidatura"))[0], self.tmp / "otra" / "mi-candidatura")
            self.assertEqual(cand.buscar()[0], Path.cwd() / "mi-candidatura")
            shutil.rmtree(trabajo / "mi-candidatura")
            self.assertEqual(cand.buscar()[0], casa / "mi-candidatura")
            shutil.rmtree(casa / "mi-candidatura")
            self.assertIsNone(cand.buscar()[0])
            self.assertIsNone(cand.buscar(str(self.tmp / "nada"))[0])

    def test_el_cv_que_cuenta_es_el_mas_reciente(self):
        self.inicio()
        (self.carpeta / "cv").mkdir(exist_ok=True)
        viejo, nuevo = self.carpeta / "cv" / "viejo.txt", self.carpeta / "cv" / "nuevo.md"
        viejo.write_text("a", encoding="utf-8")
        nuevo.write_text("b", encoding="utf-8")
        os.utime(viejo, (1, 1))
        (self.carpeta / "cv" / "notas.odt").write_text("x", encoding="utf-8")
        self.assertEqual(cand.leer(self.carpeta).cv(), nuevo)

    def test_plan_sin_candidatura_propone_inicio(self):
        antes = os.getcwd()
        self.addCleanup(os.chdir, antes)
        os.chdir(self.tmp)
        with mock.patch.object(Path, "home", return_value=self.tmp / "casa"):
            codigo, _, error = ejecutar("plan")
        self.assertEqual(codigo, 2)
        self.assertIn("filtro inicio", error)


class TestEncajeConRepos(Base):
    """E1 (D6): el plan cuenta lo que tus repos demuestran y lo dice; los demás comandos solo ven el CV."""

    CV = "\n".join(["Lucía Ramos", "Desarrolladora junior", "", "Proyectos", "- Turnos: API de reservas en Java con Spring Boot, 12 tests.",
                    "", "Habilidades", "Java, Spring Boot, Git", ""])
    OFERTA = "Buscamos junior con Java y Docker. Se valora Kubernetes."

    def preparar(self, con_dockerfile=True):
        repo = self.tmp / "turnos"
        repo_simple(repo)
        if con_dockerfile:
            w(repo, "Dockerfile", "FROM eclipse-temurin:21\nCMD [\"java\", \"-jar\", \"app.jar\"]\n")
        self.inicio(repo)
        self.poner_cv(self.CV)
        self.poner_oferta("oferta1.txt", self.OFERTA)
        codigo, _, error = ejecutar("plan", "--carpeta", str(self.carpeta), "--sin-red", "--sin-color", "--json", str(self.tmp / "plan.json"))
        self.assertEqual(codigo, 0, error)
        plan = json.loads((self.tmp / "plan.json").read_text(encoding="utf-8"))["extra"]["plan"]
        oferta = json.loads(next((self.carpeta / "historial").glob("*-oferta-oferta1.json")).read_text(encoding="utf-8"))
        return next(a for a in plan["areas"] if a["id"] == "encaje"), oferta

    def test_el_plan_puntua_el_encaje_del_cv_y_enseña_aparte_el_de_los_repos(self):
        # F4 (aprobado el 5-11-2026): el encaje del plan es el de `oferta --cv`; lo que añaden los repos se enseña, no puntúa.
        area, oferta = self.preparar()
        extra = oferta["extra"]
        self.assertGreater(extra["encaje_con_repos"], extra["encaje"])       # Docker lo demuestra el repo, no el CV
        self.assertIn(f"{round(extra['encaje'])} %", area["detalle"])
        self.assertIn(f"con tus repos: {round(extra['encaje_con_repos'])} %", area["detalle"])
        self.assertIn("nómbralas", area["detalle"])

    def test_el_encaje_del_plan_es_el_mismo_que_el_de_oferta_con_cv(self):
        _, oferta = self.preparar()
        codigo, _, error = ejecutar("oferta", str(self.carpeta / "ofertas" / "oferta1.txt"), "--cv", str(self.carpeta / "cv" / "Lucia-Ramos-CV.txt"),
                                    "--sin-color", "--sin-informe", "--json", str(self.tmp / "oferta.json"))
        self.assertEqual(codigo, 0, error)
        directo = json.loads((self.tmp / "oferta.json").read_text(encoding="utf-8"))["extra"]["encaje"]
        self.assertEqual(directo, oferta["extra"]["encaje"])

    def test_sin_diferencia_el_plan_no_añade_nada(self):
        area, oferta = self.preparar(con_dockerfile=False)
        self.assertEqual(oferta["extra"].get("encaje_con_repos", oferta["extra"]["encaje"]), oferta["extra"]["encaje"])
        self.assertNotIn("con tus repos", area["detalle"])

    def test_oferta_con_cv_dice_que_es_con_tu_cv(self):
        self.poner_cv(self.CV)
        self.poner_oferta("oferta1.txt", self.OFERTA)
        codigo, salida, error = ejecutar("cv", str(self.carpeta / "cv" / "Lucia-Ramos-CV.txt"), "--oferta", str(self.carpeta / "ofertas" / "oferta1.txt"),
                                         "--sin-color", "--sin-informe")
        self.assertEqual(codigo, 0, error)
        self.assertIn("Encaje con tu CV:", salida)


class TestPlan(Base):
    @classmethod
    def setUpClass(cls):
        cls.tmpc = Path(tempfile.mkdtemp())
        cls.carpeta_c = cls.tmpc / "mi-candidatura"
        for n in ("pistalibre", "turnos"):
            repo_simple(cls.tmpc / n)
        codigo, _, error = ejecutar("inicio", "--no-interactivo", "--carpeta", str(cls.carpeta_c), "--nombre", "Lucía Ramos",
                                    "--formacion", "fp", "--repo", str(cls.tmpc / "pistalibre"), "--repo", str(cls.tmpc / "turnos"),
                                    "--horas-semana", "6")
        assert codigo == 0, error
        (cls.carpeta_c / "cv" / "cv.txt").write_text(BUENO, encoding="utf-8")
        (cls.carpeta_c / "ofertas" / "oferta1.txt").write_text(OFERTA, encoding="utf-8")
        cls.codigo, cls.salida, cls.error = ejecutar("plan", "--carpeta", str(cls.carpeta_c), "--sin-red", "--sin-color",
                                                     "--json", str(cls.tmpc / "plan.json"))
        cls.datos = json.loads((cls.tmpc / "plan.json").read_text(encoding="utf-8"))
        cls.plan = cls.datos["extra"]["plan"]

    @classmethod
    def tearDownClass(cls):
        borrar_temporal(Path(cls.tmpc))

    def tarea(self, id):
        return next(t for t in self.plan["tareas"] if t["id"] == id)

    def test_genera_nota_global_semanas_y_siguiente_paso_y_archivos(self):
        self.assertEqual(self.codigo, 0, self.error)
        self.assertIn("NOTA GLOBAL", self.salida)
        self.assertIn("TU SIGUIENTE PASO", self.salida)
        self.assertEqual((self.datos["modulo"], self.datos["esquema"], self.datos["herramienta"]), ("plan", 2, "filtro-junior"))
        self.assertEqual(len(self.plan["semanas"]), datos.plan()["semanas_visibles"])
        self.assertTrue(self.plan["mas_adelante"])
        self.assertEqual(self.datos["prioridades"][0], self.plan["siguiente"])
        sig = self.tarea(self.plan["siguiente"])
        self.assertTrue(sig["por_que"] and sig["como"] and sig["detalle"])
        for archivo in ("plan.html", "plan.md"):
            self.assertTrue((self.carpeta_c / archivo).is_file())
        md = (self.carpeta_c / "plan.md").read_text(encoding="utf-8")
        self.assertIn("## Tu siguiente paso", md)
        self.assertIn("### Semana 1", md)
        self.assertIn("Por qué importa", md)

    def test_guarda_cada_informe_en_el_historial(self):
        nombres = sorted(p.name for p in (self.carpeta_c / "historial").glob("*.json"))
        sufijos = {re.sub(r"^\d{4}-\d{2}-\d{2}-\d{4}-", "", n) for n in nombres}
        self.assertEqual(sufijos, {"cv.json", "oferta-oferta1.json", "repo-pistalibre.json", "repo-turnos.json", "coherencia.json", "plan.json"})
        for p in (self.carpeta_c / "historial").glob("*.json"):
            d = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual((d["herramienta"], d["esquema"]), ("filtro-junior", 2))

    def test_sin_datos_de_github_y_la_nota_se_recalcula_sobre_el_resto(self):
        areas = {a["id"]: a for a in self.plan["areas"]}
        self.assertFalse(areas["github"]["con_datos"])
        self.assertEqual([f["area"] for f in self.plan["falta"]], ["github", "linkedin"])
        self.assertIn("filtro inicio", self.plan["falta"][0]["arreglo"])
        pesos = datos.plan()["pesos_areas"]
        con = [a for a in areas.values() if a["con_datos"]]
        esperado = round(sum(pesos[a["id"]] * a["nota"] for a in con) / sum(pesos[a["id"]] for a in con))
        self.assertEqual(self.datos["nota"], esperado)
        self.assertEqual(self.plan["areas_con_datos"], ["coherencia", "cv", "encaje", "proyectos"])

    def test_misma_tarea_en_dos_repos_aparece_una_vez_y_suma_el_impacto(self):
        ids = [t["id"] for t in self.plan["tareas"]]
        self.assertEqual(len(ids), len(set(ids)))
        t = self.tarea("repo.tests")
        self.assertEqual(sorted(t["objetivos"]), ["pistalibre", "turnos"])
        self.assertIn("pistalibre y turnos", t["titulo"])
        self.assertEqual(len(t["claves"]), 2)
        h = datos.plan()["horas_por_esfuerzo"]["largo"]
        self.assertEqual(t["horas"], 2 * h)
        # impacto de un solo repo: la mitad del total (el área es la media de dos repos iguales)
        solo = Informe("repo", "x", 0, 0, "E", "", "", [], [])
        self.assertEqual(solo.prioridades, [])
        un_repo = ejecucion.Ejecucion()
        informe_repo = self.informe_repo("pistalibre")
        un_repo.repos = [informe_repo]
        t1 = next(x for x in calculo._tareas(un_repo) if x["id"] == "repo.tests")
        # t1 se calcula con solo el área de proyectos (100 % del peso); en el plan comparte la nota con el CV, el encaje y la coherencia
        pesos = datos.plan()["pesos_areas"]
        suma = sum(pesos[a] for a in self.plan["areas_con_datos"])
        self.assertAlmostEqual(t["impacto"], t1["impacto"] * pesos["proyectos"] / suma, delta=0.02)

    def informe_repo(self, nombre):
        from filtro_junior.modulos.repo import auditar
        from filtro_junior.modulos.repo.repo import cargar
        repo = cargar(str(self.tmpc / nombre))
        return auditar(repo, str(self.tmpc / nombre))

    def test_ninguna_semana_supera_las_horas_salvo_una_tarea_sola(self):
        limite = self.plan["horas_semana"]
        por_id = {t["id"]: t for t in self.plan["tareas"]}
        self.assertTrue(any(t["horas"] > limite for t in self.plan["tareas"]), "el caso largo debe darse")
        for s in self.plan["semanas"]:
            largas = [i for i in s["tareas"] if por_id[i]["horas"] > limite]
            self.assertTrue(not largas or len(s["tareas"]) == 1, s)
        for s in self.plan["semanas"]:
            self.assertEqual(s["horas"], round(sum(por_id[i]["horas"] for i in s["tareas"]), 1))
            if len(s["tareas"]) > 1:
                self.assertLessEqual(s["horas"], limite, s)

    def test_orden_gravedad_y_notas_estimadas_crecen(self):
        graves = ["critica", "alta", "media", "baja"]
        orden = [(not t["critico"], graves.index(t["gravedad"])) for t in self.plan["tareas"]]
        self.assertEqual(orden, sorted(orden))
        notas = [self.datos["nota"]] + [s["nota_estimada"] for s in self.plan["semanas"]] + [self.plan["nota_final_estimada"]]
        self.assertEqual(notas, sorted(notas))
        self.assertGreater(notas[-1], notas[0])
        self.assertEqual(self.plan["tareas"][0]["gravedad"], "alta")

    def test_las_horas_por_esfuerzo_vienen_de_los_datos(self):
        self.assertEqual(datos.plan()["horas_por_esfuerzo"], {"rapido": 0.5, "medio": 3, "largo": 8})
        t = self.tarea("repo.readme-arrancar")
        self.assertEqual(t["horas"], 2 * 0.5)

    def test_la_nota_de_cada_area_coincide_con_la_del_informe(self):
        notas, _ = calculo._notas_de_areas(self._ejecucion(), set())
        areas = {a["id"]: a["nota"] for a in self.plan["areas"] if a["con_datos"]}
        self.assertEqual(notas, areas)

    def _ejecucion(self):
        return ejecucion.ejecutar(cand.leer(self.carpeta_c), sin_red=True)

    def test_el_encaje_es_la_media_del_porcentaje_de_requisitos(self):
        area = next(a for a in self.plan["areas"] if a["id"] == "encaje")
        self.assertIn("oferta1", area["detalle"])
        oferta = json.loads(next((self.carpeta_c / "historial").glob("*-oferta-oferta1.json")).read_text(encoding="utf-8"))
        self.assertEqual(oferta["modulo"], "oferta")
        self.assertEqual(area["nota"], round(oferta["extra"]["encaje"]))
        self.assertEqual(oferta["nota"], round(oferta["extra"]["encaje"]))

    def test_html_autocontenido_con_marca_y_un_solo_bloque_coral(self):
        html = (self.carpeta_c / "plan.html").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"<link\b[^>]*href=.(?!data:)", html), [])
        self.assertNotRegex(html, r'(href|src)=["\']https?://')
        self.assertNotIn("@import", html)
        self.assertEqual(html.count('class="siguiente"'), 1)
        self.assertEqual(html.count("Tu siguiente paso</h2>"), 1)
        self.assertIn("Semana 1", html)
        self.assertIn("nota global estimada", html)
        cuerpo = html.split("</style>")[1]
        self.assertNotIn("coral", cuerpo.replace("<b>dev</b>", ""))
        css = html.split("<style>")[1].split("</style>")[0]
        self.assertEqual(css.count("var(--tde-coral)"), 3)
        self.assertNotRegex(re.sub(r"<svg.*?</svg>", "", cuerpo, flags=re.S), r"#[0-9a-fA-F]{6}\b")
        self.assertEqual(cuerpo.count("take<b>dev</b>easy"), 1)

    def test_el_terminal_y_la_portada_tienen_el_orden_esperado(self):
        self.assertLess(self.salida.index("Tus áreas"), self.salida.index("TU SIGUIENTE PASO"))
        self.assertLess(self.salida.index("TU SIGUIENTE PASO"), self.salida.index("Plan semanal"))


class TestCasos(Base):
    def test_un_modulo_que_falla_no_detiene_el_plan(self):
        self.inicio(self.repos("bueno")[0])
        self.poner_cv()
        archivo = self.carpeta / "candidatura.json"
        crudo = json.loads(archivo.read_text(encoding="utf-8"))
        crudo["repos"].append(str(self.tmp / "no-existe"))
        crudo["github"] = "ana"
        archivo.write_text(json.dumps(crudo), encoding="utf-8")

        def falla(*a, **k):
            raise RuntimeError("sin conexión")

        informe = self.generar(sin_red=False, auditar_github=falla)
        plan = informe.extra["plan"]
        self.assertGreaterEqual(informe.nota, 0)
        self.assertEqual({a["id"]: a["con_datos"] for a in plan["areas"]}, {"cv": True, "proyectos": True, "github": False, "linkedin": False, "encaje": False, "coherencia": True})
        github = next(f for f in plan["falta"] if f["area"] == "github")
        self.assertIn("sin conexión", github["motivo"])
        self.assertTrue(github["arreglo"])
        self.assertTrue(any("no-existe" in a for a in informe.avisos))
        self.assertTrue(plan["tareas"])
        self.assertEqual({f["area"] for f in plan["falta"]}, {"github", "linkedin", "encaje"})

    def test_una_carpeta_vacia_no_recibe_nota(self):
        vacia = self.tmp / "vacia"
        vacia.mkdir()
        bueno = self.repos("bueno")[0]
        self.inicio(bueno, vacia)
        c = cand.leer(self.carpeta)
        ej = ejecucion.revisar_repo(c, str(vacia.resolve()))
        self.assertEqual(ej.repos, [])
        self.assertIn("no tiene archivos que analizar", ej.problemas[0].motivo)
        informe = self.generar()
        self.assertTrue(any("vacia" in a and "no tiene archivos" in a for a in informe.avisos))

    def test_cv_ilegible_deja_su_area_sin_datos(self):
        self.inicio(self.repos("bueno")[0])
        (self.carpeta / "cv" / "roto.docx").write_bytes(b"esto no es un zip")
        informe = self.generar()
        areas = {a["id"]: a for a in informe.extra["plan"]["areas"]}
        self.assertFalse(areas["cv"]["con_datos"])
        self.assertTrue(areas["cv"]["problemas"])
        self.assertTrue(areas["proyectos"]["con_datos"])
        self.assertEqual(informe.nota, areas["proyectos"]["nota"])

    def test_sin_ningun_dato_el_plan_dice_que_falta_y_no_falla(self):
        self.inicio()
        codigo, salida, error = ejecutar("plan", "--carpeta", str(self.carpeta), "--sin-red", "--sin-color")
        self.assertEqual(codigo, 0, error)
        self.assertIn("sin datos", salida)
        for linea in salida.splitlines():
            if linea.rstrip().endswith("sin datos"):
                self.assertRegex(linea, r"\w +sin datos$", f"el nombre del área no puede pegarse a «sin datos»: {linea!r}")
        d = json.loads(ejecutar("plan", "--carpeta", str(self.carpeta), "--sin-red", "--json", "-")[1])
        self.assertEqual(d["nota"], -1)
        self.assertEqual(len(d["extra"]["plan"]["falta"]), 6)
        self.assertTrue((self.carpeta / "plan.html").is_file())

    def test_un_secreto_limita_la_nota_a_49_y_su_tarea_va_la_primera(self):
        malo = self.tmp / "malo"
        malo.mkdir()
        bad_repo(malo)
        bueno = self.tmp / "bueno"
        bueno.mkdir()
        good_repo(bueno)
        self.inicio(malo, bueno)
        self.poner_cv()
        informe = self.generar()
        plan = informe.extra["plan"]
        self.assertLessEqual(informe.nota, 49)
        self.assertTrue(plan["tope"])
        self.assertTrue(plan["tareas"][0]["critico"])
        self.assertEqual(plan["siguiente"], plan["tareas"][0]["id"])
        self.assertRegex(plan["tareas"][0]["id"], r"repo\.(env-versionado|secretos|historial-secretos)")
        self.assertGreater(informe.nota_sin_tope, informe.nota)
        html = informe_html.renderizar(informe)
        self.assertIn("Problema de seguridad grave", html)
        # al arreglar los críticos, la estimación sale del tope
        criticas = {c["clave"] for t in plan["tareas"] if t["critico"] for c in t["claves"]}
        ejec = ejecucion.ejecutar(cand.leer(self.carpeta), sin_red=True)
        self.assertGreater(calculo.estimar(ejec, criticas), informe.nota)
        self.assertLessEqual(calculo.estimar(ejec, set()), 49)

    def test_g7_el_tope_se_explica_con_la_nota_que_tendrias(self):
        malo = self.tmp / "malo"
        malo.mkdir()
        bad_repo(malo)
        bueno = self.tmp / "bueno"
        bueno.mkdir()
        good_repo(bueno)
        self.inicio(malo, bueno)
        self.poner_cv()
        informe = self.generar()
        self.assertEqual(informe.extra["plan"]["nota_sin_tope"], informe.nota_sin_tope)
        texto = terminal.renderizar(informe, terminal.Color(False))
        self.assertIn(f"sin ella sería {informe.nota_sin_tope}", texto)

    def test_el_tope_dice_que_repo_y_que_comprobacion_lo_provocan(self):
        malo = self.tmp / "malo"
        malo.mkdir()
        bad_repo(malo)
        bueno = self.tmp / "bueno"
        bueno.mkdir()
        good_repo(bueno)
        self.inicio(malo, bueno)
        informe = self.generar()
        self.assertEqual([t["repo"] for t in informe.extra["plan"]["tope_por"]], ["malo"])
        self.assertIn("Claves y contraseñas fuera del código", informe.extra["plan"]["tope_por"][0]["que"])
        for salida in (terminal.renderizar(informe, terminal.Color(False)), informe_html.renderizar(informe), informe_md.renderizar(informe)):
            self.assertIn("Lo provoca: malo (", salida)
            self.assertNotIn("Lo provoca: bueno", salida)

    def test_g7_quitar_una_oferta_no_resuelve_sus_tareas(self):
        anterior = {"nota": 49, "fecha": "2026-11-01", "extra": {"plan": {"areas_con_datos": ["cv", "encaje"], "tareas": [
            {"claves": [{"clave": "cv.fecha@cv", "area": "cv", "etiqueta": "Fecha del CV"},
                        {"clave": "oferta.fastapi@oferta-paula", "area": "encaje", "etiqueta": "FastAPI"}]}]}}}
        p = calculo.progreso(anterior, 49, [], {"cv", "encaje"}, {"oferta-otra"})
        self.assertEqual(["Fecha del CV"], p["resueltas"])      # la de la oferta que ya no está no cuenta
        p = calculo.progreso(anterior, 49, [], {"cv", "encaje"}, {"oferta-paula"})
        self.assertEqual(["Fecha del CV", "FastAPI"], p["resueltas"])

    def test_h1_quitar_un_repo_no_resuelve_sus_tareas(self):
        anterior = {"nota": 49, "fecha": "2026-11-01", "extra": {"plan": {"areas_con_datos": ["cv", "proyectos"], "tareas": [
            {"claves": [{"clave": "cv.fecha@cv", "area": "cv", "etiqueta": "Fecha del CV"},
                        {"clave": "repo.secretos@malo", "area": "proyectos", "etiqueta": "Secretos"}]}]}}}
        p = calculo.progreso(anterior, 49, [], {"cv", "proyectos"}, set(), {"bueno"})
        self.assertEqual(["Fecha del CV"], p["resueltas"])
        p = calculo.progreso(anterior, 49, [], {"cv", "proyectos"}, set(), {"malo"})
        self.assertEqual(["Fecha del CV", "Secretos"], p["resueltas"])

    def test_g7_el_siguiente_paso_no_es_de_una_oferta_topada_por_la_experiencia(self):
        tareas = [{"id": "oferta.rest", "solo_topada": True}, {"id": "repo.linter", "solo_topada": False}]
        self.assertEqual("repo.linter", calculo.siguiente(tareas))
        self.assertEqual("oferta.rest", calculo.siguiente(tareas[:1]))      # si no hay otra, esa
        self.assertIsNone(calculo.siguiente([]))

    def test_g7_una_tarea_mas_larga_que_tu_semana_dice_cuantas_semanas_necesita(self):
        ej = mock.Mock()
        tareas = [{"id": "a", "horas": 16.0, "claves": []}, {"id": "b", "horas": 1.0, "claves": []}]
        with mock.patch.object(calculo, "estimar", return_value=50):
            semanas, _ = calculo._semanas(ej, tareas, 6.0)
        self.assertEqual(3, tareas[0]["semanas_necesarias"])
        self.assertEqual(1, tareas[1]["semanas_necesarias"])
        self.assertEqual(["a"], semanas[0]["tareas"])

    def test_solo_cuentan_los_tres_mejores_repos(self):
        rutas = self.repos("a", "b", "c", "d")
        w(rutas[0], "LICENSE", "MIT\n")
        self.inicio(*rutas)
        informe = self.generar()
        area = next(a for a in informe.extra["plan"]["areas"] if a["id"] == "proyectos")
        self.assertEqual(len(area["detalle"].split(",")), 3)
        self.assertTrue(any("mejores repositorios" in a for a in informe.avisos))

    def test_github_cuenta_con_el_peso_de_su_area(self):
        self.inicio()
        self.poner_cv()

        def perfil(usuario, **kw):
            hs = [construir("github.bio", "github", Resultado(0.0, "Sin bio.")), construir("github.readme", "github", Resultado(1.0, "Hay README.")),
                  construir("github.fijados", "github", Resultado(0.5, "Solo 2 fijados."))]
            total = sum(h.peso for h in hs)
            nota = round(100 * sum(h.puntos for h in hs) / total)
            return Informe("github", usuario, nota, nota, "C", "", "", [], hs, extra={"nota_perfil": nota, "repos": []})

        archivo = self.carpeta / "candidatura.json"
        crudo = json.loads(archivo.read_text(encoding="utf-8"))
        crudo["github"] = "ana"
        archivo.write_text(json.dumps(crudo), encoding="utf-8")
        with mock.patch("shutil.which", return_value="/usr/bin/git"):
            informe = self.generar(sin_red=False, auditar_github=perfil)
        plan = informe.extra["plan"]
        areas = {a["id"]: a for a in plan["areas"]}
        self.assertTrue(areas["github"]["con_datos"])
        ids = {t["id"] for t in plan["tareas"]}
        self.assertIn("github.bio", ids)
        self.assertTrue(any(f.name.endswith("github-ana.json") for f in (self.carpeta / "historial").iterdir()))

    def test_h7_el_ejemplo_de_la_bio_usa_tu_stack_y_tu_ciudad(self):
        self.inicio()
        self.poner_cv()

        def perfil(usuario, **kw):
            hs = [construir("github.bio", "github", Resultado(0.0, "Sin bio."))]
            return Informe("github", usuario, 0, 0, "D", "", "", [], hs, extra={"nota_perfil": 0, "repos": []})

        archivo = self.carpeta / "candidatura.json"
        crudo = json.loads(archivo.read_text(encoding="utf-8"))
        crudo["github"] = "ana"
        archivo.write_text(json.dumps(crudo), encoding="utf-8")
        with mock.patch("shutil.which", return_value="/usr/bin/git"):
            plan = self.generar(sin_red=False, auditar_github=perfil).extra["plan"]
        tarea = next(t for t in plan["tareas"] if t["id"] == "github.bio")
        self.assertEqual("Desarrollo junior · Java y Spring Boot · Valencia", tarea["ejemplo"])

    def test_progreso_tras_arreglar_algo(self):
        repo = self.repos("pista")[0]
        self.inicio(repo)
        self.poner_cv()
        primero = self.generar()
        self.assertIsNone(primero.extra["plan"]["progreso"])
        w(repo, "LICENSE", "MIT License\n")
        w(repo, "README.md", "# Pista\n\nAplicación de reservas de pistas para clubes pequeños que hoy lo hacen en papel y quieren evitar solapamientos.\n")
        segundo = self.generar()
        p = segundo.extra["plan"]["progreso"]
        self.assertEqual(p["nota_anterior"], primero.nota)
        self.assertEqual(p["nota_actual"], segundo.nota)
        self.assertGreater(segundo.nota, primero.nota)
        self.assertTrue(any("licencia" in x.lower() for x in p["resueltas"]), p)
        self.assertEqual(p["nuevas"], [])
        md = (self.carpeta / "plan.md").read_text(encoding="utf-8")
        self.assertIn("## Tu progreso", md)
        self.assertIn(str(primero.nota), md)
        html = (self.carpeta / "plan.html").read_text(encoding="utf-8")
        self.assertIn("Tareas resueltas", html)
        # dos planes en el mismo minuto no se pisan y --historial los lista por orden
        self.assertEqual(len(list((self.carpeta / "historial").glob("*-plan*.json"))), 2)
        codigo, salida, _ = ejecutar("plan", "--carpeta", str(self.carpeta), "--historial", "--sin-color")
        self.assertEqual(codigo, 0)
        filas = [ln for ln in salida.splitlines() if re.match(r"\s+\d{4}-\d{2}-\d{2} ", ln)]
        self.assertEqual(len(filas), 2)
        self.assertIn(str(primero.nota), filas[0])
        self.assertIn(str(segundo.nota), filas[1])

    def test_un_area_nueva_no_se_cuenta_como_tareas_nuevas(self):
        self.inicio(self.repos("pista")[0])
        self.generar()
        self.poner_cv()
        p = self.generar().extra["plan"]["progreso"]
        self.assertEqual(p["nuevas"], [])
        self.assertEqual(p["areas_nuevas"], ["coherencia", "cv"])

    def test_plan_con_url_y_sin_red_la_omite_y_lo_dice(self):
        self.inicio("https://github.com/ana/turnos", self.repos("local")[0])
        informe = self.generar(sin_red=True)
        plan = informe.extra["plan"]
        area = next(a for a in plan["areas"] if a["id"] == "proyectos")
        self.assertTrue(area["con_datos"])
        self.assertTrue(any("--sin-red" in p["motivo"] for p in area["problemas"]))
        self.assertTrue(any("--sin-red" in a for a in informe.avisos))


class TestComandos(unittest.TestCase):
    def test_portada_y_ayuda_empiezan_por_inicio_y_plan(self):
        _, portada, _ = ejecutar()
        for comando in ("repo", "cv", "github", "empresas"):
            self.assertLess(portada.index("filtro inicio"), portada.index(f"filtro {comando}"))
            self.assertLess(portada.index("filtro plan"), portada.index(f"filtro {comando}"))
        _, ayuda, _ = ejecutar("--help")
        filas = [ln.split()[0] for ln in ayuda.split("comandos:")[1].split("opciones:")[0].splitlines() if ln.strip()]
        self.assertEqual(filas[:2], ["inicio", "plan"])

    def test_ayuda_de_inicio_y_plan(self):
        for comando, opcion in (("inicio", "--no-interactivo"), ("plan", "--sin-red"), ("plan", "--historial")):
            with redirect_stdout(io.StringIO()) as salida, self.assertRaises(SystemExit) as cm:
                cli.main([comando, "--help"])
            self.assertEqual(cm.exception.code, 0)
            self.assertIn(opcion, salida.getvalue())
            self.assertIn("ejemplos:", salida.getvalue())

    def test_version_en_pyproject_y_paquete(self):
        from filtro_junior import __version__
        raiz = Path(__file__).resolve().parents[1]
        self.assertIn(f'version = "{__version__}"', (raiz / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(__version__, "0.8.0")


class TestPlanConOfertas(Base):
    """Criterio 7: nuevos pesos y tecnologías que faltan agrupadas entre ofertas."""

    def test_pesos_de_las_areas(self):
        self.assertEqual(datos.plan()["pesos_areas"], {"cv": 25, "proyectos": 30, "github": 10, "linkedin": 10, "encaje": 15, "coherencia": 10})

    def test_la_tecnologia_que_piden_varias_ofertas_es_una_sola_tarea_con_impacto_sumado(self):
        self.inicio(*self.repos("a"))
        self.poner_cv()
        self.poner_oferta("o1.txt", "Requisitos: Java, Docker y Kafka.")
        self.poner_oferta("o2.txt", "Imprescindible: Python y Docker.")
        self.poner_oferta("o3.txt", "Requisitos: Java y Angular.")
        tareas = {t["id"]: t for t in self.generar().extra["plan"]["tareas"]}
        docker, kafka = tareas["oferta.docker"], tareas["oferta.kafka"]
        self.assertIn("lo piden 2 de tus 3 ofertas", docker["titulo"])
        self.assertEqual(sorted(docker["objetivos"]), ["o1", "o2"])
        self.assertIn("lo pide 1 de tus 3 ofertas", kafka["titulo"])
        self.assertGreater(docker["impacto"], kafka["impacto"])
        self.assertEqual(len([i for i in tareas if i.startswith("oferta.docker")]), 1)


if __name__ == "__main__":
    unittest.main()
