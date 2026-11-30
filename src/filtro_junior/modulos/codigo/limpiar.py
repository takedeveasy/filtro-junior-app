"""Limpiador de código: deja el esqueleto de un archivo fuente para poder contar llaves, palabras clave y operadores sin que los
confundan un comentario o un literal de cadena.

Sustituye comentarios y cadenas por espacios **conservando los saltos de línea**, así los números de línea siguen valiendo.
No es un analizador de verdad (no entiende expresiones regulares de JS ni heredocs de PHP), pero cubre lo que se ve en un repo de junior.
"""

from __future__ import annotations

import re
import threading
from collections import OrderedDict
from dataclasses import dataclass, replace
from typing import Dict, Tuple

MAX_PROFUNDIDAD = 50      # plantillas de JS dentro de plantillas: más allá se da el resto del archivo por cadena en vez de desbordar la pila
ANTES_DE_REGEX = frozenset("(,=:[!&|?{};+-*%<>~^")
PALABRAS_ANTES_DE_REGEX = frozenset({"return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do"})


@dataclass(frozen=True)
class Familia:
    linea: Tuple[str, ...] = ()               # comentarios de línea
    bloque: Tuple[Tuple[str, str], ...] = ()  # comentarios de bloque (apertura, cierre)
    triples: Tuple[str, ...] = ()             # cadenas de varias líneas (""" y '''), con escapes
    comillas: str = "\"'"                     # cadenas de una línea, con escapes
    crudas: str = ""                          # cadenas de varias líneas sin escapes (` de Go)
    plantillas: str = ""                      # cadenas de varias líneas con ${} (` de JS)
    verbatim: bool = False                    # C#: @"..." y $@"..." con «""» como escape, y $"..." con expresiones entre llaves
    regex: bool = False                       # JS/TS: literales /.../ (pueden llevar «//», comillas o llaves dentro)
    anidados: bool = False                    # Kotlin, Swift y Rust: `/* a /* b */ c */` es un solo comentario
    crudas_hash: bool = False                 # Swift: #"..."#, ##"..."## y #"""..."""# (sin escapes; dentro caben comillas)
    caracteres: bool = False                  # Rust: `'x'` es un carácter, pero `'a` es un lifetime y no abre nada
    heredoc: bool = False                     # PHP: <<<FIN ... FIN; y <<<'FIN' ... FIN;


LLAVES = Familia(linea=("//",), bloque=(("/*", "*/"),))
CARACTER = re.compile(r"'(?:\\(?:u\{[0-9a-fA-F]+\}|x[0-9a-fA-F]{2}|.)|[^\\'\n])'")
CABECERA_HEREDOC = re.compile(r"<<<[ \t]*(['\"]?)(\w+)\1[ \t]*\r?\n")
FAMILIAS: Dict[str, Familia] = {
    "java": Familia(linea=("//",), bloque=(("/*", "*/"),), triples=('"""',)),
    "kotlin": Familia(linea=("//",), bloque=(("/*", "*/"),), triples=('"""',), anidados=True),
    "swift": Familia(linea=("//",), bloque=(("/*", "*/"),), triples=('"""',), anidados=True, crudas_hash=True),
    "rust": Familia(linea=("//",), bloque=(("/*", "*/"),), comillas='"', anidados=True, caracteres=True),
    "javascript": Familia(linea=("//",), bloque=(("/*", "*/"),), plantillas="`", regex=True),
    "typescript": Familia(linea=("//",), bloque=(("/*", "*/"),), plantillas="`", regex=True),
    "csharp": Familia(linea=("//",), bloque=(("/*", "*/"),), triples=('"""',), verbatim=True),
    "php": Familia(linea=("//", "#"), bloque=(("/*", "*/"),), heredoc=True),
    "dart": Familia(linea=("//",), bloque=(("/*", "*/"),), triples=('"""', "'''")),
    "go": Familia(linea=("//",), bloque=(("/*", "*/"),), crudas="`"),
    "python": Familia(linea=("#",), triples=('"""', "'''")),
}
ALIAS = {"js": "javascript", "jsx": "javascript", "vue": "javascript", "ts": "typescript", "tsx": "typescript", "cs": "csharp", "c#": "csharp",
         "kt": "kotlin", "py": "python", "rb": "python", "rs": "rust"}


def familia_de(lenguaje: str) -> Familia:
    clave = lenguaje.lower().lstrip(".")
    return FAMILIAS.get(ALIAS.get(clave, clave), LLAVES)


MAX_CARACTERES_EN_CACHE = 16_000_000      # entre el texto y su versión limpia: unos 30-60 MB como mucho; se descarta lo más antiguo
_cache: "OrderedDict[Tuple[Familia, str], str]" = OrderedDict()
_en_cache = 0
_candado = threading.Lock()


