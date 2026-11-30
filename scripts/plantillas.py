"""Genera las plantillas de CV de `plantillas/` (Word, PDF y LaTeX) desde una sola fuente, sin librerías de fuera.

    python scripts/plantillas.py            # escribe los .docx, .pdf y .tex en plantillas/

Cada CV es una columna, con texto real (nada de tablas, cuadros de texto ni imágenes), títulos de sección estándar y los
enlaces escritos enteros: lo que lee bien un sistema de selección (ATS) y una persona en 20 segundos.
El PDF usa Helvetica (una de las 14 fuentes estándar de PDF, que todo lector tiene) con WinAnsiEncoding.
"""

from __future__ import annotations

import re
import sys
import unicodedata
import zipfile
import zlib
from pathlib import Path
from typing import Dict, List, Tuple
from xml.sax.saxutils import escape

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "plantillas"

# ---------------------------------------------------------------------------
# Contenido. Bloques de cada sección:
#   ("texto", "…")                               párrafo
#   ("entrada", "Título", "detalle · fechas", ["viñeta", …])
#   ("datos", [("Etiqueta", "valor"), …])        líneas «Etiqueta: valor»
#   ("lineas", ["…", …])                         líneas sueltas
CVS: List[Dict] = [
    {
        "archivo": "Nombre-Apellido-CV-FP",
        "idioma": "es",
        "nombre": "Nombre Apellido",
        "titular": "Desarrollador web junior · Java, Spring Boot y Angular",
        "contacto": ["Ciudad (presencial, híbrido o remoto)", "nombre.apellido@email.com", "+34 600 000 000",
                     "linkedin.com/in/tu-usuario", "github.com/tu-usuario"],
        "secciones": [
            ("PERFIL", [("texto",
                "Desarrollador web titulado en DAW, con 3 meses de prácticas en una consultora. Construyo aplicaciones con Spring Boot "
                "y Angular a partir de una spec, con tests en cada cambio y revisando el código que propone la IA antes de integrarlo. "
                "Busco mi primer puesto en un equipo de producto o de consultoría donde las revisiones de código sean parte del día a día.")]),
            ("PROYECTOS DESTACADOS", [
                ("entrada", "PistaLibre", "reservas de pistas deportivas · demo: tu-proyecto.onrender.com · github.com/tu-usuario/pistalibre", [
                    "Stack: Java 21, Spring Boot 3, Angular 18, PostgreSQL y Docker.",
                    "Definí 4 specs con criterios de aceptación antes de escribir código; cada una se cerró con un PR revisado.",
                    "24 tests (JUnit y Testcontainers) en GitHub Actions en cada PR: la rama principal no acepta cambios sin pasarlos.",
                    "Una restricción de PostgreSQL impide las reservas solapadas; documenté la decisión en un ADR.",
                ]),
                ("entrada", "Gastos de Piso", "reparto de gastos entre compañeros · github.com/tu-usuario/gastos-piso", [
                    "API REST con 9 endpoints documentados con OpenAPI y validación de cada entrada.",
                    "Lo usan 4 personas desde enero de 2026; sus 3 peticiones de mejora están resueltas en los issues.",
                ]),
            ]),
            ("HABILIDADES TÉCNICAS", [("datos", [
                ("Lenguajes", "Java, TypeScript, SQL, HTML y CSS"),
                ("Backend", "Spring Boot, Spring Data JPA, API REST, PostgreSQL y MySQL"),
                ("Frontend", "Angular, RxJS y formularios reactivos"),
                ("Calidad y despliegue", "JUnit, Mockito, Testcontainers, Git, GitHub Actions y Docker"),
                ("Forma de trabajar", "specs con criterios de aceptación · PR pequeños · revisión del código generado por IA"),
            ])]),
            ("EXPERIENCIA", [
                ("entrada", "Desarrollador en prácticas (FCT)", "Nombre de la empresa, Ciudad · mar. 2026 – jun. 2026", [
                    "Corregí 6 incidencias en una aplicación interna en Java y añadí tests a cada módulo que toqué.",
                    "Automaticé la carga de un informe semanal: de 2 horas a 5 minutos.",
                ]),
                ("entrada", "Dependiente, fines de semana", "Nombre del comercio · 2022 – 2025", [
                    "Atendí a clientes en hora punta y formé a 3 compañeros nuevos en caja y almacén.",
                ]),
            ]),
            ("FORMACIÓN", [("lineas", [
                "CFGS Desarrollo de Aplicaciones Web · Nombre del centro · 2024 – 2026",
                "Bachillerato de Ciencias · Nombre del instituto · 2022 – 2024",
            ])]),
            ("CERTIFICACIONES Y CURSOS", [("lineas", [
                "Curso de Spring Boot y testing (40 h) · Plataforma o centro · 2025",
            ])]),
            ("IDIOMAS", [("lineas", ["Español nativo · Inglés B2 (lectura técnica fluida, conversación en reuniones)"])]),
        ],
    },
    {
        "archivo": "Nombre-Apellido-CV-grado",
        "idioma": "es",
        "nombre": "Nombre Apellido",
        "titular": "Ingeniera de software junior · Python, Django y PostgreSQL",
        "contacto": ["Ciudad (presencial, híbrido o remoto)", "nombre.apellido@email.com", "+34 600 000 000",
                     "linkedin.com/in/tu-usuario", "github.com/tu-usuario"],
        "secciones": [
            ("PERFIL", [("texto",
                "Graduada en Ingeniería Informática. Mi TFG está desplegado y lo usa una asociación real: ahí aprendí a escribir una spec, "
                "a medir antes de optimizar y a dejar decisiones por escrito. Trabajo con tests desde el primer commit y reviso cada "
                "propuesta de la IA como revisaría la de un compañero. Busco un equipo de backend o de datos con buenas prácticas.")]),
            ("PROYECTOS DESTACADOS", [
                ("entrada", "Banco de Tiempo (TFG, matrícula de honor)", "demo: tu-proyecto.onrender.com · github.com/tu-usuario/banco-tiempo", [
                    "Hecho con Python 3.12, Django 5, PostgreSQL, Docker y GitHub Actions; la rama principal solo acepta PR revisados.",
                    "58 tests con pytest y un 87 % de cobertura; el CI bloquea los PR que bajan de 80 %.",
                    "Reduje de 1,8 s a 220 ms la búsqueda de servicios con índices y una consulta reescrita (medido con EXPLAIN).",
                    "La usan 120 socios de una asociación vecinal desde octubre de 2025.",
                ]),
                ("entrada", "Analizador de horarios", "github.com/tu-usuario/horarios", [
                    "Script en Python que detecta solapes en 300 horarios de la facultad; lo adoptó la delegación de estudiantes.",
                ]),
            ]),
            ("HABILIDADES TÉCNICAS", [("datos", [
                ("Lenguajes", "Python, SQL, Java y JavaScript"),
                ("Backend y datos", "Django, FastAPI, PostgreSQL, pandas y API REST"),
                ("Calidad y despliegue", "pytest, Git, GitHub Actions, Docker y Linux"),
                ("Forma de trabajar", "specs y ADR · tests desde el primer commit · revisión del código generado por IA"),
            ])]),
            ("EXPERIENCIA", [
                ("entrada", "Becaria de investigación", "Departamento de la universidad · sept. 2024 – jun. 2025", [
                    "Migré 4 scripts de análisis de R a Python con tests; el tiempo de cálculo bajó un 60 %.",
                ]),
                ("entrada", "Profesora particular de matemáticas", "Por cuenta propia · 2021 – 2024", [
                    "Preparé a 12 alumnos de bachillerato para la PAU con ejercicios en Python; 10 aprobaron con más de 7.",
                ]),
            ]),
            ("FORMACIÓN", [("lineas", [
                "Grado en Ingeniería Informática · Nombre de la universidad · 2021 – 2025",
                "Erasmus en Nombre de la universidad europea · 2023 – 2024",
            ])]),
            ("CERTIFICACIONES Y CURSOS", [("lineas", ["AWS Certified Cloud Practitioner · 2025"])]),
            ("IDIOMAS", [("lineas", ["Español nativo · Inglés C1 (Cambridge Advanced) · Italiano B1"])]),
        ],
    },
    {
        "archivo": "Nombre-Apellido-CV-bootcamp",
        "idioma": "es",
        "nombre": "Nombre Apellido",
        "titular": "Desarrolladora full stack junior · React, Node.js y TypeScript",
        "contacto": ["Ciudad (presencial, híbrido o remoto)", "nombre.apellido@email.com", "+34 600 000 000",
                     "linkedin.com/in/tu-usuario", "github.com/tu-usuario"],
        "secciones": [
            ("PERFIL", [("texto",
                "Desarrolladora full stack después de 4 años en atención al cliente. De esa etapa traigo entender el problema del usuario "
                "antes de programar y explicarlo sin jerga. Construyo con React y Node.js a partir de una spec, con tests y revisión del "
                "código que propone la IA. Busco un equipo de producto donde hablar con usuarios forme parte del trabajo.")]),
            ("PROYECTOS DESTACADOS", [
                ("entrada", "Turnos Claros", "turnos de tienda sin hojas de cálculo · demo: tu-proyecto.vercel.app · github.com/tu-usuario/turnos", [
                    "Stack: React 19, TypeScript, Node.js con Express, PostgreSQL y Playwright.",
                    "Nació de las quejas de 3 encargados de tienda: escribí la spec con ellos y validé cada versión en 2 rondas.",
                    "32 tests (Vitest y Playwright) en CI; el despliegue a Vercel solo ocurre con todo en verde.",
                    "Elegí PostgreSQL frente a MongoDB por las reglas entre turnos; está explicado en un ADR del repo.",
                ]),
                ("entrada", "Proyecto final del bootcamp", "app de recetas por ingredientes · github.com/tu-usuario/recetas", [
                    "Equipo de 4 personas con Scrum en 3 sprints; me encargué de la API y de su documentación con OpenAPI.",
                ]),
            ]),
            ("HABILIDADES TÉCNICAS", [("datos", [
                ("Lenguajes", "TypeScript, JavaScript, SQL, HTML y CSS"),
                ("Frontend", "React, Next.js, Tailwind CSS y accesibilidad básica (WCAG)"),
                ("Backend", "Node.js, Express, PostgreSQL y API REST"),
                ("Calidad y despliegue", "Vitest, Playwright, Git, GitHub Actions y Vercel"),
            ])]),
            ("EXPERIENCIA", [
                ("entrada", "Bootcamp de desarrollo full stack", "Nombre del bootcamp · 2025 (600 h)", [
                    "Entregué 9 proyectos con revisión de código semanal de un mentor.",
                ]),
                ("entrada", "Atención al cliente, responsable de turno", "Nombre de la empresa, Ciudad · 2021 – 2025", [
                    "Coordiné a 6 personas por turno y reduje las reclamaciones repetidas un 30 % con una guía de respuestas.",
                    "Propuse y documenté el paso de las incidencias a una hoja compartida que usa hoy toda la tienda.",
                ]),
            ]),
            ("FORMACIÓN", [("lineas", [
                "Bootcamp de desarrollo full stack · Nombre del bootcamp · 2025",
                "Grado en Administración y Dirección de Empresas · Nombre de la universidad · 2016 – 2020",
            ])]),
            ("IDIOMAS", [("lineas", ["Español nativo · Inglés B2 (atención a clientes en inglés durante 4 años)"])]),
        ],
    },
    {
        "archivo": "First-Last-CV-english",
        "idioma": "en",
        "nombre": "First Last",
        "titular": "Junior backend developer · Java, Spring Boot and PostgreSQL",
        "contacto": ["City, Spain (on-site, hybrid or remote)", "first.last@email.com", "+34 600 000 000",
                     "linkedin.com/in/your-user", "github.com/your-user"],
        "secciones": [
            ("PROFILE", [("texto",
                "Junior developer with a vocational degree in web development and a 3-month internship at a consultancy. I build "
                "Spring Boot services from a written spec, with tests on every change, and I review every AI-generated change before "
                "merging it. Looking for my first role in an international product team.")]),
            ("PROJECTS", [
                ("entrada", "PistaLibre", "sports court booking · demo: your-project.onrender.com · github.com/your-user/pistalibre", [
                    "Built with Java 21, Spring Boot 3, Angular 18, PostgreSQL and Docker; the main branch only accepts reviewed pull requests.",
                    "Wrote 4 specs with acceptance criteria before coding; each one closed with a reviewed pull request.",
                    "24 tests (JUnit and Testcontainers) run in GitHub Actions on every pull request.",
                    "A PostgreSQL constraint prevents overlapping bookings; the decision is documented in an ADR.",
                ]),
                ("entrada", "Shared Expenses", "expense splitting for flatmates · github.com/your-user/shared-expenses", [
                    "REST API with 9 endpoints documented with OpenAPI; used by 4 people since January 2026.",
                ]),
            ]),
            ("SKILLS", [("datos", [
                ("Languages", "Java, TypeScript, SQL, HTML and CSS"),
                ("Backend", "Spring Boot, Spring Data JPA, REST APIs, PostgreSQL and MySQL"),
                ("Quality and delivery", "JUnit, Mockito, Testcontainers, Git, GitHub Actions and Docker"),
                ("Ways of working", "specs with acceptance criteria · small pull requests · review of AI-generated code"),
            ])]),
            ("EXPERIENCE", [
                ("entrada", "Software developer intern", "Company name, City · Mar 2026 – Jun 2026", [
                    "Fixed 6 bugs in an internal Java application and added tests to every module I changed.",
                    "Automated the weekly report with a Python script: it went from 2 hours to 5 minutes.",
                ]),
                ("entrada", "Weekend shop assistant", "Shop name · 2022 – 2025", [
                    "Served 40 customers per shift at peak hours and trained 3 colleagues on the till.",
                ]),
            ]),
            ("EDUCATION", [("lineas", ["Higher Vocational Degree in Web Application Development (CFGS DAW) · School name · 2024 – 2026"])]),
            ("LANGUAGES", [("lineas", ["Spanish: native · English: B2 (Cambridge First), daily technical reading"])]),
        ],
    },
]

