"""Fase 5 · el plan con LinkedIn, el mapa de demanda y «Esta semana en tus candidaturas»."""
import csv
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import escribir_export_linkedin, w
from test_cv import BUENO
from test_demanda import ofertas_del_corpus

from filtro_junior import cli
from filtro_junior import plan as modulo_plan
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import markdown as informe_md
from filtro_junior.informes import terminal
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo import datos
from filtro_junior.plan import calculo, ejecucion
from filtro_junior.plan import candidatura as cand

AHORA = datetime(2026, 10, 26, 10, 30)
HOY = AHORA.date()


def hace(dias):
    return (HOY - timedelta(days=dias)).isoformat()


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))
        self.carpeta = self.tmp / "mi-candidatura"
        repo = self.tmp / "pistalibre"
        repo.mkdir()
        w(repo, "README.md", "# proyecto\n")
        w(repo, "package.json", '{"name":"x"}')
        codigo, _, error = ejecutar("inicio", "--no-interactivo", "--carpeta", str(self.carpeta), "--nombre", "Ana Pérez", "--formacion", "fp", "--stack", "Java,Spring Boot",
                                    "--ciudad", "Valencia", "--horas-semana", "10", "--repo", str(repo))
        self.assertEqual(codigo, 0, error)
        (self.carpeta / "cv" / "cv.txt").write_text(BUENO, encoding="utf-8")

    def candidaturas(self, filas):
        columnas = datos.columnas_tracker()
        with (self.carpeta / "candidaturas.csv").open("w", encoding="utf-8-sig", newline="") as f:
            escritor = csv.writer(f)
            escritor.writerow(columnas)
            for fila in filas:
                escritor.writerow([fila.get(c, "") for c in columnas])

    def ofertas(self, n):
        for stem, texto in ofertas_del_corpus(n):
            (self.carpeta / "ofertas" / f"{stem}.txt").write_text(texto, encoding="utf-8")

    def generar(self, **kw):
        return modulo_plan.generar(cand.leer(self.carpeta), sin_red=True, ahora=AHORA, **kw)[0]


class TestPesosYArea(Base):
    def test_pesos_de_la_nota_global_de_la_fase_5(self):
        pesos = datos.plan()["pesos_areas"]
        self.assertEqual(pesos, {"cv": 25, "proyectos": 30, "github": 10, "linkedin": 10, "encaje": 15, "coherencia": 10})
        self.assertEqual(sum(pesos.values()), 100)
        self.assertEqual(datos.plan()["nombres_areas"]["linkedin"], "LinkedIn")
        self.assertEqual(list(calculo.AREAS), ["cv", "proyectos", "github", "linkedin", "encaje", "coherencia"])

    def test_el_plan_ejecuta_linkedin_si_hay_csv_y_usa_los_pesos_nuevos(self):
        escribir_export_linkedin(self.carpeta / "linkedin")
        informe = self.generar()
        plan = informe.extra["plan"]
        areas = {a["id"]: a for a in plan["areas"]}
        self.assertTrue(areas["linkedin"]["con_datos"])
        self.assertEqual(areas["linkedin"]["peso"], 10)
        self.assertIn("linkedin", plan["areas_con_datos"])
        self.assertIn("comprobaciones de tu perfil", areas["linkedin"]["detalle"])
        con = [a for a in areas.values() if a["con_datos"]]
        pesos = datos.plan()["pesos_areas"]
        esperado = round(sum(pesos[a["id"]] * a["nota"] for a in con) / sum(pesos[a["id"]] for a in con))
        self.assertEqual(informe.nota, min(esperado, 49) if plan["tope"] else esperado)
        self.assertNotIn("linkedin", {f["area"] for f in plan["falta"]})

    def test_las_tareas_de_linkedin_entran_con_su_gravedad_y_su_esfuerzo(self):
        escribir_export_linkedin(self.carpeta / "linkedin", sustituye={"Profile.csv": "First Name,Headline,Summary\nAna,Apasionada,Hola\n"})
        plan = self.generar().extra["plan"]
        tareas = {t["id"]: t for t in plan["tareas"] if t["id"].startswith("linkedin.")}
        self.assertIn("linkedin.titular", tareas)
        self.assertIn("linkedin.acerca-de", tareas)
        comprobaciones = datos.comprobaciones()
        for id_, t in tareas.items():
            self.assertEqual(t["areas"], ["linkedin"])
            self.assertEqual(t["gravedad"], comprobaciones[id_]["gravedad"])
            self.assertEqual(t["esfuerzo"], comprobaciones[id_]["esfuerzo"])
            self.assertGreater(t["impacto"], 0)
            self.assertTrue(t["ejemplo"])
        self.assertEqual(tareas["linkedin.titular"]["gravedad"], "alta")
        # el impacto es el de los puntos perdidos × peso del área, sobre el total de áreas con datos
        suma = sum(a["peso"] for a in plan["areas"] if a["con_datos"])
        self.assertAlmostEqual(tareas["linkedin.titular"]["impacto"], 100 * (20 * 0.75) / 100 * 10 / suma, delta=0.6)

    def test_un_area_sin_datos_no_cuenta_y_el_plan_dice_que_falta(self):
        plan = self.generar().extra["plan"]
        areas = {a["id"]: a for a in plan["areas"]}
        self.assertFalse(areas["linkedin"]["con_datos"])
        falta = next(f for f in plan["falta"] if f["area"] == "linkedin")
        self.assertIn("export de tu LinkedIn", falta["motivo"])
        self.assertIn("Obtener una copia de tus datos", falta["arreglo"])
        self.assertNotIn("linkedin", plan["areas_con_datos"])
        # sin LinkedIn la nota se recalcula sobre el resto
        con = [a for a in plan["areas"] if a["con_datos"]]
        pesos = datos.plan()["pesos_areas"]
        self.assertEqual(self.generar().nota, round(sum(pesos[a["id"]] * a["nota"] for a in con) / sum(pesos[a["id"]] for a in con)))

    def test_un_export_que_no_se_puede_leer_no_detiene_el_plan(self):
        (self.carpeta / "linkedin").mkdir()
        (self.carpeta / "linkedin" / "Profile.csv").write_bytes(b"\xff\xfe\x00")   # basura: no hay cabecera
        informe = self.generar()
        self.assertGreaterEqual(informe.nota, 0)
        self.assertTrue(any(f["area"] == "linkedin" for f in informe.extra["plan"]["falta"]))

    def test_el_historial_guarda_linkedin_y_el_mapa_de_demanda(self):
        escribir_export_linkedin(self.carpeta / "linkedin")
        self.ofertas(5)
        self.generar()
        nombres = [p.name for p in (self.carpeta / "historial").glob("*.json")]
        for modulo in ("linkedin", "demanda", "cv", "plan"):
            self.assertTrue(any(n.endswith(f"-{modulo}.json") or f"-{modulo}-" in n for n in nombres), (modulo, nombres))
        d = json.loads(next((self.carpeta / "historial").glob("*-linkedin.json")).read_text(encoding="utf-8"))
        self.assertEqual((d["herramienta"], d["esquema"], d["modulo"]), ("filtro-junior", 2, "linkedin"))
        self.assertNotIn("Taller Norte", json.dumps(d))   # el contenido del perfil no va al historial

    def test_arreglar_todo_sube_el_area_de_linkedin_a_cien_en_la_estimacion(self):
        escribir_export_linkedin(self.carpeta / "linkedin", sustituye={"Profile.csv": "First Name,Headline\nAna,Apasionada\n"})
        c = cand.leer(self.carpeta)
        ej = ejecucion.ejecutar(c, sin_red=True, hoy=HOY)
        claves = {cl["clave"] for t in modulo_plan_tareas(ej) for cl in t["claves"] if cl["area"] == "linkedin"}
        antes = calculo._notas_de_areas(ej, set())[0]["linkedin"]
        despues = calculo._notas_de_areas(ej, claves)[0]["linkedin"]
        self.assertLess(antes, 100)
        self.assertEqual(despues, 100)


