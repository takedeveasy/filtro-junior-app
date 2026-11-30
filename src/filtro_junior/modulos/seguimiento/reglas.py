"""«Esta semana»: qué toca hacer con cada candidatura según su estado y los días que lleva así; y el embudo de respuestas."""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from ...nucleo import datos
from .mensajes import para_idioma
from .tabla import Fila, Tabla


def dias_desde(fila: Fila, hoy: date) -> Optional[int]:
    """Días desde el último cambio de estado (None si la fecha no se entiende)."""
    ref = fila.fecha_referencia()
    return None if ref is None else (hoy - ref).days


def _cumple(regla: Dict[str, Any], fila: Fila, dias: Optional[int], hoy: date) -> bool:
    if fila.estado != regla["estado"]:
        return False
    hechas = fila.hechas()
    if regla["id"] in hechas:
        return False                   # ya la has hecho en esta etapa
    if regla.get("requiere_hecho"):    # el último seguimiento llega una semana después del primero, no antes
        cuando = hechas.get(regla["requiere_hecho"])
        if cuando is None or (hoy - cuando).days < int(regla.get("dias_desde_hecho", 0)):
            return False
    if "dias_minimo" in regla or "dias_maximo" in regla:
        if dias is None:
            return False
        if "dias_minimo" in regla and dias < regla["dias_minimo"]:
            return False
        if "dias_maximo" in regla and dias > regla["dias_maximo"]:
            return False
    return True


def mensaje_de_envio(fila: Fila) -> int:
    """El mensaje de una candidatura por enviar: la espontánea si no hay oferta publicada; si la hay, la nota que acompaña la candidatura."""
    cfg = datos.seguimiento()
    espontanea = fila.get("canal").lower() == cfg["canal_espontanea"].lower() or fila.get("tipo").lower() == "empresa"
    return int(cfg["mensajes_por_estado"]["por-enviar"][0] if espontanea else cfg["mensaje_oferta"])


def mensajes_que_tocan(tabla: Tabla, fila: Fila, hoy: date) -> List[int]:
    """Los mensajes de la acción que toca ahora con esta candidatura (los mismos que enseña «Esta semana»); vacío si no toca ninguna con mensaje."""
    for accion in esta_semana(tabla, hoy):
        if accion["fila"] == fila.numero and accion["mensajes"]:
            return list(accion["mensajes"])
    return []


def esta_semana(tabla: Tabla, hoy: date) -> List[Dict[str, Any]]:
    """Las acciones que tocan: las de plazo vencido primero y, dentro de ellas, las que más tiempo llevan esperando."""
    acciones: List[Dict[str, Any]] = []
    for fila in tabla.validas():
        dias = dias_desde(fila, hoy)
        for regla in datos.seguimiento()["reglas"]:
            if _cumple(regla, fila, dias, hoy):
                numeros = [mensaje_de_envio(fila)] if regla.get("mensaje_de_envio") else regla["mensajes"]
                acciones.append({
                    "regla": regla["id"], "fila": fila.numero, "empresa": fila.empresa, "puesto": fila.get("puesto"), "estado": fila.estado,
                    "dias": dias, "accion": regla["accion"], "explicacion": regla["explicacion"].format(dias=dias if dias is not None else 0),
                    "mensajes": [para_idioma(n, fila.idioma) for n in numeros], "vencida": bool(regla["vencida"]),
                    "pasa_a": regla.get("pasa_a", ""), "boton": regla.get("boton") or datos.seguimiento()["boton_hecho"][
                        "con_mensaje" if numeros else "sin_mensaje"]})
    acciones.sort(key=lambda a: (not a["vencida"], -(a["dias"] or 0), a["fila"]))
    return acciones


def mensajes_por_enviar(acciones: List[Dict[str, Any]]) -> int:
    """Cuántos mensajes hay que enviar esta semana (una acción con mensaje cuenta como uno)."""
    return sum(1 for a in acciones if a["mensajes"])


def recuento(tabla: Tabla) -> Dict[str, int]:
    """Candidaturas por estado, en el orden de los estados, más las de estado desconocido en «otros»."""
    estados = datos.seguimiento()["estados"]
    cuenta = {e: 0 for e in estados}
    otros = 0
    for f in tabla.validas():
        if f.estado in cuenta:
            cuenta[f.estado] += 1
        else:
            otros += 1
    if otros:
        cuenta["otros"] = otros
    return cuenta


