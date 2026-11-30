"""Coherencia de los ficheros de datos con el código y reglas del modelo."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from filtro_junior.modulos import repo as modulo_repo  # noqa: E402
from filtro_junior.modulos.cv.reglas import OPCIONALES  # noqa: E402
from filtro_junior.modulos.cv.reglas import REGLAS as REGLAS_CV  # noqa: E402
from filtro_junior.modulos.github.perfil import REGLAS as REGLAS_GITHUB  # noqa: E402
from filtro_junior.modulos.linkedin import REGLAS as REGLAS_LINKEDIN  # noqa: E402
from filtro_junior.modulos.repo.comprobacion import COMPROBACIONES  # noqa: E402
from filtro_junior.nucleo import datos, puntuacion  # noqa: E402
from filtro_junior.nucleo.modelo import ESFUERZOS, GRAVEDADES, Hallazgo, Informe  # noqa: E402

# Todas las comprobaciones registradas, por módulo.
REGISTRADAS = {"repo": COMPROBACIONES, "cv": REGLAS_CV, "github": REGLAS_GITHUB, "linkedin": REGLAS_LINKEDIN}
CAMPOS = {"categoria", "titulo", "peso", "por_que", "como", "ejemplo", "gravedad", "esfuerzo", "critico"}


class TestCoherenciaDeDatos(unittest.TestCase):
    def test_cada_comprobacion_tiene_su_entrada_y_al_reves(self):
        entradas = set(datos.comprobaciones())
        registradas = {id for modulo in REGISTRADAS.values() for id in modulo}
        self.assertEqual(registradas - entradas, set(), "comprobaciones sin entrada en datos/comprobaciones.json")
        self.assertEqual(entradas - registradas, set(), "entradas de datos sin comprobación registrada")
        for modulo, registro in REGISTRADAS.items():
            with self.subTest(modulo=modulo):
                self.assertGreater(len(registro), 0)
                self.assertTrue(all(i.startswith(modulo + ".") for i in registro))
        self.assertEqual(set(OPCIONALES), {"cv.enlaces", "cv.oferta"})

    def test_entradas_completas(self):
        for id, d in datos.comprobaciones().items():
            modulo = id.split(".")[0]
            with self.subTest(id=id):
                self.assertEqual(set(d), CAMPOS)
                self.assertIn(d["gravedad"], GRAVEDADES)
                self.assertIn(d["esfuerzo"], ESFUERZOS)
                self.assertIn(d["categoria"], datos.categorias(modulo))
                for campo in ("titulo", "por_que", "como", "ejemplo"):
                    self.assertTrue(d[campo].strip(), campo)
                # La gravedad crítica activa el tope por secretos (critico) salvo el texto oculto del CV, que es crítico para el
                # CV pero no tiene nada que ver con las credenciales.
                if id != "cv.texto-oculto":
                    self.assertEqual(d["gravedad"] == "critica", d["critico"], "gravedad crítica y critico deben coincidir")

    def test_pesos_de_cv_y_perfil_son_los_de_siempre(self):
        pesos = {id: d["peso"] for id, d in datos.comprobaciones().items()}
        self.assertEqual({i: p for i, p in pesos.items() if i.startswith("cv.")}, {
            "cv.texto-plano": 15, "cv.texto-oculto": 25, "cv.una-pagina": 10, "cv.rol": 15, "cv.proyecto": 20, "cv.pruebas": 25, "cv.niveles": 5,
            "cv.sobra": 5, "cv.adjetivos": 10, "cv.contacto": 5, "cv.ingles": 3, "cv.archivo": 2, "cv.enlaces": 5, "cv.oferta": 5})
        self.assertEqual({i: p for i, p in pesos.items() if i.startswith("github.")}, {
            "github.readme": 3, "github.bio": 2, "github.fijados": 2, "github.descripciones": 1, "github.tutoriales": 2})

    def test_gravedades_reales_de_la_fase_2(self):
        """Fase 2: la gravedad ya no es «media» para todo; ninguna comprobación de CV o perfil es crítica."""
        d = datos.comprobaciones()
        for id, x in d.items():
            if not id.startswith("repo."):
                self.assertFalse(x["critico"], id)
        for id in ("cv.texto-plano", "cv.una-pagina", "cv.proyecto", "github.fijados", "repo.readme", "repo.readme-arrancar", "repo.demo", "repo.tests"):
            self.assertEqual(d[id]["gravedad"], "alta", id)
        for id in ("cv.archivo", "repo.licencia", "repo.capturas", "github.descripciones"):
            self.assertEqual(d[id]["gravedad"], "baja", id)
        self.assertEqual({id for id, x in d.items() if x["gravedad"] == "critica"},
                         {"repo.env-versionado", "repo.secretos", "repo.historial-secretos", "cv.texto-oculto"})
        self.assertFalse(d["cv.texto-oculto"]["critico"])
        self.assertEqual(d["repo.linter"]["gravedad"], "media")

    def test_expresiones_de_tecnologias_compilan(self):
        crudas = datos.cargar("tecnologias")
        self.assertGreater(len(crudas), 50)
        for nombre, rx in crudas.items():
            with self.subTest(tecnologia=nombre):
                re.compile(rx, re.IGNORECASE)
        self.assertEqual(datos.encontrar_tecnologias("Java 21, Spring Boot y PostgreSQL"), ["Java", "Spring Boot", "PostgreSQL"])

    def test_tecnologias_de_r3(self):
        """docs/PLAN-ACERCA.md, R.3: tecnologías con nombre que el detector no veía en los «Acerca de» reales."""
        encontradas = datos.encontrar_tecnologias
        self.assertIn("Three.js", encontradas("Configuradores 3D con Three.js"))
        self.assertIn("Three.js", encontradas("Built with threejs"))
        self.assertIn("WooCommerce", encontradas("Tiendas WooCommerce a medida"))
        self.assertIn("Inertia", encontradas("Frontend con Vue 3 + Inertia"))
        self.assertIn("Inertia", encontradas("Apps con Laravel Inertia y React"))
        self.assertIn("Inertia", encontradas("Inertia.js con Svelte"))
        self.assertNotIn("Inertia", encontradas("Overcoming inertia in legacy teams"))      # en inglés también es «inercia»
        self.assertIn("MCP", encontradas("AI integration and MCP servers"))
        self.assertNotIn("MCP", encontradas("Trabajo con mcpe y otros"))

    def test_tramos_de_nota(self):
        self.assertEqual(puntuacion.tramo(100)[0], "A")
        self.assertEqual(puntuacion.tramo(75)[0], "B")
        self.assertEqual(puntuacion.tramo(60)[0], "C")
        self.assertEqual(puntuacion.tramo(40)[0], "D")
        self.assertEqual(puntuacion.tramo(0)[0], "E")
        self.assertEqual(datos.tope_secretos(), 49)

    def test_tipos_de_repo_apuntan_a_comprobaciones_reales(self):
        for tipo, d in datos.tipos_repo().items():
            for id in d["no_cuentan"]:
                self.assertIn(id, COMPROBACIONES, tipo)
        self.assertEqual(modulo_repo.tipos(), ["empresa", "libreria", "portfolio"])

    def test_columnas_del_tracker(self):
        columnas = datos.columnas_tracker()
        self.assertEqual(columnas[:3], ["fecha", "empresa", "tipo"])
        self.assertEqual(len(columnas), len(set(columnas)))
        self.assertEqual(columnas[-2:], ["idioma", "hecho"])
        self.assertIn("notas", columnas)
        self.assertIn("actualizado", columnas)   # fase 5: fecha del último cambio de estado


class TestDatosDeLaFase5(unittest.TestCase):
    """Los ficheros de datos nuevos son coherentes con el código que los usa."""

    def test_expresiones_regulares_compilan(self):
        cfg = datos.linkedin()
        for clave in ("open_to_work", "rol", "cifra", "comprobable", "proyecto_generico", "accion", "portfolio"):
            re.compile(cfg[clave], re.IGNORECASE)
        for rx in cfg["frases_vacias"]:
            re.compile(rx, re.IGNORECASE)
        entrevista = datos.entrevista()
        re.compile(entrevista["codigo"]["excluir"], re.IGNORECASE)
        for clave in ("ruta", "contenido"):
            re.compile(entrevista["decisiones"]["autenticacion"][clave], re.IGNORECASE)
        re.compile(datos.demanda()["etiqueta_ubicacion"], re.IGNORECASE | re.MULTILINE)

    def test_las_plantillas_de_entrevista_no_dejan_huecos_sin_rellenar(self):
        from filtro_junior.modulos.entrevista import _rellenar
        stack = datos.entrevista()["stack"]
        self.assertGreaterEqual(len(stack), 30)
        for tecnologia, preguntas in stack.items():
            self.assertIn(tecnologia, datos.tecnologias(), tecnologia)
            self.assertTrue(2 <= len(preguntas) <= 10, tecnologia)
            for q in preguntas:
                for campo in ("texto", "por_que", "como"):
                    self.assertNotIn("[completa", _rellenar(q[campo], {"proyecto": "P"}), (tecnologia, campo))
                self.assertTrue(1 <= q["probabilidad"] <= 10)
        for id_, d in datos.entrevista()["debiles"].items():
            self.assertIn(id_, COMPROBACIONES, id_)
            self.assertNotIn("[completa", _rellenar(d["texto"] + d["como"], {"proyecto": "P", "archivo": "a.py"}), id_)

    def test_las_ciudades_los_estados_y_los_mensajes_se_corresponden(self):
        mensajes = {m["numero"] for m in datos.mensajes()["mensajes"]}
        cfg = datos.seguimiento()
        for estado, numeros in cfg["mensajes_por_estado"].items():
            self.assertIn(estado, cfg["estados"])
            self.assertTrue(set(numeros) <= mensajes, estado)
        for regla in cfg["reglas"]:
            self.assertIn(regla["estado"], cfg["estados"])
            self.assertTrue(set(regla["mensajes"]) <= mensajes, regla["id"])
        self.assertEqual(set(datos.mensajes()["variables"].values()),
                         {"contacto", "usuario", "empresa", "proyecto", "enlace", "formacion", "ciudad", "puesto", "dias", "stack"})
        for rx in datos.linkedin()["columnas"]:
            self.assertIn(rx, datos.linkedin()["archivos"])


def _h(id, fraccion, gravedad="media", esfuerzo="medio", peso=4.0, critico=False):
    return Hallazgo(id=id, modulo="repo", categoria="calidad", titulo=id, peso=peso, fraccion=fraccion, detalle="", por_que="x",
                    como="y", gravedad=gravedad, esfuerzo=esfuerzo, critico=critico)


class TestModelo(unittest.TestCase):
    def test_estado_y_puntos_se_derivan_de_la_fraccion(self):
        self.assertEqual(_h("a", 1).estado, "ok")
        self.assertEqual(_h("a", 0.5).estado, "parcial")
        self.assertEqual(_h("a", 0).estado, "falla")
        self.assertEqual(_h("a", None).estado, "no-aplica")
        h = _h("a", 0.25, peso=8)
        self.assertEqual((h.puntos, h.perdidos), (2.0, 6.0))

    def test_orden_de_prioridades(self):
        hallazgos = [
            _h("ok", 1),
            _h("media-grande", 0, "media", "rapido", peso=6),
            _h("alta-pequena", 0.5, "alta", "largo", peso=2),
            _h("alta-grande-larga", 0, "alta", "largo", peso=5),
            _h("alta-grande-rapida", 0, "alta", "rapido", peso=5),
            _h("critica", 0, "critica", "largo", peso=1, critico=True),
            _h("no-aplica", None, "critica"),
        ]
        informe = Informe("repo", "x", 50, 50, "C", "", "", [], hallazgos)
        self.assertEqual([h.id for h in informe.prioridades],
                         ["critica", "alta-grande-rapida", "alta-grande-larga", "alta-pequena", "media-grande"])

    def test_tope_por_secretos(self):
        sin = [_h("a", 1, peso=10), _h("b", 1, peso=10)]
        con = [_h("a", 1, peso=10), _h("b", 0, "critica", peso=1, critico=True)]
        nota, bruta, _ = puntuacion.puntuar(con, {"calidad": "Calidad"})
        self.assertEqual((nota, bruta), (49, 91))
        self.assertEqual(puntuacion.puntuar(sin, {"calidad": "Calidad"})[0], 100)


if __name__ == "__main__":
    unittest.main()


class TestEtiquetaCritico(unittest.TestCase):
    def test_h4_una_comprobacion_critica_que_esta_bien_no_lleva_la_etiqueta(self):
        from filtro_junior.informes import html as informe_html
        bien = _h("cv.bien", 1, gravedad="critica", peso=5)
        mal = _h("cv.mal", 0, gravedad="critica", peso=5)
        informe = Informe(modulo="cv", objetivo="x", nota=50, nota_sin_tope=50, letra="C", etiqueta="", resumen="", categorias=[],
                          hallazgos=[bien, mal], avisos=[], extra={}, version="0", fecha="2026-11-16T00:00:00")
        todas = "".join(informe_html._comprobaciones(informe))
        self.assertEqual(1, todas.count("CRÍTICO"))
        self.assertLess(todas.index("cv.mal"), todas.index("CRÍTICO") + 200)

    def test_h4_detecte_cuenta_como_verbo_de_accion(self):
        from filtro_junior.nucleo import vinetas
        v = vinetas.analizar("Detecté el caso del cambio de hora y lo cubrí con 3 tests")
        self.assertEqual("detecté", v.verbo.lower())


class TestPuntosQueSube(unittest.TestCase):
    def _informe(self, hallazgos):
        nota, bruta, cats = puntuacion.puntuar(hallazgos, {"calidad": "Calidad"})
        return Informe(modulo="oferta", objetivo="x", nota=nota, nota_sin_tope=bruta, letra="C", etiqueta="", resumen="", categorias=cats,
                       hallazgos=hallazgos, avisos=[], extra={}, version="0", fecha="2026-11-16T00:00:00")

    def test_h5_la_tarjeta_el_informe_y_subiria_a_dan_la_misma_cifra(self):
        from filtro_junior.informes import html as informe_html
        from filtro_junior.plan import resumen_de_repo
        # pesos que no suman 100: «+2» de peso son +20 puntos de nota
        informe = self._informe([_h("a", 0, peso=2), _h("b", 1, peso=6), _h("c", 1, peso=2)])
        pendiente = resumen_de_repo(informe)["pendientes"][0]
        self.assertEqual(informe.nota, 80)
        self.assertEqual(20, pendiente["puntos"])
        pagina = informe_html.renderizar(informe)
        self.assertIn('<span class="puntos">+20</span>', pagina)
        self.assertIn(f"subiría a <b>{informe.nota + pendiente['puntos']}</b>", pagina)

    def test_h5_con_tope_por_secretos_no_promete_mas_de_lo_que_hay(self):
        informe = self._informe([_h("a", 0, peso=5, critico=True), _h("b", 0, peso=5)])
        resto = next(h for h in informe.hallazgos if h.id == "b")
        self.assertLessEqual(informe.nota + puntuacion.puntos_que_sube(informe, resto), datos.tope_secretos())


class TestAspectoH8(unittest.TestCase):
    def test_h8_el_informe_tiene_tema_oscuro_y_el_panel_se_lo_pasa(self):
        from filtro_junior.informes import html as informe_html
        css = informe_html._css()
        self.assertIn(':root[data-tema="oscuro"]', css)
        self.assertIn(':root:not([data-tema="claro"])', css)
        panel = (Path(__file__).resolve().parents[1] / "src" / "filtro_junior" / "panel" / "panel.js").read_text(encoding="utf-8")
        self.assertIn("function temaDelMarco", panel)
        self.assertIn('querySelectorAll("iframe.marco").forEach(temaDelMarco)', panel)

    def test_h8_el_selector_de_oferta_puede_encogerse(self):
        css = (Path(__file__).resolve().parents[1] / "src" / "filtro_junior" / "panel" / "panel.css").read_text(encoding="utf-8")
        regla = next(ln for ln in css.splitlines() if ln.startswith(".selector-oferta{"))
        self.assertIn("min-width:0", regla)
