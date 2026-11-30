"""Arma el prompt del análisis profundo con lo ya extraído y **quita antes** los datos personales (correo, teléfono, DNI/NIE, dirección,
fecha de nacimiento, nombre y usuario de LinkedIn), cambiándolos por marcas como `[CORREO]` o `[NOMBRE]`.

El programa no envía nada a ningún sitio: devuelve texto para que la persona lo copie donde quiera.
"""

from __future__ import annotations

import itertools
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Iterable, List, Pattern, Tuple, Union

from ...nucleo import datos
from ..cv.reglas import CORREO, SENSIBLE

TELEFONO = re.compile(r"(?<![\w/])(?:\+|00)?\s?(?:34[\s.-]{0,3})?[6789]\d{2}[\s.-]{0,3}\d{3}[\s.-]{0,3}\d{3}(?!\d)|(?<![\w/])\+\d{1,3}[\s.-]?\d{2,4}(?:[\s.-]?\d{2,4}){2,3}(?!\d)")
# Cualquier tramo de 9 a 15 cifras con espacios, puntos, guiones o paréntesis (612 34 56 78, 91 123 45 67, 415-555-2671, +1 (415) 555-2671).
TELEFONO_GENERAL = re.compile(r"(?<![\w/.-])\+?\(?\d{1,4}\)?(?:[ .-]?\(?\d{2,4}\)?){2,5}(?!\w)")
PARTICULAS = frozenset({"del", "los", "las", "van", "von", "der", "den", "dos", "das"})
ANIO_SUELTO = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
DNI = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}[ -]?[A-Za-z]\b|\b[XYZxyz][ -]?\d{7}[ -]?[A-Za-z]\b")
NACIMIENTO = re.compile(r"(?:fecha\s+de\s+nac(?:imiento)?\.?|fecha\s+nac\.?|nacid[oa](?:\s+en\s+[^\n,.]{2,30})?\s+el|nac[íi]\s+el|date\s+of\s+birth|birth\s*(?:day|date)|\bdob\b|born\s+(?:on\s+)?(?=\d))\s*:?\s*[^\n·|]*", re.I)
# «Nacida en 1979», «Born in 1990», «Año de nacimiento: 1979»: solo el año, sin comerse el resto de la frase (K98).
NACIMIENTO_ANIO = re.compile(r"\b(?:nacid[oa]\s+en\s+(?:el\s+)?(?:a[ñn]o\s+)?|born\s+in\s+|a[ñn]o\s+de\s+nacimiento\s*:?\s*)(?:19|20)\d{2}\b", re.I)
# La edad, pero no los años de experiencia: «15 años de experiencia», «20 años en banca» o «10 años programando» se quedan (K98).
EDAD = re.compile(r"\bedad\s*:\s*\d+(?:\s+años)?|\b\d{2}\s+años\s+de\s+edad\b"
                  r"|\btengo\s+\d{2}\s+años\b(?!\s+(?:de\s+(?:experiencia|carrera|trayectoria|profesi)|en\b|como\b|trabajando|programando|desarrollando|dedicad))"
                  r"|\b(?:i\s+am|i'm)\s+\d{2}\s+years?\s+old\b|\b\d{2}[\s-]years?[\s-]old\b", re.I)