PETROLEO = (0.098, 0.227, 0.267)        # #193A44: títulos y reglas; el texto, casi negro
TEXTO = (0.13, 0.13, 0.13)
URL = re.compile(r"(?:[a-z0-9-]+\.)+(?:com|es|io|dev|app)(?:/[\w./-]*)?", re.I)


# ---------------------------------------------------------------------------
# Word (.docx): WordprocessingML a mano, con los estilos de Word (Title, Heading1…) para que el panel de navegación y los ATS los reconozcan
def _run(texto: str, negrita: bool = False, cursiva: bool = False) -> str:
    props = ("<w:b/>" if negrita else "") + ("<w:i/>" if cursiva else "")
    return f'<w:r>{"<w:rPr>" + props + "</w:rPr>" if props else ""}<w:t xml:space="preserve">{escape(texto)}</w:t></w:r>'


def _con_enlaces(texto: str, enlaces: List[str], negrita: bool = False) -> str:
    """El texto con cada dirección web convertida en hipervínculo (el texto sigue siendo la dirección entera)."""
    salida, pos = [], 0
    for m in URL.finditer(texto):
        if "@" in texto[max(0, m.start() - 1):m.start() + 1]:
            continue
        salida.append(_run(texto[pos:m.start()], negrita))
        enlaces.append("https://" + m.group(0))
        salida.append(f'<w:hyperlink r:id="rIdEnlace{len(enlaces)}" w:history="1"><w:r><w:rPr><w:rStyle w:val="Hyperlink"/>'
                      f'{"<w:b/>" if negrita else ""}</w:rPr><w:t xml:space="preserve">{escape(m.group(0))}</w:t></w:r></w:hyperlink>')
        pos = m.end()
    salida.append(_run(texto[pos:], negrita))
    return "".join(s for s in salida if 'xml:space="preserve"></w:t>' not in s)