def diagnostico(tabla: Tabla, emb: Dict[str, Any], encaje_medio: Optional[float] = None) -> List[Dict[str, str]]:
    """«¿Por qué no me responden?»: qué dice tu embudo, solo cuando hay candidaturas suficientes para decirlo.

    Mira tres cosas: si has enviado muchas y no te responde nadie, si te responden pero no llegas a entrevista y si un canal funciona mejor que otro.
    `encaje_medio` (0-100) es el de las ofertas guardadas: sirve para separar «te presentas a lo que no demuestras» de «falla el CV».
    """
    cfg = datos.seguimiento()["diagnostico"]
    textos = cfg["textos"]
    if emb["enviadas"] < emb["minimo"]:
        return []
    salida: List[Dict[str, str]] = []
    if emb["respuestas"] == 0:
        t = textos["sin-respuestas"]
        texto = t["texto"].format(enviadas=emb["enviadas"])
        if encaje_medio is not None:
            texto += t["encaje_bajo" if encaje_medio < cfg["encaje_bajo"] else "encaje_alto"].format(encaje=round(encaje_medio))
        salida.append({"id": "sin-respuestas", "titulo": t["titulo"], "texto": texto})
    else:
        avanzadas = sum(1 for f in tabla.validas() if f.estado in cfg["estados_de_avance"])
        if emb["respuestas"] >= cfg["min_respuestas_sin_entrevista"] and not avanzadas:
            t = textos["sin-entrevistas"]
            salida.append({"id": "sin-entrevistas", "titulo": t["titulo"], "texto": t["texto"].format(respuestas=emb["respuestas"])})
    canales = [c for c in (emb["tasas"] or {}).get("por_canal", []) if c["enviadas"] >= cfg["min_por_canal"] and c["tasa"] is not None]
    if len(canales) >= 2:
        mejor, peor = max(canales, key=lambda c: c["tasa"]), min(canales, key=lambda c: c["tasa"])
        if mejor["tasa"] - peor["tasa"] >= cfg["diferencia_canal"]:
            t = textos["canal"]
            salida.append({"id": "canal", "titulo": t["titulo"], "texto": t["texto"].format(
                mejor=mejor["nombre"], peor=peor["nombre"], tasa_mejor=mejor["tasa"], tasa_peor=peor["tasa"])})
    return salida


def _tasa(respuestas: int, enviadas: int) -> Optional[int]:
    return round(100 * respuestas / enviadas) if enviadas else None


def embudo(tabla: Tabla) -> Dict[str, Any]:
    """Recuentos y, con 10 candidaturas enviadas o más, tasa de respuesta global, por canal y por proyecto destacado."""
    cfg = datos.seguimiento()
    enviadas = [f for f in tabla.validas() if f.estado in cfg["cuentan_como_enviadas"]]
    respondidas = [f for f in enviadas if f.estado in cfg["cuentan_como_respuesta"]]
    salida: Dict[str, Any] = {"recuento": recuento(tabla), "enviadas": len(enviadas), "respuestas": len(respondidas),
                              "minimo": cfg["minimo_embudo"], "tasas": None, "frase": cfg["frase_sin_embudo"]}
    if len(enviadas) < cfg["minimo_embudo"]:
        return salida

    def por(columna: str, vacio: str) -> List[Dict[str, Any]]:
        grupos: Dict[str, List[Fila]] = {}
        for f in enviadas:
            grupos.setdefault(f.get(columna) or vacio, []).append(f)
        filas = [{"nombre": n, "enviadas": len(fs), "respuestas": sum(1 for f in fs if f in respondidas),
                  "tasa": _tasa(sum(1 for f in fs if f in respondidas), len(fs))} for n, fs in grupos.items()]
        return sorted(filas, key=lambda x: (-(x["tasa"] or 0), -x["enviadas"], x["nombre"].lower()))

    tiene_proyectos = any(f.get("proyecto_destacado") for f in enviadas)
    salida["tasas"] = {"global": _tasa(len(respondidas), len(enviadas)), "por_canal": por("canal", "sin canal"),
                       "por_proyecto": por("proyecto_destacado", "sin indicar") if tiene_proyectos else []}
    return salida
