"""Motor del buscador: normaliza las ofertas, descarta las que no son junior, las puntúa y las cruza con tu stack y tu ciudad.

Es el motor heurístico de offerscan adaptado (sin Laya ni ninguna IA): mismas reglas de descarte, mismos pesos de la nota
de la oferta y un encaje con tu candidatura. Todo determinista: la misma oferta da siempre la misma nota.
"""

from __future__ import annotations

import html
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from ...nucleo import datos
from ...nucleo.textos import años_de_la_empresa
from ..oferta.descarte import motivo as motivo_no_programacion
from ..oferta.requisitos import clasificar

MIN_ANUAL, MAX_ANUAL = 6_000, 400_000
_NUM = r"\d{1,3}(?:[.\s]\d{3})+|\d+(?:[.,]\d+)?"
_CANTIDAD = re.compile(rf"(?P<n>{_NUM})\s*(?P<k>[kK](?![a-zA-Z]))?\s*(?P<eur>€|&euro;|eur\b|euros\b)?")
_PALABRAS_NUMERO = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6}
_ANIOS = re.compile(r"(?P<n>\d{1,2}|un|una|uno|dos|tres|cuatro|cinco|seis)\s*(?P<mas>\+)?\s*(?:a[nñ]os?|years?|yrs?)", re.I)
_RANGO = re.compile(r"(?P<a>\d{1,2})\s*(?:-|a|y|to)\s*(?P<b>\d{1,2})\s*(?:\+\s*)?(?:a[nñ]os?|years?)", re.I)
_SIN_EXPERIENCIA = re.compile(r"sin\s+experiencia|no\s+(?:se\s+)?requiere\s+experiencia|no\s+experience|experiencia\s+no\s+(?:requerida|necesaria)|"
                              r"no\s+previous\s+experience", re.I)
_RELATIVA = re.compile(r"(?:hace\s+)?(?P<n>\d+|un|una)\s*(?P<u>minutos?|horas?|d[ií]as?|days?|semanas?|weeks?|meses|mes|months?)\b", re.I)
_GENERO = re.compile(r"\((?:[mhf]\s*/\s*[mhfd]|[mhf]\s*/\s*[mhf]\s*/\s*[dx])\)|\b[mhf]/[mhfd]\b", re.I)
_LEGAL = re.compile(r"\b(s\.?l\.?u?|s\.?a\.?u?|s\.?l\.?l|ltd|inc|gmbh|sociedad limitada)\b\.?", re.I)


def cfg() -> Dict[str, Any]:
    return datos.cargar("buscador")


def sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def plano(texto: str) -> str:
    return sin_acentos(texto or "").lower()


def clave(texto: str) -> str:
    """Nombre de empresa o título comparable: sin acentos, sin (m/f), sin «S.L.» y sin signos."""
    t = _LEGAL.sub(" ", _GENERO.sub(" ", plano(texto)))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#]+", " ", t)).strip()


# ---------------------------------------------------------------------------
# Lectura de los campos
def salario(texto: Optional[str], pagas: int = 14) -> Tuple[Optional[int], Optional[int]]:
    """(mínimo, máximo) anual en euros. Las cifras mensuales se multiplican por las pagas; las horas no cuentan."""
    if not texto:
        return None, None
    t = texto.lower()
    if re.search(r"/\s*h\b|por hora|/hora|hourly|/hour", t):
        return None, None
    mensual = bool(re.search(r"/\s*mes|al mes|mensual|/month|per month|b/m|bruto/mes", t))
    valores: List[float] = []
    for m in _CANTIDAD.finditer(texto):
        bruto = m.group("n").strip()
        numero = float(re.sub(r"[.\s]", "", bruto)) if re.fullmatch(r"\d{1,3}(?:[.\s]\d{3})+", bruto) else float(bruto.replace(",", "."))
        numero *= 1000 if m.group("k") else 1
        if m.group("k") or m.group("eur") or numero >= 1000:
            valores.append(numero * (pagas if mensual else 1))
    valores = [v for v in valores if MIN_ANUAL <= v <= MAX_ANUAL]
    return (int(min(valores)), int(max(valores))) if valores else (None, None)


