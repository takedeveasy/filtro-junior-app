"""Lo que hace el panel: las mismas funciones que usa la terminal, sin HTTP por medio (así se prueban sin navegador)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlparse

from .. import __version__, entorno, red
from .. import plan as modulo_plan
from ..informes import html as informe_html
from ..informes import json as informe_json
from ..modulos import buscador, seguimiento
from ..modulos import cv as modulo_cv
from ..modulos import demanda as modulo_demanda
from ..modulos import empresas as modulo_empresas
from ..modulos import entrevista as modulo_entrevista
from ..modulos import oferta as modulo_oferta
from ..modulos.coherencia.perfil import perfil_de
from ..modulos.cv.lectura import FALTA_LECTOR_PDF_PANEL, ErrorCVDanado, comprobar_legible
from ..modulos.linkedin import lectura as lectura_linkedin
from ..modulos.linkedin import pdf as pdf_linkedin
from ..modulos.profundo import respuesta as profundo_respuesta
from ..modulos.profundo import uso as profundo_uso
from ..modulos.repo import auditar as auditar_repo
from ..modulos.repo.repo import borrar_temporal, cargar, es_url, obtener
from ..nucleo import contacto, datos, glosario
from ..nucleo.modelo import Informe
from ..nucleo.textos import para_panel
from ..plan import candidatura as cand
from ..plan import contexto, ejecucion
from ..plan import inicio as asistente_inicio
from ..plan.candidatura import Candidatura
from .trabajos import ErrorPanel
from .trabajos import mensaje_amable as mensaje_de

MAX_CV = 20 * 1024 * 1024
MAX_NOMBRE_CV = 120      # Windows rechaza rutas muy largas y el error que salía («No encuentro un archivo…») no decía por qué
EXTENSIONES_PLANTILLA = {".docx": "Word", ".pdf": "PDF", ".tex": "LaTeX", ".md": "Texto"}
SECCIONES_PLANTILLA = {".pdf": "pdf", ".docx": "word", ".md": "texto", ".tex": "texto"}
MAX_VISTA_PLANTILLA = 200_000
USUARIO_GITHUB = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
CLAVE_VALIDA = re.compile(r"^[A-Za-z0-9-]{1,90}$")
BARRAS = re.compile(r"[\\/]")
PROHIBIDOS = re.compile(r'[<>:"|?*\x00-\x1f]')
SEPARADORES_REPOS = re.compile(r"[\n;]")
COMILLAS = " \t\"'"

SIN_TOKEN_EMPRESAS = (
    "Esta búsqueda necesita un token de GitHub y no tengo ninguno. Créalo gratis, sin marcar ningún permiso, en "
    "https://github.com/settings/personal-access-tokens y pégalo en la pantalla GitHub de este panel."
)


def elegir_carpeta_con_tkinter() -> Optional[str]:
    """Abre el selector de carpetas del sistema. Devuelve la ruta elegida, o None si se cancela."""
    try:
        import tkinter
        from tkinter import filedialog
    except ImportError:
        raise ErrorPanel("Este ordenador no puede abrir el selector de carpetas. Escribe la ruta de la carpeta en el cuadro de texto.") from None
    try:
        raiz = tkinter.Tk()
    except Exception:
        raise ErrorPanel("No puedo abrir el selector de carpetas aquí. Escribe la ruta de la carpeta en el cuadro de texto.") from None
    try:
        raiz.withdraw()
        raiz.attributes("-topmost", True)
        elegida = filedialog.askdirectory(parent=raiz, title="Elige la carpeta de tu proyecto", mustexist=True)
    finally:
        raiz.destroy()
    return str(Path(elegida)) if elegida else None


def abrir_con_el_sistema(ruta: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(str(ruta))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(ruta)])
    else:
        subprocess.Popen(["xdg-open", str(ruta)])


def nombre_de_archivo_seguro(nombre: str) -> str:
    """Solo el nombre (sin carpetas) y sin caracteres que Windows no admite."""
    base = BARRAS.split(nombre.strip())[-1]
    return PROHIBIDOS.sub("_", base).strip(" .")


def texto_legible(markdown: str) -> str:
    """El Markdown sin sus signos (##, **, >, `, listas) para leerlo en el panel: la copia que se descarga conserva el original."""
    salida = []
    for linea in markdown.splitlines():
        if re.fullmatch(r"\s*(-{3,}|\*{3,}|_{3,})\s*", linea):
            salida.append("")
            continue
        titulo = linea.lstrip().startswith("# ")
        linea = re.sub(r"^\s{0,3}#{1,6}\s+(.*)$", lambda m: m.group(1).upper() if titulo else m.group(1), linea)
        linea = re.sub(r"^(\s*)>\s?", r"\1", linea)
        linea = re.sub(r"^(\s*)- \[[ xX]\]\s+", r"\1☐ ", linea)
        linea = re.sub(r"^(\s*)[-*]\s+", r"\1• ", linea)
        linea = re.sub(r"(\*\*|__)(.+?)\1", r"\2", linea)
        linea = re.sub(r"`([^`]*)`", r"\1", linea)
        salida.append(linea)
    return "\n".join(salida)


def _corta_en_palabra(slug: str, largo: int) -> str:
    """Recorta un slug a `largo` sin partir la última palabra."""
    if len(slug) <= largo:
        return slug.strip("-")
    corte = slug[:largo]
    if slug[largo] != "-" and "-" in corte:
        corte = corte.rsplit("-", 1)[0]
    return corte.strip("-")


def _es_de_github(url: str) -> bool:
    if url.startswith("git@"):
        return url.startswith("git@github.com:")
    return (urlparse(url).hostname or "").lower() in ("github.com", "www.github.com")


class Acciones:
    def __init__(self, carpeta: Path, base_programa: Optional[Path] = None,
                 elegir_carpeta: Optional[Callable[[], Optional[str]]] = None,
                 auditar_github: Optional[Callable[..., Informe]] = None, clonador: Optional[Callable[[str], Path]] = None,
                 buscar_empresas: Optional[Callable[..., Informe]] = None, abrir_archivo: Optional[Callable[[Path], None]] = None,
                 carpeta_de_plantillas: Optional[Path] = None,
                 hoy: Optional[Callable[[], date]] = None, descargar: Optional[Callable[[str], str]] = None,
                 dormir: Optional[Callable[[float], None]] = None, repos_github: Optional[Callable[[str, Optional[str]], Any]] = None):
        self.carpeta = carpeta
        self.base_programa = base_programa if base_programa is not None else entorno.carpeta_programa()
        self.elegir_carpeta_fn = elegir_carpeta or elegir_carpeta_con_tkinter
        self.hoy = hoy or date.today
        self.auditar_github = auditar_github
        self.clonador = clonador
        self.buscar_empresas_fn = buscar_empresas
        self.abrir_archivo = abrir_archivo or abrir_con_el_sistema
        self.plantillas_dir = carpeta_de_plantillas if carpeta_de_plantillas is not None else (
            self.base_programa / "plantillas" if self.base_programa is not None else entorno.carpeta_plantillas())
        self.descargar = descargar          # para el buscador de ofertas (None: la red de verdad)
        self.dormir = dormir
        self.repos_github_fn = repos_github
        self.cerrojo = threading.RLock()

    # -- candidatura ---------------------------------------------------
    def leer(self) -> Optional[Candidatura]:
        """La candidatura guardada o None si todavía no existe. Si el archivo está mal, dice qué falla."""
        if not (self.carpeta / cand.ARCHIVO).is_file():
            return None
        return cand.leer(self.carpeta)

    def exigir(self) -> Candidatura:
        c = self.leer()
        if c is None:
            raise ErrorPanel("Primero cuéntame unas cosas en la pantalla Inicio.")
        return c

    def incidencia(self, pantalla: str, error: str) -> Dict[str, str]:
        """Texto para pegar en el correo de una incidencia (sin CV, repos ni tokens) y el enlace `mailto:` con él."""
        texto = contacto.texto_incidencia(__version__, pantalla, error)
        return {"texto": texto, "mailto": contacto.mailto(__version__, texto), "correo": contacto.correo()}

    def estado(self) -> Dict[str, Any]:
        error = ""
        try:
            c = self.leer()
        except cand.ErrorCandidatura as exc:
            c, error = None, str(exc)
        informes = self.carpeta / "informes"
        salida: Dict[str, Any] = {
            "version": __version__, "contacto": contacto.para_panel(__version__), "carpeta": str(self.carpeta),
            "hay_candidatura": c is not None, "error_candidatura": error,
            "formaciones": cand.formaciones(), "tratamientos": cand.tratamientos(), "glosario": glosario.para_panel(), "tecnologias": list(datos.cargar("tecnologias")),
            "ciudades": ["Remoto"] + list(datos.cargar("buscador")["provincias"]),
            "candidatura": None, "cv": None, "ofertas": [], "repos": [], "plan": None,
            "informes": {"github": (informes / "github.html").is_file(), "empresas": (informes / "empresas.html").is_file(),
                         "csv": (informes / "empresas.csv").is_file(), "coherencia": (informes / "coherencia.html").is_file(),
                         "linkedin": (informes / "linkedin.html").is_file(), "demanda": (informes / "demanda.html").is_file()},
            "linkedin": None, "candidaturas": None, "busqueda": None,
            "plantillas": self.plantillas(),
        }
        if c is None:
            return salida
        salida["candidatura"] = {"nombre": c.nombre, "formacion": c.formacion, "stack": c.stack, "ciudad": c.ciudad, "ciudades": c.ciudades(), "github": c.github,
                                 "repos": c.repos, "horas_semana": c.horas_semana, "tratamiento": c.tratamiento, "novato": c.novato, "tiene_token": bool(c.token_github),
                                 "carpeta_en_git": cand.en_repo_git(c.carpeta)}
        cv = c.cv()
        informe_cv = informes / "cv.html"
        problema_cv = informes / "cv-problema.txt"
        salida["cv"] = {"nombre": cv.name, "informe": informe_cv.is_file(),
                        "problema": problema_cv.read_text(encoding="utf-8") if problema_cv.is_file() else "",
                        "por_revisar": not problema_cv.is_file() and (not informe_cv.is_file() or informe_cv.stat().st_mtime < cv.stat().st_mtime)} if cv else None
        salida["ofertas"] = self.ofertas(c)
        resumen_repos = self._json_de(informes / "repos.json")
        salida["repos"] = [{"repo": r, "nombre": ejecucion.nombre_de_repo(c, r), "clave": ejecucion.clave_repo(c, r),
                            "informe": (informes / f"{ejecucion.clave_repo(c, r)}.html").is_file(), "url": es_url(r),
                            "resumen": resumen_repos.get(ejecucion.clave_repo(c, r))} for r in c.repos]
        b = buscador.leer_guardada(c.carpeta)
        if b:
            salida["busqueda"] = {"fecha": str(b.get("fecha", ""))[:16].replace("T", " "), "resumen": b.get("resumen", ""),
                                  "ofertas": sum(o.get("cubo") != "descartada" for o in b.get("ofertas", [])), "empresas": len(b.get("empresas", []))}
        salida["linkedin"] = {"hay_export": lectura_linkedin.hay_export(c.ruta("linkedin")), "informe": (informes / "linkedin.html").is_file(),
                              "del_pdf": pdf_linkedin.es_del_pdf(c.ruta("linkedin"))}
        # Lo que ya está hecho no se pide aunque el plan guardado sea de antes: Inicio refleja lo que hay ahora.
        hecho = {"cv": cv is not None and not (salida["cv"] or {}).get("problema"), "proyectos": bool(c.repos), "encaje": bool(salida["ofertas"]), "linkedin": salida["linkedin"]["hay_export"],
                 "github": bool(c.github)}
        previos = ejecucion.planes_anteriores(c)
        if previos:
            plan = self._resumen_plan(previos[-1])
            plan["falta"] = [f for f in plan["falta"] if not hecho.get(f["area"])]
            if cv is not None and salida["cv"]["problema"] and not any(f["area"] == "cv" for f in plan["falta"]):
                plan["falta"].insert(0, {"area": "cv", "nombre": "CV", "motivo": "No puedo leer tu CV.", "arreglo": salida["cv"]["problema"]})
            plan["desactualizado"] = self._cambios_desde(c, str(previos[-1].get("fecha", "")))
            salida["plan"] = plan
        salida["falta_sin_plan"] = [{"area": a, "nombre": n} for a, n in (("cv", "CV"), ("proyectos", "Proyectos"), ("encaje", "Ofertas")) if not hecho[a]]
        try:
            tabla = contexto.leer_seguimiento(c)
            acciones = seguimiento.esta_semana(tabla, self.hoy())
            salida["candidaturas"] = {"total": len(tabla.validas()), "acciones": len(acciones), "mensajes": seguimiento.mensajes_por_enviar(acciones)}
        except seguimiento.ErrorSeguimiento as exc:
            salida["candidaturas"] = {"total": 0, "acciones": 0, "mensajes": 0, "error": str(exc)}
        return salida

    @staticmethod
    def _cambios_desde(c: Candidatura, fecha: str) -> bool:
        """¿Has cambiado algo (datos, CV, ofertas, LinkedIn) después del último plan? Entonces el plan ya no cuenta todo."""
        try:
            cuando = datetime.fromisoformat(fecha).timestamp()
        except ValueError:
            return False
        rutas = [c.carpeta / cand.ARCHIVO]
        for carpeta in ("cv", "ofertas", "linkedin"):
            d = c.ruta(carpeta)
            if d.is_dir():
                rutas += [p for p in d.iterdir() if p.is_file()]
        return any(p.is_file() and p.stat().st_mtime > cuando + 1 for p in rutas)

    @staticmethod
    def _json_de(ruta: Path) -> Dict[str, Any]:
        try:
            crudo = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return crudo if isinstance(crudo, dict) else {}

    def _resumen_de_ofertas(self) -> Dict[str, Any]:
        """Encaje y señales de cada oferta analizada (lo escribe `escribir_informes_html`)."""
        return self._json_de(self.carpeta / "informes" / "ofertas.json")

    def ofertas(self, c: Optional[Candidatura] = None) -> List[Dict[str, Any]]:
        """Las ofertas guardadas con su informe, su encaje con el CV (None sin CV) y cuántas señales tiene de cada tipo."""
        c = c or self.exigir()
        resumen = self._resumen_de_ofertas()
        salida = []
        for o in c.ofertas():
            clave = "oferta-" + ejecucion._slug(o.stem)
            r = resumen.get(clave) or {}
            salida.append({"nombre": o.stem, "titulo": self._titulo_oferta(o), "clave": clave, "informe": (self.carpeta / "informes" / f"{clave}.html").is_file(),
                           "encaje": r.get("encaje"), "no_programacion": bool(r.get("no_programacion")), "requisitos": r.get("requisitos"),
                           "senales": r.get("senales") or {"alerta": 0, "info": 0, "positiva": 0}})
        return salida

    @staticmethod
    def _titulo_oferta(ruta: Path) -> str:
        """La primera línea del anuncio («Puesto · Empresa» si la guardó el buscador); sin ella, el nombre del archivo."""
        try:
            with ruta.open(encoding="utf-8", errors="replace") as f:
                primera = f.readline().strip().lstrip("#").strip()
        except OSError:
            primera = ""
        if not primera or ruta.suffix.lower() not in (".txt", ".md"):
            return ruta.stem.replace("-", " ").replace("_", " ").strip().capitalize()
        if len(primera) <= 80:
            return primera
        return primera[:80].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"   # un párrafo, no un título: se corta en una palabra

    @staticmethod
    def _resumen_plan(p: Dict[str, Any]) -> Dict[str, Any]:
        plan = (p.get("extra") or {}).get("plan") or {}
        siguiente = next((t for t in plan.get("tareas", []) if t.get("id") == plan.get("siguiente")), None)
        progreso = plan.get("progreso") or None
        return {
            "nota": int(p.get("nota", -1)), "letra": p.get("letra", ""), "etiqueta": p.get("etiqueta", ""), "resumen": p.get("resumen", ""),
            "fecha": str(p.get("fecha", ""))[:16].replace("T", " "), "tareas": len(plan.get("tareas", [])),
            "siguiente": {"titulo": siguiente["titulo"], "por_que": siguiente.get("por_que", ""), "como": siguiente.get("como", ""),
                          "horas": siguiente.get("horas")} if siguiente else None,
            "progreso": {"anterior": progreso["nota_anterior"], "delta": progreso["delta"], "resueltas": progreso["resueltas"],
                         "nuevas": progreso["nuevas"]} if progreso else None,
            "falta": [{"area": f.get("area", ""), "nombre": f["nombre"], "arreglo": f.get("arreglo", "")} for f in plan.get("falta", [])],
            "coherencia": plan.get("coherencia") or None,
            "bien": plan.get("bien") or [], "meta": plan.get("meta") or None,
            "candidaturas": ({"total": plan["candidaturas"]["total"], "mensajes": plan["candidaturas"]["mensajes_por_enviar"],
                              "vencida": plan["candidaturas"]["vencida"] and {"accion": plan["candidaturas"]["vencida"]["accion"], "empresa": plan["candidaturas"]["vencida"]["empresa"],
                                                                              "explicacion": plan["candidaturas"]["vencida"]["explicacion"]},
                              "acciones": [{"accion": a["accion"], "empresa": a["empresa"], "fila": a["fila"], "vencida": a["vencida"]} for a in plan["candidaturas"]["esta_semana"]]}
                             if plan.get("candidaturas") else None),
        }

    def guardar_inicio(self, d: Dict[str, Any]) -> Dict[str, Any]:
        with self.cerrojo:
            existente = (self.carpeta / cand.ARCHIVO).is_file()
            actual = cand.leer(self.carpeta) if existente else asistente_inicio.valores_por_defecto(self.carpeta)
            repos = d.get("repos")
            if isinstance(repos, str):
                repos = [x.strip(COMILLAS) for x in SEPARADORES_REPOS.split(repos) if x.strip(COMILLAS)]
            ciudad = d.get("ciudades") if isinstance(d.get("ciudades"), list) else d.get("ciudad")
            try:
                nueva = asistente_inicio.desde_opciones(actual, {
                    "nombre": d.get("nombre"), "formacion": d.get("formacion"), "stack": d.get("stack"), "ciudad": ciudad,
                    "github": d.get("github"), "repos": repos, "horas_semana": d.get("horas_semana"), "tratamiento": d.get("tratamiento"),
                    "novato": d.get("novato")})
            except cand.ErrorCandidatura as exc:
                raise ErrorPanel(str(exc).replace("añade --nombre «Tu Nombre»", "escríbelo en la primera pregunta")) from None      # sin flags de terminal en el panel
            cand.guardar(nueva)
            if existente and nueva.github != actual.github:
                # El informe de GitHub era de otro usuario: se borra para no enseñar datos que ya no son tuyos.
                for sufijo in ("html", "json"):
                    (nueva.ruta("informes") / f"github.{sufijo}").unlink(missing_ok=True)
        cambia_texto = existente and (nueva.tratamiento != actual.tratamiento or nueva.stack != actual.stack or nueva.ciudad != actual.ciudad)
        return {"creada": not existente, "github_cambiado": existente and nueva.github != actual.github,
                "linkedin_por_regenerar": bool(cambia_texto and (nueva.ruta("informes") / "linkedin.html").is_file())}

    # -- CV y ofertas --------------------------------------------------
    def subir_cv(self, nombre: str, contenido: bytes) -> Dict[str, Any]:
        c = self.exigir()
        nombre = nombre_de_archivo_seguro(nombre)
        if not nombre or Path(nombre).suffix.lower() not in datos.plan()["extensiones_cv"]:
            raise ErrorPanel(f"Tu CV debe ser un archivo {', '.join(datos.plan()['extensiones_cv'])}.")
        if len(nombre) > MAX_NOMBRE_CV:
            raise ErrorPanel(f"El nombre del archivo es demasiado largo ({len(nombre)} caracteres): acórtalo a {MAX_NOMBRE_CV} o menos.")
        if not contenido:
            raise ErrorPanel("El archivo está vacío.")
        if len(contenido) > MAX_CV:
            raise ErrorPanel("El archivo pesa más de 20 MB: no parece un CV.")
        with tempfile.TemporaryDirectory() as tmp:      # un archivo dañado se rechaza aquí, sin pisar el CV que ya había
            prueba = Path(tmp, "cv" + Path(nombre).suffix.lower())
            prueba.write_bytes(contenido)
            try:
                comprobar_legible(prueba)
            except ErrorCVDanado:
                raise ErrorPanel(f"No puedo abrir «{nombre}»: el archivo está dañado. Ábrelo y guárdalo de nuevo desde tu editor "
                                 "(o expórtalo otra vez a PDF) y súbelo de nuevo.") from None
            except modulo_cv.ErrorCV:
                pass            # sin lector de PDF o sin formato válido: se guarda y la revisión explica el motivo
        with self.cerrojo:
            (c.carpeta / "cv").mkdir(parents=True, exist_ok=True)
            (c.carpeta / "cv" / nombre).write_bytes(contenido)   # al ser lo último guardado, pasa a ser el CV que cuenta
        return {"cv": nombre, "problema": self.revisar_cv(c)}

    def revisar_cv(self, c: Candidatura, progreso: Callable[[str], None] = lambda s: None) -> str:
        """Analiza el CV y sus ofertas y escribe sus informes. Devuelve el problema si el CV no se pudo leer ('' si todo bien)."""
        with self.cerrojo:
            for patron in ("cv.html", "oferta-*.html", "demanda.html"):
                for ruta in c.ruta("informes").glob(patron):
                    ruta.unlink()
            ej = ejecucion.revisar_cv(c, progreso)
            modulo_plan.escribir_informes_html(c, ej)
        aviso = c.ruta("informes") / "cv-problema.txt"   # el problema se queda fijo en la pantalla hasta que se arregla
        if ej.cv is None:
            problema = next((f"{p.motivo} {p.arreglo}".strip() for p in ej.problemas if p.area == "cv"), "No se pudo analizar el CV.")
            if "pdftotext" in problema:      # el panel no enseña comandos de terminal
                problema = FALTA_LECTOR_PDF_PANEL
            aviso.parent.mkdir(parents=True, exist_ok=True)
            aviso.write_text(problema, encoding="utf-8")
            return problema
        aviso.unlink(missing_ok=True)
        return ""

    def revisar_mi_cv(self) -> Dict[str, Any]:
        """Revisa el CV que ya está en la carpeta (por ejemplo el que copió `filtro inicio --cv`) y escribe su informe."""
        c = self.exigir()
        if c.cv() is None:
            raise ErrorPanel("Todavía no has subido tu CV.")
        return {"problema": self.revisar_cv(c)}

    def guardar_oferta(self, texto: str) -> Dict[str, Any]:
        c = self.exigir()
        texto = (texto or "").strip()
        if len(texto) < 40:
            raise ErrorPanel("La oferta es muy corta. Copia el texto completo del anuncio, con la lista de requisitos.")
        primera = next((ln for ln in texto.splitlines() if ln.strip()), "oferta")
        base = _corta_en_palabra(ejecucion._slug(primera).lower(), 40) or "oferta"
        with self.cerrojo:
            carpeta = c.ruta("ofertas")
            carpeta.mkdir(parents=True, exist_ok=True)
            for existente in carpeta.glob("*.txt"):      # el mismo anuncio pegado dos veces no se guarda dos veces
                try:
                    if existente.read_text(encoding="utf-8").strip() == texto:
                        return {"oferta": existente.stem, "clave": "oferta-" + ejecucion._slug(existente.stem),
                                "problema": "Oferta guardada: ya la tenías, no la he duplicado.", "ya_guardada": True}
                except OSError:
                    continue
            destino, n = carpeta / f"{base}.txt", 2
            while destino.exists():
                destino = carpeta / f"{base}-{n}.txt"
                n += 1
            destino.write_text(texto + "\n", encoding="utf-8")
        problema = self.revisar_cv(c)   # la radiografía no necesita CV; con CV, además, el encaje
        if not c.cv():
            problema = "Oferta guardada. Sube tu CV para ver cuánto encajas: la radiografía de la oferta ya está lista."
        return {"oferta": destino.stem, "clave": "oferta-" + ejecucion._slug(destino.stem), "problema": problema}

    def quitar_oferta(self, nombre: str) -> Dict[str, Any]:
        c = self.exigir()
        with self.cerrojo:
            for o in c.ofertas():
                if o.stem == nombre:
                    o.unlink()
                    (c.ruta("informes") / f"oferta-{ejecucion._slug(o.stem)}.html").unlink(missing_ok=True)
                    resumen = self._resumen_de_ofertas()
                    if resumen.pop("oferta-" + ejecucion._slug(o.stem), None) is not None:
                        (c.ruta("informes") / "ofertas.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
                    (c.ruta("informes") / "demanda.html").unlink(missing_ok=True)   # el mapa de demanda cambia al quitar una oferta
                    if len(c.ofertas()) >= modulo_demanda.minimo_ofertas():
                        self.revisar_cv(c)
                    return {}
        raise ErrorPanel("No encuentro esa oferta.", 404)

    # -- repos ---------------------------------------------------------
    @staticmethod
    def _repo_de_la_lista(c: Candidatura, valor: str) -> Optional[str]:
        """El repo de la lista que se llama así (las rutas se comparan sin fijarse en barras ni mayúsculas, y resueltas: la lista guarda
        la ruta completa y en Windows la misma carpeta puede llegar con su nombre corto, `C:\\Users\\ANAPER~1\\…`)."""
        if valor in c.repos:
            return valor
        if es_url(valor):
            return None

        def normal(ruta: str) -> str:
            try:
                ruta = str(Path(ruta).resolve())
            except (OSError, RuntimeError):
                pass
            return os.path.normcase(os.path.normpath(ruta))

        buscada = normal(valor)
        return next((r for r in c.repos if not es_url(r) and normal(r) == buscada), None)

    def elegir_carpeta(self) -> Dict[str, Any]:
        return {"ruta": self.elegir_carpeta_fn()}

    def repos_agregar(self, valor: str) -> Dict[str, Any]:
        with self.cerrojo:
            c = self.exigir()
            valor = cand.validar_repo(str(valor).strip(COMILLAS), c.carpeta.resolve().parent)
            if es_url(valor) and not _es_de_github(valor):
                raise ErrorPanel("Solo se admiten repositorios de GitHub (https://github.com/usuario/proyecto) o una carpeta de tu ordenador.")
            if valor not in c.repos:
                c.repos.append(valor)
                cand.guardar(c)
        return {"repo": valor, "clave": ejecucion.clave_repo(c, valor)}

    def repos_quitar(self, valor: str) -> Dict[str, Any]:
        with self.cerrojo:
            c = self.exigir()
            valor = self._repo_de_la_lista(c, valor)
            if valor is None:
                raise ErrorPanel("Ese proyecto no está en tu lista.", 404)
            c.repos.remove(valor)
            cand.guardar(c)
            (c.ruta("informes") / f"{ejecucion.clave_repo(c, valor)}.html").unlink(missing_ok=True)
        return {}

    def trabajo_repo(self, valor: str) -> Callable[[Callable[[str], None]], Dict[str, Any]]:
        c = self.exigir()
        valor = self._repo_de_la_lista(c, valor)
        if valor is None:
            raise ErrorPanel("Ese proyecto no está en tu lista.", 404)

        def hacer(progreso: Callable[[str], None]) -> Dict[str, Any]:
            ej = ejecucion.revisar_repo(c, valor, False, progreso, self.clonador)
            if not ej.repos:
                p = ej.problemas[0] if ej.problemas else None
                raise ErrorPanel(f"{p.motivo} {p.arreglo}".strip() if p else "No se pudo revisar el proyecto.")
            with self.cerrojo:
                modulo_plan.escribir_informes_html(c, ej)
            return {"clave": ejecucion.clave_repo(c, valor), "nota": ej.repos[0].nota}
        return hacer

    # -- Análisis profundo con tu IA -----------------------------------
    def profundo_prompt(self, tipo: str, repo: str = "") -> Dict[str, Any]:
        """El texto anonimizado que la persona copiará en su chat. El programa no envía nada a ningún sitio."""
        c = self.exigir()
        if tipo == "cv":
            objetivo: Optional[Path] = c.cv()
            if objetivo is None:
                raise ErrorPanel("Todavía no has subido tu CV.")
        elif tipo == "linkedin":
            objetivo = c.ruta("linkedin")
            if not lectura_linkedin.hay_export(objetivo):
                raise ErrorPanel("Todavía no has subido tu LinkedIn.")
        elif tipo == "repo":
            valor = self._repo_de_la_lista(c, repo)
            if valor is None:
                raise ErrorPanel("Ese proyecto no está en tu lista.", 404)
            if es_url(valor):
                raise ErrorPanel("Para el análisis profundo hace falta un proyecto que esté en una carpeta de tu ordenador.")
            objetivo = Path(c.ruta_de_repo(valor))
        else:
            raise ErrorPanel("No sé analizar eso.", 404)
        try:
            p = profundo_uso.prompt_de(tipo, str(objetivo), c.nombre)
        except (ValueError, modulo_cv.ErrorCV, lectura_linkedin.ErrorLinkedIn) as exc:
            raise ErrorPanel(str(exc)) from None
        return {"prompt": p.texto, "quitados": p.quitados, "recortado": p.recortado}

    def profundo_respuesta(self, tipo: str, texto: str) -> Dict[str, Any]:
        """Valida la respuesta pegada, la guarda en el historial y la devuelve ya limpia. Nunca cambia la nota."""
        c = self.exigir()
        if tipo not in datos.analisis_profundo()["tipos"]:
            raise ErrorPanel("No sé analizar eso.", 404)
        try:
            opinion = profundo_respuesta.leer(texto, tipo)
        except profundo_respuesta.ErrorRespuesta as exc:
            raise ErrorPanel(str(exc)) from None
        with self.cerrojo:
            profundo_uso.guardar(ejecucion.carpeta_historial(c), opinion, datetime.now())
        ficha = datos.analisis_profundo()["opinion"]
        return {"opinion": opinion.a_dict(), "titulo": ficha["titulo"], "aviso": ficha["aviso"]}

    # -- GitHub y empresas ---------------------------------------------
    def github_guardar(self, usuario: str, token: Optional[str], quitar_token: bool) -> Dict[str, Any]:
        with self.cerrojo:
            c = self.exigir()
            if usuario and usuario.strip():
                c.github = cand.limpiar_github(usuario)
            if quitar_token:
                c.token_github = ""
            elif token and token.strip():
                c.token_github = token.strip()
            cand.guardar(c)
        return {"tiene_token": bool(c.token_github)}

    def trabajo_github(self) -> Callable[[Callable[[str], None]], Dict[str, Any]]:
        c = self.exigir()
        if not c.github:
            raise ErrorPanel("Escribe tu usuario de GitHub y pulsa Guardar.")

        def hacer(progreso: Callable[[str], None]) -> Dict[str, Any]:
            ej = ejecucion.revisar_github(c, progreso, self.auditar_github, self.clonador)
            if ej.github is None:
                p = ej.problemas[0] if ej.problemas else None
                raise ErrorPanel(f"{p.motivo} {p.arreglo}".strip() if p else "No se pudo revisar tu GitHub.")
            with self.cerrojo:
                modulo_plan.escribir_informes_html(c, ej)
            return {"nota": ej.github.nota}
        return hacer

    def trabajo_empresas(self, ciudad: str, lenguajes: Any, maximo: int = 150) -> Callable[[Callable[[str], None]], Dict[str, Any]]:
        c = self.exigir()
        ciudades = [x.strip() for x in re.split(r"[,;]", str(ciudad or "")) if x.strip()]
        if not ciudades:
            raise ErrorPanel("Escribe la ciudad en la que buscas trabajo.")
        if isinstance(lenguajes, str):
            lenguajes = re.split(r"[,;]", lenguajes)
        langs = [str(x).strip().lower() for x in (lenguajes or []) if str(x).strip()]
        token = c.token()          # el guardado o GITHUB_TOKEN; nunca el de la sesión de gh (G25)
        if not token:
            raise ErrorPanel(SIN_TOKEN_EMPRESAS)
        buscar = self.buscar_empresas_fn or modulo_empresas.buscar

        def hacer(progreso: Callable[[str], None]) -> Dict[str, Any]:
            progreso("Buscando en GitHub. Va despacio a propósito: GitHub solo permite 30 consultas por minuto.")
            informe = buscar(ciudades, langs, token, max_perfiles=max(10, min(300, int(maximo))), progreso=progreso)
            with self.cerrojo:
                carpeta = c.ruta("informes")
                carpeta.mkdir(parents=True, exist_ok=True)
                (carpeta / "empresas.html").write_text(informe_html.renderizar(informe, top=25), encoding="utf-8")
                (carpeta / "empresas.csv").write_text(modulo_empresas.a_csv(informe), encoding="utf-8")
                (carpeta / "empresas.json").write_text(informe_json.renderizar(informe), encoding="utf-8")
            return {"empresas": len(informe.extra.get("empresas", []))}
        return hacer

    # -- plan ----------------------------------------------------------
    def trabajo_plan(self) -> Callable[[Callable[[str], None]], Dict[str, Any]]:
        c = self.exigir()

        def hacer(progreso: Callable[[str], None]) -> Dict[str, Any]:
            informe, _ = modulo_plan.generar(c, False, progreso, self.auditar_github, self.clonador, informes_html=True)
            return {"nota": informe.nota}
        return hacer

    # -- LinkedIn ------------------------------------------------------
    def linkedin_subir(self, contenido: bytes) -> Dict[str, Any]:
        """Guarda del zip del export solo los siete CSV permitidos en `linkedin/`; el zip no se guarda."""
        c = self.exigir()
        if not contenido:
            raise ErrorPanel("El archivo está vacío.")
        if len(contenido) > MAX_CV:
            raise ErrorPanel("El archivo pesa más de 20 MB. Pide a LinkedIn la descarga rápida (el archivo más pequeño): con ella basta.")
        if contenido.startswith(b"%PDF"):
            return self.linkedin_subir_pdf(contenido)
        with self.cerrojo:
            try:
                archivos = lectura_linkedin.extraer_zip(contenido, c.ruta("linkedin"))
            except lectura_linkedin.ErrorLinkedIn as exc:
                raise ErrorPanel(str(exc)) from None
            # El export manda sobre el PDF: fuera lo que se sacó del PDF y no ha venido en el zip.
            for viejo in c.ruta("linkedin").glob("*.csv"):
                if viejo.name not in archivos:
                    viejo.unlink()
            (c.ruta("linkedin") / pdf_linkedin.ORIGEN).unlink(missing_ok=True)
        return {"archivos": archivos, "origen": "export"}

    def linkedin_subir_pdf(self, contenido: bytes) -> Dict[str, Any]:
        """El PDF del perfil («Más → Guardar en PDF»): al momento, mientras llega el export. No sustituye a un export ya subido."""
        c = self.exigir()
        if lectura_linkedin.hay_export(c.ruta("linkedin")) and not pdf_linkedin.es_del_pdf(c.ruta("linkedin")):
            raise ErrorPanel("Ya tienes subido el export de LinkedIn, que trae más datos que el PDF. Si quieres usar el PDF, borra antes tus datos de LinkedIn.")
        with self.cerrojo:
            try:
                archivos = pdf_linkedin.guardar_pdf(contenido, c.ruta("linkedin"))
            except lectura_linkedin.ErrorLinkedIn as exc:
                raise ErrorPanel(str(exc)) from None
        return {"archivos": archivos, "origen": "pdf"}

    def trabajo_linkedin(self) -> Callable[[Callable[[str], None]], Dict[str, Any]]:
        c = self.exigir()
        if not lectura_linkedin.hay_export(c.ruta("linkedin")):
            raise ErrorPanel("Primero sube el zip que te envía LinkedIn.")

        def hacer(progreso: Callable[[str], None]) -> Dict[str, Any]:
            ej = ejecucion.revisar_linkedin(c, progreso, self.clonador)
            if ej.linkedin is None:
                p = next((p for p in ej.problemas if p.area == "linkedin"), None)
                raise ErrorPanel(f"{p.motivo} {p.arreglo}".strip() if p else "No se pudo revisar tu LinkedIn.")
            with self.cerrojo:
                modulo_plan.escribir_informes_html(c, ej)
            return {"nota": ej.linkedin.nota}
        return hacer

    def linkedin(self) -> Dict[str, Any]:
        """Lo que enseña la pantalla LinkedIn: la nota, los textos propuestos (para copiar) y la lista de comprobación manual."""
        c = self.exigir()
        try:
            crudo = json.loads((c.ruta("informes") / "linkedin.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"hay_export": lectura_linkedin.hay_export(c.ruta("linkedin")), "informe": False}
        extra = crudo.get("extra") or {}
        return {"hay_export": True, "informe": (c.ruta("informes") / "linkedin.html").is_file(), "nota": crudo.get("nota"), "letra": crudo.get("letra"),
                "etiqueta": crudo.get("etiqueta"), "resumen": crudo.get("resumen"), "propuestas": extra.get("propuestas", []), "manual": extra.get("manual", []),
                "faltan": extra.get("archivos_faltan", []), "del_pdf": pdf_linkedin.es_del_pdf(c.ruta("linkedin")),
                "palabras_clave": extra.get("palabras_clave", []), "total_ofertas": extra.get("total_ofertas", 0)}

    def linkedin_borrar(self) -> Dict[str, Any]:
        """Borra los CSV de LinkedIn guardados y su informe: tu privacidad, tu decisión."""
        c = self.exigir()
        with self.cerrojo:
            for nombre in datos.linkedin()["archivos"] + [pdf_linkedin.ORIGEN]:
                (c.ruta("linkedin") / nombre).unlink(missing_ok=True)
            for sufijo in ("html", "json"):
                (c.ruta("informes") / f"linkedin.{sufijo}").unlink(missing_ok=True)
        return {}

    # -- Candidaturas --------------------------------------------------
    def _tabla(self, c: Candidatura) -> seguimiento.Tabla:
        try:
            return contexto.leer_seguimiento(c)
        except seguimiento.ErrorSeguimiento as exc:
            raise ErrorPanel(str(exc)) from None

    def candidaturas(self) -> Dict[str, Any]:
        """La tabla, «Esta semana» y el embudo, para la pantalla Candidaturas."""
        c = self.exigir()
        encajes = [o["encaje"] for o in self.ofertas(c) if o.get("encaje") is not None]
        informe = seguimiento.analizar(self._tabla(c), self.hoy(), lambda fila: contexto.oferta_guardada(c, fila),
                                       encaje_medio=sum(encajes) / len(encajes) if encajes else None)
        ex = informe.extra
        nombres = {m["numero"]: m["titulo"] for m in datos.mensajes()["mensajes"]}
        semana = [{**a, "mensajes": [{"numero": n, "titulo": nombres.get(n, "")} for n in a["mensajes"]]} for a in ex["esta_semana"]]
        return {"candidaturas": ex["candidaturas"], "esta_semana": semana, "embudo": ex["embudo"], "resumen": informe.resumen, "avisos": informe.avisos,
                "estados": datos.seguimiento()["estados"], "canales": datos.seguimiento()["canales_sugeridos"], "mensajes_por_enviar": ex["mensajes_por_enviar"],
                "diagnostico": ex["diagnostico"]}

    def candidatura_anadir(self, d: Dict[str, Any]) -> Dict[str, Any]:
        with self.cerrojo:
            c = self.exigir()
            tabla = self._tabla(c)
            empresa = str(d.get("empresa") or "").strip()
            if not empresa:
                raise ErrorPanel("Escribe el nombre de la empresa.")
            try:
                fila = seguimiento.añadir(tabla, empresa, self.hoy(), str(d.get("estado") or "por-enviar"), str(d.get("puesto") or "").strip(),
                                          str(d.get("enlace") or "").strip(), canal=str(d.get("canal") or "").strip(), contacto=str(d.get("contacto") or "").strip(),
                                          proyecto_destacado=str(d.get("proyecto") or "").strip(),
                                          idioma="en" if str(d.get("idioma") or "").strip() == "en" else "")
                seguimiento.guardar(tabla)
            except seguimiento.ErrorSeguimiento as exc:
                raise ErrorPanel(str(exc)) from None
        return {"numero": fila.numero}

    def candidatura_estado(self, numero: Any, estado: str, nota: str = "") -> Dict[str, Any]:
        with self.cerrojo:
            c = self.exigir()
            tabla = self._tabla(c)
            try:
                fila = seguimiento.buscar_fila(tabla, str(numero))
                nuevo = seguimiento.cambiar_estado(fila, estado, self.hoy(), nota)
                seguimiento.guardar(tabla)
            except seguimiento.ErrorSeguimiento as exc:
                raise ErrorPanel(str(exc)) from None
        return {"numero": fila.numero, "estado": nuevo}

    def candidatura_hecha(self, numero: Any, regla: str) -> Dict[str, Any]:
        """«Ya lo he enviado»: marca como hecha la acción de «Esta semana» (o pasa la candidatura al estado que esa acción pide)."""
        with self.cerrojo:
            c = self.exigir()
            tabla = self._tabla(c)
            try:
                fila = seguimiento.buscar_fila(tabla, str(numero))
                nuevo = seguimiento.marcar_hecha(fila, str(regla or ""), self.hoy())
                seguimiento.guardar(tabla)
            except seguimiento.ErrorSeguimiento as exc:
                raise ErrorPanel(str(exc)) from None
        return {"numero": fila.numero, "estado": nuevo, "estado_texto": fila.etiqueta_estado}

    def candidatura_mensaje(self, numero: Any, mensaje: Optional[int] = None) -> Dict[str, Any]:
        """El mensaje que toca (o el número pedido), ya rellenado, con lo que falta por completar."""
        c = self.exigir()
        tabla = self._tabla(c)
        try:
            fila = seguimiento.buscar_fila(tabla, str(numero))
        except seguimiento.ErrorSeguimiento as exc:
            raise ErrorPanel(str(exc)) from None
        cfg = datos.seguimiento()
        if mensaje is not None:
            numeros = [int(mensaje)]
        else:
            numeros = seguimiento.mensajes_que_tocan(tabla, fila, self.hoy())   # los mismos que enseña su tarjeta de «Esta semana»
            if not numeros:
                numeros = list(cfg["mensajes_por_estado"].get(fila.estado, []))
                if fila.estado == "por-enviar":
                    numeros = [seguimiento.mensaje_de_envio(fila)]
                elif fila.estado == "enviada" and set(fila.hechas()) & {"seguimiento", "seguimiento-final"}:
                    numeros = [13]      # ya hiciste el primer seguimiento: el que sigue (o el último que enviaste) es el segundo
                numeros = [seguimiento.mensajes.para_idioma(n, fila.idioma) for n in numeros]   # en inglés, si la candidatura lo es
        if not numeros or any(seguimiento.mensajes.por_numero(n) is None for n in numeros):
            motivo = cfg["mensaje_por_estado_nota"].get(fila.estado, "No hay un mensaje pensado para esta etapa.")
            raise ErrorPanel(f"Para {fila.empresa} ({fila.etiqueta_estado}) no hay un mensaje que toque. {motivo}")
        valores = seguimiento.mensajes.valores_de(contexto.contexto_mensajes(c, fila.idioma, fila.campos.get("proyecto_destacado", ""), contexto.texto_de_oferta(c, fila)), fila.campos,
                                                   seguimiento.dias_desde(fila, self.hoy()))
        preparados = [seguimiento.mensajes.preparar(n, valores) for n in numeros]
        hechas = fila.hechas()
        if mensaje is None and fila.estado == "enviada" and numeros[0] in (13, 16) and "seguimiento" in hechas and "seguimiento-final" not in hechas:
            faltan = 7 - (self.hoy() - hechas["seguimiento"]).days
            if faltan > 0 and preparados:      # el último seguimiento llega una semana después del primero: se puede leer, pero aún no toca enviarlo
                preparados[0]["titulo"] += f" (aún no toca: dentro de {faltan} {'día' if faltan == 1 else 'días'})"
        return {"empresa": fila.empresa, "estado": fila.etiqueta_estado, "mensajes": preparados}

    def empresas_a_candidaturas(self) -> Dict[str, Any]:
        """Añade a las candidaturas las empresas de la última búsqueda, como «por enviar» y sin duplicar."""
        with self.cerrojo:
            c = self.exigir()
            try:
                crudo = json.loads((c.ruta("informes") / "empresas.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                raise ErrorPanel("Todavía no has buscado empresas. Pulsa «Buscar empresas» y vuelve aquí.") from None
            tabla = self._tabla(c)
            r = seguimiento.añadir_empresas(tabla, (crudo.get("extra") or {}).get("empresas", []), self.hoy())
            try:
                seguimiento.guardar(tabla)
            except seguimiento.ErrorSeguimiento as exc:
                raise ErrorPanel(str(exc)) from None
        return r

    # -- Entrevista ----------------------------------------------------
    def es_novato(self) -> bool:
        """¿Ha marcado «Estoy empezando»? Sin candidatura (o con una ilegible), no."""
        try:
            return cand.leer(self.carpeta).novato
        except cand.ErrorCandidatura:
            return False

    def trabajo_entrevista(self, valor: str, oferta: str = "", corta: bool = False) -> Callable[[Callable[[str], None]], Dict[str, Any]]:
        c = self.exigir()
        repo_cfg = self._repo_de_la_lista(c, valor)
        if repo_cfg is None:
            raise ErrorPanel("Ese proyecto no está en tu lista.", 404)
        ruta_oferta = None
        if oferta:
            ruta_oferta = next((o for o in c.ofertas() if o.stem == oferta), None)
            if ruta_oferta is None:
                raise ErrorPanel("No encuentro esa oferta.", 404)

        def hacer(progreso: Callable[[str], None]) -> Dict[str, Any]:
            nombre = ejecucion.nombre_de_repo(c, repo_cfg)
            progreso(f"Preparando la entrevista de {nombre}…")
            objetivo = c.ruta_de_repo(repo_cfg)
            clonador = self.clonador or (lambda url: obtener(url, c.token()))
            tmp = None
            try:
                if es_url(repo_cfg):
                    ruta = clonador(repo_cfg)
                    tmp = ruta.parent
                    repo = cargar(str(ruta))
                    repo.nombre = nombre
                else:
                    repo = cargar(objetivo)
                informe_repo = auditar_repo(repo, objetivo)
                perfil = perfil_de(repo, informe_repo, repo_cfg)
                informe_oferta, nombre_cv = None, ""
                if ruta_oferta is not None:
                    cv = c.cv()
                    evidencia = modulo_cv.evidencia(modulo_cv.leer(cv)) if cv is not None else None
                    nombre_cv = cv.name if cv is not None else ""
                    informe_oferta = modulo_oferta.analizar(ruta_oferta.read_text(encoding="utf-8", errors="replace"), evidencia, objetivo=ruta_oferta.name, cv=nombre_cv)
                informe = modulo_entrevista.analizar(repo, informe_repo, perfil, informe_oferta, cv=nombre_cv, objetivo=objetivo,
                                                     semilla=time.time_ns(), corta=corta)
            finally:
                if tmp:
                    borrar_temporal(tmp)
            clave = "entrevista-" + ejecucion._slug(nombre)
            with self.cerrojo:
                carpeta = c.ruta("informes")
                carpeta.mkdir(parents=True, exist_ok=True)
                (carpeta / f"{clave}.html").write_text(informe_html.renderizar(informe, top=99), encoding="utf-8")
            return {"clave": clave, "preguntas": len(informe.extra["preguntas"])}
        return hacer

    # -- GitHub: los repos públicos de un usuario (para elegir proyectos en Perfil) ------------
    def github_repos(self, usuario: str) -> Dict[str, Any]:
        """Repos públicos del usuario, del más reciente al más antiguo; las bifurcaciones y archivados, marcados."""
        usuario = cand.limpiar_github(usuario or "")
        if not usuario:
            return {"usuario": "", "repos": []}
        if not USUARIO_GITHUB.match(usuario):
            raise ErrorPanel("Ese no parece un usuario de GitHub: solo letras, números y guiones.")
        c = self.leer()
        token = (c.token() if c else None) or red.token_github(usar_gh=False)
        try:
            if self.repos_github_fn is not None:
                crudo = self.repos_github_fn(usuario, token)
            else:
                crudo = red.github(f"/users/{usuario}/repos?per_page=100&sort=pushed&type=owner", token)
        except red.ErrorGitHub as exc:
            raise ErrorPanel(str(exc)) from None
        if crudo is None:
            raise ErrorPanel(f"No encuentro el usuario «{usuario}» en GitHub. Comprueba cómo se escribe (es lo que va después de github.com/).")
        repos = [{"nombre": r.get("name", ""), "url": r.get("html_url", ""), "descripcion": r.get("description") or "",
                  "lenguaje": r.get("language") or "", "estrellas": r.get("stargazers_count", 0), "bifurcacion": bool(r.get("fork")),
                  "archivado": bool(r.get("archived")), "actualizado": str(r.get("pushed_at") or "")[:10]}
                 for r in (crudo if isinstance(crudo, list) else []) if r.get("html_url")]
        return {"usuario": usuario, "repos": repos}

    # -- Mis proyectos: revisar todos, uno detrás de otro --------------
    def trabajo_repos_todos(self) -> Callable[[Callable[[str], None]], Dict[str, Any]]:
        """Revisa cada proyecto de la lista y avisa de cada uno con una línea «@@repo|clave|estado|nota» que la página entiende."""
        c = self.exigir()
        if not c.repos:
            raise ErrorPanel("Todavía no has añadido ningún proyecto.")

        def hacer(progreso: Callable[[str], None]) -> Dict[str, Any]:
            hechos: List[Dict[str, Any]] = []
            for n, repo in enumerate(c.repos, 1):
                clave, nombre = ejecucion.clave_repo(c, repo), ejecucion.nombre_de_repo(c, repo)
                progreso(f"@@repo|{clave}|analizando|")
                progreso(f"[{n}/{len(c.repos)}] Revisando {nombre}…")
                try:
                    ej, error = ejecucion.revisar_repo(c, repo, False, progreso, self.clonador), ""
                except Exception as exc:  # un proyecto que falla no para a los demás
                    ej, error = None, mensaje_de(exc)
                if ej is not None and not ej.repos:
                    error = next((f"{p.motivo} {p.arreglo}".strip() for p in ej.problemas), "No se pudo revisar.")
                if ej is not None and ej.repos:
                    with self.cerrojo:
                        modulo_plan.escribir_informes_html(c, ej)
                    hechos.append({"clave": clave, "nombre": nombre, "nota": ej.repos[0].nota})
                    progreso(f"@@repo|{clave}|hecho|{ej.repos[0].nota}")
                else:
                    hechos.append({"clave": clave, "nombre": nombre, "error": error})
                    progreso(f"@@repo|{clave}|error|{error}")
            return {"repos": hechos}
        return hacer

    # -- Buscador de ofertas (el motor de offerscan) --------------------
    def trabajo_buscar(self, tecnologias: Any, ciudades: Any) -> Callable[[Callable[[str], None]], Dict[str, Any]]:
        c = self.exigir()
        stack = cand.validar_stack(tecnologias) if tecnologias else list(c.stack)
        lugares = cand.dividir_ciudades(ciudades) if ciudades else c.ciudades()
        if not stack and not lugares:
            raise ErrorPanel("Dime qué tecnologías y en qué ciudad buscas (o «Remoto») en tu Perfil, o elígelas aquí.")

        def hacer(progreso: Callable[[str], None]) -> Dict[str, Any]:
            extra: Dict[str, Any] = {"dormir": self.dormir} if self.dormir is not None else {}
            resultado = buscador.buscar(stack, lugares, progreso, self.descargar, **extra)
            previo = buscador.leer_guardada(c.carpeta) or {}
            resultado["guardadas"] = previo.get("guardadas", {})
            with self.cerrojo:
                buscador.guardar(c.carpeta, resultado)
            return {"resumen": resultado["resumen"], "errores": [p["error"] for p in resultado["por_portal"].values() if p.get("error")]}
        return hacer

    def _fila_de(self, tabla: seguimiento.Tabla, empresa: str, enlace: str = "", puesto: str = "") -> Optional[seguimiento.Fila]:
        """La candidatura que ya tienes de esta oferta (mismo enlace) o, si no, de esta empresa y este puesto."""
        def normal(url: str) -> str:
            return re.sub(r"[?#].*$", "", str(url).strip().lower()).rstrip("/")
        for f in tabla.validas():
            if enlace and f.get("enlace") and normal(f.get("enlace")) == normal(enlace):
                return f
        k = seguimiento.clave_empresa(empresa)
        for f in tabla.validas():
            if k and seguimiento.clave_empresa(f.empresa) == k and (not puesto or not f.get("puesto") or f.get("puesto").lower() == puesto.lower()):
                return f
        return None

    def busqueda(self) -> Dict[str, Any]:
        """La última búsqueda, con cada oferta y cada empresa marcadas si ya las has guardado o tienes candidatura."""
        c = self.exigir()
        b = buscador.leer_guardada(c.carpeta)
        base = {"stack": c.stack, "ciudades": c.ciudades(), "estados": datos.seguimiento()["estados"],
                "portales": [{"id": k, **v} for k, v in datos.cargar("buscador")["portales"].items()]}
        if not b:
            return {**base, "busqueda": None}
        try:
            tabla: Optional[seguimiento.Tabla] = contexto.leer_seguimiento(c)
        except seguimiento.ErrorSeguimiento:
            tabla = None
        guardadas = b.get("guardadas") or {}
        existentes = {o.stem for o in c.ofertas()}
        resumen = self._resumen_de_ofertas()

        def candidatura(empresa: str, enlace: str = "", puesto: str = "") -> Optional[Dict[str, Any]]:
            f = self._fila_de(tabla, empresa, enlace, puesto) if tabla is not None else None
            return {"numero": f.numero, "estado": f.estado, "estado_texto": f.etiqueta_estado} if f else None

        ofertas = []
        for o in b.get("ofertas", []):
            nombre = guardadas.get(o["id"])
            clave = "oferta-" + ejecucion._slug(nombre) if nombre and nombre in existentes else None
            ofertas.append({**{k: v for k, v in o.items() if k != "descripcion"}, "resumen": (o.get("descripcion") or "")[:280],
                            "guardada": nombre if clave else None, "clave": clave, "radiografia": (resumen.get(clave) or None) if clave else None,
                            "candidatura": candidatura(o["empresa"], o["url"], o["titulo"])})
        empresas = [{**e, "candidatura": candidatura(e["empresa"])} for e in b.get("empresas", [])]
        cabecera = {k: v for k, v in b.items() if k not in ("ofertas", "empresas", "guardadas")}
        return {**base, "busqueda": {**cabecera, "ofertas": ofertas, "empresas": empresas}}

    def _oferta_buscada(self, c: Candidatura, id_: str) -> Dict[str, Any]:
        b = buscador.leer_guardada(c.carpeta) or {}
        o = next((x for x in b.get("ofertas", []) if x.get("id") == id_), None)
        if o is None:
            raise ErrorPanel("No encuentro esa oferta en tu última búsqueda. Vuelve a buscar.", 404)
        return o

    def busqueda_guardar(self, id_: str) -> Dict[str, Any]:
        """Lee la oferta completa en su portal, la guarda en `ofertas/` y saca su radiografía (y el encaje, con CV)."""
        c = self.exigir()
        previa = ((buscador.leer_guardada(c.carpeta) or {}).get("guardadas") or {}).get(id_)
        if previa and (c.ruta("ofertas") / f"{previa}.txt").is_file():      # ya la guardaste: no se duplica
            return {"oferta": previa, "clave": "oferta-" + ejecucion._slug(previa), "problema": "Oferta guardada: ya la tenías, no la he duplicado.", "ya_guardada": True}
        o = dict(self._oferta_buscada(c, id_))
        if len(o.get("descripcion") or "") < 400:
            extra = buscador.detalle(o["url"], o["portal"], self.descargar)
            if extra.get("descripcion"):
                o["descripcion"] = extra["descripcion"]
        r = self.guardar_oferta(buscador.texto_para_guardar(o))
        with self.cerrojo:
            b = buscador.leer_guardada(c.carpeta) or {}
            b.setdefault("guardadas", {})[id_] = r["oferta"]
            buscador.guardar(c.carpeta, b)
        return r

    def _apuntar(self, c: Candidatura, empresa: str, estado: str, puesto: str = "", enlace: str = "", canal: str = "", tipo: str = "",
                 notas: str = "", idioma: str = "") -> Dict[str, Any]:
        """Apunta la candidatura o, si ya la tienes, la pasa al estado pedido (nunca hacia atrás: «enviada» no vuelve a «por enviar»)."""
        orden = list(datos.seguimiento()["estados"])
        with self.cerrojo:
            tabla = self._tabla(c)
            fila = self._fila_de(tabla, empresa, enlace, puesto)
            nueva = fila is None
            try:
                if fila is None:
                    fila = seguimiento.añadir(tabla, empresa, self.hoy(), estado, puesto, enlace, canal=canal, tipo=tipo, notas=notas, idioma=idioma)
                elif fila.estado in orden and orden.index(fila.estado) < orden.index(estado):
                    seguimiento.cambiar_estado(fila, estado, self.hoy())
                seguimiento.guardar(tabla)
            except seguimiento.ErrorSeguimiento as exc:
                raise ErrorPanel(str(exc)) from None
        return {"numero": fila.numero, "estado": fila.estado, "estado_texto": fila.etiqueta_estado, "nueva": nueva}

    def busqueda_candidatura(self, id_: str, estado: str = "enviada") -> Dict[str, Any]:
        """«Ya me he presentado» (enviada) o «Para presentarme» (por enviar) desde una oferta de la búsqueda."""
        c = self.exigir()
        if estado not in ("enviada", "por-enviar"):
            raise ErrorPanel("Estado no válido.")
        o = self._oferta_buscada(c, id_)
        canal = datos.cargar("buscador")["portales"].get(o["portal"], {}).get("nombre", o["portal"])
        idioma = "en" if o["portal"] == "himalayas" else ""     # Himalayas es remoto internacional: los mensajes, en inglés
        return self._apuntar(c, o["empresa"] or "Empresa sin nombre", estado, o["titulo"], o["url"], canal, "Oferta", idioma=idioma)

    def empresa_candidatura(self, empresa: str, estado: str = "por-enviar") -> Dict[str, Any]:
        """Desde Empresas: apunta la empresa (candidatura espontánea) o marca que ya te has presentado."""
        c = self.exigir()
        empresa = str(empresa or "").strip()
        if not empresa:
            raise ErrorPanel("Falta el nombre de la empresa.")
        if estado not in ("enviada", "por-enviar"):
            raise ErrorPanel("Estado no válido.")
        b = buscador.leer_guardada(c.carpeta) or {}
        e = next((x for x in b.get("empresas", []) if x.get("empresa") == empresa), None)
        notas = f"Ofertas junior en la búsqueda del {str(b.get('fecha', ''))[:10]}: {len(e['ofertas'])}" if e else ""
        return self._apuntar(c, empresa, estado, canal=datos.seguimiento()["canal_espontanea"], tipo=seguimiento.TIPO_EMPRESA, notas=notas)

    # -- informes y plantillas -----------------------------------------
    def informe_para_panel(self, ruta: Path) -> str:
        """El informe tal como lo ve el panel: con los comandos de terminal cambiados por botones y, en el modo «Estoy empezando», con el glosario."""
        html = para_panel(ruta.read_text(encoding="utf-8"))
        return glosario.anotar_html(html) if self.es_novato() else html

    def ruta_informe(self, clave: str) -> Optional[Path]:
        """Archivo HTML de un informe a partir de su clave (`plan`, `cv`, `repo-x`…); None si no existe o la clave no es válida."""
        if not CLAVE_VALIDA.match(clave):
            return None
        ruta = self.carpeta / "plan.html" if clave == "plan" else self.carpeta / "informes" / f"{clave}.html"
        return ruta if ruta.is_file() else None

    def ruta_csv(self) -> Optional[Path]:
        ruta = self.carpeta / "informes" / "empresas.csv"
        return ruta if ruta.is_file() else None

    def plantillas(self) -> List[Dict[str, Any]]:
        if self.plantillas_dir is None or not self.plantillas_dir.is_dir():
            return []
        info = datos.cargar("plantillas")["archivos"]
        salida = []
        for p in sorted(self.plantillas_dir.iterdir()):
            ext = p.suffix.lower()
            if not p.is_file() or ext not in EXTENSIONES_PLANTILLA:
                continue
            i = info.get(p.name) or {}
            salida.append({"nombre": p.name, "tipo": EXTENSIONES_PLANTILLA[ext], "tamano": p.stat().st_size, "seccion": SECCIONES_PLANTILLA[ext],
                           "titulo": i.get("titulo") or p.stem.replace("-", " "), "descripcion": i.get("descripcion", ""), "orden": i.get("orden", 99)})
        return sorted(salida, key=lambda t: (t["orden"], t["nombre"]))

    def ruta_plantilla(self, nombre: str) -> Optional[Path]:
        """Solo se admiten nombres que están en la lista: nunca una ruta."""
        if self.plantillas_dir is not None and any(p["nombre"] == nombre for p in self.plantillas()):
            return self.plantillas_dir / nombre
        return None

    def vista_plantilla(self, nombre: str) -> Dict[str, Any]:
        """El texto de una plantilla de texto (mensajes, LinkedIn, carta, LaTeX) para verlo en el panel sin abrir nada en el ordenador."""
        ruta = self.ruta_plantilla(nombre)
        if ruta is None:
            raise ErrorPanel("No encuentro esa plantilla.", 404)
        if SECCIONES_PLANTILLA.get(ruta.suffix.lower()) != "texto":
            raise ErrorPanel("Esta plantilla no se puede ver aquí: usa «Guardar copia» y ábrela con tu programa.")
        texto = ruta.read_text(encoding="utf-8", errors="replace")[:MAX_VISTA_PLANTILLA]
        return {"nombre": ruta.name, "texto": texto_legible(texto) if ruta.suffix.lower() == ".md" else texto}

    def abrir_plantilla(self, nombre: str) -> Dict[str, Any]:
        ruta = self.ruta_plantilla(nombre)
        if ruta is None:
            raise ErrorPanel("No encuentro esa plantilla.", 404)
        try:
            self.abrir_archivo(ruta)
        except OSError:
            raise ErrorPanel("Tu ordenador no sabe con qué programa abrir esta plantilla. Usa «Guardar copia» y ábrela desde tu carpeta de descargas.") from None
        return {}
