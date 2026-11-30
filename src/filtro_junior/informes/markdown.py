"""Informe en Markdown: misma estructura que el HTML, apto para una issue o un PR."""

from __future__ import annotations

from typing import List

from ..nucleo import datos
from ..nucleo.datos import senales_oferta
from ..nucleo.modelo import Hallazgo, Informe
from ..nucleo.puntuacion import nota_potencial
from .bloques import CON_BLOQUES_EN_DOCUMENTOS, Bloque, acciones_de_semana, bloques_de
from .comun import (
    ICONO_MD,
    PIE_HTML,
    TEXTO_REQUISITO,
    agrupar_requisitos,
    causa_del_tope,
    empresas_de,
    en_tus_candidaturas,
    grupos,
    hay_tope,
    horas_texto,
    meta,
    oferta_de,
    plan_de,
    repos_comparados_de,
    repos_de,
    senales_de,
    tarea_siguiente,
    tareas_de,
    texto_celda,
    titulo,
)


def _explicacion(h: Hallazgo, sangria: str = "    ") -> List[str]:
    lineas = [f"{sangria}- Por qué importa: {h.por_que}", f"{sangria}- Cómo arreglarlo: {h.como}"]
    if h.ejemplo:
        lineas += [f"{sangria}- Ejemplo:", "", f"{sangria}  ```", *[f"{sangria}  {ln}" if ln else "" for ln in h.ejemplo.splitlines()], f"{sangria}  ```", ""]
    return lineas


def _tarea_md(t: dict, sangria: str = "    ") -> List[str]:
    lineas = [f"{sangria}- Por qué importa: {t['por_que']}", f"{sangria}- Cómo arreglarlo: {t['como']}"]
    if t["ejemplo"]:
        lineas += [f"{sangria}- Ejemplo:", "", f"{sangria}  ```", *[f"{sangria}  {ln}" if ln else "" for ln in t["ejemplo"].splitlines()], f"{sangria}  ```", ""]
    return lineas


def _plan_md(informe: Informe, plan: dict) -> str:
    lineas = [f"# Filtro Junior · {titulo(informe)}", ""]
    if informe.puntua:
        lineas += [f"**Nota global: {informe.nota}/100 · {informe.letra} · {informe.etiqueta}**", ""]
    lineas += [informe.resumen, "", " · ".join(meta(informe)), ""]
    if hay_tope(informe):
        lineas += [f"> ⚠️ **Problema de seguridad grave.** La nota global se limita a {datos.tope_secretos()} hasta que lo resuelvas. {causa_del_tope(informe)}", ""]
    for aviso in informe.avisos:
        lineas += [f"> {aviso}", ""]
    p = plan.get("progreso")
    if p:
        d = p["delta"]
        lineas += ["## Tu progreso", "", f"Nota global antes ({p['fecha_anterior']}): **{p['nota_anterior']}** → ahora **{p['nota_actual']}**"
                   + ("" if d is None else f" ({'+' if d > 0 else ''}{d})"), ""]
        lineas.append("- Tareas resueltas: " + (", ".join(p["resueltas"]) or "ninguna todavía"))
        lineas.append("- Tareas nuevas: " + (", ".join(p["nuevas"]) or "ninguna"))
        lineas.append("")
    t = tarea_siguiente(plan)
    if t:
        lineas += ["## Tu siguiente paso", "", f"**{t['titulo']}** (+{t['impacto']:.1f} a tu nota · unas {horas_texto(t['horas'])}):", ""]
        lineas += [f"{x}  " for x in t["detalle"].splitlines()] + [""]
        lineas += _tarea_md(t, "") + [""]
    else:
        lineas += ["## Tu siguiente paso", "", "No queda ninguna tarea pendiente: es el momento de enviar tu candidatura.", ""]
    c = plan.get("candidaturas")
    if c:
        v = c.get("vencida")
        if v:
            lineas += [f"> **Además, no lo dejes pasar:** {v['accion']} · {v['empresa']}. {v['explicacion']}", ""]
        lineas += ["## Esta semana en tus candidaturas", ""]
        if c["esta_semana"]:
            for b in acciones_de_semana(c["esta_semana"]):
                lineas += _bloque_md(b)
            lineas += ["_No suman horas ni nota._", ""]
        else:
            lineas += [f"Esta semana no te toca nada {en_tus_candidaturas(c['total'])}.", ""]
    lineas += ["## Tus áreas", "", "| Área | Peso | Nota | Detalle |", "| --- | --- | --- | --- |"]
    for a in plan["areas"]:
        nota = f"{a['nota']}" if a["con_datos"] else "sin datos"
        lineas.append(f"| {a['nombre']} | {a['peso']} % | {nota} | {a.get('detalle', '')} |")
    lineas.append("")
    if plan["falta"]:
        lineas += ["## Qué falta para completar tu nota", ""]
        lineas += [f"- **{f['nombre']}**: {f['motivo']} Cómo arreglarlo: {f['arreglo']}" for f in plan["falta"]] + [""]
    if plan["tareas"]:
        lineas += [f"## Plan semanal ({plan['horas_semana']} h por semana)", ""]
        for s in plan["semanas"]:
            lineas += [f"### Semana {s['numero']} · {horas_texto(s['horas'])} · nota global estimada {s['nota_estimada']}", ""]
            for t in tareas_de(plan, s["tareas"]):
                crit = " **(crítico)**" if t["critico"] else ""
                lineas.append(f"{t['orden']}. **{t['titulo']}**{crit} (+{t['impacto']:.1f} · {horas_texto(t['horas'])})")
                lineas += [f"    {x}" for x in t["detalle"].splitlines()] + _tarea_md(t)
            lineas.append("")
        resto = tareas_de(plan, plan["mas_adelante"])
        if resto:
            lineas += ["### Más adelante", ""]
            lineas += [f"{t['orden']}. **{t['titulo']}** (+{t['impacto']:.1f} · {horas_texto(t['horas'])})" for t in resto] + [""]
        lineas += [f"Si haces todo el plan, tu nota global estimada es **{plan['nota_final_estimada']}**.", ""]
    lineas.append(f"_{PIE_HTML} · v{informe.version}_")
    return "\n".join(lineas) + "\n"


def _bloque_md(b: Bloque) -> List[str]:
    if b.tipo == "h2":
        return [f"## {b.texto}", ""]
    if b.tipo == "p":
        return [f"_{b.texto}_" if b.suave else b.texto, ""]
    if b.tipo == "lista":
        cabecera = [f"### {b.titulo}", ""] if b.titulo else []
        return cabecera + [f"{n}. {x}" if b.clase == "numerada" else f"- {x}" for n, x in enumerate(b.items, 1)] + [""]
    if b.tipo == "tabla":
        return (["| " + " | ".join(b.cabeceras) + " |", "|" + " --- |" * len(b.cabeceras)]
                + ["| " + " | ".join(c.replace("|", "/") for c in f) + " |" for f in b.filas] + [""])
    if b.tipo == "chips":
        return ([f"### {b.titulo}", ""] if b.titulo else []) + [", ".join(b.items) or "ninguno", ""]
    if b.tipo == "tarjeta":
        return [f"- **{b.titulo}**" + (f" ({b.etiqueta})" if b.etiqueta else "")] + [f"    - {n}: {t}" for n, t in b.lineas] + [""]
    if b.tipo == "codigo":
        return ([f"**{b.titulo}**", ""] if b.titulo else []) + ["```", *b.texto.splitlines(), "```", ""]
    if b.tipo == "chuleta":
        return ([f"### {b.titulo}", "", "**Tu presentación de 2 minutos**", "", b.texto, "", "**Las 5 preguntas más probables**", ""]
                + [x for n, (t, c) in enumerate(b.lineas, 1) for x in (f"{n}. **{t}**", f"    {c}")] + [""])
    return []


def _bloques_md(informe: Informe) -> List[str]:
    if informe.modulo not in CON_BLOQUES_EN_DOCUMENTOS:
        return []
    salida: List[str] = []
    for b in bloques_de(informe):
        salida += _bloque_md(b)
    return salida


def renderizar(informe: Informe, top: int = 5) -> str:
    plan = plan_de(informe)
    if plan:
        return _plan_md(informe, plan)
    lineas = [f"# Filtro Junior · {titulo(informe)}", ""]
    if informe.puntua:
        lineas += [f"**Nota: {informe.nota}/100 · {informe.letra} · {informe.etiqueta}**", ""]
    if informe.resumen:
        lineas += [informe.resumen, ""]
    contexto = meta(informe)
    if contexto:
        lineas += [" · ".join(contexto), ""]
    cmp = informe.comparacion
    if cmp:
        d = cmp.delta(informe.nota)
        lineas.append(f"**Evolución:** {cmp.nota_anterior} → {informe.nota} ({'+' if d > 0 else ''}{d}).")
        if cmp.mejorados:
            lineas.append(f"- Arreglado: {', '.join(cmp.mejorados)}")
        if cmp.empeorados:
            lineas.append(f"- Empeora: {', '.join(cmp.empeorados)}")
        lineas.append("")
    if hay_tope(informe):
        lineas += [f"> ⚠️ **Problema de seguridad grave.** La nota se limita a {datos.tope_secretos()} hasta que lo resuelvas. {causa_del_tope(informe)}", ""]
    for aviso in informe.avisos:
        lineas += [f"> {aviso}", ""]
    prioridades = informe.prioridades
    if informe.puntua and prioridades:
        h = prioridades[0]
        lineas += ["## Tu siguiente paso", "", f"**{h.titulo}** (+{h.perdidos:g} puntos): {h.detalle}", ""]
        lineas += _explicacion(h, "")
        lineas.append("")
    if informe.categorias:
        lineas += ["## Por categorías", "", "| Categoría | Nota |", "| --- | --- |"]
        lineas += [f"| {c.nombre} | {c.porcentaje} % |" for c in informe.categorias]
        lineas.append("")
    repos = repos_de(informe)
    if repos:
        lineas += ["## Proyectos " + ("fijados" if informe.extra.get("fijados") else "más recientes"), "",
                   "| Proyecto | Nota | Primero que arreglar |", "| --- | --- | --- |"]
        for r in repos:
            if r["nota"] is None:
                lineas.append(f"| {r['nombre']} | — | No se pudo auditar: {texto_celda(r['error']).replace('|', '/')} |")
                continue
            primero = r["prioridades"][0][0] if r["prioridades"] else "todo en verde"
            alerta = "secreto expuesto · " if r["critico"] else ""
            lineas.append(f"| [{r['nombre']}]({r['url']}) | {r['nota']} · {r['letra']} | {alerta}{primero} |")
        lineas.append("")
    if informe.puntua and len(prioridades) > 1:
        lineas += ["## Después, por este orden", ""]
        for i, h in enumerate(prioridades[1:top], 2):
            crit = " **(crítico)**" if h.urgente else ""
            lineas.append(f"{i}. **{h.titulo}**{crit} (+{h.perdidos:g} puntos): {h.detalle}")
            lineas += _explicacion(h)
        pot = nota_potencial(informe, top)
        if pot > informe.nota:
            lineas += ["", f"Si arreglas estas prioridades, la nota sube a **{pot}**."]
        lineas.append("")
    oferta = oferta_de(informe)
    if oferta:
        demostrados, nombrados = oferta.get("demostrados"), oferta.get("nombrados")
        if demostrados is None:
            demostrados, nombrados = oferta["reconocidos"], []
        encaje = f" Encaje con tu CV: {round(oferta['encaje'])} %." if oferta.get("encaje") is not None else ""
        lineas += ["## Comparación con la oferta", "",
                   f"La oferta pide {len(oferta['requisitos'])} requisitos que reconozco; tu CV demuestra {len(demostrados)} y nombra "
                   f"{len(nombrados)}.{encaje}", "",
                   f"- Demostrados: {', '.join(demostrados) or 'ninguno'}",
                   f"- Solo nombrados: {', '.join(nombrados) or 'ninguno'}",
                   f"- No aparecen: {', '.join(oferta['faltan']) or 'ninguno'}", "",
                   "Pon un requisito solo si lo tienes, y donde lo demuestras. Si no lo tienes, no lo pongas: "
                   "se descubre en la primera pregunta técnica.", ""]
    por_clase = agrupar_requisitos(informe)
    if por_clase:
        lineas += ["## Qué pide la oferta", ""]
        for nombre, filas in por_clase:
            lineas.append(f"- **{nombre}:** " + ", ".join(r["tecnologia"] + (f" ({TEXTO_REQUISITO[r['estado']]})" if r["estado"] else "") for r in filas))
        lineas.append("")
    senales = senales_de(informe)
    if senales:
        tipos = senales_oferta()["tipos"]
        lineas += ["## Radiografía de la oferta", ""]
        for x in senales:
            lineas += [f"- **{x['titulo']}** ({tipos[x['tipo']]}): {x['explicacion']}", f"    - Pregunta para la entrevista: «{x['pregunta']}»",
                       f"    - En la oferta: «{x['evidencia']}»"]
        lineas.append("")
    repos_cmp = repos_comparados_de(informe)
    if repos_cmp:
        lineas += ["## Lo que demuestran tus repos", ""]
        lineas += [f"- **{r['nombre']}:** {', '.join(r['demuestra']) or 'nada que el CV pueda citar'}" for r in repos_cmp] + [""]
    empresas = empresas_de(informe)
    if empresas:
        cols = list(empresas[0])
        lineas += [f"## Empresas ({len(empresas)})", "", "| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
        lineas += ["| " + " | ".join(texto_celda(f.get(c, "")).replace("|", "/") for c in cols) + " |" for f in empresas]
        lineas.append("")
    lineas += _bloques_md(informe)
    if informe.hallazgos:
        lineas += ["## Todas las comprobaciones", ""]
        for nombre, filas in grupos(informe):
            lineas += [f"### {nombre}", ""]
            for h in filas:
                pts = f"{h.puntos:g}/{h.peso:g}" if h.aplica else "no aplica"
                lineas.append(f"- {ICONO_MD[h.estado]} **{h.titulo}** ({pts}): {h.detalle}")
            lineas.append("")
    lineas.append(f"_{PIE_HTML} · v{informe.version}_")
    return "\n".join(lineas) + "\n"
