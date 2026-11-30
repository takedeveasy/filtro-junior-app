"""Punto de entrada: `filtro <comando>`."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import textwrap
import webbrowser
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from . import __version__, entorno, red
from . import plan as modulo_plan
from .informes import html as informe_html
from .informes import json as informe_json
from .informes import markdown as informe_md
from .informes import terminal
from .modulos import coherencia as modulo_coherencia
from .modulos import cv as modulo_cv
from .modulos import demanda as modulo_demanda
from .modulos import empresas as modulo_empresas
from .modulos import entrevista as modulo_entrevista
from .modulos import github as modulo_github
from .modulos import linkedin as modulo_linkedin
from .modulos import oferta as modulo_oferta
from .modulos import repo as modulo_repo
from .modulos import seguimiento
from .modulos.coherencia.perfil import mejor_perfil, perfil_de
from .modulos.importar import offerscan as importar_offerscan
from .modulos.linkedin import pdf as pdf_linkedin
from .modulos.profundo import respuesta as profundo_respuesta
from .modulos.profundo import uso as profundo_uso
from .modulos.repo import fixer
from .modulos.repo.repo import AVISO_SIN_HISTORIAL, borrar_temporal, cargar, es_url, obtener
from .nucleo import contacto, datos, puntuacion
from .nucleo.textos import plural
from .plan import candidatura as cand
from .plan import contexto, ejecucion
from .plan import inicio as asistente_inicio

# (comando, qué hace, ejemplo)
COMANDOS = [
    ("inicio", "Prepara tu carpeta mi-candidatura con unas preguntas (empieza por aquí)", "filtro inicio --cv Lucia-Ramos-CV.pdf"),
    ("plan", "Tu nota global, tu siguiente paso y qué hacer cada semana", "filtro plan --abrir"),
    ("repo", "Nota de 0 a 100 de un repositorio y qué arreglar primero", "filtro repo ../mi-proyecto"),
    ("cv", "Revisa tu CV y te enseña lo que ve un ATS", "filtro cv mi-cv.pdf --oferta oferta.txt"),
    ("oferta", "Lee una oferta: qué piden de verdad, señales y encaje con tu CV", "filtro oferta oferta.txt --cv mi-cv.pdf"),
    ("coherencia", "Comprueba que lo que dice tu CV lo demuestran tus repos", "filtro coherencia --cv mi-cv.pdf --repo ../mi-proyecto"),
    ("linkedin", "Revisa tu LinkedIn con el export oficial y te propone los textos", "filtro linkedin export.zip --cv mi-cv.pdf"),
    ("entrevista", "Prepara la entrevista técnica a partir de tu propio proyecto", "filtro entrevista ../mi-proyecto --oferta oferta.txt"),
    ("demanda", "Qué piden de verdad tus ofertas guardadas y qué te falta", "filtro demanda"),
    ("seguimiento", "Tus candidaturas, lo que toca esta semana y el mensaje de cada momento", "filtro seguimiento"),
    ("importar", "Trae ofertas de offerscan a tu carpeta y a tu seguimiento", "filtro importar offerscan data/offerscan.sqlite"),
    ("github", "Revisa tu perfil de GitHub y tus repos destacados", "filtro github tu-usuario"),
    ("empresas", "Busca empresas con equipo técnico en tu ciudad", "filtro empresas --ciudad valencia --lenguaje java"),
    ("panel", "Abre Filtro Junior en el navegador, sin terminal", "filtro panel"),
]

INSTALAR_GIT = (
    "  Windows:  winget install --id Git.Git\n"
    "  macOS:    xcode-select --install\n"
    "  Linux:    sudo apt install git   (o el gestor de paquetes de tu distribución)"
)


def _utf8_streams() -> None:
    """En Windows, al redirigir la salida, Python usa cp1252 y no puede escribir ▓, → o ✅."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        enc = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if stream is None or (stream is sys.stdin and stream.isatty()):
            continue            # sin entrada, o en una consola, donde Python ya lee en Unicode
        if enc != "utf8" and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


def _error(mensaje: str, comando: str = "") -> int:
    print(f"filtro {comando}: {mensaje}" if comando else f"filtro: {mensaje}", file=sys.stderr)
    return 2


# ---------------------------------------------------------------------------
# Portada y ayuda general
def portada(color: terminal.Color) -> str:
    lineas = terminal.cabecera(color)
    lineas.append(color.dim("  por ") + color.b("takedeveasy"))
    lineas += ["", "  Revisa tu CV, tus repositorios, tu GitHub y las ofertas que te interesan como lo haría",
               "  quien te evalúa, y te dice qué arreglar primero.", "", color.b("  Comandos")]
    for nombre, descripcion, _ in COMANDOS:
        lineas.append(f"    {color.b(color.petroleo('filtro ' + nombre.ljust(12)))}{descripcion}")
    lineas += ["", color.b("  Para empezar"), f"    1. {color.petroleo('filtro inicio')}   responde unas preguntas y prepara tu carpeta",
               f"    2. {color.petroleo('filtro plan')}     te dice tu nota y qué hacer cada semana",
               color.dim("    filtro repo .        (o revisa una sola cosa, como la carpeta en la que estás)"),
               color.dim("    filtro --help        todos los comandos y opciones"), "", color.dim("  " + contacto.linea_terminal()), ""]
    lineas += terminal.pie(color)
    return "\n".join(lineas)


def ayuda_general() -> str:
    filas = "\n".join(f"  {nombre:<13}{descripcion}" for nombre, descripcion, _ in COMANDOS)
    ejemplos = "\n".join(f"  {ejemplo}" for _, _, ejemplo in COMANDOS)
    return (
        "uso: filtro <comando> [opciones]\n\n"
        "Filtro Junior, de takedeveasy: revisa tu CV, tus repositorios, tu GitHub y las ofertas que te interesan\n"
        "como lo haría quien te evalúa y te dice qué hacer cada semana. Todo se hace en tu ordenador.\n\n"
        "Para empezar: filtro inicio y después filtro plan. El resto de comandos revisan una sola cosa.\n"
        "Para una segunda opinión con tu propia IA, sin enviar nada: filtro profundo cv mi-cv.pdf --prompt\n\n"
        f"comandos:\n{filas}\n\n"
        "opciones:\n"
        "  -h, --help   muestra esta ayuda y termina\n"
        "  --version    muestra la versión\n\n"
        "Cada comando tiene su propia ayuda: filtro repo --help\n\n"
        f"ejemplos:\n{ejemplos}\n"
    )


def _mostrar_portada() -> int:
    print(portada(terminal.Color(terminal.color_activo(False))))
    return 0


# ---------------------------------------------------------------------------
# filtro inicio
EJEMPLOS_INICIO = """ejemplos:
  filtro inicio                                  siete preguntas y listo
  filtro inicio --cv Lucia-Ramos-CV.pdf          y copia tu CV a la carpeta
  filtro inicio --no-interactivo --nombre "Lucía Ramos" --formacion fp --stack Java --stack "Spring Boot" \\
                --repo ../pistalibre --github lucia-ramos --horas-semana 10

Crea la carpeta mi-candidatura (cv, ofertas, historial y candidatura.json). Si ya existe, te propone tus respuestas
actuales y nunca borra tu CV, tus ofertas ni tu historial."""


def parser_inicio() -> argparse.ArgumentParser:
    p = _parser("filtro inicio", "Prepara la carpeta mi-candidatura con unas preguntas (como máximo siete) para que filtro plan sepa qué revisar.",
                EJEMPLOS_INICIO)
    p.add_argument("--carpeta", metavar="RUTA", default=str(cand.carpeta_por_defecto()),
                   help=f"dónde crear la carpeta (por defecto ./{cand.NOMBRE_CARPETA}, o junto al programa si usas FiltroJunior.exe)")
    p.add_argument("--cv", metavar="RUTA", help="copia tu CV (.pdf, .docx, .txt o .md) a la carpeta cv/")
    p.add_argument("--no-interactivo", action="store_true", help="no pregunta: usa las opciones de abajo (para scripts y pruebas)")
    p.add_argument("--nombre", metavar="NOMBRE", help="tu nombre")
    p.add_argument("--formacion", metavar="TIPO", help="fp, bootcamp, grado, autodidacta u homologando (título extranjero en proceso de homologación)")
    p.add_argument("--stack", action="append", metavar="TECNOLOGIA", help="tecnología que quieres enseñar (repetible o separadas por comas)")
    p.add_argument("--ciudad", action="append", metavar="CIUDAD", help="ciudad en la que buscas trabajo (repite la opción o sepáralas con comas)")
    p.add_argument("--github", metavar="USUARIO", help="tu usuario de GitHub")
    p.add_argument("--repo", action="append", metavar="RUTA_O_URL", help="un repositorio que enseñas (repetible)")
    p.add_argument("--horas-semana", metavar="N", help="horas por semana que puedes dedicar")
    p.add_argument("--novato", dest="novato", action="store_const", const=True, default=None,
                   help="modo «Estoy empezando»: el panel explica las palabras técnicas, empieza por lo que ya está bien y propone metas pequeñas")
    p.add_argument("--no-novato", dest="novato", action="store_const", const=False, help="desactiva el modo «Estoy empezando»")
    return p


def main_inicio(argv: List[str], preguntar: Optional[Callable[[str], str]] = None) -> int:
    args = parser_inicio().parse_args(argv)
    carpeta = Path(args.carpeta).expanduser()
    try:
        existente = (carpeta / cand.ARCHIVO).is_file()
        actual = cand.leer(carpeta) if existente else asistente_inicio.valores_por_defecto(carpeta)
        if args.cv and not args.no_interactivo:
            actual = asistente_inicio.propuesta_desde_cv(actual, Path(args.cv).expanduser())
        if args.no_interactivo:
            stack = [x for s in args.stack for x in s.split(",")] if args.stack is not None else None
            nueva = asistente_inicio.desde_opciones(actual, {
                "nombre": args.nombre, "formacion": args.formacion, "stack": stack, "ciudad": ", ".join(args.ciudad) if args.ciudad else None, "github": args.github,
                "repos": args.repo, "horas_semana": args.horas_semana, "novato": args.novato})
            if stack is not None and actual.stack and list(actual.stack) != list(nueva.stack):
                print(f"Tu stack anterior ({', '.join(actual.stack)}) se reemplaza por {', '.join(nueva.stack)}.")
        else:
            if existente:
                print(f"Ya tienes una candidatura en {carpeta}: te propongo tus respuestas actuales. Tu CV, tus ofertas y tu historial no se tocan.\n")
            nueva = asistente_inicio.asistente(actual, preguntar or (lambda texto: input(texto)))
        cand.guardar(nueva)
        copiado = cand.copiar_cv(Path(args.cv).expanduser(), nueva) if args.cv else None
    except cand.ErrorCandidatura as exc:
        return _error(str(exc), "inicio")
    print(f"\nListo: {'actualizada' if existente else 'creada'} la carpeta {carpeta.resolve()}")
    if copiado:
        print(f"CV copiado a {copiado}")
    print("Ahora:\n"
          f"  1. Copia tu CV en {carpeta / 'cv'}" + (" (ya está)" if copiado or nueva.cv() else "") + " y, si quieres, ofertas (.txt) en "
          f"{carpeta / 'ofertas'}\n"
          "  2. Ejecuta: filtro plan\n"
          "  3. Sigue «Tu siguiente paso» y vuelve a ejecutar filtro plan para ver tu progreso")
    return 0