def anios_de_experiencia(texto: Optional[str]) -> Optional[int]:
    """Años de experiencia mínimos que pide. Solo cuentan las cifras cerca de la palabra «experiencia»."""
    if not texto:
        return None
    vistos: List[int] = []
    for m in _ANIOS.finditer(texto):
        ventana = texto[max(0, m.start() - 45): m.end() + 45].lower()
        if "experien" not in ventana and "exp." not in ventana:
            continue
        if años_de_la_empresa(texto, m.start()):
            continue          # «somos una empresa con 20 años de experiencia»: es la empresa, no lo que te piden
        antes = texto[max(0, m.start() - 12): m.start()].lower()
        if re.search(r"menos de\s*$|less than\s*$|hasta\s*$|up to\s*$", antes):
            vistos.append(0)
            continue
        crudo = m.group("n").lower()
        n = int(crudo) if crudo.isdigit() else _PALABRAS_NUMERO[crudo]
        rango = _RANGO.search(texto, max(0, m.start() - 8))
        if rango and rango.end() == m.end():
            n = min(int(rango.group("a")), int(rango.group("b")))
        vistos.append(n)
    if vistos:
        return max(vistos)
    return 0 if _SIN_EXPERIENCIA.search(texto) else None


def modalidad(*textos: Optional[str]) -> str:
    t = plano(" ".join(x for x in textos if x))
    if re.search(r"hibrid|hybrid|semipresencial|remoto parcial", t):
        return "hibrido"
    if re.search(r"remot|teletrabaj|work from home|\bwfh\b|\bremote\b|100% a distancia", t):
        return "remoto"
    if re.search(r"presencial|on-?site|in-?office|en oficina", t):
        return "presencial"
    return "desconocida"


def fecha(texto: Optional[str], ahora: datetime) -> Optional[datetime]:
    """ISO, dd/mm/aaaa o relativas («hace 3 días»)."""
    if not texto:
        return None
    t = str(texto).strip().lower()
    if t in ("hoy", "today", "ahora"):
        return ahora
    if t in ("ayer", "yesterday"):
        return ahora - timedelta(days=1)
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", t)
    if m:
        try:
            return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)), tzinfo=timezone.utc)
        except ValueError:
            return None
    m = re.match(r"\d{4}-\d{2}-\d{2}(?:[t ][\d:.]+)?(?:z|[+-]\d{2}:?\d{2})?", t)
    if m:
        iso = m.group(0).upper().replace("Z", "+00:00").replace(" ", "T")
        iso = re.sub(r"\.(\d{1,6})\d*", lambda x: "." + x.group(1).ljust(6, "0"), iso)
        try:
            dt = datetime.fromisoformat(iso)
        except ValueError:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    m = _RELATIVA.search(t)
    if m:
        n = 1 if m.group("n") in ("un", "una") else int(m.group("n"))
        u = m.group("u")
        dias = n / 1440 if u.startswith("min") else n / 24 if u.startswith("h") else n * 7 if u.startswith(("sem", "w")) else \
            n * 30 if u.startswith(("mes", "month")) else n
        return ahora - timedelta(days=dias)
    return None


def provincias_de(ciudades: List[str]) -> Tuple[List[str], bool, List[str]]:
    """(provincias conocidas, quiere remoto, lugares que no reconozco)."""
    c = cfg()
    por_clave = {plano(p): p for p in c["provincias"]}
    alias = {k: v for k, v in c["alias_provincias"].items()}
    provincias: List[str] = []
    remoto = False
    otras: List[str] = []
    for ciudad in ciudades:
        k = plano(ciudad).strip()
        if not k:
            continue
        if k in c["remoto"]:
            remoto = True
            continue
        p = por_clave.get(k) or alias.get(k)
        if p and p not in provincias:
            provincias.append(p)
        elif not p:
            otras.append(ciudad.strip())
    return provincias, remoto, otras


