"""Código duplicado: ventanas de 6 líneas normalizadas (sin comentarios, sin espacios y con los identificadores cambiados por `x`),
comparadas por su hash. Copiar un bloque y cambiarle los nombres de variable lo sigue delatando.

Cuesta una pasada por los archivos (nada de comparar cada archivo con cada otro) y mira los mismos archivos que ya mira la entrevista.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple

from ..repo.repo import Repo
from .fuentes import ES_TEST, MAX_BYTES, _fuentes
from .hechos import Hecho
from .limpiar import sin_comentarios_ni_cadenas

VENTANA = 6
MIN_CARACTERES = 40         # una ventana de llaves y paréntesis sueltos no es duplicado de nada
IDENTIFICADOR = re.compile(r"[A-Za-z_$][\w$]*")
# Getters, setters y constructores que solo asignan campos: en una entidad son todos iguales sin que nadie los haya copiado.
# Van anclados al principio de línea y con el tipo de retorno acotado: sin ese ancla el motor los probaba en cada posición del archivo (125 veces más lento).
ACCESOR = re.compile(r"^[ \t]*(?:(?:public|protected|private|internal|final|static)[ \t]+)*[\w.\[\]?]+(?:<[^\n(){};]*>)?[ \t]+(?:get|set|is)[A-Z]\w*[ \t]*\([^)\n]*\)\s*\{[^{}]*\}", re.M)
CONSTRUCTOR_DE_CAMPOS = re.compile(r"^[ \t]*(?:(?:public|protected|private|internal)[ \t]+)?[A-Z]\w*[ \t]*\([^)\n]*\)\s*\{(?:\s*this\.\w+\s*=\s*\w+\s*;)*\s*\}", re.M)
DECLARACION = re.compile(r"^\s*(?:import|using|package|from\s+\S+\s+import|#include|use\s)\b")


def _lineas(repo: Repo, ruta: str) -> List[Tuple[int, str]]:
    """(número de línea, línea normalizada) de las líneas con código de un archivo."""
    texto = repo.leer(ruta, MAX_BYTES)
    if not texto:
        return []
    limpio = sin_comentarios_ni_cadenas(texto, ruta.rsplit(".", 1)[-1])
    for patron in (ACCESOR, CONSTRUCTOR_DE_CAMPOS):
        limpio = patron.sub(lambda m: "\n" * m.group(0).count("\n"), limpio)      # se vacían conservando los saltos para no mover los números de línea
    salida = []
    for n, linea in enumerate(limpio.split("\n"), 1):
        if not linea.strip() or DECLARACION.match(linea):
            continue
        salida.append((n, re.sub(r"\s+", "", IDENTIFICADOR.sub("x", linea))))
    return salida


def analizar(repo: Repo) -> Dict[str, Any]:
    """`porcentaje` de líneas duplicadas, `lineas_duplicadas`, `lineas` analizadas y `bloques` (lista de `Hecho`, los más largos primero)."""
    archivos = [f for f in _fuentes(repo) if not ES_TEST.search(f)]
    lineas = {f: _lineas(repo, f) for f in archivos}
    ventanas: Dict[str, List[Tuple[str, int]]] = defaultdict(list)       # hash -> [(archivo, posición)]
    for f, ls in lineas.items():
        for i in range(len(ls) - VENTANA + 1):
            trozo = [t for _, t in ls[i: i + VENTANA]]
            contenido = "\n".join(trozo)
            if len(contenido) >= MIN_CARACTERES and len(set(trozo)) > 1:     # seis líneas idénticas seguidas son una tabla o una repetición, no una función copiada
                ventanas[hashlib.blake2b(contenido.encode("utf-8"), digest_size=8).hexdigest()].append((f, i))
    cubiertas: Dict[str, Set[int]] = defaultdict(set)         # archivo -> posiciones (índices en `lineas`) duplicadas
    otro_sitio: Dict[Tuple[str, int], Tuple[str, int]] = {}
    for sitios in ventanas.values():
        utiles: List[Tuple[str, int]] = []
        for f, i in sitios:
            if not utiles or utiles[-1][0] != f or i - utiles[-1][1] >= VENTANA:     # la misma ventana solapada consigo misma no cuenta
                utiles.append((f, i))
        if len(utiles) < 2:
            continue
        for k, (f, i) in enumerate(utiles):
            cubiertas[f].update(range(i, i + VENTANA))
            otro_sitio[(f, i)] = utiles[1] if k == 0 else utiles[0]
    bloques: List[Hecho] = []
    vistos: Set[frozenset] = set()                            # el par A→B y B→A es el mismo hallazgo: sale una vez
    for f, posiciones in cubiertas.items():
        orden = sorted(posiciones)
        ini = prev = orden[0]
        for p in orden[1:] + [-1]:
            if p == prev + 1:
                prev = p
                continue
            otro: Optional[Tuple[str, int]] = next((otro_sitio[(f, i)] for i in range(ini, prev + 1) if (f, i) in otro_sitio), None)
            donde = f"{otro[0]}:{lineas[otro[0]][otro[1]][0]}" if otro else ""
            par = frozenset((f"{f}:{lineas[f][ini][0]}", donde))
            if par not in vistos:
                vistos.add(par)
                bloques.append(Hecho("bloque-duplicado", f, lineas[f][ini][0], {"lineas": prev - ini + 1, "otro": donde}))
            ini = prev = p
    bloques.sort(key=lambda h: (-h.valores["lineas"], h.archivo, h.linea))
    total = sum(len(ls) for ls in lineas.values())
    duplicadas = sum(len(v) for v in cubiertas.values())
    return {"lineas": total, "lineas_duplicadas": duplicadas, "porcentaje": round(100 * duplicadas / total, 1) if total else 0.0, "bloques": bloques}
