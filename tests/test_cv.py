"""filtro cv: reglas de revisión del CV y comparación con una oferta."""
import io
import json
import sys
import tempfile
import types
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior import cli
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos.cv import reglas
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.nucleo import datos

BUENO = """Lucía Ramos
Desarrolladora web junior · Node.js y TypeScript
Madrid · lucia@example.com · linkedin.com/in/luciaramos · github.com/luciaramos
Perfil
Desarrolladora web recién titulada en DAW. Construyo aplicaciones con Node.js y TypeScript.
Proyecto destacado
PistaLibre · reservas de pistas · pistalibre.onrender.com
• Definí las reglas de reserva y cancelación en specs con criterios de aceptación.
• 24 tests y CI en cada PR; PostgreSQL impide las reservas solapadas.
• Detecté el caso del cambio de hora y documenté la decisión en un ADR.
Habilidades
TypeScript, JavaScript, SQL, Node.js, Express, PostgreSQL, GitHub Actions
Experiencia
Formación en empresa · empresa de software, Madrid · mar.–jun. 2026
• Corregí 6 incidencias en una aplicación interna en Java y añadí tests.
Formación e idiomas
CFGS Desarrollo de Aplicaciones Web · 2024–2026 · Inglés B2
"""

MALO = """Pedro Gómez
DNI 12345678Z
Fecha de nacimiento: 01/02/2003
Estado civil: soltero
pedro@example.com
Sobre mí
Persona proactiva, dinámica y con muchas ganas de aprender.
Formación
CFGS Desarrollo de Aplicaciones Multiplataforma
Experiencia
Prácticas en empresa de software haciendo tareas de desarrollo variadas
Conocimientos
Java ★★★★☆
JavaScript 80%
Microsoft Office
"""

# estados del CV en 1.3.0 -> estados del modelo único
ESTADO = {"ok": "ok", "aviso": "parcial", "fallo": "falla", "no-aplica": "no-aplica"}


def revisar(texto, nombre="Lucia-Ramos-CV.pdf", oferta=None, paginas=1, maquetado=""):
    return modulo_cv.analizar(Documento(texto, paginas, "pdf", maquetado), nombre, oferta)


def regla(informe, id_corto):
    return next(h for h in informe.hallazgos if h.id == "cv." + id_corto)


