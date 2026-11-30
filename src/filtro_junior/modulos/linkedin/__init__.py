"""Módulo linkedin: revisa tu perfil de LinkedIn a partir del export oficial («Obtener una copia de tus datos») y te propone los textos.

Solo se leen siete CSV (Profile, Positions, Education, Skills, Projects, Certifications y Languages): el resto del export no se abre nunca.
Cada comprobación que no se puede hacer porque falta su CSV queda como «no aplica» y no cuenta para la nota.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Pattern

from ... import __version__
from ...nucleo import acerca, clasificador, datos, puntuacion, vinetas
from ...nucleo.hallazgos import construir
from ...nucleo.modelo import Hallazgo, Informe, Resultado
from ...nucleo.textos import plural
from ..coherencia.perfil import PerfilRepo
from ..cv.lectura import Documento
from . import propuestas
from .lectura import ErrorLinkedIn, Export, leer, leer_carpeta, leer_zip, normalizar, parsear_fecha  # noqa: F401

MODULO = "linkedin"


@dataclass
class Contexto:
    export: Export
    stack: List[str] = field(default_factory=list)       # el stack de candidatura.json
    ciudad: str = ""
    github: str = ""
    formacion: str = "fp"
    nombre: str = ""
    cv: Optional[Documento] = None
    proyecto: Optional[PerfilRepo] = None                # el repo mejor puntuado
    proyectos: List[str] = field(default_factory=list)   # nombres de todos los repos de la candidatura
    fichas: List[Dict[str, Any]] = field(default_factory=list)   # la ficha de cada repo (repo/ficha.py), del mejor al peor
    demanda: Dict[str, int] = field(default_factory=dict)       # tecnología -> en cuántas de tus ofertas aparece
    total_ofertas: int = 0
    tratamiento: str = "ambos"                           # cómo quiere que le nombren los textos propuestos

    @property
    def texto_cv(self) -> str:
        return self.cv.texto if self.cv is not None else ""

    def texto_linkedin(self) -> str:
        """Todo lo que cuenta el perfil: titular, resumen, puestos, proyectos, aptitudes e idiomas."""
        e = self.export
        partes = [e.perfil().get("headline", ""), e.perfil().get("summary", "")]
        partes += [f"{f.get('title', '')} {f.get('description', '')}" for f in e.filas("Positions.csv")]
        partes += [f"{f.get('title', '')} {f.get('description', '')}" for f in e.filas("Projects.csv")]
        partes += [f.get("name", "") for f in e.filas("Skills.csv")]
        partes += [f.get("name", "") for f in e.filas("Languages.csv")]
        return "\n".join(partes)


REGLAS: Dict[str, Callable[[Contexto], Resultado]] = {}


def regla(id: str):
    def registrar(f: Callable[[Contexto], Resultado]):
        REGLAS[id] = f
        return f
    return registrar


@lru_cache(maxsize=None)
def _rx(clave: str) -> Pattern[str]:
    return re.compile(datos.linkedin()[clave], re.I)


def _sin_dato(archivo: str) -> Resultado:
    return Resultado(None, f"No he podido comprobarlo porque el export no trae {archivo}.")


def _recortar(texto: str, n: int = 90) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= n else texto[:n - 1].rstrip() + "…"


def _propuesta(ctx: Contexto, id_: str) -> str:
    for p in propuestas_de(ctx):
        if p["id"] == id_:
            return p["texto"]
    return ""


def propuestas_de(ctx: Contexto) -> List[Dict[str, str]]:
    skills = [f.get("name", "") for f in ctx.export.filas("Skills.csv")]
    tecnologias_cv = datos.encontrar_tecnologias(ctx.texto_cv) if ctx.cv is not None else []
    flojos = [(f.get("title", ""), f.get("company name", "")) for f in ctx.export.filas("Positions.csv") if not _rx("accion").search(f.get("description", ""))]
    return propuestas.todas(ctx.nombre, ctx.formacion, ctx.stack, ctx.ciudad, ctx.github, ctx.proyecto, tecnologias_cv, skills,
                            fichas=ctx.fichas, demanda=ctx.demanda, total_ofertas=ctx.total_ofertas, puestos_flojos=flojos,
                            tratamiento=ctx.tratamiento)


def palabras_clave(ctx: Contexto) -> List[Dict[str, Any]]:
    """Las tecnologías que más piden tus ofertas y dónde aparecen: en tu LinkedIn, en tu CV y en tus repos. Lo que piden, demuestras
    y LinkedIn no nombra es lo primero que añadir: los reclutadores buscan por esas palabras."""
    if not ctx.demanda:
        return []
    texto_ln = ctx.texto_linkedin()
    ln = set(datos.encontrar_tecnologias(texto_ln)) | datos.cubiertas_por(datos.encontrar_tecnologias(texto_ln))
    # Un CV del que no se saca texto (una imagen exportada desde Canva, por ejemplo) no dice «no»: dice «no lo sé».
    cv_legible = ctx.cv is not None and sum(ch.isalpha() for ch in ctx.texto_cv) >= 300
    cv = set(datos.encontrar_tecnologias(ctx.texto_cv)) if cv_legible else set()
    salida = []
    for t, n in sorted(ctx.demanda.items(), key=lambda x: (-x[1], x[0]))[:12]:
        repos = [f["nombre"] for f in ctx.fichas if t in f["tecnologias"]]
        salida.append({"tecnologia": t, "ofertas": n, "en_linkedin": t in ln, "en_cv": t in cv if cv_legible else None, "repos": repos[:3]})
    return salida


# ---------------------------------------------------------------------------
@regla("linkedin.titular")
def _titular(ctx: Contexto) -> Resultado:
    if not ctx.export.hay("Profile.csv"):
        return _sin_dato("Profile.csv")
    cfg = datos.linkedin()
    titular = ctx.export.perfil().get("headline", "").strip()
    propuesta = _propuesta(ctx, "titular")
    if not titular:
        return Resultado(0.0, "Tu perfil no tiene titular.", como=f"Escribe uno con la fórmula rol · stack · una prueba. Por ejemplo, con tus datos: «{propuesta}».",
                         ejemplo=propuesta)
    buscadas = ctx.stack or list(datos.tecnologias())
    tiene_rol = bool(_rx("rol").search(titular))
    tiene_stack = any(datos.tecnologias()[t].search(titular) for t in buscadas if t in datos.tecnologias())
    corto = len(titular) <= int(cfg["titular_max"])
    sin_vacias = not any(re.search(x, titular, re.I) for x in cfg["frases_vacias"])
    resto = _rx("open_to_work").sub("", titular)
    solo_open_to_work = bool(_rx("open_to_work").search(titular)) and len(re.sub(r"[\W_]+", "", resto)) < 10
    sin_vacias = sin_vacias and not solo_open_to_work
    fallos: List[str] = []
    if not tiene_rol:
        fallos.append("no nombra un rol (desarrollador, developer…)")
    if not tiene_stack:
        fallos.append("no nombra ninguna tecnología" + (" de tu stack" if ctx.stack else ""))
    if not corto:
        fallos.append(f"tiene {len(titular)} caracteres (el máximo útil son {cfg['titular_max']})")
    if not sin_vacias:
        fallos.append("usa una frase vacía («en busca de nuevos retos», «apasionado», «open to work» como única frase)")
    cumplidos = 4 - len(fallos)
    modelo = clasificador.puntuar("titular", titular) if datos.inteligencia()["puntua"]["clasificador"] else None      # 3.8: la mitad es el modelo entrenado
    if modelo is not None:
        peso = datos.inteligencia()["clasificador"]["peso_en_titular"]
        fraccion = round((1 - peso) * cumplidos / 4 + peso * modelo, 2)
        if not fallos and fraccion < 1:
            return Resultado(fraccion, f"Tu titular («{_recortar(titular)}») cumple las reglas, pero {datos.inteligencia()['informe_clasificador']['titular_generico']}",
                             como=f"Hazlo más tuyo con la fórmula rol · stack · una prueba. Por ejemplo, con tus datos: «{propuesta}».", ejemplo=propuesta)
        if fallos:
            return Resultado(fraccion, f"Tu titular («{_recortar(titular)}») " + "; ".join(fallos) + ".",
                             como=f"Cámbialo por la fórmula rol · stack · una prueba. Por ejemplo, con tus datos: «{propuesta}».", ejemplo=propuesta)
    if not fallos:
        return Resultado(1.0, f"Tu titular («{_recortar(titular)}») nombra un rol y tu stack, cabe en {cfg['titular_max']} caracteres y no usa frases vacías.")
    return Resultado(cumplidos / 4, f"Tu titular («{_recortar(titular)}») " + "; ".join(fallos) + ".",
                     como=f"Cámbialo por la fórmula rol · stack · una prueba. Por ejemplo, con tus datos: «{propuesta}».", ejemplo=propuesta)


def _construyo_algo(texto: str) -> bool:
    """«Construí X con Y» cuenta como proyecto si Y es una tecnología («Desarrollé mis habilidades con paciencia» no)."""
    return any(datos.encontrar_tecnologias_sin_enlaces(m.group("stack")) for m in _rx("proyecto_construido").finditer(texto))


@regla("linkedin.acerca-de")
def _acerca(ctx: Contexto) -> Resultado:
    if not ctx.export.hay("Profile.csv"):
        return _sin_dato("Profile.csv")
    cfg = datos.linkedin()
    resumen = ctx.export.perfil().get("summary", "").strip()
    propuesta = _propuesta(ctx, "acerca-de")
    maximo = f"{cfg['acerca_max']:,}".replace(",", ".")
    como = f"Escribe entre {cfg['acerca_min']} y {maximo} caracteres con tu proyecto y una cifra que se pueda comprobar. Puedes partir de este texto, hecho con tus datos:"
    if not resumen:
        return Resultado(0.0, "Tu perfil no tiene «Acerca de».", como=como, ejemplo=propuesta)
    nombres_proyecto = [n for n in (ctx.proyectos + [f.get("title", "") for f in ctx.export.filas("Projects.csv")]) if n.strip()]
    norm = normalizar(resumen)
    nombra_proyecto = (any(normalizar(n) and normalizar(n) in norm for n in nombres_proyecto) or bool(_rx("proyecto_generico").search(resumen))
                       or _construyo_algo(resumen))
    cifra = bool(_rx("cifra").search(resumen) or _rx("comprobable").search(resumen))
    largo = cfg["acerca_min"] <= len(resumen) <= cfg["acerca_max"]
    # A.5 (docs/PLAN-ACERCA.md): cuarto criterio, nombrar tecnologías que has usado con un rol o un uso. Solo con `puntua.acerca_regla`.
    con_regla = bool(datos.inteligencia()["puntua"].get("acerca_regla"))
    criterios = 4 if con_regla else 3
    fallos: List[str] = []
    if not largo:
        fallos.append(f"tiene {len(resumen)} caracteres (debe tener entre {cfg['acerca_min']} y {cfg['acerca_max']})")
    if not nombra_proyecto:
        fallos.append("no nombra ningún proyecto")
    if not cifra:
        fallos.append("no da ninguna cifra que se pueda comprobar (tests, usuarios, una demo…)")
    if con_regla:
        regla = acerca.revisar(resumen)
        como = como.replace("con tu proyecto y", "con las tecnologías con las que trabajas, tu proyecto y")
        if not regla["pasa"]:
            fallos.append(datos.inteligencia()["informe_acerca_regla"]["fallo"])
    if not fallos:
        bien = "nombra las tecnologías con las que trabajas, un proyecto" if con_regla else "nombra un proyecto"
        return Resultado(1.0, f"Tu «Acerca de» tiene {len(resumen)} caracteres, {bien} y da una cifra comprobable.")
    return Resultado((criterios - len(fallos)) / criterios, "Tu «Acerca de» " + "; ".join(fallos) + ".", como=como, ejemplo=propuesta)


@regla("linkedin.aptitudes")
def _aptitudes(ctx: Contexto) -> Resultado:
    if not ctx.export.hay("Skills.csv"):
        return _sin_dato("Skills.csv")
    cfg = datos.linkedin()
    skills = [f.get("name", "").strip() for f in ctx.export.filas("Skills.csv") if f.get("name", "").strip()]
    unidas = "\n".join(skills)
    faltan = [t for t in ctx.stack if t in datos.tecnologias() and not datos.tecnologias()[t].search(unidas)]
    parte_numero = min(len(skills), cfg["aptitudes_min"]) / cfg["aptitudes_min"]
    parte_stack = 1.0 if not ctx.stack else (len(ctx.stack) - len(faltan)) / len(ctx.stack)
    fraccion = parte_numero * 0.5 + parte_stack * 0.5 if ctx.stack else parte_numero
    if fraccion >= 0.999:
        return Resultado(1.0, f"Tienes {len(skills)} aptitudes y incluyen tu stack.")
    añadir = propuestas.aptitudes(ctx.stack, datos.encontrar_tecnologias(ctx.texto_cv) if ctx.cv is not None else [], skills)
    texto = ", ".join(añadir)
    detalle = []
    if len(skills) < cfg["aptitudes_min"]:
        detalle.append(f"solo tienes {len(skills)} y conviene tener al menos {cfg['aptitudes_min']}")
    if faltan:
        detalle.append("faltan las de tu stack: " + ", ".join(faltan))
    return Resultado(fraccion, "Tus aptitudes: " + "; ".join(detalle) + ".",
                     como=("Añade estas aptitudes en tu perfil: " + texto + ".") if texto else None, ejemplo=texto or None)


@regla("linkedin.proyecto")
def _proyecto(ctx: Contexto) -> Resultado:
    if not ctx.export.hay("Projects.csv"):
        return _sin_dato("Projects.csv")
    filas = ctx.export.filas("Projects.csv")
    con_enlace = [f for f in filas if re.match(r"https?://", f.get("url", "").strip(), re.I)]
    if con_enlace:
        return Resultado(1.0, f"Tienes {plural(len(filas), 'proyecto', 'proyectos')} y «{_recortar(con_enlace[0].get('title', ''), 50)}» lleva enlace.",
                         [f.get("url", "") for f in con_enlace[:3]])
    propuesta = _propuesta(ctx, "proyecto")
    como = "En «Proyectos» añade el tuyo con el enlace al repositorio o a la demo." + (f" Por ejemplo: «{propuesta}»." if propuesta else "")
    if filas:
        return Resultado(0.5, f"Tienes {plural(len(filas), 'proyecto', 'proyectos')} pero ninguno con enlace a un repositorio o una demo.", como=como, ejemplo=propuesta or None)
    return Resultado(0.0, "No tienes ningún proyecto en tu perfil.", como=como, ejemplo=propuesta or None)


def _sitios_web(perfil: Dict[str, str]) -> List[str]:
    """Las direcciones de «Sitios web»: el export las guarda como «[PORTFOLIO:https://…,OTHER:https://…]»."""
    return re.findall(r"https?://[^\s,\]]+", perfil.get("websites", ""))


@regla("linkedin.enlaces")
def _enlaces(ctx: Contexto) -> Resultado:
    if not ctx.export.hay("Profile.csv"):
        return _sin_dato("Profile.csv")
    perfil = ctx.export.perfil()
    sitios = _sitios_web(perfil)
    esta_github = any("github.com" in s.lower() for s in sitios)
    esta_portfolio = any(_rx("portfolio").search(s) for s in sitios) or "portfolio:" in perfil.get("websites", "").lower()
    if esta_github or esta_portfolio:
        return Resultado(1.0, "Tu GitHub o tu portfolio están en «Sitios web».", sitios[:3])
    propuesta = _propuesta(ctx, "sitio-web") or "https://github.com/tu-usuario"
    como = f"En «Información de contacto» añade tu GitHub como sitio web: {propuesta}"
    if sitios:
        return Resultado(0.5, "Tienes sitios web pero ninguno es tu GitHub ni un portfolio.", sitios[:3], como=como, ejemplo=propuesta)
    return Resultado(0.0, "No tienes ningún sitio web en tu perfil.", como=como, ejemplo=propuesta)


@regla("linkedin.ubicacion")
def _ubicacion(ctx: Contexto) -> Resultado:
    if not ctx.export.hay("Profile.csv"):
        return _sin_dato("Profile.csv")
    perfil = ctx.export.perfil()
    ubicacion = perfil.get("geo location", "").strip() or ", ".join(x for x in (perfil.get("address", "").strip(), perfil.get("zip code", "").strip()) if x)
    if not ubicacion:
        ejemplo = f"{ctx.ciudad}, España" if ctx.ciudad else "Valencia, Comunidad Valenciana, España"
        return Resultado(0.0, "Tu perfil no tiene ubicación.", como=f"Edita tu perfil y pon la ciudad en la que buscas trabajo. Por ejemplo: «{ejemplo}».", ejemplo=ejemplo)
    if ctx.ciudad and normalizar(ctx.ciudad) not in normalizar(ubicacion):
        return Resultado(0.5, f"Tu ubicación es «{_recortar(ubicacion, 60)}» y buscas trabajo en {ctx.ciudad}.",
                         como=f"Si buscas trabajo en {ctx.ciudad}, pon esa ciudad en tu perfil: los reclutadores filtran por ella.", ejemplo=f"{ctx.ciudad}, España")
    return Resultado(1.0, f"Tu ubicación es «{_recortar(ubicacion, 60)}».")


def _palabras_clave(texto: str) -> List[str]:
    """Palabras que identifican un título: las de más de 3 letras y las siglas (DAW, DAM…)."""
    return [p for p in normalizar(texto).split() if len(p) > 3 or p in ("daw", "dam", "asir", "fp")]


@regla("linkedin.formacion")
def _formacion(ctx: Contexto) -> Resultado:
    if not ctx.export.hay("Education.csv"):
        return _sin_dato("Education.csv")
    filas = ctx.export.filas("Education.csv")
    if not filas:
        return Resultado(0.0, "Tu perfil no tiene ninguna formación.", como="Añade tu formación con el título exacto y las fechas.",
                         ejemplo="Técnico Superior en Desarrollo de Aplicaciones Web · IES Ejemplo · 2024 – 2026")
    if ctx.cv is None:
        return Resultado(1.0, f"Tienes {plural(len(filas), 'formación', 'formaciones')}. Sin tu CV no puedo comprobar que coinciden.")
    cv = normalizar(ctx.texto_cv)
    mejor_titulo, mejor_fechas = 0.0, 0.0
    desacuerdos: List[str] = []
    for f in filas:
        titulo = f.get("degree name", "") or f.get("school name", "")
        claves = _palabras_clave(titulo)
        coincide = (sum(1 for p in claves if p in cv) / len(claves)) if claves else 0.0
        años = [parsear_fecha(f.get("end date", "")), parsear_fecha(f.get("start date", ""))]
        años = [a[0] for a in años if a]
        fechas_ok = bool(años) and any(str(a) in ctx.texto_cv for a in años)
        mejor_titulo = max(mejor_titulo, 1.0 if coincide >= 0.5 else 0.0)
        mejor_fechas = max(mejor_fechas, 1.0 if fechas_ok else 0.0)
        if coincide < 0.5:
            desacuerdos.append(f"el título «{_recortar(titulo, 60)}» no aparece como tal en tu CV")
        if not fechas_ok and años:
            desacuerdos.append(f"las fechas de «{_recortar(titulo, 60)}» ({', '.join(str(a) for a in años)}) no aparecen en tu CV")
    fraccion = 0.4 + 0.3 * mejor_titulo + 0.3 * mejor_fechas
    if fraccion >= 0.999:
        return Resultado(1.0, "Tu formación de LinkedIn coincide con la de tu CV (título y fechas).")
    return Resultado(fraccion, "Tu formación no coincide del todo con la de tu CV: " + "; ".join(dict.fromkeys(desacuerdos)) + ".",
                     como="Pon en LinkedIn el título y las fechas exactamente como en el CV (o corrige el CV si es el que está mal).")


@regla("linkedin.experiencia")
def _experiencia(ctx: Contexto) -> Resultado:
    filas = ctx.export.filas("Positions.csv")
    if not ctx.export.hay("Positions.csv") or not filas:
        return Resultado(None, "No hay puestos en tu perfil (o el export no trae Positions.csv): no hay nada que comprobar.")
    buenos = [f for f in filas if _rx("accion").search(f.get("description", ""))]
    sin = [f"{f.get('title', '') or 'Puesto'} en {f.get('company name', '') or '—'}" for f in filas if f not in buenos]
    if not sin:
        return Resultado(1.0, "Tu puesto cuenta qué hiciste." if len(filas) == 1 else f"Los {len(filas)} puestos cuentan qué hiciste.")
    return Resultado(len(buenos) / len(filas), f"{len(sin)} de {plural(len(filas), 'puesto', 'puestos')} no {'cuenta' if len(sin) == 1 else 'cuentan'} nada concreto: " + "; ".join(sin[:4]) + ".", sin[:6])


def _proyectos_cv(ctx: Contexto) -> List[str]:
    """Proyectos que se conocen (repos de la candidatura y proyectos de LinkedIn) y que el CV nombra."""
    cv = normalizar(ctx.texto_cv)
    nombres = list(dict.fromkeys(n for n in ctx.proyectos if n.strip()))
    return [n for n in nombres if normalizar(n) and normalizar(n) in cv]


@regla("linkedin.coherencia-cv")
def _coherencia(ctx: Contexto) -> Resultado:
    if ctx.cv is None:
        return Resultado(None, "Sin tu CV no puedo comparar lo que cuenta con tu LinkedIn. Pásalo con --cv o ponlo en la carpeta cv/ de tu candidatura.")
    texto_ln = ctx.texto_linkedin()
    if not texto_ln.strip():
        return Resultado(None, "El export no trae texto de tu perfil que comparar.")
    ln_norm = normalizar(texto_ln)
    tec_cv = set(datos.encontrar_tecnologias(ctx.texto_cv))
    tec_ln = set(datos.encontrar_tecnologias(texto_ln))
    proyectos_ln = [f.get("title", "").strip() for f in ctx.export.filas("Projects.csv") if f.get("title", "").strip()]
    cv_norm = normalizar(ctx.texto_cv)
    proy_cv = _proyectos_cv(ctx)
    proy_cv_sin_ln = [n for n in proy_cv if normalizar(n) not in ln_norm]
    proy_ln_sin_cv = [n for n in proyectos_ln if normalizar(n) not in cv_norm]
    cv_sin_ln = sorted(tec_cv - tec_ln - datos.cubiertas_por(tec_ln))
    ln_sin_cv = sorted(tec_ln - tec_cv - datos.cubiertas_por(tec_cv))
    items_cv = len(tec_cv) + len(proy_cv)
    items_ln = len(tec_ln) + len(proyectos_ln)
    en_ln = (items_cv - len(cv_sin_ln) - len(proy_cv_sin_ln)) / items_cv if items_cv else 1.0
    en_cv = (items_ln - len(ln_sin_cv) - len(proy_ln_sin_cv)) / items_ln if items_ln else 1.0
    fraccion = max(0.0, min(1.0, 0.7 * en_ln + 0.3 * en_cv))
    if fraccion >= 0.999:
        return Resultado(1.0, "El stack y los proyectos de tu CV aparecen en LinkedIn, y al revés.")
    diferencias: List[str] = []
    if cv_sin_ln:
        diferencias.append("En tu CV pero no en LinkedIn: " + ", ".join(cv_sin_ln))
    if proy_cv_sin_ln:
        diferencias.append("Proyectos de tu CV que no están en LinkedIn: " + ", ".join(proy_cv_sin_ln))
    if ln_sin_cv:
        diferencias.append("En LinkedIn pero no en tu CV: " + ", ".join(ln_sin_cv))
    if proy_ln_sin_cv:
        diferencias.append("Proyectos de LinkedIn que no están en tu CV: " + ", ".join(proy_ln_sin_cv))
    return Resultado(fraccion, "Tu CV y tu LinkedIn no cuentan lo mismo. " + " · ".join(diferencias), diferencias)


def _frases_que_restan(export: Export) -> Dict[str, Any]:
    """Sombra del clasificador (3.6-3.7): `extra["modelo"]` con la probabilidad de «bueno» del titular, y `extra["frases_que_restan"]`
    con las frases hechas del titular y del «Acerca de». Ninguna nota cambia. El «Acerca de» ya no lleva la nota del modelo: lo juzga la
    regla validada (A.6 de docs/PLAN-ACERCA.md); su lista de frases hechas sí sigue."""
    perfil = export.perfil() if export.hay("Profile.csv") else {}
    textos = {tipo: perfil.get(campo, "").strip() for tipo, campo in (("titular", "headline"), ("acerca", "summary"))}
    salida: Dict[str, Any] = {}
    notas = {tipo: clasificador.puntuar(tipo, texto) for tipo, texto in textos.items() if texto and tipo != "acerca"}
    notas = {k: v for k, v in notas.items() if v is not None}
    if notas:
        salida["modelo"] = notas
    halladas = {tipo: clasificador.frases_que_restan(tipo, texto) for tipo, texto in textos.items()}
    halladas = {k: v for k, v in halladas.items() if v}
    if halladas:
        salida["frases_que_restan"] = halladas
    return salida


def _acerca_regla(export: Export) -> Dict[str, Any]:
    """Sombra de la regla de «Acerca de» (docs/PLAN-ACERCA.md, A.3): `extra["acerca"]["regla"]`. Sin peso: `linkedin.acerca-de` no cambia."""
    perfil = export.perfil() if export.hay("Profile.csv") else {}
    texto = perfil.get("summary", "").strip()
    return {"acerca": {"regla": acerca.revisar(texto)}} if texto else {}


def _lineas_de_linkedin(ctx: Contexto) -> List[str]:
    """Lo que cuenta el perfil de lo que has hecho: las descripciones de los puestos y el «Acerca de», una frase o viñeta por línea."""
    textos = [f.get("description", "") for f in ctx.export.filas("Positions.csv")]
    perfil = ctx.export.filas("Profile.csv")
    if perfil:
        textos.append(perfil[0].get("summary", ""))
    lineas: List[str] = []
    for t in textos:
        for trozo in re.split(r"[\r\n]+|(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ])", t or ""):
            if trozo.strip():
                lineas.append(trozo.strip())
    return lineas


def formacion_detectada(export: Export, cv: Optional[Documento]) -> str:
    """Sin candidatura no sé qué estudiaste: lo leo de Education.csv y, si no, del CV («Grado en…», «DAW», «bootcamp»).
    Si no lo encuentro, devuelvo "" y el texto propuesto deja el hueco «[tu formación]» en vez de inventarse un ciclo de FP (F2)."""
    textos = [f"{f.get('degree name', '')} {f.get('school name', '')}" for f in export.filas("Education.csv")] + ([cv.texto] if cv is not None else [])
    for tipo, patron in datos.linkedin()["formacion_detectar"].items():      # en orden: un grado pesa más que un curso
        if any(re.search(patron, t, re.I) for t in textos):
            return tipo
    return ""


# ---------------------------------------------------------------------------
def analizar(export: Export, objetivo: str = "", stack: Optional[List[str]] = None, ciudad: str = "", github: str = "", formacion: str = "fp",
             nombre: str = "", cv: Optional[Documento] = None, proyecto: Optional[PerfilRepo] = None, proyectos: Optional[List[str]] = None,
             fichas: Optional[List[Dict[str, Any]]] = None, demanda: Optional[Dict[str, int]] = None, total_ofertas: int = 0, tratamiento: str = "ambos") -> Informe:
    """Pasa las nueve comprobaciones al export de LinkedIn. Con tu CV, la ficha de tus repos y la demanda de tus ofertas, los textos
    propuestos cuentan lo que has hecho de verdad y usan las palabras que buscan los reclutadores."""
    formacion = formacion or formacion_detectada(export, cv)
    ctx = Contexto(export, list(stack or []), ciudad, github, formacion, nombre, cv, proyecto, list(proyectos or []), list(fichas or []),
                   dict(demanda or {}), total_ofertas, tratamiento)
    hallazgos: List[Hallazgo] = []
    for id_, funcion in REGLAS.items():
        try:
            res = funcion(ctx)
        except Exception as exc:  # una regla rota no debe tumbar la revisión
            res = Resultado(None, f"No se pudo comprobar ({exc.__class__.__name__}).")
        hallazgos.append(construir(id_, MODULO, res))
    aplicables = [h for h in hallazgos if h.aplica]
    if aplicables:
        nota, sin_tope, categorias = puntuacion.puntuar(hallazgos, datos.categorias(MODULO))
        letra, etiqueta, resumen = puntuacion.tramo(nota)
    else:
        nota = sin_tope = -1
        categorias, letra, etiqueta = [], "", "Sin datos que comprobar"
        resumen = "El export no trae ninguno de los archivos con los que puntúo tu perfil. " + datos.linkedin()["como_pedir_el_export"]
    avisos: List[str] = []
    if export.faltan:
        avisos.append("El export no trae " + ", ".join(export.faltan) + ": las comprobaciones que dependen de ellos quedan como «no aplica». "
                      "Con la descarga rápida de LinkedIn suelen venir todos.")
    if cv is None:
        avisos.append("No he podido comparar con tu CV (pásalo con --cv o ponlo en la carpeta cv/ de tu candidatura): la formación y la coherencia no cuentan.")
    return Informe(
        modulo=MODULO, objetivo=objetivo or export.origen, nota=nota, nota_sin_tope=sin_tope, letra=letra, etiqueta=etiqueta, resumen=resumen,
        categorias=categorias, hallazgos=hallazgos, avisos=avisos,
        extra={"titulo": "Tu perfil de LinkedIn", "archivos_leidos": export.leidos, "archivos_faltan": export.faltan,
               "propuestas": propuestas_de(ctx), "palabras_clave": palabras_clave(ctx), "total_ofertas": total_ofertas, "manual": list(datos.linkedin()["manual"]), "con_cv": cv is not None,
               **({"vinetas": vinetas.resumen(_lineas_de_linkedin(ctx))} if datos.inteligencia()["sombra"]["vinetas"] else {}),
               **(_frases_que_restan(export) if datos.inteligencia()["sombra"]["clasificador"] else {}),
               **(_acerca_regla(export) if datos.inteligencia()["sombra"].get("acerca_regla") else {})},
        version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )


def analizar_ruta(ruta: Path, **kw) -> Informe:
    """Lee el export (zip o carpeta) y lo analiza."""
    return analizar(leer(ruta), objetivo=ruta.name, **kw)
