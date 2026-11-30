"""Informe HTML de un único archivo, sin recursos externos: fuentes y logo van incrustados."""

from __future__ import annotations

import base64
import re
from functools import lru_cache
from html import escape
from typing import List

from ..nucleo.datos import leer_recurso, senales_oferta, tecnologias, tope_secretos
from ..nucleo.modelo import Hallazgo, Informe
from ..nucleo.puntuacion import nota_potencial, puntos_que_sube
from .bloques import CON_BLOQUES_EN_DOCUMENTOS, Bloque, acciones_de_semana, bloques_de
from .comun import (
    AUTOR,
    ESTADO_REQUISITO,
    ETIQUETA_ESTADO,
    INTRO_ATS,
    NOMBRE_PRODUCTO,
    PIE_HTML,
    TEXTO_REQUISITO,
    agrupar_requisitos,
    ats_de,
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

# (familia, peso, archivo) de marca/fuentes: solo los pesos que se usan.
FUENTES = [
    ("Space Grotesk", 500, "SpaceGrotesk-500.woff2"), ("Space Grotesk", 700, "SpaceGrotesk-700.woff2"),
    ("Inter", 400, "Inter-400.woff2"), ("Inter", 500, "Inter-500.woff2"), ("Inter", 600, "Inter-600.woff2"),
    ("Space Mono", 400, "SpaceMono-400.woff2"), ("Space Mono", 700, "SpaceMono-700.woff2"),
]
e = escape


@lru_cache(maxsize=None)
def _fuentes_css() -> str:
    reglas = []
    for familia, peso, archivo in FUENTES:
        b64 = base64.b64encode(leer_recurso("marca/fuentes/" + archivo)).decode("ascii")
        reglas.append(f"@font-face{{font-family:\"{familia}\";font-weight:{peso};font-style:normal;font-display:swap;"
                      f"src:url(data:font/woff2;base64,{b64}) format(\"woff2\")}}")
    return "\n".join(reglas)


@lru_cache(maxsize=None)
def _css() -> str:
    marca = leer_recurso("marca/colores.css").decode("utf-8")
    # La marca pide Google Fonts; aquí las fuentes van incrustadas, así que se descarta cualquier @import.
    marca = re.sub(r"@import[^;]*;", "", marca)
    informe = leer_recurso("informes/informe.css").decode("utf-8")
    informe += "\n" + leer_recurso("informes/tema_oscuro.css").decode("utf-8")
    # Sin comentarios: cada informe pesa menos y no arrastra notas internas del CSS.
    return re.sub(r"/\*.*?\*/", "", marca + "\n" + informe, flags=re.S).strip() + "\n" + _fuentes_css()


@lru_cache(maxsize=None)
def _icono_svg() -> str:
    return leer_recurso("marca/icono.svg").decode("utf-8").strip()


def _icono_inline() -> str:
    return _icono_svg().replace("<svg ", '<svg aria-hidden="true" focusable="false" ', 1).replace('role="img" aria-label="takedeveasy"', "")


def _favicon() -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(_icono_svg().encode("utf-8")).decode("ascii")


def _clase_pct(pct: int) -> str:
    return "ok" if pct >= 75 else "" if pct >= 50 else "mal"


def _anillo(nota: int) -> str:
    r = 74
    circ = 2 * 3.14159 * r
    dash = circ * nota / 100
    return (f'<div class="ring"><svg width="170" height="170" viewBox="0 0 170 170" aria-hidden="true">'
            f'<circle class="pista" cx="85" cy="85" r="{r}" fill="none" stroke-width="14"/>'
            f'<circle class="valor {_clase_pct(nota)}" cx="85" cy="85" r="{r}" fill="none" stroke-width="14" stroke-linecap="round" '
            f'stroke-dasharray="{dash:.1f} {circ:.1f}"/></svg>'
            f'<div class="num"><b>{nota}</b><span>de 100</span></div></div>')


def _evidencia(h: Hallazgo) -> str:
    if not h.evidencia:
        return ""
    return "<ul class=\"evidencia\">" + "".join(f"<li>{e(x)}</li>" for x in h.evidencia[:6]) + "</ul>"


def _explicacion_de(por_que: str, como: str, ejemplo: str) -> str:
    partes = [f"<div class=\"por-que\"><b>Por qué importa:</b> {e(por_que)}</div>",
              f"<div class=\"como\"><b>Cómo arreglarlo:</b> {e(como)}</div>"]
    if ejemplo:
        partes.append(f"<span class=\"etq-ej\">Ejemplo</span><pre class=\"ejemplo\">{e(ejemplo)}</pre>")
    return "".join(partes)


def _explicacion(h: Hallazgo) -> str:
    """Por qué importa, cómo arreglarlo y, si hay, un ejemplo."""
    return _explicacion_de(h.por_que, h.como, h.ejemplo)


def _siguiente_paso(informe: Informe) -> List[str]:
    prioridades = informe.prioridades
    if not prioridades:
        return []
    h = prioridades[0]
    pot = nota_potencial(informe, 1)
    sube = f" Tu nota subiría a <b>{pot}</b>." if pot > informe.nota else ""
    crit = "<span class=\"crit-tag\">CRÍTICO</span>" if h.urgente else ""
    return [
        "<section class=\"siguiente\" aria-labelledby=\"sig\"><h2 class=\"etiqueta\" id=\"sig\">Tu siguiente paso</h2><div class=\"cuerpo\">",
        f"<h3>{e(h.titulo)}{crit} <span class=\"puntos\">+{puntos_que_sube(informe, h)}</span></h3>",
        f"<div>{e(h.detalle)}{sube}</div>", _evidencia(h), _explicacion(h), "</div></section>",
    ]


def _comparacion(informe: Informe) -> str:
    cmp = informe.comparacion
    if not cmp:
        return ""
    d = cmp.delta(informe.nota)
    clase = "sube" if d > 0 else "baja" if d < 0 else ""
    fecha = f" ({e(cmp.fecha_anterior)})" if cmp.fecha_anterior else ""
    out = [f"<div class=\"cmp\">Antes{fecha}: <b>{cmp.nota_anterior}</b> → ahora <b>{informe.nota}</b> "
           f"<span class=\"{clase}\">({'+' if d > 0 else ''}{d})</span>"]
    if cmp.mejorados:
        out.append(f"<br><span class=\"sube\">✓</span> Arreglado: {e(', '.join(cmp.mejorados))}")
    if cmp.empeorados:
        out.append(f"<br><span class=\"baja\">✗</span> Empeora: {e(', '.join(cmp.empeorados))}")
    if not cmp.mismo_objetivo:
        out.append("<br><span class=\"suave\">El informe anterior era de otro objetivo.</span>")
    out.append("</div>")
    return "".join(out)


def _seccion_nota(informe: Informe) -> List[str]:
    if not informe.puntua:
        return [f"<section class=\"card\" style=\"margin-top:20px\"><p style=\"margin:0\">{e(informe.resumen)}</p></section>"] if informe.resumen else []
    parts = ["<section class=\"card nota\">", _anillo(informe.nota),
             f"<div><div class=\"letra\"><i>{e(informe.letra)}</i>{e(informe.etiqueta)}</div><p>{e(informe.resumen)}</p>"]
    parts.append(_comparacion(informe))
    if hay_tope(informe):
        parts.append(f"<div class=\"alerta\"><b>Problema de seguridad grave.</b> La nota se limita a {tope_secretos()} hasta que lo resuelvas: "
                     "quien revisa descarta un repositorio con credenciales expuestas sin mirar nada más. "
                     f"{e(causa_del_tope(informe))}</div>")
    parts.append("</div></section>")
    return parts


def _avisos(informe: Informe) -> List[str]:
    return [f"<div class=\"panel\">{e(a)}</div>" for a in informe.avisos]


def _categorias(informe: Informe) -> List[str]:
    if not informe.categorias:
        return []
    parts = ["<h2>Por categorías</h2><div class=\"cats\">"]
    for c in informe.categorias:
        pct = c.porcentaje
        parts.append(f"<div class=\"card cat\"><div class=\"arriba\"><span>{e(c.nombre)}</span><span class=\"mono\">{pct} %</span></div>"
                     f"<div class=\"barra\"><span class=\"{_clase_pct(pct)}\" style=\"width:{pct}%\"></span></div></div>")
    parts.append("</div>")
    return parts


def _prioridades(informe: Informe, top: int) -> List[str]:
    resto = informe.prioridades[1:top]
    if not resto:
        return []
    parts = ["<h2>Después, por este orden</h2><div class=\"card\">"]
    for i, h in enumerate(resto, 2):
        crit = "<span class=\"crit-tag\">CRÍTICO</span>" if h.urgente else ""
        parts.append(f"<div class=\"fila\"><div class=\"num-p{' crit' if h.urgente else ''}\">{i}</div><div style=\"flex:1\">"
                     f"<h3>{e(h.titulo)}{crit} <span class=\"puntos\">+{puntos_que_sube(informe, h)}</span></h3><div>{e(h.detalle)}</div>"
                     f"{_evidencia(h)}{_explicacion(h)}</div></div>")
    parts.append("</div>")
    return parts


def _comprobaciones(informe: Informe) -> List[str]:
    parts = ["<h2>Todas las comprobaciones</h2>"]
    for nombre, filas in grupos(informe):
        parts.append(f"<div class=\"card\" style=\"margin-bottom:14px\"><h3>{e(nombre)}</h3>")
        for n, h in enumerate(filas):
            pts = f"{h.puntos:g}/{h.peso:g}" if h.aplica else "—"
            crit = "<span class=\"crit-tag\">CRÍTICO</span>" if h.urgente and h.estado not in ("ok", "no-aplica") else ""
            parts.append(f"<div class=\"chk{' primera' if n == 0 else ''}\"><div><span class=\"chip {h.estado}\">{ETIQUETA_ESTADO[h.estado]}</span></div>"
                         f"<div><b>{e(h.titulo)}</b>{crit}<div>{e(h.detalle)}</div>")
            if h.estado in ("parcial", "falla"):
                parts.append(_evidencia(h) + _explicacion(h))
            parts.append(f"</div><div class=\"pt\">{pts}<small>puntos</small></div></div>")
        parts.append("</div>")
    return parts


def _celda(columna: str, valor) -> str:
    texto = texto_celda(valor)
    if texto.startswith(("http://", "https://")):
        return f"<a href=\"{e(texto)}\" rel=\"noopener noreferrer\">{e(columna)}</a>"
    return e(texto)


def _tabla_empresas(informe: Informe) -> List[str]:
    filas = empresas_de(informe)
    if not filas:
        return []
    cols = list(filas[0])
    parts = [f"<h2>Empresas ({len(filas)})</h2><div class=\"card\" style=\"overflow-x:auto\"><table class=\"tabla\"><thead><tr>"]
    parts.append("".join(f"<th>{e(str(c).capitalize())}</th>" for c in cols) + "</tr></thead><tbody>")
    for f in filas:
        parts.append("<tr>" + "".join(f"<td>{_celda(c, f.get(c, ''))}</td>" for c in cols) + "</tr>")
    parts.append("</tbody></table></div>")
    return parts


def _repos(informe: Informe) -> List[str]:
    repos = repos_de(informe)
    if not repos:
        return []
    parts = [f"<h2>Proyectos {'fijados' if informe.extra.get('fijados') else 'más recientes'}</h2><div class=\"card\">"]
    for n, r in enumerate(repos):
        primera = " primera" if n == 0 else ""
        nombre = f"<a href=\"{e(r['url'])}\" rel=\"noopener noreferrer\">{e(r['nombre'])}</a>" if r["url"] else e(r["nombre"])
        if r["nota"] is None:
            parts.append(f"<div class=\"chk{primera}\"><div><span class=\"chip falla\">Error</span></div><div><b>{nombre}</b>"
                         f"<div>No se pudo auditar: {e(r['error'])}</div></div><div class=\"pt\">—</div></div>")
            continue
        estado = "ok" if r["nota"] >= 75 else "parcial" if r["nota"] >= 50 else "falla"
        crit = "<span class=\"crit-tag\">SECRETO EXPUESTO</span>" if r["critico"] else ""
        lista = "".join(f"<li>{e(titulo_h)} +{perdidos:g}</li>" for titulo_h, perdidos in r["prioridades"])
        parts.append(f"<div class=\"chk{primera}\"><div><span class=\"chip {estado}\">{r['nota']} · {e(r['letra'])}</span></div>"
                     f"<div><b>{nombre}</b>{crit}<div>{e(r['descripcion'])}</div>"
                     + (f"<span class=\"etq-ej\">Primero que arreglar</span><ul class=\"evidencia\">{lista}</ul>" if lista else "")
                     + f"</div><div class=\"pt\">{r['nota']}<small>de 100</small></div></div>")
    parts.append("</div>")
    return parts


def _chips(items, clase) -> str:
    return "<div class=\"chips\">" + ("".join(f"<span class=\"chip {clase}\">{e(x)}</span>" for x in items) or "<span class=\"suave\">ninguno</span>") + "</div>"


def _oferta(informe: Informe) -> List[str]:
    oferta = oferta_de(informe)
    if not oferta:
        return []
    demostrados, nombrados = oferta.get("demostrados"), oferta.get("nombrados")
    if demostrados is None:   # informe guardado antes de distinguir lo demostrado de lo nombrado
        demostrados, nombrados = oferta["reconocidos"], []
    encaje = f" Encaje con tu CV: <b>{round(oferta['encaje'])} %</b>." if oferta.get("encaje") is not None else ""
    return ["<h2>Comparación con la oferta</h2><div class=\"card\">",
            f"<p style=\"margin-top:0\">La oferta pide <b>{len(oferta['requisitos'])}</b> requisitos que reconozco; tu CV demuestra "
            f"<b>{len(demostrados)}</b> y nombra <b>{len(nombrados)}</b>.{encaje} Lo que está en una línea de proyecto o experiencia vale el doble "
            "que lo que solo está en una lista de habilidades, y los imprescindibles valen el doble que los deseables.</p>",
            "<b>Demostrados</b>", _chips(demostrados, "ok"), "<b>Solo nombrados</b>", _chips(nombrados, "parcial"),
            "<b>No aparecen</b>", _chips(oferta["faltan"], "falla"),
            "<div class=\"panel\" style=\"margin-top:0\">Pon un requisito solo si lo tienes, y donde lo demuestras. Si no lo tienes, no lo pongas: "
            "se descubre en la primera pregunta técnica.</div></div>"]


def _requisitos(informe: Informe) -> List[str]:
    """Informe de oferta: lo que pide, por clase, y cómo lo cubre el CV."""
    por_clase = agrupar_requisitos(informe)
    if not por_clase:
        return []
    parts = ["<h2>Qué pide la oferta</h2><div class=\"card\">"]
    if not informe.puntua:
        parts.append("<p style=\"margin-top:0\">Para ver cuáles cubre tu CV, pásalo con <span class=\"mono\">--cv</span> (o súbelo en el panel).</p>")
    for nombre, filas in por_clase:
        parts.append(f"<h3>{e(nombre)}</h3><div class=\"chips\">")
        for r in filas:
            estado = r["estado"]
            nota = f" · {TEXTO_REQUISITO[estado]}" if estado else ""
            por = f" (cubierto por {r['por']})" if r.get("por") else ""
            parts.append(f"<span class=\"chip {ESTADO_REQUISITO[estado]}\">{e(r['tecnologia'] + nota + por)}</span>")
        parts.append("</div>")
    parts.append("</div>")
    return parts


def _radiografia(informe: Informe) -> List[str]:
    senales = senales_de(informe)
    if not senales:
        return []
    tipos = senales_oferta()["tipos"]
    parts = ["<h2>Radiografía de la oferta</h2><div class=\"senales\">"]
    for x in senales:
        parts.append(f"<div class=\"card senal\"><div><span class=\"chip {e(x['tipo'])}\">{e(tipos[x['tipo']])}</span> <b>{e(x['titulo'])}</b></div>"
                     f"<p>{e(x['explicacion'])}</p><div class=\"pregunta\"><b>Pregunta para la entrevista:</b> «{e(x['pregunta'])}»</div>"
                     f"<div class=\"suave\">En la oferta: «{e(x['evidencia'])}»</div></div>")
    parts.append("</div>")
    return parts


def _repos_comparados(informe: Informe) -> List[str]:
    repos = repos_comparados_de(informe)
    if not repos:
        return []
    parts = ["<h2>Lo que demuestran tus repos</h2><div class=\"card\">"]
    for n, r in enumerate(repos):
        parts.append(f"<div class=\"chk{' primera' if n == 0 else ''}\" style=\"grid-template-columns:1fr\"><div><b>{e(r['nombre'])}</b>"
                     f"{_chips(r['demuestra'], 'ok')}</div></div>")
    parts.append("</div>")
    return parts


def _con_marcas(texto: str, resaltados) -> str:
    """El texto escapado, con <mark> en las tecnologías de la oferta."""
    conocidas = tecnologias()
    tramos = []
    for nombre in resaltados:
        rx = conocidas.get(nombre)
        if rx:
            tramos += [m.span() for m in rx.finditer(texto) if m.end() > m.start()]
    fusion: list = []
    for ini, fin in sorted(tramos):
        if fusion and ini <= fusion[-1][1]:
            fusion[-1][1] = max(fusion[-1][1], fin)
        else:
            fusion.append([ini, fin])
    salida, pos = [], 0
    for ini, fin in fusion:
        salida += [e(texto[pos:ini]), f"<mark>{e(texto[ini:fin])}</mark>"]
        pos = fin
    salida.append(e(texto[pos:]))
    return "".join(salida)


def _vista_ats(informe: Informe) -> List[str]:
    ats = ats_de(informe)
    if not ats:
        return []
    parts = ["<h2>Lo que ve un ATS</h2><div class=\"card\">", f"<p style=\"margin-top:0\">{e(INTRO_ATS)}</p>"]
    if ats["resaltados"]:
        parts.append("<p>Van resaltadas las tecnologías de la oferta que aparecen en tu CV.</p>")
    parts.append("<div class=\"ats\" role=\"region\" aria-label=\"Texto del CV tal como lo lee un ATS\" tabindex=\"0\">")
    for ln in ats["lineas"]:
        marca = f"<span class=\"sec\">{e(ats['nombres'].get(ln['seccion'], str(ln['seccion'])))}</span> " if ln.get("seccion") else ""
        parts.append(f"<div>{marca}{_con_marcas(ln['texto'], ats['resaltados'])}</div>")
    parts.append("</div>")
    if ats["detectadas"]:
        parts.append("<p><b>Secciones que detecta:</b></p>" + _chips([ats["nombres"][s] for s in ats["detectadas"]], "ok"))
    if ats["faltan"]:
        parts.append("<p><b>No detecta:</b></p>" + _chips(ats["faltan"], "falla")
                     + "<div class=\"panel\" style=\"margin-top:0\">Un ATS reparte tu CV por secciones según su encabezado. "
                       "Usa los nombres habituales («Proyectos», «Experiencia», «Formación», «Habilidades»), en su propia línea.</div>")
    parts.append("</div>")
    return parts


# ---------------------------------------------------------------------------
# Módulos nuevos: entrevista, demanda, seguimiento y LinkedIn (ver bloques.py)
def _bloque(b: Bloque) -> str:
    if b.tipo == "h2":
        return f"<h2>{e(b.texto)}</h2>"
    if b.tipo == "p":
        clase = ' class="suave"' if b.suave else ""
        return f"<p{clase}>{e(b.texto)}</p>"
    if b.tipo == "lista":
        etiqueta = "ol" if b.clase == "numerada" else "ul"
        return (f"<h3>{e(b.titulo)}</h3>" if b.titulo else "") + f"<{etiqueta} class=\"lista-simple\">" + "".join(f"<li>{e(x)}</li>" for x in b.items) + f"</{etiqueta}>"
    if b.tipo == "tabla":
        cabecera = "".join(f"<th>{e(c)}</th>" for c in b.cabeceras)
        filas = "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in f) + "</tr>" for f in b.filas)
        return f"<div class=\"card\" style=\"overflow-x:auto;margin-top:12px\"><table class=\"tabla\"><thead><tr>{cabecera}</tr></thead><tbody>{filas}</tbody></table></div>"
    if b.tipo == "chips":
        return (f"<h3>{e(b.titulo)}</h3>" if b.titulo else "") + _chips(b.items, b.clase)
    if b.tipo == "tarjeta":
        chip = f"<span class=\"chip {e(b.clase)}\">{e(b.etiqueta)}</span> " if b.etiqueta else ""
        cuerpo = "".join(f"<p><b>{e(n)}:</b> {e(t)}</p>" for n, t in b.lineas)
        return f"<div class=\"card tarjeta\"><div>{chip}<b>{e(b.titulo)}</b></div>{cuerpo}</div>"
    if b.tipo == "codigo":
        return (f"<span class=\"etq-ej\">{e(b.titulo)}</span>" if b.titulo else "") + f"<pre class=\"ejemplo\">{e(b.texto)}</pre>"
    if b.tipo == "chuleta":
        preguntas = "".join(f"<li><b>{e(t)}</b><div>{e(c)}</div></li>" for t, c in b.lineas)
        return (f"<section class=\"card chuleta\"><h3>{e(b.titulo)}</h3><p><b>Tu presentación de 2 minutos</b></p><p>{e(b.texto)}</p>"
                f"<p><b>Las 5 preguntas más probables</b></p><ol class=\"lista-simple\">{preguntas}</ol></section>")
    return ""


def _bloques(informe: Informe) -> List[str]:
    if informe.modulo not in CON_BLOQUES_EN_DOCUMENTOS:
        return []
    return [_bloque(b) for b in bloques_de(informe)]


# ---------------------------------------------------------------------------
# Plan de acción (informe de módulo «plan»)
def _lineas_detalle(texto: str) -> str:
    return "<br>".join(e(x) for x in texto.splitlines())


def _progreso(plan) -> List[str]:
    p = plan.get("progreso")
    if not p:
        return []
    d = p["delta"]
    clase = "sube" if d and d > 0 else "baja" if d and d < 0 else ""
    signo = "" if d is None else f" <span class=\"{clase}\">({'+' if d > 0 else ''}{d})</span>"
    fecha = f" ({e(p['fecha_anterior'])})" if p["fecha_anterior"] else ""
    out = ["<h2>Tu progreso</h2><div class=\"card cmp\">",
           f"Nota global antes{fecha}: <b>{p['nota_anterior']}</b> → ahora <b>{p['nota_actual']}</b>{signo}"]
    if p["resueltas"]:
        out.append("<br><span class=\"sube\">✓</span> Tareas resueltas desde la última vez: " + e(", ".join(p["resueltas"])))
    else:
        out.append("<br>Todavía no has resuelto ninguna tarea de la última vez.")
    if p["nuevas"]:
        out.append("<br><span class=\"baja\">+</span> Tareas nuevas: " + e(", ".join(p["nuevas"])))
    out.append("</div>")
    return out


def _siguiente_tarea(plan) -> List[str]:
    t = tarea_siguiente(plan)
    if not t:
        return ["<div class=\"panel\">No queda ninguna tarea pendiente. Tu candidatura está en verde: es el momento de enviarla.</div>"]
    crit = "<span class=\"crit-tag\">CRÍTICO</span>" if t["critico"] else ""
    ev = "<ul class=\"evidencia\">" + "".join(f"<li>{e(x)}</li>" for x in t["evidencia"][:6]) + "</ul>" if t["evidencia"] else ""
    return [
        "<section class=\"siguiente\" aria-labelledby=\"sig\"><h2 class=\"etiqueta\" id=\"sig\">Tu siguiente paso</h2><div class=\"cuerpo\">",
        f"<h3>{e(t['titulo'])}{crit} <span class=\"puntos\">+{t['impacto']:.1f} a tu nota</span></h3>",
        f"<div>{_lineas_detalle(t['detalle'])}</div><div class=\"suave\">Te llevará unas {horas_texto(t['horas'])}.</div>", ev,
        _explicacion_de(t["por_que"], t["como"], t["ejemplo"]), "</div></section>",
    ]


def _fila_tarea(t) -> str:
    crit = "<span class=\"crit-tag\">CRÍTICO</span>" if t["critico"] else ""
    return (f"<div class=\"fila\"><div class=\"num-p{' crit' if t['critico'] else ''}\">{t['orden']}</div><div style=\"flex:1\">"
            f"<h3>{e(t['titulo'])}{crit} <span class=\"puntos\">+{t['impacto']:.1f} · {horas_texto(t['horas'])}</span></h3>"
            f"<div>{_lineas_detalle(t['detalle'])}</div>{_explicacion_de(t['por_que'], t['como'], t['ejemplo'])}</div></div>")


def _areas(informe: Informe, plan) -> List[str]:
    parts = [p.replace("Por categorías", "Tus áreas") for p in _categorias(informe)]
    detalles = [f"{a['nombre']}: {a['detalle']}" for a in plan["areas"] if a.get("detalle")]
    if detalles:
        parts.append("<div class=\"suave\" style=\"margin-top:10px\">" + "<br>".join(e(d) for d in detalles) + "</div>")
    if plan["falta"]:
        parts.append("<h2>Qué falta para completar tu nota</h2><div class=\"card\">")
        for n, f in enumerate(plan["falta"]):
            parts.append(f"<div class=\"chk{' primera' if n == 0 else ''}\"><div><span class=\"chip no-aplica\">Sin datos</span></div>"
                         f"<div><b>{e(f['nombre'])}</b><div>{e(f['motivo'])}</div>"
                         f"<div class=\"como\"><b>Cómo arreglarlo:</b> {e(f['arreglo'])}</div></div><div></div></div>")
        parts.append("<div class=\"panel\" style=\"margin-bottom:0\">La nota de arriba se calcula solo con las áreas que tienen datos.</div></div>")
    return parts


def _semanas(plan) -> List[str]:
    if not plan["tareas"]:
        return []
    parts = [f"<h2>Plan semanal · {plan['horas_semana']} h por semana</h2>"]
    for s in plan["semanas"]:
        parts.append(f"<div class=\"card\" style=\"margin-bottom:14px\"><div class=\"arriba-sem\"><h3>Semana {s['numero']}</h3>"
                     f"<span class=\"mono\">{horas_texto(s['horas'])} · nota global estimada <b>{s['nota_estimada']}</b></span></div>")
        parts += [_fila_tarea(t) for t in tareas_de(plan, s["tareas"])]
        parts.append("</div>")
    resto = tareas_de(plan, plan["mas_adelante"])
    if resto:
        parts.append("<div class=\"card\"><h3>Más adelante</h3>")
        parts += [_fila_tarea(t) for t in resto]
        parts.append("</div>")
    parts.append(f"<p>Si haces todo el plan, tu nota global estimada es <b>{plan['nota_final_estimada']}</b>.</p>")
    return parts


def _accion_vencida(plan) -> List[str]:
    """Justo debajo de «Tu siguiente paso»: lo que ya no puede esperar de tus candidaturas (sin coral: el único coral es el siguiente paso)."""
    v = (plan.get("candidaturas") or {}).get("vencida")
    if not v:
        return []
    return [f"<div class=\"panel\"><b>Además, no lo dejes pasar:</b> {e(v['accion'])} · {e(v['empresa'])}. {e(v['explicacion'])}</div>"]


def _candidaturas_semana(plan) -> List[str]:
    c = plan.get("candidaturas")
    if not c:
        return []
    parts = ["<h2>Esta semana en tus candidaturas</h2>"]
    if c["esta_semana"]:
        parts += [_bloque(b) for b in acciones_de_semana(c["esta_semana"])]
        parts.append("<p class=\"suave\">Estas acciones no suman horas ni nota: son los mensajes y pasos que tus candidaturas piden esta semana.</p>")
    else:
        parts.append(f"<div class=\"panel\">Esta semana no te toca nada {en_tus_candidaturas(c['total'])}. Buen momento para enviar nuevas.</div>")
    return parts


def _cuerpo_plan(informe: Informe, plan) -> List[str]:
    return (_seccion_nota(informe) + _avisos(informe) + _progreso(plan) + _siguiente_tarea(plan) + _accion_vencida(plan) + _candidaturas_semana(plan)
            + _areas(informe, plan) + _semanas(plan))


def renderizar(informe: Informe, top: int = 5) -> str:
    nombre = titulo(informe)
    fecha = informe.fecha[:16].replace("T", " ")
    cab_meta = "<br>".join(e(m) for m in meta(informe) + ([fecha] if fecha else []))
    nota_txt = f": {informe.nota}/100" if informe.puntua else ""
    parts = [
        "<!doctype html>\n<html lang=\"es\"><head><meta charset=\"utf-8\">",
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
        f"<title>{NOMBRE_PRODUCTO} · por {e(AUTOR)} · {e(nombre)}{nota_txt}</title>",
        f"<link rel=\"icon\" type=\"image/svg+xml\" href=\"{_favicon()}\">",
        f"<style>{_css()}</style></head><body>",
        "<header class=\"cabecera\"><div class=\"wrap\">", _icono_inline(),
        f"<div class=\"marca\"><p class=\"producto\">{NOMBRE_PRODUCTO}</p>"
        "<div class=\"por\">por <span class=\"wm\" aria-label=\"takedeveasy\">take<b>dev</b>easy</span></div></div>",
        f"<div class=\"meta\">{cab_meta}</div></div></header>",
        "<main class=\"wrap\">",
        f"<h1 class=\"objetivo\">{e(nombre)}</h1>",
    ]
    plan = plan_de(informe)
    if plan:
        parts += _cuerpo_plan(informe, plan)
    else:
        parts += _seccion_nota(informe)
        parts += _avisos(informe)
    if plan:
        pass
    elif informe.puntua:
        parts += _siguiente_paso(informe)
        parts += _categorias(informe)
        parts += _repos(informe)
        parts += _prioridades(informe, top)
        parts += _oferta(informe)
    parts += _requisitos(informe)
    parts += _radiografia(informe)
    parts += _repos_comparados(informe)
    parts += _vista_ats(informe)
    parts += _tabla_empresas(informe)
    parts += _bloques(informe)
    if informe.hallazgos:
        parts += _comprobaciones(informe)
    parts.append(f"<footer>{PIE_HTML} · <span class=\"mono\">v{e(informe.version)}</span><br>"
                 "La nota es orientativa: mide señales que quien revisa ve en minutos, no la calidad completa.</footer>")
    parts.append("</main></body></html>")
    return "".join(parts)

