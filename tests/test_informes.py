"""Motor de informes (terminal, HTML, Markdown, JSON), marca y comandos de `filtro`."""
import io
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import bad_repo, good_repo, zip_de_repo

from filtro_junior import cli
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import json as informe_json
from filtro_junior.informes import markdown as informe_md
from filtro_junior.informes import terminal
from filtro_junior.modulos.repo import auditar
from filtro_junior.modulos.repo.repo import cargar
from filtro_junior.nucleo import datos
from filtro_junior.nucleo.modelo import Informe

CLAVES_JSON = ["herramienta", "esquema", "version", "modulo", "objetivo", "fecha", "nota", "nota_sin_tope", "letra", "etiqueta", "resumen",
               "categorias", "hallazgos", "prioridades", "avisos", "extra", "nota_potencial"]
CLAVES_HALLAZGO = {"id", "modulo", "categoria", "titulo", "estado", "peso", "puntos", "perdidos", "gravedad", "esfuerzo", "critico",
                   "detalle", "por_que", "como", "ejemplo", "evidencia"}


def informe_empresas() -> Informe:
    """Informe sin nota, como el de `filtro empresas`."""
    return Informe("empresas", "valencia", -1, -1, "", "", "2 empresas con equipo técnico en Valencia.", [], [],
                   extra={"empresas": [{"nombre": "Acme", "ciudad": "Valencia"}, {"nombre": "Globex", "ciudad": "Valencia"}]},
                   version="0.1.0", fecha="2026-01-01T10:00:00")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.good, cls.bad = base / "reservas-api", base / "proyecto-malo"
        for carpeta, construir in ((cls.good, good_repo), (cls.bad, bad_repo)):
            carpeta.mkdir()
            construir(carpeta)
        cls.informe_malo = auditar(cargar(str(cls.bad)))
        cls.informe_bueno = auditar(cargar(str(cls.good)))
        cls.html = informe_html.renderizar(cls.informe_malo)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()