def modulo_plan_tareas(ej):
    return calculo._tareas(ej)


class TestMapaDeDemandaEnElPlan(Base):
    def test_con_cinco_ofertas_o_mas_el_plan_incluye_la_demanda_y_con_menos_no(self):
        self.ofertas(4)
        plan = self.generar().extra["plan"]
        self.assertIsNone(plan["demanda"])
        self.assertFalse(any(p.name.endswith("-demanda.json") for p in (self.carpeta / "historial").glob("*.json")))
        self.ofertas(6)
        plan = self.generar().extra["plan"]
        self.assertEqual(plan["demanda"]["ofertas"], 6)
        self.assertEqual(len(plan["demanda"]["primero"]), 5)
        self.assertTrue(all("lo piden" in x["accion"] or "lo pide" in x["accion"] for x in plan["demanda"]["primero"]))
        tareas = {t["id"]: t for t in plan["tareas"] if t["id"].startswith("oferta.")}
        for x in plan["demanda"]["primero"]:
            self.assertIn(x["accion"].split(": ")[-1], tareas["oferta." + re.sub(r"[^a-z0-9]+", "-", x["tecnologia"].lower()).strip("-")]["titulo"])


class TestEstaSemanaEnElPlan(Base):
    FILAS = [
        {"fecha": hace(30), "empresa": "Acme", "estado": "enviada", "actualizado": hace(9), "puesto": "Dev", "contacto": "Marta"},
        {"fecha": hace(30), "empresa": "Beta", "estado": "entrevista", "actualizado": hace(1)},
        {"fecha": hace(9), "empresa": "Gama", "estado": "prueba", "actualizado": hace(6)},
        {"fecha": hace(3), "empresa": "Delta", "estado": "por-enviar"},
        {"fecha": hace(30), "empresa": "Epsilon", "estado": "rechazada", "actualizado": hace(40)},
    ]

    def test_el_plan_trae_las_acciones_del_seguimiento_y_las_cuenta_en_la_cabecera(self):
        self.candidaturas(self.FILAS)
        informe = self.generar()
        c = informe.extra["plan"]["candidaturas"]
        self.assertEqual(c["total"], 5)
        self.assertEqual(sorted(a["empresa"] for a in c["esta_semana"]), ["Acme", "Beta", "Delta", "Gama"])
        self.assertEqual(c["mensajes_por_enviar"], 4)
        self.assertEqual(c["vencida"]["empresa"], "Acme")   # la que más lleva esperando
        html = informe_html.renderizar(informe)
        self.assertIn("4 mensajes que enviar", html)
        self.assertIn("Esta semana en tus candidaturas", html)
        for accion in ("Haz un seguimiento · Acme", "Agradece la entrevista · Beta", "Pregunta por la prueba · Gama", "Envíala o descártala · Delta"):
            self.assertIn(accion, html)
        self.assertNotIn("Epsilon", html)

    def test_va_antes_de_las_semanas_y_lo_vencido_justo_debajo_del_siguiente_paso_sin_coral(self):
        self.candidaturas(self.FILAS)
        html = informe_html.renderizar(self.generar())
        orden = [html.index(t) for t in ("Tu siguiente paso", "Además, no lo dejes pasar", "Esta semana en tus candidaturas", "Plan semanal")]
        self.assertEqual(orden, sorted(orden))
        siguiente = html[html.index('<section class="siguiente"'):html.index("</section>")]
        self.assertNotIn("no lo dejes pasar", siguiente)
        self.assertEqual(html.count('class="siguiente"'), 1)
        self.assertIn('<div class="panel"><b>Además, no lo dejes pasar:</b> Haz un seguimiento · Acme', html)
        # el coral sigue siendo solo del wordmark y de «Tu siguiente paso»
        css = html[html.index("<style>"):html.index("</style>")]
        for regla in re.findall(r"[^{}]*\{[^{}]*var\(--tde-coral\)[^{}]*\}", css):
            self.assertRegex(regla, r"\.wm b|\.siguiente")
        self.assertNotRegex(html.split("Esta semana en tus candidaturas")[1].split("Plan semanal")[0], r"coral")

    def test_no_suman_horas_ni_nota(self):
        sin = self.generar()
        self.candidaturas(self.FILAS)
        con = self.generar()
        self.assertEqual(con.nota, sin.nota)
        self.assertEqual([(t["id"], t["horas"], t["impacto"]) for t in con.extra["plan"]["tareas"]], [(t["id"], t["horas"], t["impacto"]) for t in sin.extra["plan"]["tareas"]])
        self.assertEqual([s["horas"] for s in con.extra["plan"]["semanas"]], [s["horas"] for s in sin.extra["plan"]["semanas"]])

    def test_sin_acciones_dice_que_no_toca_nada(self):
        self.candidaturas([{"fecha": hace(1), "empresa": "Acme", "estado": "enviada", "actualizado": hace(1)}])
        informe = self.generar()
        self.assertEqual(informe.extra["plan"]["candidaturas"]["esta_semana"], [])
        self.assertIsNone(informe.extra["plan"]["candidaturas"]["vencida"])
        self.assertIn("Esta semana no te toca nada en tu única candidatura", informe_html.renderizar(informe))
        self.assertNotIn("no lo dejes pasar", informe_html.renderizar(informe))

    def test_sin_seguimiento_no_hay_seccion(self):
        informe = self.generar()
        self.assertIsNone(informe.extra["plan"]["candidaturas"])
        self.assertNotIn("Esta semana en tus candidaturas", informe_html.renderizar(informe))
        self.assertNotIn("mensajes que enviar", informe_html.renderizar(informe))

    def test_terminal_markdown_y_json(self):
        self.candidaturas(self.FILAS)
        informe = self.generar()
        salida = terminal.renderizar(informe, terminal.Color(False))
        self.assertIn("Esta semana en tus candidaturas", salida)
        self.assertIn("Además, no lo dejes pasar", salida)
        self.assertIn("4 mensajes que enviar", salida)
        md = informe_md.renderizar(informe)
        self.assertIn("## Esta semana en tus candidaturas", md)
        self.assertIn("> **Además, no lo dejes pasar:**", md)
        codigo, salida_json, _ = ejecutar("plan", "--carpeta", str(self.carpeta), "--sin-red", "--json", "-")
        self.assertEqual(codigo, 0)
        d = json.loads(salida_json)
        self.assertEqual(d["extra"]["plan"]["candidaturas"]["total"], 5)

    def test_la_siguiente_tarea_sigue_siendo_la_de_mas_impacto_y_las_candidaturas_no_la_cambian(self):
        sin = self.generar().extra["plan"]["siguiente"]
        self.candidaturas(self.FILAS)
        self.assertEqual(self.generar().extra["plan"]["siguiente"], sin)

    def test_una_tabla_ilegible_no_detiene_el_plan(self):
        (self.carpeta / "candidaturas.csv").write_text("nombre,estado\nAcme,enviada\n", encoding="utf-8")
        informe = self.generar()
        self.assertGreaterEqual(informe.nota, 0)
        self.assertTrue(any("No he podido leer tus candidaturas" in a for a in informe.avisos))
        self.assertIsNone(informe.extra["plan"]["candidaturas"])


if __name__ == "__main__":
    unittest.main()
