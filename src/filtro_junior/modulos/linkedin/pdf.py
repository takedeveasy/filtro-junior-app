"""El PDF de tu perfil de LinkedIn («Más → Guardar en PDF»): llega al momento, mientras esperas el export oficial.

Se convierte en los mismos CSV del export (Profile, Positions, Education, Certifications y Languages) para que la revisión sea la
misma. No trae tus aptitudes (solo las tres principales) ni tus proyectos: esas comprobaciones no cuentan hasta que subas el export.
"""

from __future__ import annotations

import csv
import io
import re
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .lectura import ErrorLinkedIn

ORIGEN = "origen.txt"   # en `linkedin/`: «pdf» si los CSV salen del PDF del perfil
SECCIONES = {
    "contacto": r"contactar|contacto|contact|informaci[oó]n de contacto",
    "aptitudes": r"aptitudes principales|top skills|aptitudes",
    "idiomas": r"languages|idiomas",
    "certificaciones": r"certifications|certificaciones|licencias y certificaciones",
    "otros": r"honors-awards|reconocimientos y premios|premios|publications|publicaciones|patents|patentes|volunteer experience|voluntariado",
    "extracto": r"extracto|summary|acerca de|about",
    "experiencia": r"experiencia|experience",
    "educacion": r"educaci[oó]n|education|formaci[oó]n",
}
PRINCIPALES = ("extracto", "experiencia", "educacion")
MESES = (r"enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|"
         r"january|february|march|april|may|june|july|august|september|october|november|december|"
         r"ene\.?|feb\.?|mar\.?|abr\.?|jun\.?|jul\.?|ago\.?|sept?\.?|oct\.?|nov\.?|dic\.?|jan\.?|apr\.?|aug\.?|dec\.?")
FECHA = rf"(?:(?:{MESES})\s+(?:de\s+)?)?(?:19|20)\d{{2}}"
PERIODO = re.compile(rf"^({FECHA})\s*[-–]\s*(presente|present|actualidad|actual|hoy|{FECHA})(?:\s*\(.*\))?$", re.I)
DURACION = re.compile(r"^\d+\s+(?:años?|years?|meses|mes|months?)(?:\s+\d+\s+(?:meses|mes|months?))?$", re.I)
PIE = re.compile(r"^(?:p[aá]gina|page)\s+\d+\s+(?:de|of)\s+\d+$", re.I)
WEB = re.compile(r"(https?://\S+|www\.\S+|\b[\w-]+\.(?:com|es|dev|io|app|net|org)\S*)\s*(?:\((\w[\w ]*)\))?", re.I)
EDUCACION_FECHAS = re.compile(r"·?\s*\(?((?:19|20)\d{2}|[A-Za-zé]+\.? (?:de )?(?:19|20)\d{2})\s*[-–]\s*((?:19|20)\d{2}|[A-Za-zé]+\.? (?:de )?(?:19|20)\d{2})\)?\s*$")
NOMBRE = re.compile(r"^[A-ZÁÉÍÓÚÑÜ][\wÁÉÍÓÚÑÜáéíóúñü'.-]+(?:\s+[A-ZÁÉÍÓÚÑÜa-z][\wÁÉÍÓÚÑÜáéíóúñü'.-]+){1,4}$")


def _seccion(linea: str) -> Optional[str]:
    limpia = linea.strip().lower()
    return next((nombre for nombre, rx in SECCIONES.items() if re.fullmatch(rx, limpia)), None)


def _lineas(texto: str) -> List[str]:
    return [ln.strip() for ln in texto.replace("\r", "").split("\n") if ln.strip() and not PIE.match(ln.strip())]


def _bloques(lineas: List[str]) -> Tuple[Dict[str, List[str]], List[str]]:
    """Las líneas de cada sección y las que quedan antes de la primera sección principal (nombre, titular y ubicación)."""
    bloques: Dict[str, List[str]] = {}
    cabecera: List[str] = []
    actual: Optional[str] = None
    for ln in lineas:
        nombre = _seccion(ln)
        if nombre:
            actual = nombre
            bloques.setdefault(nombre, [])
            continue
        if actual in PRINCIPALES or actual is None:
            (bloques[actual] if actual else cabecera).append(ln)
        else:
            bloques[actual].append(ln)
    return bloques, cabecera


