"""Olores sencillos que un tech lead nota al hojear el código: números mágicos, nombres de una letra, código comentado, `catch` vacíos y
controladores que hablan con la base de datos sin pasar por un servicio.

Cada detector devuelve `Hecho`s con archivo y línea. Ninguno puntúa por sí solo (ver `datos/inteligencia.json`, interruptor `puntua.codigo`).
"""

from __future__ import annotations

import re
from typing import Dict, List

from ...nucleo import datos
from ..entrevista.codigo import CAPTURA_VACIA
from ..repo.repo import Repo
from .fuentes import ES_TEST, MAX_BYTES, _fuentes, _linea_de
from .hechos import Hecho
from .limpiar import sin_cadenas, sin_comentarios_ni_cadenas

NUMERO = re.compile(r"(?<![\w.$#\"'])(\d+(?:\.\d+)?)(?![\w.]|\s*:\s*\n)")
DECLARA_CONSTANTE = re.compile(r"^\s*(?:(?:public|private|protected|internal|static|final|const|readonly|val|var|let)\s+)*[A-Z][A-Z0-9_]{2,}\s*(?::[^=]+)?=|"
                               r"\b(?:const|final|static\s+final|readonly)\b|\benum\b|^\s*@|^\s*[A-Z][A-Z0-9_]+\s*[,;]?\s*$", re.M)
INDICE = re.compile(r"\[\s*\d+\s*\]")
UNA_LETRA = re.compile(r"\b(?:int|long|double|float|short|byte|boolean|char|String|var|val|let|const|auto|decimal|bool)\s+([A-Za-z])\s*[=;:]")
UNA_LETRA_PY = re.compile(r"^\s*([A-Za-z])\s*(?::[^=]+)?=(?!=)")
LETRAS_PERMITIDAS = set("ijkxye")
TIPO_GENERICO_PY = re.compile(r"=\s*(?:typing\.)?(?:TypeVar|ParamSpec|TypeVarTuple|NewType)\(")
BUCLE = re.compile(r"\b(?:for|foreach|while)\b")
PARECE_CODIGO = re.compile(r"[;{})]\s*$|^\s*(?:def|class|import|print|console\.|self\.|this\.|var|let|const)\b|[\w\]]\s*=\s*\S+")
# «for each user we…», «if the token expires, retry», «return the list sorted»: prosa que empieza como código. Con estas palabras hace
# falta además un signo de código (paréntesis, llaves, «:» al final) o ser muy corta («else», «return total»).
EMPIEZA_COMO_CONTROL = re.compile(r"^\s*(?:if|else|elif|for|while|return)\b(.*)$")
SIGNO_DE_CODIGO = re.compile(r"[(){}\[\]]|:\s*$")
COMENTARIO_LLAVES = re.compile(r"^\s*//\s?(.*)$")
COMENTARIO_ALMOHADILLA = re.compile(r"^\s*#\s?(.*)$")
CONTROLADOR = re.compile(r"@RestController\b|@Controller\b|\bclass\s+(\w*Controller)\b|\[ApiController\]")
ACCESO_A_DATOS = re.compile(r"\b([A-Z]\w*(?:Repository|Repo)|(?:[A-Z]\w*)?DbContext)\b")
CAPAS_DE_BACK = ("web-back", "web-full")
MAX_POR_TIPO = 40
# Formas de «catch vacío» que el detector de la entrevista no ve: C# sin paréntesis, Kotlin, PHP y promesas de JS.
CAPTURAS_VACIAS_EXTRA = [
    re.compile(r"catch\s*\{\s*\}"),
    re.compile(r"catch\s*\(\s*\w+\s*:\s*[\w.]+\s*\)\s*\{\s*\}"),
    re.compile(r"catch\s*\(\s*[\w\|]+\s+\$\w+\s*\)\s*\{\s*\}"),
    re.compile(r"\.catch\s*\(\s*\(\s*\w*\s*\)\s*=>\s*\{\s*\}\s*\)"),
]


def _sin_tests(repo: Repo) -> List[str]:
    return [f for f in _fuentes(repo) if not ES_TEST.search(f)]


def numeros_magicos(repo: Repo) -> List[Hecho]:
    """Un hecho por archivo con tres o más literales numéricos sueltos (distintos de los habituales: 0, 1, 2, 100, códigos HTTP y puertos) fuera de constantes y enums."""
    salida: List[Hecho] = []
    permitidos = {float(n) for n in datos.inteligencia()["codigo"]["numeros_permitidos"]}      # 0, 1, 2, 100, códigos HTTP y puertos habituales
    for ruta in _sin_tests(repo):
        texto = repo.leer(ruta, MAX_BYTES)
        if not texto:
            continue
        cantidad, primera = 0, 0
        for n, linea in enumerate(sin_comentarios_ni_cadenas(texto, ruta.rsplit(".", 1)[-1]).split("\n"), 1):
            if DECLARA_CONSTANTE.search(linea):
                continue
            linea = INDICE.sub("", linea)
            for m in NUMERO.finditer(linea):
                if float(m.group(1)) in permitidos:
                    continue
                cantidad += 1
                primera = primera or n
        if cantidad >= 3:
            salida.append(Hecho("numeros-magicos", ruta, primera, {"cantidad": cantidad}))
    salida.sort(key=lambda h: (-h.valores["cantidad"], h.archivo))
    return salida


