"""Los mensajes de cada momento de la búsqueda (`datos/mensajes.json`): se rellenan con lo que se sabe y lo demás queda entre corchetes."""

from __future__ import annotations

import re
import textwrap
from typing import Any, Dict, List, Optional, Tuple

from ...nucleo import datos

CORCHETES = re.compile(r"\[([^\[\]]+)\]")


def todos() -> List[Dict[str, Any]]:
    return list(datos.mensajes()["mensajes"])


def por_numero(numero: int) -> Optional[Dict[str, Any]]:
    return next((m for m in todos() if m["numero"] == numero), None)


def para_idioma(numero: int, idioma: str) -> int:
    """El mensaje número `numero` en el idioma de la candidatura: su versión en inglés si la hay y la candidatura es en inglés."""
    m = por_numero(numero)
    return int(m["en"]) if idioma == "en" and m is not None and m.get("en") else numero


def rellenar(texto: str, valores: Dict[str, str]) -> Tuple[str, List[str]]:
    """El texto con los corchetes conocidos sustituidos y la lista de los que siguen sin rellenar (tal cual, entre corchetes)."""
    variables = datos.mensajes()["variables"]
    pendientes: List[str] = []
    if (valores.get("dias") or "").strip() == "1":      # ayer no es «hace unos días»
        texto = re.sub(r"[Hh]ace \[(?:días|dias)\] días", lambda m: "Ayer" if m.group(0)[0] == "H" else "ayer", texto)
        texto = texto.replace("[days] days ago", "yesterday")
        valores = {**valores, "dias": ""}
    if not (valores.get("dias") or "").strip():      # sin días suficientes, no se deja un hueco: se dice «unos días»
        texto = re.sub(r"\[(?:días|dias)\] días", "unos días", texto)
        texto = re.sub(r"\[days\] days", "a few days", texto)

    def sustituir(m: "re.Match[str]") -> str:
        fuente = variables.get(m.group(1).strip().lower())
        valor = (valores.get(fuente, "") if fuente else "").strip()
        if valor:
            return valor
        if m.group(0) not in pendientes:
            pendientes.append(m.group(0))
        return m.group(0)

    return CORCHETES.sub(sustituir, texto), pendientes


def valores_de(contexto: Dict[str, str], fila_campos: Optional[Dict[str, str]] = None, dias: Optional[int] = None) -> Dict[str, str]:
    """Qué sabemos para rellenar: lo del usuario (contexto) y lo de la candidatura (empresa, puesto, contacto, enlace, proyecto)."""
    campos = fila_campos or {}
    formacion = datos.mensajes()["formaciones"].get(contexto.get("formacion", ""), "")
    salida = {"usuario": contexto.get("usuario", ""), "ciudad": contexto.get("ciudad", ""), "formacion": formacion,
              "stack": contexto.get("stack", ""), "proyecto": contexto.get("proyecto", ""), "enlace": contexto.get("enlace", ""),
              "empresa": campos.get("empresa", "").strip(), "puesto": campos.get("puesto", "").strip(),
              "contacto": campos.get("contacto", "").strip(), "dias": "1" if dias == 1 else "" if dias is None or dias < 5 else str(dias)}
    destacado = campos.get("proyecto_destacado", "").strip()      # el que el usuario ha puesto en esa candidatura manda
    if destacado:
        salida["proyecto"] = destacado
    return salida


def preparar(numero: int, valores: Dict[str, str]) -> Dict[str, Any]:
    """El mensaje número `numero` ya rellenado: título, texto y corchetes pendientes."""
    m = por_numero(numero)
    if m is None:
        raise ValueError(f"No existe el mensaje {numero}.")
    texto, pendientes = rellenar(m["texto"], valores)
    return {"numero": numero, "titulo": m["titulo"], "texto": texto, "pendientes": pendientes}


def generar_md() -> str:
    """`plantillas/mensajes.md`: se genera desde `datos/mensajes.json`, que es la única fuente."""
    d = datos.mensajes()
    lineas = [f"# {d['titulo']}", ""]
    for parrafo in d["introduccion"]:
        lineas += [textwrap.fill(parrafo, 100), ""]
    for m in d["mensajes"]:
        lineas += [f"## {m['numero']}. {m['titulo']}", ""]
        lineas += ["> " + ln for ln in textwrap.wrap(m["texto"], 98)] + [""]
    lineas += ["---", "", d["cierre"]["titulo"], ""]
    lineas += [f"- [ ] {x}" for x in d["cierre"]["lista"]]
    return "\n".join(lineas) + "\n"
