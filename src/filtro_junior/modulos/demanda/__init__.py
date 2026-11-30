"""Módulo demanda: el mapa de tus ofertas guardadas. Qué tecnologías se repiten, cuáles ya demuestras y qué aprender primero.

No puntúa: devuelve un `Informe` sin nota (`nota = -1`). El plan usa este mismo recuento para agrupar las tareas de las ofertas
(«Docker · lo piden 3 de tus 4 ofertas»): no hay dos formas de contar.
"""

from __future__ import annotations

import re
import statistics
import unicodedata
from datetime import datetime
from functools import lru_cache
from typing import Any, Dict, List, Optional, Pattern, Tuple

from ... import __version__
from ...nucleo import datos
from ...nucleo.modelo import Informe
from ...nucleo.textos import plural
from ..oferta import analizar as analizar_oferta
from ..oferta import id_de
from ..oferta.encaje import EvidenciaCV, basta_nombrar

MODULO = "demanda"
ORDEN_ESTADO = {"demostrado": 2, "nombrado": 1, "falta": 0, None: -1}


class ErrorDemanda(ValueError):
    """No hay ofertas suficientes para el mapa; el mensaje dice cuántas faltan y cómo conseguirlas."""


def minimo_ofertas() -> int:
    return int(datos.demanda()["minimo_ofertas"])


def mensaje_pocas(n: int, carpeta: str) -> str:
    return datos.demanda()["textos"]["pocas"].format(minimo=minimo_ofertas(), n=n, carpeta=carpeta)


# ---------------------------------------------------------------------------
# El recuento: lo comparten el mapa y el plan
def frase_pedida(piden: int, total: int) -> str:
    """«lo piden 3 de tus 4 ofertas»."""
    if total == 1:
        return "lo pide tu oferta"
    return f"lo {'piden' if piden != 1 else 'pide'} {piden} de tus {total} ofertas"


def ofertas_con_requisitos(informes: List[Informe]) -> List[Informe]:
    """Las ofertas en las que se reconoce alguna tecnología: solo ellas cuentan en «lo piden N de tus M ofertas»."""
    return [i for i in informes if i.extra.get("requisitos")]


def contar(informes: List[Informe]) -> Dict[str, Dict[str, Any]]:
    """Por identificador de hallazgo (`oferta.docker`): cuántas ofertas lo piden como imprescindible o deseable y su estado en tu CV."""
    cuenta: Dict[str, Dict[str, Any]] = {}
    for inf in ofertas_con_requisitos(informes):
        for r in inf.extra["requisitos"]:
            # «Java o Kotlin»: para el mercado, la oferta pide las dos.
            for t in [r["tecnologia"], *r.get("o_con", [])]:
                estado = (r.get("estados") or {}).get(t, r.get("estado"))
                c = cuenta.setdefault(f"oferta.{id_de(t)}", {"tecnologia": t, "id": id_de(t), "imprescindible": 0, "deseable": 0, "estado": None})
                c["imprescindible" if r["clase"] == "imprescindible" else "deseable"] += 1
                if ORDEN_ESTADO[estado] > ORDEN_ESTADO[c["estado"]]:
                    c["estado"] = estado
    total = len(ofertas_con_requisitos(informes))
    for c in cuenta.values():
        c["piden"] = c["imprescindible"] + c["deseable"]
        c["puntos"] = 2 * c["imprescindible"] + c["deseable"]
        c["total"] = total
        c["pedida"] = frase_pedida(c["piden"], total)
    return cuenta


def _accion(c: Dict[str, Any], proyecto: str) -> str:
    t = datos.demanda()["textos"]
    f = {"tecnologia": c["tecnologia"], "proyecto": proyecto or t["proyecto_generico"], "pedida": c["pedida"]}
    if c["estado"] is None:
        return t["sin_cv"].format(**f)
    if basta_nombrar(c["tecnologia"]):
        return t["nombrar_cv"].format(**f)
    return (t["nombrar"] if c["estado"] == "nombrado" else t["demostrar"]).format(**f)


def primero(cuenta: Dict[str, Dict[str, Any]], proyecto: str = "", n: Optional[int] = None) -> List[Dict[str, Any]]:
    """Qué aprender o demostrar primero: lo que falta o solo está nombrado, por ofertas que lo piden (imprescindible ×2 + deseable)."""
    pendientes = [c for c in cuenta.values() if c["estado"] != "demostrado"]
    pendientes.sort(key=lambda c: (-c["puntos"], -c["imprescindible"], c["tecnologia"].lower()))
    return [{**c, "accion": _accion(c, proyecto)} for c in pendientes[: int(n or datos.demanda()["primeras"])]]


# ---------------------------------------------------------------------------
# El mercado de tus ofertas
def _sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


@lru_cache(maxsize=None)
def _ciudades() -> List[Tuple[str, Pattern[str]]]:
    salida = []
    for nombre, alias in datos.demanda()["ciudades"].items():
        formas = sorted({_sin_acentos(a.lower()) for a in alias}, key=len, reverse=True)
        salida.append((nombre, re.compile(r"(?<![\w])(?:" + "|".join(re.escape(f) for f in formas) + r")(?![\w])")))
    return salida