def nombres_de_una_letra(repo: Repo) -> List[Hecho]:
    """Variables declaradas con una sola letra fuera de bucles. `i`, `j`, `k`, `x`, `y` y `e` (del `catch`) se permiten."""
    salida: List[Hecho] = []
    for ruta in _sin_tests(repo):
        texto = repo.leer(ruta, MAX_BYTES)
        if not texto:
            continue
        lenguaje = ruta.rsplit(".", 1)[-1]
        patron = UNA_LETRA_PY if lenguaje == "py" else UNA_LETRA
        abiertos = 0                                    # paréntesis sin cerrar: `a=1` dentro de una llamada es un kwarg, no una variable
        for n, linea in enumerate(sin_comentarios_ni_cadenas(texto, lenguaje).split("\n"), 1):
            dentro, abiertos = abiertos > 0, max(0, abiertos + sum(linea.count(c) for c in "([{") - sum(linea.count(c) for c in ")]}"))
            if BUCLE.search(linea) or (lenguaje == "py" and dentro):
                continue
            m = patron.search(linea)
            if m and lenguaje == "py" and (m.group(1).isupper() or TIPO_GENERICO_PY.search(linea)):
                continue                                # `T = TypeVar("T")` y las constantes en mayúscula
            if m and m.group(1).lower() not in LETRAS_PERMITIDAS:
                salida.append(Hecho("nombre-de-una-letra", ruta, n, {"nombre": m.group(1)}))
    return salida[:MAX_POR_TIPO]


def codigo_comentado(repo: Repo) -> List[Hecho]:
    """Bloques de tres o más líneas seguidas comentadas que parecen código y no frases."""
    salida: List[Hecho] = []
    for ruta in _sin_tests(repo):
        texto = repo.leer(ruta, MAX_BYTES)
        if not texto:
            continue
        ext = ruta.rsplit(".", 1)[-1].lower()
        marca = COMENTARIO_ALMOHADILLA if ext in ("py", "rb") else COMENTARIO_LLAVES
        racha, inicio = 0, 0
        cadenas: List[str] = []
        for n, linea in enumerate(texto.split("\n") + [""], 1):
            m = marca.match(linea)
            if m and m.group(1).strip() and _parece_codigo(m.group(1)) and not re.match(r"^(?:TODO|FIXME|NOTE|NOTA|https?:)", m.group(1).strip()):
                cadenas = cadenas or sin_cadenas(texto, ext).split("\n")
                if marca.match(cadenas[n - 1]):         # el «//» o el «#» no está dentro de un docstring ni de una plantilla
                    racha, inicio = racha + 1, inicio or n
                    continue
            if racha >= 3:
                salida.append(Hecho("codigo-comentado", ruta, inicio, {"lineas": racha}))
            racha, inicio = 0, 0
    return salida[:MAX_POR_TIPO]


def _parece_codigo(comentario: str) -> bool:
    control = EMPIEZA_COMO_CONTROL.match(comentario)
    if control:
        return bool(SIGNO_DE_CODIGO.search(comentario) or re.search(r";\s*$", comentario) or len(control.group(1).split()) <= 1)
    return bool(PARECE_CODIGO.search(comentario))


def capturas_vacias(repo: Repo) -> List[Hecho]:
    """`catch` que se traga el error sin hacer nada."""
    salida: List[Hecho] = []
    for ruta in _sin_tests(repo):
        texto = repo.leer(ruta, MAX_BYTES)
        if not texto:
            continue
        limpio = sin_comentarios_ni_cadenas(texto, ruta.rsplit(".", 1)[-1])     # un `catch (e) {}` dentro de un comentario o de un texto no cuenta; `{ /* ignorar */ }` sí
        lineas = set()
        for rx in CAPTURA_VACIA + CAPTURAS_VACIAS_EXTRA:
            for m in rx.finditer(limpio):
                linea = _linea_de(limpio, m.start())
                if linea not in lineas:
                    lineas.add(linea)
                    salida.append(Hecho("captura-vacia", ruta, linea, {}))
    return salida[:MAX_POR_TIPO]


def capas_saltadas(repo: Repo) -> List[Hecho]:
    """Controladores que usan un repositorio o el contexto de datos directamente. Solo en proyectos de back."""
    if repo.clase not in CAPAS_DE_BACK:
        return []
    salida: List[Hecho] = []
    for ruta in _sin_tests(repo):
        texto = repo.leer(ruta, MAX_BYTES)
        controlador = CONTROLADOR.search(texto) if texto else None
        if not controlador:
            continue
        limpio = sin_comentarios_ni_cadenas(texto, ruta.rsplit(".", 1)[-1])
        acceso = next((a for a in ACCESO_A_DATOS.finditer(limpio) if not re.search(r"\bclass\s+" + re.escape(a.group(1)) + r"\b", limpio)), None)
        if acceso:
            nombre = re.search(r"\bclass\s+(\w+)", limpio)
            salida.append(Hecho("capa-saltada", ruta, _linea_de(limpio, acceso.start()),
                                {"controlador": nombre.group(1) if nombre else ruta.rsplit("/", 1)[-1], "acceso": acceso.group(1)}))
    return salida[:MAX_POR_TIPO]


def analizar(repo: Repo) -> Dict[str, List[Hecho]]:
    return {"numeros_magicos": numeros_magicos(repo), "nombres_de_una_letra": nombres_de_una_letra(repo), "codigo_comentado": codigo_comentado(repo),
            "capturas_vacias": capturas_vacias(repo), "capas_saltadas": capas_saltadas(repo)}
