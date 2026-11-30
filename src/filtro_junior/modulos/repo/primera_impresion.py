"""Primera impresión: lo que ve quien abre el repositorio en los primeros treinta segundos."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from ... import red
from ...nucleo import datos
from ...nucleo.textos import plural
from .clase import demo_propia, etiqueta_demo
from .comprobacion import Resultado, comprobacion, enlaces, secciones
from .imagenes import es_captura
from .repo import Repo

NO_ES_DEMO = re.compile(
    r"(github\.com|gitlab\.com|shields\.io|badge|localhost|127\.0\.0\.1|img\.|imgur|"
    r"npmjs\.com|pypi\.org|docs\.|developer\.|stackoverflow|wikipedia|youtube\.com/watch|"
    r"linkedin\.com|twitter\.com|x\.com|opensource\.org|creativecommons|choosealicense|"
    r"nodejs\.org|python\.org|reactjs\.org|react\.dev|vitejs\.dev|mozilla\.org)",
    re.I,
)
SERVIDORES_DEMO = re.compile(
    r"(vercel\.app|netlify\.app|github\.io|onrender\.com|fly\.dev|railway\.app|herokuapp\.com|"
    r"pages\.dev|web\.app|firebaseapp\.com|surge\.sh|azurewebsites\.net|amplifyapp\.com|"
    r"deno\.dev|koyeb\.app|up\.railway\.app)",
    re.I,
)


@comprobacion("repo.readme")
def _(r: Repo) -> Resultado:
    if not r.ruta_readme:
        return Resultado(0, "No hay README en la raíz del repositorio.")
    words = len(re.findall(r"\w+", r.readme))
    if words >= 150:
        return Resultado(1, f"{r.ruta_readme} con {plural(words, 'palabra', 'palabras')}.")
    if words >= 50:
        return Resultado(0.5, f"{r.ruta_readme} tiene solo {plural(words, 'palabra', 'palabras')}: se queda corto.")
    return Resultado(0.2, f"{r.ruta_readme} casi vacío ({plural(words, 'palabra', 'palabras')}).")


@comprobacion("repo.readme-que-es")
def _(r: Repo) -> Resultado:
    if not r.readme:
        return Resultado(0, "Sin README.")
    body = r.readme.split("```")[0]
    body = re.sub(r"!\[[^\]]*\]\([^)]*\)|<img[^>]*>|\[!\[.*?\]\(.*?\)\]\(.*?\)", "", body)
    paragraphs = [p for p in re.split(r"\n\s*\n", body) if p.strip() and not p.strip().startswith("#")]
    first = next((p for p in paragraphs if len(re.findall(r"\w+", p)) >= 12), None)
    has_title = bool(re.search(r"^#\s+\S", r.readme, re.M)) or bool(re.search(r"^.+\n=+\s*$", r.readme, re.M))
    if first and has_title:
        return Resultado(1, "Título y descripción inicial presentes.")
    if first or has_title:
        return Resultado(0.5, "Falta " + ("un título claro." if not has_title else "un párrafo inicial que explique el proyecto."))
    return Resultado(0, "El README no explica qué es el proyecto antes de entrar en detalles.")


RUN_CON_DOS_PUNTOS = re.compile(r"^[\s*_>-]*(?:run|ejecutar|ejecuta|lanzar|arrancar|correr)[\s*_]*:", re.I | re.M)


def _lista_de_tecnologias(readme: str, minimas: int = 3) -> bool:
    """¿Hay una línea (viñeta o enumeración fuera de los bloques de código) que nombre al menos `minimas` tecnologías, bajo el título que sea?"""
    texto = re.sub(r"```.*?```", "", readme, flags=re.S)
    lineas = [ln for ln in texto.splitlines() if len(ln) <= 300 and not ln.lstrip().startswith("#") and "](" not in ln]      # ni títulos ni enlaces: son el relleno de las plantillas
    return any(len(datos.encontrar_tecnologias(ln)) >= minimas for ln in lineas)


@comprobacion("repo.readme-arrancar")
def _(r: Repo) -> Resultado:
    if not r.readme:
        return Resultado(0, "Sin README.")
    secs = " | ".join(secciones(r.readme))
    kw = re.search(r"(instal|ejecut|arranc|puesta en marcha|c[oó]mo (usar|empezar|probar)|uso|usage|"
                   r"getting started|quick ?start|install|run|setup|development|desarrollo|local|\b(?:lanz|corre[rn]|levant)\w*)", secs)
    code = "```" in r.readme or re.search(r"^( {4}|\t)\S", r.readme, re.M)
    if not kw and code and RUN_CON_DOS_PUNTOS.search(r.readme):      # «Run:» o «Ejecutar:» como línea suelta, seguido de su comando
        kw = True
    if kw and code:
        return Resultado(1, "Sección de instalación/ejecución con comandos.")
    if kw or code:
        return Resultado(0.5, "Hay " + ("sección" if kw else "comandos") + " pero falta " + ("el bloque de comandos." if kw else "una sección clara para arrancarlo."))
    return Resultado(0, "No explica cómo instalarlo ni ejecutarlo.")


@comprobacion("repo.readme-stack")
def _(r: Repo) -> Resultado:
    if not r.readme:
        return Resultado(0, "Sin README.")
    if re.search(r"(stack|tecnolog|built with|tech|herramientas|construido con|hecho con)", " ".join(secciones(r.readme))):
        return Resultado(1, "Sección de stack o tecnologías.")
    if _lista_de_tecnologias(r.readme):
        return Resultado(1, "Lista de tecnologías.")
    if re.search(r"shields\.io|badge", r.readme, re.I):
        return Resultado(0.5, "Solo hay badges; mejor una sección explícita.")
    return Resultado(0, "No se menciona el stack en una sección propia.")


def es_enlace_inventado(url: str) -> bool:
    """Un dominio de ejemplo (example.com/.org/.net) o una URL de plantilla (`tu-usuario`, `mi-app`): no es la demo de nadie."""
    cfg = datos.cargar("demo_y_capturas")
    try:
        partes = urlsplit(url)
        hostname = partes.hostname
    except ValueError:      # una URL mal formada (corchetes sueltos…) no es un enlace de ejemplo: se queda como estaba
        return False
    return bool(re.search(cfg["dominios_de_ejemplo"], (hostname or "").lower())
                or re.search(cfg["plantilla"], (partes.netloc + partes.path).lower()))


def _sondear_demo(r: Repo, found: Resultado, url: str) -> Resultado:
    """Con --online, comprueba que la demo responde: una demo caída resta más que no tenerla.
    Sin --online no se sabe si existe: cuenta la mitad («posible»), nunca como demostrada."""
    if not r.online:
        return Resultado(0.5, datos.cargar("demo_y_capturas")["textos"]["posible"].format(url=url), found.evidencia)
    status = red.probe(url)
    if status == "ok":
        return Resultado(1, found.detalle + " (responde).", found.evidencia)
    if status == "lento":
        return Resultado(0.6, f"La demo tarda más de {red.TIMEOUT} s en responder: ¿el servicio gratuito está dormido?", [url])
    return Resultado(0.2, f"La demo no responde ({status}).", [url])


@comprobacion("repo.demo")
def _(r: Repo) -> Resultado:
    links = enlaces(r.readme)
    homepage = r.package_json.get("homepage", "") if isinstance(r.package_json, dict) else ""
    if homepage:
        links.append(homepage)
    links = [u for u in links if not es_enlace_inventado(u)]
    demo = [u for u in links if SERVIDORES_DEMO.search(u)]
    if demo:
        return _sondear_demo(r, Resultado(1, f"Enlace de demo: {demo[0]}", demo[:3]), demo[0])
    propia = demo_propia(r, links)
    if propia:
        texto, url = propia
        return _sondear_demo(r, Resultado(1, texto, [url]), url) if url else Resultado(1, texto)
    if r.es_cli_o_libreria():
        pkg = [u for u in links if re.search(r"(pypi\.org/project|npmjs\.com/package|crates\.io|asciinema\.org|pkg\.go\.dev)", u)]
        gif = re.search(r"\.(gif|svg|mp4|webm)\b|asciinema", r.readme, re.I)
        if pkg or gif:
            return Resultado(1, "Herramienta o librería con paquete publicado o demo grabada.")
        return Resultado(0.5, "Es una herramienta/librería: publica el paquete o graba un GIF de su uso para enlazarlo.",
                       como="Publica el paquete (PyPI, npm, crates.io…) y enlázalo, o graba la terminal con asciinema o un GIF y ponlo en el README.",
                       ejemplo="Tras publicarlo, pon en el README: «pip install mi-herramienta» y un enlace a https://pypi.org/project/mi-herramienta; "
                               "o un GIF de la terminal: «![Demo](docs/demo.gif)».")
    other = [u for u in links if not NO_ES_DEMO.search(u) and not re.search(r"\.(png|jpe?g|gif|svg|webp)(\?|$)", u, re.I)]
    kw = re.search(r"(demo|en vivo|live|desplegad|deploy|producci[oó]n)", r.readme, re.I)
    if other and kw:
        return _sondear_demo(r, Resultado(1, f"Posible demo: {other[0]}", other[:3]), other[0])
    if kw:
        return Resultado(0.3, "Menciona una demo pero no encuentro el enlace.")
    if r.clase and r.clase not in ("web-front", "web-back", "web-full"):
        return Resultado(0, f"No hay {etiqueta_demo(r.clase)} enlazado en el README.")      # un juego no «despliega»: tiene una build
    return Resultado(0, "No hay enlace a una versión desplegada.")


@comprobacion("repo.capturas")
def _(r: Repo) -> Resultado:
    if not r.readme:
        return Resultado(0, "Sin README.")
    imgs = [u for u in re.findall(r"!\[[^\]]*\]\(([^)]+)\)|<img[^>]+src=[\"']([^\"']+)", r.readme)]
    imgs = [a or b for a, b in imgs]
    imgs = [u for u in imgs if not re.search(r"shields\.io|badge", u, re.I)]
    base = str(PurePosixPath(r.ruta_readme or "").parent)
    validas = [u for u in imgs if es_captura(r, u, "" if base == "." else base)]
    if validas:
        return Resultado(1, f"{plural(len(validas), 'imagen', 'imágenes')} en el README.")
    sueltas = [f for f in r.buscar(r"(^|/)(docs|assets|screenshots|img|images)/.+\.(png|jpe?g|gif|webp)$") if es_captura(r, f)]
    if imgs:
        return Resultado(0, datos.cargar("demo_y_capturas")["textos"]["capturas_falsas"], imgs[:3])
    if sueltas:
        return Resultado(0.4, "Hay imágenes en el repo pero no se muestran en el README.")
    return Resultado(0, "Sin capturas ni GIF.")


# Frases que dejan los generadores de proyectos en el README que crean.
PLANTILLAS_README = [
    ("Vite", r"^# (React|Vue 3|Svelte|Preact|Lit|Solid|Qwik)( \+ TypeScript)? \+ Vite|This template provides a minimal setup to get \w+ working in Vite"),
    ("Create React App", r"bootstrapped with \[Create React App\]|# Getting Started with Create React App"),
    ("Angular CLI", r"This project was generated (with|using) \[Angular CLI\]"),
    ("create-next-app", r"This is a \[Next\.js\]\([^)]*\) project bootstrapped with \[`create-next-app`\]"),
    ("Nuxt", r"^# Nuxt (3 )?Minimal Starter|Look at the \[Nuxt (3 )?documentation\]"),
    ("NestJS", r"\[Nest\]\(https://github\.com/nestjs/nest\) framework TypeScript starter repository"),
    ("Astro", r"^# Astro Starter Kit"),
    ("SvelteKit", r"Everything you need to build a Svelte project, powered by \[`(sv|create-svelte)`\]"),
    ("Expo", r"This is an \[Expo\]\([^)]*\) project created with"),
    ("Laravel", r"^## About Laravel"),
    ("Spring Initializr", r"^### Reference Documentation\s*\nFor further reference, please consider the following sections"),
]


@comprobacion("repo.readme-plantilla")
def _(r: Repo) -> Resultado:
    if not r.readme:
        return Resultado(None, "Sin README (lo cuenta la comprobación del README).")
    found = [name for name, pat in PLANTILLAS_README if re.search(pat, r.readme, re.M | re.I)]
    spring = dict(PLANTILLAS_README)["Spring Initializr"]
    help_md = [f for f in r.archivos if re.search(r"(^|/)HELP\.md$", f) and re.search(spring, r.leer(f), re.M)]
    if found:
        words = len(re.findall(r"\w+", r.readme))
        if words >= 400:
            return Resultado(0.5, f"README propio, pero conserva el texto de la plantilla de {found[0]}.", found)
        return Resultado(0, f"El README es el que generó {found[0]}, sin tocar.", found)
    if help_md:
        return Resultado(0.5, "README propio, pero sigue versionado el HELP.md que genera Spring Initializr.", help_md)
    return Resultado(1, "README escrito para este proyecto.")
