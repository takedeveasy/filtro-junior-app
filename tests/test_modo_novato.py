"""Punto 7 del plan de mejoras · modo «Estoy empezando»: glosario, entrevista corta y tono motivador (lo que ya está bien y metas pequeñas)."""
import re
import sys
import tempfile
import unittest
from html import unescape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_cv import BUENO
from test_entrevista import Base as BaseEntrevista
from test_panel import Base as BasePanel

from filtro_junior import cli
from filtro_junior.informes import html as informe_html
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos import entrevista as modulo_entrevista
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.repo.repo import cargar
from filtro_junior.nucleo import datos, glosario
from filtro_junior.plan import calculo, ejecucion, inicio
from filtro_junior.plan import candidatura as cand


class GlosarioDatosTest(unittest.TestCase):
    def test_cada_termino_tiene_nombre_patron_valido_y_definicion_corta(self):
        terminos = glosario.terminos()
        self.assertGreaterEqual(len(terminos), 25)
        self.assertEqual(len({t["nombre"] for t in terminos}), len(terminos))
        for t in terminos:
            re.compile(t["patron"])
            self.assertRegex(t["definicion"], r"[.)]$", t["nombre"])
            self.assertLessEqual(len(t["definicion"]), 230, t["nombre"])

    def test_los_patrones_valen_igual_en_python_y_en_javascript(self):
        # el navegador usa los mismos patrones: sin banderas en línea ni construcciones que JS no entiende
        for t in glosario.terminos():
            self.assertNotRegex(t["patron"], r"\(\?[^:]", t["nombre"])
            self.assertTrue(set(t.get("flags", "")) <= {"i"}, t["nombre"])

    def test_los_terminos_clave_estan(self):
        nombres = {t["nombre"] for t in glosario.terminos()}
        for esperado in ("CI/CD", "lockfile", "linter", "endpoint", "README", "demo", "commit", "ATS"):
            self.assertIn(esperado, nombres)

    def test_el_panel_recibe_lo_que_necesita(self):
        for t in glosario.para_panel():
            self.assertEqual(set(t), {"nombre", "patron", "flags", "definicion"})


class AnotarHtmlTest(unittest.TestCase):
    def anotar(self, cuerpo):
        return glosario.anotar_html(f"<!doctype html><html><head><title>x</title></head><body>{cuerpo}</body></html>")

    def test_explica_la_primera_vez_y_solo_esa(self):
        html = self.anotar("<p>Falta el README y el CI. Otro README y otro CI.</p>")
        self.assertEqual(html.count('<abbr class="termino"'), 2)
        self.assertEqual(len(re.findall(r">README</abbr>", html)), 1)
        self.assertRegex(html, r'title="[^"]*presenta[^"]*">README</abbr>')

    def test_no_toca_titulos_enlaces_codigo_botones_ni_scripts(self):
        html = self.anotar('<h2>README</h2><a href="#x">README</a><code>README</code><button>README</button><script>var README=1</script>'
                           '<pre>README</pre><div class="ejemplo">README</div><div class="cabecera">README</div>')
        self.assertNotIn("<abbr", html)

    def test_el_termino_mas_largo_gana(self):
        html = self.anotar("<p>Usa CI/CD en el proyecto.</p>")
        self.assertIn(">CI/CD</abbr>", html)
        self.assertNotIn(">CI</abbr>", html)

    def test_distingue_mayusculas_en_las_siglas_pero_no_en_las_palabras(self):
        self.assertNotIn("<abbr", self.anotar("<p>Hay que ci tarse con él.</p>"))
        self.assertIn(">Demo</abbr>", self.anotar("<p>Demo online.</p>"))

    def test_conserva_entidades_comillas_y_estructura(self):
        original = '<p class="x">Tests &amp; README &lt;ok&gt; &quot;hola&quot;</p>'
        html = self.anotar(original)
        self.assertIn('<p class="x">', html)
        self.assertIn("&amp;", html)
        self.assertIn("&lt;ok&gt;", html)
        self.assertIn("<!doctype html>", html)

    def test_sin_terminos_devuelve_el_mismo_html(self):
        original = "<html><head></head><body><p>Nada que explicar aquí.</p></body></html>"
        self.assertEqual(glosario.anotar_html(original), original)

    def test_el_estilo_va_en_la_cabecera_y_la_definicion_se_escapa(self):
        html = self.anotar("<p>Un endpoint.</p>")
        self.assertIn("abbr.termino{", html.split("</head>")[0])
        self.assertNotRegex(html, r'title="[^"]*"[^>]*"[^>]*>endpoint')      # ninguna comilla sin escapar rompe el atributo

    def test_un_informe_real_se_anota_y_sigue_siendo_html_valido(self):
        informe = modulo_cv.analizar(Documento(BUENO, None, "txt"), "cv.txt")
        original = informe_html.renderizar(informe, top=5)
        anotado = glosario.anotar_html(original)
        self.assertGreaterEqual(anotado.count("<abbr"), 1)
        self.assertEqual(anotado.count("<h2"), original.count("<h2"))
        self.assertEqual(anotado.count("<section"), original.count("<section"))
        sin_notas = re.sub(r"<abbr[^>]*>|</abbr>|<style>abbr\.termino.*?</style>", "", anotado)
        self.assertEqual(unescape(sin_notas), unescape(original))        # el texto es el mismo (solo cambia cómo se escriben las comillas)