def _p(estilo: str, contenido: str, vineta: bool = False) -> str:
    num = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>' if vineta else ""
    return f'<w:p><w:pPr><w:pStyle w:val="{estilo}"/>{num}</w:pPr>{contenido}</w:p>'


def documento_docx(cv: Dict) -> Tuple[str, List[str]]:
    enlaces: List[str] = []
    partes = [_p("Title", _run(cv["nombre"])), _p("Subtitle", _run(cv["titular"])),
              _p("Contacto", _con_enlaces(" · ".join(cv["contacto"]), enlaces))]
    for titulo, bloques in cv["secciones"]:
        partes.append(_p("Heading1", _run(titulo)))
        for b in bloques:
            if b[0] == "texto":
                partes.append(_p("Normal", _run(b[1])))
            elif b[0] == "entrada":
                partes.append(_p("Entrada", _run(b[1], negrita=True) + _con_enlaces(" · " + b[2], enlaces)))
                partes += [_p("ListBullet", _con_enlaces(v, enlaces), vineta=True) for v in b[3]]
            elif b[0] == "datos":
                partes += [_p("Dato", _run(etq + ": ", negrita=True) + _run(valor)) for etq, valor in b[1]]
            elif b[0] == "lineas":
                partes += [_p("Dato", _con_enlaces(ln, enlaces)) for ln in b[1]]
    # A4 con márgenes de 1,8 cm (1020 twips) a los lados y 1,5 cm arriba y abajo
    seccion = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="850" w:right="1020" w:bottom="850" w:left="1020" '
               'w:header="0" w:footer="0" w:gutter="0"/><w:cols w:space="708"/></w:sectPr>')
    xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
           'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
           f'<w:body>{"".join(partes)}{seccion}</w:body></w:document>')
    return xml, enlaces