class TestReglasDelCV(unittest.TestCase):
    def test_un_cv_bien_hecho_esta_listo(self):
        informe = revisar(BUENO)
        self.assertGreaterEqual(informe.nota, 90, [(h.id, h.estado) for h in informe.hallazgos])
        self.assertEqual(regla(informe, "proyecto").estado, "ok")
        self.assertEqual(regla(informe, "pruebas").estado, "ok")

    def test_un_cv_con_lo_que_sobra_falla_donde_debe(self):
        informe = revisar(MALO, nombre="cv final2.pdf")
        self.assertLess(informe.nota, 50)
        self.assertEqual(regla(informe, "niveles").estado, "falla")
        self.assertIn("DNI", regla(informe, "sobra").detalle)
        self.assertIn("estado civil", regla(informe, "sobra").detalle)
        self.assertIn("proactiva", regla(informe, "adjetivos").detalle)
        self.assertEqual(regla(informe, "proyecto").estado, "falla")
        self.assertEqual(regla(informe, "archivo").estado, "parcial")
        self.assertEqual(regla(informe, "contacto").estado, "parcial")

    def test_h4_el_detalle_de_pruebas_no_mezcla_el_porcentaje_con_la_cuenta(self):
        detalle = regla(revisar(BUENO), "pruebas").detalle
        self.assertRegex(detalle, r"^\d+ de \d+ líneas de proyecto y experiencia tienen cifra, enlace o decisión\.")
        self.assertRegex(detalle, r"este apartado queda en un \d+ %\.$")

    def test_las_notas_son_las_de_siempre(self):
        # El estado «aviso» vale la mitad de los puntos: la nota no depende del nombre del estado.
        self.assertEqual((revisar(BUENO).nota, revisar(MALO, nombre="cv final2.pdf").nota), (100, 20))
        self.assertEqual(revisar(BUENO, oferta="Buscamos junior con Node.js, TypeScript, SQL, Docker y React. Se valora inglés.").nota, 98)

    def test_un_porcentaje_de_logro_no_es_una_marca_de_nivel(self):
        texto = BUENO.replace("Corregí 6 incidencias", "Reduje un 40% el tiempo de carga y corregí 6 incidencias")
        self.assertEqual(regla(revisar(texto), "niveles").estado, "ok")
        self.assertEqual(regla(revisar(BUENO + "\nJavaScript 80%\n"), "niveles").estado, "falla")

    def test_dos_paginas_es_un_fallo(self):
        self.assertEqual(regla(revisar(BUENO, paginas=2), "una-pagina").estado, "falla")

    def test_sin_paginas_estima_por_palabras(self):
        informe = modulo_cv.analizar(Documento(BUENO, None, "txt"), "cv.txt")
        self.assertEqual(regla(informe, "una-pagina").estado, "ok")
        largo = modulo_cv.analizar(Documento(BUENO + " palabra" * 700, None, "txt"), "cv.txt")
        self.assertEqual(regla(largo, "una-pagina").estado, "parcial")
        self.assertIn("450-600", regla(largo, "una-pagina").como)

    def test_detecta_dos_columnas_en_el_texto_con_disposicion(self):
        izq = ["Pedro Gómez", "DNI 1", "Estado civil", "Calle 1", "Correo", "Java", "Office", "Internet"]
        der = ["Sobre mí", "Persona proactiva", "Formación", "CFGS DAM", "Experiencia", "Prácticas", "Ayudante", "Proyectos"]
        maquetado = "\n".join(f"{a:<34}{b}" for a, b in zip(izq, der)) + "\n" + "\n".join(" " * 34 + b for b in der)
        self.assertEqual(regla(revisar(BUENO, maquetado=maquetado), "texto-plano").estado, "parcial")
        self.assertEqual(regla(revisar(BUENO, maquetado=BUENO), "texto-plano").estado, "ok")

    def test_un_pdf_sin_texto_falla_la_prueba_del_texto_plano(self):
        self.assertEqual(regla(revisar("(cid:12)(cid:13)" * 10), "texto-plano").estado, "falla")

    def test_las_lineas_cortadas_por_el_pdf_se_unen(self):
        self.assertEqual(reglas.unir_lineas_cortadas(["• Hice una API con", "tests y CI", "• Otra línea"]),
                         ["• Hice una API con tests y CI", "• Otra línea"])

    def test_cada_caso_concreto_manda_sobre_el_consejo_generico(self):
        informe = revisar(MALO, nombre="cv final2.pdf")
        generico = datos.comprobaciones()["cv.proyecto"]["como"]
        self.assertEqual(regla(informe, "proyecto").como, generico)  # falla: sin sección de proyecto
        con_proyecto = BUENO.replace("pistalibre.onrender.com", "")
        self.assertIn("lo más fuerte va arriba", regla(revisar(con_proyecto), "proyecto").como)
        self.assertTrue(all(h.por_que and h.como for h in informe.hallazgos))

    def test_los_estados_viejos_se_pintan_con_los_nuevos(self):
        # aviso = 0,5, fallo = 0, ok = 1
        informe = revisar(MALO, nombre="cv final2.pdf")
        for h in informe.hallazgos:
            if h.aplica:
                self.assertIn(h.fraccion, (0.0, 0.5, 1.0))
                self.assertEqual(h.estado, {1.0: "ok", 0.5: "parcial", 0.0: "falla"}[h.fraccion])
        self.assertEqual(ESTADO["aviso"], "parcial")


class TestCVCortoEnTextoPlano(unittest.TestCase):
    CORTO = "Laura Gil\nDesarrolladora Android junior\nProyectos: App de tareas en Kotlin con Jetpack Compose y 12 tests\nFormación: CFGS DAM\n"

    def test_un_cv_corto_en_texto_no_es_un_cv_ilegible(self):
        informe = modulo_cv.analizar(Documento(self.CORTO, None, "txt"), "cv.txt")
        self.assertNotEqual(informe.etiqueta, "No puedo leer tu CV")
        texto_plano = next(h for h in informe.hallazgos if h.id == "cv.texto-plano")
        self.assertEqual(texto_plano.estado, "ok")

    def test_proyectos_con_dos_puntos_y_texto_en_la_misma_linea_es_una_seccion(self):
        self.assertIn("proyecto", [n for n, _ in reglas.secciones(self.CORTO.splitlines())])


