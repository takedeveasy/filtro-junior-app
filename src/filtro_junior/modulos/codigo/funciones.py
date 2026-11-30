"""Métricas por función: dónde empieza, cuántas líneas tiene, cuántos caminos distintos recorre, cuántos parámetros recibe y cuánto se anida.

Python se mide con `ast`; el resto, sobre el texto sin comentarios ni cadenas (limpiar.py) contando llaves. Las líneas se cuentan igual que
siempre (sangría en Python, llaves en el resto) para que lo que ya detectaba la entrevista no cambie.
"""

from __future__ import annotations

import ast
import re
from bisect import bisect_left
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .limpiar import sin_comentarios_ni_cadenas

PARAMETROS = r"\((?:[^;(){}]|\([^()]*\)|\{[^{}]*\})*\)"          # un nivel de paréntesis o llaves dentro: `b = array(1, 2)`, `{ p, q }`
FUNCION_LLAVES = re.compile(r"^[ \t]*(?:@\w+(?:\([^()\n]*\))?[ \t]+)*(?:(?:public|private|protected|static|final|async|export|default|override|suspend|fun|function)\s+)*"
                            r"(?:[\w<>\[\],?]+[ \t]+)*(\w+)\s*(?:<[^<>(){};]*>)?\s*" + PARAMETROS +
                            r"(?:\s*->\s*[\w<>\[\]?., ]+|\s+[\w.*\[\]]+|\s+\([\w.*\[\], ]+\))?"       # retorno de Go y Swift: `) int {`, `) (int, error) {`, `) -> Int {`
                            r"\s*(?::\s*[\w<>\[\]|, ?]+)?\s*(?:throws [\w., ]+)?\s*\{", re.M)
FLECHA = re.compile(r"^[ \t]*(?:export\s+)?(?:const|let)\s+(\w+)\s*(?::[^=\n]+)?=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*(?::\s*[\w<>\[\]| ]+)?\s*=>\s*\{", re.M)
DEF_PY = re.compile(r"^([ \t]*)(?:async\s+)?def\s+(\w+)\s*\(", re.M)
PALABRAS_RESERVADAS = {"if", "for", "while", "switch", "catch", "return", "else", "do", "try", "synchronized", "function", "new"}
RAMAS = re.compile(r"\b(?:if|for|foreach|while|case|catch)\b|&&|\|\||\s\?\s")
RAMAS_PY = re.compile(r"\b(?:if|elif|for|while|except|and|or)\b")


@dataclass
class Funcion:
    nombre: str
    archivo: str
    linea: int
    lineas: int
    complejidad: int
    parametros: int
    anidamiento: int


def _saltos(texto: str) -> List[int]:
    """Posiciones de todos los saltos de línea, para localizar una línea con una búsqueda binaria en vez de contar desde el principio cada vez."""
    return [m.start() for m in re.finditer("\n", texto)]


def _linea_de(saltos: List[int], pos: int) -> int:
    return bisect_left(saltos, pos) + 1


def _emparejar_llaves(texto: str) -> Dict[int, Tuple[int, int]]:
    """Para cada «{»: (posición de su «}», nivel máximo de llaves que contiene, contándose a sí misma). Una llave sin cerrar acaba en el final del texto."""
    cierre: Dict[int, Tuple[int, int]] = {}
    pila: List[List[int]] = []
    for m in re.finditer(r"[{}]", texto):
        if m.group() == "{":
            pila.append([m.start(), 1])
        elif pila:
            abre, altura = pila.pop()
            cierre[abre] = (m.start(), altura)
            if pila:
                pila[-1][1] = max(pila[-1][1], altura + 1)
    while pila:
        abre, altura = pila.pop()
        cierre[abre] = (len(texto), altura)
        if pila:
            pila[-1][1] = max(pila[-1][1], altura + 1)
    return cierre


# ---------------------------------------------------------------------------
# Python
def _fin_por_sangria(lineas: List[str], inicio: int, sangria: int) -> int:
    fin = inicio
    for i in range(inicio, len(lineas)):
        ln = lineas[i]
        if ln.strip() and len(ln) - len(ln.lstrip()) <= sangria and not ln.lstrip().startswith((")", "]", "#", "@")):
            break
        fin = i + 1
    return fin


NODOS_DE_RAMA = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.AsyncWith, ast.IfExp, ast.comprehension, ast.Assert)
NODOS_DE_NIVEL = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith)


def _anidamiento_py(nodo: ast.AST, nivel: int = 0) -> int:
    maximo = nivel
    for hijo in ast.iter_child_nodes(nodo):
        maximo = max(maximo, _anidamiento_py(hijo, nivel + 1 if isinstance(hijo, NODOS_DE_NIVEL) else nivel))
    return maximo