class CandidaturaNovatoTest(unittest.TestCase):
    def test_por_defecto_no_ensucia_el_archivo(self):
        c = cand.Candidatura(nombre="Ana")
        self.assertFalse(c.novato)
        self.assertNotIn("novato", c.a_dict())

    def test_se_guarda_y_se_lee(self):
        with tempfile.TemporaryDirectory() as d:
            c = cand.Candidatura(nombre="Ana", novato=True, carpeta=Path(d))
            cand.guardar(c)
            self.assertTrue(cand.leer(Path(d)).novato)

    def test_validar_novato(self):
        for valor in (True, "true", "sí", "si", "1", "on"):
            self.assertIs(cand.validar_novato(valor), True, valor)
        for valor in (False, "false", "no", "0", "", None):
            self.assertIs(cand.validar_novato(valor), False, valor)
        with self.assertRaises(cand.ErrorCandidatura):
            cand.validar_novato("quizás")

    def test_se_cambia_con_las_opciones_de_inicio(self):
        actual = cand.Candidatura(nombre="Ana")
        self.assertTrue(inicio.desde_opciones(actual, {"novato": True}).novato)
        self.assertFalse(inicio.desde_opciones(cand.Candidatura(nombre="Ana", novato=True), {"novato": False}).novato)
        self.assertTrue(inicio.desde_opciones(cand.Candidatura(nombre="Ana", novato=True), {"novato": None}).novato)    # sin pedirlo, no cambia


class LoQueYaEstaBienTest(unittest.TestCase):
    def ejecucion_con_cv(self, texto):
        ej = ejecucion.Ejecucion()
        ej.documento = Documento(texto, None, "txt")
        ej.cv = modulo_cv.analizar(ej.documento, "cv.txt")
        return ej

    def test_son_comprobaciones_resueltas_de_lo_que_mas_pesa(self):
        ej = self.ejecucion_con_cv(BUENO)
        bien = calculo.lo_que_ya_esta_bien(ej, 4)
        self.assertEqual(len(bien), 4)
        resueltas = {h.titulo: h for h in ej.cv.hallazgos if h.aplica and h.fraccion == 1.0}
        pesos = [resueltas[b["titulo"]].peso for b in bien]
        self.assertEqual(pesos, sorted(pesos, reverse=True))
        self.assertTrue(all(b["area"] == "Tu CV" for b in bien))
        self.assertEqual(len({b["titulo"] for b in bien}), 4)

    def test_sin_nada_resuelto_o_sin_cv_no_hay_nada_que_celebrar(self):
        self.assertEqual(calculo.lo_que_ya_esta_bien(ejecucion.Ejecucion(), 4), [])
        sin_texto = ejecucion.Ejecucion()
        sin_texto.cv = modulo_cv.analizar(Documento("", 1, "pdf"), "canva.pdf")
        self.assertEqual(calculo.lo_que_ya_esta_bien(sin_texto, 4), [])