class TestOferta(unittest.TestCase):
    OFERTA = "Buscamos junior con Node.js, TypeScript, SQL, Docker y React. Se valora inglés."

    def test_compara_con_la_oferta_sin_inventar_requisitos(self):
        informe = revisar(BUENO, oferta=self.OFERTA)
        oferta = informe.extra["oferta"]
        # los requisitos van en el orden en que los cita la oferta
        self.assertEqual(oferta["requisitos"], ["Node.js", "TypeScript", "SQL", "Docker", "React", "Inglés"])
        self.assertEqual(oferta["faltan"], ["Docker", "React"])
        self.assertEqual(oferta["reconocidos"], ["Node.js", "TypeScript", "SQL", "Inglés"])
        # SQL lo demuestra PostgreSQL (línea de proyecto); Node.js y TypeScript solo están nombrados; el inglés basta con nombrarlo
        self.assertEqual((oferta["demostrados"], oferta["nombrados"]), (["SQL", "Inglés"], ["Node.js", "TypeScript"]))
        self.assertEqual(oferta["encaje"], 50.0)
        self.assertEqual(regla(informe, "oferta").estado, "parcial")
        self.assertEqual(regla(informe, "oferta").fraccion, 0.5)
        self.assertEqual(regla(informe, "oferta").evidencia[:2], ["Falta en el CV: Docker (deseable)", "Falta en el CV: React (deseable)"])

    def test_sin_oferta_no_hay_regla_ni_datos_de_oferta(self):
        informe = revisar(BUENO)
        self.assertNotIn("cv.oferta", [h.id for h in informe.hallazgos])
        self.assertNotIn("oferta", informe.extra)

    def test_una_oferta_sin_tecnologias_no_cuenta(self):
        informe = revisar(BUENO, oferta="Buscamos a una persona con ganas de crecer en un equipo estupendo.")
        self.assertEqual(regla(informe, "oferta").estado, "no-aplica")
        self.assertEqual(informe.nota, revisar(BUENO).nota)

    def test_diccionario_distingue_java_de_javascript(self):
        self.assertEqual(datos.encontrar_tecnologias("JavaScript y Docker Compose"), ["JavaScript", "Docker"])
        self.assertEqual(datos.encontrar_tecnologias("Java 21"), ["Java"])

    def test_oferta_pegada_o_en_archivo(self):
        self.assertEqual(modulo_cv.leer_oferta(self.OFERTA), self.OFERTA)
        with self.assertRaises(modulo_cv.ErrorCV):
            modulo_cv.leer_oferta("oferta.txt")
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d, "oferta.txt")
            ruta.write_text("Java", encoding="utf-8")
            self.assertEqual(modulo_cv.leer_oferta(str(ruta)), "Java")


class TestEnlaces(unittest.TestCase):
    def test_sin_online_no_se_comprueba_ningun_enlace(self):
        self.assertNotIn("cv.enlaces", [h.id for h in revisar(BUENO).hallazgos])

    def test_con_online_los_rotos_fallan_y_los_que_responden_pasan(self):
        doc = Documento(BUENO, 1, "pdf")
        bien = modulo_cv.analizar(doc, "Lucia-Ramos-CV.pdf", sondeo=lambda url: "ok")
        self.assertEqual(regla(bien, "enlaces").estado, "ok")
        rotos = modulo_cv.analizar(doc, "Lucia-Ramos-CV.pdf", sondeo=lambda url: "HTTP 404")
        self.assertEqual(regla(rotos, "enlaces").estado, "falla")
        self.assertIn("HTTP 404", regla(rotos, "enlaces").detalle)
        self.assertLess(rotos.nota, bien.nota)