def _estilo(id_: str, nombre: str, ppr: str, rpr: str, base: str = "Normal", tipo: str = "paragraph") -> str:
    return (f'<w:style w:type="{tipo}" w:styleId="{id_}"><w:name w:val="{nombre}"/>'
            f'{"<w:basedOn w:val=" + chr(34) + base + chr(34) + "/>" if base else ""}<w:qFormat/>'
            f'<w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>')


ESTILOS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri" w:eastAsia="Calibri"/>'
    '<w:color w:val="222222"/><w:sz w:val="20"/><w:szCs w:val="20"/><w:lang w:val="es-ES"/></w:rPr></w:rPrDefault>'
    '<w:pPrDefault><w:pPr><w:spacing w:after="40" w:line="259" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
    + _estilo("Normal", "Normal", "", "", base="")
    + _estilo("Title", "Title", '<w:spacing w:after="0"/>', '<w:b/><w:color w:val="193A44"/><w:sz w:val="40"/><w:szCs w:val="40"/>')
    + _estilo("Subtitle", "Subtitle", '<w:spacing w:after="20"/>', '<w:color w:val="193A44"/><w:sz w:val="23"/><w:szCs w:val="23"/>')
    + _estilo("Contacto", "Contacto", '<w:spacing w:after="60"/>', '<w:sz w:val="19"/><w:szCs w:val="19"/>')
    + _estilo("Heading1", "heading 1",
              '<w:keepNext/><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="193A44"/></w:pBdr>'
              '<w:spacing w:before="180" w:after="60"/><w:outlineLvl w:val="0"/>',
              '<w:b/><w:color w:val="193A44"/><w:spacing w:val="10"/><w:sz w:val="21"/><w:szCs w:val="21"/>')
    + _estilo("Entrada", "Entrada", '<w:keepNext/><w:spacing w:before="80" w:after="20"/>', "")
    + _estilo("ListBullet", "List Bullet", '<w:spacing w:after="20"/><w:ind w:left="300" w:hanging="200"/>', "")
    + _estilo("Dato", "Dato", '<w:spacing w:after="20"/>', "")
    + '<w:style w:type="character" w:styleId="Hyperlink"><w:name w:val="Hyperlink"/><w:rPr><w:color w:val="1F4E8C"/></w:rPr></w:style>'
    + "</w:styles>"
)
NUMERACION = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="singleLevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/>'
    '<w:numFmt w:val="bullet"/><w:lvlText w:val="•"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="300" w:hanging="200"/></w:pPr>'
    '<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/></w:rPr></w:lvl></w:abstractNum>'
    '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num></w:numbering>'
)