SEGURIDAD_SOCIAL = re.compile(r"(?:(?:(?:\bn[ºo°.]*\s*)?(?:de\s+)?(?:la\s+)?seguridad\s+social|\bn\.?\s?s\.?\s?s\b\.?|social\s+security(?:\s+n(?:umber|o\.?))?|afiliaci[óo]n)\s*[:#]?\s*)?(?<!\d)\d{2}[\s/.-]?\d{8,10}[\s/.-]?\d{2}(?!\d)", re.I)
PASAPORTE = re.compile(r"\b(?:pasaporte|passport)(?:\s*(?:n[ºo°.]+|n[úu]m(?:ero|\.)?|number))?\s*[:#]?\s*(?=[A-Z0-9]*\d)[A-Z0-9]{6,9}\b", re.I)
CODIGO_POSTAL = re.compile(r"\b(?:c\.?\s?p\.?|c[óo]digo\s+postal|zip(?:\s+code)?|postal\s+code)\s*[:#]?\s*\d{5}\b", re.I)
PERFIL_LINKEDIN = re.compile(r"(linkedin\.com/in/)[\w%.-]+", re.I)
# Usuario de GitHub, GitLab, X/Twitter, Instagram… (`github.com/usuario/repo` deja `github.com/[USUARIO]/repo`) y `usuario.github.io`.
PERFIL_RED = re.compile(r"\b((?:github|gitlab|bitbucket|twitter|instagram|behance|dribbble|medium)\.com/@?|x\.com/|codepen\.io/|dev\.to/)[\w%.-]+|\b[\w-]+(?=\.(?:github|gitlab|itch)\.io\b)", re.I)
DIRECCION_EXTRA = re.compile(
    r"\b(?:c/|calle|carrer|r[úu]a|paseo|pº|avda\.?|avenida|plaza|pza\.?|camino|ronda|traves[íi]a|carretera|gran\s+v[íi]a)\s+(?:[^\n,\d]{1,40}?,?\s*)?(?:n[ºo°]\.?\s*)?(?:\d{1,4}|s/n)\b(?:\s*,?\s*\d{0,2}\s*[º°ª]\s*[A-Za-z]?)?", re.I)
# Claves y contraseñas que un README o un .env pueden arrastrar.
SECRETO_FORMA = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|xox[abp]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,})")
SECRETO_ASIGNADO = re.compile(r"""((?:password|passwd|pwd|secret|token|api[_-]?key|apikey|clave|contraseña)[\w-]*["']?\s*[:=]\s*)(?!\[SECRETO\])[^\s,;]+""", re.I)
CREDENCIAL_URL = re.compile(r"(?<=://)[^\s/:@]+:[^\s/@]+(?=@)")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,4})?\b")
DIRECCION = next(rx for etiqueta, rx in SENSIBLE if etiqueta.startswith("dirección"))


@dataclass
class Prompt:
    texto: str
    quitados: List[str] = field(default_factory=list)       # qué se ha sustituido, para decírselo a la persona
    recortado: bool = False                                  # el material no cabía y se ha acortado
    nombre_detectado: bool = True                            # sin nombre no se puede quitar de las frases libres del material