class TestLectura(unittest.TestCase):
    def test_lee_docx_con_vinetas_y_paginas(self):
        cuerpo = "".join(
            f"<w:p>{'<w:pPr><w:numPr/></w:pPr>' if ln.startswith('•') else ''}<w:r><w:t>{ln.lstrip('• ')}</w:t></w:r></w:p>"
            for ln in BUENO.splitlines()
        ).replace("<w:numPr/>", "<w:numPr></w:numPr>")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "Lucia-Ramos-CV.docx"
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("word/document.xml", f"<w:document><w:body>{cuerpo}</w:body></w:document>")
                z.writestr("docProps/app.xml", "<Properties><Pages>2</Pages></Properties>")
            doc = modulo_cv.leer(p)
        self.assertEqual(doc.paginas, 2)
        self.assertIn("• 24 tests y CI", doc.texto)
        self.assertEqual(regla(modulo_cv.analizar(doc, p.name), "una-pagina").estado, "falla")

    def test_docx_con_tablas_o_columnas_avisa_en_el_texto_plano(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "Lucia-Ramos-CV.docx"
            with zipfile.ZipFile(p, "w") as z:
                z.writestr("word/document.xml", "<w:document><w:body><w:tbl></w:tbl><w:p><w:r><w:t>" + BUENO.replace("\n", " ") + "</w:t></w:r></w:p></w:body></w:document>")
            doc = modulo_cv.leer(p)
        self.assertTrue(doc.tabla)
        self.assertEqual(regla(modulo_cv.analizar(doc, "Lucia-Ramos-CV.docx"), "texto-plano").estado, "parcial")

    def test_formato_no_admitido_y_archivo_inexistente(self):
        with self.assertRaises(modulo_cv.ErrorCV):
            modulo_cv.leer(Path("/no/existe.pdf"))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "cv.odt")
            p.write_text("x", encoding="utf-8")
            with self.assertRaises(modulo_cv.ErrorCV) as cm:
                modulo_cv.leer(p)
            self.assertIn(".pdf, .docx, .txt o .md", str(cm.exception))

    def test_pdf_sin_ningun_lector_dice_que_falta_y_como_conseguirlo(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "Lucia-Ramos-CV.pdf")
            p.write_bytes(b"%PDF-1.4\n")
            with mock.patch("shutil.which", return_value=None), mock.patch.dict(sys.modules, {"pypdf": None}):
                with self.assertRaises(modulo_cv.ErrorCV) as cm:
                    modulo_cv.leer(p)
        mensaje = str(cm.exception)
        for pista in ("pdftotext", "winget install", "scoop install", "brew install poppler", "apt install poppler-utils", "pip install pypdf", ".docx o .txt"):
            self.assertIn(pista, mensaje)

    def test_pdf_con_pypdf_cuando_no_hay_pdftotext(self):
        falso = types.ModuleType("pypdf")

        class Pagina:
            def extract_text(self, **kw):
                return BUENO

        class PdfReader:
            def __init__(self, ruta):
                self.pages = [Pagina()]

        falso.PdfReader = PdfReader
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "Lucia-Ramos-CV.pdf")
            p.write_bytes(b"%PDF-1.4\n")
            with mock.patch("shutil.which", return_value=None), mock.patch.dict(sys.modules, {"pypdf": falso}):
                doc = modulo_cv.leer(p)
        self.assertEqual((doc.paginas, doc.formato), (1, "pdf"))
        # Con pypdf se lee igual de bien: sin avisos que resten confianza.
        self.assertEqual(doc.avisos, [])
        self.assertIn("Lucía", doc.texto)