def _cabecera(bloques: Dict[str, List[str]], cabecera: List[str]) -> Tuple[str, str, str]:
    """(nombre, titular, ubicación): las líneas justo antes de «Extracto» o «Experiencia».

    La columna lateral (contacto, aptitudes, idiomas) sale antes en el texto, así que se busca hacia atrás desde la sección principal.
    """
    # Lo que va justo antes de la primera sección principal está al final de la última sección lateral (o de la cabecera)
    laterales = [n for n in bloques if n not in PRINCIPALES]
    candidatas = cabecera + (bloques[laterales[-1]] if laterales else [])
    if not candidatas:
        return "", "", ""
    ubicacion = candidatas[-1] if re.search(r",|españa|spain|comunidad|provincia|área|area|region", candidatas[-1], re.I) else ""
    resto = candidatas[:-1] if ubicacion else candidatas
    indice = next((i for i in range(len(resto) - 1, -1, -1) if NOMBRE.match(resto[i]) and i < len(resto) - 1), None)
    if indice is None:
        return "", " ".join(resto[-1:]), ubicacion
    if laterales and resto is not cabecera:
        bloques[laterales[-1]][:] = [x for x in bloques[laterales[-1]] if x not in resto[indice:] and x != ubicacion]
    return resto[indice], " ".join(resto[indice + 1:]), ubicacion


def _experiencia(lineas: List[str]) -> List[Dict[str, str]]:
    puestos: List[Dict[str, str]] = []
    indices = [i for i, ln in enumerate(lineas) if PERIODO.match(ln)]

    def linea_empresa(i: int) -> int:
        # Con varios puestos en la misma empresa, LinkedIn pone la empresa y debajo el tiempo total («2 años 3 meses»).
        j = i - 2
        return j - 1 if j >= 1 and DURACION.match(lineas[j]) else j

    for n, i in enumerate(indices):
        fin = linea_empresa(indices[n + 1]) if n + 1 < len(indices) else len(lineas)
        m = PERIODO.match(lineas[i])
        j = linea_empresa(i)
        cuerpo = lineas[i + 1: max(i + 1, fin)]
        lugar = cuerpo[0] if cuerpo and re.search(r",|españa|spain|remoto|remote", cuerpo[0], re.I) and len(cuerpo[0]) < 80 else ""
        actual = m.group(2).lower() in ("presente", "present", "actualidad", "actual", "hoy")
        puestos.append({"company name": lineas[j] if j >= 0 else "", "title": lineas[i - 1] if i >= 1 else "",
                        "description": " ".join(cuerpo[1:] if lugar else cuerpo), "location": lugar, "started on": m.group(1),
                        "finished on": "" if actual else m.group(2)})
    return puestos


def _educacion(lineas: List[str]) -> List[Dict[str, str]]:
    salida: List[Dict[str, str]] = []
    i = 0
    while i < len(lineas):
        centro = lineas[i]
        siguiente = lineas[i + 1] if i + 1 < len(lineas) else ""
        m = EDUCACION_FECHAS.search(siguiente)
        if siguiente and (m or "·" in siguiente):
            titulo = EDUCACION_FECHAS.sub("", siguiente).strip(" ·,")
            salida.append({"school name": centro, "degree name": titulo, "start date": m.group(1) if m else "", "end date": m.group(2) if m else "",
                           "notes": "", "activities": ""})
            i += 2
        else:
            i += 1
    return salida


def _contacto(lineas: List[str]) -> List[str]:
    webs = []
    for ln in lineas:
        if "@" in ln:
            continue
        for m in WEB.finditer(ln):
            url = m.group(1).rstrip(").,")
            if "@" in url or "linkedin.com" in url.lower():
                continue
            url = url if url.lower().startswith("http") else "https://" + url
            webs.append(f"{(m.group(2) or 'Personal').upper()}:{url}")
    return webs