class TestJson(Base):
    def test_esquema_2_con_la_forma_comun(self):
        for informe in (self.informe_malo, informe_empresas()):
            with self.subTest(modulo=informe.modulo):
                data = json.loads(informe_json.renderizar(informe))
                self.assertEqual(list(data)[:len(CLAVES_JSON)], CLAVES_JSON + [])
                self.assertEqual(data["herramienta"], "filtro-junior")
                self.assertEqual(data["esquema"], 2)
                self.assertEqual(data["version"], informe.version)
                for h in data["hallazgos"]:
                    self.assertEqual(set(h), CLAVES_HALLAZGO)
                for c in data["categorias"]:
                    self.assertEqual(set(c), {"id", "nombre", "puntos", "max", "porcentaje"})

    def test_repo_con_prioridades_y_sin_restos_del_formato_antiguo(self):
        data = json.loads(informe_json.renderizar(self.informe_malo))
        self.assertEqual(data["modulo"], "repo")
        self.assertTrue(all(h["id"].startswith("repo.") for h in data["hallazgos"]))
        self.assertEqual(data["prioridades"], [h.id for h in self.informe_malo.prioridades])
        self.assertTrue(data["prioridades"][0].startswith("repo."))
        self.assertLessEqual(data["nota"], 49)
        self.assertGreaterEqual(data["nota_sin_tope"], data["nota"])
        for antiguo in ("tool", "checks", "chapter", "score"):
            self.assertNotIn(antiguo, data)

    def test_informe_sin_nota(self):
        data = json.loads(informe_json.renderizar(informe_empresas()))
        self.assertEqual((data["nota"], data["letra"], data["nota_potencial"]), (-1, "", None))
        self.assertEqual(len(data["extra"]["empresas"]), 2)

    def test_cli_json_por_stdout_y_comparar_roundtrip(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(cli.main(["repo", str(self.good), "--json", "-"]), 0)
        data = json.loads(out.getvalue())
        self.assertEqual((data["herramienta"], data["esquema"]), ("filtro-junior", 2))
        with tempfile.TemporaryDirectory() as d:
            previo = Path(d, "antes.json")
            previo.write_text(out.getvalue(), encoding="utf-8")
            salida = io.StringIO()
            with redirect_stdout(salida):
                self.assertEqual(cli.main(["repo", str(self.good), "--sin-informe", "--sin-color", "--comparar", str(previo)]), 0)
            self.assertIn("Antes", salida.getvalue())


class TestHtml(Base):
    def test_autocontenido(self):
        html = self.html
        self.assertTrue(html.startswith("<!doctype html>"))
        self.assertNotIn("@import", html)
        self.assertNotRegex(html, r'src=["\']https?:')
        self.assertNotRegex(html, r'src=["\']//')
        self.assertNotIn("<script", html)
        self.assertEqual(re.findall(r"url\((?!data:)", html), [])
        enlaces = re.findall(r"<link\b[^>]*>", html)
        self.assertEqual(len(enlaces), 1)
        self.assertRegex(enlaces[0], r'rel="icon"')
        self.assertRegex(enlaces[0], r'href="data:image/svg\+xml;base64,')
        self.assertNotRegex(html, r'(href|src)=["\']https?://')

    def test_fuentes_y_logo_incrustados(self):
        self.assertEqual(self.html.count("@font-face"), 7)
        self.assertEqual(self.html.count("data:font/woff2;base64,"), 7)
        for familia in ("Space Grotesk", "Inter", "Space Mono"):
            self.assertIn(f'font-family:"{familia}"', self.html)
        self.assertIn("<svg", self.html.split("<main")[0])  # icono inline en la cabecera

    def test_marca_en_cabecera_y_pie(self):
        html = self.html
        self.assertIn("Filtro Junior", html)
        self.assertIn("por takedeveasy", html.split("</title>")[0])
        self.assertIn("por <span class=\"wm\" aria-label=\"takedeveasy\">take<b>dev</b>easy</span>", html)
        self.assertIn("Filtro Junior · takedeveasy", html.split("<footer>")[1])

    def test_colores_solo_de_los_tokens(self):
        css = datos.leer_recurso("informes/informe.css").decode("utf-8")
        self.assertEqual(set(re.findall(r"#[0-9A-Fa-f]{3,8}\b", css)), {"#254B85"})  # hover del cobalto, definido como variable
        for uso in re.findall(r"var\((--[\w-]+)\)", css):
            self.assertTrue(uso.startswith(("--tde-", "--tde-font")), uso)
        marca = datos.leer_recurso("marca/colores.css").decode("utf-8")
        for token in set(re.findall(r"var\((--tde-[\w-]+)\)", css)):
            self.assertTrue(f"{token}:" in marca or token == "--tde-cobalto-hover", token)
        self.assertEqual(re.findall(r"\b(?:rgb|rgba|hsl)\(", css), [])

    def test_coral_solo_en_dev_y_en_siguiente_paso(self):
        css = datos.leer_recurso("informes/informe.css").decode("utf-8")
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        selectores = set()
        for selector, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if re.search(r"var\(--tde-coral\)", cuerpo):
                selectores.update(s.strip() for s in selector.split(","))
        self.assertEqual(selectores, {".wm b", ".siguiente", ".siguiente .etiqueta"})
        self.assertNotIn("coral-oscuro", css.replace("--tde-coral-oscuro:", ""))
        # En la página: una sola vez el «dev», un solo bloque «Tu siguiente paso» y el hex del coral solo en su definición y en el logo.
        html = self.html
        self.assertEqual(html.count("take<b>dev</b>easy"), 1)
        self.assertEqual(html.count('class="siguiente"'), 1)
        self.assertEqual(html.count("Tu siguiente paso"), 1)
        sin_logo = re.sub(r"<svg\b.*?</svg>", "", html, flags=re.S)
        sin_logo = re.sub(r"data:[^\"')]+", "", sin_logo)
        self.assertEqual(sin_logo.upper().count("#E97551"), 1)  # la definición de --tde-coral
        self.assertEqual(sin_logo.count("var(--tde-coral)"), 3)  # .wm b, .siguiente y .siguiente .etiqueta

    def test_cada_hallazgo_no_ok_explica_por_que_y_como(self):
        informe = self.informe_malo
        pendientes = [h for h in informe.hallazgos if h.estado in ("parcial", "falla")]
        self.assertGreater(len(pendientes), 5)
        cuerpo = self.html.split("<h2>Todas las comprobaciones</h2>")[1]
        self.assertEqual(cuerpo.count("Cómo arreglarlo:"), len(pendientes))
        self.assertEqual(cuerpo.count("Por qué importa:"), len(pendientes))
        self.assertGreaterEqual(cuerpo.count('class="ejemplo"'), len(pendientes) - 2)
        self.assertIn(informe.prioridades[0].titulo, self.html.split("Tu siguiente paso")[1].split("</section>")[0])

    def test_informe_bueno_y_sin_nota(self):
        if self.informe_bueno.prioridades:
            self.assertIn("Tu siguiente paso", informe_html.renderizar(self.informe_bueno))
        vacio = informe_html.renderizar(informe_empresas())
        self.assertNotIn("Tu siguiente paso", vacio)
        self.assertNotIn('class="ring"', vacio)
        self.assertIn("Globex", vacio)


class TestMarkdownYTerminal(Base):
    def test_markdown_misma_estructura(self):
        md = informe_md.renderizar(self.informe_malo)
        for seccion in ("# Filtro Junior ·", "## Tu siguiente paso", "## Por categorías", "## Después, por este orden", "## Todas las comprobaciones"):
            self.assertIn(seccion, md)
        self.assertIn("Por qué importa:", md)
        self.assertIn("Cómo arreglarlo:", md)
        self.assertIn("Ejemplo:", md)
        sin_nota = informe_md.renderizar(informe_empresas())
        self.assertIn("Globex", sin_nota)
        self.assertNotIn("Tu siguiente paso", sin_nota)

    def test_terminal_marca_y_sin_color(self):
        texto = terminal.renderizar(self.informe_malo, terminal.Color(False), [("Informe completo", Path("x.html"))], top=3)
        self.assertNotIn("\033[", texto)
        self.assertIn(">_ filtro junior", texto)
        self.assertIn("Arregla esto primero", texto)
        self.assertIn("takedeveasy · tus datos no salen de tu ordenador", texto)
        self.assertEqual(texto.count("\n  3. "), 1)
        self.assertNotIn("\n  4. ", texto)
        self.assertIn("\033[", terminal.renderizar(self.informe_malo, terminal.Color(True)))
        self.assertNotIn("NOTA", terminal.renderizar(informe_empresas(), terminal.Color(False)))

    def test_el_nombre_largo_de_una_categoria_no_se_pega_a_la_barra(self):
        from filtro_junior.nucleo.modelo import Categoria
        informe = self.informe_malo
        previas = informe.categorias
        informe.categorias = [Categoria("imprescindible", "Requisitos imprescindibles", 5, 5), Categoria("deseable", "Requisitos deseables", 1, 2)]
        try:
            filas = [ln for ln in terminal.renderizar(informe, terminal.Color(False)).splitlines() if "Requisitos" in ln]
        finally:
            informe.categorias = previas
        self.assertEqual(2, len(filas))
        for fila in filas:
            self.assertRegex(fila, r"Requisitos \w+ +[█░]")
        self.assertEqual(filas[0].index("█"), filas[1].index("█"))        # las barras siguen alineadas

    def test_no_color_y_sin_color(self):
        with mock.patch.object(sys.stdout, "isatty", return_value=True, create=True):
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("NO_COLOR", None)
                self.assertTrue(terminal.color_activo(False))
                self.assertFalse(terminal.color_activo(True))
            with mock.patch.dict(os.environ, {"NO_COLOR": "1"}):
                self.assertFalse(terminal.color_activo(False))


class TestSinLibro(Base):
    PROHIBIDO = re.compile("|".join(["cap[ií]" + "tulo", "junior " + "aumentado", "e" + "book", "📖", "tde" + "-audit", "tde" + "_audit"]), re.I)

    def test_ninguna_salida_menciona_el_libro(self):
        for informe in (self.informe_malo, self.informe_bueno, informe_empresas()):
            for nombre, texto in (("html", informe_html.renderizar(informe)), ("md", informe_md.renderizar(informe)),
                                  ("json", informe_json.renderizar(informe)), ("terminal", terminal.renderizar(informe, terminal.Color(False)))):
                with self.subTest(salida=nombre):
                    self.assertIsNone(self.PROHIBIDO.search(re.sub(r"data:[^\"')]+", "", texto)))

    def test_datos_sin_restos(self):
        for nombre in ("comprobaciones", "notas", "tipos_repo", "tracker"):
            self.assertIsNone(self.PROHIBIDO.search(json.dumps(datos.cargar(nombre), ensure_ascii=False)), nombre)


class TestComandos(unittest.TestCase):
    def ejecutar(self, *argv):
        salida, error = io.StringIO(), io.StringIO()
        with redirect_stdout(salida), redirect_stderr(error):
            codigo = cli.main(list(argv))
        return codigo, salida.getvalue(), error.getvalue()

    def test_portada_sin_argumentos(self):
        codigo, salida, _ = self.ejecutar()
        self.assertEqual(codigo, 0)
        self.assertIn(">_ filtro junior", salida)
        for comando in ("repo", "cv", "github", "empresas"):
            self.assertIn(f"filtro {comando}", salida)
        self.assertIn("filtro repo .", salida)
        self.assertIn("takedeveasy · tus datos no salen de tu ordenador", salida)

    def test_ayuda_empieza_por_los_comandos(self):
        codigo, salida, _ = self.ejecutar("--help")
        self.assertEqual(codigo, 0)
        self.assertLess(salida.index("comandos:"), salida.index("opciones:"))
        for comando in ("repo", "cv", "github", "empresas"):
            self.assertIn(f"  {comando} ", salida)

    def test_ayuda_de_repo_con_todas_las_opciones(self):
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
            cli.main(["repo", "--help"])
        self.assertEqual(cm.exception.code, 0)
        for opcion in ("--tipo", "--arreglar", "--comparar", "--online", "--min", "--top", "--html", "--md", "--json", "--sin-informe", "--abrir", "--sin-color"):
            self.assertIn(opcion, salida.getvalue())
        self.assertNotIn("--perfil", salida.getvalue())
        self.assertIn("ejemplos:", salida.getvalue())

    def test_ya_no_quedan_comandos_pendientes(self):
        _, salida, _ = self.ejecutar()
        self.assertNotIn("siguiente etapa", salida)
        for comando in ("cv", "github", "empresas"):
            error = io.StringIO()
            with redirect_stderr(error), self.assertRaises(SystemExit) as cm:
                cli.main([comando])
            self.assertEqual(cm.exception.code, 2)  # falta el argumento obligatorio, no un aviso de «pendiente»
            self.assertIn(f"filtro {comando}: falta", error.getvalue())
            self.assertNotIn("siguiente etapa", error.getvalue())

    def test_cada_comando_tiene_su_ayuda_con_ejemplos_y_las_opciones_comunes_iguales(self):
        ayudas = {}
        for comando in ("repo", "cv", "github", "empresas"):
            salida = io.StringIO()
            with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
                cli.main([comando, "--help"])
            self.assertEqual(cm.exception.code, 0)
            ayudas[comando] = salida.getvalue()
            self.assertIn("ejemplos:", ayudas[comando])
            self.assertIn(f"filtro {comando}", ayudas[comando])
        linea = {}
        for comando, texto in ayudas.items():
            for opcion in ("--md", "--json", "--sin-informe", "--abrir", "--sin-color"):
                fila = next(ln for ln in texto.splitlines() if ln.strip().startswith(opcion))
                linea.setdefault(opcion, set()).add(" ".join(fila.split()))
        for opcion, variantes in linea.items():
            self.assertEqual(len(variantes), 1, f"{opcion} no se explica igual en todos los comandos: {variantes}")
        for comando in ("repo", "cv", "github"):
            self.assertIn("--min", ayudas[comando])

    def test_sin_color_vale_en_cualquier_sitio_y_en_cualquier_comando(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d, "pistalibre")
            repo.mkdir()
            good_repo(repo)
            variantes = (("--sin-color", "repo", str(repo), "--sin-informe"), ("repo", str(repo), "--sin-informe", "--sin-color"))
            for argv in variantes:
                codigo, salida, error = self.ejecutar(*argv)
                self.assertEqual(0, codigo, (argv, error))
                self.assertNotIn("\033[", salida)
            # los que no tenían la opción la aceptan en vez de dar «unrecognized arguments»
            cv = Path(d, "cv.txt")
            cv.write_text("Ana Pérez\nDesarrolladora\nana@example.com\n", encoding="utf-8")
            for argv in (("profundo", "cv", str(cv), "--prompt", "--sin-color"), ("--sin-color", "profundo", "cv", str(cv), "--prompt"),
                         ("inicio", "--no-interactivo", "--carpeta", str(Path(d, "mi-candidatura")), "--nombre", "Ana Pérez", "--formacion", "fp",
                          "--stack", "Java", "--ciudad", "Valencia", "--sin-color")):
                codigo, _, error = self.ejecutar(*argv)
                self.assertEqual(0, codigo, (argv, error))
            # y la opción no se queda activada para la siguiente llamada
            self.assertFalse(terminal.sin_color_global())

    def test_comando_desconocido_y_opciones_antiguas(self):
        codigo, _, error = self.ejecutar("perfil", "usuario")
        self.assertEqual(codigo, 2)
        self.assertIn("filtro --help", error)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            cli.main(["repo", ".", "--perfil", "empresa"])
        self.assertEqual(cm.exception.code, 2)

    def test_version(self):
        codigo, salida, _ = self.ejecutar("--version")
        self.assertEqual((codigo, salida.strip()), (0, "filtro 0.8.0"))

    def test_git_ausente_con_url_descarga_el_zip_y_avisa_del_historial(self):
        with tempfile.TemporaryDirectory() as d:
            fuente = Path(d, "pistalibre")
            fuente.mkdir()
            good_repo(fuente)
            descargas = []

            def descargar(url, token=None, limite=0):
                descargas.append(url)
                return zip_de_repo(fuente)
            with mock.patch("shutil.which", return_value=None), mock.patch("filtro_junior.red.descargar", descargar):
                codigo, salida, _ = self.ejecutar("repo", "https://github.com/ana/pistalibre", "--json", "-")
        self.assertEqual(codigo, 0)
        self.assertEqual(descargas, ["https://api.github.com/repos/ana/pistalibre/zipball"])
        datos_json = json.loads(salida)
        self.assertTrue(any("sin git" in a and "winget install" in a for a in datos_json["avisos"]))
        historial = [h for h in datos_json["hallazgos"] if h["id"].startswith("repo.git-")]
        self.assertTrue(historial and all(h["estado"] == "no-aplica" for h in historial))


if __name__ == "__main__":
    unittest.main()
