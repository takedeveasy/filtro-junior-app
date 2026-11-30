"""Módulo buscador: busca ofertas junior en portales de empleo, descarta las que no lo son y las ordena por lo que te convienen.

Es el motor de offerscan dentro de Filtro Junior, sin IA ni navegador: Tecnoempleo, Manfred y Himalayas se leen con la
biblioteca estándar. Solo usa la red cuando lo pides (el botón «Buscar ofertas»); lo encontrado se guarda en `busqueda.json`.
"""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ...nucleo import datos
from ...nucleo.textos import plural
from . import motor, portales
from .portales import ErrorPortal  # noqa: F401

ARCHIVO = "busqueda.json"
Descargar = Callable[[str], str]


def palabras_de(stack: List[str]) -> List[str]:
    """Las palabras con las que se busca: las de tu stack (las que un portal entiende) o, sin stack, «junior» y «desarrollador»."""
    c = motor.cfg()
    salida: List[str] = []
    for t in stack:
        palabra = c["palabra_de_busqueda"].get(t, t.lower())
        if palabra and palabra not in salida:
            salida.append(palabra)
    return salida[: int(c["max_palabras_busqueda"])] or list(c["palabras_por_defecto"])


def _menciona(o: Dict[str, Any], palabras: List[str]) -> bool:
    texto = motor.plano(f"{o.get('titulo', '')} {o.get('descripcion', '')} {' '.join(o.get('etiquetas') or [])}")
    return any(re.search(r"(?<![\w.#+])" + re.escape(motor.plano(p)) + r"(?![\w#+])", texto) for p in palabras)


def buscar(stack: List[str], ciudades: List[str], progreso: Callable[[str], None] = lambda s: None,
           descargar: Optional[Descargar] = None, dormir: Callable[[float], None] = time.sleep, ahora: Optional[datetime] = None) -> Dict[str, Any]:
    """Busca en los portales, quita repetidas, descarta lo que no es junior y puntúa. Un portal que falla no para a los demás."""
    descargar = descargar or portales.descargar
    ahora = ahora or datetime.now().astimezone()   # hora local con su zona: es la que se enseña
    c = motor.cfg()
    palabras = palabras_de(stack)
    provincias, remoto, _ = motor.provincias_de(ciudades)
    ids = [int(c["provincias"][p]) for p in provincias]
    brutas: List[Dict[str, Any]] = []
    por_portal: Dict[str, Dict[str, Any]] = {}

    def leer(portal: str, hacer: Callable[[], List[Dict[str, Any]]]) -> None:
        nombre = c["portales"][portal]["nombre"]
        progreso(f"{nombre}: buscando…")
        try:
            encontradas = hacer()
        except ErrorPortal as exc:
            por_portal[portal] = {"nombre": nombre, "ofertas": 0, "error": f"{nombre} {exc}."}
            progreso(f"{nombre}: {exc}.")
            return
        brutas.extend(encontradas)
        por_portal[portal] = {"nombre": nombre, "ofertas": len(encontradas), "error": ""}
        progreso(f"{nombre}: {plural(len(encontradas), 'oferta', 'ofertas')}.")

    def tecnoempleo() -> List[Dict[str, Any]]:
        salida: List[Dict[str, Any]] = []
        busquedas = ([(ids, False)] if ids or not remoto else []) + ([([], True)] if remoto else [])
        for palabra in palabras:
            for prov, en_remoto in busquedas:
                url: Optional[str] = portales.url_tecnoempleo(palabra, prov, en_remoto, int(c["max_anios"]))
                for _ in range(int(c["portales"]["tecnoempleo"]["max_paginas"])):
                    if not url:
                        break
                    progreso(f"Tecnoempleo: «{palabra}»" + (" en remoto" if en_remoto else ""))
                    encontradas, url = portales.leer_tecnoempleo(descargar(url))
                    salida.extend(encontradas)
                    dormir(float(c["portales"]["tecnoempleo"]["pausa"]))
        return salida

    def manfred() -> List[Dict[str, Any]]:
        return [o for o in portales.leer_manfred(descargar(portales.URL_MANFRED)) if _menciona(o, palabras + stack) or not stack]

    def himalayas() -> List[Dict[str, Any]]:
        salida: List[Dict[str, Any]] = []
        for palabra in palabras:
            salida.extend(portales.leer_himalayas(descargar(portales.url_himalayas(palabra))))
            dormir(float(c["portales"]["himalayas"]["pausa"]))
        return salida

    leer("tecnoempleo", tecnoempleo)
    leer("manfred", manfred)
    if remoto or not ciudades:
        leer("himalayas", himalayas)

    normalizadas = [motor.normalizar(b, ahora) for b in brutas if b.get("titulo") and b.get("url")]
    unicas, repetidas = motor.sin_repetidas(normalizadas)
    evaluadas = {o["id"]: motor.evaluar(o, stack, ciudades, ahora) for o in unicas}

    # Las mejores que solo traen un resumen: se lee su página para tener la descripción completa (y reevaluarlas con ella).
    cortas = [o for o in sorted(unicas, key=lambda o: -evaluadas[o["id"]]["puntuacion"])
              if evaluadas[o["id"]]["cubo"] != "descartada" and len(o["descripcion"]) < 400 and o["portal"] in ("tecnoempleo", "manfred")]
    for n, o in enumerate(cortas[: int(c["max_detalles"])], 1):
        progreso(f"Leyendo la oferta completa {n} de {min(len(cortas), int(c['max_detalles']))}: {o['titulo']}")
        extra = detalle(o["url"], o["portal"], descargar)
        if extra.get("descripcion"):
            bruta = next(b for b in brutas if f"{b['portal']}:{b['id']}" == o["id"])
            # La fecha del listado manda: el portal enseña ahí la de la última actualización y la página, la de la primera publicación.
            completa = motor.normalizar({**{k: v for k, v in extra.items() if v}, **{k: v for k, v in bruta.items() if v and k != "descripcion"},
                                         "descripcion": extra["descripcion"]}, ahora)
            evaluadas[o["id"]] = motor.evaluar(completa, stack, ciudades, ahora)
        dormir(float(c["portales"][o["portal"]]["pausa"]))

    ordenadas = sorted(evaluadas.values(), key=lambda o: ({"top": 0, "revisar": 1, "descartada": 2}[o["cubo"]], -o["puntuacion"], o["titulo"]))
    ordenadas = ordenadas[: int(c["max_ofertas"])]
    validas = [o for o in ordenadas if o["cubo"] != "descartada"]
    resumen = (f"{plural(len(validas), 'oferta', 'ofertas')} para ti"
               f" ({sum(o['cubo'] == 'top' for o in validas)} muy buenas) de {plural(len(normalizadas), 'encontrada', 'encontradas')}."
               if normalizadas else "No he encontrado ofertas con estos criterios. Prueba con otra ciudad o con «Remoto».")
    aviso = motor.aviso_pocas_locales(validas, ciudades)
    return {
        "fecha": ahora.isoformat(timespec="seconds"), "stack": list(stack), "ciudades": list(ciudades), "palabras": palabras,
        "por_portal": por_portal, "repetidas": repetidas, "ofertas": ordenadas, "empresas": motor.empresas_de(ordenadas),
        "resumen": f"{resumen} {aviso}".strip(),
    }