def escribir_docx(cv: Dict, ruta: Path) -> Path:
    xml, enlaces = documento_docx(cv)
    fecha = "2026-01-01T00:00:00Z"   # fija: el .docx sale idéntico en cada generación
    rels_doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rIdEstilos" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                '<Relationship Id="rIdNumeracion" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering" Target="numbering.xml"/>'
                + "".join(f'<Relationship Id="rIdEnlace{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
                          f'Target="{escape(u)}" TargetMode="External"/>' for i, u in enumerate(enlaces, 1))
                + "</Relationships>")
    archivos = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
            '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
            '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
            "</Types>"),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
            "</Relationships>"),
        "word/document.xml": xml,
        "word/styles.xml": ESTILOS,
        "word/numbering.xml": NUMERACION,
        "word/_rels/document.xml.rels": rels_doc,
        "docProps/core.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f"<dc:title>CV · {escape(cv['nombre'])}</dc:title><dc:creator>{escape(cv['nombre'])}</dc:creator>"
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{fecha}</dcterms:created>'
            f'<dcterms:modified xsi:type="dcterms:W3CDTF">{fecha}</dcterms:modified></cp:coreProperties>'),
        "docProps/app.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
            "<Application>Filtro Junior</Application><Pages>1</Pages></Properties>"),
    }
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, contenido in archivos.items():
            info = zipfile.ZipInfo(nombre, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, contenido.encode("utf-8"))
    return ruta


# ---------------------------------------------------------------------------
# PDF: una página A4 con Helvetica. Anchos de glifo (en milésimas de em) de las métricas AFM de Adobe.
_ANCHOS = {
    "Helvetica": (
        "278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 278 278 584 584 584 556 "
        "1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778 667 778 722 667 611 722 667 944 667 667 611 278 278 278 469 556 "
        "333 556 556 500 556 556 278 556 556 222 222 500 222 833 556 556 556 556 333 500 278 556 500 722 500 500 500 334 260 334 584"),
    "Helvetica-Bold": (
        "278 333 474 556 556 889 722 238 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 333 333 584 584 584 611 "
        "975 722 722 722 722 667 611 778 722 278 556 722 611 833 722 778 667 778 722 667 611 722 667 944 667 667 611 333 278 333 584 556 "
        "333 556 611 556 611 556 333 611 611 278 278 556 278 889 611 611 611 611 389 556 333 611 556 778 556 556 500 389 280 389 584"),
}
ANCHOS = {f: {chr(32 + i): int(w) for i, w in enumerate(v.split())} for f, v in _ANCHOS.items()}
_ESPECIALES = {"·": 278, "•": 350, "–": 556, "—": 1000, "€": 556, "’": 222, "“": 333, "”": 333, "¿": 611, "¡": 333, "º": 365, "ª": 370}
FUENTES = {"Helvetica": "F1", "Helvetica-Bold": "F2", "Helvetica-Oblique": "F3"}


def ancho(texto: str, fuente: str, tam: float) -> float:
    tabla = ANCHOS["Helvetica-Bold" if "Bold" in fuente else "Helvetica"]
    total = 0
    for ch in texto:
        if ch in tabla:
            total += tabla[ch]
        elif ch in _ESPECIALES:
            total += _ESPECIALES[ch]
        else:
            base = re.sub(r"[̀-ͯ]", "", unicodedata.normalize("NFD", ch))[:1]
            total += tabla.get(base, 556)
    return total * tam / 1000


def _pdf_texto(texto: str) -> str:
    crudo = texto.encode("cp1252")
    return "(" + crudo.decode("latin-1").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"


class Pagina:
    """Escribe en una página A4 de arriba abajo, partiendo las líneas por palabras."""

    def __init__(self) -> None:
        self.ops: List[str] = []
        self.enlaces: List[Tuple[float, float, float, float, str]] = []
        self.izq, self.der, self.y = 51.0, 595.0 - 51.0, 842.0 - 46.0

    def color(self, rgb: Tuple[float, float, float]) -> None:
        self.ops.append("%.3f %.3f %.3f rg" % rgb)

    def bajar(self, puntos: float) -> None:
        self.y -= puntos
        if self.y < 40:
            raise ValueError("El CV no cabe en una página: recorta el contenido.")

    def parrafo(self, trozos: List[Tuple[str, str]], tam: float, interlinea: float, sangria: float = 0.0, primera: str = "") -> None:
        """`trozos` = [(texto, fuente)]. `primera` se escribe antes de la primera línea (la viñeta) y las demás se alinean tras ella."""
        palabras: List[Tuple[str, str]] = []
        for texto, fuente in trozos:
            if palabras and texto[:1].isspace():   # el espacio que separa dos trozos va con la palabra anterior
                palabras[-1] = (palabras[-1][0] + " ", palabras[-1][1])
            for w in re.findall(r"\S+\s*", texto):
                palabras.append((w, fuente))
        x0 = self.izq + sangria
        dentro = ancho(primera, "Helvetica", tam)
        lineas: List[List[Tuple[str, str]]] = [[]]
        usado = 0.0
        for w, f in palabras:
            a = ancho(w.rstrip(), f, tam)
            if lineas[-1] and usado + a > self.der - x0 - dentro:
                lineas.append([])
                usado = 0.0
            lineas[-1].append((w, f))
            usado += ancho(w, f, tam)
        for n, linea in enumerate(lineas):
            self.bajar(interlinea)
            x = x0 + (0 if n == 0 else dentro)
            segmentos: List[Tuple[str, str]] = [(primera, "Helvetica")] if n == 0 and primera else []
            for w, f in linea:
                if segmentos and segmentos[-1][1] == f:
                    segmentos[-1] = (segmentos[-1][0] + w, f)
                else:
                    segmentos.append((w, f))
            segmentos[-1] = (segmentos[-1][0].rstrip(), segmentos[-1][1])
            ops = [f"BT {x:.2f} {self.y:.2f} Td"]
            cursor = x
            for texto, f in segmentos:
                ops.append(f"/{FUENTES[f]} {tam} Tf {_pdf_texto(texto)} Tj")
                for m in URL.finditer(texto):
                    if "@" in texto[max(0, m.start() - 1):m.start() + 1]:
                        continue
                    xi = cursor + ancho(texto[:m.start()], f, tam)
                    self.enlaces.append((xi, self.y - 2, xi + ancho(m.group(0), f, tam), self.y + tam, "https://" + m.group(0)))
                cursor += ancho(texto, f, tam)
            ops.append("ET")
            self.ops.append(" ".join(ops))

    def regla(self) -> None:
        self.ops.append("%.3f %.3f %.3f RG 0.8 w %.2f %.2f m %.2f %.2f l S" % (*PETROLEO, self.izq, self.y - 3.5, self.der, self.y - 3.5))


