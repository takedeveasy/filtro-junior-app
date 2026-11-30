"""Fase 5 · `filtro demanda`: mapa de demanda de las ofertas guardadas."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cv import BUENO

from filtro_junior import cli
from filtro_junior import plan as modulo_plan
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos import demanda
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.plan import candidatura as cand

CORPUS = Path(__file__).resolve().parent / "corpus" / "ofertas"


def ofertas_del_corpus(n=None):
    rutas = sorted(CORPUS.glob("*.txt"))[:n]
    return [(r.stem, r.read_text(encoding="utf-8")) for r in rutas]


def esperado_del_corpus(n=None):
    """tecnología -> (imprescindible, deseable) según los .json esperados de cada oferta (sin clasificar cuenta como deseable)."""
    cuenta = {}
    for ruta in sorted(CORPUS.glob("*.json"))[:n]:
        d = json.loads(ruta.read_text(encoding="utf-8"))
        for t in d["imprescindibles"]:
            cuenta.setdefault(t, [0, 0])[0] += 1
        for t in d["deseables"] + d["sin_clasificar"]:
            cuenta.setdefault(t, [0, 0])[1] += 1
    return cuenta


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def carpeta_con(self, n, nombre="ofertas"):
        carpeta = self.tmp / nombre
        carpeta.mkdir()
        for stem, texto in ofertas_del_corpus(n):
            (carpeta / f"{stem}.txt").write_text(texto, encoding="utf-8")
        return carpeta


class TestOrdenDelCorpus(Base):
    def test_las_tecnologias_salen_como_dicen_los_json_esperados(self):
        informe = demanda.analizar(ofertas_del_corpus())
        esperado = esperado_del_corpus()
        por_nombre = {t["tecnologia"]: t for t in informe.extra["tecnologias"]}
        self.assertEqual(set(por_nombre), set(esperado))
        for tecnologia, (imp, des) in esperado.items():
            t = por_nombre[tecnologia]
            self.assertEqual((t["imprescindible"], t["deseable"]), (imp, des), tecnologia)
            self.assertEqual(t["puntos"], 2 * imp + des, tecnologia)
        puntos = [t["puntos"] for t in informe.extra["tecnologias"]]
        self.assertEqual(puntos, sorted(puntos, reverse=True))
        self.assertEqual(informe.extra["tecnologias"][0]["tecnologia"], "SQL")

    def test_qué_aprender_primero_son_cinco_por_imprescindible_por_dos_mas_deseable(self):
        informe = demanda.analizar(ofertas_del_corpus(), proyecto="PistaLibre")
        primero = informe.extra["primero"]
        self.assertEqual(len(primero), 5)
        esperado = sorted(esperado_del_corpus().items(), key=lambda kv: (-(2 * kv[1][0] + kv[1][1]), -kv[1][0], kv[0].lower()))[:5]
        self.assertEqual([p["tecnologia"] for p in primero], [t for t, _ in esperado])
        total = len(ofertas_del_corpus())
        for p in primero:
            self.assertIn(f"lo piden {p['piden']} de tus {total} ofertas", p["accion"])

    def test_con_cv_se_distingue_demostrado_nombrado_y_falta_y_se_aplican_las_implicaciones(self):
        cv = Documento("Ana\nProyectos\nPistaLibre · API de reservas con Spring Boot y PostgreSQL\nHabilidades\nDocker, Git\n", 1, "txt")
        informe = demanda.analizar(ofertas_del_corpus(), modulo_cv.evidencia(cv), proyecto="PistaLibre", cv="cv.txt")
        estado = {t["tecnologia"]: t["estado"] for t in informe.extra["tecnologias"]}
        self.assertEqual(estado["Spring Boot"], "demostrado")
        self.assertEqual(estado["Java"], "demostrado")        # lo cubre Spring Boot
        self.assertEqual(estado["PostgreSQL"], "demostrado")
        self.assertEqual(estado["Docker"], "nombrado")
        self.assertEqual(estado["Kotlin"], "falta")
        primero = informe.extra["primero"]
        self.assertTrue(all(p["estado"] in ("falta", "nombrado") for p in primero))
        self.assertNotIn("Java", [p["tecnologia"] for p in primero])

    def test_las_acciones_nombran_el_proyecto(self):
        cv = Documento("Ana\nProyectos\nPistaLibre · API con Java\nHabilidades\nSQL, Git, Docker\n", 1, "txt")
        informe = demanda.analizar(ofertas_del_corpus(), modulo_cv.evidencia(cv), proyecto="PistaLibre", cv="cv.txt")
        acciones = {p["tecnologia"]: p["accion"] for p in informe.extra["primero"]}
        # SQL solo nombrado: se demuestra en la línea del proyecto; lo que falta, se añade al proyecto
        self.assertTrue(any(a.startswith("Pon SQL en la línea de PistaLibre de tu CV") for a in acciones.values()), acciones)
        self.assertTrue(any(a.startswith("Añade ") and "a PistaLibre:" in a for a in acciones.values()), acciones)


class TestMercado(Base):
    def test_porcentajes_banda_remoto_consultoras_y_ciudades(self):
        informe = demanda.analizar(ofertas_del_corpus())
        m = informe.extra["mercado"]
        self.assertEqual(m["ofertas"], 16)
        self.assertEqual(m["con_banda"], 4)
        self.assertEqual(m["pct_banda"], 25)
        self.assertEqual(m["pct_remoto"], 38)
        self.assertEqual(m["pct_consultora"], 19)
        self.assertEqual(m["pct_junior_con_experiencia"], 6)
        self.assertEqual(m["mediana_banda"], {"minimo": 26500, "maximo": 30500, "ofertas": 4})
        ciudades = {c["ciudad"]: c["ofertas"] for c in m["ciudades"]}
        self.assertEqual(ciudades["Madrid"], 2)
        self.assertEqual(ciudades["Valencia"], 2)
        self.assertEqual(m["sin_ciudad"], 16 - sum(ciudades.values()))

    def test_la_mediana_solo_con_al_menos_tres_bandas(self):
        conbanda = [(n, t) for n, t in ofertas_del_corpus() if demanda.banda_de(t)]
        self.assertEqual(len(conbanda), 4)
        sin = [(n, t) for n, t in ofertas_del_corpus() if not demanda.banda_de(t)][:3]
        self.assertIsNone(demanda.analizar(conbanda[:2] + sin).extra["mercado"]["mediana_banda"])
        self.assertIsNotNone(demanda.analizar(conbanda[:3] + sin).extra["mercado"]["mediana_banda"])

    def test_banda_de(self):
        casos = {"Salario: 30.000 - 36.000 € brutos": (30000, 36000), "Entre 28.000 y 34.000 euros": (28000, 34000), "30k-36k": (30000, 36000),
                 "Hasta 45.000 EUR": None, "Salario competitivo": None, "1.800 - 2.200 € al mes": None, "25.000€ - 30.000€ anuales": (25000, 30000)}
        for texto, esperado in casos.items():
            self.assertEqual(demanda.banda_de(texto), esperado, texto)

    def test_ciudad_de(self):
        self.assertEqual(demanda.ciudad_de("Ubicación: València, España\nTexto con Madrid más abajo"), "Valencia")
        self.assertEqual(demanda.ciudad_de("Trabajarás en nuestra oficina de San Sebastián."), "San Sebastián")
        self.assertEqual(demanda.ciudad_de("Remoto en toda España"), "")
        self.assertEqual(demanda.ciudad_de("Comunidad Valenciana"), "")


class TestComando(Base):
    def test_con_menos_de_cinco_ofertas_sale_con_2_y_explica_como_conseguir_mas(self):
        carpeta = self.carpeta_con(4)
        codigo, salida, error = ejecutar("demanda", "--carpeta", str(carpeta), "--sin-informe")
        self.assertEqual(codigo, 2)
        self.assertEqual(salida, "")
        for trozo in ("al menos 5 ofertas", "ahora tienes 4", "pantalla Ofertas", "filtro importar offerscan"):
            self.assertIn(trozo, error)
        self.assertEqual(ejecutar("demanda", "--carpeta", str(self.tmp / "no-existe"), "--sin-informe")[0], 2)

    def test_con_cinco_ofertas_funciona_y_acepta_las_tres_formas_de_carpeta(self):
        ofertas = self.carpeta_con(5)
        for argumento in (ofertas, ofertas.parent):
            codigo, salida, error = ejecutar("demanda", "--carpeta", str(argumento), "--sin-informe", "--sin-color")
            self.assertEqual(codigo, 0, error)
            self.assertIn("Qué aprender o demostrar primero", salida)
            self.assertIn("El mercado de tus ofertas", salida)
        # una candidatura
        raiz = self.tmp / "mi-candidatura"
        ejecutar("inicio", "--no-interactivo", "--carpeta", str(raiz), "--nombre", "Ana", "--stack", "Java")
        for stem, texto in ofertas_del_corpus(6):
            (raiz / "ofertas" / f"{stem}.txt").write_text(texto, encoding="utf-8")
        codigo, salida, _ = ejecutar("demanda", "--carpeta", str(raiz), "--sin-informe", "--json", "-")
        self.assertEqual(codigo, 0)
        d = json.loads(salida)
        self.assertEqual((d["modulo"], d["nota"], d["herramienta"], d["esquema"]), ("demanda", -1, "filtro-junior", 2))
        self.assertEqual(len(d["extra"]["ofertas"]), 6)

    def test_con_cv_dice_que_te_falta_y_nombra_el_proyecto_de_la_candidatura(self):
        raiz = self.tmp / "mi-candidatura"
        repo = self.tmp / "pistalibre"
        repo.mkdir()
        (repo / "README.md").write_text("# x\n", encoding="utf-8")
        ejecutar("inicio", "--no-interactivo", "--carpeta", str(raiz), "--nombre", "Ana", "--stack", "Java", "--repo", str(repo))
        (raiz / "cv" / "cv.txt").write_text(BUENO, encoding="utf-8")
        for stem, texto in ofertas_del_corpus(6):
            (raiz / "ofertas" / f"{stem}.txt").write_text(texto, encoding="utf-8")
        codigo, salida, error = ejecutar("demanda", "--carpeta", str(raiz), "--sin-informe", "--json", "-")
        self.assertEqual(codigo, 0, error)
        d = json.loads(salida)
        self.assertTrue(d["extra"]["con_cv"])
        self.assertEqual(d["extra"]["proyecto"], "pistalibre")
        self.assertTrue(all("pistalibre" in p["accion"] or "tu CV" in p["accion"] or "Nombra" in p["accion"] for p in d["extra"]["primero"]))

    def test_html_markdown_y_ayuda(self):
        carpeta = self.carpeta_con(6)
        html, md = self.tmp / "d.html", self.tmp / "d.md"
        codigo, salida, error = ejecutar("demanda", "--carpeta", str(carpeta), "--html", str(html), "--md", str(md), "--sin-color")
        self.assertEqual(codigo, 0, error)
        pagina = html.read_text(encoding="utf-8")
        for trozo in ("Qué aprender o demostrar primero", "Qué piden tus ofertas", "El mercado de tus ofertas", "<table class=\"tabla\">"):
            self.assertIn(trozo, pagina)
        self.assertNotRegex(pagina, r'(?:<link[^>]+href="https?://|@import|src="https?://)')
        self.assertIn("## El mercado de tus ofertas", md.read_text(encoding="utf-8"))
        ayuda = io.StringIO()
        with redirect_stdout(ayuda), self.assertRaises(SystemExit) as cm:
            cli.main(["demanda", "--help"])
        self.assertEqual(cm.exception.code, 0)
        for trozo in ("ejemplos:", "--carpeta", "--cv", "al menos 5 ofertas"):
            self.assertIn(trozo, ayuda.getvalue())


class TestElPlanCuentaIgual(Base):
    def test_el_plan_y_el_mapa_usan_el_mismo_recuento(self):
        raiz = self.tmp / "mi-candidatura"
        ejecutar("inicio", "--no-interactivo", "--carpeta", str(raiz), "--nombre", "Ana", "--stack", "Java")
        (raiz / "cv" / "cv.txt").write_text(BUENO, encoding="utf-8")
        for stem, texto in ofertas_del_corpus(7):
            (raiz / "ofertas" / f"{stem}.txt").write_text(texto, encoding="utf-8")
        informe = modulo_plan.generar(cand.leer(raiz), sin_red=True)[0]
        mapa = demanda.analizar(ofertas_del_corpus(7), modulo_cv.evidencia(modulo_cv.leer(raiz / "cv" / "cv.txt")))
        cuenta = {t["id"]: t for t in mapa.extra["tecnologias"]}
        tareas = [t for t in informe.extra["plan"]["tareas"] if t["id"].startswith("oferta.")]
        self.assertTrue(tareas)
        for t in tareas:
            esperado = cuenta[t["id"].split(".", 1)[1]]["pedida"]
            self.assertIn(esperado, t["titulo"], t["id"])


if __name__ == "__main__":
    unittest.main()
