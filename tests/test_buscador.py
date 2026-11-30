"""Buscador de ofertas (el motor de offerscan sin IA ni navegador), PDF del perfil de LinkedIn y texto oculto en PDF."""
import io
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from filtro_junior.modulos import buscador
from filtro_junior.modulos.buscador import motor, portales
from filtro_junior.modulos.cv import lectura
from filtro_junior.modulos.linkedin import lectura as lectura_linkedin
from filtro_junior.modulos.linkedin import pdf as pdf_linkedin
from filtro_junior.modulos.repo.repo import borrar_temporal

AHORA = datetime(2026, 10, 27, tzinfo=timezone.utc)


def tarjeta(ruta, titulo, empresa, lugar, modo, sueldo, fecha, resumen):
    return (f'<div class="p-3 border rounded mb-3 bg-white"><h3 class="fs-5"><a href="{ruta}" title="{titulo}">{titulo}</a></h3>'
            f'<a class="text-primary link-muted" href="/empresa">{empresa}</a>'
            f'<div class="col-12 col-lg-3 text-gray-700"><b>{lugar}</b><br>{modo}<br>{sueldo}<br>{fecha}</div>'
            f'<span class="hidden-md-down text-gray-800">{resumen}</span></div>')


LISTADO = "<html><body>" + tarjeta(
    "/desarrollador-java-junior/java-spring/rf-a1", "Desarrollador Java Junior", "Acme Software", "Madrid", "Híbrido",
    "22.000€ - 26.000€ b/a", "20/10/2026", "Buscamos programador junior con Java y Spring Boot. Sin experiencia previa. Mentor asignado.",
) + tarjeta(
    "/senior-java/java/rf-b2", "Senior Java Developer", "Beta Corp", "Madrid", "Presencial", "", "21/10/2026",
    "Más de 5 años de experiencia con Java, Kafka y microservicios.",
) + "</body></html>"
DETALLE = ('<html><script type="application/ld+json">{"@type": "JobPosting", "datePosted": "2024-01-01", '
           '"description": "<p>Buscamos una persona junior para nuestro equipo de backend con Java, Spring Boot y PostgreSQL. '
           'No pedimos experiencia previa: tendrás un mentor, formación los viernes y revisión de código en cada PR. '
           'Trabajarás en un producto con usuarios reales desde el primer mes, con tests y despliegue continuo.</p>"}</script></html>')
MANFRED = json.dumps([
    {"id": 101, "slug": "java-junior", "position": "Junior Java Developer", "company": {"name": "Gamma Labs"}, "locations": ["Madrid"],
     "remotePercentage": 100, "salaryFrom": 24000, "salaryTo": 30000, "currency": "€", "updatedAt": "2026-10-22T10:00:00Z", "status": "ACTIVE"},
    {"id": 102, "slug": "php", "position": "PHP Developer", "company": {"name": "Delta"}, "locations": ["Bilbao"], "status": "ACTIVE"},
])
HIMALAYAS = json.dumps({"jobs": [
    {"guid": "https://himalayas.app/companies/epsilon/jobs/junior-backend", "title": "Junior Backend Engineer (Java)", "companyName": "Epsilon",
     "pubDate": 1792800000, "seniority": ["Entry-level"], "minSalary": 30000, "maxSalary": 36000, "currency": "EUR",
     "locationRestrictions": ["Spain"], "description": "<p>Entry-level role working with Java and Spring Boot. Mentorship and pair programming.</p>"},
]})


class Red:
    """Sustituye a la red: devuelve la página que toca según la dirección y apunta lo que se ha pedido."""

    def __init__(self, fallan=()):
        self.pedidas = []
        self.fallan = fallan

    def __call__(self, url):
        self.pedidas.append(url)
        for trozo in self.fallan:
            if trozo in url:
                raise portales.ErrorPortal("no hay conexión")
        if "ofertas-trabajo" in url:
            return LISTADO
        if "getmanfred.com/api" in url:
            return MANFRED
        if "himalayas.app/jobs/api" in url:
            return HIMALAYAS
        return DETALLE