def _metricas_ast(texto: str) -> Dict[Tuple[str, int], Tuple[int, int, int]]:
    """(nombre, línea) -> (complejidad, parámetros, anidamiento). Vacío si el código no es Python válido."""
    try:
        arbol = ast.parse(texto)
    except (SyntaxError, ValueError, RecursionError):
        return {}
    salida: Dict[Tuple[str, int], Tuple[int, int, int]] = {}
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        c = 1
        for hijo in ast.walk(nodo):
            if isinstance(hijo, NODOS_DE_RAMA):
                c += 1
            elif isinstance(hijo, ast.BoolOp):
                c += len(hijo.values) - 1
            elif type(hijo).__name__ == "match_case":      # `match` solo existe desde Python 3.10
                c += 1
        a = nodo.args
        parametros = len(a.posonlyargs) + len(a.args) + len(a.kwonlyargs) + (a.vararg is not None) + (a.kwarg is not None)
        if nodo.args.args and nodo.args.args[0].arg in ("self", "cls"):
            parametros -= 1
        salida[(nodo.name, nodo.lineno)] = (c, parametros, _anidamiento_py(nodo))
    return salida


def _python(ruta: str, texto: str) -> List[Funcion]:
    limpio = sin_comentarios_ni_cadenas(texto, "python")
    lineas = limpio.split("\n")
    por_ast = _metricas_ast(texto)
    saltos = _saltos(limpio)
    salida: List[Funcion] = []
    for m in DEF_PY.finditer(limpio):
        sangria, nombre = len(m.group(1).expandtabs()), m.group(2)
        inicio = _linea_de(saltos, m.start())
        fin = _fin_por_sangria(lineas, inicio, sangria)
        if (nombre, inicio) in por_ast:
            complejidad, parametros, anidamiento = por_ast[(nombre, inicio)]
        else:       # Python 2 o sintaxis rota: se estima sobre el cuerpo
            cuerpo = "\n".join(lineas[inicio:fin])
            complejidad, parametros, anidamiento = 1 + len(RAMAS_PY.findall(cuerpo)), 0, 0
        salida.append(Funcion(nombre, ruta, inicio, fin - inicio + 1, complejidad, parametros, anidamiento))
    return salida


# ---------------------------------------------------------------------------
# Lenguajes con llaves
def _parametros(texto: str) -> int:
    """Parámetros de una declaración: lo que hay entre el primer paréntesis y su cierre, separado por comas de primer nivel."""
    a = texto.find("(")
    if a < 0:
        return 0
    nivel, partes, actual = 0, [], ""
    for c in texto[a + 1:]:
        if c in "(<[{":
            nivel += 1
        elif c in ")>]}":
            if nivel == 0:
                break
            nivel -= 1
        if c == "," and nivel == 0:
            partes.append(actual)
            actual = ""
        else:
            actual += c
    partes.append(actual)
    return len([p for p in partes if p.strip()])


def _llaves(ruta: str, texto: str, lenguaje: str) -> List[Funcion]:
    limpio = sin_comentarios_ni_cadenas(texto, lenguaje)
    saltos = _saltos(limpio)
    cierres = _emparejar_llaves(limpio)
    ramas = [m.start() for m in RAMAS.finditer(limpio)]
    salida: List[Funcion] = []
    for rx in (FUNCION_LLAVES, FLECHA):
        for m in rx.finditer(limpio):
            nombre = m.group(1)
            if nombre in PALABRAS_RESERVADAS or re.search(r"\brecord\s+" + re.escape(nombre) + r"\s*(?:<[^<>]*>)?\s*\(", m.group(0)):      # un record no es una función: sus parámetros son sus campos
                continue
            i, maximo = cierres[m.end() - 1]
            inicio = _linea_de(saltos, m.start() + len(m.group(0)) - len(m.group(0).lstrip()))     # los comentarios borrados dejan líneas en blanco delante
            caminos = bisect_left(ramas, i) - bisect_left(ramas, m.end())
            salida.append(Funcion(nombre, ruta, inicio, _linea_de(saltos, i) - inicio + 1, 1 + caminos, _parametros(m.group(0)) or int(rx is FLECHA and "(" not in m.group(0)), maximo - 1))
    return salida


def funciones(ruta: str, texto: str) -> List[Funcion]:
    """Todas las funciones de un archivo con sus métricas. El lenguaje sale de la extensión."""
    extension = ruta.rsplit(".", 1)[-1].lower() if "." in ruta else ""
    if extension == "py":
        return _python(ruta, texto)
    return _llaves(ruta, texto, extension)