def en_tu_zona(ubicacion: str, modo: str, ciudades: List[str]) -> Optional[bool]:
    """¿La oferta está donde buscas? None si no has dicho dónde buscas."""
    provincias, remoto, otras = provincias_de(ciudades)
    if not provincias and not remoto and not otras:
        return None
    if remoto and modo == "remoto":
        return True
    lugar = plano(ubicacion)
    buscadas = [plano(p) for p in provincias] + [plano(o) for o in otras]
    buscadas += [a for a, p in cfg()["alias_provincias"].items() if p in provincias]
    return any(b and b in lugar for b in buscadas)


# ---------------------------------------------------------------------------
# Normalizar, descartar y puntuar
def normalizar(bruta: Dict[str, Any], ahora: datetime) -> Dict[str, Any]:
    c = cfg()
    descripcion = html.unescape(str(bruta.get("descripcion") or "")).replace("\xa0", " ").strip()
    if bruta.get("experiencia_texto"):
        descripcion = f"{descripcion}\nExperiencia: {bruta['experiencia_texto']}".strip()
    titulo = re.sub(r"\s+", " ", html.unescape(str(bruta.get("titulo") or ""))).strip()
    texto_sueldo = bruta.get("salario_texto") or _sueldo_en(descripcion)
    bajo, alto = salario(texto_sueldo, int(c["pagas"]))
    publicada = fecha(bruta.get("publicada"), ahora)
    modo = modalidad(bruta.get("modalidad_texto"), bruta.get("ubicacion"), titulo)
    if modo == "desconocida":
        modo = modalidad(descripcion[:1500])
    etiquetas = [str(e).strip() for e in bruta.get("etiquetas") or [] if str(e).strip()]
    unidas = f"{titulo}\n{descripcion}\n{' '.join(etiquetas)}"
    return {
        "id": f"{bruta['portal']}:{bruta['id']}", "portal": bruta["portal"], "url": str(bruta.get("url") or ""), "titulo": titulo,
        "empresa": re.sub(r"\s+", " ", str(bruta.get("empresa") or "")).strip(), "ubicacion": str(bruta.get("ubicacion") or "").strip(),
        "modalidad": modo, "salario_min": bajo, "salario_max": alto, "salario_texto": (texto_sueldo or "").replace("&euro;", "€") if bajo else "",
        "contrato": str(bruta.get("contrato") or ""), "anios": anios_de_experiencia(f"{titulo}\n{descripcion}"),
        "publicada": publicada.date().isoformat() if publicada else "", "_publicada": publicada,
        "tecnologias": datos.encontrar_tecnologias(unidas), "etiquetas": etiquetas, "descripcion": descripcion,
    }


def _sueldo_en(descripcion: str) -> Optional[str]:
    m = re.search(r"(?:salario|sueldo|salary|retribuci[oó]n|banda salarial)[^\n]{0,60}", descripcion, re.I)
    return m.group(0) if m else None


def _regex_titulo(terminos: List[str]) -> Optional["re.Pattern[str]"]:
    """Sin acentos; las palabras de 4 letras o más casan también en femenino y plural (arquitecto/a, directoras)."""
    partes = []
    for t in terminos:
        palabras = [p for p in plano(t).split() if p]
        if palabras:
            partes.append(r"\s+".join((re.escape(p[:-1] if p[-1] in "oae" else p) + r"(?:o|a|e|as|os|es|s)?")
                                      if p.isalpha() and len(p) >= 4 else re.escape(p) for p in palabras))
    return re.compile(r"(?<!\w)(?:" + "|".join(partes) + r")(?!\w)", re.I) if partes else None


