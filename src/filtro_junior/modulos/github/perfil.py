"""Comprobaciones del perfil de GitHub. Cada una recibe el `Contexto` y devuelve un `Resultado`.

Título, peso, textos, gravedad y esfuerzo viven en `datos/comprobaciones.json`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from ...nucleo.modelo import Resultado
from ...nucleo.textos import plural

# Nombres típicos de proyectos de curso o tutorial.
TUTORIAL = re.compile(r"(^|[-_.])(todo(s|list|-?app)?|to-do|weather(-?app)?|clima|calculator|calculadora|pokedex|pokemon|"
                      r"(netflix|spotify|twitter|amazon|instagram|youtube|airbnb|uber|whatsapp)-?clone|clone|tic-?tac-?toe|"
                      r"hello-?world|landing-?page|portfolio-?template|crud(-?app)?|curso|course|tutorial|bootcamp|ejercicios?|practicas?)($|[-_.])",
                      re.I)


@dataclass
class Contexto:
    usuario: str
    info: Dict[str, Any]          # respuesta de /users/<usuario>
    readme: str                   # README de perfil (<usuario>/<usuario>), vacío si no existe
    elegidos: List[Dict[str, Any]]  # repos a auditar: name, url, description, fork
    fijados: bool                 # ¿los repos elegidos son los fijados en el perfil?
    token: Optional[str]


REGLAS: Dict[str, Callable[[Contexto], Resultado]] = {}


def regla(id: str):
    def deco(fn):
        if id in REGLAS:
            raise ValueError(f"Regla duplicada: {id}")
        REGLAS[id] = fn
        return fn
    return deco


@regla("github.readme")
def readme(c: Contexto) -> Resultado:
    palabras = len(re.findall(r"\w+", c.readme))
    como = (f"Crea el repositorio {c.usuario}/{c.usuario} con un README: quién eres, qué stack usas, tus 2-3 proyectos y cómo contactarte.")
    if palabras >= 80:
        return Resultado(1, f"README de perfil ({c.usuario}/{c.usuario}) con {plural(palabras, 'palabra', 'palabras')}.", como=como)
    if c.readme:
        return Resultado(0.5, f"README de perfil muy corto ({plural(palabras, 'palabra', 'palabras')}).", como=como)
    return Resultado(0, f"No hay README de perfil (repositorio {c.usuario}/{c.usuario}).", como=como)


@regla("github.bio")
def bio(c: Contexto) -> Resultado:
    texto = (c.info.get("bio") or "").strip()
    tiene_nombre = bool((c.info.get("name") or "").strip())
    contacto = bool(c.info.get("blog") or c.info.get("email") or re.search(r"linkedin\.com|mailto:", c.readme, re.I))
    logrado = sum([bool(texto), tiene_nombre, contacto]) / 3
    faltan = [x for x, ok in (("nombre", tiene_nombre), ("bio", bool(texto)), ("web, LinkedIn o email", contacto)) if not ok]
    return Resultado(round(logrado, 2), "Perfil completo." if not faltan else "Falta: " + ", ".join(faltan) + ".")


@regla("github.fijados")
def fijados(c: Contexto) -> Resultado:
    if c.fijados:
        return Resultado(1 if len(c.elegidos) >= 3 else 0.5, f"{plural(len(c.elegidos), 'repositorio fijado', 'repositorios fijados')}.")
    if c.token:
        return Resultado(0, "No tienes repositorios fijados: GitHub muestra los más populares, no los que eliges tú.")
    return Resultado(None, "Sin GITHUB_TOKEN no puedo leer los repos fijados; reviso los más recientes y con más estrellas.")


@regla("github.descripciones")
def descripciones(c: Contexto) -> Resultado:
    if not c.elegidos:
        return Resultado(0, "No hay repositorios públicos propios que enseñar.")
    con = [p for p in c.elegidos if p["description"].strip()]
    parte = len(con) / len(c.elegidos)
    return Resultado(1 if parte >= 0.999 else round(parte, 2), f"{len(con)} de {len(c.elegidos)} repos con descripción.",
                     [p["name"] for p in c.elegidos if not p["description"].strip()])


@regla("github.tutoriales")
def tutoriales(c: Contexto) -> Resultado:
    if not c.elegidos:
        return Resultado(None, "Sin repos que revisar.")
    de_tutorial = [p["name"] for p in c.elegidos if TUTORIAL.search(p["name"]) or p.get("fork")]
    if not de_tutorial:
        return Resultado(1, "Ningún proyecto de tutorial ni fork entre los destacados.")
    return Resultado(max(0.0, 1 - len(de_tutorial) / max(len(c.elegidos), 1) * 1.5),
                     f"{plural(len(de_tutorial), 'proyecto', 'proyectos')} con pinta de tutorial o fork.", de_tutorial)