def pagina_pdf(cv: Dict) -> Pagina:
    p = Pagina()
    p.color(PETROLEO)
    p.parrafo([(cv["nombre"], "Helvetica-Bold")], 21, 4)
    p.parrafo([(cv["titular"], "Helvetica")], 11.5, 17)
    p.color(TEXTO)
    p.parrafo([(" · ".join(cv["contacto"]), "Helvetica")], 9, 14)
    # Los títulos van más grandes y con aire alrededor, y cada línea de datos con algo de separación: así los lectores de PDF
    # (pdftotext, los ATS) los leen como líneas propias en vez de pegarlos al párrafo de al lado.
    for titulo, bloques in cv["secciones"]:
        p.bajar(9)
        p.color(PETROLEO)
        p.parrafo([(titulo, "Helvetica-Bold")], 11.5, 14)
        p.regla()
        p.bajar(7)
        p.color(TEXTO)
        for b in bloques:
            if b[0] == "texto":
                p.parrafo([(b[1], "Helvetica")], 10, 13.2)
            elif b[0] == "entrada":
                p.bajar(3)
                p.parrafo([(b[1], "Helvetica-Bold"), (" · " + b[2], "Helvetica")], 10, 13.4)
                for v in b[3]:
                    p.bajar(1.2)
                    p.parrafo([(v, "Helvetica")], 10, 13, sangria=6, primera="• ")
            elif b[0] in ("datos", "lineas"):
                filas = b[1] if b[0] == "datos" else [(None, ln) for ln in b[1]]
                for n, (etq, valor) in enumerate(filas):
                    if n:
                        p.bajar(2.5)
                    p.parrafo(([(etq + ": ", "Helvetica-Bold")] if etq else []) + [(valor, "Helvetica")], 10, 13.2)
    return p


def escribir_pdf(cv: Dict, ruta: Path) -> Path:
    p = pagina_pdf(cv)
    contenido = zlib.compress("\n".join(p.ops).encode("latin-1"), 9)
    fuentes = " ".join(f"/{alias} {5 + i} 0 R" for i, alias in enumerate(FUENTES.values()))
    anotaciones = [f"<< /Type /Annot /Subtype /Link /Border [0 0 0] /Rect [{x1:.2f} {y1:.2f} {x2:.2f} {y2:.2f}] "
                   f"/A << /S /URI /URI {_pdf_texto(url)} >> >>" for x1, y1, x2, y2, url in p.enlaces]
    primera_anot = 5 + len(FUENTES)
    refs = " ".join(f"{primera_anot + i} 0 R" for i in range(len(anotaciones)))
    objetos = [
        "<< /Type /Catalog /Pages 2 0 R /Lang (" + cv["idioma"] + ") >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << {fuentes} >> >> /Contents 4 0 R /Annots [{refs}] >>",
        None,   # el contenido, como flujo
        *[f"<< /Type /Font /Subtype /Type1 /BaseFont /{nombre} /Encoding /WinAnsiEncoding >>" for nombre in FUENTES],
        *anotaciones,
        f"<< /Title {_pdf_texto('CV · ' + cv['nombre'])} /Author {_pdf_texto(cv['nombre'])} /Creator (Filtro Junior) "
        f"/CreationDate (D:20260101000000Z) >>",
    ]
    salida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    posiciones = []
    for i, obj in enumerate(objetos, 1):
        posiciones.append(len(salida))
        if obj is None:
            salida += f"{i} 0 obj\n<< /Length {len(contenido)} /Filter /FlateDecode >>\nstream\n".encode() + contenido + b"\nendstream\nendobj\n"
        else:
            salida += f"{i} 0 obj\n{obj}\nendobj\n".encode("latin-1")
    xref = len(salida)
    salida += f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode()
    salida += b"".join(f"{pos:010d} 00000 n \n".encode() for pos in posiciones)
    salida += f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R /Info {len(objetos)} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    ruta.write_bytes(bytes(salida))
    return ruta


