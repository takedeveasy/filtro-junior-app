"""BM25 clásico (k1 = 1,5; b = 0,75) para encontrar, entre las líneas de un CV, la que mejor responde a un requisito de una oferta.

Los tokens van sin tildes ni mayúsculas y sin palabras vacías; cada tecnología (`datos.encontrar_tecnologias`) cuenta como un único token,
así «React.js» y «react» son lo mismo. Solo biblioteca estándar. Ajustes y textos: `datos/inteligencia.json` (clave `bm25`).
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

from . import datos

PALABRA = re.compile(r"[a-z0-9ñ]+")


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn").lower()


@lru_cache(maxsize=None)
def _vacias() -> FrozenSet[str]:
    return frozenset(_sin_tildes(p) for p in datos.lexico()["palabras_vacias"])


def tokens(texto: str) -> List[str]:
    """Palabras normalizadas más un token `tec:<nombre>` por cada tecnología reconocida."""
    vacias = _vacias()
    salida = [t for t in PALABRA.findall(_sin_tildes(texto)) if len(t) > 1 and t not in vacias]
    salida += ["tec:" + _sin_tildes(t) for t in datos.encontrar_tecnologias(texto)]
    return salida


class Indice:
    """BM25 sobre una lista de documentos (las líneas del CV)."""

    def __init__(self, documentos: Sequence[str], k1: Optional[float] = None, b: Optional[float] = None) -> None:
        ajustes = datos.inteligencia()["bm25"]
        self.k1 = ajustes["k1"] if k1 is None else k1
        self.b = ajustes["b"] if b is None else b
        self.documentos = list(documentos)
        self.frecuencias = [Counter(tokens(d)) for d in self.documentos]
        self.longitudes = [sum(f.values()) for f in self.frecuencias]
        self.media = (sum(self.longitudes) / len(self.longitudes)) if self.longitudes else 0.0
        self.df: Counter = Counter()
        for f in self.frecuencias:
            self.df.update(f.keys())

    def idf(self, termino: str) -> float:
        n, df = max(len(self.documentos), datos.inteligencia()["bm25"]["coleccion_minima"]), self.df.get(termino, 0)     # un CV tiene pocas líneas: sin suelo el idf se hunde
        return math.log(1 + (n - df + 0.5) / (df + 0.5))

    def puntuar(self, consulta: str) -> List[float]:
        """Puntuación BM25 de la consulta contra cada documento."""
        idfs = {t: self.idf(t) for t in set(tokens(consulta))}      # una vez por término, no por término y línea
        salida: List[float] = []
        for f, largo in zip(self.frecuencias, self.longitudes):
            total = 0.0
            norma = 1 - self.b + self.b * (largo / self.media if self.media else 1)
            for t, idf in idfs.items():
                tf = f.get(t, 0)
                if tf:
                    total += idf * tf * (self.k1 + 1) / (tf + self.k1 * norma)
            salida.append(total)
        return salida


def mejor_linea(consulta: str, indice: Indice, obligatorios: Sequence[str] = ()) -> Optional[Tuple[str, float]]:
    """(línea, puntuación) de la que mejor responde, o None si ninguna llega al umbral.
    Con `obligatorios` (tecnologías), solo compiten las líneas que nombran alguna: BM25 elige entre ellas, no inventa una respuesta."""
    if not indice.documentos:
        return None
    puntos = indice.puntuar(consulta)
    pedidos = {"tec:" + _sin_tildes(t) for t in obligatorios}
    candidatas = [i for i in range(len(puntos)) if not pedidos or pedidos & indice.frecuencias[i].keys()]
    if not candidatas:
        return None
    mejor = max(candidatas, key=lambda i: (puntos[i], -i))
    if puntos[mejor] < datos.inteligencia()["bm25"]["umbral"]:
        return None
    return indice.documentos[mejor], round(puntos[mejor], 2)


def mejores_lineas(requisitos: Sequence[Any], lineas: Sequence[str]) -> List[Dict[str, Any]]:
    """Para cada requisito (con `.tecnologia` y `.linea`), la línea del CV que mejor lo responde. `linea` es None si no hay ninguna."""
    indice = Indice(lineas)
    salida = []
    for r in requisitos:
        consulta = f"{r.tecnologia} {r.linea}"
        m = mejor_linea(consulta, indice, [r.tecnologia] + list(getattr(r, "alternativas", [])))
        salida.append({"tecnologia": r.tecnologia, "linea": m[0] if m else None, "puntuacion": m[1] if m else 0.0})
    return salida