def motivo_de_descarte(o: Dict[str, Any], ahora: datetime) -> str:
    """Por qué no es una oferta para un junior ('' si pasa el filtro)."""
    c = cfg()
    titulo = re.sub(r"/(?:a|as|o|os)\b", "", plano(o["titulo"]))
    rx = _regex_titulo(c["titulo_excluido"])
    m = rx.search(titulo) if rx else None
    if m:
        return f"El título dice «{m.group(0)}»: es para un perfil con experiencia."
    no_programacion = motivo_no_programacion(o["titulo"], o.get("descripcion") or "")
    if no_programacion:
        return no_programacion
    if o["anios"] is not None and o["anios"] > int(c["max_anios"]):
        return f"Pide {o['anios']} años de experiencia o más."
    if o["_publicada"] is not None and (ahora - o["_publicada"]).days > int(c["max_dias"]):
        return f"Se publicó hace {(ahora - o['_publicada']).days} días: lo más probable es que ya esté cubierta."
    if o["salario_min"] and o["salario_min"] > int(c["salario_max_junior"]):
        return f"El salario (desde {o['salario_min']:,} €/año) es de un perfil con experiencia.".replace(",", ".")
    return ""


def nivel(o: Dict[str, Any]) -> Tuple[str, float]:
    """practicas | junior | medio | senior | no-claro, con su confianza. «junior» necesita una prueba: nunca es lo que se supone."""
    c = cfg()
    titulo = plano(o["titulo"])
    texto = re.sub(c["junior_como_objeto"], " ", plano(o["titulo"] + " " + o["descripcion"]))
    if re.search(c["senior"], titulo):
        return "senior", 0.85
    if re.search(c["practicas"], titulo):
        return "practicas", 0.8
    if re.search(c["junior"], titulo):
        return "junior", 0.85
    anios = o["anios"]
    if anios is not None:
        if anios >= 5:
            return "senior", 0.75
        if anios >= 2:
            return "medio", 0.7 if anios >= 3 else 0.5
        return "junior", 0.6
    if re.search(c["junior"], texto) or re.search(c["practicas"], texto):
        return "junior", 0.55
    return "no-claro", 0.4


def nota_de_oferta(o: Dict[str, Any], ahora: datetime) -> Tuple[int, List[str], List[str]]:
    """(nota 0-100 de lo buena que es para un junior, lo que la sube, lo que hay que revisar)."""
    c = cfg()
    texto = plano(o["titulo"] + " " + o["descripcion"])
    sin_objeto = re.sub(c["junior_como_objeto"], " ", texto)
    es_junior = bool(re.search(c["junior"], sin_objeto) or re.search(c["practicas"], sin_objeto))
    es_senior = bool(re.search(c["senior"], plano(o["titulo"])))
    mentoria = sum(t in texto for t in c["mentoria"])
    alertas = {m.group(1) for m in re.finditer(r"\b(" + "|".join(c["alertas"]) + r")\b", texto)}
    alertas |= {"ventas"} if re.search(c["ventas_en_titulo"], plano(o["titulo"])) else set()
    anios = o["anios"]
    amable = 0.5 + (0.3 if es_junior else 0) + (0.1 if mentoria else 0) - (0.5 if es_senior else 0)
    if anios is not None:
        amable += {0: 0.2, 1: 0.05, 2: -0.15}.get(anios, -0.4)
    rango, _ = nivel(o)
    indice_exp = (0.0 if es_junior else 2.0) if anios is None else 0.0 if anios == 0 else 2.0 if anios <= 2 else 3.0 if anios <= 4 else 4.0
    largo = len(o["descripcion"])
    calidad = max(0, (largo > 300) + (largo > 1000) + bool(o["salario_min"]) + (len(o["tecnologias"]) >= 3) - 1) / 3
    edad = None if o["_publicada"] is None else max((ahora - o["_publicada"]).days, 0)
    partes = {
        "junior": max(0.0, min(1.0, amable)),
        "sin_alertas": 1 - min(1.0, 0.05 + 0.25 * len(alertas)),
        "nivel": float(c["valor_nivel"].get(rango, 0.4)),
        "poca_experiencia": 1 - indice_exp / 4,
        "calidad": calidad,
        "mentoria": min(1.0, 0.1 + 0.25 * mentoria) if mentoria else 0.1,
        "salario_visible": 1.0 if o["salario_min"] else 0.0,
        "reciente": 0.5 if edad is None else max(0.0, 1 - edad / 30),
        "modalidad": {"remoto": 1.0, "hibrido": 0.8}.get(o["modalidad"], 0.5),
    }
    pesos = c["pesos"]
    nota = round(100 * sum(pesos[k] * v for k, v in partes.items()) / sum(pesos.values()))
    buenas: List[str] = []
    if es_junior:
        buenas.append("dice que es para junior o prácticas")
    if mentoria:
        buenas.append("habla de formación o mentoría")
    if o["salario_min"]:
        buenas.append("enseña el salario")
    if anios == 0:
        buenas.append("no pide experiencia")
    revisar: List[str] = []
    if alertas:
        revisar.append("tiene señales de alarma: " + ", ".join(sorted(alertas)))
    if rango == "medio":
        revisar.append("pide algo de experiencia")
    if rango == "no-claro":
        revisar.append("no dice claramente que sea para junior")
    if o["salario_min"] and o["salario_min"] > int(c["salario_max_junior"]) * float(c["salario_revisar"]):
        revisar.append("el salario está cerca del tope de un junior")
    if largo < int(c["min_descripcion"]):
        revisar.append("la descripción es corta: léela entera en el portal")
    return nota, buenas, revisar


