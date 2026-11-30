"""Búsqueda de empresas con equipo técnico en una ciudad, a partir de los perfiles públicos de GitHub.

Busca desarrolladores de la ciudad que programan en tu lenguaje y cuenta en qué empresa dicen trabajar, y las
organizaciones de GitHub con sede allí. Solo guarda empresas y recuentos: nunca nombres ni usuarios de personas.

Son pistas para empezar tu lista de empresas, no un censo: solo aparecen empresas cuyos desarrolladores tienen un
perfil público con ciudad y empresa.
"""

from __future__ import annotations

import re
import time
import unicodedata
import urllib.parse
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set

from ... import red

PAUSA_BUSQUEDA = 2.1      # la búsqueda de GitHub admite 30 peticiones por minuto con token
PAGINA = 100              # máximo de resultados por página
TOPE_BUSQUEDA = 1000      # GitHub no devuelve más de 1.000 resultados por búsqueda

SOCIEDAD = re.compile(r"[,.]?\s*\b(?:s\.?\s?l\.?\s?u?\.?|s\.?\s?a\.?\s?u?\.?|s\.?\s?coop\.?|inc\.?|ltd\.?|llc|gmbh|sas|s\.?\s?r\.?\s?l\.?|corp\.?)\s*$", re.I)
NO_ES_EMPRESA = re.compile(
    r"^(?:-+|n/?a|none|ninguna?|no|nada|null|freelancer?|freelance developer|aut[oó]nomo|self[\s-]?employed|independent|independiente|"
    r"estudiante|student|unemployed|desempleado|en paro|open to work|looking for (?:a )?(?:job|work)|buscando (?:empleo|trabajo)|"
    r"home|casa|me|myself|personal|private|privado|github|my company|mi empresa)$",
    re.I,
)
EDUCACION = re.compile(r"universi|\bies\b|instituto|escuela|school|college|campus|bootcamp|academy|academia|\bfp\b|\bupv\b|\bupm\b|\buc3m\b|\bupc\b|\bugr\b", re.I)


@dataclass
class Empresa:
    nombre: str
    tipo: str = "Empresa"
    perfiles: int = 0
    lenguajes: Set[str] = field(default_factory=set)
    github: str = ""
    web: str = ""
    repos_org: Optional[int] = None

    @property
    def linkedin(self) -> str:
        return "https://www.linkedin.com/search/results/companies/?keywords=" + urllib.parse.quote(self.nombre)


@dataclass
class ResultadoRadar:
    ciudades: List[str]
    lenguajes: List[str]
    perfiles_revisados: int
    perfiles_con_empresa: int
    empresas: List[Empresa]
    organizaciones: int
    truncado: bool = False


def clave(nombre: str) -> str:
    s = unicodedata.normalize("NFKD", nombre.lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", "", s)


def limpiar_empresa(crudo: Optional[str]) -> Optional[str]:
    """Nombre de empresa limpio, o None si no es una empresa («freelance», «estudiante», vacío…)."""
    if not crudo:
        return None
    s = crudo.strip().split("\n")[0]
    s = re.split(r"\s+[|/·]\s+|\s+-\s+|,\s+(?=@)", s)[0]       # «@acme | ex-@otra» → «@acme»
    s = s.lstrip("@").strip(" .,;:-–")
    s = SOCIEDAD.sub("", s).strip(" .,;:-–")
    if len(s) < 2 or len(s) > 60 or NO_ES_EMPRESA.match(s):
        return None
    return s


def _buscar(consulta: str, token: str, limite: int, progreso: Callable[[str], None]) -> List[dict]:
    items: List[dict] = []
    pagina = 1
    while len(items) < limite and (pagina - 1) * PAGINA < TOPE_BUSQUEDA:
        q = urllib.parse.quote(consulta)
        datos = red.github(f"/search/users?q={q}&per_page={PAGINA}&page={pagina}", token=token)
        lote = (datos or {}).get("items", [])
        items.extend(lote)
        total = (datos or {}).get("total_count", 0)
        if pagina == 1:
            progreso(f"  {consulta}: {total} resultados")
        if len(lote) < PAGINA or len(items) >= total:
            break
        pagina += 1
        time.sleep(PAUSA_BUSQUEDA)
    return items[:limite]


def ejecutar(ciudades: List[str], lenguajes: List[str], token: str, max_perfiles: int = 300, max_orgs: int = 100,
             progreso: Callable[[str], None] = lambda s: None) -> ResultadoRadar:
    empresas: Dict[str, Empresa] = {}
    vistos: Dict[str, Optional[str]] = {}   # usuario → empresa; solo en memoria, nunca se escribe
    truncado = False
    con_empresa = 0

    def lugar(ciudad: str) -> str:
        return f'location:"{ciudad}"' if " " in ciudad else f"location:{ciudad}"

    # 1. Desarrolladores de la ciudad que programan en cada lenguaje
    langs = lenguajes or [""]
    por_consulta = max(1, max_perfiles // (len(ciudades) * len(langs)))
    for ciudad in ciudades:
        for lang in langs:
            q = f"type:user {lugar(ciudad)}" + (f" language:{lang}" if lang else "")
            hallados = _buscar(q, token, por_consulta, progreso)
            truncado = truncado or len(hallados) >= por_consulta
            for it in hallados:
                login = it.get("login")
                if not login:
                    continue
                if login in vistos:                     # ya contado: solo suma el lenguaje
                    k = vistos[login]
                    if k and lang:
                        empresas[k].lenguajes.add(lang)
                    continue
                info = red.github(f"/users/{urllib.parse.quote(login)}", token=token) or {}
                nombre = limpiar_empresa(info.get("company"))
                vistos[login] = clave(nombre) if nombre else None
                if not nombre:
                    continue
                con_empresa += 1
                emp = empresas.setdefault(clave(nombre), Empresa(nombre))
                emp.perfiles += 1
                if lang:
                    emp.lenguajes.add(lang)
            time.sleep(PAUSA_BUSQUEDA)

    # 2. Organizaciones de GitHub con sede en la ciudad
    orgs_vistas = 0
    for ciudad in ciudades:
        hallados = _buscar(f"type:org {lugar(ciudad)}", token, max_orgs, progreso)
        for it in hallados:
            login = it.get("login")
            if not login:
                continue
            info = red.github(f"/users/{urllib.parse.quote(login)}", token=token) or {}
            orgs_vistas += 1
            nombre = limpiar_empresa(info.get("name") or login) or login
            emp = empresas.get(clave(nombre)) or empresas.get(clave(login)) or empresas.setdefault(clave(nombre), Empresa(nombre))
            if info.get("name"):
                emp.nombre = nombre                     # el nombre de la organización es mejor que «@login»
            emp.github = info.get("html_url") or f"https://github.com/{login}"
            blog = (info.get("blog") or "").strip()
            if blog:
                emp.web = blog if blog.startswith("http") else "https://" + blog
            emp.repos_org = info.get("public_repos")
        time.sleep(PAUSA_BUSQUEDA)

    for emp in empresas.values():
        if EDUCACION.search(emp.nombre):
            emp.tipo = "Centro educativo"
    ordenadas = sorted(empresas.values(), key=lambda e: (e.tipo != "Empresa", -e.perfiles, -(e.repos_org or 0), e.nombre.lower()))
    return ResultadoRadar(ciudades, lenguajes, len(vistos), con_empresa, ordenadas, orgs_vistas, truncado)