class MetaSemanalTest(unittest.TestCase):
    def tareas(self, *horas):
        return [{"id": f"t{i}", "titulo": f"Tarea {i}", "horas": h} for i, h in enumerate(horas, 1)]

    def test_dos_tareas_iguales(self):
        meta = calculo.meta_semanal(self.tareas(1, 1, 1), 10, 2)
        self.assertEqual(meta["texto"], "Esta semana: 2 tareas de 1 h cada una.")
        self.assertEqual([t["id"] for t in meta["tareas"]], ["t1", "t2"])

    def test_dos_tareas_distintas(self):
        self.assertEqual(calculo.meta_semanal(self.tareas(1, 2), 10, 2)["texto"], "Esta semana: 2 tareas, unas 3 h en total.")

    def test_una_tarea_larga_va_sola(self):
        self.assertEqual(calculo.meta_semanal(self.tareas(8, 3), 10, 2)["texto"], "Esta semana: 1 tarea de 8 h.")      # la segunda ya no cabe
        self.assertEqual(calculo.meta_semanal(self.tareas(6, 6), 10, 2)["texto"], "Esta semana: 1 tarea de 6 h.")     # la segunda no cabe

    def test_si_la_primera_no_cabe_en_tus_horas_se_propone_igualmente(self):
        self.assertEqual(calculo.meta_semanal(self.tareas(12), 5, 2)["texto"], "Esta semana: 1 tarea de 12 h.")

    def test_sin_tareas_no_hay_meta(self):
        self.assertIsNone(calculo.meta_semanal([], 10, 2))

    def test_nunca_mas_del_maximo(self):
        self.assertEqual(len(calculo.meta_semanal(self.tareas(0.5, 0.5, 0.5, 0.5), 10, 2)["tareas"]), 2)


class EntrevistaCortaTest(BaseEntrevista):
    def entrevista_corta(self, ruta, corta):
        repo = cargar(str(ruta))
        informe_repo = modulo_repo.auditar(repo)
        perfil = perfil_de(repo, informe_repo, str(ruta))
        return modulo_entrevista.analizar(repo, informe_repo, perfil, corta=corta)

    def test_la_corta_trae_solo_las_cinco_mas_probables_y_la_chuleta(self):
        ruta = self.repo_java()
        completa, corta = self.entrevista_corta(ruta, False), self.entrevista_corta(ruta, True)
        self.assertGreater(len(completa.extra["preguntas"]), 5)
        self.assertEqual(len(corta.extra["preguntas"]), 5)
        self.assertEqual([p["texto"] for p in corta.extra["preguntas"]], corta.extra["chuleta"])
        self.assertTrue(corta.extra["pitch"])
        self.assertTrue(corta.extra["corta"])
        self.assertFalse(completa.extra["corta"])

    def test_son_las_mas_probables_de_la_completa(self):
        ruta = self.repo_java()
        completa = self.entrevista_corta(ruta, False).extra["preguntas"]
        corta = self.entrevista_corta(ruta, True).extra["preguntas"]
        mejores = sorted((p for p in completa if p.get("id") != "proyecto-2-minutos"), key=lambda p: -p["probabilidad"])[:5]
        self.assertEqual([p["texto"] for p in corta], [p["texto"] for p in mejores])
        resto = [p for p in completa if p["texto"] not in {c["texto"] for c in corta} and p.get("id") != "proyecto-2-minutos"]
        self.assertGreaterEqual(min(p["probabilidad"] for p in corta), max(p["probabilidad"] for p in resto))

    def test_el_resumen_lo_dice_y_cuenta_solo_lo_que_hay(self):
        corta = self.entrevista_corta(self.repo_java(), True)
        self.assertIn("5 preguntas más probables", corta.resumen)
        self.assertEqual(sum(corta.extra["por_fuente"].values()), 5)
        self.assertEqual(corta.extra["max_mostradas"], 5)

    def test_el_informe_html_enseña_la_chuleta(self):
        html = informe_html.renderizar(self.entrevista_corta(self.repo_java(), True), top=99)
        self.assertIn("Tu presentación de 2 minutos", html)

    def test_desde_la_terminal_con_corta(self):
        # el comando entero escribiría informes y abriría el navegador: se prueba la opción y que llega al módulo
        ruta = self.repo_java()
        self.assertTrue(cli.parser_entrevista().parse_args([str(ruta), "--corta"]).corta)
        self.assertFalse(cli.parser_entrevista().parse_args([str(ruta)]).corta)


class CliInicioTest(unittest.TestCase):
    def test_flags_novato_y_no_novato(self):
        p = cli.parser_inicio()
        self.assertIsNone(p.parse_args([]).novato)
        self.assertIs(p.parse_args(["--novato"]).novato, True)
        self.assertIs(p.parse_args(["--no-novato"]).novato, False)