def _peso_de_lo_tuyo(texto: str, tuyas: List[str]) -> float:
    """Cuánto de lo que la oferta pide es tuyo, con la misma lectura que el análisis de oferta: «Java o Kotlin» cuenta una vez aunque
    tengas las dos y lo que se valora (no se exige) cuenta la mitad."""
    cubierto: set = set()
    peso = 0.0
    for r in clasificar(texto):
        nombres = [r.tecnologia, *r.alternativas]
        if any(n in tuyas for n in nombres):
            peso += 0.5 if r.clase == "deseable" else 1.0
            cubierto.update(nombres)
    return peso + sum(1 for t in tuyas if t not in cubierto)   # lo que la lectura de requisitos no recoge (etiquetas, tecnologías propias)


def _cubre_lo_imprescindible(texto: str, tuyas: List[str]) -> float:
    """Qué parte de lo imprescindible de la oferta es tuyo (1 si la oferta no pide al menos tres cosas, para no juzgar con poco)."""
    imprescindibles = [r for r in clasificar(texto) if r.clase == "imprescindible"]
    if len(imprescindibles) < 3:
        return 1.0
    return sum(1 for r in imprescindibles if any(n in tuyas for n in [r.tecnologia, *r.alternativas])) / len(imprescindibles)


def encaje(o: Dict[str, Any], stack: List[str], ciudades: List[str]) -> Tuple[int, List[str], List[str], Optional[bool]]:
    """(encaje 0-100 con tu candidatura, tecnologías tuyas que pide, tecnologías tuyas que no pide, si está en tu zona)."""
    texto = f"{o['titulo']}\n{o['descripcion']}\n{' '.join(o['etiquetas'])}"
    conocidas = datos.tecnologias()
    tuyas, otras = [], []
    for t in stack:
        rx = conocidas.get(t) or re.compile(r"(?<![\w.#+])" + re.escape(t) + r"(?![\w#+])", re.I)
        (tuyas if rx.search(texto) else otras).append(t)
    zona = en_tu_zona(o["ubicacion"], o["modalidad"], ciudades)
    base = min(1.0, _peso_de_lo_tuyo(texto, tuyas) / max(1, min(3, len(stack)))) if stack else 0.5
    if stack and _cubre_lo_imprescindible(texto, tuyas) < 0.34:
        base = min(base, 0.4)    # una oferta DevOps que solo nombra Python de pasada no es «buena para ti» con un perfil Python y SQL
    puntos = 70 * base + (15 if zona is not False else 0) + (15 if o["anios"] is None or o["anios"] <= 1 else 5)
    return round(puntos), tuyas, otras, zona


def aviso_pocas_locales(validas: List[Dict[str, Any]], ciudades: List[str]) -> str:
    """«Solo 2 en Madrid: mira también remoto.» cuando buscas en un sitio y salen pocas ofertas de allí ('' si bastan o no buscas sitio)."""
    c = cfg()
    provincias, remoto, otras = provincias_de(ciudades)
    lugares = provincias + otras
    if not lugares:
        return ""
    locales = sum(1 for o in validas if o.get("en_tu_zona") is True and o.get("modalidad") != "remoto")
    if locales >= int(c["min_locales"]):
        return ""
    texto = c["textos_pocas_locales"]["con_remoto" if remoto else "sin_remoto"]
    return texto.format(n=locales, lugar=", ".join(lugares))