# ---------------------------------------------------------------------------
# LaTeX: la versión de la plantilla de FP para quien prefiera Overleaf
def _tex(texto: str) -> str:
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"), ("#", r"\#"), ("_", r"\_"), ("{", r"\{"), ("}", r"\}")):
        texto = texto.replace(a, b)
    return URL.sub(lambda m: m.group(0) if "@" in m.string[max(0, m.start() - 1):m.start() + 1] else rf"\href{{https://{m.group(0)}}}{{{m.group(0)}}}", texto)


def escribir_tex(cv: Dict, ruta: Path) -> Path:
    lineas = [
        "% CV de una columna que leen bien los ATS. Compílalo con pdflatex (Overleaf vale) y guarda el PDF como Nombre-Apellido-CV.pdf.",
        r"\documentclass[10pt,a4paper]{article}",
        r"\usepackage[utf8]{inputenc}", r"\usepackage[T1]{fontenc}", r"\usepackage[spanish]{babel}", r"\usepackage{lmodern}",
        r"\usepackage[margin=1.8cm,top=1.5cm,bottom=1.5cm]{geometry}", r"\usepackage{enumitem}", r"\usepackage{titlesec}",
        r"\usepackage{xcolor}", r"\usepackage[hidelinks]{hyperref}",
        r"\definecolor{petroleo}{HTML}{193A44}",
        r"\titleformat{\section}{\color{petroleo}\bfseries\normalsize}{}{0pt}{}[\vspace{-6pt}\color{petroleo}\rule{\textwidth}{0.6pt}]",
        r"\titlespacing*{\section}{0pt}{10pt}{4pt}",
        r"\setlist[itemize]{leftmargin=12pt,itemsep=1pt,topsep=2pt}",
        r"\pagestyle{empty}", r"\setlength{\parindent}{0pt}",
        r"\begin{document}",
        rf"{{\color{{petroleo}}\LARGE\bfseries {_tex(cv['nombre'])}}}\\[2pt]",
        rf"{{\color{{petroleo}}\large {_tex(cv['titular'])}}}\\[3pt]",
        rf"{{\small {_tex(' · '.join(cv['contacto']))}}}",
    ]
    for titulo, bloques in cv["secciones"]:
        lineas.append(rf"\section*{{{_tex(titulo)}}}")
        for b in bloques:
            if b[0] == "texto":
                lineas.append(_tex(b[1]))
            elif b[0] == "entrada":
                lineas.append(rf"\textbf{{{_tex(b[1])}}} · {_tex(b[2])}")
                lineas.append(r"\begin{itemize}")
                lineas += [rf"  \item {_tex(v)}" for v in b[3]]
                lineas.append(r"\end{itemize}")
            elif b[0] == "datos":
                lineas += [rf"\textbf{{{_tex(e)}:}} {_tex(v)}\\" for e, v in b[1]]
            elif b[0] == "lineas":
                lineas += [rf"{_tex(ln)}\\" for ln in b[1]]
    lineas.append(r"\end{document}")
    with ruta.open("w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lineas) + "\n")
    return ruta


def main() -> int:
    DESTINO.mkdir(exist_ok=True)
    for cv in CVS:
        for hecho in (escribir_docx(cv, DESTINO / f"{cv['archivo']}.docx"), escribir_pdf(cv, DESTINO / f"{cv['archivo']}.pdf")):
            print(hecho.relative_to(RAIZ))
    print(escribir_tex(CVS[0], DESTINO / "Nombre-Apellido-CV.tex").relative_to(RAIZ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