def detalle(url: str, portal: str, descargar: Optional[Descargar] = None) -> Dict[str, Any]:
    """La descripción completa (y la fecha y el salario, si los trae) de la página de una oferta. {} si no se puede leer."""
    if portal not in ("tecnoempleo", "manfred") or not url:
        return {}
    try:
        html = (descargar or portales.descargar)(url)
    except ErrorPortal:
        return {}
    return portales.detalle_tecnoempleo(html) if portal == "tecnoempleo" else portales.oferta_ld(html)


def texto_para_guardar(o: Dict[str, Any]) -> str:
    """La oferta como texto para `ofertas/`: título y empresa en la primera línea (da nombre al archivo) y luego el anuncio."""
    cabecera = [f"{o['titulo']} · {o['empresa']}" if o.get("empresa") else o["titulo"]]
    datos_oferta = [x for x in (o.get("ubicacion"), motor.cfg()["textos_modalidad"].get(o.get("modalidad", ""), ""),
                                o.get("salario_texto"), o.get("contrato")) if x]
    if datos_oferta:
        cabecera.append(" · ".join(datos_oferta))
    cabecera.append(o.get("url", ""))
    return "\n".join(cabecera) + "\n\n" + (o.get("descripcion") or "").strip() + "\n"


def leer_guardada(carpeta: Path) -> Optional[Dict[str, Any]]:
    try:
        crudo = json.loads((carpeta / ARCHIVO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(crudo, dict):
        return None
    try:   # las búsquedas antiguas se guardaron en UTC: se enseñan en tu hora
        fecha = datetime.fromisoformat(str(crudo.get("fecha", "")))
        if fecha.tzinfo is not None:
            crudo["fecha"] = fecha.astimezone().isoformat(timespec="seconds")
    except ValueError:
        pass
    return crudo


def guardar(carpeta: Path, resultado: Dict[str, Any]) -> Path:
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / ARCHIVO
    ruta.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    return ruta


def demanda(carpeta: Path) -> Tuple[Dict[str, int], int]:
    """(tecnología -> en cuántas ofertas aparece, cuántas ofertas) de la última búsqueda, sin las descartadas."""
    guardada = leer_guardada(carpeta) or {}
    ofertas = [o for o in guardada.get("ofertas") or [] if isinstance(o, dict) and not o.get("descarte")]
    cuenta: Dict[str, int] = {}
    for o in ofertas:
        for t in dict.fromkeys(o.get("tecnologias") or []):
            if t in datos.tecnologias():
                cuenta[t] = cuenta.get(t, 0) + 1
    return cuenta, len(ofertas)