def evaluar(o: Dict[str, Any], stack: List[str], ciudades: List[str], ahora: datetime) -> Dict[str, Any]:
    c = cfg()
    descarte = motivo_de_descarte(o, ahora)
    nota, buenas, revisar = nota_de_oferta(o, ahora)
    pct, tuyas, otras, zona = encaje(o, stack, ciudades)
    total = round(float(c["peso_oferta"]) * nota + float(c["peso_encaje"]) * pct)
    if zona is False:
        revisar.append("no está en las ciudades donde buscas")
    if stack and not tuyas:
        revisar.append("no pide ninguna de tus tecnologías")
    if descarte:
        cubo = "descartada"
    elif total >= int(c["umbral_top"]) and not revisar:
        cubo = "top"
    elif total >= int(c["umbral_revisar"]) or tuyas:
        cubo = "revisar"
    else:
        cubo, descarte = "descartada", "Encaja poco contigo: ni pide tus tecnologías ni parece pensada para junior."
    return {**{k: v for k, v in o.items() if not k.startswith("_")}, "nota_oferta": nota, "encaje": pct, "puntuacion": total, "cubo": cubo,
            "descarte": descarte, "a_favor": buenas, "revisar": revisar, "tus_tecnologias": tuyas, "te_faltan": otras, "en_tu_zona": zona,
            "nivel": nivel(o)[0]}


def duplicadas(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    if a["id"] == b["id"]:
        return True
    ea, eb = clave(a["empresa"]), clave(b["empresa"])
    if not ea or not eb or SequenceMatcher(None, ea, eb).ratio() < 0.9:
        return False
    return SequenceMatcher(None, " ".join(sorted(clave(a["titulo"]).split())), " ".join(sorted(clave(b["titulo"]).split()))).ratio() >= 0.9


def sin_repetidas(ofertas: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
    """La oferta más completa de cada grupo de repetidas (la misma en dos portales) y cuántas se han quitado."""
    grupos: List[List[Dict[str, Any]]] = []
    for o in ofertas:
        for g in grupos:
            if any(duplicadas(o, x) for x in g):
                g.append(o)
                break
        else:
            grupos.append([o])
    completitud = lambda o: (len(o["descripcion"]) > 200) + bool(o["salario_min"]) + bool(o["empresa"]) + bool(o["publicada"]) + len(o["tecnologias"]) / 10  # noqa: E731
    return [max(g, key=completitud) for g in grupos], sum(len(g) - 1 for g in grupos)


def empresas_de(ofertas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Las empresas que buscan junior, agrupadas a partir de las ofertas que no se han descartado."""
    por_clave: Dict[str, Dict[str, Any]] = {}
    for o in ofertas:
        if o["cubo"] == "descartada" or not o["empresa"]:
            continue
        k = clave(o["empresa"])
        e = por_clave.setdefault(k, {"empresa": o["empresa"], "clave": k, "ofertas": [], "tecnologias": [], "ubicaciones": [], "modalidades": [],
                                     "portales": [], "mejor": 0, "salario_max": None})
        e["ofertas"].append(o["id"])
        e["mejor"] = max(e["mejor"], o["puntuacion"])
        for campo, valor in (("tecnologias", o["tecnologias"]), ("ubicaciones", [o["ubicacion"]] if o["ubicacion"] else []),
                             ("modalidades", [o["modalidad"]]), ("portales", [o["portal"]])):
            for v in valor:
                if v and v not in e[campo]:
                    e[campo].append(v)
        if o["salario_max"]:
            e["salario_max"] = max(e["salario_max"] or 0, o["salario_max"])
    return sorted(por_clave.values(), key=lambda e: (-len(e["ofertas"]), -e["mejor"], e["clave"]))
