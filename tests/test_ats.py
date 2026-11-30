"""Fase 4 · vista ATS y texto oculto del CV."""
import io
import json
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_cv import BUENO, MALO

from filtro_junior import cli
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import json as informe_json
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.cv.reglas import lineas_de, relleno_de_palabras
from filtro_junior.modulos.repo.repo import borrar_temporal

RAIZ = Path(__file__).resolve().parents[1]


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


def parrafo(texto, rpr="", ppr=""):
    return (f"<w:p>{'<w:pPr>' + ppr + '</w:pPr>' if ppr else ''}<w:r>{'<w:rPr>' + rpr + '</w:rPr>' if rpr else ''}"
            f"<w:t>{texto}</w:t></w:r></w:p>")


def escribir_docx(carpeta, cuerpo, nombre="Lucia-Ramos-CV.docx"):
    ruta = Path(carpeta, nombre)
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("word/document.xml", f"<w:document><w:body>{cuerpo}</w:body></w:document>")
        z.writestr("docProps/app.xml", "<Properties><Pages>1</Pages></Properties>")
    return ruta


def cv_docx(carpeta, extra="", nombre="Lucia-Ramos-CV.docx"):
    return escribir_docx(carpeta, "".join(parrafo(ln) for ln in BUENO.splitlines()) + extra, nombre)


def regla(informe, id_corto):
    return next(h for h in informe.hallazgos if h.id == "cv." + id_corto)