def sin_comentarios_ni_cadenas(texto: str, lenguaje: str) -> str:
    """El mismo texto, con comentarios y cadenas reemplazados por espacios y los saltos de línea intactos.

    Varios análisis (funciones, olores, duplicados, entrevista) limpian los mismos archivos: se recuerda lo último limpiado, acotado en tamaño."""
    global _en_cache
    fam = familia_de(lenguaje)
    clave = (fam, texto)
    with _candado:
        if clave in _cache:
            _cache.move_to_end(clave)
            return _cache[clave]
    limpio = _limpiar(texto, fam)
    peso = 2 * len(texto)
    if peso <= MAX_CARACTERES_EN_CACHE // 4:
        with _candado:
            if clave not in _cache:
                _cache[clave] = limpio
                _en_cache += peso
            while _en_cache > MAX_CARACTERES_EN_CACHE and _cache:
                (_, viejo), _resultado = _cache.popitem(last=False)
                _en_cache -= 2 * len(viejo)
    return limpio


def sin_cadenas(texto: str, lenguaje: str) -> str:
    """Como `sin_comentarios_ni_cadenas`, pero los comentarios de línea se quedan: un «//» o un «#» que sobrevive es un comentario
    de verdad y no uno dentro de un docstring o de una plantilla de JS. Sin caché: solo se pide cuando hace falta comprobarlo."""
    return _limpiar(texto, replace(familia_de(lenguaje), linea=()))