class TestComandoCV(unittest.TestCase):
    def ejecutar(self, *argv):
        salida, error = io.StringIO(), io.StringIO()
        with redirect_stdout(salida), redirect_stderr(error):
            codigo = cli.main(list(argv))
        return codigo, salida.getvalue(), error.getvalue()

    def test_escribe_informes_y_falla_con_min(self):
        with tempfile.TemporaryDirectory() as d:
            origen = Path(d) / "Pedro-Gomez-CV.txt"
            origen.write_text(MALO, encoding="utf-8")
            codigo, salida, error = self.ejecutar("cv", str(origen), "--html", str(Path(d) / "i.html"), "--json", str(Path(d) / "i.json"),
                                                  "--md", str(Path(d) / "i.md"), "--min", "80", "--sin-color")
            self.assertEqual(codigo, 1)
            self.assertIn("no llega al mínimo", error)
            datos_json = json.loads((Path(d) / "i.json").read_text(encoding="utf-8"))
            self.assertEqual((datos_json["herramienta"], datos_json["esquema"], datos_json["modulo"]), ("filtro-junior", 2, "cv"))
            self.assertIn("Tu siguiente paso", (Path(d) / "i.html").read_text(encoding="utf-8"))
            self.assertIn("## Tu siguiente paso", (Path(d) / "i.md").read_text(encoding="utf-8"))
            self.assertIn("Arregla esto primero", salida)

    def test_oferta_y_comparar(self):
        with tempfile.TemporaryDirectory() as d:
            origen = Path(d) / "Lucia-Ramos-CV.txt"
            origen.write_text(BUENO, encoding="utf-8")
            oferta = Path(d) / "oferta.txt"
            oferta.write_text("Node.js, Docker y React", encoding="utf-8")
            codigo, salida, _ = self.ejecutar("cv", str(origen), "--oferta", str(oferta), "--json", "-")
            self.assertEqual(codigo, 0)
            previo = json.loads(salida)
            self.assertEqual(previo["extra"]["oferta"]["faltan"], ["Docker", "React"])
            (Path(d) / "antes.json").write_text(salida, encoding="utf-8")
            codigo, salida, _ = self.ejecutar("cv", str(origen), "--oferta", str(oferta), "--sin-informe", "--sin-color",
                                              "--comparar", str(Path(d) / "antes.json"))
            self.assertEqual(codigo, 0)
            self.assertIn("Antes", salida)
            self.assertIn("No aparecen: Docker, React", salida)
            # un archivo que no es un JSON de esquema 2 se rechaza
            codigo, _, error = self.ejecutar("cv", str(origen), "--sin-informe", "--comparar", str(Path(d) / "antes.json").replace("antes", "no-existe"))
            self.assertEqual(codigo, 2)
            self.assertIn("esquema 2", error)

    def test_avisa_si_no_existe_el_archivo(self):
        codigo, _, error = self.ejecutar("cv", "/no/existe.pdf")
        self.assertEqual(codigo, 2)
        self.assertIn("No encuentro", error)

    def test_sin_lector_de_pdf_sale_con_2_y_explica(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "Lucia-Ramos-CV.pdf")
            p.write_bytes(b"%PDF-1.4\n")
            with mock.patch("shutil.which", return_value=None), mock.patch.dict(sys.modules, {"pypdf": None}):
                codigo, _, error = self.ejecutar("cv", str(p))
        self.assertEqual(codigo, 2)
        self.assertIn("brew install poppler", error)
        self.assertNotIn("Traceback", error)

    def test_h2_un_pdf_danado_sale_con_2_y_sin_el_texto_de_la_excepcion(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "cv-danado.pdf")
            p.write_bytes(b"%PDF-1.4\nbasura")
            codigo, _, error = self.ejecutar("cv", str(p))
        self.assertEqual(codigo, 2)
        self.assertIn("dañado", error)
        self.assertNotIn("Stream has ended", error)

    def test_online_usa_la_red_solo_si_se_pide(self):
        with tempfile.TemporaryDirectory() as d:
            origen = Path(d) / "Lucia-Ramos-CV.txt"
            origen.write_text(BUENO, encoding="utf-8")
            with mock.patch("filtro_junior.red.probe", return_value="HTTP 500") as sonda:
                _, salida, _ = self.ejecutar("cv", str(origen), "--json", "-")
                self.assertEqual(sonda.call_count, 0)
                self.assertNotIn("cv.enlaces", salida)
                _, salida, _ = self.ejecutar("cv", str(origen), "--json", "-", "--online")
                self.assertGreater(sonda.call_count, 0)
                self.assertIn("cv.enlaces", salida)

    def test_ayuda_con_ejemplos_y_opciones_comunes(self):
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
            cli.main(["cv", "--help"])
        self.assertEqual(cm.exception.code, 0)
        for opcion in ("--oferta", "--comparar", "--online", "--min", "--top", "--html", "--md", "--json", "--sin-informe", "--abrir", "--sin-color"):
            self.assertIn(opcion, salida.getvalue())
        self.assertIn("ejemplos:", salida.getvalue())


class TestOfertaCortaPegada(unittest.TestCase):
    def test_una_oferta_de_una_linea_corta_se_lee_como_texto(self):
        self.assertEqual("Junior Java Spring", modulo_cv.leer_oferta("Junior Java Spring"))
        self.assertEqual("Junior Java / Spring con CI/CD", modulo_cv.leer_oferta("Junior Java / Spring con CI/CD"))

    def test_una_ruta_mal_escrita_sigue_dando_error(self):
        for fuente in ("oferta", "oferta.txt", "carpeta/oferta", r"C:\mis\ofertas\oferta"):
            with self.subTest(fuente), self.assertRaises(modulo_cv.ErrorCV):
                modulo_cv.leer_oferta(fuente)


class TestPdfSinRuido(unittest.TestCase):
    def test_los_avisos_internos_de_pypdf_no_salen_por_la_terminal(self):
        import logging
        self.assertGreaterEqual(logging.getLogger("pypdf").level, logging.ERROR)


if __name__ == "__main__":
    unittest.main()