# ---------------------------------------------------------------------------
# filtro plan
EJEMPLOS_PLAN = """ejemplos:
  filtro plan                         revisa tu CV, tus repos y tu GitHub y te da el plan
  filtro plan --sin-red               sin GitHub ni repos por URL (todo en tu ordenador)
  filtro plan --html copia.html       además de plan.html en tu carpeta, guarda una copia donde quieras
  filtro plan --abrir                 abre plan.html en el navegador
  filtro plan --historial             cómo ha evolucionado tu nota global
  filtro plan --carpeta ../otra       usa otra carpeta de candidatura
  filtro plan --json plan.json        guarda también el plan en JSON (- lo imprime)

Busca la carpeta en este orden: --carpeta, ./mi-candidatura y ~/mi-candidatura. Escribe plan.html y plan.md en ella y
guarda cada informe en su carpeta historial. Si una parte falla, el plan sigue con el resto y dice qué falta."""


def parser_plan() -> argparse.ArgumentParser:
    p = _parser("filtro plan", "Ejecuta todo lo que tiene datos (CV, repos, GitHub y ofertas) y te da tu nota global, tu siguiente paso y un "
                "plan por semanas.", EJEMPLOS_PLAN)
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    p.add_argument("--sin-red", action="store_true", help="no usa la red: omite GitHub y los repos por URL")
    p.add_argument("--historial", action="store_true", help="muestra la evolución de tu nota global y termina")
    p.add_argument("--json", metavar="RUTA", help="guarda el plan en JSON; usa '-' para imprimirlo")
    p.add_argument("--html", metavar="RUTA", help="guarda además una copia de plan.html en esa ruta (plan.html se escribe siempre en la carpeta de la candidatura)")
    p.add_argument("--abrir", action="store_true", help="abre plan.html en el navegador")
    p.add_argument("--sin-color", action="store_true", help="desactiva los colores")
    p.add_argument("--top", type=int, default=5, metavar="N", help="tareas a mostrar en la terminal (por defecto 5)")
    return p


def _tabla_historial(c: cand.Candidatura, color: terminal.Color) -> str:
    filas = modulo_plan.evolucion(c)
    lineas = terminal.cabecera(color, "evolución de tu nota global")
    if not filas:
        lineas.append("  Todavía no hay ningún plan guardado. Ejecuta: filtro plan")
    else:
        lineas.append(color.b(f"  {'Fecha':<18}{'Nota':>5}   Tareas pendientes"))
        previa = None
        for fecha, nota, tareas in filas:
            cambio = "" if previa is None or nota == previa else (color.ok(f"  (+{nota - previa})") if nota > previa else color.error(f"  ({nota - previa})"))
            lineas.append(f"  {fecha:<18}{(str(nota) if nota >= 0 else '—'):>5}   {tareas}{cambio}")
            previa = nota if nota >= 0 else previa
    return "\n".join(lineas + terminal.pie(color))


def main_plan(argv: List[str], auditar_github=None, clonador=None) -> int:
    args = parser_plan().parse_args(argv)
    ruta, probadas = cand.buscar(args.carpeta)
    if ruta is None:
        donde = ", ".join(str(p) for p in probadas)
        return _error(f"no encuentro tu candidatura (he mirado en: {donde}).\n  Créala con: filtro inicio", "plan")
    try:
        c = cand.leer(ruta)
    except cand.ErrorCandidatura as exc:
        return _error(str(exc), "plan")
    color = terminal.Color(terminal.color_activo(args.sin_color))
    if args.historial:
        print(_tabla_historial(c, color))
        return 0
    salida_json = args.json == "-"
    decir = (lambda s: None) if salida_json else (lambda s: print(s, file=sys.stderr))
    informe, _ = modulo_plan.generar(c, args.sin_red, decir, auditar_github, clonador, informes_html=True)   # y los informes que luego enseña el panel
    if salida_json:
        print(informe_json.renderizar(informe))
        return 0
    escritos = [("Plan", c.carpeta.resolve() / "plan.html"), ("Markdown", c.carpeta.resolve() / "plan.md"),
                ("Historial", c.ruta("historial").resolve())]
    if args.json:
        destino = Path(args.json).expanduser().resolve()
        destino.write_text(informe_json.renderizar(informe), encoding="utf-8")
        escritos.append(("JSON", destino))
    if args.html:
        copia = Path(args.html).expanduser().resolve()
        try:
            copia.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(escritos[0][1], copia)
        except OSError as exc:
            return _error(f"no he podido guardar la copia del plan en «{args.html}»: {exc.strerror or exc}", "plan")
        escritos.append(("HTML (copia)", copia))
    print(terminal.renderizar(informe, color, escritos, top=max(1, args.top)))
    if args.abrir:
        webbrowser.open(escritos[0][1].as_uri())
    return 0


# ---------------------------------------------------------------------------
# filtro repo
EJEMPLOS_REPO = """ejemplos:
  filtro repo                          revisa la carpeta actual
  filtro repo ../mi-proyecto --abrir   revisa otra carpeta y abre el informe
  filtro repo https://github.com/usuario/repo
  filtro repo --min 75                 falla (código 1) si la nota es menor de 75, útil en CI
  filtro repo --json -                 solo JSON por la salida estándar
  filtro repo --tipo empresa           repo de trabajo: sin demo, capturas ni licencia
  filtro repo --json antes.json        guarda el resultado…
  filtro repo --comparar antes.json    …y compáralo después de arreglar cosas
  filtro repo --arreglar               crea lo que falta (.gitignore, .env.example, LICENSE, CI…)
  filtro repo --online                 comprueba también que la demo responde
"""


def _opciones_comunes(p: argparse.ArgumentParser, html_defecto: str) -> None:
    """Opciones con el mismo nombre y significado en todos los comandos que las admiten."""
    p.add_argument("--html", metavar="RUTA", default=html_defecto, help=f"dónde guardar el informe HTML (por defecto: {html_defecto})")
    p.add_argument("--md", metavar="RUTA", help="guarda también el informe en Markdown")
    p.add_argument("--json", metavar="RUTA", help="guarda el resultado en JSON; usa '-' para imprimirlo")
    p.add_argument("--sin-informe", action="store_true", help="no genera el informe HTML")
    p.add_argument("--abrir", action="store_true", help="abre el informe HTML en el navegador")
    p.add_argument("--sin-color", action="store_true", help="desactiva los colores")


class _Parser(argparse.ArgumentParser):
    """argparse con los mensajes de error y el encabezado de la ayuda en español."""

    TRADUCCIONES = [
        (r"the following arguments are required: (.*)", "falta {0}"),
        (r"unrecognized arguments: (.*)", "no conozco {0}"),
        (r"argument (.*): expected one argument", "{0} necesita un valor"),
        (r"argument (.*): invalid int value: (.*)", "{0} necesita un número entero y has puesto {1}"),
        (r"argument (.*): invalid choice: (.*)", "valor no válido en {0}: {1}"),
    ]

    def error(self, message):
        for patron, plantilla in self.TRADUCCIONES:
            m = re.fullmatch(patron, message)
            if m:
                message = plantilla.format(*m.groups())
                break
        print(f"{self.prog}: {message}. Mira la ayuda con: {self.prog} --help", file=sys.stderr)
        raise SystemExit(2)

    def format_help(self):
        return super().format_help().replace("usage:", "uso:", 1)


def _parser(prog: str, descripcion: str, epilogo: str) -> argparse.ArgumentParser:
    p = _Parser(prog=prog, description=descripcion, epilog=epilogo,
                formatter_class=argparse.RawDescriptionHelpFormatter, add_help=False)
    p._positionals.title = "argumentos"
    p._optionals.title = "opciones"
    p.add_argument("-h", "--help", action="help", help="muestra esta ayuda y termina")
    return p


def parser_repo() -> argparse.ArgumentParser:
    p = _parser("filtro repo",
                "Audita un repositorio como lo haría un tech lead en una revisión de candidatos y te devuelve una nota de 0 a 100 "
                "con lo que tienes que arreglar, empezando por lo que más sube la nota.", EJEMPLOS_REPO)
    p.add_argument("objetivo", nargs="?", default=".", help="ruta local o URL del repositorio (por defecto, la carpeta actual)")
    p.add_argument("--tipo", choices=modulo_repo.tipos(), default="portfolio",
                   help="tipo de repositorio: portfolio (por defecto), empresa o libreria")
    p.add_argument("--comparar", metavar="JSON", help="compara con un resultado anterior guardado con --json")
    p.add_argument("--arreglar", action="store_true", help="crea los archivos que faltan sin sobrescribir nada y vuelve a auditar")
    p.add_argument("--online", action="store_true", help="usa la red para comprobar que la demo responde")
    p.add_argument("--min", type=int, metavar="NOTA", help="termina con código 1 si la nota es menor (para CI)")
    p.add_argument("--top", type=int, default=5, metavar="N", help="número de prioridades a mostrar (por defecto 5)")
    _opciones_comunes(p, "filtro-repo.html")
    return p


def _nombre_desde_url(url: str) -> str:
    m = re.search(r"([^/:]+?)(\.git)?/?$", url)
    return m.group(1) if m else "repositorio"