class TestPortales(unittest.TestCase):
    def test_tecnoempleo_lee_cada_tarjeta(self):
        ofertas, siguiente = portales.leer_tecnoempleo(LISTADO)
        self.assertIsNone(siguiente)
        self.assertEqual([o["titulo"] for o in ofertas], ["Desarrollador Java Junior", "Senior Java Developer"])
        a = ofertas[0]
        self.assertEqual((a["empresa"], a["ubicacion"], a["modalidad_texto"], a["publicada"]), ("Acme Software", "Madrid", "Híbrido", "20/10/2026"))
        self.assertEqual(a["url"], "https://www.tecnoempleo.com/desarrollador-java-junior/java-spring/rf-a1")
        self.assertIn("Mentor", a["descripcion"])

    def test_la_url_de_tecnoempleo_lleva_provincias_y_experiencia(self):
        url = portales.url_tecnoempleo("java", [255], False, 2)
        self.assertIn("te=java", url)
        self.assertIn("pr=,255,", url)
        self.assertIn("ex=,1,2,3,4,", url)
        self.assertIn("en_remoto", portales.url_tecnoempleo("java", [], True, 2))

    def test_manfred_y_himalayas(self):
        m = portales.leer_manfred(MANFRED)
        self.assertEqual(m[0]["modalidad_texto"], "remoto")
        self.assertEqual(m[0]["salario_texto"], "24000€ - 30000€ b/a")
        h = portales.leer_himalayas(HIMALAYAS)
        self.assertEqual(h[0]["empresa"], "Epsilon")
        self.assertTrue(h[0]["publicada"].startswith("2026-10-2"))
        with self.assertRaises(portales.ErrorPortal):
            portales.leer_manfred("<html>no es json</html>")

    def test_json_ld_de_la_pagina_de_una_oferta(self):
        d = portales.oferta_ld(DETALLE)
        self.assertEqual(d["publicada"], "2024-01-01")
        self.assertIn("mentor", d["descripcion"])


class TestMotor(unittest.TestCase):
    def test_salario_experiencia_modalidad_y_fecha(self):
        self.assertEqual(motor.salario("22.000€ - 26.000€ b/a"), (22000, 26000))
        self.assertEqual(motor.anios_de_experiencia("al menos 3 años de experiencia"), 3)
        self.assertEqual(motor.anios_de_experiencia("sin experiencia"), 0)
        self.assertEqual(motor.modalidad("100% remoto"), "remoto")
        self.assertEqual(motor.modalidad("Madrid"), "desconocida")
        self.assertEqual(motor.fecha("20/10/2026", AHORA).date().isoformat(), "2026-10-20")
        self.assertEqual(motor.fecha("hace 3 días", AHORA).date().isoformat(), "2026-10-24")

    def test_provincias_conocidas_remoto_y_desconocidas(self):
        self.assertEqual(motor.provincias_de(["Madrid", "Remoto", "Atlantis"]), (["Madrid"], True, ["Atlantis"]))

    def test_senior_se_descarta_y_junior_no(self):
        ofertas = [motor.normalizar(b, AHORA) for b in portales.leer_tecnoempleo(LISTADO)[0]]
        junior, senior = (motor.evaluar(o, ["Java", "Spring Boot"], ["Madrid"], AHORA) for o in ofertas)
        self.assertNotEqual(junior["cubo"], "descartada")
        self.assertIn("Java", junior["tus_tecnologias"])
        self.assertEqual(senior["cubo"], "descartada")
        self.assertTrue(senior["descarte"])

    def test_las_repetidas_se_quitan(self):
        o = motor.normalizar(portales.leer_tecnoempleo(LISTADO)[0][0], AHORA)
        copia = {**o, "id": "manfred:1", "portal": "manfred"}
        unicas, repetidas = motor.sin_repetidas([o, copia])
        self.assertEqual((len(unicas), repetidas), (1, 1))