class PanelNovatoTest(BasePanel):
    def test_el_estado_trae_el_glosario_y_la_marca_de_novato(self):
        self.iniciar()
        _, e = self.api("/api/estado")
        self.assertFalse(e["candidatura"]["novato"])
        self.assertGreaterEqual(len(e["glosario"]), 25)
        codigo, _ = self.api("/api/inicio", {"nombre": "Ana", "formacion": "fp", "stack": ["Java"], "ciudades": ["Madrid"], "horas_semana": 10, "novato": True})
        self.assertEqual(codigo, 200)
        self.assertTrue(self.api("/api/estado")[1]["candidatura"]["novato"])
        self.assertIn('"novato": true', (self.carpeta / "candidatura.json").read_text(encoding="utf-8"))

    def test_guardar_el_perfil_sin_la_casilla_la_apaga(self):
        self.iniciar()
        self.api("/api/inicio", {"nombre": "Ana", "formacion": "fp", "stack": ["Java"], "ciudades": ["Madrid"], "horas_semana": 10, "novato": True})
        self.api("/api/inicio", {"nombre": "Ana", "formacion": "fp", "stack": ["Java"], "ciudades": ["Madrid"], "horas_semana": 10, "novato": False})
        self.assertFalse(self.api("/api/estado")[1]["candidatura"]["novato"])

    def informe_servido(self):
        self.subir_cv_texto()
        self.assertEqual(self.trabajo("/api/plan/actualizar")["estado"], "hecho")
        return self.pedir("GET", "/informe/plan")[1].decode("utf-8")

    def subir_cv_texto(self):
        self.assertEqual(self.pedir("POST", "/api/cv/subir?nombre=Ana-CV.txt", BUENO.encode("utf-8"))[0], 200)

    def test_los_informes_salen_anotados_solo_en_modo_novato(self):
        self.iniciar()
        normal = self.informe_servido()
        self.assertNotIn('class="termino"', normal)
        self.api("/api/inicio", {"nombre": "Ana", "formacion": "fp", "stack": ["Java"], "ciudades": ["Madrid"], "horas_semana": 10, "novato": True})
        anotado = self.pedir("GET", "/informe/plan")[1].decode("utf-8")
        self.assertIn('class="termino"', anotado)
        self.assertEqual(anotado.count("<h2"), normal.count("<h2"))

    def test_el_plan_guardado_trae_lo_que_ya_esta_bien_y_la_meta(self):
        self.iniciar()
        self.informe_servido()
        _, e = self.api("/api/estado")
        self.assertTrue(e["plan"]["bien"])
        self.assertTrue(e["plan"]["meta"]["texto"].startswith("Esta semana:"))

    def test_la_entrevista_corta_se_pide_desde_el_panel(self):
        # el cuerpo `corta` llega a la acción: sin proyecto en la lista, el error es el de siempre (404), no uno de validación
        self.iniciar()
        codigo, r = self.api("/api/repos/entrevista", {"repo": "no-esta", "oferta": "", "corta": True})
        self.assertEqual(codigo, 404)
        self.assertIn("no está en tu lista", r["error"])


class ScriptDelPanelTest(unittest.TestCase):
    JS = (Path(__file__).resolve().parents[1] / "src" / "filtro_junior" / "panel" / "panel.js").read_text(encoding="utf-8")

    def test_el_perfil_tiene_la_casilla_y_la_envia(self):
        self.assertIn('id: "f-novato"', self.JS)
        self.assertIn("novato: novato.checked", self.JS)
        self.assertIn('"Estoy empezando"', self.JS)

    def test_la_entrevista_corta_viene_marcada_en_modo_novato(self):
        self.assertIn('"Solo las 5 más probables"', self.JS)
        self.assertIn("checked: !!(estado.candidatura && estado.candidatura.novato)", self.JS)
        self.assertIn("corta: corta.checked", self.JS)

    def test_el_glosario_solo_actua_en_modo_novato_y_no_toca_titulos_ni_enlaces(self):
        self.assertIn("!estado.candidatura.novato) return;", self.JS)
        for excluido in ("h1", "h2", "h3", "a,button", "code", ".texto-copiable"):
            self.assertIn(excluido, self.JS)
        self.assertIn('"aria-expanded"', self.JS)
        self.assertIn('role: "note"', self.JS)

    def test_primero_lo_bueno_y_luego_lo_que_falta(self):
        self.assertLess(self.JS.index("Lo que ya tienes bien"), self.JS.index('"Tu siguiente paso"'))
        self.assertLess(self.JS.index("Tu meta de esta semana"), self.JS.index('"Tu siguiente paso"'))
        self.assertIn("bloqueFalta(plan.falta)", self.JS)


class TextosDelPlanTest(unittest.TestCase):
    def test_los_textos_de_la_meta_estan_en_los_datos(self):
        meta = datos.plan()["novato"]["meta"]
        self.assertEqual(set(meta), {"una", "iguales", "distintas"})
        self.assertEqual(datos.plan()["novato"]["max_tareas_semana"], 2)


if __name__ == "__main__":
    unittest.main()