def _limpiar(texto: str, fam: Familia) -> str:
    n = len(texto)
    salida = list(texto)
    profundidad = 0
    # Solo se mira con detalle donde puede empezar algo; el resto del texto se salta de golpe (en C, no carácter a carácter).
    inicios = {c[0] for c in (*fam.linea, *(a for a, _ in fam.bloque), *fam.triples) if c} | set(fam.comillas) | set(fam.plantillas) | set(fam.crudas)
    if fam.verbatim:
        inicios |= {"@", "$"}
    if fam.regex:
        inicios.add("/")
    if fam.crudas_hash:
        inicios.add("#")
    if fam.caracteres:
        inicios.add("'")
    if fam.heredoc:
        inicios.add("<")
    proximo = re.compile("[" + re.escape("".join(sorted(inicios))) + "]") if inicios else None

    def borrar(a: int, b: int) -> None:
        for k in range(a, min(b, n)):
            if salida[k] not in "\r\n":
                salida[k] = " "

    def fin_con_escapes(i: int, cierre: str, una_linea: bool) -> int:
        """Posición justo después del cierre de una cadena que empieza en i (ya pasada la apertura)."""
        while i < n:
            c = texto[i]
            if c == "\\":
                i += 2
                continue
            if una_linea and c == "\n":
                return i
            if texto.startswith(cierre, i):
                return i + len(cierre)
            i += 1
        return n

    def fin_plantilla(i: int) -> int:
        """Plantilla de JS: dentro de ${ } hay código que puede tener sus propias llaves y plantillas."""
        nonlocal profundidad
        profundidad += 1
        try:
            if profundidad > MAX_PROFUNDIDAD:
                return n
            while i < n:
                c = texto[i]
                if c == "\\":
                    i += 2
                elif c == "`":
                    return i + 1
                elif texto.startswith("${", i):
                    i = fin_expresion(i + 2)
                else:
                    i += 1
            return n
        finally:
            profundidad -= 1

    def fin_interpolada(i: int) -> int:
        """C# `$"...{expresión}..."`: las llaves dobles son literales y una sola abre una expresión que puede llevar sus propias comillas."""
        while i < n:
            c = texto[i]
            if c == "\\":
                i += 2
            elif c == '"':
                return i + 1
            elif c == "\n":
                return i
            elif texto.startswith(("{{", "}}"), i):
                i += 2
            elif c == "{":
                i = fin_expresion(i + 1)
            else:
                i += 1
        return n

    def fin_regex(i: int) -> int:
        """Literal /.../ de JS que empieza en i (la barra de apertura); -1 si en realidad es una división."""
        k = i - 1
        while k >= 0 and salida[k] in " 	":
            k -= 1
        if k >= 0 and salida[k] not in ANTES_DE_REGEX and salida[k] != "\n":
            if not (salida[k].isalnum() or salida[k] in "_$"):
                return -1
            f = k
            while f >= 0 and (salida[f].isalnum() or salida[f] in "_$"):
                f -= 1
            if "".join(salida[f + 1:k + 1]) not in PALABRAS_ANTES_DE_REGEX:
                return -1
        j, clase = i + 1, False
        while j < n:
            c = texto[j]
            if c == "\n":
                return -1
            if c == "\\":
                j += 2
                continue
            if c == "[":
                clase = True
            elif c == "]":
                clase = False
            elif c == "/" and not clase:
                return j + 1
            j += 1
        return -1

    def fin_anidado(i: int, apertura: str, cierre: str) -> int:
        """Comentario de bloque que puede llevar otros dentro: acaba en el cierre que lo deja a nivel cero (o al final del archivo)."""
        marcas = re.compile(re.escape(apertura) + "|" + re.escape(cierre))
        nivel, k = 0, i
        while True:
            m = marcas.search(texto, k)
            if m is None:
                return n
            nivel += 1 if m.group(0) == apertura else -1
            k = m.end()
            if nivel == 0:
                return k

    def fin_cruda_con_hash(i: int) -> int:
        """Swift `#"..."#`: sin escapes y con tantas «#» al cerrar como al abrir. Devuelve i si el «#» no abre una cadena (`#if`, `#selector`)."""
        k = i
        while k < n and texto[k] == "#":
            k += 1
        almohadillas = "#" * (k - i)
        if texto.startswith('"""', k):
            cierre = '"""' + almohadillas
            fin = texto.find(cierre, k + 3)
            return n if fin < 0 else fin + len(cierre)
        if texto.startswith('"', k):
            cierre = '"' + almohadillas
            fin, salto = texto.find(cierre, k + 1), texto.find("\n", k + 1)
            if fin < 0 or 0 <= salto < fin:
                return n if salto < 0 else salto        # sin cierre en la línea: una cadena de una línea no sigue en la siguiente
            return fin + len(cierre)
        return i

    def fin_heredoc(i: int) -> int:
        """PHP `<<<FIN` o `<<<'FIN'`: hasta la línea que empieza (con sangría o sin ella) por el identificador. Devuelve i si no es un heredoc."""
        cabecera = CABECERA_HEREDOC.match(texto, i)
        if cabecera is None:
            return i
        cierre = re.compile(r"^[ \t]*" + re.escape(cabecera.group(2)) + r"\b", re.M).search(texto, cabecera.end())
        return n if cierre is None else cierre.end()

    def fin_expresion(i: int) -> int:
        nivel = 1
        while i < n and nivel:
            c = texto[i]
            if c == "`":
                i = fin_plantilla(i + 1)
                continue
            if c in "\"'":
                i = fin_con_escapes(i + 1, c, True)
                continue
            nivel += (c == "{") - (c == "}")
            i += 1
        return i

    i = 0
    while i < n:
        if proximo is None:
            break
        hallado = proximo.search(texto, i)
        if hallado is None:
            break
        i = hallado.start()
        if fam.regex and texto[i] == "/" and not texto.startswith(("//", "/*"), i):
            j = fin_regex(i)
            if j > 0:
                borrar(i, j)
                i = j
            else:
                i += 1
            continue
        if any(texto.startswith(m, i) for m in fam.linea):
            j = texto.find("\n", i)
            j = n if j < 0 else j
            borrar(i, j)
            i = j
            continue
        bloque = next(((a, c) for a, c in fam.bloque if texto.startswith(a, i)), None)
        if bloque:
            if fam.anidados:
                j = fin_anidado(i, *bloque)
            else:
                j = texto.find(bloque[1], i + len(bloque[0]))
                j = n if j < 0 else j + len(bloque[1])
            borrar(i, j)
            i = j
            continue
        triple = next((t for t in fam.triples if texto.startswith(t, i)), None)
        if triple:
            j = fin_con_escapes(i + 3, triple, False)
            borrar(i, j)
            i = j
            continue
        c = texto[i]
        if fam.crudas_hash and c == "#":
            j = fin_cruda_con_hash(i)
            if j > i:
                borrar(i, j)
            i = max(j, i + 1)
            continue
        if fam.caracteres and c == "'":
            literal = CARACTER.match(texto, i)
            if literal:
                borrar(i, literal.end())
                i = literal.end()
            else:
                i += 1          # un lifetime (`'a`, `'static`): no es una cadena
            continue
        if fam.heredoc and c == "<":
            j = fin_heredoc(i)
            if j > i:
                borrar(i, j)
            i = max(j, i + 1)
            continue
        if fam.verbatim and c == "$" and texto.startswith('"', i + 1):
            j = fin_interpolada(i + 2)
            borrar(i, j)
            i = j
            continue
        if fam.verbatim and ((c == "@" and texto.startswith('"', i + 1)) or (c == "$" and texto.startswith('@"', i + 1))):
            ini = texto.index('"', i)
            j = ini + 1
            while j < n:
                if texto[j] == '"':
                    if texto.startswith('""', j):
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            borrar(i, j)
            i = j
            continue
        if c in fam.plantillas and c:
            j = fin_plantilla(i + 1)
            borrar(i, j)
            i = j
            continue
        if c in fam.crudas and c:
            j = texto.find(c, i + 1)
            j = n if j < 0 else j + 1
            borrar(i, j)
            i = j
            continue
        if c in fam.comillas:
            j = fin_con_escapes(i + 1, c, True)
            borrar(i, j)
            i = j
            continue
        i += 1
    return "".join(salida)