def leer_texto(texto: str) -> Dict[str, List[Dict[str, str]]]:
    """Las tablas del export («Profile.csv» -> filas) sacadas del texto del PDF del perfil."""
    bloques, cabecera = _bloques(_lineas(texto))
    if not any(s in bloques for s in PRINCIPALES):
        raise ErrorLinkedIn("No reconozco este PDF como el de un perfil de LinkedIn. En tu perfil pulsa «Más» → «Guardar en PDF» y sube ese archivo.")
    nombre, titular, ubicacion = _cabecera(bloques, cabecera)
    partes = nombre.split(" ", 1)
    tablas: Dict[str, List[Dict[str, str]]] = {"Profile.csv": [{
        "first name": partes[0] if partes else "", "last name": partes[1] if len(partes) > 1 else "", "headline": titular,
        "summary": " ".join(bloques.get("extracto", [])), "industry": "", "geo location": ubicacion,
        "websites": "[" + ",".join(_contacto(bloques.get("contacto", []))) + "]" if _contacto(bloques.get("contacto", [])) else "", "address": "", "zip code": ""}]}
    tablas["Positions.csv"] = _experiencia(bloques.get("experiencia", []))
    tablas["Education.csv"] = _educacion(bloques.get("educacion", []))
    if "certificaciones" in bloques:
        tablas["Certifications.csv"] = [{"name": x, "url": "", "authority": "", "started on": "", "finished on": "", "license number": ""}
                                        for x in bloques["certificaciones"]]
    if "idiomas" in bloques:
        tablas["Languages.csv"] = [{"name": re.sub(r"\s*\(.*\)$", "", x), "proficiency": (re.search(r"\((.*)\)$", x) or [None, ""])[1]}
                                   for x in bloques["idiomas"]]
    return tablas


def _con_pdftotext(contenido: bytes) -> str:
    """El texto del PDF con pdftotext si está instalado ('' si no lo está o no consigue leerlo)."""
    if not shutil.which("pdftotext"):
        return ""
    try:
        return subprocess.run(["pdftotext", "-enc", "UTF-8", "-", "-"], input=contenido, capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return ""


def texto_del_pdf(contenido: bytes) -> str:
    texto = _con_pdftotext(contenido)
    if texto.strip():
        return texto
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ErrorLinkedIn("Este equipo no puede leer PDF. Sube el zip del export de LinkedIn (Configuración → Privacidad de los datos → Obtener una copia de tus datos).") from None
    try:
        lector = PdfReader(io.BytesIO(contenido))
        return "\n".join((p.extract_text() or "") for p in lector.pages)
    except Exception:  # pypdf lanza muchos tipos distintos con PDF dañados
        raise ErrorLinkedIn("No puedo abrir este PDF. Vuelve a descargarlo desde tu perfil de LinkedIn («Más» → «Guardar en PDF»).") from None


def guardar_pdf(contenido: bytes, destino: Path) -> List[str]:
    """Escribe en `destino/` los CSV sacados del PDF y la marca de origen. Devuelve los archivos escritos."""
    if not contenido.startswith(b"%PDF"):
        raise ErrorLinkedIn("El archivo no es un PDF. En tu perfil de LinkedIn pulsa «Más» → «Guardar en PDF» y sube ese archivo.")
    tablas = leer_texto(texto_del_pdf(contenido))
    destino.mkdir(parents=True, exist_ok=True)
    for viejo in destino.glob("*.csv"):
        viejo.unlink()
    escritos: List[str] = []
    for archivo, filas in tablas.items():
        if not filas and archivo != "Profile.csv":
            continue
        salida = io.StringIO()
        columnas = list(filas[0]) if filas else []
        w = csv.DictWriter(salida, fieldnames=[c.title() for c in columnas])
        w.writeheader()
        for f in filas:
            w.writerow({c.title(): v for c, v in f.items()})
        (destino / archivo).write_text(salida.getvalue(), encoding="utf-8")
        escritos.append(archivo)
    (destino / ORIGEN).write_text("pdf\n", encoding="utf-8")
    return escritos


def es_del_pdf(carpeta: Path) -> bool:
    try:
        return (carpeta / ORIGEN).read_text(encoding="utf-8").strip() == "pdf"
    except OSError:
        return False