def anonimizar(texto: str, nombre: Union[str, Iterable[str]] = "") -> Tuple[str, List[str]]:
    """Texto sin datos personales y la lista de lo que se ha quitado (`correo`, `teléfono`…)."""
    cfg = datos.analisis_profundo()
    marcas = {**cfg["marcas"], **cfg["marcas_extra"]}
    quitados: List[str] = []

    def cambiar(rx: Pattern[str], marca: str, etiqueta: str, texto: str) -> str:
        nuevo, n = rx.subn(marca, texto)
        if n:
            quitados.append(etiqueta)
        return nuevo

    texto = cambiar(CORREO, marcas["correo"], "correo", texto)
    texto = cambiar(NACIMIENTO, marcas["nacimiento"], "fecha de nacimiento", texto)
    texto = cambiar(NACIMIENTO_ANIO, marcas["nacimiento"], "fecha de nacimiento", texto)
    texto = cambiar(EDAD, marcas["nacimiento"], "edad", texto)
    texto = cambiar(SEGURIDAD_SOCIAL, marcas["seguridad_social"], "nº de la Seguridad Social", texto)
    texto = cambiar(PASAPORTE, marcas["pasaporte"], "pasaporte", texto)
    texto = cambiar(DNI, marcas["dni"], "DNI o NIE", texto)
    texto = cambiar(DIRECCION_EXTRA, marcas["direccion"], "dirección", texto)
    texto = cambiar(DIRECCION, marcas["direccion"], "dirección", texto)
    texto = cambiar(CODIGO_POSTAL, marcas["codigo_postal"], "código postal", texto)
    texto = cambiar(IBAN, marcas["iban"], "IBAN", texto)
    nuevo = TELEFONO_GENERAL.sub(lambda m: marcas["telefono"] if _parece_telefono(m.group(0)) else m.group(0), texto)
    if nuevo != texto:
        quitados.append("teléfono")
        texto = nuevo
    texto = cambiar(TELEFONO, marcas["telefono"], "teléfono", texto)
    nuevo, n = PERFIL_LINKEDIN.subn(r"\1[USUARIO]", texto)
    if n:
        quitados.append("usuario de LinkedIn")
        texto = nuevo
    nuevo, n = PERFIL_RED.subn(lambda m: (m.group(1) + "[USUARIO]") if m.group(1) else "[USUARIO]", texto)
    if n:
        quitados.append("usuario de GitHub u otra red")
        texto = nuevo
    for rx, repl in ((SECRETO_FORMA, marcas["secreto"]), (SECRETO_ASIGNADO, r"\1" + marcas["secreto"]), (CREDENCIAL_URL, marcas["secreto"])):
        nuevo, n = rx.subn(repl, texto)
        if n:
            quitados.append("clave o contraseña")
            texto = nuevo
    # Sin tildes ni mayúsculas y también pegado o con guiones («luciaramos», «lucia-ramos»): así no se escapa en una URL.
    # Con varios nombres (el de la candidatura y el que trae el CV, que pueden diferir en un apellido) se quitan los tramos de todos, los más largos primero.
    nombres = [nombre] if isinstance(nombre, str) else list(nombre)
    tramos_de_nombre: List[Tuple[int, str]] = []
    for uno in nombres:
        # Los apellidos compuestos («Fernández-Ruiz») se parten también por el guion, y las partículas («de», «del») no cuentan como nombre
        # suelto. Se quitan todas las combinaciones de las partes en su orden («María Fernández» aunque el nombre sea «María del Carmen
        # Fernández-Ruiz»), así que no queda ni un trozo ni en la prosa ni pegado en una web personal.
        partes = [_plano(p) for p in re.split(r"[\s,\-]+", uno.strip()) if len(p) >= 3]
        utiles = [p for p in partes if p not in PARTICULAS]
        for i in range(len(partes)):
            for j in range(i + 1, len(partes) + 1):
                tramo = partes[i:j]
                if len(tramo) > 1 or tramo[0] in utiles:
                    tramos_de_nombre.append((j - i, r"[\s._-]*".join(re.escape(p) for p in tramo)))
        if len(utiles) > 1:
            for tam in range(2, min(len(utiles), 5) + 1):
                for combo in itertools.combinations(utiles[:6], tam):
                    tramos_de_nombre.append((tam, r"[\s._-]*".join(re.escape(p) for p in combo)))
    if tramos_de_nombre:
        patrones = [patron for _, patron in sorted(set(tramos_de_nombre), key=lambda t: (-t[0], t[1]))]
        for patron in patrones:
            plano = _plano(texto)
            huecos = [m.span() for m in re.finditer(r"(?<![a-z0-9])" + patron + r"(?![a-z0-9])|(?<=[/._-])" + patron + r"(?=[/._-]|$)", plano)]
            if huecos:
                quitados.append("nombre")
                for a, b in reversed(huecos):
                    texto = texto[:a] + marcas["nombre"] + texto[b:]
    return texto, list(dict.fromkeys(quitados))


def _parece_telefono(trozo: str) -> bool:
    """De 9 a 15 cifras y sin un año suelto (19xx/20xx) en medio, salvo que empiece por «+» o «00» (así «2020-2022 4 años» no es un teléfono)."""
    cifras = len(re.sub(r"\D", "", trozo))
    if not 9 <= cifras <= 15:
        return False
    return trozo.lstrip().startswith(("+", "00")) or not ANIO_SUELTO.search(trozo)


def _plano(texto: str) -> str:
    """Minúsculas y sin tildes, con la misma longitud que el original (para usar sus posiciones sobre el texto real)."""
    return "".join((unicodedata.normalize("NFD", c)[0] if len(c) == 1 else c).lower() if c.isalpha() else c for c in texto)


