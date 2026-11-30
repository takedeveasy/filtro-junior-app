"""Portales que se leen sin navegador: Tecnoempleo (HTML), Manfred y Himalayas (API JSON pública).

Cada `leer_*` recibe el texto ya descargado y devuelve ofertas «en bruto» (diccionarios con las claves que entiende
`motor.normalizar`). Así se prueban con páginas guardadas, sin red. Basado en los adaptadores de offerscan.
"""

from __future__ import annotations

import html as htmllib
import json
import re
import socket
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote_plus, urlencode, urljoin

from ...red import USER_AGENT

TIMEOUT = 20
# El programa se presenta con su nombre: no se hace pasar por un navegador.
CABECERAS = {"User-Agent": USER_AGENT,
             "Accept-Language": "es-ES,es;q=0.9,en;q=0.6", "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"}
MARCAS_DE_BLOQUEO = ("captcha", "distil", "access denied", "unusual traffic", "are you a robot")

TECNOEMPLEO = "https://www.tecnoempleo.com"
MANFRED = "https://www.getmanfred.com"
HIMALAYAS = "https://himalayas.app"


class ErrorPortal(RuntimeError):
    """Un portal no responde o ha cambiado; el mensaje se enseña tal cual junto al nombre del portal."""


def descargar(url: str, limite: int = 5_000_000) -> str:
    req = urllib.request.Request(url, headers=CABECERAS)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            cuerpo = res.read(limite)
    except urllib.error.HTTPError as exc:
        raise ErrorPortal("ha limitado las peticiones; vuelve a probar en un rato" if exc.code in (403, 429) else f"respondió HTTP {exc.code}") from None
    except (socket.timeout, TimeoutError):
        raise ErrorPortal("tarda demasiado en responder") from None
    except (urllib.error.URLError, OSError):
        raise ErrorPortal("no hay conexión") from None
    texto = decodificar(cuerpo)
    if not texto.lstrip().startswith(("{", "[")) and any(m in texto[:6000].lower() for m in MARCAS_DE_BLOQUEO):
        raise ErrorPortal("pide comprobar que eres una persona; ábrelo en tu navegador")
    return texto


def decodificar(cuerpo: bytes) -> str:
    """Los portales mezclan codificaciones: primero UTF-8 y, si no, Windows-1252."""
    try:
        return cuerpo.decode("utf-8")
    except UnicodeDecodeError:
        return cuerpo.decode("cp1252", errors="replace")


