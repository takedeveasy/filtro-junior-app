"""Reglas del CV. Cada una recibe el `Contexto` y devuelve un `Resultado`.

Título, peso, textos, gravedad y esfuerzo viven en `datos/comprobaciones.json`. Estados de cada regla:
correcto = 1, aviso = 0,5, fallo = 0 de sus puntos.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from ...nucleo import datos, vinetas
from ...nucleo.modelo import Resultado
from ...nucleo.textos import plural
from ..oferta.encaje import EvidenciaCV, cobertura, fragmento_de_ingles, nivel_de_ingles, porcentaje
from ..oferta.requisitos import clasificar
from .lectura import Documento

PATRONES_SECCION = {
    "perfil": r"perfil|sobre m[ií]|resumen|profile|summary|about me",
    "proyecto": r"proyectos?(?:\s+destacados?|\s+personales?)?|(?:featured\s+|personal\s+|side\s+)?projects?|portfolio|portafolio",
    "experiencia": r"experiencia(?:\s+(?:profesional|laboral))?|experience|work experience|empleo",
    "formacion": r"formaci[oó]n(?:\s+(?:acad[eé]mica|e\s+idiomas))?|educaci[oó]n|education|estudios",
    "habilidades": r"habilidades|competencias|skills|tecnolog[ií]as|conocimientos(?:\s+t[eé]cnicos)?|stack",
    "idiomas": r"idiomas|languages",
}
ROL = re.compile(r"desarroll|developer|programador|engineer|ingenier|full[\s-]?stack|front[\s-]?end|back[\s-]?end|software|web|m[oó]vil|mobile|android|qa\b|devops|datos|data|t[eé]cnic[oa]\s+(?:de|en)\s+sistemas|sistemas|sysadmin|analista|tester", re.I)
URL = re.compile(r"(?:https?://)?(?:www\.)?(?:[a-z0-9-]+\.)+(?:com|es|io|dev|app|net|org|me|site|page|vercel\.app|netlify\.app|onrender\.com)(?:/[^\s)]*)?", re.I)
CORREO = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
NUMERO = re.compile(r"\d")
DECISION = re.compile(r"\badr\b|decid|document[eé]|eleg[ií]|propuse|detect[eé]|reduj|mejor[eé]|automatic|desplegu|despliegue|tests?\b|\bci\b|demo|migr[eé]|optimic", re.I)
VINETA = re.compile(r"^\s*(?:[•·▪◦‣∙*\-–—]|\d+[.)])\s+")
MARCAS_DE_NIVEL = re.compile(r"[★☆✩✪●○◉◎■□▪▫⬤◯]{2,}|\b\d{2,3}\s?%|\b\d{1,2}\s?/\s?(?:5|10)\b|nivel\s*:\s*\d", re.I)
VAGO = re.compile(
    r"\b(?:proactiv|din[aá]mic|apasionad|resolutiv|motivad|polivalente|perfeccionista)\w*|trabajo en equipo|"
    r"capacidad de (?:trabajo|aprendizaje|adaptaci[oó]n)(?: en equipo)?|ganas de aprender|orientad[oa] a resultados|"
    r"team player|hard[\s-]?working",
    re.I,
)
SENSIBLE = [
    ("DNI o NIE", re.compile(r"\b(?:dni|nie|nif)\b|\b\d{8}[ -]?[A-Za-z]\b|\b[XYZxyz][ -]?\d{7}[ -]?[A-Za-z]\b")),
    ("fecha de nacimiento o edad", re.compile(r"fecha de nacimiento|nacid[oa] el|\bedad\s*:|\b\d{2}\s+años\b", re.I)),
    ("estado civil", re.compile(r"estado civil|solter[oa]|casad[oa]", re.I)),
    ("dirección completa", re.compile(r"\b(?:c/|calle|avda\.?|avenida|plaza|pza\.?)\s+[^\n,]{2,40},?\s*\d+|\b(?:0[1-9]|[1-4]\d|5[0-2])\d{3}\b(?=\s+(?-i:[A-ZÁÉÍÓÚ][a-záéíóúñ]+))", re.I)),      # código postal (01000-52999) y ciudad con mayúscula: «45000 usuarios» no lo es
]
OBVIO = re.compile(r"\b(?:microsoft\s+)?office\b|\bword\b|\bexcel\b|\bpowerpoint\b|\binternet\b|redes sociales|correo electr[oó]nico", re.I)
INGLES = re.compile(r"\bingl[eé]s\b|\benglish\b", re.I)
NIVEL_INGLES = re.compile(r"\b[ABC][12]\b|nativo|biling[uü]e|native|fluent|first|advanced|proficiency|toefl|ielts|toeic|aptis|linguaskill", re.I)
NOMBRE_DE_ARCHIVO = re.compile(r"[A-Za-zÁÉÍÓÚÑáéíóúñü]+(?:-[A-Za-zÁÉÍÓÚÑáéíóúñü]+)+-CV(?:[-_](?:v\d+|\d{1,4}|final|definitivo|es|en))*\.(?:pdf|docx|md|txt)", re.I)      # -v2, -final, _2026…; un .md o .txt no tiene que ser .pdf

FRACCION = {"ok": 1.0, "aviso": 0.5, "fallo": 0.0}
COMO_COMPROBAR_OCULTO = ("Compruébalo tú también en un minuto: abre el CV, pulsa Ctrl+A (Cmd+A en Mac) para seleccionarlo todo y pégalo en el "
                         "Bloc de notas. Si ahí aparece algo que no ves en el CV, es texto oculto: bórralo. Y si una tecnología sale "
                         "muchas veces seguidas, déjala solo donde la demuestras.")


def _r(estado: str, detalle: str, como: Optional[str] = None, evidencia: Optional[List[str]] = None) -> Resultado:
    return Resultado(FRACCION[estado], detalle, list(evidencia or []), como=como)


# ---------------------------------------------------------------------------
# utilidades de lectura del texto
def lineas_de(texto: str) -> List[str]:
    return [ln.strip() for ln in texto.splitlines() if ln.strip()]


def _encabezado(linea: str) -> Optional[str]:
    for nombre, rx in PATRONES_SECCION.items():
        if re.match(rf"\s*(?:[#*_]+\s*)?(?:{rx})\s*:(?=\s|$)", linea, re.I) and len(linea) <= 80:
            return nombre      # «Proyectos: App de tareas en Kotlin…»: el encabezado y su primera línea juntos
    limpia = re.sub(r"[\d:·|#*_]+", " ", linea).strip()
    if not limpia or len(limpia) > 40:
        return None
    for nombre, rx in PATRONES_SECCION.items():
        if re.fullmatch(rf"(?:{rx})(?:\s+.{{0,15}})?", limpia, re.I):
            return nombre
    return None


def secciones(lineas: List[str]) -> List[Tuple[str, int]]:
    """Secciones encontradas con la línea en la que empiezan, en orden."""
    halladas, vistas = [], set()
    for i, ln in enumerate(lineas):
        nombre = _encabezado(ln)
        if nombre and nombre not in vistas:
            halladas.append((nombre, i))
            vistas.add(nombre)
    return halladas


def _lineas_de_secciones(lineas: List[str], secs: List[Tuple[str, int]], nombres: Tuple[str, ...]) -> List[str]:
    salida = []
    for k, (nombre, inicio) in enumerate(secs):
        if nombre in nombres:
            fin = secs[k + 1][1] if k + 1 < len(secs) else len(lineas)
            salida.extend(lineas[inicio + 1:fin])
    return salida


def _parece_dos_columnas(maquetado: str) -> bool:
    filas = [r.rstrip() for r in maquetado.splitlines() if r.strip()]
    if len(filas) < 10:
        return False
    huecos = sum(1 for r in filas if re.search(r"\S\s{6,}\S", r.strip()) and len(r.strip()) > 30)
    sangrias = [len(r) - len(r.lstrip()) for r in filas]
    con_sangria = sum(1 for n in sangrias if n >= 20)
    al_borde = sum(1 for n in sangrias if n < 5)
    return huecos / len(filas) > 0.35 or (con_sangria / len(filas) > 0.25 and al_borde / len(filas) > 0.25)


def unir_lineas_cortadas(lineas: List[str]) -> List[str]:
    """Une las líneas que el PDF ha cortado: una línea que empieza en minúscula continúa la anterior."""
    unidas: List[str] = []
    for ln in lineas:
        if unidas and not VINETA.match(ln) and ln[:1].islower() and not unidas[-1].endswith((".", ";", ":")):
            unidas[-1] = unidas[-1] + " " + ln
        else:
            unidas.append(ln)
    return unidas


def _porcentaje_es_nivel(texto: str, marca: str) -> bool:
    """«JavaScript 80 %» es una marca de nivel; «reduje un 40 % el tiempo» no lo es."""
    for m in re.finditer(re.escape(marca), texto):
        antes = texto[max(0, m.start() - 30):m.start()]
        if datos.encontrar_tecnologias(antes[-20:]) and not re.search(r"reduj|mejor|baj|sub|aument|ahorr|un\s*$", antes, re.I):
            return True
    return False


def evidencia_de(lineas: List[str], secs: List[Tuple[str, int]], texto: str) -> EvidenciaCV:
    """Qué tecnologías demuestra el CV (en una línea de proyecto o experiencia) y cuáles solo nombra (habilidades, perfil, formación…)."""
    cuerpo = unir_lineas_cortadas(_lineas_de_secciones(lineas, secs, ("proyecto", "experiencia")))
    niveles: Dict[str, str] = {t: "nombrado" for t in datos.encontrar_tecnologias_sin_enlaces(texto)}
    ejemplos: Dict[str, str] = {}
    for ln in cuerpo:
        limpia = VINETA.sub("", ln)
        for t in datos.encontrar_tecnologias_sin_enlaces(limpia):
            niveles[t] = "demostrado"
            ejemplos.setdefault(t, limpia if len(limpia) <= 140 else limpia[:137].rstrip() + "…")
    hay = any(n in ("proyecto", "experiencia") for n, _ in secs)
    ingles = nivel_de_ingles(" ".join(fragmento_de_ingles(ln) for ln in lineas if INGLES.search(ln)))
    return EvidenciaCV(niveles, ejemplos, hay, texto_lineas=[VINETA.sub("", ln) for ln in cuerpo if len(ln) > 25], nivel_ingles=ingles)


def evidencia(doc: Documento) -> EvidenciaCV:
    """Evidencia de un CV ya leído, para compararlo con una oferta o con sus repos."""
    lineas = lineas_de(doc.texto)
    return evidencia_de(lineas, secciones(lineas), doc.texto)


def encaje_con_oferta(ev: EvidenciaCV, oferta: str) -> Dict[str, Any]:
    """Requisitos de la oferta y su estado en el CV: demostrado, nombrado o falta, con el encaje ponderado (0-100)."""
    cob = cobertura(clasificar(oferta), ev)
    pct = porcentaje(cob)
    return {
        "requisitos": [c.tecnologia for c in cob],
        "reconocidos": [c.tecnologia for c in cob if c.estado != "falta"],
        "demostrados": [c.tecnologia for c in cob if c.estado == "demostrado"],
        "nombrados": [c.tecnologia for c in cob if c.estado == "nombrado"],
        "faltan": [c.tecnologia for c in cob if c.estado == "falta"],
        "detalle": [{"tecnologia": c.tecnologia, "clase": c.clase, "estado": c.estado, "por": c.por} for c in cob],
        "encaje": None if pct is None else round(pct, 1),
    }


def relleno_de_palabras(texto: str) -> List[str]:
    """Relleno de palabras clave: un bloque de más de 25 términos seguidos con comas o una tecnología repetida más de 8 veces."""
    cfg = datos.ats()
    salida: List[str] = []
    bloque = mejor = 0
    for ln in texto.splitlines() + [""]:
        terminos = [t for t in ln.split(",") if t.strip()]
        es_lista = ln.count(",") >= 1 and all(len(t.split()) <= cfg["max_palabras_por_termino"] for t in terminos)
        if es_lista:
            bloque += len(terminos)
        else:
            mejor, bloque = max(mejor, bloque), 0
    if mejor > cfg["max_terminos_en_bloque"]:
        salida.append(f"una lista de {mejor} términos seguidos separados por comas")
    for nombre, rx in datos.tecnologias().items():
        if nombre in cfg["excluir_repeticion"]:
            continue
        veces = len(rx.findall(texto))
        if veces > cfg["max_repeticiones"]:
            salida.append(f"«{nombre}» aparece {veces} veces")
    return salida


# ---------------------------------------------------------------------------
@dataclass
class Contexto:
    doc: Documento
    nombre_archivo: str
    oferta: Optional[str] = None
    sondeo: Optional[Callable[[str], str]] = None  # función url -> "ok" o motivo del fallo; solo con --online
    texto: str = ""
    lineas: List[str] = field(default_factory=list)
    palabras: int = 0
    secs: List[Tuple[str, int]] = field(default_factory=list)
    encaje: Optional[Dict[str, Any]] = None
    evidencia: EvidenciaCV = field(default_factory=EvidenciaCV)

    def __post_init__(self):
        self.texto = self.doc.texto
        self.lineas = lineas_de(self.texto)
        self.palabras = len(re.findall(r"\w+", self.texto))
        self.secs = secciones(self.lineas)
        self.evidencia = evidencia_de(self.lineas, self.secs, self.texto)
        if self.oferta:
            self.encaje = encaje_con_oferta(self.evidencia, self.oferta)

    @property
    def nombres_de_secciones(self) -> List[str]:
        return [n for n, _ in self.secs]


# id con espacio de nombres ("cv.rol") -> función, en el orden en que se muestran.
REGLAS: Dict[str, Callable[[Contexto], Resultado]] = {}
# Solo se evalúan si el usuario las pide: --online y --oferta.
OPCIONALES = {"cv.enlaces": "sondeo", "cv.oferta": "oferta"}


def regla(id: str):
    def deco(fn):
        if id in REGLAS:
            raise ValueError(f"Regla duplicada: {id}")
        REGLAS[id] = fn
        return fn
    return deco


def _sin_texto(c: Contexto, minimo: int) -> bool:
    letras = sum(ch.isalpha() for ch in c.texto)
    basura = c.texto.count("(cid:") + c.texto.count("�")
    return letras < minimo or basura > 5


def ilegible(c: Contexto) -> bool:
    """¿No se saca texto del archivo (una imagen, un escaneo, un PDF de Canva sin texto)? Entonces no hay nada que puntuar.

    Es más estricto que el aviso de «texto_plano», que salta con menos de 300 letras: un CV corto pero de texto sí se puntúa.
    """
    minimo = int(datos.ats()["letras_minimas_para_puntuar"])
    if c.doc.formato in ("txt", "md"):
        minimo = min(minimo, 30)     # un texto plano nunca es una imagen: si tiene texto, se lee
    return _sin_texto(c, minimo)


@regla("cv.texto-plano")
def texto_plano(c: Contexto) -> Resultado:
    dos_columnas = _parece_dos_columnas(c.doc.texto_maquetado) or c.doc.columnas
    if _sin_texto(c, 300) and c.doc.formato in ("txt", "md"):
        return _r("ok", "Es texto plano: un ATS lo lee tal cual. (Es corto: añade proyectos, estudios y tecnologías, cada uno en su apartado.)")
    if _sin_texto(c, 300):
        return _r("fallo", "Casi no se puede extraer texto del archivo: un ATS lo leerá vacío o con símbolos raros.",
                  "Exporta el CV desde el editor como PDF con texto (no como imagen ni escaneado) y repite la prueba.")
    if dos_columnas or c.doc.tabla:
        motivo = "parece maquetado a dos columnas" if dos_columnas else "usa tablas para colocar el contenido"
        return _r("aviso", f"El texto se extrae, pero el CV {motivo}: al convertirlo a texto, el orden puede mezclarse.",
                  "Pasa a una sola columna, sin tablas. Ábrelo, selecciona todo (Ctrl+A), pégalo en el Bloc de notas y comprueba que se lee en orden.")
    return _r("ok", "El texto se extrae completo y en una columna.")


@regla("cv.texto-oculto")
def texto_oculto(c: Contexto) -> Resultado:
    # Solo resta: un CV limpio la supera (se ve como correcta) sin sumar puntos, para no cambiar la nota de los CV limpios.
    ocultos = list(c.doc.ocultos)
    relleno = relleno_de_palabras(c.texto)
    if not ocultos and not relleno:
        return Resultado(1.0, "No he encontrado texto oculto ni relleno de palabras clave. " + COMO_COMPROBAR_OCULTO, peso=0)
    partes = []
    if ocultos:
        partes.append(f"hay {plural(len(ocultos), 'fragmento', 'fragmentos')} que quien lee no ve (blanco, oculto o de menos de {datos.ats()['tamano_minimo_pt']} pt)")
    if relleno:
        partes.append("relleno de palabras clave: " + "; ".join(relleno))
    return _r("fallo", "Se ha detectado: " + "; ".join(partes) + ".",
              evidencia=ocultos[:5] + [f"Relleno: {r}" for r in relleno[:5]])


@regla("cv.una-pagina")
def una_pagina(c: Contexto) -> Resultado:
    paginas = c.doc.paginas
    if paginas == 1:
        return _r("ok", "Ocupa una página.")
    if paginas and paginas >= 2:
        return _r("fallo", f"Ocupa {paginas} páginas.")
    cabe = c.palabras <= 650
    return _r("ok" if cabe else "aviso",
              f"No puedo contar páginas en este formato; tiene {plural(c.palabras, 'palabra', 'palabras')}" + (" (cabe en una página)." if cabe else ", probablemente más de una página."),
              None if cabe else "Recorta hasta unas 450-600 palabras.")


@regla("cv.rol")
def rol(c: Contexto) -> Resultado:
    cabecera = " ".join(c.lineas[:4])
    hay_rol, hay_stack = bool(ROL.search(cabecera)), bool(datos.encontrar_tecnologias(cabecera))
    if hay_rol and hay_stack:
        return _r("ok", "Las primeras líneas dicen qué buscas y con qué tecnologías.")
    falta = " ni ".join(x for x, ok in (("el rol", hay_rol), ("el stack", hay_stack)) if not ok)
    return _r("fallo" if not hay_rol else "aviso", f"En las primeras líneas no aparece {falta}.")


@regla("cv.proyecto")
def proyecto(c: Contexto) -> Resultado:
    if "proyecto" not in c.nombres_de_secciones:
        return _r("fallo", "No encuentro una sección de proyecto.")
    pos = dict(c.secs)
    antes = all(pos["proyecto"] < pos[o] for o in ("experiencia", "formacion") if o in pos)
    lineas = _lineas_de_secciones(c.lineas, c.secs, ("proyecto",))
    enlace = any(URL.search(ln) or re.search(r"\bdemo\b", ln, re.I) for ln in lineas[:8])
    if antes and enlace:
        return _r("ok", "El proyecto va arriba y enlaza a la demo o al repositorio.")
    problemas = ([] if antes else ["va después de la experiencia o la formación"]) + ([] if enlace else ["no tiene enlace a la demo ni al repositorio"])
    return _r("aviso", "El proyecto " + " y ".join(problemas) + ".",
              "Con poca experiencia, lo más fuerte va arriba. Pon el enlace en la misma línea del nombre del proyecto.")


def lineas_de_logros(c: Contexto) -> List[str]:
    """Las líneas de proyecto y experiencia que se leen como «lo que hice» (las mismas que mira `cv.pruebas`), sin viñeta."""
    cuerpo = _lineas_de_secciones(c.lineas, c.secs, ("proyecto", "experiencia"))
    return [VINETA.sub("", ln) for ln in unir_lineas_cortadas(cuerpo) if len(ln) > 25 and not _encabezado(ln)]


@regla("cv.pruebas")
def pruebas(c: Contexto) -> Resultado:
    cuerpo = _lineas_de_secciones(c.lineas, c.secs, ("proyecto", "experiencia"))
    candidatas = [VINETA.sub("", ln) for ln in unir_lineas_cortadas(cuerpo) if len(ln) > 25 and not _encabezado(ln)]
    if not candidatas:
        return _r("aviso", "No encuentro líneas de proyecto o experiencia que revisar.",
                  "Describe el proyecto y la experiencia en 2-4 líneas cada uno: qué hiciste, cómo y una prueba.")
    if datos.inteligencia()["puntua"]["vinetas"]:       # 2.6: igual que antes, pero con el análisis de la viñeta: un año o la versión de una tecnología ya no son una cifra
        analizadas = vinetas.analizar_todas(candidatas)
        if analizadas:
            candidatas = [v.texto for v in analizadas]
            flojas = [v.texto for v in analizadas if not (v.cifra or v.enlace or v.decision)]
            if datos.inteligencia()["puntua"]["clasificador"]:       # 3.8: la mitad de cada línea es la regla y la otra mitad, el modelo entrenado (si no hay modelo, solo la regla)
                from ...nucleo import clasificador
                peso = datos.inteligencia()["clasificador"]["peso_en_pruebas"]
                partes = []
                for v in analizadas:
                    regla_ = 1.0 if (v.cifra or v.enlace or v.decision) else 0.0
                    # «Proyecto · qué es · enlace» es un título, no un logro: el modelo se entrenó con logros y no lo juzga.
                    es_titulo = not v.verbo and v.enlace and " · " in v.texto
                    modelo = None if es_titulo else clasificador.puntuar("vineta", v.texto)
                    partes.append(regla_ if modelo is None else (1 - peso) * regla_ + peso * modelo)
                parte = sum(partes) / len(partes)
                estado = "ok" if parte >= 0.7 else "aviso" if parte >= 0.4 else "fallo"
                return _r(estado, f"{len(candidatas) - len(flojas)} de {len(candidatas)} líneas de proyecto y experiencia tienen cifra, enlace o decisión. "
                                  f"Además se mira si se leen como una prueba, y este apartado queda en un {round(parte * 100)} %.", evidencia=flojas[:4])
        else:
            flojas = [ln for ln in candidatas if not (NUMERO.search(ln) or URL.search(ln) or DECISION.search(ln))]
    else:
        flojas = [ln for ln in candidatas if not (NUMERO.search(ln) or URL.search(ln) or DECISION.search(ln))]
    parte = 1 - len(flojas) / len(candidatas)
    estado = "ok" if parte >= 0.7 else "aviso" if parte >= 0.4 else "fallo"
    return _r(estado, f"{round(parte * 100)} % de las líneas de proyecto y experiencia tienen cifra, enlace o decisión "
                      f"({len(candidatas) - len(flojas)} de {len(candidatas)}).", evidencia=flojas[:4])


@regla("cv.niveles")
def niveles(c: Contexto) -> Resultado:
    marcas = sorted({m.group(0) for m in MARCAS_DE_NIVEL.finditer(c.texto)})
    marcas = [m for m in marcas if not re.fullmatch(r"\d{2,3}\s?%", m) or _porcentaje_es_nivel(c.texto, m)]
    if marcas:
        return _r("fallo", "Hay marcas de nivel: " + ", ".join(marcas[:4]) + ".")
    return _r("ok", "No hay marcas de nivel.")


@regla("cv.sobra")
def sobra(c: Contexto) -> Resultado:
    hallado = [etiqueta for etiqueta, rx in SENSIBLE if rx.search(c.texto)]
    obvias = sorted({m.group(0) for m in OBVIO.finditer(c.texto)}, key=str.lower)
    de_mas = hallado + ([f"herramientas que se dan por hechas ({', '.join(obvias[:3])})"] if obvias else [])
    if de_mas:
        return _r("aviso", "Sobra: " + "; ".join(de_mas) + ".")
    return _r("ok", "No hay datos personales innecesarios.")


@regla("cv.adjetivos")
def adjetivos(c: Contexto) -> Resultado:
    vagos = sorted({m.group(0).lower() for m in VAGO.finditer(c.texto)})
    if vagos:
        return _r("aviso", "Adjetivos que cualquiera podría poner: " + ", ".join(vagos[:5]) + ".")
    return _r("ok", "No hay adjetivos vacíos.")


@regla("cv.contacto")
def contacto(c: Contexto) -> Resultado:
    tiene = {"correo": bool(CORREO.search(c.texto)), "LinkedIn": "linkedin" in c.texto.lower(), "GitHub": "github" in c.texto.lower()}
    faltan = [k for k, v in tiene.items() if not v]
    if not faltan:
        return _r("ok", "Están los tres.")
    return _r("fallo" if not tiene["correo"] else "aviso", "Falta: " + ", ".join(faltan) + ".")


@regla("cv.ingles")
def ingles(c: Contexto) -> Resultado:
    lineas = [ln for ln in c.lineas if INGLES.search(ln)]
    if not lineas:
        return _r("aviso", "No aparece el inglés.")
    if any(NIVEL_INGLES.search(ln) for ln in lineas):
        return _r("ok", "El inglés aparece con su nivel.")
    return _r("aviso", "Aparece el inglés, pero sin nivel.", "Añade el nivel MCER (A2, B1, B2…) o un certificado.")


@regla("cv.archivo")
def archivo(c: Contexto) -> Resultado:
    bien = bool(NOMBRE_DE_ARCHIVO.fullmatch(c.nombre_archivo))
    return _r("ok" if bien else "aviso", f"Se llama «{c.nombre_archivo}».")


@regla("cv.enlaces")
def enlaces(c: Contexto) -> Resultado:
    urls = sorted({u.rstrip(".,;") for u in URL.findall(c.texto) if "@" not in u})[:8]
    rotos = []
    for u in urls:
        res = c.sondeo(u if u.startswith("http") else "https://" + u)
        if res != "ok":
            rotos.append(f"{u} ({res})")
    if rotos:
        return _r("fallo", "No responden: " + ", ".join(rotos) + ".")
    return _r("ok", f"Responden los {len(urls)} enlaces revisados.")


@regla("cv.oferta")
def oferta(c: Contexto) -> Resultado:
    e = c.encaje
    if not e or not e["requisitos"] or e["encaje"] is None:
        return Resultado(None, "No reconozco tecnologías en el texto de la oferta.")
    clases = {d["tecnologia"]: d["clase"] for d in e["detalle"]}
    etiqueta = lambda t: f"{t} ({'imprescindible' if clases[t] == 'imprescindible' else 'deseable'})"  # noqa: E731
    evidencia = [f"Falta en el CV: {etiqueta(t)}" for t in e["faltan"][:6]]
    evidencia += [f"Solo nombrado, llévalo a la línea del proyecto: {etiqueta(t)}" for t in e["nombrados"][:4]]
    pendientes = e["faltan"] + e["nombrados"]       # lo que la oferta pide y el CV aún no demuestra
    ejemplo = None
    if pendientes:
        pide = pendientes[:3]
        pide_texto = ", ".join(pide[:-1]) + " y " + pide[-1] if len(pide) > 1 else pide[0]
        ejemplo = datos.oferta()["ejemplo_encaje_con_faltas"].format(pide=pide_texto, usada=pide[0])
    return Resultado(
        e["encaje"] / 100,
        f"Encaje del {round(e['encaje'])} %: tu CV demuestra {len(e['demostrados'])} de los {len(e['requisitos'])} requisitos que reconozco "
        f"en la oferta, nombra {len(e['nombrados'])} y no tiene {len(e['faltan'])}.", evidencia, ejemplo=ejemplo)