def construir(tipo: str, material: str, nombre: Union[str, Iterable[str]] = "") -> Prompt:
    """Prompt completo para `tipo` (cv, linkedin o repo) con el `material` ya anonimizado y acortado al límite de `datos/analisis_profundo.json`."""
    cfg = datos.analisis_profundo()
    if tipo not in cfg["tipos"]:
        raise ValueError(f"Tipo desconocido: {tipo}. Elige entre {', '.join(cfg['tipos'])}.")
    ficha = cfg["tipos"][tipo]
    limites = cfg["limites"]
    limpio, quitados = anonimizar(material, nombre)
    instrucciones = (cfg["instrucciones"].replace("{tipo}", tipo).replace("{max_fuertes}", str(limites["puntos_fuertes"]["max"]))
                     .replace("{max_mejoras}", str(limites["mejoras"]["max"])).replace("{max_reescrituras}", str(limites["reescrituras"]["max"])))
    rubrica = "\n".join(f"- {r}" for r in ficha["rubrica"])
    cabeza = f"{instrucciones}\n\nQué mirar:\n{rubrica}\n\n=== {ficha['material']} ===\n"
    sitio = cfg["max_prompt"] - len(cabeza) - len("\n=== fin ===\n")
    recortado = len(limpio) > sitio
    if recortado:
        limpio = limpio[: max(0, sitio - 40)].rstrip() + "\n[…material recortado por longitud]"
    return Prompt(cabeza + limpio.strip() + "\n=== fin ===\n", quitados, recortado)


# ---------------------------------------------------------------------------
# Material de cada tipo: lo que ya extrae el programa
def material_cv(lineas: Iterable[Any]) -> str:
    """El texto del CV tal como lo lee un ATS (`extra["texto_ats"]` guarda las líneas con su sección)."""
    return "\n".join(x["texto"] if isinstance(x, dict) else str(x) for x in lineas)


NOMBRE_PROPIO = re.compile(r"[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ'’-]+(?:-[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ'’]+)*(?:\s+(?:de\s+(?:la\s+|los\s+)?|del\s+)?[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ'’-]+(?:-[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ'’]+)*){1,3}")


TITULO_CV = re.compile(r"curr[ií]culum|\bresume\b|\bcv\b|hoja de vida|datos personales|perfil|profile|contacto|contact", re.I)
LINEAS_BUSCADAS = 6


def nombre_probable(lineas: Iterable[str]) -> str:
    """El nombre de la persona si una de las primeras líneas del CV lo parece («Lucía Ramos García», o «Ramos García, Lucía»): 2-4 palabras con
    mayúscula, sin cifras y sin rol ni tecnología («Desarrollador Backend» no es un nombre). Se saltan títulos como «Curriculum Vitae».
    Vacío si no hay ninguna."""
    roles = datos.lexico()["roles"]
    for linea in [ln.strip() for ln in lineas if ln.strip()][:LINEAS_BUSCADAS]:
        if TITULO_CV.search(linea):
            continue
        candidata = linea
        if candidata.count(",") == 1:                      # «Ramos García, Lucía» → «Lucía Ramos García»
            apellidos, pila = (x.strip() for x in candidata.split(","))
            candidata = f"{pila} {apellidos}"
        if not NOMBRE_PROPIO.fullmatch(candidata) or datos.encontrar_tecnologias(candidata):
            continue
        if any(re.search(r, candidata, re.I) for r in roles):
            continue
        return candidata
    return ""


def material_linkedin(export: Any) -> str:
    """Perfil, puestos, proyectos y aptitudes del export, sin las columnas de nombre, correo o teléfono."""
    ocultas = set(datos.analisis_profundo()["columnas_ocultas_linkedin"])
    trozos: List[str] = []
    for archivo in ("Profile.csv", "Positions.csv", "Projects.csv", "Skills.csv", "Education.csv", "Certifications.csv"):
        for fila in export.filas(archivo):
            campos = [f"{k}: {v}" for k, v in fila.items() if v and k.lower() not in ocultas]
            if campos:
                trozos.append(f"[{archivo.replace('.csv', '')}] " + " · ".join(campos))
    return "\n".join(trozos)


def material_repo(nombre: str, readme: str, hechos: Iterable[str]) -> str:
    """README del proyecto y los hechos del análisis estático ya calculado (funciones largas, tests flojos, duplicados…)."""
    lista = "\n".join(f"- {h}" for h in hechos)
    return f"Proyecto: {nombre}\n\nHechos medidos en el código:\n{lista or '- (sin datos)'}\n\nREADME:\n{readme.strip() or '(sin datos)'}"


def hechos_de_repo(informe: Any) -> List[str]:
    """Frases de «Lo que vería un tech lead» de un informe de repo (las mismas que ve la persona)."""
    from ...informes.bloques import _tech_lead
    return [i for b in _tech_lead(informe, None) if b.tipo == "lista" for i in b.items]