def _leer_anterior(ruta: str, modulo: str) -> Tuple[Optional[dict], Optional[str]]:
    """JSON de esquema 2 del mismo módulo, o un mensaje de error."""
    try:
        anterior = json.loads(Path(ruta).expanduser().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        anterior = None
    if not puntuacion.es_json_de_informe(anterior, modulo):
        return None, (f"«{ruta}» no es un JSON de esquema 2 de «filtro {modulo}» (créalo con: filtro {modulo} --json {ruta}).")
    return anterior, None


def _escribir_informes(informe, args, salida_json: bool) -> List[Tuple[str, Path]]:
    """Escribe HTML, Markdown y JSON según las opciones y devuelve lo generado."""
    escritos: List[Tuple[str, Path]] = []
    top = max(1, getattr(args, "top", 5))
    if not args.sin_informe and not salida_json:
        ruta = Path(args.html).expanduser().resolve()
        ruta.write_text(informe_html.renderizar(informe, top=top), encoding="utf-8")
        escritos.append(("Informe completo", ruta))
    if args.md:
        ruta = Path(args.md).expanduser().resolve()
        ruta.write_text(informe_md.renderizar(informe, top=top), encoding="utf-8")
        escritos.append(("Markdown", ruta))
    if args.json and not salida_json:
        ruta = Path(args.json).expanduser().resolve()
        ruta.write_text(informe_json.renderizar(informe, getattr(args, "incluir_texto", False)), encoding="utf-8")
        escritos.append(("JSON", ruta))
    return escritos


def _emitir(informe, args, salida_json: bool, antes: Optional[Callable[[terminal.Color], str]] = None,
            extra_escritos: Optional[List[Tuple[str, Path]]] = None) -> int:
    """Escribe los informes pedidos, imprime el resultado y devuelve el código de salida (1 si no llega a --min)."""
    escritos = _escribir_informes(informe, args, salida_json) + list(extra_escritos or [])
    if salida_json:
        print(informe_json.renderizar(informe, getattr(args, "incluir_texto", False)))
    else:
        color = terminal.Color(terminal.color_activo(args.sin_color))
        if antes:
            print(antes(color))
        print(terminal.renderizar(informe, color, escritos, top=max(1, getattr(args, "top", 5))))
        if args.abrir and escritos:
            webbrowser.open(escritos[0][1].as_uri())
    minimo = getattr(args, "min", None)
    if minimo is not None and informe.puntua and informe.nota < minimo:
        if not salida_json:
            print(f"La nota ({informe.nota}) no llega al mínimo exigido ({minimo}).", file=sys.stderr)
        return 1
    return 0


def _carpeta_inservible(objetivo: str, repo=None) -> str:
    """Por qué lo que se ha pasado no vale como repositorio ('' si vale): un archivo suelto, o una carpeta sin nada que analizar."""
    if repo is None:
        return f"«{objetivo}» es un archivo, no una carpeta. Indica la carpeta del repositorio." if Path(objetivo).expanduser().is_file() else ""
    return "" if repo.archivos else f"«{objetivo}» no tiene archivos que analizar: está vacía o todo lo que hay se ignora."


def main_repo(argv: List[str]) -> int:
    args = parser_repo().parse_args(argv)
    anterior = None
    if args.comparar:
        anterior, fallo = _leer_anterior(args.comparar, "repo")
        if fallo:
            return _error(fallo)
    if args.arreglar and es_url(args.objetivo):
        return _error("--arreglar solo funciona con una carpeta local, no con una URL.")
    salida_json = args.json == "-"
    sin_git = shutil.which("git") is None
    tmp = None
    try:
        if es_url(args.objetivo):
            if not salida_json:
                print(f"{'Descargando' if sin_git else 'Clonando'} {args.objetivo}…", file=sys.stderr)
            ruta = obtener(args.objetivo, red.token_github(usar_gh=False))
            tmp = ruta.parent
            repo = cargar(str(ruta))
            repo.nombre = _nombre_desde_url(args.objetivo)
            objetivo = args.objetivo
        else:
            if _carpeta_inservible(args.objetivo):
                return _error(_carpeta_inservible(args.objetivo))
            repo = cargar(args.objetivo)
            objetivo = str(repo.raiz)
        if _carpeta_inservible(args.objetivo, repo):
            return _error(_carpeta_inservible(args.objetivo, repo))
    except FileNotFoundError:
        return _error(f"no encuentro la ruta «{args.objetivo}».")
    except RuntimeError as exc:
        return _error(f"no se pudo obtener el repositorio: {exc}")

    try:
        repo.tipo, repo.online = args.tipo, args.online
        cambios = []
        if args.arreglar:
            carpeta_cand, _ = cand.buscar(None)
            try:
                nombre = cand.leer(carpeta_cand).nombre if carpeta_cand else ""
            except cand.ErrorCandidatura:
                nombre = ""
            cambios = fixer.aplicar(repo, nombre)
            if cambios:
                # Vuelve a leer el repo contando los archivos nuevos aunque aún no tengan commit.
                repo = cargar(str(repo.raiz), incluir_sin_seguimiento=True)
                repo.tipo, repo.online = args.tipo, args.online
        informe = modulo_repo.auditar(repo, objetivo)
        if es_url(args.objetivo) and not repo.es_git:
            informe.avisos.append(AVISO_SIN_HISTORIAL)
        elif sin_git and not repo.es_git:
            informe.avisos.append("No encuentro git en este ordenador, así que no he podido leer el historial de commits "
                                  "(esas comprobaciones no cuentan). Para instalarlo:\n" + INSTALAR_GIT)
        if anterior:
            informe.comparacion = puntuacion.comparar(informe, anterior)
        return _emitir(informe, args, salida_json, antes=(lambda color: _texto_cambios(cambios, color)) if args.arreglar else None)
    finally:
        if tmp:
            borrar_temporal(tmp)


def _texto_cambios(cambios, color: terminal.Color) -> str:
    if not cambios:
        return color.dim("\n  --arreglar: no hay nada que pueda generar automáticamente.")
    lineas = ["", color.b("  --arreglar ha creado o completado:")]
    lineas += [f"  {color.ok('+')} {ruta}  {color.dim(que)}" for ruta, que in cambios]
    lineas.append(color.dim("  Revísalos, ajústalos y haz commit: la nota de abajo ya los cuenta."))
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# filtro cv
EJEMPLOS_CV = """ejemplos:
  filtro cv Lucia-Ramos-CV.pdf
  filtro cv Lucia-Ramos-CV.pdf --oferta oferta.txt --abrir   compara tu CV con una oferta
  filtro cv cv.docx --md revision.md --online                comprueba también que los enlaces responden
  filtro cv cv.pdf --min 80                                  falla (código 1) si la nota es menor de 80
  filtro cv cv.pdf --json antes.json                         guarda el resultado…
  filtro cv cv.pdf --comparar antes.json                     …y compáralo después de retocar el CV
  filtro cv cv.pdf --json cv.json --incluir-texto            incluye en el JSON el texto de tu CV (por defecto no sale)

El informe HTML incluye «Lo que ve un ATS»: tu CV como texto plano, con sus secciones marcadas y, con oferta, los requisitos
resaltados. También avisa del texto oculto (blanco, invisible o minúsculo en un .docx) y del relleno de palabras clave.

Todo se hace en tu ordenador: el CV no se envía a ningún sitio. Para leer un PDF hace falta pdftotext (poppler)
o la librería pypdf; con un .docx, .txt o .md no hace falta nada."""


def parser_cv() -> argparse.ArgumentParser:
    p = _parser("filtro cv",
                "Revisa tu CV como lo haría quien lo filtra (el sistema de selección y la persona que lo lee) y te dice qué arreglar primero. "
                "Si le das una oferta, comprueba además qué tecnologías de la oferta nombra tu CV y cuáles no.", EJEMPLOS_CV)
    p.add_argument("cv", help="tu CV en .pdf, .docx, .txt o .md")
    p.add_argument("--oferta", metavar="TXT", help="archivo de texto con la oferta (cópiala de la web) o el texto de la oferta entre comillas")
    p.add_argument("--comparar", metavar="JSON", help="compara con un resultado anterior guardado con --json")
    p.add_argument("--online", action="store_true", help="usa la red para comprobar que los enlaces del CV responden")
    p.add_argument("--incluir-texto", action="store_true", help="incluye en el JSON el texto del CV (vista ATS); por defecto no sale de tu ordenador")
    p.add_argument("--min", type=int, metavar="NOTA", help="termina con código 1 si la nota es menor")
    p.add_argument("--top", type=int, default=5, metavar="N", help="número de prioridades a mostrar (por defecto 5)")
    _opciones_comunes(p, "filtro-cv.html")
    return p


def main_cv(argv: List[str]) -> int:
    args = parser_cv().parse_args(argv)
    anterior = None
    if args.comparar:
        anterior, fallo = _leer_anterior(args.comparar, "cv")
        if fallo:
            return _error(fallo)
    ruta = Path(args.cv).expanduser()
    try:
        doc = modulo_cv.leer(ruta)
        oferta = modulo_cv.leer_oferta_pasada(args.oferta) if args.oferta else None
    except modulo_cv.ErrorCV as exc:
        return _error(str(exc), "cv")
    if not (doc.texto or "").strip():      # como una oferta vacía: sin nota y con código 2
        return _error(datos.cargar("ats")["sin_texto_plano" if doc.formato in ("txt", "md") else "sin_texto"]["resumen"], "cv")
    informe = modulo_cv.analizar(doc, ruta.name, oferta, sondeo=red.probe if args.online else None)
    if anterior:
        informe.comparacion = puntuacion.comparar(informe, anterior)
    return _emitir(informe, args, args.json == "-")


# ---------------------------------------------------------------------------
# filtro oferta
EJEMPLOS_OFERTA = """ejemplos:
  filtro oferta oferta.txt                              qué piden de verdad y qué señales tiene la oferta
  filtro oferta oferta.txt --cv Lucia-Ramos-CV.pdf      y cuánto encaja tu CV (demostrado, nombrado o falta)
  filtro oferta oferta.txt --cv cv.pdf --abrir          abre el informe en el navegador
  filtro oferta oferta.txt --cv cv.pdf --min 60         falla (código 1) si el encaje es menor de 60
  filtro oferta oferta.txt --cv cv.pdf --json antes.json   guarda el resultado y compáralo después con --comparar

Separa lo imprescindible de lo deseable según sus encabezados («Requisitos», «Se valorará»…). Con tu CV, cada requisito queda como
demostrado (en una línea de proyecto o experiencia), nombrado (solo en habilidades o perfil: vale la mitad) o falta. El encaje pesa
doble los imprescindibles. Además lee la oferta entre líneas: consultora, junior que pide experiencia, salario sin banda, contrato
por obra y servicio… cada señal con una pregunta para hacer en la entrevista. Todo se hace en tu ordenador."""


def parser_oferta() -> argparse.ArgumentParser:
    p = _parser("filtro oferta",
                "Lee una oferta como la leería alguien con experiencia en el mercado español: qué es imprescindible y qué deseable, qué señales "
                "tiene y, si le das tu CV, cuánto encajas y qué demostrar primero.", EJEMPLOS_OFERTA)
    p.add_argument("oferta", help="archivo de texto con la oferta (cópiala de la web) o el texto de la oferta entre comillas")
    p.add_argument("--cv", metavar="CV", help="tu CV (.pdf, .docx, .txt o .md) para calcular el encaje")
    p.add_argument("--comparar", metavar="JSON", help="compara con un resultado anterior guardado con --json")
    p.add_argument("--min", type=int, metavar="NOTA", help="termina con código 1 si el encaje (0-100) es menor")
    p.add_argument("--top", type=int, default=5, metavar="N", help="número de prioridades a mostrar (por defecto 5)")
    _opciones_comunes(p, "filtro-oferta.html")
    return p


def main_oferta(argv: List[str]) -> int:
    args = parser_oferta().parse_args(argv)
    if args.min is not None and not args.cv:
        return _error("--min mide el encaje de tu CV con la oferta: añade --cv con tu CV (sin él no hay encaje que medir).", "oferta")
    anterior = None
    if args.comparar:
        anterior, fallo = _leer_anterior(args.comparar, "oferta")
        if fallo:
            return _error(fallo)
    try:
        texto = modulo_cv.leer_oferta_pasada(args.oferta)
        evidencia, nombre_cv = None, ""
        if args.cv:
            evidencia = modulo_cv.evidencia(modulo_cv.leer(Path(args.cv).expanduser()))
            nombre_cv = Path(args.cv).name
    except modulo_cv.ErrorCV as exc:
        return _error(str(exc), "oferta")
    es_archivo = Path(args.oferta).expanduser().is_file()
    informe = modulo_oferta.analizar(texto, evidencia, objetivo=Path(args.oferta).name if es_archivo else "", cv=nombre_cv)
    if anterior:
        informe.comparacion = puntuacion.comparar(informe, anterior)
    return _emitir(informe, args, args.json == "-")


# ---------------------------------------------------------------------------
# filtro coherencia
EJEMPLOS_COHERENCIA = """ejemplos:
  filtro coherencia                                     usa el CV y los repos de tu carpeta mi-candidatura
  filtro coherencia --cv Lucia-Ramos-CV.pdf --repo ../pistalibre --repo ../turnos
  filtro coherencia --sin-red                           sin repos por URL (todo en tu ordenador)
  filtro coherencia --abrir                             abre el informe en el navegador

Compara lo que dice tu CV con lo que demuestran tus repos, en las dos direcciones: lo que dices y no demuestras (tests, CI,
despliegue o una tecnología que ningún repo tiene) y lo que demuestras y no dices (con la línea de CV que puedes copiar). También
revisa los enlaces: los repos de GitHub que enlaza tu CV y no están en tu candidatura, y al revés. La nota es el porcentaje de
afirmaciones del CV que respaldan tus repos."""


def parser_coherencia() -> argparse.ArgumentParser:
    p = _parser("filtro coherencia",
                "Comprueba que lo que dice tu CV lo demuestran tus repos y que lo que demuestran tus repos aparece en tu CV, y te propone "
                "las líneas concretas para arreglarlo.", EJEMPLOS_COHERENCIA)
    p.add_argument("--cv", metavar="CV", help="tu CV (por defecto, el más reciente de la carpeta cv/ de tu candidatura)")
    p.add_argument("--repo", action="append", metavar="RUTA_O_URL", help="un repositorio a comparar (repetible; por defecto, los de tu candidatura)")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    p.add_argument("--sin-red", action="store_true", help="no usa la red: omite los repos por URL")
    p.add_argument("--comparar", metavar="JSON", help="compara con un resultado anterior guardado con --json")
    p.add_argument("--min", type=int, metavar="NOTA", help="termina con código 1 si la nota es menor")
    p.add_argument("--top", type=int, default=5, metavar="N", help="número de prioridades a mostrar (por defecto 5)")
    _opciones_comunes(p, "filtro-coherencia.html")
    return p


def main_coherencia(argv: List[str], clonador=None) -> int:
    args = parser_coherencia().parse_args(argv)
    anterior = None
    if args.comparar:
        anterior, fallo = _leer_anterior(args.comparar, "coherencia")
        if fallo:
            return _error(fallo)
    usuario, token = "", red.token_github(usar_gh=False)
    cv_ruta = Path(args.cv).expanduser() if args.cv else None
    repos = [r.strip() for r in args.repo or [] if r.strip()]
    if cv_ruta is None or not repos:
        carpeta, probadas = cand.buscar(args.carpeta)
        if carpeta is None:
            falta = "--cv" if cv_ruta is None else "--repo"
            donde = ", ".join(str(x) for x in probadas)
            return _error(f"necesito tu CV y tus repos: pásalos con --cv y --repo, o crea tu candidatura con filtro inicio (he mirado en: {donde}). "
                          f"Te falta {falta}.", "coherencia")
        try:
            c = cand.leer(carpeta)
        except cand.ErrorCandidatura as exc:
            return _error(str(exc), "coherencia")
        usuario, token = c.github, c.token() or token
        cv_ruta = cv_ruta or c.cv()
        repos = repos or [c.ruta_de_repo(r) for r in c.repos]
    if cv_ruta is None:
        return _error("no encuentro tu CV: pásalo con --cv o cópialo en la carpeta cv/ de tu candidatura.", "coherencia")
    if not repos:
        return _error("no tengo ningún repositorio que comparar: pásalos con --repo o añádelos a tu candidatura con filtro inicio.", "coherencia")
    salida_json = args.json == "-"
    decir = (lambda s: None) if salida_json else (lambda s: print(s, file=sys.stderr))
    try:
        doc = modulo_cv.leer(cv_ruta)
    except modulo_cv.ErrorCV as exc:
        return _error(str(exc), "coherencia")
    base = cand.Candidatura(repos=[r if es_url(r) else str(Path(r).expanduser().resolve()) for r in repos], github=usuario,
                            token_github=token or "", carpeta=Path(cand.NOMBRE_CARPETA))
    ej = ejecucion.revisar_repos(base, base.repos, args.sin_red, decir, clonador)
    for p in ej.problemas:
        decir(f"! {p.objetivo}: {p.motivo} {p.arreglo}")
    if not ej.perfiles:
        return _error("no he podido revisar ningún repositorio, así que no hay nada que comparar con tu CV.", "coherencia")
    informe = modulo_coherencia.analizar(doc, cv_ruta.name, ej.perfiles, usuario)
    informe.avisos += [f"{p.objetivo}: {p.motivo}" for p in ej.problemas]
    if anterior:
        informe.comparacion = puntuacion.comparar(informe, anterior)
    return _emitir(informe, args, salida_json)


# ---------------------------------------------------------------------------
# Piezas comunes de los comandos del bucle semanal
def _candidatura_opcional(carpeta: Optional[str], comando: str) -> Tuple[Optional[cand.Candidatura], Optional[int]]:
    """La candidatura si existe. Con --carpeta explícita que no existe, es un error (código 2); sin ella, simplemente no hay."""
    ruta, probadas = cand.buscar(carpeta)
    if ruta is None:
        if carpeta:
            return None, _error(f"no encuentro tu candidatura en «{carpeta}». Créala con: filtro inicio --carpeta {carpeta}", comando)
        return None, None
    try:
        return cand.leer(ruta), None
    except cand.ErrorCandidatura as exc:
        return None, _error(str(exc), comando)


def _candidatura_obligatoria(carpeta: Optional[str], comando: str) -> Tuple[Optional[cand.Candidatura], Optional[int]]:
    ruta, probadas = cand.buscar(carpeta)
    if ruta is None:
        donde = ", ".join(str(p) for p in probadas)
        return None, _error(f"no encuentro tu candidatura (he mirado en: {donde}).\n  Créala con: filtro inicio", comando)
    try:
        return cand.leer(ruta), None
    except cand.ErrorCandidatura as exc:
        return None, _error(str(exc), comando)


# ---------------------------------------------------------------------------
# filtro linkedin
EJEMPLOS_LINKEDIN = """ejemplos:
  filtro linkedin Basic_LinkedInDataExport.zip
  filtro linkedin carpeta-del-export --cv Lucia-Ramos-CV.pdf
  filtro linkedin export.zip --repo ../pistalibre --abrir
  filtro linkedin                                  usa los archivos de la carpeta linkedin de tu candidatura

El export es el archivo que LinkedIn te envía desde Ajustes → Privacidad de datos → Obtener una copia de tus datos. Basta con la
descarga rápida (el archivo más pequeño). Puedes darme el zip tal cual o la carpeta donde lo has descomprimido.

Privacidad: solo leo Profile.csv, Positions.csv, Education.csv, Skills.csv, Projects.csv, Certifications.csv y Languages.csv. El resto
(tus conexiones, tus mensajes, tus invitaciones…) no se abre nunca. Todo ocurre en tu ordenador.

Si tienes tu candidatura (filtro inicio), uso tu stack, tu ciudad, tu CV y tus repos para proponerte el titular y el «Acerca de»
con tus datos, por ejemplo con el repo que mejor nota tiene."""


def parser_linkedin() -> argparse.ArgumentParser:
    p = _parser("filtro linkedin",
                "Revisa tu perfil de LinkedIn a partir del export oficial («Obtener una copia de tus datos»): titular, «Acerca de», aptitudes, "
                "proyectos, enlaces, ubicación, formación y experiencia. Te dice qué arreglar primero y te propone los textos.", EJEMPLOS_LINKEDIN)
    p.add_argument("export", nargs="?", help="el zip del export de LinkedIn o la carpeta donde lo has descomprimido (por defecto, la carpeta linkedin de tu candidatura)")
    p.add_argument("--cv", metavar="CV", help="tu CV (por defecto, el más reciente de la carpeta cv/ de tu candidatura): se comprueba que LinkedIn y CV cuentan lo mismo")
    p.add_argument("--repo", action="append", metavar="RUTA_O_URL", help="un repositorio tuyo para proponerte el titular con tus cifras (repetible; por defecto, los de tu candidatura)")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    p.add_argument("--sin-red", action="store_true", help="no usa la red: omite los repos por URL")
    p.add_argument("--comparar", metavar="JSON", help="compara con un resultado anterior guardado con --json")
    p.add_argument("--min", type=int, metavar="NOTA", help="termina con código 1 si la nota es menor")
    p.add_argument("--top", type=int, default=5, metavar="N", help="número de prioridades a mostrar (por defecto 5)")
    _opciones_comunes(p, "filtro-linkedin.html")
    return p


def main_linkedin(argv: List[str], clonador=None) -> int:
    args = parser_linkedin().parse_args(argv)
    anterior = None
    if args.comparar:
        anterior, fallo = _leer_anterior(args.comparar, "linkedin")
        if fallo:
            return _error(fallo)
    c, fallo_c = _candidatura_opcional(args.carpeta, "linkedin")
    if fallo_c is not None:
        return fallo_c
    export_ruta = Path(args.export).expanduser() if args.export else None
    if export_ruta is None:
        if c is not None and modulo_linkedin.lectura.hay_export(c.ruta("linkedin")):
            export_ruta = c.ruta("linkedin")
        else:
            return _error("dime dónde está el export de LinkedIn (el zip o la carpeta). " + datos.linkedin()["como_pedir_el_export"], "linkedin")
    salida_json = args.json == "-"
    decir = (lambda s: None) if salida_json else (lambda s: print(s, file=sys.stderr))
    avisos: List[str] = []
    doc = None
    try:
        export = modulo_linkedin.leer(export_ruta)      # el zip se valida antes de gastar minutos en los repos
    except modulo_linkedin.ErrorLinkedIn as exc:
        return _error(str(exc), "linkedin")
    if c is not None and args.carpeta and args.export:      # como el panel: el plan lee estos CSV (solo los siete permitidos; el zip no se guarda)
        try:
            guardados = modulo_linkedin.lectura.guardar_export(export_ruta, c.ruta("linkedin"))
        except (modulo_linkedin.ErrorLinkedIn, OSError) as exc:
            return _error(str(exc), "linkedin")
        (c.ruta("linkedin") / pdf_linkedin.ORIGEN).unlink(missing_ok=True)
        decir(f"Guardado el export en {c.ruta('linkedin')} ({len(guardados)} archivos): el plan ya lo usa.")
    cv_ruta = Path(args.cv).expanduser() if args.cv else (c.cv() if c is not None else None)
    if cv_ruta is not None:
        try:
            doc = modulo_cv.leer(cv_ruta)
        except modulo_cv.ErrorCV as exc:
            if args.cv:
                return _error(str(exc), "linkedin")
            avisos.append(f"No he podido leer tu CV ({cv_ruta.name}), así que no lo comparo con LinkedIn: {exc}")
    repos = [r.strip() for r in args.repo or [] if r.strip()] or ([c.ruta_de_repo(r) for r in c.repos] if c is not None else [])
    proyecto, proyectos = None, []
    if repos:
        base = c or cand.Candidatura(carpeta=Path(cand.NOMBRE_CARPETA))
        ej = ejecucion.revisar_repos(base, [r if es_url(r) else str(Path(r).expanduser().resolve()) for r in repos], args.sin_red, decir, clonador)
        avisos += [f"{p.objetivo}: {p.motivo}" for p in ej.problemas]
        proyecto = mejor_perfil(ej.repos, ej.perfiles)
        proyectos = [p.nombre for p in ej.perfiles]
    informe = modulo_linkedin.analizar(
        export, objetivo=export_ruta.name, stack=c.stack if c else [], ciudad=c.ciudad_principal() if c else "", github=c.github if c else "",
        formacion=c.formacion if c else "", nombre=c.nombre if c else "", cv=doc, proyecto=proyecto, proyectos=proyectos,
        tratamiento=c.tratamiento if c else "ambos")
    informe.avisos += avisos
    if anterior:
        informe.comparacion = puntuacion.comparar(informe, anterior)
    return _emitir(informe, args, salida_json)


# ---------------------------------------------------------------------------
# filtro entrevista
EJEMPLOS_ENTREVISTA = """ejemplos:
  filtro entrevista ../pistalibre
  filtro entrevista ../pistalibre --oferta oferta.txt --cv Lucia-Ramos-CV.pdf
  filtro entrevista https://github.com/usuario/pistalibre --abrir
  filtro entrevista . --top 8 --sin-informe        solo las 8 primeras preguntas en la terminal
  filtro entrevista ../pistalibre --corta          solo las 5 más probables, con la chuleta

Prepara la entrevista técnica a partir de lo que has hecho. Cada pregunta sale de lo que encuentro en tu proyecto (tu tecnología, tus
decisiones, tus puntos débiles y tus archivos más grandes), en la oferta si me la das y en las preguntas de siempre para un junior. De cada
una te digo por qué te la hacen y cómo responderla con honestidad. El informe HTML incluye una chuleta para imprimir con tu presentación de 2 minutos.
No usa inteligencia artificial: las preguntas son siempre las mismas plantillas, rellenadas con tus datos. Todo ocurre en tu ordenador."""


def parser_entrevista() -> argparse.ArgumentParser:
    p = _parser("filtro entrevista",
                "Prepara tu entrevista técnica a partir de tu proyecto: las preguntas que te harán, por qué te las hacen, cómo responderlas con "
                "honestidad y una chuleta con tu presentación de 2 minutos.", EJEMPLOS_ENTREVISTA)
    p.add_argument("repo", nargs="?", default=None,
                   help="ruta local o URL de tu repositorio (por defecto, el primero de tu candidatura si pasas --carpeta; si no, la carpeta actual)")
    p.add_argument("--oferta", metavar="TXT", help="archivo de texto con la oferta (o el texto entre comillas): añade las preguntas de lo que te piden y no demuestras")
    p.add_argument("--cv", metavar="CV", help="tu CV (por defecto, con --oferta, el de tu candidatura): afina qué te falta de la oferta")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    p.add_argument("--top", type=int, default=15, metavar="N", help="preguntas a mostrar en la terminal (por defecto 15; el informe HTML las lleva todas)")
    p.add_argument("--corta", action="store_true", help="solo las 5 preguntas más probables, con la chuleta")
    _opciones_comunes(p, "filtro-entrevista.html")
    return p


def main_entrevista(argv: List[str]) -> int:
    args = parser_entrevista().parse_args(argv)
    if args.repo is None:
        args.repo = "."
        if args.carpeta:        # K102: con --carpeta y sin repo, el de la candidatura; sin ninguno, error claro (no se analiza la carpeta actual en silencio)
            c, fallo = _candidatura_obligatoria(args.carpeta, "entrevista")
            if fallo is not None:
                return fallo
            if not c.repos:
                return _error("tu candidatura no tiene ningún repositorio: pasa uno (filtro entrevista RUTA_O_URL) o añádelo con filtro inicio.", "entrevista")
            args.repo = c.repos[0]
    salida_json = args.json == "-"
    decir = (lambda s: None) if salida_json else (lambda s: print(s, file=sys.stderr))
    tmp = None
    try:
        try:
            if es_url(args.repo):
                decir(f"{'Descargando' if shutil.which('git') is None else 'Clonando'} {args.repo}…")
                ruta = obtener(args.repo, red.token_github(usar_gh=False))
                tmp = ruta.parent
                repo = cargar(str(ruta))
                repo.nombre = _nombre_desde_url(args.repo)
                objetivo = args.repo
            else:
                if _carpeta_inservible(args.repo):
                    return _error(_carpeta_inservible(args.repo), "entrevista")
                repo = cargar(args.repo)
                objetivo = str(repo.raiz)
            if _carpeta_inservible(args.repo, repo):
                return _error(_carpeta_inservible(args.repo, repo), "entrevista")
        except FileNotFoundError:
            return _error(f"no encuentro la ruta «{args.repo}».", "entrevista")
        except RuntimeError as exc:
            return _error(f"no se pudo obtener el repositorio: {exc}", "entrevista")
        informe_repo = modulo_repo.auditar(repo, objetivo)
        perfil = perfil_de(repo, informe_repo, args.repo)
        oferta, nombre_cv, avisos = None, "", []
        if args.oferta:
            try:
                texto = modulo_cv.leer_oferta_pasada(args.oferta)
                cv_ruta = Path(args.cv).expanduser() if args.cv else None
                if cv_ruta is None:
                    c, fallo = _candidatura_opcional(args.carpeta, "entrevista")
                    if fallo is not None:
                        return fallo
                    cv_ruta = c.cv() if c is not None else None
                    if cv_ruta is not None:
                        avisos.append(f"He usado tu CV de la candidatura ({cv_ruta.name}) para ver qué te falta de la oferta.")
                evidencia = modulo_cv.evidencia(modulo_cv.leer(cv_ruta)) if cv_ruta is not None else None
                nombre_cv = cv_ruta.name if cv_ruta is not None else ""
            except modulo_cv.ErrorCV as exc:
                return _error(str(exc), "entrevista")
            es_archivo = Path(args.oferta).expanduser().is_file()
            oferta = modulo_oferta.analizar(texto, evidencia, objetivo=Path(args.oferta).name if es_archivo else "", cv=nombre_cv)
        informe = modulo_entrevista.analizar(repo, informe_repo, perfil, oferta, cv=nombre_cv, objetivo=objetivo, corta=args.corta)
        informe.avisos += avisos
        if es_url(args.repo) and not repo.es_git:
            informe.avisos.append(AVISO_SIN_HISTORIAL)
        return _emitir(informe, args, salida_json)
    finally:
        if tmp:
            borrar_temporal(tmp)


# ---------------------------------------------------------------------------
# filtro demanda
EJEMPLOS_DEMANDA = """ejemplos:
  filtro demanda                                  las ofertas de ofertas/ en tu carpeta mi-candidatura
  filtro demanda --carpeta ../mi-candidatura
  filtro demanda --carpeta ../ofertas --cv Lucia-Ramos-CV.pdf     una carpeta cualquiera con ofertas en .txt
  filtro demanda --abrir

Hace falta guardar al menos 5 ofertas. Te enseña qué tecnologías se repiten, cuáles ya demuestras en tu CV (demostrado, nombrado o falta),
qué aprender o demostrar primero y cómo es el mercado de tus ofertas: cuántas publican salario, cuántas son en remoto, cuántas son de
consultoras y en qué ciudades están. Para tener ofertas: pégalas en la pantalla Ofertas del panel, guarda cada una como .txt en ofertas/
o impórtalas con «filtro importar offerscan»."""


def parser_demanda() -> argparse.ArgumentParser:
    p = _parser("filtro demanda",
                "Mapa de demanda de las ofertas que has guardado: qué tecnologías piden de verdad, cuáles te faltan y cómo es el mercado "
                "(salarios, remoto, consultoras, ciudades).", EJEMPLOS_DEMANDA)
    p.add_argument("--carpeta", metavar="RUTA", help="tu carpeta mi-candidatura, su carpeta ofertas o cualquier carpeta con ofertas en .txt")
    p.add_argument("--cv", metavar="CV", help="tu CV (por defecto, el de tu candidatura si la hay): sin él no sé cuáles ya demuestras")
    p.add_argument("--top", type=int, default=15, metavar="N", help="tecnologías a mostrar en la terminal (por defecto 15)")
    _opciones_comunes(p, "filtro-demanda.html")
    return p


def _carpeta_de_ofertas(carpeta: Optional[str]) -> Tuple[Optional[cand.Candidatura], Path]:
    """(la candidatura si la hay, la carpeta con las ofertas): `--carpeta` puede ser la candidatura, su carpeta ofertas o una carpeta cualquiera."""
    if carpeta:
        p = Path(carpeta).expanduser()
        if (p / cand.ARCHIVO).is_file():
            return cand.leer(p), p / "ofertas"
        if (p / "ofertas").is_dir():
            return None, p / "ofertas"
        return None, p
    ruta, _ = cand.buscar(None)
    if ruta is not None:
        c = cand.leer(ruta)
        return c, c.ruta("ofertas")
    return None, Path(cand.NOMBRE_CARPETA) / "ofertas"


def main_demanda(argv: List[str]) -> int:
    args = parser_demanda().parse_args(argv)
    try:
        c, carpeta = _carpeta_de_ofertas(args.carpeta)
    except cand.ErrorCandidatura as exc:
        return _error(str(exc), "demanda")
    if not carpeta.is_dir():
        return _error(f"no encuentro la carpeta de ofertas «{carpeta}». " + modulo_demanda.mensaje_pocas(0, str(carpeta)), "demanda")
    ofertas: List[Tuple[str, str]] = []
    for ruta in sorted(carpeta.glob("*.txt")):
        try:
            ofertas.append((ruta.stem, ruta.read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    if len(ofertas) < modulo_demanda.minimo_ofertas():
        return _error(modulo_demanda.mensaje_pocas(len(ofertas), str(carpeta)), "demanda")
    evidencia, nombre_cv = None, ""
    cv_ruta = Path(args.cv).expanduser() if args.cv else (c.cv() if c is not None else None)
    if cv_ruta is not None:
        try:
            evidencia, nombre_cv = modulo_cv.evidencia(modulo_cv.leer(cv_ruta)), cv_ruta.name
        except modulo_cv.ErrorCV as exc:
            if args.cv:
                return _error(str(exc), "demanda")
    proyecto = contexto.proyecto_principal(c)[0] if c is not None else ""
    informe = modulo_demanda.analizar(ofertas, evidencia, proyecto, nombre_cv, objetivo=str(carpeta))
    return _emitir(informe, args, args.json == "-")


# ---------------------------------------------------------------------------
# filtro seguimiento
EJEMPLOS_SEGUIMIENTO = """ejemplos:
  filtro seguimiento                                       tus candidaturas, el embudo y lo que te toca esta semana
  filtro seguimiento añadir --empresa Acme --puesto "Desarrolladora junior" --canal LinkedIn
  filtro seguimiento añadir --oferta oferta.txt            el puesto y el enlace salen de la oferta
  filtro seguimiento estado Acme enviada                   cambia el estado (por número o por nombre de empresa)
  filtro seguimiento estado 3 entrevista --nota "con la CTO el jueves"
  filtro seguimiento mensaje Acme                          el mensaje que toca, ya rellenado
  filtro seguimiento hecho Acme                            ya has enviado lo que tocaba: no vuelve a salir hasta la siguiente
  filtro seguimiento --abrir                               abre el informe en el navegador

Tus candidaturas viven en candidaturas.csv, dentro de tu carpeta mi-candidatura: se abre con Excel y, si lo editas ahí, se respeta
(las columnas que añadas se conservan). Estados: por-enviar, enviada, respuesta, entrevista, prueba, oferta, rechazada y descartada.

Cada acción tiene su propia ayuda: filtro seguimiento añadir --help"""

ACCIONES_SEGUIMIENTO = ("añadir", "anadir", "estado", "mensaje", "hecho")


def parser_seguimiento() -> argparse.ArgumentParser:
    p = _parser("filtro seguimiento",
                "Lleva el seguimiento de tus candidaturas: lo que has enviado, cómo van, lo que te toca hacer esta semana y el mensaje que toca "
                "enviar en cada momento. Con «añadir», «estado» o «mensaje» cambias o consultas una candidatura.", EJEMPLOS_SEGUIMIENTO)
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    _opciones_comunes(p, "filtro-seguimiento.html")
    return p


def parser_seguimiento_anadir() -> argparse.ArgumentParser:
    p = _parser("filtro seguimiento añadir", "Apunta una candidatura nueva en tu seguimiento.",
                "ejemplos:\n  filtro seguimiento añadir --empresa Acme --puesto \"Desarrolladora junior\" --canal LinkedIn --contacto \"Marta Ruiz\"\n"
                "  filtro seguimiento añadir --oferta oferta.txt --estado enviada\n\n"
                "Con --oferta, el puesto, la empresa y el enlace salen de la oferta si se pueden leer, y la oferta se copia a la carpeta ofertas/ si no está.")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    p.add_argument("--empresa", metavar="NOMBRE", help="nombre de la empresa (con --oferta, sale de la oferta si no lo pones)")
    p.add_argument("--puesto", metavar="PUESTO", help="el puesto al que te presentas")
    p.add_argument("--oferta", metavar="ARCHIVO", help="archivo con la oferta (o su texto entre comillas): se guarda en ofertas/")
    p.add_argument("--canal", metavar="CANAL", help="por dónde te presentas: LinkedIn, portal de empleo, correo, espontánea…")
    p.add_argument("--contacto", metavar="NOMBRE", help="la persona con la que hablas (para los mensajes)")
    p.add_argument("--enlace", metavar="URL", help="enlace a la oferta")
    p.add_argument("--proyecto", metavar="NOMBRE", help="el proyecto que destacas en esta candidatura (para ver cuál te responde más)")
    p.add_argument("--estado", metavar="ESTADO", default="por-enviar", help="estado inicial (por defecto por-enviar)")
    p.add_argument("--idioma", choices=("es", "en"), default="es", help="idioma de los mensajes de esta candidatura (en, si la oferta es en inglés)")
    p.add_argument("--sin-color", action="store_true", help="desactiva los colores")
    return p


def parser_seguimiento_hecho() -> argparse.ArgumentParser:
    p = _parser("filtro seguimiento hecho", "Marca como hecha la acción de «Esta semana» de una candidatura (por ejemplo, que ya has enviado el seguimiento).",
                "ejemplos:\n  filtro seguimiento hecho Acme\n  filtro seguimiento hecho 3\n\n"
                "Si la acción es pasar de «por enviar» a «enviada» (o cerrar la candidatura), cambia el estado; si no, la apunta como hecha "
                "para que no vuelva a salir hasta que toque la siguiente (el último seguimiento sale una semana después del primero).")
    p.add_argument("candidatura", help="su número en la lista (1, 2…) o el nombre de la empresa")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    p.add_argument("--sin-color", action="store_true", help="desactiva los colores")
    return p


def parser_seguimiento_estado() -> argparse.ArgumentParser:
    p = _parser("filtro seguimiento estado", "Cambia el estado de una candidatura y apunta la fecha del cambio.",
                "ejemplos:\n  filtro seguimiento estado Acme enviada\n  filtro seguimiento estado 3 entrevista --nota \"con la CTO el jueves\"\n\n"
                "Estados: " + ", ".join(datos.seguimiento()["estados"]))
    p.add_argument("candidatura", help="su número en la lista (1, 2…) o el nombre de la empresa")
    p.add_argument("estado", help="el estado nuevo: " + ", ".join(datos.seguimiento()["estados"]))
    p.add_argument("--nota", metavar="TEXTO", help="una nota que se añade a la candidatura con la fecha de hoy")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    p.add_argument("--sin-color", action="store_true", help="desactiva los colores")
    return p


def parser_seguimiento_mensaje() -> argparse.ArgumentParser:
    p = _parser("filtro seguimiento mensaje", "Te da el mensaje que toca enviar en esta candidatura, ya rellenado con lo que sé.",
                "ejemplos:\n  filtro seguimiento mensaje Acme\n  filtro seguimiento mensaje 3 --numero 6      un mensaje concreto (del 1 al 19)\n\n"
                "Lo que no sé (el nombre de la persona, por ejemplo) queda entre corchetes para que lo completes.")
    p.add_argument("candidatura", help="su número en la lista (1, 2…) o el nombre de la empresa")
    p.add_argument("--numero", type=int, metavar="N", help="el mensaje número N en lugar del que toca por el estado")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    p.add_argument("--sin-color", action="store_true", help="desactiva los colores")
    return p


def _datos_de_oferta(texto: str) -> Dict[str, str]:
    """Empresa, puesto y enlace que se pueden leer de una oferta: las líneas «Empresa:» y «Enlace:» o la primera dirección web."""
    salida = {"puesto": modulo_oferta.titulo_de(texto)}
    # «Puesto — Empresa (Ciudad)», «Puesto · Empresa»: se parte la línea entera, no el título ya recortado con «…» (K45: iba a un reclutador)
    partes = re.split(r"\s+(?:—|–|·|\||-)\s+", modulo_oferta.primera_linea(texto), maxsplit=1)
    empresa = re.sub(r"\s*\([^)]*\)\s*$", "", partes[1]).strip() if len(partes) == 2 else ""
    if empresa and partes[0].strip() and len(empresa) <= 60:
        puesto = partes[0].strip()
        salida["puesto"], salida["empresa"] = (puesto if len(puesto) <= 80 else puesto[:77].rstrip() + "…"), empresa
    for clave, patron in (("empresa", r"^\s*(?:empresa|company)\s*:\s*(.+)$"), ("enlace", r"^\s*(?:enlace|url|link)\s*:\s*(\S+)")):
        m = re.search(patron, texto, re.I | re.M)
        if m:
            salida[clave] = m.group(1).strip()
    if "enlace" not in salida:
        m = re.search(r"https?://[^\s<>\"')]+", texto)
        if m:
            salida["enlace"] = m.group(0).rstrip(".,;")
    return salida


def _guardar_oferta_en_candidatura(c: cand.Candidatura, fuente: str, texto: str) -> Path:
    """Copia la oferta a ofertas/ (con el nombre de su empresa y puesto) si todavía no está."""
    carpeta = c.ruta("ofertas")
    carpeta.mkdir(parents=True, exist_ok=True)
    origen = Path(fuente).expanduser()
    if origen.is_file():
        try:
            if origen.resolve().parent == carpeta.resolve():
                return origen
        except OSError:
            pass
    for existente in c.ofertas():
        try:
            if existente.read_text(encoding="utf-8", errors="replace").strip() == texto.strip():
                return existente
        except OSError:
            continue
    base = ejecucion._slug(origen.stem if origen.is_file() else modulo_oferta.titulo_de(texto)).lower()[:40].strip("-") or "oferta"
    destino, n = carpeta / f"{base}.txt", 2
    while destino.exists():
        destino = carpeta / f"{base}-{n}.txt"
        n += 1
    destino.write_text(texto.strip() + "\n", encoding="utf-8")
    return destino


def _seguimiento_anadir(argv: List[str], hoy: date) -> int:
    args = parser_seguimiento_anadir().parse_args(argv)
    c, fallo = _candidatura_obligatoria(args.carpeta, "seguimiento")
    if fallo is not None:
        return fallo
    empresa, puesto, enlace, guardada = args.empresa or "", args.puesto or "", args.enlace or "", None
    try:
        if args.oferta:
            texto = modulo_cv.leer_oferta_pasada(args.oferta)
            de_oferta = _datos_de_oferta(texto)
            empresa, puesto, enlace = empresa or de_oferta.get("empresa", ""), puesto or de_oferta["puesto"], enlace or de_oferta.get("enlace", "")
            guardada = _guardar_oferta_en_candidatura(c, args.oferta, texto)
        if not empresa.strip():
            return _error("falta la empresa: añade --empresa «Nombre» (con --oferta, la empresa solo se lee si la oferta tiene una línea «Empresa: …»).", "seguimiento")
        tabla = contexto.leer_seguimiento(c)
        fila = seguimiento.añadir(tabla, empresa, hoy, args.estado, puesto, enlace, canal=args.canal or "", contacto=args.contacto or "",
                                  proyecto_destacado=args.proyecto or "", tipo="Oferta" if args.oferta else "",
                                  idioma="en" if args.idioma == "en" else "")
        seguimiento.guardar(tabla)
    except (seguimiento.ErrorSeguimiento, modulo_cv.ErrorCV) as exc:
        return _error(str(exc), "seguimiento")
    print(f"Apuntada la candidatura {fila.numero}: {fila.empresa}" + (f" · {fila.get('puesto')}" if fila.get("puesto") else "") + f" ({fila.etiqueta_estado}).")
    if guardada is not None:
        print(f"Oferta guardada en {guardada}")
    print(f"Archivo: {tabla.ruta}")
    return 0


def _seguimiento_estado(argv: List[str], hoy: date) -> int:
    args = parser_seguimiento_estado().parse_args(argv)
    c, fallo = _candidatura_obligatoria(args.carpeta, "seguimiento")
    if fallo is not None:
        return fallo
    try:
        tabla = contexto.leer_seguimiento(c)
        fila = seguimiento.buscar_fila(tabla, args.candidatura)
        antes = fila.etiqueta_estado
        nuevo = seguimiento.cambiar_estado(fila, args.estado, hoy, args.nota or "")
        seguimiento.guardar(tabla)
    except seguimiento.ErrorSeguimiento as exc:
        return _error(str(exc), "seguimiento")
    print(f"{fila.numero}. {fila.empresa}: {antes} → {datos.seguimiento()['estados'][nuevo]} ({hoy.isoformat()}).")
    siguiente = [r for r in datos.seguimiento()["reglas"] if r["estado"] == nuevo]
    if datos.seguimiento()["mensajes_por_estado"].get(nuevo):
        print(f"Cuando toque escribir, tienes el mensaje con: filtro seguimiento mensaje {fila.numero}")
    elif siguiente:
        print(f"Te avisaré en «Esta semana»: {siguiente[0]['accion'].lower()}.")
    return 0


def _seguimiento_hecho(argv: List[str], hoy: date) -> int:
    args = parser_seguimiento_hecho().parse_args(argv)
    c, fallo = _candidatura_obligatoria(args.carpeta, "seguimiento")
    if fallo is not None:
        return fallo
    try:
        tabla = contexto.leer_seguimiento(c)
        fila = seguimiento.buscar_fila(tabla, args.candidatura)
        pendientes = [a for a in seguimiento.esta_semana(tabla, hoy) if a["fila"] == fila.numero]
        if not pendientes:
            return _error(f"para {fila.empresa} ({fila.etiqueta_estado}) no hay ninguna acción pendiente esta semana.", "seguimiento")
        accion = pendientes[0]
        antes = fila.etiqueta_estado
        seguimiento.marcar_hecha(fila, accion["regla"], hoy)
        seguimiento.guardar(tabla)
    except seguimiento.ErrorSeguimiento as exc:
        return _error(str(exc), "seguimiento")
    cambio = f" ({antes} → {fila.etiqueta_estado})" if fila.etiqueta_estado != antes else ""
    print(f"{fila.numero}. {fila.empresa}: hecho · {accion['accion']}{cambio}.")
    return 0


def _seguimiento_mensaje(argv: List[str], hoy: date) -> int:
    args = parser_seguimiento_mensaje().parse_args(argv)
    c, fallo = _candidatura_obligatoria(args.carpeta, "seguimiento")
    if fallo is not None:
        return fallo
    try:
        tabla = contexto.leer_seguimiento(c)
        fila = seguimiento.buscar_fila(tabla, args.candidatura)
    except seguimiento.ErrorSeguimiento as exc:
        return _error(str(exc), "seguimiento")
    cfg = datos.seguimiento()
    if args.numero is not None:
        numeros = [args.numero]
        if seguimiento.mensajes.por_numero(args.numero) is None:
            return _error(f"no existe el mensaje {args.numero}: son del 1 al {len(seguimiento.mensajes.todos())}.", "seguimiento")
    else:
        numeros = seguimiento.mensajes_que_tocan(tabla, fila, hoy)
        if not numeros:
            numeros = list(cfg["mensajes_por_estado"].get(fila.estado, []))
            if fila.estado == "por-enviar":
                numeros = [seguimiento.mensaje_de_envio(fila)]
            elif fila.estado == "enviada" and set(fila.hechas()) & {"seguimiento", "seguimiento-final"}:
                numeros = [13]      # ya hiciste el primer seguimiento: el que sigue (o el último que enviaste) es el segundo
            numeros = [seguimiento.mensajes.para_idioma(n, fila.idioma) for n in numeros]
        if not numeros:
            motivo = cfg["mensaje_por_estado_nota"].get(fila.estado, "No hay un mensaje pensado para esta etapa.")
            return _error(f"para {fila.empresa} ({fila.etiqueta_estado}) no hay un mensaje que toque. {motivo} Puedes ver uno concreto con --numero N.", "seguimiento")
    dias = seguimiento.dias_desde(fila, hoy)
    valores = seguimiento.mensajes.valores_de(contexto.contexto_mensajes(c, fila.idioma, fila.campos.get("proyecto_destacado", ""), contexto.texto_de_oferta(c, fila)), fila.campos, dias)
    color = terminal.Color(terminal.color_activo(args.sin_color))
    print(color.b(f"{fila.numero}. {fila.empresa}") + color.dim(f" · {fila.etiqueta_estado}"))
    for n in numeros:
        m = seguimiento.mensajes.preparar(n, valores)
        print("\n" + color.b(f"Mensaje {m['numero']}: {m['titulo']}") + "\n")
        texto = m["texto"]
        for pendiente in m["pendientes"]:
            texto = texto.replace(pendiente, color.medio(pendiente) if color.activo else pendiente)
        print(textwrap.fill(texto, 100) if not color.activo else texto)
        if m["pendientes"]:
            print(color.dim("\nCompleta lo que está entre corchetes: " + ", ".join(m["pendientes"])))
    return 0


def main_seguimiento(argv: List[str], hoy: Optional[date] = None) -> int:
    hoy = hoy or date.today()
    antes = []      # `--carpeta X` y `--sin-color` pueden ir antes de la acción: se pasan detrás
    i = 0
    while i < len(argv) and argv[i] not in ACCIONES_SEGUIMIENTO:
        if argv[i] == "--carpeta" and i + 1 < len(argv):
            antes += argv[i:i + 2]
            i += 2
        elif argv[i].startswith("--carpeta=") or argv[i] == "--sin-color":
            antes.append(argv[i])
            i += 1
        else:
            break
    if antes and i < len(argv) and argv[i] in ACCIONES_SEGUIMIENTO:
        argv = [argv[i], *argv[i + 1:], *antes]
    if argv and argv[0] in ACCIONES_SEGUIMIENTO:
        accion, resto = argv[0], argv[1:]
        if accion in ("añadir", "anadir"):
            return _seguimiento_anadir(resto, hoy)
        return {"estado": _seguimiento_estado, "hecho": _seguimiento_hecho}.get(accion, _seguimiento_mensaje)(resto, hoy)
    args = parser_seguimiento().parse_args(argv)
    c, fallo = _candidatura_obligatoria(args.carpeta, "seguimiento")
    if fallo is not None:
        return fallo
    try:
        _, informe = contexto.informe_de_seguimiento(c, hoy)
    except seguimiento.ErrorSeguimiento as exc:
        return _error(str(exc), "seguimiento")
    return _emitir(informe, args, args.json == "-")


# ---------------------------------------------------------------------------
# filtro importar
EJEMPLOS_IMPORTAR = """ejemplos:
  filtro importar offerscan ../offerscan/data/offerscan.sqlite
  filtro importar offerscan ../offerscan/data/offerscan.sqlite --junior lucia --max 20
  filtro importar offerscan informe.jsonl            solo crea filas en tu seguimiento (el informe no trae la descripción)

Con la base de datos de offerscan se guardan, de cada oferta evaluada con encaje «top» o «review», un .txt en tu carpeta ofertas/ y una
fila «por enviar» en tu seguimiento. La base de datos se abre solo para leer: no se cambia nada en offerscan. Repetir la importación no
duplica nada: el enlace de la oferta es la clave."""


def parser_importar() -> argparse.ArgumentParser:
    p = _parser("filtro importar", "Importa ofertas de otra herramienta a tu carpeta ofertas/ y a tu seguimiento de candidaturas (por ahora, offerscan).", EJEMPLOS_IMPORTAR)
    p.add_argument("origen", choices=["offerscan"], help="de dónde importar")
    p.add_argument("ruta", help="la base de datos data/offerscan.sqlite, su carpeta, o el informe .jsonl o .csv de «offerscan report»")
    p.add_argument("--junior", metavar="PERFIL", help="el perfil de offerscan a importar (obligatorio si la base de datos tiene varios)")
    p.add_argument("--max", type=int, default=importar_offerscan.MAX_POR_DEFECTO, metavar="N", help="cuántas ofertas importar, por orden de encaje (por defecto 30)")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    return p


def main_importar(argv: List[str], hoy: Optional[date] = None) -> int:
    args = parser_importar().parse_args(argv)
    hoy = hoy or date.today()
    c, fallo = _candidatura_obligatoria(args.carpeta, "importar")
    if fallo is not None:
        return fallo
    try:
        tabla = contexto.leer_seguimiento(c)
        r = importar_offerscan.importar(Path(args.ruta).expanduser(), c.ruta("ofertas"), tabla, hoy, args.junior, args.max)
        seguimiento.guardar(tabla)
    except (importar_offerscan.ErrorImportar, seguimiento.ErrorSeguimiento) as exc:
        return _error(str(exc), "importar")
    print(f"Importado de {r['origen']}" + (f" (perfil {r['perfil']})" if r["perfil"] else "") + ":")
    print(f"  {plural(r['ofertas'], 'oferta nueva', 'ofertas nuevas')} en {c.ruta('ofertas')}")
    print(f"  {plural(r['filas'], 'candidatura nueva', 'candidaturas nuevas')} por enviar en {tabla.ruta}")
    if r["repetidas"]:
        print(f"  {r['repetidas']} ya estaban: no las he duplicado.")
    for aviso in r["avisos"]:
        print("  ! " + aviso)
    return 0


# ---------------------------------------------------------------------------
# filtro github
EJEMPLOS_GITHUB = """ejemplos:
  filtro github tu-usuario
  filtro github https://github.com/tu-usuario --abrir
  filtro github tu-usuario --repos 6        audita hasta 6 repos (el máximo)
  filtro github tu-usuario --min 70         falla (código 1) si la nota es menor de 70
  filtro github tu-usuario --json antes.json
  filtro github tu-usuario --comparar antes.json

Con la variable GITHUB_TOKEN (o GH_TOKEN) lee tus repos fijados; sin ella, revisa los propios más recientes y con más
estrellas. Un token sin permisos basta: se crea en https://github.com/settings/personal-access-tokens.
Cada repo se clona con git; si no lo tienes, se descarga su zip de GitHub (sin historial de commits)."""


def parser_github() -> argparse.ArgumentParser:
    p = _parser("filtro github",
                "Revisa tu perfil de GitHub como lo ve un tech lead: README de perfil, bio, repos fijados y la nota de cada proyecto "
                "destacado. La nota mezcla los proyectos (75 %) y el perfil (25 %).", EJEMPLOS_GITHUB)
    p.add_argument("usuario", help="tu usuario de GitHub (o la URL de tu perfil)")
    p.add_argument("--repos", type=int, default=4, metavar="N", help="cuántos repos auditar (por defecto 4, máximo 6)")
    p.add_argument("--comparar", metavar="JSON", help="compara con un resultado anterior guardado con --json")
    p.add_argument("--min", type=int, metavar="NOTA", help="termina con código 1 si la nota es menor")
    p.add_argument("--top", type=int, default=5, metavar="N", help="número de prioridades a mostrar (por defecto 5)")
    _opciones_comunes(p, "filtro-github.html")
    return p


def main_github(argv: List[str]) -> int:
    args = parser_github().parse_args(argv)
    anterior = None
    if args.comparar:
        anterior, fallo = _leer_anterior(args.comparar, "github")
        if fallo:
            return _error(fallo)
    salida_json = args.json == "-"
    token = red.token_github(usar_gh=False)
    decir = (lambda s: None) if salida_json else (lambda s: print(s, file=sys.stderr))
    decir(f"Leyendo el perfil de {args.usuario} en GitHub…")
    try:
        informe = modulo_github.auditar(args.usuario, token=token, n=max(1, min(modulo_github.MAX_REPOS, args.repos)), progreso=decir)
    except red.ErrorGitHub as exc:
        return _error(str(exc), "github")
    if anterior:
        informe.comparacion = puntuacion.comparar(informe, anterior)
    return _emitir(informe, args, salida_json)


# ---------------------------------------------------------------------------
# filtro empresas
EJEMPLOS_EMPRESAS = """ejemplos:
  filtro empresas --ciudad valencia --lenguaje java --lenguaje typescript
  filtro empresas --ciudad "san sebastián" --ciudad donostia --lenguaje python
  filtro empresas --ciudad sevilla --lenguaje javascript --csv sevilla.csv --max 500
  filtro empresas --ciudad madrid --abrir
  filtro empresas --ciudad valencia --lenguaje java --a-seguimiento    y las añade a tus candidaturas como «por enviar»

Necesita un token de GitHub: define GITHUB_TOKEN con un token sin permisos (solo lectura pública) o inicia sesión
con «gh auth login» y añade --usar-gh para que se use el suyo. También vale el token guardado en tu candidatura. Solo se guardan empresas y recuentos, nunca nombres ni usuarios de personas.
El CSV usa las columnas del tracker de candidaturas, listo para abrirlo en una hoja de cálculo. Con --a-seguimiento, cada empresa se añade
a candidaturas.csv de tu carpeta mi-candidatura (tipo Empresa, canal espontánea), sin repetir las que ya tienes."""


def parser_empresas() -> argparse.ArgumentParser:
    p = _parser("filtro empresas",
                "Busca empresas con equipo técnico en tu ciudad a partir de los perfiles públicos de GitHub: en qué empresas dicen trabajar "
                "los desarrolladores de tu ciudad que usan tu lenguaje y qué organizaciones de GitHub tienen sede allí. "
                "No pone nota: te da una lista de pistas para empezar a investigar.", EJEMPLOS_EMPRESAS)
    p.add_argument("--ciudad", action="append", required=True, metavar="CIUDAD",
                   help="ciudad tal como la escribe la gente en su perfil; repite la opción para variantes (valencia, «valència»)")
    p.add_argument("--lenguaje", action="append", default=[], metavar="LENGUAJE",
                   help="lenguaje de GitHub: java, typescript, javascript, python, kotlin, php, c#… (repetible)")
    p.add_argument("--usar-gh", action="store_true", help="si no hay GITHUB_TOKEN ni token guardado, usa el de tu sesión de la CLI de GitHub (gh auth login)")
    p.add_argument("--max", type=int, default=300, metavar="N", help="perfiles de desarrolladores a revisar (por defecto 300)")
    p.add_argument("--max-orgs", type=int, default=100, metavar="N", help="organizaciones a revisar por ciudad (por defecto 100)")
    p.add_argument("--csv", metavar="RUTA", default="empresas.csv", help="CSV con las columnas del tracker de candidaturas (por defecto empresas.csv)")
    p.add_argument("--top", type=int, default=25, metavar="N", help="empresas a mostrar en la terminal (por defecto 25)")
    p.add_argument("--a-seguimiento", action="store_true", help="añade cada empresa a tus candidaturas (candidaturas.csv) como «por enviar», sin duplicar")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura para --a-seguimiento (por defecto ./{cand.NOMBRE_CARPETA} o ~/{cand.NOMBRE_CARPETA})")
    _opciones_comunes(p, "filtro-empresas.html")
    return p


SIN_TOKEN = (
    "esta búsqueda necesita un token de GitHub y no encuentro ninguno. Tienes dos formas de conseguirlo:\n"
    "  1. Crea un token sin permisos en https://github.com/settings/personal-access-tokens y defínelo:\n"
    "       Windows (PowerShell):  $env:GITHUB_TOKEN = \"tu-token\"\n"
    "       macOS y Linux:         export GITHUB_TOKEN=tu-token\n"
    "  2. O inicia sesión con la CLI de GitHub y pide que se use su token con --usar-gh:  gh auth login\n"
    "     (si no la tienes: winget install --id GitHub.cli en Windows, brew install gh en macOS, sudo apt install gh en Linux)"
)


def _token_guardado(carpeta: Optional[str]) -> Optional[str]:
    """El token de GitHub guardado en la candidatura, si hay una y se puede leer."""
    ruta, _ = cand.buscar(carpeta)
    if ruta is None:
        return None
    try:
        return cand.leer(ruta).token_github or None
    except cand.ErrorCandidatura:
        return None


def main_empresas(argv: List[str], hoy: Optional[date] = None) -> int:
    args = parser_empresas().parse_args(argv)
    c = None
    if args.a_seguimiento:      # se comprueba antes de la búsqueda, que tarda minutos
        c, fallo = _candidatura_obligatoria(args.carpeta, "empresas")
        if fallo is not None:
            return fallo
    # Como `github` y `repo --online`: solo GITHUB_TOKEN/GH_TOKEN o el token guardado en la candidatura; el de la sesión de gh solo con --usar-gh (G25).
    token = red.token_github(usar_gh=False) or (c.token_github if c is not None else _token_guardado(args.carpeta))
    de_gh = False
    if not token and args.usar_gh:
        token = red.token_github(usar_gh=True)
        de_gh = bool(token)
    if not token:
        return _error(SIN_TOKEN, "empresas")
    salida_json = args.json == "-"
    decir = (lambda s: None) if salida_json else (lambda s: print(s, file=sys.stderr))
    if de_gh:
        decir("Uso el token de tu sesión de gh (GitHub CLI), porque lo has pedido con --usar-gh.")
    decir("Buscando en GitHub (puede tardar varios minutos: va despacio a propósito, GitHub permite 30 consultas por minuto)…")
    try:
        informe = modulo_empresas.buscar([x.strip() for x in args.ciudad], [x.strip().lower() for x in args.lenguaje], token,
                                         max_perfiles=max(1, args.max), max_orgs=max(0, args.max_orgs), progreso=decir)
    except red.ErrorGitHub as exc:
        return _error(str(exc), "empresas")
    extra: List[Tuple[str, Path]] = []
    if not salida_json:
        ruta = Path(args.csv).expanduser().resolve()
        ruta.write_text(modulo_empresas.a_csv(informe), encoding="utf-8")
        extra.append(("CSV para tu tracker", ruta))
    if c is not None:
        try:
            tabla = contexto.leer_seguimiento(c)
            r = seguimiento.añadir_empresas(tabla, informe.extra.get("empresas", []), hoy or date.today())
            seguimiento.guardar(tabla)
        except seguimiento.ErrorSeguimiento as exc:
            return _error(str(exc), "empresas")
        decir(f"Añadidas a tus candidaturas: {plural(r['añadidas'], 'nueva', 'nuevas')} por enviar"
              + (f", {r['repetidas']} que ya tenías" if r["repetidas"] else "") + (f", {plural(r['omitidas'], 'omitida', 'omitidas')} por no ser empresas" if r["omitidas"] else "")
              + f" ({tabla.ruta}).")
        extra.append(("Tus candidaturas", tabla.ruta))
    return _emitir(informe, args, salida_json, extra_escritos=extra)


# ---------------------------------------------------------------------------
def parser_panel() -> argparse.ArgumentParser:
    p = _parser("filtro panel", "Abre Filtro Junior en tu navegador: el mismo trabajo que la terminal, con pantallas y botones.",
                "ejemplos:\n  filtro panel                  abre el panel y el navegador\n  filtro panel --sin-navegador  no abre el navegador (te da la dirección)\n\n"
                "El panel solo escucha en tu ordenador (127.0.0.1) y se cierra al cerrar esta ventana.")
    p.add_argument("--carpeta", metavar="RUTA", help=f"carpeta de la candidatura (por defecto, junto al programa o ./{cand.NOMBRE_CARPETA})")
    p.add_argument("--puerto", type=int, default=0, metavar="N", help="puerto del panel (por defecto uno libre)")
    p.add_argument("--sin-navegador", action="store_true", help="no abre el navegador")
    return p


def main_panel(argv: List[str]) -> int:
    args = parser_panel().parse_args(argv)
    from .panel import arrancar  # solo si se usa: no carga el servidor para el resto de comandos
    return arrancar(args.carpeta, args.puerto, not args.sin_navegador)


# ---------------------------------------------------------------------------
# filtro profundo
EJEMPLOS_PROFUNDO = """ejemplos:
  filtro profundo cv Lucia-Ramos-CV.pdf --prompt             imprime el texto que pegarás en tu chat de IA (sin tus datos personales)
  filtro profundo linkedin export.zip --prompt --salida p.txt   lo guarda en un archivo
  filtro profundo repo ../pistalibre --prompt                el README y lo que ha medido el programa del código
  filtro profundo cv --respuesta respuesta.json              valida lo que te contestó la IA y lo guarda en historial/

El programa no se conecta a ninguna IA ni envía nada: tú pegas el texto donde quieras y vuelves con la respuesta. Antes de armar el texto quita
tu correo, teléfono, DNI, dirección, fecha de nacimiento y tu nombre. La opinión de la IA se enseña aparte y no cambia tu nota."""


def parser_profundo() -> argparse.ArgumentParser:
    p = _parser("filtro profundo",
                "Análisis profundo con tu IA: arma un texto anonimizado para que lo pegues en el chat que uses y lee la respuesta que te devuelva.",
                EJEMPLOS_PROFUNDO)
    p.add_argument("tipo", choices=["cv", "linkedin", "repo"], help="qué analizar")
    p.add_argument("objetivo", nargs="?", help="el CV, el export de LinkedIn (zip o carpeta) o la carpeta del repositorio (con tu candidatura, el CV y el export se buscan solos)")
    p.add_argument("--prompt", action="store_true", help="imprime el texto para pegar en tu IA")
    p.add_argument("--salida", metavar="ARCHIVO", help="guarda el texto en un archivo en vez de imprimirlo")
    p.add_argument("--respuesta", metavar="ARCHIVO", help="archivo con la respuesta de tu IA (un bloque JSON): se valida y se guarda en historial/")
    p.add_argument("--carpeta", metavar="DIR", help="carpeta mi-candidatura (por defecto se busca sola)")
    return p


def main_profundo(argv: List[str]) -> int:
    args = parser_profundo().parse_args(argv)
    c, fallo = _candidatura_opcional(args.carpeta, "profundo")
    if fallo is not None:
        return fallo
    if args.respuesta:
        try:
            texto = Path(args.respuesta).expanduser().read_text(encoding="utf-8", errors="replace")
            opinion = profundo_respuesta.leer(texto, args.tipo)
        except OSError:
            return _error(f"no puedo leer «{args.respuesta}».", "profundo")
        except profundo_respuesta.ErrorRespuesta as exc:
            return _error(str(exc), "profundo")
        print(profundo_uso.texto_opinion(opinion))
        if c is not None:
            print(f"Guardada en {profundo_uso.guardar(ejecucion.carpeta_historial(c), opinion, datetime.now())}", file=sys.stderr)
        else:
            print("No he encontrado tu candidatura, así que no la guardo en el historial (crea una con: filtro inicio).", file=sys.stderr)
        return 0
    if not args.prompt and not args.salida:
        return _error("indica --prompt (para sacar el texto) o --respuesta ARCHIVO (para leer la respuesta). Prueba: filtro profundo --help", "profundo")
    objetivo = args.objetivo
    if not objetivo and c is not None:
        if args.tipo == "cv":
            objetivo = str(c.cv()) if c.cv() else None
        elif args.tipo == "linkedin" and modulo_linkedin.lectura.hay_export(c.ruta("linkedin")):
            objetivo = str(c.ruta("linkedin"))
    try:
        p = profundo_uso.prompt_de(args.tipo, objetivo, c.nombre if c else "")
    except (ValueError, modulo_cv.ErrorCV, modulo_linkedin.ErrorLinkedIn) as exc:
        return _error(str(exc), "profundo")
    quitado = ", ".join(p.quitados) if p.quitados else "nada que quitar"
    print(f"Datos personales sustituidos por marcas: {quitado}." + (" El material era largo y lo he acortado." if p.recortado else ""), file=sys.stderr)
    if not p.nombre_detectado:
        print(datos.analisis_profundo()["avisos"]["sin_nombre"], file=sys.stderr)
    if args.salida:
        try:
            Path(args.salida).expanduser().write_text(p.texto, encoding="utf-8")
        except OSError:
            return _error(f"no puedo escribir en «{args.salida}».", "profundo")
        print(f"Texto guardado en {args.salida}. Pégalo en tu IA y guarda su respuesta para: filtro profundo {args.tipo} --respuesta archivo.json", file=sys.stderr)
    else:
        print(p.texto)
    return 0


COMANDOS_MAIN = {"inicio": main_inicio, "plan": main_plan, "repo": main_repo, "cv": main_cv, "oferta": main_oferta, "coherencia": main_coherencia,
                 "linkedin": main_linkedin, "entrevista": main_entrevista, "demanda": main_demanda, "seguimiento": main_seguimiento,
                 "importar": main_importar, "github": main_github, "empresas": main_empresas, "panel": main_panel, "profundo": main_profundo}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--sin-color" in argv:
        # Vale delante o detrás del comando y en todos, también en los que no lo declaran (inicio, profundo…).
        anterior = terminal.sin_color_global(True)
        try:
            return _main([a for a in argv if a != "--sin-color"])
        finally:
            terminal.sin_color_global(anterior)
    return _main(argv)


def _main(argv: List[str]) -> int:
    _utf8_streams()
    if not argv:
        # Con doble clic en FiltroJunior.exe no hay argumentos: se abre el panel.
        return main_panel([]) if entorno.congelado() else _mostrar_portada()
    primero = argv[0]
    if primero in ("-h", "--help"):
        print(ayuda_general())
        return 0
    if primero == "--version":
        print(f"filtro {__version__}")
        return 0
    if primero in COMANDOS_MAIN:
        return COMANDOS_MAIN[primero](argv[1:])
    return _error(f"«{primero}» no es un comando. Los comandos son: " + ", ".join(c[0] for c in COMANDOS) + ". Prueba: filtro --help")


if __name__ == "__main__":
    raise SystemExit(main())