class TestBuscar(unittest.TestCase):
    def buscar(self, red, ciudades=("Madrid", "Remoto")):
        pausas = []
        r = buscador.buscar(["Java", "Spring Boot"], list(ciudades), descargar=red, dormir=pausas.append, ahora=AHORA)
        return r, pausas

    def test_busca_en_los_tres_portales_y_agrupa_por_empresa(self):
        r, pausas = self.buscar(Red())
        self.assertEqual({k: v["error"] for k, v in r["por_portal"].items()}, {"tecnoempleo": "", "manfred": "", "himalayas": ""})
        self.assertTrue(pausas, "debe esperar entre peticiones para no saturar los portales")
        titulos = {o["titulo"]: o for o in r["ofertas"]}
        self.assertNotIn("PHP Developer", titulos)                       # Manfred: solo las que mencionan tu stack
        self.assertEqual(titulos["Senior Java Developer"]["cubo"], "descartada")
        self.assertNotEqual(titulos["Desarrollador Java Junior"]["cubo"], "descartada")
        self.assertIn("Acme Software", [e["empresa"] for e in r["empresas"]])
        self.assertNotIn("Beta Corp", [e["empresa"] for e in r["empresas"]])   # sin ofertas válidas no es empresa para ti
        self.assertIn("para ti", r["resumen"])

    def test_la_fecha_del_listado_manda_sobre_la_de_la_pagina(self):
        r, _ = self.buscar(Red())
        junior = next(o for o in r["ofertas"] if o["titulo"] == "Desarrollador Java Junior")
        self.assertEqual(junior["publicada"], "2026-10-20")
        self.assertIn("formación los viernes", junior["descripcion"])     # se leyó la oferta completa

    def test_un_portal_que_falla_no_para_a_los_demas(self):
        r, _ = self.buscar(Red(fallan=("getmanfred",)))
        self.assertIn("Manfred", r["por_portal"]["manfred"]["error"])
        self.assertEqual(r["por_portal"]["tecnoempleo"]["error"], "")
        self.assertTrue(r["ofertas"])

    def test_sin_remoto_no_pregunta_a_himalayas(self):
        red = Red()
        r, _ = self.buscar(red, ciudades=("Madrid",))
        self.assertNotIn("himalayas", r["por_portal"])
        self.assertFalse(any("himalayas" in u for u in red.pedidas))

    def test_texto_para_guardar_empieza_por_titulo_y_empresa(self):
        r, _ = self.buscar(Red())
        o = next(o for o in r["ofertas"] if o["titulo"] == "Desarrollador Java Junior")
        texto = buscador.texto_para_guardar(o)
        self.assertTrue(texto.startswith("Desarrollador Java Junior · Acme Software\n"))
        self.assertIn(o["url"], texto)


LINKEDIN_PDF = """Contactar
ana@example.com
www.linkedin.com/in/ana-garcia-dev
(LinkedIn)
ana-garcia.dev (Portfolio)
Aptitudes principales
Spring Boot
Java
Languages
Inglés (Professional Working)
Certifications
AWS Cloud Practitioner
Ana García López
Desarrolladora backend junior | Java y Spring Boot | API de reservas con 40 tests
Valencia, Comunidad Valenciana, España
Extracto
Terminé DAW en 2024. He construido PistaLibre, una API de reservas en Spring Boot con tests y CI.
Experiencia
Acme Software
Desarrolladora en prácticas
marzo de 2024 - junio de 2024 (4 meses)
Valencia, España
Desarrollé endpoints REST y añadí 30 tests de integración.
Página 1 de 2
Supermercados Sol
2 años 1 mes
Reponedora
2021 - 2023 (2 años)
Atendí a clientes y organicé el almacén.
Educación
IES Serra Perenxisa
Técnico Superior en Desarrollo de Aplicaciones Web, Informática · (2022 - 2024)
"""


