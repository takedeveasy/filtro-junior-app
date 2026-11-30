"""Contenido propio de los módulos nuevos (entrevista, demanda, seguimiento, LinkedIn) como bloques sencillos.

Cada módulo describe una vez lo que quiere enseñar y las tres salidas (terminal, HTML y Markdown) lo pintan: así no hay tres copias
del mismo texto. Un bloque es un título, un párrafo, una lista, una tabla, unas etiquetas, una tarjeta, un texto para copiar o la chuleta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..nucleo import datos, vinetas
from ..nucleo.modelo import Informe
from ..nucleo.textos import plural

MODULOS_CON_BLOQUES = ("entrevista", "demanda", "seguimiento", "linkedin")
CON_BLOQUES_EN_DOCUMENTOS = MODULOS_CON_BLOQUES + ("repo", "cv", "oferta")     # el HTML y el Markdown del repo llevan «Lo que vería un tech lead»; los del CV, «Tus líneas, una a una»


@dataclass
class Bloque:
    tipo: str                                   # h2 | p | lista | tabla | chips | tarjeta | codigo | chuleta | aviso
    titulo: str = ""
    texto: str = ""
    items: List[str] = field(default_factory=list)
    cabeceras: List[str] = field(default_factory=list)
    filas: List[List[str]] = field(default_factory=list)
    clase: str = ""                             # chip de la tarjeta o de las etiquetas: ok | parcial | falla | alerta | info | positiva | no-aplica
    etiqueta: str = ""                          # texto del chip de una tarjeta
    lineas: List[Tuple[str, str]] = field(default_factory=list)   # (nombre, texto) de una tarjeta
    suave: bool = False


def h2(texto: str) -> Bloque:
    return Bloque("h2", texto=texto)


def p(texto: str, suave: bool = False) -> Bloque:
    return Bloque("p", texto=texto, suave=suave)


def lista(items: List[str], titulo: str = "") -> Bloque:
    return Bloque("lista", titulo=titulo, items=items)


def tabla(cabeceras: List[str], filas: List[List[str]]) -> Bloque:
    return Bloque("tabla", cabeceras=cabeceras, filas=filas)


def chips(items: List[str], clase: str = "", titulo: str = "") -> Bloque:
    return Bloque("chips", titulo=titulo, items=items, clase=clase)


def tarjeta(titulo: str, lineas: List[Tuple[str, str]], etiqueta: str = "", clase: str = "info") -> Bloque:
    return Bloque("tarjeta", titulo=titulo, lineas=[(a, b) for a, b in lineas if b], etiqueta=etiqueta, clase=clase)


def codigo(texto: str, titulo: str = "") -> Bloque:
    return Bloque("codigo", titulo=titulo, texto=texto)


# ---------------------------------------------------------------------------
# Entrevista
NIVELES = {"basico": "básica", "medio": "intermedia", "reto": "de nivel alto"}


def _preguntas(informe: Informe, hasta: Optional[int]) -> List[Bloque]:
    ex = informe.extra
    preguntas: List[Dict[str, Any]] = ex.get("preguntas", [])
    mostradas = preguntas if hasta is None else preguntas[:hasta]
    salida: List[Bloque] = []
    if ex.get("pitch"):
        salida.append(Bloque("chuleta", titulo="Chuleta para imprimir: tu presentación de 2 minutos y las 5 preguntas más probables", texto=ex["pitch"], items=ex.get("chuleta", []),
                             lineas=[(d["texto"], d["como_responder"]) for d in ex.get("chuleta_detalle", [])]))
    salida.append(h2(f"Preguntas que te pueden hacer ({len(preguntas)})" if hasta is None or len(preguntas) <= hasta else
                     f"Preguntas que te pueden hacer (las {hasta} primeras de {len(preguntas)})"))
    salida.append(p("Van ordenadas por lo que más te conviene preparar: primero los puntos débiles de tu proyecto, después la oferta, tus decisiones, tu tecnología, "
                    "tu código y las preguntas de siempre. Cada una dice por qué te la hacen y cómo responderla con honestidad.", True))
    for n, q in enumerate(mostradas, 1):
        filas = [("Por qué te la hacen", q["por_que_te_la_hacen"]), ("Cómo responder", q["como_responder"])]
        if q.get("repregunta"):
            filas.append(("Si respondes bien, la siguiente", q["repregunta"]))
        filas.append(("Evidencia", " · ".join(q["evidencia"])))
        etiqueta = q["fuente_nombre"] + (f" · {NIVELES[q['nivel']]}" if q.get("nivel") in NIVELES else "")
        salida.append(tarjeta(f"{n}. {q['texto']}", filas, etiqueta, "info"))
    if len(mostradas) < len(preguntas):
        salida.append(p(f"… y {len(preguntas) - len(mostradas)} preguntas más en el informe completo (usa --html para guardarlo)."))
    para_hacer = ex.get("preguntas_para_hacer") or []
    if para_hacer and hasta is None:
        salida.append(h2("Preguntas para hacer tú al final"))
        for q in para_hacer:
            salida.append(tarjeta(q["texto"], [("Por qué la haces", q["por_que_te_la_hacen"]), ("Cómo", q["como_responder"]), ("Evidencia", " · ".join(q["evidencia"]))],
                                  "Para ti", "positiva"))
    elif para_hacer:
        salida.append(p(f"Además, {plural(len(para_hacer), 'pregunta', 'preguntas')} para hacer tú sobre la oferta: están en el informe completo."))
    if ex.get("archivos_clave"):
        salida.append(h2("Archivos que te pueden pedir que expliques"))
        salida.append(lista([f"{a['ruta']} ({a['lineas']} líneas)" for a in ex["archivos_clave"]]))
    return salida


# ---------------------------------------------------------------------------
# Demanda
def _demanda(informe: Informe, hasta: Optional[int]) -> List[Bloque]:
    ex = informe.extra
    salida: List[Bloque] = []
    primero = ex.get("primero", [])
    if primero:
        salida += [h2("Qué aprender o demostrar primero"), p("Por ofertas que lo piden: cada imprescindible cuenta el doble que un deseable.", True),
                   Bloque("lista", items=[x["accion"] for x in primero], clase="numerada")]
    elif ex.get("con_cv"):
        salida += [h2("Qué aprender o demostrar primero"), p("Tu CV ya demuestra todo lo que piden tus ofertas. Es el momento de enviarlas.")]
    tecnologias = ex.get("tecnologias", [])
    if tecnologias:
        filas = tecnologias if hasta is None else tecnologias[:hasta]
        estado = {"demostrado": "demostrado", "nombrado": "solo nombrado", "falta": "falta", None: "—"}
        salida += [h2(f"Qué piden tus ofertas ({len(tecnologias)} tecnologías)"),
                   tabla(["Tecnología", "Imprescindible en", "Deseable en", "Tu CV"],
                         [[t["tecnologia"], str(t["imprescindible"]), str(t["deseable"]), estado[t["estado"]]] for t in filas])]
        if len(filas) < len(tecnologias):
            salida.append(p(f"… y {len(tecnologias) - len(filas)} más en el informe completo.", True))
    m = ex.get("mercado")
    if m:
        lineas = [f"{m['pct_banda']} % publica banda salarial"
                  + (f"; la mediana de las bandas es de {m['mediana_banda']['minimo']:,} a {m['mediana_banda']['maximo']:,} €".replace(",", ".") if m.get("mediana_banda") else ""),
                  f"{m['pct_remoto']} % es en remoto o híbrido", f"{m['pct_consultora']} % es de consultoras",
                  f"{m['pct_junior_con_experiencia']} % pide experiencia aunque dice «junior»"]
        if m.get("ciudades"):
            lineas.append("Ciudades: " + ", ".join(f"{c['ciudad']} ({c['ofertas']})" for c in m["ciudades"][:8])
                          + (f"; {m['sin_ciudad']} sin ciudad clara" if m.get("sin_ciudad") else ""))
        elif m.get("sin_ciudad"):
            lineas.append("No he podido saber la ciudad de ninguna oferta.")
        salida += [h2("El mercado de tus ofertas"), lista(lineas)]
        if not m.get("mediana_banda"):
            salida.append(p("Con al menos 3 bandas salariales publicadas puedo darte la mediana.", True))
    return salida


# ---------------------------------------------------------------------------
# Seguimiento
def _fecha_corta(texto: str) -> str:
    return texto[:10] if texto else "—"


def acciones_de_semana(acciones: List[Dict[str, Any]]) -> List[Bloque]:
    """«Esta semana»: una tarjeta por acción, con el mensaje que toca (y la radiografía si es una oferta)."""
    salida: List[Bloque] = []
    nombres = {m["numero"]: m["titulo"] for m in datos.mensajes()["mensajes"]}
    for a in acciones:
        lineas = [("Qué pasa", a["explicacion"])]
        if a["mensajes"]:
            lineas.append(("Mensaje", "; ".join(f"{n}. {nombres.get(n, '')}" for n in a["mensajes"]) + f" (filtro seguimiento mensaje {a['fila']})"))
        for s in a.get("radiografia", []):
            lineas.append((s["titulo"], "Pregunta: «" + s["pregunta"] + "»"))
        titulo = f"{a['accion']} · {a['empresa']}" + (f" ({a['puesto']})" if a.get("puesto") else "")
        salida.append(tarjeta(titulo, lineas, "Toca ya" if a["vencida"] else "Esta semana", "alerta" if a["vencida"] else "info"))
    return salida


def _seguimiento(informe: Informe, hasta: Optional[int]) -> List[Bloque]:
    ex = informe.extra
    salida: List[Bloque] = [h2("Esta semana")]
    acciones = ex.get("esta_semana", [])
    salida += acciones_de_semana(acciones) if acciones else [p("Esta semana no te toca nada. Buen momento para enviar nuevas candidaturas.")]
    cands = ex.get("candidaturas", [])
    if cands:
        salida += [h2(f"Tus candidaturas ({len(cands)})"),
                   tabla(["N.º", "Empresa", "Puesto", "Estado", "Desde", "Canal"],
                         [[str(c["numero"]), c["empresa"], c["puesto"] or "—", c["estado_texto"], _fecha_corta(c["actualizado"] or c["fecha"]), c["canal"] or "—"] for c in cands])]
    emb = ex.get("embudo", {})
    if emb:
        recuento = [f"{datos.seguimiento()['estados'].get(k, 'Otros')}: {v}" for k, v in emb["recuento"].items() if v]
        salida += [h2("Tu embudo"), lista(recuento or ["Todavía no hay candidaturas."])]
        tasas = emb.get("tasas")
        if tasas:
            salida.append(p(f"Han respondido {emb['respuestas']} de {emb['enviadas']} candidaturas enviadas: {tasas['global']} %."))
            salida.append(tabla(["Canal", "Enviadas", "Respuestas", "Tasa"], [[c["nombre"], str(c["enviadas"]), str(c["respuestas"]), f"{c['tasa']} %"] for c in tasas["por_canal"]]))
            if tasas["por_proyecto"]:
                salida.append(tabla(["Proyecto destacado", "Enviadas", "Respuestas", "Tasa"],
                                    [[c["nombre"], str(c["enviadas"]), str(c["respuestas"]), f"{c['tasa']} %"] for c in tasas["por_proyecto"]]))
        else:
            salida.append(p(emb["frase"], True))
    diagnostico = ex.get("diagnostico") or []
    if diagnostico:
        salida.append(h2("¿Por qué no me responden?"))
        salida += [tarjeta(d["titulo"], [("Qué dicen tus datos", d["texto"])], "Diagnóstico", "info") for d in diagnostico]
    return salida


# ---------------------------------------------------------------------------
# LinkedIn
def _linkedin(informe: Informe, hasta: Optional[int]) -> List[Bloque]:
    ex = informe.extra
    salida: List[Bloque] = []
    palabras = ex.get("palabras_clave") or []
    if palabras:
        salida.append(h2(f"Lo que buscan los reclutadores (según tus {ex.get('total_ofertas', 0)} ofertas)"))
        salida.append(lista([f"{f['tecnologia']}: la piden {f['ofertas']} · en tu LinkedIn: {'sí' if f['en_linkedin'] else 'no'} · "
                             f"en tus repos: {', '.join(f['repos']) if f['repos'] else 'no'}" for f in palabras]))
    propuestas = ex.get("propuestas", [])
    if propuestas:
        salida += [h2("Textos que te propongo"), p("Están hechos con tus datos. Cópialos, cámbialo todo lo que esté en tu mano y léelos en voz alta: "
                                                    "si suenan a plantilla, reescríbelos.", True)]
        salida += [codigo(x["texto"], f"{x['titulo']} · {x['donde']}") for x in propuestas]
    manual = ex.get("manual", [])
    if manual:
        salida += [h2("Lo que el export no trae: revísalo tú"), p("No cuenta para la nota.", True), lista(manual)]
    return salida


def bloques_de(informe: Informe, hasta: Optional[int] = None) -> List[Bloque]:
    """Los bloques propios del módulo del informe. `hasta` limita las filas largas (preguntas, tecnologías) para la terminal."""
    if informe.modulo == "entrevista":
        return _preguntas(informe, hasta)
    if informe.modulo == "demanda":
        return _demanda(informe, hasta)
    if informe.modulo == "seguimiento":
        return _seguimiento(informe, hasta)
    if informe.modulo == "linkedin":
        return _linkedin(informe, hasta) + _acerca_regla(informe) + _frases_que_restan(informe) + _lineas_una_a_una(informe)
    if informe.modulo == "cv":
        return _lineas_una_a_una(informe) + _mejor_linea(informe) + _afinidades(informe)
    if informe.modulo == "oferta":
        return _mejor_linea(informe) + _afinidades(informe)
    if informe.modulo == "repo":
        return _tech_lead(informe, hasta)
    return []


# ---------------------------------------------------------------------------
# CV y LinkedIn: las líneas más flojas
def _lineas_una_a_una(informe: Informe) -> List[Bloque]:
    """«Tus líneas, una a una»: las más flojas de `extra["vinetas"]` con lo que les falta. No puntúa."""
    resumen = informe.extra.get("vinetas")
    if not resumen or not resumen["total"]:
        return []
    t = datos.inteligencia()["informe_vinetas"]
    # «Desarrolladora backend junior.»: una frase corta sin verbo presenta a la persona, no cuenta un logro; no se le pone nota (F5).
    presentacion = lambda x: len(vinetas.PALABRA.findall(x["texto"])) <= t["presentacion_max_palabras"] and not vinetas.analizar(x["texto"]).verbo    # noqa: E731
    lineas = [x for x in resumen["lineas"] if not presentacion(x)]
    if not lineas:
        return []
    if lineas and all(x.get("modelo") is not None for x in lineas):
        # Con modelo (3.7): las flojas las elige él, de la que menos prueba a la que más. Ninguna nota cambia.
        # Las cabeceras («PistaLibre · reservas · enlace», «Puesto · Empresa · fechas») no son viñetas: el modelo no las conoce.
        cabecera = lambda x: sum(x["texto"].count(s) for s in t["separadores_cabecera"]) >= 2      # noqa: E731
        flojas = sorted((x for x in lineas if x["modelo"] < t["minimo_modelo"] and not cabecera(x)), key=lambda x: x["modelo"])[: t["cuantas"]]
        nota = lambda x: round(x["modelo"] * 10)        # noqa: E731
    else:
        flojas = [x for x in lineas if x["puntos"] < t["minimo_flojas"]][: t["cuantas"]]
        nota = lambda x: round(x["puntos"] * 10)        # noqa: E731
    if not flojas:
        return [h2(t["titulo"]), p(t["todas_bien"], True)]
    return [h2(t["titulo"]), p(t["intro"], True),
            lista([t["linea"].format(texto=x["texto"], puntos=nota(x), propuesta=x["propuesta"] or t["sin_propuesta"]) for x in flojas])]


def _acerca_regla(informe: Informe) -> List[Bloque]:
    """«Tu "Acerca de", como lo lee quien recluta»: la regla de docs/PLAN-ACERCA.md en sombra (`extra["acerca"]["regla"]`, A.3). No puntúa."""
    r = (informe.extra.get("acerca") or {}).get("regla")
    if not r:
        return []
    t = datos.inteligencia()["informe_acerca_regla"]
    tecnologias, aprendiendo = ", ".join(r["tecnologias"]), ", ".join(r["aprendiendo"])
    if r["pasa"]:
        frase = t["pasa"].format(tecnologias=tecnologias)
    elif r["tecnologias"]:
        frase = t["sin_rol_ni_uso"].format(tecnologias=tecnologias, primera=r["tecnologias"][0])
    elif r["aprendiendo"]:
        frase = t["solo_aprendiendo"].format(aprendiendo=aprendiendo)
    else:
        frase = t["sin_tecnologias"]
    pie = t["pie_puntua"] if datos.inteligencia()["puntua"].get("acerca_regla") else t["pie"]
    return [h2(t["titulo"]), p(frase), p(pie, True)]


def _frases_que_restan(informe: Informe) -> List[Bloque]:
    """«Frases que restan»: las frases hechas de tu titular y tu «Acerca de» que el modelo aprendió a penalizar (3.6). No puntúa."""
    halladas = informe.extra.get("frases_que_restan")
    if not halladas:
        return []
    t = datos.inteligencia()["informe_frases"]
    return [h2(t["titulo"]), p(t["intro"], True),
            lista([t["fila"].format(donde=t["donde"][tipo], frases=", ".join(f"«{f}»" for f in frases)) for tipo, frases in halladas.items()])]


def _mejor_linea(informe: Informe) -> List[Bloque]:
    """«Qué línea de tu CV responde a cada requisito» (BM25, `extra["mejor_linea"]`). No cambia el encaje."""
    filas = informe.extra.get("mejor_linea")
    if not filas:
        return []
    t = datos.inteligencia()["bm25"]
    oferta = informe.extra.get("oferta") or {}
    tiene = set(oferta.get("demostrados", [])) | set(oferta.get("nombrados", []))        # el encaje ya lo cuenta: no digas «ninguna línea» de algo que sí está (el inglés, en Idiomas)
    items = [t["fila"].format(tecnologia=f["tecnologia"], linea=f["linea"]) if f["linea"]
             else f"{f['tecnologia']}: {t['en_otra_seccion'] if f['tecnologia'] in tiene else t['sin_respuesta']}."
             for f in filas[: t["max_requisitos"]]]
    return [h2(t["titulo"]), p(t["intro"], True), lista(items)]


def _afinidades(informe: Informe) -> List[Bloque]:
    """«Lo que cuenta a medias»: lo que falta pero se parece a algo que el CV tiene (`extra["afinidades"]`). No cambia el encaje."""
    filas = informe.extra.get("afinidades")
    if not filas:
        return []
    t = datos.inteligencia()["afinidades"]
    return [h2(t["titulo"]), p(t["intro"], True),
            lista([t["fila"].format(requisito=f["requisito"], tienes=f["tienes"], porcentaje=round(f["factor"] * 100)) for f in filas])]


# ---------------------------------------------------------------------------
# Repo: la revisión del código
def _tech_lead(informe: Informe, hasta: Optional[int]) -> List[Bloque]:
    """«Lo que vería un tech lead en tu código»: lo que ha medido el análisis estático (`extra["codigo"]`), en frases con su ruta. No puntúa."""
    resumen = informe.extra.get("codigo")
    if not resumen:
        return []
    t = datos.inteligencia()["informe_codigo"]
    ejemplos = lambda hechos, clave: ", ".join(f"`{h['donde']}`" for h in hechos[:3]) or clave    # noqa: E731
    frases: List[str] = []
    for f in resumen["funciones"]["peores"][:3]:
        partes = [t["partes"][m].format(**f) for m in f["motivos"]]
        frases.append(t["funcion"].format(nombre=f["nombre"], donde=f["donde"], partes=", ".join(partes[:-1]) + " y " + partes[-1] if len(partes) > 1 else partes[0]))
    pruebas = resumen["tests"]
    if pruebas["sin_asercion"]:
        plantilla = t["tests_sin_asercion"]["uno" if pruebas["sin_asercion"] == 1 else "varios"]
        frases.append(plantilla.format(n=pruebas["sin_asercion"], ejemplos=ejemplos(pruebas["ejemplos_sin_asercion"], "")))
    if pruebas.get("con_espera"):
        plantilla = t["tests_con_espera"]["uno" if pruebas["con_espera"] == 1 else "varios"]
        frases.append(plantilla.format(n=pruebas["con_espera"], ejemplos=ejemplos(pruebas["ejemplos_con_espera"], "")))
    if pruebas["nombres_vacios"]:
        n_vacios = pruebas.get("total_nombres_vacios", len(pruebas["nombres_vacios"]))
        plantilla = t["nombres_vacios"]["uno" if n_vacios == 1 else "varios"]
        frases.append(plantilla.format(n=n_vacios, ejemplos=ejemplos(pruebas["nombres_vacios"], "")))
    repetido = resumen["duplicado"]
    if repetido["bloques"] and repetido["porcentaje"] >= t["duplicado_minimo"]:
        mayor = repetido["bloques"][0]
        frases.append(t["duplicado"].format(porcentaje=str(repetido["porcentaje"]).replace(".", ","), ejemplo=f"`{mayor['donde']}` y `{mayor['otro']}`"))
    huele = resumen["olores"]
    for c in huele["capas_saltadas"][:2]:
        frases.append(t["capa_saltada"].format(**c))
    if huele["codigo_comentado"]:
        frases.append(t["codigo_comentado"].format(**huele["codigo_comentado"][0]))
    if huele["numeros_magicos"] >= t["numeros_magicos_minimo"]:
        frases.append(t["numeros_magicos"].format(n=huele["numeros_magicos"], donde=f"`{huele['archivos_con_numeros_magicos'][0]['donde']}`"))
    n_letras = huele.get("total_nombres_de_una_letra", len(huele["nombres_de_una_letra"]))
    if n_letras >= t["nombres_de_una_letra_minimo"]:
        primero = huele["nombres_de_una_letra"][0]
        frases.append(t["nombres_de_una_letra"].format(n=n_letras, nombre=primero["nombre"], donde=f"`{primero['donde']}`"))
    if not frases:
        return []
    return [h2(t["titulo"]), p(t["intro"], True), lista(frases if hasta is None else frases[:hasta])]