def html_a_texto(fragmento: str) -> str:
    """HTML a texto con párrafos y listas (para la descripción de la oferta)."""
    t = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", fragmento or "")
    t = re.sub(r"(?i)<br\s*/?>", "\n", t)
    t = re.sub(r"(?i)</(p|div|h[1-6]|ul|ol)>", "\n\n", t)
    t = re.sub(r"(?i)<li[^>]*>", "\n- ", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = htmllib.unescape(t).replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n[ \t]+", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def _linea(fragmento: str) -> str:
    return re.sub(r"\s+", " ", html_a_texto(fragmento)).strip()


def oferta_ld(html: str) -> Dict[str, Any]:
    """Descripción, fecha, salario y contrato del bloque schema.org `JobPosting` de la página de una oferta."""
    nodo: Dict[str, Any] = {}
    for m in re.finditer(r"(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>", html):
        try:
            crudo = json.loads(m.group(1), strict=False)
        except ValueError:
            continue
        candidatos = [crudo, *(crudo.get("@graph") or [])] if isinstance(crudo, dict) else crudo if isinstance(crudo, list) else []
        nodo = next((c for c in candidatos if isinstance(c, dict) and c.get("@type") == "JobPosting"), {})
        if nodo:
            break
    salida: Dict[str, Any] = {}
    if nodo.get("description"):
        salida["descripcion"] = html_a_texto(htmllib.unescape(str(nodo["description"])))
    if nodo.get("datePosted"):
        salida["publicada"] = str(nodo["datePosted"])
    if nodo.get("employmentType"):
        tipo = nodo["employmentType"]
        salida["contrato"] = ", ".join(tipo) if isinstance(tipo, list) else str(tipo).replace("_", " ").title()
    sueldo = nodo.get("baseSalary") or {}
    valor = sueldo.get("value") if isinstance(sueldo, dict) else None
    if isinstance(valor, dict):
        bajo, alto = valor.get("minValue") or valor.get("value"), valor.get("maxValue")
        if bajo or alto:
            periodo = " al mes" if str(valor.get("unitText", "")).upper() == "MONTH" else " b/a"
            salida["salario_texto"] = (f"{bajo}€ - {alto}€" if bajo and alto else f"{bajo or alto}€") + periodo
    if nodo.get("jobLocationType") == "TELECOMMUTE":
        salida["modalidad_texto"] = "remoto"
    return salida


# ---------------------------------------------------------------------------
# Tecnoempleo: todos los filtros van en la dirección (`pr` provincias, `ex` experiencia, `en_remoto` modalidad)
def url_tecnoempleo(palabra: str, provincias: List[int], remoto: bool, max_anios: int) -> str:
    tope = {0: 2, 1: 3}.get(max_anios, 4)    # ex: 1 sin experiencia, 2 menos de un año, 3 un año, 4 dos años
    consulta = f"te={quote_plus(palabra)}&ex=," + ",".join(str(i) for i in range(1, tope + 1)) + ","
    if provincias:
        consulta += "&pr=," + ",".join(str(p) for p in provincias) + ","
    elif remoto:
        consulta += "&en_remoto=,1,"
    return f"{TECNOEMPLEO}/ofertas-trabajo/?{consulta}"


TARJETA = re.compile(r'<div class="p-3 border rounded mb-3 bg-white"')
FECHA = re.compile(r"\d{2}/\d{2}/\d{4}")


def leer_tecnoempleo(html: str, base: str = TECNOEMPLEO) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Las ofertas de una página de resultados y la dirección de la siguiente (o None)."""
    trozos = TARJETA.split(html)[1:]
    ofertas: List[Dict[str, Any]] = []
    for trozo in trozos:
        enlace = re.search(r'<h3[^>]*>\s*<a\s+href="([^"]+)"[^>]*?(?:title="([^"]*)")?[^>]*>(.*?)</a>', trozo, re.S)
        if not enlace:
            continue
        url = urljoin(base, htmllib.unescape(enlace.group(1)))
        titulo = htmllib.unescape(enlace.group(2) or "").strip() or _linea(enlace.group(3))
        empresa = re.search(r'class="[^"]*link-muted[^"]*"[^>]*>(.*?)</a>', trozo, re.S)
        columna = re.search(r'<div class="col-12 col-lg-3[^"]*"[^>]*>(.*?)</div>', trozo, re.S)
        partes = [p for p in (_linea(x) for x in re.split(r"(?i)<br\s*/?>", columna.group(1))) if p] if columna else []
        lugar = re.search(r"<b>(.*?)</b>", columna.group(1), re.S) if columna else None
        fecha = next((m.group(0) for p in partes for m in [FECHA.search(p)] if m), None)
        modo = next((p for p in partes if re.search(r"(?i)remot|h[ií]brid|presencial", p)), "")
        sueldo = next((p for p in partes if "€" in p), None)
        resumen = re.search(r'<span class="hidden-md-down[^"]*">(.*?)</span>\s*</div>', trozo, re.S)
        etiquetas = [_linea(x) for x in re.findall(r'<span class="badge [^"]*mx-1[^"]*">(.*?)</span>', trozo, re.S)]
        texto = re.sub(r'(?is)<span class="badge.*?</span>', "", resumen.group(1)) if resumen else ""
        ofertas.append({
            "portal": "tecnoempleo", "id": url.rstrip("/").rsplit("/", 1)[-1], "url": url, "titulo": titulo,
            "empresa": _linea(empresa.group(1)) if empresa else "", "ubicacion": _linea(lugar.group(1)) if lugar else "",
            "modalidad_texto": modo, "salario_texto": sueldo, "publicada": fecha, "etiquetas": [e for e in etiquetas if e],
            "descripcion": html_a_texto(texto),
        })
    siguiente = re.search(r"<a class='page-link' href='([^']+)'\s*>siguiente</a>", html)
    return ofertas, (urljoin(base, htmllib.unescape(siguiente.group(1))) if siguiente else None)


def detalle_tecnoempleo(html: str) -> Dict[str, Any]:
    salida = oferta_ld(html)
    bloque = re.search(r'<div itemprop="description"[^>]*>.*?<div class="fs--16[^"]*"[^>]*>(.*?)</div>\s*</div>', html, re.S)
    if bloque:
        salida["descripcion"] = html_a_texto(bloque.group(1))
    return salida


# ---------------------------------------------------------------------------
# Manfred: la API pública devuelve todas las ofertas activas (pocas, todas técnicas y con salario)
URL_MANFRED = f"{MANFRED}/api/v2/public/offers?lang=ES&onlyActive=true"


def _modo_manfred(porcentaje: Any) -> str:
    try:
        pct = int(porcentaje)
    except (TypeError, ValueError):
        return ""
    return "remoto" if pct >= 100 else "híbrido" if pct > 0 else "presencial"


def leer_manfred(texto: str) -> List[Dict[str, Any]]:
    try:
        crudo = json.loads(texto)
    except ValueError:
        raise ErrorPortal("ha cambiado el formato de su respuesta") from None
    ofertas: List[Dict[str, Any]] = []
    for o in crudo if isinstance(crudo, list) else []:
        if not isinstance(o, dict) or not o.get("id") or o.get("status", "ACTIVE") != "ACTIVE":
            continue
        bajo, alto = o.get("salaryFrom") or 0, o.get("salaryTo") or 0
        sueldo = None
        if (bajo or alto) and (o.get("currency") or "€") in ("€", "EUR"):
            sueldo = f"{bajo}€ - {alto}€ b/a" if bajo and alto else f"{bajo or alto}€ b/a"
        ofertas.append({
            "portal": "manfred", "id": str(o["id"]), "url": f"{MANFRED}/ofertas-empleo/{o['id']}/{o.get('slug', '')}",
            "titulo": o.get("position") or "", "empresa": (o.get("company") or {}).get("name", ""),
            "ubicacion": "; ".join(o.get("locations") or []), "modalidad_texto": _modo_manfred(o.get("remotePercentage")),
            "salario_texto": sueldo, "publicada": o.get("updatedAt"), "etiquetas": [], "descripcion": "",
        })
    return ofertas


# ---------------------------------------------------------------------------
# Himalayas: API pública de empleo remoto, ya filtrada por España y nivel inicial
def url_himalayas(palabra: str) -> str:
    return f"{HIMALAYAS}/jobs/api/search?{urlencode({'q': palabra, 'country': 'Spain', 'seniority': 'Entry-level'})}"


def _iso(segundos: Any) -> Optional[str]:
    try:
        return datetime.fromtimestamp(int(segundos), tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def leer_himalayas(texto: str) -> List[Dict[str, Any]]:
    try:
        crudo = json.loads(texto)
    except ValueError:
        raise ErrorPortal("ha cambiado el formato de su respuesta") from None
    ofertas: List[Dict[str, Any]] = []
    for o in (crudo.get("jobs") or []) if isinstance(crudo, dict) else []:
        # Sus términos piden abrir la oferta con `applicationLink`; el identificador sale del `guid`, que no cambia.
        guid = str(o.get("guid") or o.get("applicationLink") or "")
        url = str(o.get("applicationLink") or guid)
        if not url:
            continue
        bajo, alto = o.get("minSalary"), o.get("maxSalary")
        sueldo = (f"{bajo}€ - {alto}€ b/a" if bajo and alto else f"{bajo or alto}€ b/a") if (bajo or alto) and o.get("currency") == "EUR" else None
        paises = o.get("locationRestrictions") or []
        ofertas.append({
            "portal": "himalayas", "id": guid.split("?")[0].rstrip("/").rsplit("/", 1)[-1], "url": url, "titulo": o.get("title") or "",
            "empresa": o.get("companyName") or "", "ubicacion": "Remoto" + (f" ({', '.join(paises)})" if paises else ""),
            "modalidad_texto": "remoto", "salario_texto": sueldo, "publicada": _iso(o.get("pubDate")),
            "etiquetas": [], "experiencia_texto": ", ".join(o.get("seniority") or []),
            "descripcion": html_a_texto(o.get("description") or o.get("excerpt") or ""),
        })
    return ofertas