class TestLinkedInPDF(unittest.TestCase):
    def test_saca_perfil_puestos_formacion_y_enlaces(self):
        t = pdf_linkedin.leer_texto(LINKEDIN_PDF)
        perfil = t["Profile.csv"][0]
        self.assertEqual((perfil["first name"], perfil["last name"]), ("Ana", "García López"))
        self.assertTrue(perfil["headline"].startswith("Desarrolladora backend junior"))
        self.assertEqual(perfil["geo location"], "Valencia, Comunidad Valenciana, España")
        self.assertIn("PistaLibre", perfil["summary"])
        self.assertIn("PORTFOLIO:https://ana-garcia.dev", perfil["websites"])
        self.assertNotIn("example.com", perfil["websites"])                 # el correo no es una web
        puestos = t["Positions.csv"]
        self.assertEqual([(p["company name"], p["title"]) for p in puestos],
                         [("Acme Software", "Desarrolladora en prácticas"), ("Supermercados Sol", "Reponedora")])
        self.assertEqual(puestos[0]["location"], "Valencia, España")
        self.assertNotIn("Supermercados", puestos[0]["description"])
        self.assertEqual(t["Education.csv"][0]["school name"], "IES Serra Perenxisa")
        self.assertEqual((t["Education.csv"][0]["start date"], t["Education.csv"][0]["end date"]), ("2022", "2024"))
        self.assertEqual(t["Languages.csv"][0], {"name": "Inglés", "proficiency": "Professional Working"})

    def test_un_pdf_que_no_es_de_linkedin_se_rechaza(self):
        with self.assertRaises(lectura_linkedin.ErrorLinkedIn):
            pdf_linkedin.leer_texto("Factura 2026\nTotal 120 €\n")
        with self.assertRaises(lectura_linkedin.ErrorLinkedIn):
            pdf_linkedin.guardar_pdf(b"PK\x03\x04no", Path("."))

    def test_sin_lector_de_pdf_el_mensaje_no_lleva_comandos(self):
        import sys
        from unittest import mock
        with mock.patch("shutil.which", return_value=None), mock.patch.dict(sys.modules, {"pypdf": None}):
            with self.assertRaises(lectura_linkedin.ErrorLinkedIn) as r:
                pdf_linkedin.texto_del_pdf(b"%PDF-1.4")
        self.assertIn("no puede leer PDF", str(r.exception))
        self.assertNotIn("pip", str(r.exception))

    def test_lee_el_pdf_con_pdftotext_si_esta_instalado(self):
        from unittest import mock
        with mock.patch("shutil.which", return_value="/usr/bin/pdftotext"), mock.patch("subprocess.run") as ejecutar:
            ejecutar.return_value.stdout = "Extracto\nHola".encode("utf-8")
            self.assertEqual(pdf_linkedin.texto_del_pdf(b"%PDF-1.4"), "Extracto\nHola")

    def test_guarda_csv_que_entiende_la_revision_y_marca_el_origen(self):
        import tempfile
        from unittest import mock
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(tmp))
        (tmp / "Skills.csv").write_text("Name\nJava\n", encoding="utf-8")       # restos de un export anterior: fuera
        with mock.patch.object(pdf_linkedin, "texto_del_pdf", return_value=LINKEDIN_PDF):
            escritos = pdf_linkedin.guardar_pdf(b"%PDF-1.4 falso", tmp)
        self.assertIn("Profile.csv", escritos)
        self.assertFalse((tmp / "Skills.csv").exists())
        self.assertTrue(pdf_linkedin.es_del_pdf(tmp))
        self.assertTrue(lectura_linkedin.hay_export(tmp))
        self.assertIn("First Name", (tmp / "Profile.csv").read_text(encoding="utf-8").splitlines()[0])


def pdf_de(contenido: bytes) -> bytes:
    objetos = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
               b"<< /Length %d >>\nstream\n" % len(contenido) + contenido + b"\nendstream",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    salida, posiciones = b"%PDF-1.4\n", []
    for i, o in enumerate(objetos, 1):
        posiciones.append(len(salida))
        salida += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(salida)
    salida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1) + b"".join(b"%010d 00000 n \n" % p for p in posiciones)
    return salida + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objetos) + 1, xref)


class TestTextoOcultoPDF(unittest.TestCase):
    def setUp(self):
        try:
            from pypdf import PdfReader
        except ImportError:
            self.skipTest("pypdf no está instalado (pip install -e .[pdf])")
        self.PdfReader = PdfReader

    def ocultos(self, contenido):
        return lectura.texto_oculto_pdf(self.PdfReader(io.BytesIO(pdf_de(contenido))))

    def test_blanco_diminuto_e_invisible(self):
        hallados = self.ocultos(b"BT /F1 12 Tf 0 0 0 rg 72 760 Td (Ana Garcia Desarrolladora) Tj ET\n"
                                b"BT /F1 12 Tf 1 1 1 rg 72 740 Td (java java kubernetes) Tj ET\n"
                                b"BT /F1 2 Tf 0 0 0 rg 72 700 Td (letra diminuta) Tj ET\n"
                                b"BT 3 Tr /F1 12 Tf 72 680 Td (invisible modo tres) Tj ET\n")
        texto = " | ".join(hallados)
        self.assertIn("texto en blanco", texto)
        self.assertIn("kubernetes", texto)
        self.assertIn("letra de 2 pt", texto)
        self.assertIn("texto invisible", texto)
        self.assertNotIn("Ana Garcia", texto)

    def test_blanco_sobre_un_fondo_de_color_no_es_oculto(self):
        self.assertEqual(self.ocultos(b"q 0.1 0.2 0.5 rg 0 0 300 300 re f Q\nBT /F1 12 Tf 1 1 1 rg 20 100 Td (blanco sobre azul) Tj ET\n"), [])

    def test_las_plantillas_del_kit_no_dan_falsa_alarma(self):
        for pdf in sorted((Path(__file__).resolve().parents[1] / "plantillas").glob("*.pdf")):
            self.assertEqual(lectura.texto_oculto_pdf(self.PdfReader(str(pdf))), [], pdf.name)


if __name__ == "__main__":
    unittest.main()
