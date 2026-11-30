"""Revisión de las páginas HTML y del JavaScript de un repo sencillo: imágenes sin alt, sin etiquetas semánticas y el bug de sumar `.value`.

Solo informa (modo sombra): no puntúa ni cambia las prioridades.
"""

from __future__ import annotations

import re
from typing import Dict, List

from ...nucleo import datos
from .repo import Repo

EXTENSIONES = (".html", ".htm", ".js")


def revisar(repo: Repo) -> Dict[str, List[str]]:
    """{problema: [archivos]} con los archivos afectados; vacío si no hay nada que avisar."""
    cfg = datos.cargar("paginas_web")
    rx = {k: re.compile(v, re.I) for k, v in cfg["patrones"].items()}
    hallazgos: Dict[str, List[str]] = {}
    revisados = 0
    for archivo in sorted(repo.archivos):
        if not archivo.lower().endswith(EXTENSIONES) or "node_modules/" in archivo:
            continue
        revisados += 1
        if revisados > int(cfg["max_archivos"]):
            break
        texto = repo.leer(archivo)
        if archivo.lower().endswith((".html", ".htm")):
            sin_alt = [img for img in rx["img"].findall(texto) if not rx["alt"].search(img)]
            if sin_alt:
                hallazgos.setdefault("alt", []).append(f"{archivo} ({len(sin_alt)})")
            if len(rx["div"].findall(texto)) >= int(cfg["min_divs_sin_semantica"]) and not rx["semantica"].search(texto):
                hallazgos.setdefault("semantica", []).append(archivo)
        variables = set()      # `const a = x.value;` sin convertir: sumarlas después es concatenar
        for linea in texto.splitlines():
            if rx["suma_de_value"].search(linea) and not rx["convertido"].search(linea):
                hallazgos.setdefault("suma_de_value", []).append(archivo)
                break
            m = rx["variable_de_value"].search(linea)
            if m and not rx["convertido"].search(linea):
                variables.add(m.group(1))
        else:
            if len(variables) >= 2:
                nombres = "|".join(re.escape(v) for v in sorted(variables))
                if re.search(rf"\b(?:{nombres})\s*\+\s*(?:{nombres})\b", texto):
                    hallazgos.setdefault("suma_de_value", []).append(archivo)
    return hallazgos


def avisos(hallazgos: Dict[str, List[str]]) -> List[str]:
    """Las frases del informe, una por problema."""
    textos = datos.cargar("paginas_web")["avisos"]
    salida = []
    for clave, archivos in hallazgos.items():
        n = sum(int(m.group(1)) for a in archivos for m in [re.search(r"\((\d+)\)$", a)] if m)
        nombres = ", ".join(re.sub(r" \(\d+\)$", "", a) for a in archivos[:3]) + (f" y {len(archivos) - 3} más" if len(archivos) > 3 else "")
        salida.append(textos[clave].format(archivos=nombres, n=n))
    return salida
