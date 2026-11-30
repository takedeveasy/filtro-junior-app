"""Nota global, tareas, plan semanal y progreso: todo se calcula a partir de lo que devuelven los módulos."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from .. import __version__
from ..modulos import coherencia as modulo_coherencia
from ..modulos import demanda as modulo_demanda
from ..nucleo import datos, puntuacion
from ..nucleo.modelo import ESFUERZOS, GRAVEDADES, Categoria, Hallazgo, Informe
from .candidatura import Candidatura
from .ejecucion import Ejecucion, Problema

AREAS = ("cv", "proyectos", "github", "linkedin", "encaje", "coherencia")


# ---------------------------------------------------------------------------
# Piezas de la nota
def _porcentaje_encaje(informe: Informe) -> float:
    """Encaje de una oferta con el CV (0-100): imprescindibles ×2, y lo demostrado vale el doble que lo solo nombrado."""
    return float(informe.extra.get("encaje") or 0.0)


def _detalle_encaje(ofertas: List[Tuple[str, Informe]]) -> str:
    """«oferta1 50 % (con tus repos: 75 %)»; si alguna difiere, una línea que explica por qué."""
    textos = datos.plan()["encaje_con_repos"]
    partes, difiere = [], False
    for nombre, inf in ofertas:
        parte = f"{nombre} {round(_porcentaje_encaje(inf))} %"
        con_repos = inf.extra.get("encaje_con_repos")
        if con_repos is not None and round(con_repos) != round(_porcentaje_encaje(inf)):
            parte += " (" + textos["con_repos"].format(n=round(con_repos)) + ")"
            difiere = True
        partes.append(parte)
    return ", ".join(partes) + (". " + textos["explica"] if difiere else "")


def _ofertas_con_nota(ej: Ejecucion) -> List[Tuple[str, Informe]]:
    """Las ofertas que se han podido comparar con el CV (las demás solo tienen radiografía)."""
    return [(nombre, inf) for nombre, inf in ej.ofertas if inf.puntua]


def _mejores_repos(ej: Ejecucion) -> List[Informe]:
    """Los repos que cuentan para la nota: como mucho los mejores, desempatando por nombre."""
    orden = sorted(ej.repos, key=lambda i: (-i.nota, str(i.extra.get("repo", ""))))
    return orden[: int(datos.plan()["max_repos"])]


def _fijados(arreglados: Set[str], objetivo: str) -> Set[str]:
    """Ids de hallazgo resueltos para un objetivo, a partir de claves «id@objetivo»."""
    return {c.partition("@")[0] for c in arreglados if c.partition("@")[2] == objetivo}


def _nombre_repo(informe: Informe) -> str:
    return str(informe.extra.get("repo") or informe.objetivo)


def _notas_de_areas(ej: Ejecucion, arreglados: Set[str], con_tope: bool = True) -> Tuple[Dict[str, int], bool]:
    """Nota (0-100) de cada área con datos si estuvieran resueltas las claves `arreglados`, y si queda algún secreto sin arreglar."""
    notas: Dict[str, int] = {}
    queda_critico = False
    if ej.cv and ej.cv.puntua:
        notas["cv"] = puntuacion.bruta_con_arreglos(ej.cv.hallazgos, _fijados(arreglados, "cv"))[0]
    if ej.repos:
        valores = {}
        for inf in ej.repos:
            valor, critico = puntuacion.bruta_con_arreglos(inf.hallazgos, _fijados(arreglados, _nombre_repo(inf)))
            queda_critico = queda_critico or critico
            valores[_nombre_repo(inf)] = (min(valor, datos.tope_secretos()) if critico and con_tope else valor)
        contados = [_nombre_repo(i) for i in _mejores_repos(ej)]
        notas["proyectos"] = round(sum(valores[n] for n in contados) / len(contados))
    if ej.github:
        notas["github"] = puntuacion.bruta_con_arreglos(ej.github.hallazgos, _fijados(arreglados, "github"))[0]
    if ej.linkedin:
        notas["linkedin"] = puntuacion.bruta_con_arreglos(ej.linkedin.hallazgos, _fijados(arreglados, "linkedin"))[0]
    ofertas = _ofertas_con_nota(ej)
    if ofertas:
        porcentajes = [puntuacion.bruta_con_arreglos(inf.hallazgos, _fijados(arreglados, nombre))[0] for nombre, inf in ofertas]
        notas["encaje"] = round(sum(porcentajes) / len(porcentajes))
    if ej.coherencia and ej.coherencia.puntua:
        notas["coherencia"] = modulo_coherencia.nota_de(ej.coherencia, _fijados(arreglados, "coherencia"))
    return notas, queda_critico


def lo_que_ya_esta_bien(ej: Ejecucion, maximo: int) -> List[Dict[str, str]]:
    """Lo que ya cumples y más pesa, para empezar por lo bueno: las comprobaciones resueltas del CV, del mejor proyecto, de GitHub y de LinkedIn."""
    mejores = _mejores_repos(ej)
    fuentes = [("Tu CV", ej.cv if ej.cv and ej.cv.puntua else None), ("Tu mejor proyecto", mejores[0] if mejores else None),
               ("Tu GitHub", ej.github), ("Tu LinkedIn", ej.linkedin)]
    candidatos = []
    for orden, (area, inf) in enumerate(fuentes):
        con_critico = bool(inf) and any(x.critico for x in inf.hallazgos if x.aplica and x.fraccion is not None and x.fraccion < 1)
        for h in (inf.hallazgos if inf else []):
            if con_critico and h.categoria == "seguridad":
                continue      # no se presume de «claves fuera del código» mientras hay un crítico de seguridad pendiente
            if h.aplica and h.fraccion == 1.0 and h.peso > 0:
                candidatos.append((-h.peso, orden, h.titulo, area))
    por_area: Dict[str, List[str]] = {}
    for _, _, titulo, area in sorted(candidatos):
        if titulo not in por_area.setdefault(area, []):
            por_area[area].append(titulo)
    salida, vistos = [], set()
    while len(salida) < maximo and any(por_area.values()):      # de uno en uno por fuente: que no lo copen todo las del CV
        for area, titulos in por_area.items():
            while titulos and titulos[0] in vistos:
                titulos.pop(0)
            if titulos and len(salida) < maximo:
                vistos.add(titulos[0])
                salida.append({"area": area, "titulo": titulos.pop(0)})
    return salida


def meta_semanal(tareas: List[Dict[str, Any]], horas_semana: float, maximo: int) -> Optional[Dict[str, Any]]:
    """La meta pequeña de esta semana: las primeras tareas (dos como mucho) que caben en tus horas. «Esta semana: 2 tareas de 1 h.»"""
    elegidas: List[Dict[str, Any]] = []
    usadas = 0.0
    for t in tareas:
        if len(elegidas) >= maximo or (elegidas and usadas + t["horas"] > horas_semana + 1e-9):
            break
        elegidas.append(t)
        usadas += t["horas"]
    if not elegidas:
        return None
    textos = datos.plan()["novato"]["meta"]
    horas = {t["horas"] for t in elegidas}
    if len(elegidas) == 1:
        texto = textos["una"].format(horas=f"{elegidas[0]['horas']:g} h")
    elif len(horas) == 1:
        texto = textos["iguales"].format(n=len(elegidas), horas=f"{elegidas[0]['horas']:g} h")
    else:
        texto = textos["distintas"].format(n=len(elegidas), horas=f"{usadas:g} h")
    return {"texto": texto, "horas": round(usadas, 1), "tareas": [{"id": t["id"], "titulo": t["titulo"], "horas": t["horas"]} for t in elegidas]}


def _global(notas: Dict[str, int], con_tope: bool, queda_critico: bool) -> int:
    pesos = datos.plan()["pesos_areas"]
    total = sum(pesos[a] for a in notas)
    if not total:
        return -1
    valor = round(sum(pesos[a] * n for a, n in notas.items()) / total)
    return min(valor, datos.tope_secretos()) if con_tope and queda_critico else valor


def estimar(ej: Ejecucion, arreglados: Set[str]) -> int:
    """Nota global si estuvieran hechas las tareas con esas claves."""
    notas, critico = _notas_de_areas(ej, arreglados)
    return _global(notas, True, critico)


# ---------------------------------------------------------------------------
# Tareas
def aviso_repos_fuera(fuera: List[str], maximo: int) -> str:
    """Por qué solo cuentan unos pocos repos y cómo cambiarlo (K105); con muchos fuera, nombra los primeros y cuenta el resto (K103/J24)."""
    cuantos = int(datos.plan()["max_repos_nombrados"])
    nombres = _unir(fuera) if len(fuera) <= cuantos else ", ".join(fuera[:cuantos]) + f" y {len(fuera) - cuantos} más"
    return datos.plan()["aviso_repos_fuera"].format(max=maximo, fuera=nombres)


def _unir(nombres: List[str]) -> str:
    if len(nombres) <= 1:
        return "".join(nombres)
    return ", ".join(nombres[:-1]) + " y " + nombres[-1]


def _peso_total(informe: Informe) -> float:
    return sum(h.peso for h in informe.hallazgos if h.aplica) or 1.0


def _items(ej: Ejecucion) -> List[Dict[str, Any]]:
    """Un elemento por cada hallazgo parcial o fallido de cada informe, con lo que recuperaría en la nota global."""
    pesos = datos.plan()["pesos_areas"]
    ofertas = _ofertas_con_nota(ej)
    areas_con_datos = {"cv": bool(ej.cv and ej.cv.puntua), "proyectos": bool(ej.repos), "github": bool(ej.github), "linkedin": bool(ej.linkedin), "encaje": bool(ofertas),
                       "coherencia": bool(ej.coherencia and ej.coherencia.puntua)}
    suma = sum(pesos[a] for a, ok in areas_con_datos.items() if ok) or 1
    items: List[Dict[str, Any]] = []

    def añadir(area: str, objetivo: str, h: Hallazgo, impacto: float, etiqueta_objetivo: str = "", topada: bool = False) -> None:
        items.append({"area": area, "objetivo": objetivo, "mostrar": etiqueta_objetivo, "h": h, "impacto": impacto, "topada": topada})

    if ej.cv and ej.cv.puntua:
        for h in ej.cv.prioridades:
            añadir("cv", "cv", h, 100 * h.perdidos / _peso_total(ej.cv) * pesos["cv"] / suma)
    contados = {id(i) for i in _mejores_repos(ej)}
    for inf in ej.repos:
        nombre = _nombre_repo(inf)
        for h in inf.prioridades:
            if id(inf) in contados:
                impacto = 100 * h.perdidos / _peso_total(inf) * pesos["proyectos"] / suma / len(contados)
                añadir("proyectos", nombre, h, impacto, nombre)
            elif h.critico:
                añadir("proyectos", nombre, h, 0.0, nombre)
    if ej.github:
        for h in ej.github.prioridades:
            añadir("github", "github", h, 100 * h.perdidos / _peso_total(ej.github) * pesos["github"] / suma)
    if ej.linkedin:
        for h in ej.linkedin.prioridades:
            añadir("linkedin", "linkedin", h, 100 * h.perdidos / _peso_total(ej.linkedin) * pesos["linkedin"] / suma)
    hay_alguna_cercana = any(_porcentaje_encaje(inf) >= 55 for _, inf in ofertas)
    for nombre, inf in ofertas:
        if hay_alguna_cercana and _porcentaje_encaje(inf) < 30:
            continue      # con ofertas que sí encajan, una al 20 % no es tu objetivo: no llena el plan de Terraform y Kubernetes a quien sabe PHP
        for h in inf.prioridades:
            impacto = 100 * h.perdidos / _peso_total(inf) * pesos["encaje"] / suma / len(ofertas)
            añadir("encaje", nombre, h, impacto, nombre, any(a.startswith("Pide experiencia") for a in inf.avisos))
    if ej.coherencia and ej.coherencia.puntua:
        for h in ej.coherencia.prioridades:
            añadir("coherencia", "coherencia", h, 100 * h.perdidos / _peso_total(ej.coherencia) * pesos["coherencia"] / suma)
    return items


def _cuantas_ofertas(ej: Ejecucion, hid: str) -> str:
    """«lo piden 3 de tus 4 ofertas»: se cuenta igual que en el mapa de demanda (`filtro demanda`), con el mismo código."""
    cuenta = modulo_demanda.contar([inf for _, inf in _ofertas_con_nota(ej)])
    return cuenta[hid]["pedida"] if hid in cuenta else ""


def _tareas(ej: Ejecucion) -> List[Dict[str, Any]]:
    horas_por = datos.plan()["horas_por_esfuerzo"]
    grupos: Dict[str, List[Dict[str, Any]]] = {}
    for it in _items(ej):
        grupos.setdefault(it["h"].id, []).append(it)
    tareas = []
    for hid, filas in grupos.items():
        principal = max(filas, key=lambda f: f["h"].perdidos)["h"]
        mostrados = [f["mostrar"] for f in filas if f["mostrar"]]
        donde = f"en {_unir(mostrados)}" if mostrados else ""
        if filas[0]["area"] == "encaje":
            donde = _cuantas_ofertas(ej, hid)
        if len(filas) > 1:
            detalle = "\n".join(f"{f['mostrar'] or f['objetivo']}: {f['h'].detalle}" for f in filas)
        else:
            detalle = principal.detalle
        evidencia: List[str] = []
        for f in filas:
            prefijo = f"{f['mostrar']}: " if len(filas) > 1 and f["mostrar"] else ""
            evidencia += [prefijo + x for x in f["h"].evidencia[:4]]
        tareas.append({
            "id": hid, "titulo": principal.titulo + (f" · {donde}" if donde else ""), "titulo_base": principal.titulo,
            "areas": sorted({f["area"] for f in filas}), "objetivos": [f["mostrar"] or f["objetivo"] for f in filas], "donde": donde,
            "claves": [{"clave": f"{hid}@{f['objetivo']}", "area": f["area"],
                        "etiqueta": principal.titulo + (f" ({f['mostrar']})" if f["mostrar"] else "")} for f in filas],
            "impacto": round(sum(f["impacto"] for f in filas), 2),
            "horas": round(sum(horas_por[f["h"].esfuerzo] for f in filas), 1),
            "esfuerzo": max((f["h"].esfuerzo for f in filas), key=ESFUERZOS.index),
            "gravedad": min((f["h"].gravedad for f in filas), key=GRAVEDADES.index),
            "critico": any(f["h"].urgente for f in filas),
            "solo_topada": all(f["topada"] for f in filas),      # solo de ofertas cuya nota topa la experiencia que piden: no es un buen «siguiente paso»
            "detalle": detalle, "por_que": principal.por_que, "como": principal.como, "ejemplo": principal.ejemplo,
            "evidencia": evidencia[:8],
        })
    tareas.sort(key=lambda t: (not t["critico"], GRAVEDADES.index(t["gravedad"]), -(t["impacto"] / t["horas"] if t["horas"] else 0), t["id"]))
    for n, t in enumerate(tareas, 1):
        t["orden"] = n
    return tareas


def _semanas(ej: Ejecucion, tareas: List[Dict[str, Any]], horas_semana: float) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Reparte las tareas en orden: una semana se llena hasta `horas_semana`; una tarea más larga ocupa una semana entera."""
    visibles = int(datos.plan()["semanas_visibles"])
    for t in tareas:
        t["semanas_necesarias"] = max(1, math.ceil(t["horas"] / horas_semana - 1e-9)) if horas_semana > 0 else 1      # una tarea más larga que tu semana ocupa varias
    semanas: List[Dict[str, Any]] = []
    actual: List[Dict[str, Any]] = []
    usadas = 0.0
    todas: List[List[Dict[str, Any]]] = []
    for t in tareas:
        if actual and (t["horas"] > horas_semana or usadas + t["horas"] > horas_semana + 1e-9):
            todas.append(actual)
            actual, usadas = [], 0.0
        actual.append(t)
        usadas += t["horas"]
    if actual:
        todas.append(actual)
    hechas: Set[str] = set()
    for n, grupo in enumerate(todas[:visibles], 1):
        for t in grupo:
            t["semana"] = n
            hechas.update(c["clave"] for c in t["claves"])
        semanas.append({"numero": n, "tareas": [t["id"] for t in grupo], "horas": round(sum(t["horas"] for t in grupo), 1),
                        "nota_estimada": estimar(ej, hechas)})
    mas_adelante = [t["id"] for grupo in todas[visibles:] for t in grupo]
    for t in tareas:
        t.setdefault("semana", None)
    return semanas, mas_adelante


# ---------------------------------------------------------------------------
# Progreso
def siguiente(tareas: List[Dict[str, Any]]) -> Optional[str]:
    """El siguiente paso: la primera tarea que no sea solo de ofertas topadas por la experiencia (si no hay otra, esa)."""
    return next((t["id"] for t in tareas if not t.get("solo_topada")), tareas[0]["id"] if tareas else None)


def progreso(anterior: Optional[Dict[str, Any]], nota: int, tareas: List[Dict[str, Any]], con_datos: Set[str],
             ofertas_actuales: Optional[Set[str]] = None, repos_actuales: Optional[Set[str]] = None) -> Optional[Dict[str, Any]]:
    """Nota anterior y actual, tareas resueltas y tareas nuevas desde el último plan guardado.

    Una tarea de una oferta o de un repo que ya no está (la quitaste o la cambiaste) no está «resuelta»: no has cambiado nada de lo tuyo."""
    if not anterior:
        return None
    plan_previo = (anterior.get("extra") or {}).get("plan") or {}
    previas = {c["clave"]: c for t in plan_previo.get("tareas", []) for c in t.get("claves", []) if not c["clave"].startswith("cv.oferta@")}
    actuales = {c["clave"]: c for t in tareas for c in t["claves"]}
    areas_previas = set(plan_previo.get("areas_con_datos", []))
    resueltas = [c["etiqueta"] for k, c in previas.items() if k not in actuales and c["area"] in con_datos
                 and not (c["area"] == "encaje" and ofertas_actuales is not None and k.split("@", 1)[-1] not in ofertas_actuales)
                 and not (c["area"] == "proyectos" and repos_actuales is not None and k.split("@", 1)[-1] not in repos_actuales)]
    nuevas = [c["etiqueta"] for k, c in actuales.items() if k not in previas and c["area"] in areas_previas]
    nota_anterior = int(anterior.get("nota", -1))
    return {"nota_anterior": nota_anterior, "fecha_anterior": str(anterior.get("fecha", ""))[:10], "nota_actual": nota,
            "delta": nota - nota_anterior if nota_anterior >= 0 and nota >= 0 else None, "resueltas": resueltas, "nuevas": nuevas,
            "areas_nuevas": sorted(con_datos - areas_previas)}


# ---------------------------------------------------------------------------
def _areas(ej: Ejecucion, notas: Dict[str, int]) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    pesos, nombres = datos.plan()["pesos_areas"], datos.plan()["nombres_areas"]
    areas, falta = [], []
    for a in AREAS:
        problemas = [p for p in ej.problemas if p.area == a]
        fila: Dict[str, Any] = {"id": a, "nombre": nombres[a], "peso": pesos[a], "con_datos": a in notas, "nota": notas.get(a),
                                "problemas": [{"objetivo": p.objetivo, "motivo": p.motivo, "arreglo": p.arreglo} for p in problemas]}
        if a == "proyectos" and ej.repos:
            fila["detalle"] = ", ".join(f"{_nombre_repo(i)} {i.nota}" for i in _mejores_repos(ej))
        if a == "encaje" and _ofertas_con_nota(ej):
            fila["detalle"] = _detalle_encaje(_ofertas_con_nota(ej))
        if a == "linkedin" and ej.linkedin:
            fila["detalle"] = f"{len([h for h in ej.linkedin.hallazgos if h.aplica])} comprobaciones de tu perfil"
        if a == "coherencia" and ej.coherencia and ej.coherencia.puntua:
            ex = ej.coherencia.extra["afirmaciones"]
            fila["detalle"] = f"{ex['respaldadas']} de {ex['total']} afirmaciones del CV respaldadas por tus repos"
        areas.append(fila)
        if a not in notas:
            p = problemas[0] if problemas else Problema(a, a, "No hay datos.", "Revisa tu candidatura con: filtro inicio")
            falta.append({"area": a, "nombre": nombres[a], "motivo": p.motivo, "arreglo": p.arreglo})
    return areas, falta


def _candidaturas(ej: Ejecucion) -> Optional[Dict[str, Any]]:
    """«Esta semana en tus candidaturas»: las acciones del seguimiento. No suman horas ni nota."""
    if ej.seguimiento is None:
        return None
    ex = ej.seguimiento.extra
    acciones = ex["esta_semana"]
    return {"total": len(ex["candidaturas"]), "esta_semana": acciones, "mensajes_por_enviar": ex["mensajes_por_enviar"],
            "vencida": next((a for a in acciones if a["vencida"]), None)}


def construir(c: Candidatura, ej: Ejecucion, anterior: Optional[Dict[str, Any]] = None, ahora: Optional[datetime] = None) -> Informe:
    """Calcula el plan completo y lo devuelve como un `Informe` de módulo «plan»."""
    ahora = ahora or datetime.now()
    notas, queda_critico = _notas_de_areas(ej, set())
    nota = _global(notas, True, queda_critico)
    notas_sin_tope, _ = _notas_de_areas(ej, set(), con_tope=False)
    sin_tope = _global(notas_sin_tope, False, False)
    tareas = _tareas(ej)
    semanas, mas_adelante = _semanas(ej, tareas, c.horas_semana)
    final = estimar(ej, {cl["clave"] for t in tareas for cl in t["claves"]})
    areas, falta = _areas(ej, notas)
    nombres = datos.plan()["nombres_areas"]
    avisos = list(ej.avisos)
    for inf in ej.repos:
        avisos += [f"{_nombre_repo(inf)}: {a}" for a in inf.avisos]
    if len(ej.repos) > int(datos.plan()["max_repos"]):
        fuera = [_nombre_repo(i) for i in ej.repos if i not in _mejores_repos(ej)]
        avisos.append(aviso_repos_fuera(fuera, int(datos.plan()["max_repos"])))
    for a in areas:
        if a["con_datos"] and a["problemas"]:
            avisos += [f"{nombres[a['id']]} · {p['objetivo']}: {p['motivo']} {p['arreglo']}" for p in a["problemas"]]
    plan = {
        "nombre": c.nombre, "formacion": c.formacion, "horas_semana": c.horas_semana, "areas": areas, "areas_con_datos": sorted(notas),
        "falta": falta, "tope": bool(queda_critico and nota >= 0),
        "tope_por": [{"repo": _nombre_repo(inf), "que": [h.titulo for h in inf.criticos]} for inf in ej.repos if inf.criticos],
        "tareas": tareas, "semanas": semanas, "mas_adelante": mas_adelante,
        "siguiente": siguiente(tareas), "nota_sin_tope": sin_tope, "nota_final_estimada": final,
        "coherencia": modulo_coherencia.resumen_de(ej.coherencia) if ej.coherencia and ej.coherencia.puntua else None,
        "ofertas": [{"nombre": n, "encaje": inf.extra.get("encaje"), "senales": {t: sum(1 for x in inf.extra.get("senales", []) if x["tipo"] == t)
                                                                                for t in ("alerta", "info", "positiva")}} for n, inf in ej.ofertas],
    }
    plan["bien"] = lo_que_ya_esta_bien(ej, int(datos.plan()["novato"]["max_bien"]))
    plan["meta"] = meta_semanal(tareas, c.horas_semana, int(datos.plan()["novato"]["max_tareas_semana"]))
    plan["candidaturas"] = _candidaturas(ej)
    plan["demanda"] = ({"ofertas": len(ej.textos_ofertas), "primero": [{"tecnologia": x["tecnologia"], "accion": x["accion"]} for x in ej.demanda.extra["primero"]]}
                       if ej.demanda else None)
    plan["progreso"] = progreso(anterior, nota, tareas, set(notas), {n for n, _ in ej.ofertas},
                                {_nombre_repo(i) for i in ej.repos})
    if nota >= 0:
        letra, etiqueta, resumen = puntuacion.tramo_plan(nota)
    else:
        letra, etiqueta = "", "Sin datos todavía"
        resumen = "Todavía no he podido analizar nada. Mira abajo qué falta y cómo conseguirlo."
    categorias = [Categoria(a["id"], f"{a['nombre']} ({a['peso']} %)", a["nota"], 100) for a in areas if a["con_datos"]]
    return Informe(
        modulo="plan", objetivo=c.nombre or str(c.carpeta), nota=nota, nota_sin_tope=sin_tope if nota >= 0 else -1, letra=letra,
        etiqueta=etiqueta, resumen=resumen, categorias=categorias, hallazgos=[], avisos=avisos,
        extra={"titulo": f"Plan de {c.nombre}" if c.nombre else "Plan de acción", "plan": plan},
        version=__version__, fecha=ahora.isoformat(timespec="microseconds"),
    )


def tarea_por_id(plan: Dict[str, Any], tid: Optional[str]) -> Optional[Dict[str, Any]]:
    return next((t for t in plan.get("tareas", []) if t["id"] == tid), None)
