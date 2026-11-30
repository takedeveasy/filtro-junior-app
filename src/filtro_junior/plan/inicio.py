"""`filtro inicio`: asistente de siete preguntas (o opciones con `--no-interactivo`) que crea `mi-candidatura/`."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from ..nucleo import datos
from . import candidatura as cand
from .candidatura import Candidatura, ErrorCandidatura

INTENTOS = 5
CABECERA = 8                    # líneas del CV donde se busca la ciudad
MAX_STACK_PROPUESTO = 6


def _como_texto(lista: List[str]) -> str:
    return ", ".join(lista)


def _preguntar(preguntar: Callable[[str], str], enunciado: str, defecto: str, validar: Callable[[str], Any], obligatoria: bool = False,
               decir: Callable[[str], None] = print) -> Any:
    """Pregunta hasta que la respuesta sea válida; una respuesta vacía es el valor por defecto."""
    sufijo = f" [{defecto}]" if defecto else ""
    for _ in range(INTENTOS):
        try:
            respuesta = preguntar(f"{enunciado}{sufijo}: ").strip()
        except EOFError:
            raise ErrorCandidatura("Me he quedado sin respuestas. Ejecuta filtro inicio en una terminal, o usa --no-interactivo con sus opciones.") from None
        texto = respuesta or defecto
        if not texto and obligatoria:
            decir("  Esta respuesta es necesaria.")
            continue
        try:
            return validar(texto)
        except ErrorCandidatura as exc:
            decir(f"  {exc}")
    raise ErrorCandidatura("Demasiados intentos con una respuesta no válida. Vuelve a ejecutar filtro inicio.")


def asistente(actual: Candidatura, preguntar: Callable[[str], str] = input, decir: Callable[[str], None] = print) -> Candidatura:
    """Las siete preguntas, con la respuesta actual (o un valor razonable) por defecto. Devuelve la candidatura nueva."""
    base = actual.carpeta.resolve().parent
    formaciones = cand.formaciones()
    decir("Siete preguntas, una por una. Pulsa Intro para quedarte con la respuesta que aparece entre corchetes.\n")
    nombre = _preguntar(preguntar, "1/7 ¿Cómo te llamas?", actual.nombre, lambda t: t.strip(), obligatoria=True, decir=decir)
    formacion = _preguntar(preguntar, f"2/7 ¿Qué formación tienes? ({', '.join(formaciones)})", actual.formacion, cand.validar_formacion, decir=decir)
    stack = _preguntar(preguntar, "3/7 ¿Qué tecnologías quieres enseñar? (separadas por comas, p. ej. Java, Spring Boot)", _como_texto(actual.stack),
                       cand.validar_stack, decir=decir)
    ciudad = _preguntar(preguntar, "4/7 ¿En qué ciudad buscas trabajo?", actual.ciudad, lambda t: t.strip(), decir=decir)
    github = _preguntar(preguntar, "5/7 ¿Cuál es tu usuario de GitHub? (déjalo vacío si no tienes)", actual.github, cand.limpiar_github, decir=decir)
    repos = _preguntar(preguntar, "6/7 ¿Qué repositorios enseñas? (rutas de carpetas o URLs, separadas por comas)", _como_texto(actual.repos),
                       lambda t: cand.validar_repos(t, base), decir=decir)
    horas = _preguntar(preguntar, "7/7 ¿Cuántas horas por semana puedes dedicarle?", str(actual.horas_semana), cand.validar_horas, decir=decir)
    return Candidatura(nombre=nombre, formacion=formacion, stack=stack, ciudad=ciudad, github=github, repos=repos, horas_semana=horas,
                       token_github=actual.token_github, carpeta=actual.carpeta)


def desde_opciones(actual: Candidatura, opciones: Dict[str, Optional[Any]]) -> Candidatura:
    """Modo `--no-interactivo`: parte de lo que ya hay (o de los valores por defecto) y cambia solo lo que se pide."""
    base = actual.carpeta.resolve().parent
    nuevo = Candidatura(**{**actual.__dict__})
    if opciones.get("nombre") is not None:
        nuevo.nombre = str(opciones["nombre"]).strip()
    if opciones.get("formacion") is not None:
        nuevo.formacion = cand.validar_formacion(opciones["formacion"])
    if opciones.get("stack") is not None:
        nuevo.stack = cand.validar_stack(opciones["stack"])
    if opciones.get("ciudad") is not None:
        nuevo.ciudad = ", ".join(cand.dividir_ciudades(opciones["ciudad"]))
    if opciones.get("github") is not None:
        nuevo.github = cand.limpiar_github(opciones["github"])
    if opciones.get("repos") is not None:
        nuevo.repos = cand.validar_repos(opciones["repos"], base)
    if opciones.get("horas_semana") is not None:
        nuevo.horas_semana = cand.validar_horas(opciones["horas_semana"])
    if opciones.get("novato") is not None:
        nuevo.novato = cand.validar_novato(opciones["novato"])
    if opciones.get("tratamiento") is not None:
        nuevo.tratamiento = cand.validar_tratamiento(opciones["tratamiento"])
    if not nuevo.nombre:
        raise ErrorCandidatura("Falta tu nombre: añade --nombre «Tu Nombre».")
    return nuevo


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


def propuesta_desde_cv(actual: Candidatura, ruta: Path) -> Candidatura:
    """Los valores por defecto del asistente sacados del CV: nombre, ciudad y tecnologías. Solo rellena lo que está vacío y nunca falla:
    si el CV no se puede leer, el asistente pregunta como siempre (la copia del CV ya dirá el motivo)."""
    from ..modulos.cv import lectura
    from ..modulos.profundo.prompt import nombre_probable
    try:
        documento = lectura.leer(ruta)
    except Exception:       # un CV ilegible no debe impedir crear la candidatura
        return actual
    nuevo = Candidatura(**{**actual.__dict__})
    lineas = documento.texto.splitlines()
    if not nuevo.nombre:
        nuevo.nombre = nombre_probable(lineas)
    if not nuevo.stack:
        nuevo.stack = datos.encontrar_tecnologias(documento.texto)[:MAX_STACK_PROPUESTO]
    if not nuevo.ciudad:
        cabecera = _sin_tildes(" ".join(lineas[:CABECERA]))
        buscador = datos.cargar("buscador")
        candidatas = {_sin_tildes(p): p for p in buscador["provincias"]}
        candidatas.update({a: a.title() for a in buscador["alias_provincias"]})
        for clave in sorted(candidatas, key=len, reverse=True):
            if re.search(rf"\b{re.escape(clave)}\b", cabecera):
                nuevo.ciudad = candidatas[clave]
                break
    return nuevo


def valores_por_defecto(carpeta: Path) -> Candidatura:
    return Candidatura(horas_semana=int(datos.plan()["horas_semana_defecto"]), carpeta=carpeta)
