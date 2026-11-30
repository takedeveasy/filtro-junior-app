"""Pegamento del análisis profundo: de una ruta (CV, export de LinkedIn o repo) al prompt, y de una opinión a texto y a `historial/`."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from ...nucleo import datos
from ..cv.lectura import leer as leer_cv
from ..linkedin import lectura as lectura_linkedin
from . import prompt as modulo_prompt
from .respuesta import Opinion


def prompt_de(tipo: str, objetivo: Optional[str], nombre: str = "") -> modulo_prompt.Prompt:
    """Prompt anonimizado de un CV (archivo), un export de LinkedIn (zip o carpeta) o un repositorio local (carpeta)."""
    if tipo not in datos.analisis_profundo()["tipos"]:
        raise ValueError(f"Tipo desconocido: {tipo}.")
    if not objetivo:
        raise ValueError(f"Dime qué analizar: {_pista(tipo)}.")
    ruta = Path(objetivo).expanduser()
    if tipo == "cv":
        from ..cv import analizar
        doc = leer_cv(ruta)
        informe = analizar(doc, ruta.name)
        lineas = informe.extra.get("texto_ats") or [{"texto": ln} for ln in doc.texto.splitlines()]
        material = modulo_prompt.material_cv(lineas)
        if not material.strip():
            raise ValueError(f"«{ruta.name}» no tiene texto que analizar: está vacío o solo tiene espacios.")
        # El nombre sale también del propio CV y se suma al de la candidatura: sin candidatura iría tal cual a la IA, y si el de la
        # candidatura está incompleto («Marta Gil»), el apellido que trae el CV («Ortega») no puede quedarse.
        nombres = [n for n in (nombre, modulo_prompt.nombre_probable(material.splitlines())) if n]
    elif tipo == "linkedin":
        export = lectura_linkedin.leer(ruta)
        material = modulo_prompt.material_linkedin(export)
        perfil = export.perfil()
        nombres = [n for n in (nombre, f"{perfil.get('first name', '')} {perfil.get('last name', '')}".strip()) if n]
    else:
        from ..repo import auditar
        from ..repo.repo import cargar
        if not ruta.is_dir():
            raise ValueError("Para el análisis profundo de un proyecto indica la carpeta del repositorio en tu ordenador.")
        repo = cargar(str(ruta))
        if not repo.archivos:
            raise ValueError(f"«{objetivo}» no tiene archivos que analizar: está vacía o todo lo que hay se ignora.")
        informe = auditar(repo, ruta.name)
        material = modulo_prompt.material_repo(ruta.name, getattr(repo, "readme", "") or "", modulo_prompt.hechos_de_repo(informe))
        nombres = [nombre] if nombre else []
    p = modulo_prompt.construir(tipo, material, nombres)
    p.nombre_detectado = bool(nombres)
    return p


def _pista(tipo: str) -> str:
    return datos.analisis_profundo()["opinion"]["pistas"][tipo]


def texto_opinion(o: Opinion) -> str:
    """La opinión como texto para la terminal (sin color)."""
    cfg = datos.analisis_profundo()["opinion"]
    sec = cfg["secciones"]
    salida: List[str] = [cfg["titulo"], cfg["aviso"], ""]
    if o.puntos_fuertes:
        salida += [sec["puntos_fuertes"]] + [f"  + {x}" for x in o.puntos_fuertes] + [""]
    if o.mejoras:
        salida += [sec["mejoras"]]
        for m in o.mejoras:
            salida += [f"  - {m['donde']}: {m['problema']}", f"    → {m['propuesta']}"]
        salida.append("")
    if o.reescrituras:
        salida += [sec["reescrituras"]]
        for r in o.reescrituras:
            salida += [f"  {sec['antes']} {r['original']}", f"  {sec['despues']} {r['nueva']}"]
    return "\n".join(salida).rstrip() + "\n"


def guardar(carpeta_historial: Path, o: Opinion, ahora: datetime) -> Path:
    """Guarda la opinión como AAAA-MM-DD-HHMM-profundo-<tipo>.json en el historial (sin pisar otra del mismo minuto)."""
    carpeta_historial.mkdir(parents=True, exist_ok=True)
    base = f"{ahora:%Y-%m-%d-%H%M}-profundo-{o.tipo}"
    ruta, n = carpeta_historial / f"{base}.json", 2
    while ruta.exists():
        ruta, n = carpeta_historial / f"{base}-{n}.json", n + 1
    contenido: Dict[str, Any] = dict(o.a_dict(), herramienta="filtro-junior", modulo="profundo", fecha=ahora.isoformat(timespec="seconds"))
    ruta.write_text(json.dumps(contenido, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta
