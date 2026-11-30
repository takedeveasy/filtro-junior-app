"""Clasificador entrenado de textos (vineta, titular, acerca, readme): regresión logística sobre rasgos con *hashing trick*.

El modelo es un JSON de pesos en `datos/modelo_<tipo>.json` generado una vez por `scripts/entrenar.py`; en el ordenador de la persona no hay IA,
ni red, ni dependencias, y el mismo texto da siempre la misma puntuación. `rasgos` es la ÚNICA función de rasgos: la importan el entrenamiento y la inferencia.
"""

from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from . import datos, vinetas

DIMENSION = 1 << 14
TIPOS = ("vineta", "titular", "acerca", "readme")
PALABRA = re.compile(r"[a-z0-9ñ]+")
SEPARADOR_FRASES = re.compile(r"[.,;:|·•!?()\n—–/]+")


def _plano(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn").lower()


@lru_cache(maxsize=1)
def _patron_rol() -> "re.Pattern[str]":
    return re.compile("|".join(f"(?:{_plano(r)})" for r in datos.lexico()["roles"]))


def _rol(plano: str) -> bool:
    """¿Nombra un rol («desarrolladora», «developer», «backend»…)? Lista en `datos/lexico.json` (`roles`)."""
    return bool(_patron_rol().search(plano))


@lru_cache(maxsize=1 << 16)
def _posicion(clave: str) -> int:
    """Posición estable (no depende de PYTHONHASHSEED) de un rasgo en el espacio de 2^14."""
    return int.from_bytes(hashlib.blake2b(clave.encode("utf-8"), digest_size=4).digest(), "big") % DIMENSION


def rasgos(texto: str, tipo: str = "") -> Dict[int, float]:
    """Unigramas y bigramas de palabras, trigramas de caracteres y los rasgos de las viñetas (verbo, cifra, tecnología, enlace, longitud).

    Con `tipo="titular"`, además «rol y tecnología» (ver abajo). En los demás tipos ese rasgo empeoraba el acierto en textos reales.
    """
    plano = _plano(texto)
    palabras = PALABRA.findall(plano)
    claves: List[str] = ["u:" + p for p in palabras] + [f"b:{a}_{b}" for a, b in zip(palabras, palabras[1:])]
    compacto = " ".join(palabras)
    claves += ["c:" + compacto[i:i + 3] for i in range(len(compacto) - 2)]
    v = vinetas.analizar(texto)
    claves += [nombre for nombre, activo in (("f:verbo", v.verbo), ("f:cifra", v.cifra), ("f:tecnologia", v.tecnologias), ("f:enlace", v.enlace or v.decision)) if activo]
    claves.append("f:largo" + str(min(len(texto) // 40, 8)))
    # Un modelo lineal no aprende «rol Y tecnología» con palabras sueltas, y es justo la regla del titular 2: se le da hecho.
    # El número de tecnologías va por tramos: 5 o más sin nada más suele ser relleno.
    n = len(v.tecnologias)
    rol = tipo == "titular" and _rol(plano)
    if tipo == "titular":
        claves.append("f:tec" + ("0" if n == 0 else "1" if n == 1 else "2-4" if n <= 4 else "5+"))
    if rol:
        claves.append("f:rol")
        if n:
            claves.append("f:rol_tec" + ("" if n <= 4 else "_relleno"))
    if tipo == "vineta" and len(palabras) >= 5:      # relleno de palabras clave: «python python python…» tiene pocas palabras distintas
        claves.append("f:diversidad" + str(min(int(len(set(palabras)) / len(palabras) * 5), 4)))
    salida: Dict[int, float] = {}
    for clave in claves:
        k = _posicion(clave)
        salida[k] = salida.get(k, 0.0) + 1.0
    norma = math.sqrt(sum(x * x for x in salida.values())) or 1.0
    return {k: x / norma for k, x in salida.items()}


def sigmoide(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z)) if z >= 0 else math.exp(z) / (1.0 + math.exp(z))


def puntuacion_cruda(modelo: Dict[str, Any], texto: str) -> float:
    pesos = modelo["pesos"]
    z = modelo["sesgo"] + sum(pesos.get(str(k), 0.0) * x for k, x in rasgos(texto, modelo.get("tipo", "")).items())
    return sigmoide(z)


@lru_cache(maxsize=None)
def _modelo(tipo: str) -> Optional[Dict[str, Any]]:
    """El modelo de `tipo`, o None si falta o está estropeado (JSON roto, sin pesos…): el clasificador va en sombra y no debe tumbar nada."""
    try:
        modelo = datos.cargar("modelo_" + tipo)
    except (FileNotFoundError, OSError, ValueError):
        return None
    if not isinstance(modelo, dict) or not isinstance(modelo.get("pesos"), dict) or not isinstance(modelo.get("sesgo"), (int, float)):
        return None
    return modelo


@lru_cache(maxsize=None)
def _frases(tipo: str) -> Tuple[str, ...]:
    """La lista que sacó `scripts/entrenar.py` del modelo de `tipo` (`datos/frases_que_restan.json`); vacía si no la hay."""
    try:
        lista = datos.cargar("frases_que_restan").get(tipo, [])
    except (FileNotFoundError, OSError, ValueError, AttributeError):
        return ()
    return tuple(f for f in lista if isinstance(f, str)) if isinstance(lista, list) else ()


def frases_que_restan(tipo: str, texto: str) -> List[str]:
    """Las frases hechas que el modelo de `tipo` aprendió a penalizar y que aparecen en `texto` (3.6). Vacía si no hay lista."""
    lista = _frases(tipo)
    if not lista:
        return []
    ventana = datos.inteligencia()["clasificador"]["frases_contexto_palabras"]
    salida: List[str] = []
    for trozo in _trozos_con_posiciones(texto):    # como al entrenar: una frase no cruza un punto ni un «|»
        palabras = [p for p, _, _ in trozo]
        tramos = []
        for frase in lista:
            f = frase.split()
            tramos += [[i, i + len(f)] for i in range(len(palabras) - len(f) + 1) if palabras[i:i + len(f)] == f]
        unidos: List[List[int]] = []
        for ini, fin in sorted(tramos):                 # «busco nuevos» + «nuevos retos» -> «busco nuevos retos»
            if unidos and ini <= unidos[-1][1]:
                unidos[-1][1] = max(unidos[-1][1], fin)
            else:
                unidos.append([ini, fin])
        for ini, fin in unidos:
            if _con_algo_concreto(texto, trozo, ini, fin, ventana):
                continue
            frase = texto[trozo[ini][1]:trozo[fin - 1][2]].lower()    # con sus tildes: «búsqueda activa», no «busqueda activa»
            if frase not in salida:
                salida.append(frase)
    return salida


def _trozos_con_posiciones(texto: str) -> List[List[Tuple[str, int, int]]]:
    """Las palabras normalizadas de cada frase (como `SEPARADOR_FRASES.split(_plano(texto))`) con su inicio y fin en el texto original."""
    plano: List[str] = []
    origen: List[int] = []
    for i, c in enumerate(texto):
        for d in _plano(c):
            plano.append(d)
            origen.append(i)
    plano_txt = "".join(plano)
    trozos: List[List[Tuple[str, int, int]]] = []
    inicio = 0
    for corte in [*SEPARADOR_FRASES.finditer(plano_txt), None]:
        fin = corte.start() if corte else len(plano_txt)
        trozos.append([(m.group(), origen[m.start()], origen[m.end() - 1] + 1)
                       for m in PALABRA.finditer(plano_txt, inicio, fin)])
        if corte:
            inicio = corte.end()
    return trozos


def _con_algo_concreto(texto: str, trozo: List[Tuple[str, int, int]], ini: int, fin: int, ventana: int) -> bool:
    """Cierto si tras la frase, en la misma frase y a pocas palabras, viene una tecnología, una cifra o un nombre propio:
    «resolver problemas de rendimiento con SQL» o «nuevos retos técnicos en Java» ya no son frases vacías."""
    siguientes = trozo[fin:fin + ventana]
    if not siguientes:
        return False
    if any(any(ch.isdigit() for ch in p) for p, _, _ in siguientes):
        return True
    if datos.encontrar_tecnologias(texto[siguientes[0][1]:siguientes[-1][2]]):
        return True
    frase_en_mayusculas = all(texto[a].isupper() for _, a, _ in trozo[ini:fin])    # «Busco Nuevos Retos»: el titular va todo en mayúsculas
    return not frase_en_mayusculas and any(texto[a].isupper() and z - a > 1 for _, a, z in siguientes)    # «I» no es un nombre propio


def puntuar(tipo: str, texto: str) -> Optional[float]:
    """Probabilidad (0 a 1, 2 decimales) de que el texto sea «bueno», o None si todavía no hay modelo de ese tipo."""
    modelo = _modelo(tipo)
    if modelo is None:
        return None
    return round(puntuacion_cruda(modelo, texto[: datos.inteligencia()["clasificador"]["max_caracteres"]]), 2)