class TestTextoOcultoEnDocx(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def revisar(self, extra=""):
        ruta = cv_docx(self.tmp, extra)
        return modulo_cv.analizar(modulo_cv.leer(ruta), ruta.name)

    def test_un_docx_limpio_sale_bien_y_no_cambia_la_nota(self):
        informe = self.revisar()
        self.assertEqual(regla(informe, "texto-oculto").estado, "ok")
        self.assertEqual(informe.nota, modulo_cv.analizar(Documento(BUENO, 1, "pdf"), "Lucia-Ramos-CV.pdf").nota)

    def test_texto_en_blanco_oculto_o_diminuto_falla(self):
        casos = {
            "blanco": parrafo("Java Spring Docker Kubernetes AWS", '<w:color w:val="FFFFFF"/>'),
            "casi blanco": parrafo("Java Spring Docker Kubernetes AWS", '<w:color w:val="FEFEFE"/>'),
            "oculto": parrafo("Java Spring Docker Kubernetes AWS", "<w:vanish/>"),
            "oculto con valor": parrafo("Java Spring Docker Kubernetes AWS", '<w:vanish w:val="true"/>'),
            "de 3 pt": parrafo("Java Spring Docker Kubernetes AWS", '<w:sz w:val="6"/>'),
        }
        for nombre, extra in casos.items():
            with self.subTest(caso=nombre):
                informe = self.revisar(extra)
                h = regla(informe, "texto-oculto")
                self.assertEqual((h.estado, h.gravedad, h.critico), ("falla", "critica", False))
                self.assertIn("Java Spring Docker", " ".join(h.evidencia))
                self.assertLess(informe.nota, 90)
                self.assertEqual(informe.prioridades[0].id, "cv.texto-oculto")
                self.assertEqual(h.peso, 25)

    def test_lo_que_se_ve_no_es_texto_oculto(self):
        casos = {
            "negro": parrafo("Texto normal", '<w:color w:val="000000"/>'),
            "4 pt": parrafo("Pie legal", '<w:sz w:val="8"/>'),
            "vanish apagado": parrafo("Texto normal", '<w:vanish w:val="0"/>'),
            "blanco sobre fondo oscuro del párrafo": parrafo("Nombre", '<w:color w:val="FFFFFF"/>',
                                                             '<w:shd w:val="clear" w:color="auto" w:fill="1F3864"/>'),
            "blanco sobre una celda oscura": "<w:tbl><w:tr><w:tc><w:tcPr><w:shd w:val=\"clear\" w:fill=\"14556B\"/></w:tcPr>"
                                             + parrafo("Contacto", '<w:color w:val="FFFFFF"/>') + "</w:tc></w:tr></w:tbl>",
        }
        for nombre, extra in casos.items():
            with self.subTest(caso=nombre):
                self.assertEqual(regla(self.revisar(extra), "texto-oculto").estado, "ok")

    def test_blanco_en_una_celda_clara_si_cuenta(self):
        extra = ("<w:tbl><w:tr><w:tc><w:tcPr><w:shd w:val=\"clear\" w:fill=\"FFFFFF\"/></w:tcPr>"
                 + parrafo("Java Spring Docker", '<w:color w:val="FFFFFF"/>') + "</w:tc></w:tr></w:tbl>")
        self.assertEqual(regla(self.revisar(extra), "texto-oculto").estado, "falla")

    def test_el_comando_lo_dice(self):
        ruta = cv_docx(self.tmp, parrafo("Java Spring Docker Kubernetes AWS", '<w:color w:val="FFFFFF"/>'))
        codigo, salida, _ = ejecutar("cv", str(ruta), "--sin-color", "--sin-informe")
        self.assertEqual(codigo, 0)
        self.assertIn("CRÍTICO", salida)
        self.assertIn("Sin texto oculto ni relleno de palabras clave", salida)
        self.assertIn("texto en blanco", salida)


class TestRellenoDePalabras(unittest.TestCase):
    def test_un_bloque_de_mas_de_25_terminos_con_comas_falla(self):
        terminos = [f"Tec{i}" for i in range(26)]
        self.assertEqual(len(relleno_de_palabras("Habilidades\n" + ", ".join(terminos))), 1)
        self.assertEqual(relleno_de_palabras("Habilidades\n" + ", ".join(terminos[:25])), [])

    def test_el_bloque_cuenta_aunque_el_pdf_lo_parta_en_lineas(self):
        trozos = [", ".join(f"Tec{i}" for i in range(k, k + 9)) + "," for k in (0, 9, 18)]
        self.assertIn("27 términos", relleno_de_palabras("\n".join(trozos))[0])

    def test_las_frases_con_comas_no_son_listas_de_terminos(self):
        prosa = ", ".join(["Diseñé la base de datos con una decisión documentada"] * 30)
        self.assertEqual(relleno_de_palabras(prosa), [])

    def test_una_tecnologia_repetida_mas_de_8_veces_falla(self):
        self.assertEqual(relleno_de_palabras("Docker\n" * 8), [])
        r = relleno_de_palabras("Docker\n" * 9)
        self.assertEqual(r, ["«Docker» aparece 9 veces"])

    def test_git_ingles_y_testing_se_pueden_repetir(self):
        self.assertEqual(relleno_de_palabras("Git y tests\n" * 12 + "Inglés B2\n" * 10), [])

    def test_el_cv_con_relleno_falla_y_el_limpio_conserva_su_nota(self):
        relleno = "Habilidades\n" + ", ".join(f"Tec{i}" for i in range(30)) + "\n"
        informe = modulo_cv.analizar(Documento(BUENO + relleno, 1, "pdf"), "Lucia-Ramos-CV.pdf")
        h = regla(informe, "texto-oculto")
        self.assertEqual((h.estado, h.gravedad), ("falla", "critica"))
        self.assertIn("30 términos", h.detalle)
        limpio = modulo_cv.analizar(Documento(BUENO, 1, "pdf"), "Lucia-Ramos-CV.pdf")
        self.assertEqual((limpio.nota, regla(limpio, "texto-oculto").estado), (100, "ok"))
        self.assertLess(informe.nota, limpio.nota)


class TestLasNotasSinCambios(unittest.TestCase):
    """Los CV limpios (plantillas y CV de los tests) mantienen su nota exacta."""

    def test_cv_de_los_tests(self):
        self.assertEqual(modulo_cv.analizar(Documento(BUENO, 1, "pdf"), "Lucia-Ramos-CV.pdf").nota, 100)
        self.assertEqual(modulo_cv.analizar(Documento(MALO, 1, "pdf"), "cv final2.pdf").nota, 20)

    def test_plantillas_de_cv(self):
        plantillas = sorted((RAIZ / "plantillas").glob("*-CV-*.docx")) + sorted((RAIZ / "plantillas").glob("*-CV-*.pdf"))
        self.assertGreaterEqual(len(plantillas), 8)
        for p in plantillas:
            with self.subTest(plantilla=p.name):
                try:
                    informe = modulo_cv.analizar(modulo_cv.leer(p), p.name)
                except modulo_cv.ErrorCV:
                    self.skipTest("no hay lector de PDF")
                self.assertEqual(informe.nota, 99)
                self.assertEqual(regla(informe, "texto-oculto").estado, "ok")


class TestVistaATS(unittest.TestCase):
    OFERTA = "Requisitos: Node.js, Docker y React."

    def revisar(self, texto=BUENO, oferta=None):
        return modulo_cv.analizar(Documento(texto, 1, "pdf"), "Lucia-Ramos-CV.pdf", oferta)

    def test_el_texto_va_en_extra_en_orden_con_las_secciones_marcadas(self):
        informe = self.revisar()
        lineas = informe.extra["texto_ats"]
        self.assertEqual([ln["texto"] for ln in lineas], lineas_de(BUENO))
        marcadas = {ln["texto"]: ln["seccion"] for ln in lineas if ln["seccion"]}
        self.assertEqual(marcadas, {"Perfil": "perfil", "Proyecto destacado": "proyecto", "Habilidades": "habilidades",
                                    "Experiencia": "experiencia", "Formación e idiomas": "formacion"})
        self.assertEqual(informe.extra["secciones"], ["perfil", "proyecto", "habilidades", "experiencia", "formacion"])

    def test_el_html_incluye_la_vista_con_secciones_y_dice_cuales_no_detecta(self):
        html = informe_html.renderizar(self.revisar())
        self.assertIn("Lo que ve un ATS", html)
        self.assertIn('<span class="sec">Proyectos</span> Proyecto destacado', html)
        self.assertIn("Secciones que detecta", html)
        self.assertNotIn("No detecta", html)       # el CV de prueba trae todas las secciones esperadas: no hay nada que avisar
        self.assertNotIn("<mark>", html)
        sin_secciones = informe_html.renderizar(self.revisar("Ana\nSé Java y SQL\n" * 5))
        self.assertIn("No detecta", sin_secciones)
        self.assertIn("Proyectos", sin_secciones.split("No detecta")[1])

    def test_con_oferta_van_resaltados_los_requisitos(self):
        html = informe_html.renderizar(self.revisar(oferta=self.OFERTA))
        vista = html.split("Lo que ve un ATS")[1]
        self.assertIn("<mark>Node.js</mark>", vista)
        self.assertNotIn("<mark>Docker</mark>", vista)       # el CV no lo nombra
        self.assertIn("Van resaltadas", vista)

    def test_el_texto_del_cv_se_escapa(self):
        html = informe_html.renderizar(self.revisar(BUENO + "<script>alert(1)</script> & Node.js\n", oferta=self.OFERTA))
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; <mark>Node.js</mark>", html)

    def test_sin_texto_ats_el_informe_no_trae_la_seccion(self):
        informe = self.revisar()
        informe.extra.pop("texto_ats")
        self.assertNotIn("Lo que ve un ATS", informe_html.renderizar(informe))

    def test_el_json_no_lleva_el_texto_salvo_con_incluir_texto(self):
        informe = self.revisar(oferta=self.OFERTA)
        normal = json.loads(informe_json.renderizar(informe))
        self.assertNotIn("texto_ats", normal["extra"])
        self.assertNotIn("resaltados_ats", normal["extra"])
        self.assertEqual(normal["extra"]["secciones"][0], "perfil")          # los nombres de sección no son el texto del CV
        self.assertNotIn("Lucía Ramos", informe_json.renderizar(informe))
        con = json.loads(informe_json.renderizar(informe, incluir_texto=True))
        self.assertEqual(con["extra"]["texto_ats"][0]["texto"], "Lucía Ramos")
        self.assertIn("Node.js", con["extra"]["resaltados_ats"])

    def test_el_comando_cv_respeta_incluir_texto(self):
        with tempfile.TemporaryDirectory() as d:
            cv = Path(d, "Lucia-Ramos-CV.txt")
            cv.write_text(BUENO, encoding="utf-8")
            _, sin, _ = ejecutar("cv", str(cv), "--json", "-")
            _, con, _ = ejecutar("cv", str(cv), "--json", "-", "--incluir-texto")
            ruta = Path(d, "cv.json")
            ejecutar("cv", str(cv), "--sin-informe", "--json", str(ruta))
            self.assertNotIn("texto_ats", sin)
            self.assertNotIn("texto_ats", ruta.read_text(encoding="utf-8"))
            self.assertIn("texto_ats", con)
            salida = io.StringIO()
            with redirect_stdout(salida), self.assertRaises(SystemExit):
                cli.main(["cv", "--help"])
            self.assertIn("--incluir-texto", salida.getvalue())
            self.assertIn("ATS", salida.getvalue())
            # el informe HTML sí lleva la vista
            html = Path(d, "cv.html")
            ejecutar("cv", str(cv), "--html", str(html))
            self.assertIn("Lo que ve un ATS", html.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