def ciudad_de(texto: str) -> str:
    """La ciudad de la oferta: la de su línea «Ubicación: …» si la hay y, si no, la primera ciudad conocida que se nombra. '' si no hay."""
    m = re.search(datos.demanda()["etiqueta_ubicacion"], texto, re.I | re.M)
    for fuente in ([m.group(1)] if m else []) + [texto]:
        plano = _sin_acentos(fuente.lower())
        mejor: Optional[Tuple[int, str]] = None
        for nombre, rx in _ciudades():
            hallada = rx.search(plano)
            if hallada and (mejor is None or hallada.start() < mejor[0]):
                mejor = (hallada.start(), nombre)
        if mejor:
            return mejor[1]
    return ""


def _numero(valor: str) -> float:
    s = valor.strip().lower().rstrip("k").strip()
    s = re.sub(r"[.,](?=\d{3}(?!\d))", "", s).replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def banda_de(texto: str) -> Optional[Tuple[float, float]]:
    """(mínimo, máximo) anual en euros de la banda publicada, o None si no hay una banda anual que se pueda leer."""
    m = re.search(datos.senales_oferta()["rango_euros"], texto, re.I)
    if not m:
        return None
    trozo = m.group(0)
    valores = re.findall(r"\d[\d.,]*\s*k?", trozo, re.I)
    if len(valores) < 2:
        return None
    nums = []
    for v in valores[:2]:
        n = _numero(v)
        nums.append(n * 1000 if "k" in v.lower() or (0 < n < 1000 and "k" in trozo.lower()) else n)
    bajo, alto = min(nums), max(nums)
    cfg = datos.demanda()
    if not (cfg["salario_minimo_anual"] <= bajo and alto <= cfg["salario_maximo_anual"]):
        return None
    return bajo, alto


def mercado(textos: List[str], informes: List[Informe]) -> Dict[str, Any]:
    """Banda salarial, modalidad, consultoras, junior con experiencia y ciudades de las ofertas leídas."""
    n = len(informes)

    def con(senal: str) -> int:
        return sum(1 for i in informes if any(s["id"] == senal for s in i.extra.get("senales", [])))

    def pct(x: int) -> int:
        return round(100 * x / n) if n else 0

    bandas = [b for b in (banda_de(t) for t in textos) if b]
    con_banda = con("banda-salarial")
    ciudades: Dict[str, int] = {}
    for t in textos:
        c = ciudad_de(t)
        if c:
            ciudades[c] = ciudades.get(c, 0) + 1
    mediana = None
    if len(bandas) >= int(datos.demanda()["minimo_mediana"]):
        mediana = {"minimo": round(statistics.median(b[0] for b in bandas)), "maximo": round(statistics.median(b[1] for b in bandas)),
                   "ofertas": len(bandas)}
    return {"ofertas": n, "con_banda": con_banda, "pct_banda": pct(con_banda), "mediana_banda": mediana, "pct_remoto": pct(con("teletrabajo")),
            "pct_consultora": pct(con("consultora")), "pct_junior_con_experiencia": pct(con("junior-experiencia")),
            "ciudades": sorted(({"ciudad": c, "ofertas": k} for c, k in ciudades.items()), key=lambda x: (-x["ofertas"], x["ciudad"])),
            "sin_ciudad": n - sum(ciudades.values())}


# ---------------------------------------------------------------------------
def analizar(ofertas: List[Tuple[str, str]], evidencia: Optional[EvidenciaCV] = None, proyecto: str = "", cv: str = "",
             objetivo: str = "") -> Informe:
    """Mapa de demanda de varias ofertas `(nombre, texto)`. Con la evidencia de tu CV dice cuáles ya demuestras."""
    informes = [analizar_oferta(texto, evidencia, objetivo=nombre, cv=cv) for nombre, texto in ofertas]
    cuenta = contar(informes)
    tecnologias = sorted(cuenta.values(), key=lambda c: (-c["puntos"], -c["imprescindible"], c["tecnologia"].lower()))
    pendientes = primero(cuenta, proyecto)
    mer = mercado([t for _, t in ofertas], informes)
    con_requisitos = len(ofertas_con_requisitos(informes))
    resumen = f"{len(ofertas)} ofertas leídas, {con_requisitos} con tecnologías que reconozco · {len(tecnologias)} tecnologías distintas."
    if evidencia is None:
        resumen += " Pasa tu CV para ver cuáles ya demuestras y cuáles te faltan."
    elif pendientes:
        resumen += f" Lo primero: {pendientes[0]['tecnologia']}."
    avisos: List[str] = []
    if len(ofertas) - con_requisitos:
        avisos.append(f"{plural(len(ofertas) - con_requisitos, 'oferta no tiene', 'ofertas no tienen')} ninguna tecnología que reconozca (¿pegaste el texto completo?): "
                      "no cuentan en «lo piden N de tus M ofertas», pero sí en el mercado.")
    return Informe(
        modulo=MODULO, objetivo=objetivo or f"{len(ofertas)} ofertas", nota=-1, nota_sin_tope=-1, letra="", etiqueta="", resumen=resumen,
        categorias=[], hallazgos=[], avisos=avisos,
        extra={"titulo": "Mapa de demanda de tus ofertas", "ofertas": [n for n, _ in ofertas], "con_cv": evidencia is not None, "cv": cv,
               "proyecto": proyecto, "tecnologias": tecnologias, "primero": pendientes, "mercado": mer},
        version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )
