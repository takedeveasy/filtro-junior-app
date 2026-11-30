"""Encaje de un CV con una oferta: cada requisito queda demostrado, nombrado o ausente, y el encaje es la media ponderada."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from ...nucleo import datos
from .afinidades import afines
from .requisitos import Requisito


@dataclass
class EvidenciaCV:
    """Lo que el CV dice de cada tecnología: la lee el módulo cv y la consume el módulo oferta."""

    niveles: Dict[str, str] = field(default_factory=dict)   # tecnología -> "demostrado" (línea de proyecto o experiencia) | "nombrado"
    lineas: Dict[str, str] = field(default_factory=dict)    # tecnología -> la línea de proyecto o experiencia donde aparece
    hay_secciones: bool = True                              # el CV tiene sección de proyecto o de experiencia
    repos: Dict[str, str] = field(default_factory=dict)     # tecnología -> repo propio donde está (verificada en el código)
    texto_lineas: List[str] = field(default_factory=list)   # las líneas de proyecto y experiencia, sin viñeta (para buscar la que responde a un requisito)
    nivel_ingles: int = 0                                   # nivel de inglés que dice el CV (A1=1 … C2=6); 0 si no dice ninguno


@dataclass
class Cobertura:
    tecnologia: str
    clase: str
    peso: float
    estado: str                # demostrado | nombrado | falta
    valor: float               # 1, 0,5 o 0
    por: Optional[str] = None  # tecnología demostrada que la cubre por implicación (Spring Boot -> Java)
    linea: str = ""            # línea del CV donde se demuestra
    requisito: str = ""        # la frase de la oferta que la pide
    alternativas: List[str] = field(default_factory=list)   # otras tecnologías que la oferta acepta en su lugar («Java o Kotlin»)
    repo: str = ""             # repo propio que demuestra la tecnología cuando el CV no la demuestra
    con: Optional[str] = None  # la alternativa que la cubre, si no es la primera que cita la oferta


MCER = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 6}
NIVEL_ALTO = re.compile(r"\b(?:fluido|fluent|avanzado|advanced|alto|high|profesional|professional)\b", re.I)
NIVEL_NATIVO = re.compile(r"\b(?:nativo|native|biling[uü]e)\b", re.I)


MENCION_INGLES = re.compile(r"\bingl[eé]s\b|\benglish\b", re.I)
# Un trozo de texto acaba en «·», «|», «;», punto, salto de línea o en una coma delante de otro idioma («Español nativo, Inglés B1»).
CORTE_DE_IDIOMA = re.compile(r"\s*[·|;•.\n]\s*|\s*,\s*(?=(?:espa[ñn]ol|spanish|ingl[eé]s|english|franc[eé]s|french|alem[aá]n|german|catal[aá]n|euskera|gallego|italiano|portugu[eé]s)\b)", re.I)


def fragmento_de_ingles(texto: str) -> str:
    """Solo los trozos del texto que hablan del inglés: el nivel de otro idioma («Español nativo») o de otra cosa («alto rendimiento») no es el del inglés."""
    return " ".join(t for t in CORTE_DE_IDIOMA.split(texto) if t and MENCION_INGLES.search(t))


def nivel_de_ingles(texto: str) -> int:
    """Nivel de inglés (A1=1 … C2=6) que dice un texto: la letra MCER más alta, o «fluido/avanzado» (C1) y «nativo» (C2); 0 si no dice ninguno."""
    niveles = [MCER[m.group(1).upper()] for m in re.finditer(r"\b([ABC][12])\b", texto, re.I)]
    if NIVEL_NATIVO.search(texto):
        niveles.append(6)
    if NIVEL_ALTO.search(texto):
        niveles.append(5)
    return max(niveles, default=0)


def basta_nombrar(tecnologia: str) -> bool:
    """Idiomas y metodologías: no se «demuestran» en un proyecto, basta con que aparezcan en el CV."""
    return tecnologia in datos.oferta()["basta_nombrar"]


def cubrir(requisito: Requisito, evidencia: EvidenciaCV) -> Cobertura:
    """Cobertura del requisito; si la oferta acepta alternativas («Java o Kotlin»), vale la que mejor cubre el CV."""
    mejor = _cubrir_una(requisito, requisito.tecnologia, evidencia)
    for alternativa in requisito.alternativas:
        otra = _cubrir_una(requisito, alternativa, evidencia)
        if otra.valor > mejor.valor:
            mejor = otra
    if mejor.tecnologia != requisito.tecnologia:
        mejor.con, mejor.tecnologia = mejor.tecnologia, requisito.tecnologia
    mejor.alternativas = list(requisito.alternativas)
    return mejor


def estados(requisito: Requisito, evidencia: EvidenciaCV) -> Dict[str, str]:
    """Estado en el CV de la tecnología del requisito y de cada alternativa, por separado."""
    return {t: _cubrir_una(requisito, t, evidencia).estado for t in [requisito.tecnologia, *requisito.alternativas]}


def _cubrir_una(requisito: Requisito, t: str, evidencia: EvidenciaCV) -> Cobertura:
    cfg = datos.oferta()
    peso = float(cfg["pesos"][requisito.clase])
    valores = cfg["valores"]
    nivel = evidencia.niveles.get(t)
    por = None
    # Si el CV demuestra una tecnología que implica a esta, queda demostrada.
    if nivel != "demostrado":
        for origen, nivel_origen in evidencia.niveles.items():
            if nivel_origen == "demostrado" and t in datos.implicaciones().get(origen, ()):
                nivel, por = "demostrado", origen
                break
    if nivel == "nombrado" and basta_nombrar(t):
        nivel = "demostrado"
        pedido = nivel_de_ingles(fragmento_de_ingles(requisito.linea)) if t == "Inglés" else 0
        if pedido and evidencia.nivel_ingles and evidencia.nivel_ingles < pedido:      # «inglés fluido» con un B1: lo nombra, no lo cubre
            nivel = "nombrado"
    repo = ""
    if nivel != "demostrado" and t in evidencia.repos:
        nivel, repo = "demostrado", evidencia.repos[t]
    estado = nivel or "falta"
    linea = evidencia.lineas.get(por or t, "") if estado == "demostrado" and not repo else ""
    valor = float(valores[estado])
    if estado == "falta" and datos.inteligencia()["puntua"]["afinidades"]:      # 2.6: lo que se parece a algo que tienes cuenta en parte, nunca más que «nombrado»
        parecida = afines([t], evidencia.niveles)
        if parecida:
            valor = min(float(parecida[0]["factor"]), float(valores["nombrado"]))
    return Cobertura(t, requisito.clase, peso, estado, valor, por, linea, requisito.linea, repo=repo)


def cobertura(requisitos: List[Requisito], evidencia: EvidenciaCV) -> List[Cobertura]:
    return [cubrir(r, evidencia) for r in requisitos]


def porcentaje(coberturas: List[Cobertura]) -> Optional[float]:
    """Encaje de 0 a 100: imprescindibles ×2, deseables y sin clasificar ×1. None si no hay requisitos."""
    total = sum(c.peso for c in coberturas)
    if not total:
        return None
    return 100 * sum(c.peso * c.valor for c in coberturas) / total
