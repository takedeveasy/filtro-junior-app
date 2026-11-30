"""Módulo oferta: lee una oferta como la leería alguien con experiencia en el mercado español.

Clasifica lo que pide (imprescindible, deseable o sin clasificar), la compara con el CV (demostrado, nombrado o falta)
y la radiografía con señales (consultora, salario sin banda, junior que pide experiencia…) y preguntas para la entrevista.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Any, Dict, List, Optional

from ... import __version__
from ...nucleo import datos, puntuacion
from ...nucleo.bm25 import mejores_lineas
from ...nucleo.modelo import Hallazgo, Informe
from ...nucleo.textos import plural
from . import menciones
from .afinidades import afines
from .descarte import motivo as motivo_de_descarte
from .encaje import Cobertura, EvidenciaCV, basta_nombrar, cobertura, estados, porcentaje  # noqa: F401
from .requisitos import CLASES, Requisito, clasificar  # noqa: F401
from .senales import años_de_experiencia, detectar

MODULO = "oferta"


BLOQUES_DE_CODIGO = re.compile(r"<(script|style)\b[^>]*>.*?</\1\s*>", re.I | re.S)


def id_de(tecnologia: str) -> str:
    """Identificador estable de una tecnología: «Node.js» -> «node-js»."""
    s = tecnologia.replace("C#", "c-sharp").replace(".NET", "dotnet")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def primera_linea(texto: str) -> str:
    """Primera línea con contenido, entera (sin recortar); vacía si no hay ninguna."""
    for linea in texto.splitlines():
        limpia = linea.strip().lstrip("#*- ").strip()
        if limpia:
            return limpia
    return ""


def titulo_de(texto: str) -> str:
    """Primera línea con contenido, a modo de título de la oferta."""
    limpia = primera_linea(texto)
    if not limpia:
        return "Oferta"
    return limpia if len(limpia) <= 80 else limpia[:77].rstrip() + "…"


def _clase_txt(clase: str) -> str:
    return {"imprescindible": " como requisito imprescindible", "deseable": " como requisito deseable"}.get(clase, "")


def _gravedad(c: Cobertura) -> str:
    if c.estado == "falta":
        return "alta" if c.clase == "imprescindible" else "media"
    return "media" if c.clase == "imprescindible" else "baja"


def _esfuerzo(c: Cobertura) -> str:
    if c.estado == "nombrado" or basta_nombrar(c.tecnologia):
        return "rapido"
    return "largo" if c.tecnologia in datos.oferta()["esfuerzo_largo"] else "medio"


def _hallazgo(c: Cobertura) -> Hallazgo:
    textos = datos.oferta()["textos"]
    t = c.tecnologia
    etiqueta_clase = datos.oferta()["clases"][c.clase].split(" (")[0]
    otras = " o ".join(c.alternativas)
    if c.estado == "demostrado":
        if c.con:
            detalle = f"Cubierto: la oferta acepta {t} o {otras}, y tu CV demuestra {c.con}."
        elif c.repo:
            detalle = f"Lo demuestra tu repo {c.repo}, pero tu CV no lo cuenta: añádelo a la línea de ese proyecto."
        elif c.por:
            detalle = f"Cubierto: demuestras {c.por}, que ya incluye {t}."
        elif basta_nombrar(t):
            detalle = "Aparece en tu CV."
        else:
            detalle = f"Demostrado en tu CV: «{c.linea}»" if c.linea else "Demostrado en tu CV."
        titulo, por_que, como, ejemplo = f"{t} · demostrado", "La oferta lo pide y tu CV lo demuestra.", "Nada que hacer.", ""
    else:
        clave = "nombrado" if c.estado == "nombrado" else ("falta_nombrar" if basta_nombrar(t) else "falta")
        base = textos[clave]
        datos_txt = {"tecnologia": t, "clase_txt": _clase_txt(c.clase), "ejemplo_nombrar": textos["ejemplos_nombrar"].get(t, "")}
        titulo, por_que, como, ejemplo = (base[k].format(**datos_txt) for k in ("titulo", "por_que", "como", "ejemplo"))
        if c.alternativas:
            por_que += f" La oferta acepta también {otras}: con una de ellas basta."
        detalle = ("Solo aparece nombrado (habilidades, perfil o formación), no en una línea de proyecto o experiencia."
                   if c.estado == "nombrado" else "No aparece en tu CV.")
    categoria = "imprescindible" if c.clase == "imprescindible" else "deseable"
    return Hallazgo(
        id=f"{MODULO}.{id_de(t)}", modulo=MODULO, categoria=categoria, titulo=titulo, peso=c.peso, fraccion=c.valor,
        detalle=f"{etiqueta_clase} · {detalle}", por_que=por_que, como=como,
        evidencia=[f"La oferta dice: «{c.requisito}»"] if len(c.requisito) > len(t) + 3 and c.estado != "demostrado" else [],
        gravedad=_gravedad(c), esfuerzo=_esfuerzo(c), ejemplo=ejemplo,
    )


def _resumen(requisitos: List[Requisito], coberturas: List[Cobertura], senales: List[Dict[str, Any]], con_cv: bool) -> str:
    if not requisitos:
        return ("No reconozco ninguna tecnología en esta oferta. Comprueba que has pegado el texto completo, con la lista de requisitos."
                + (f" Aun así, he encontrado {plural(len(senales), 'señal', 'señales')} en la radiografía." if senales else ""))
    n_imp = sum(1 for r in requisitos if r.clase == "imprescindible")
    pide = (f"La oferta pide {plural(len(requisitos), 'tecnología', 'tecnologías')} ({plural(n_imp, 'imprescindible', 'imprescindibles')}, "
           f"{plural(len(requisitos) - n_imp, 'deseable', 'deseables')} o sin clasificar)")
    if not con_cv:
        return f"{pide} y tiene {plural(len(senales), 'señal', 'señales')}. Pasa tu CV con --cv para ver cuánto encaja."
    demo = sum(1 for c in coberturas if c.estado == "demostrado")
    nomb = sum(1 for c in coberturas if c.estado == "nombrado")
    falta = len(coberturas) - demo - nomb
    return f"{pide}. Tu CV demuestra {demo}, nombra {nomb} y no tiene {falta}."


def analizar(texto: str, evidencia: Optional[EvidenciaCV] = None, objetivo: str = "", cv: str = "", titulo: str = "") -> Informe:
    """Informe de una oferta. Con la evidencia de un CV (`cv.evidencia`) calcula el encaje; sin ella, nota -1."""
    texto = BLOQUES_DE_CODIGO.sub(" ", texto)       # una oferta pegada desde una web trae <script> y <style>: su contenido no son requisitos
    no_programacion = motivo_de_descarte(titulo or titulo_de(texto), texto)
    requisitos = [] if no_programacion else clasificar(texto)    # no es de programación: no se lee como si lo fuera
    senales = detectar(texto)
    coberturas = cobertura(requisitos, evidencia) if evidencia is not None else []
    hallazgos = [_hallazgo(c) for c in coberturas]
    encaje = porcentaje(coberturas) if coberturas else None
    pide_experiencia = next((s for s in senales if s["id"] in ("junior-experiencia", "experiencia-alta")), None)
    if encaje is not None and pide_experiencia:
        encaje = min(encaje, 60.0)      # una oferta que pide años de experiencia no encaja al 75 % con un junior, aunque pida tus tecnologías
    categorias_def = datos.categorias(MODULO)
    avisos: List[str] = []
    exigidos = None if (no_programacion or pide_experiencia) else años_de_experiencia(texto)
    if exigidos:      # lo pide aunque no diga «junior»: la alerta de arriba solo salta con 3 años, o con 2 si dice «junior»; informa, no puntúa
        avisos.append(datos.oferta()["experiencia_pedida"].format(años=plural(exigidos["años"], "año", "años"), linea=exigidos["linea"]))
    sin_reconocer = [] if no_programacion else menciones.sin_reconocer(texto)[: int(datos.oferta()["menciones"]["max"])]
    if sin_reconocer:
        avisos.append(datos.oferta()["menciones"]["aviso"].format(lista=", ".join(sin_reconocer)))
    corta = datos.oferta()["oferta_corta"]
    palabras = len(texto.split())
    if palabras < int(corta["min_palabras"]):      # modo sombra: avisa, no puntúa ni cambia el encaje
        avisos.append(corta["aviso"].format(n=palabras))
    spam = datos.oferta()["posible_spam"]
    for patron in spam["frases"]:
        m = re.search(patron, texto, re.I)
        if m:
            avisos.append(spam["aviso"].format(frase=m.group(0)))
            break
    tono = datos.oferta()["tono"]
    for patron in tono["frases"]:
        m = re.search(patron, texto, re.I)
        if m:
            avisos.append(tono["aviso"].format(frase=m.group(0)))
            break
    if evidencia is not None and not evidencia.hay_secciones:
        avisos.append("No he detectado en tu CV una sección de proyectos ni de experiencia, así que nada cuenta como demostrado. "
                      "Ponles un encabezado claro («Proyectos», «Experiencia»).")
    if not requisitos and not no_programacion:
        avisos.append("No reconozco ninguna tecnología en la oferta: pega el texto completo del anuncio.")
    if no_programacion:
        hallazgos = [Hallazgo(id=f"{MODULO}.no-programacion", modulo=MODULO, categoria="imprescindible", titulo="No es un puesto de programación",
                              peso=0, fraccion=None, detalle=no_programacion,
                              por_que="Esta oferta no es para desarrollar software, así que compararla con tu CV no tiene sentido.",
                              como="Descártala y busca ofertas de desarrollo; si te interesa de verdad, pregunta qué parte es programación.", gravedad="alta")]
        encaje = None
        nota = sin_tope = -1
        categorias, letra, etiqueta = [], "", "No es un puesto de programación"
        avisos.append(no_programacion + " No calculo el encaje.")
    elif hallazgos:
        nota, sin_tope, categorias = puntuacion.puntuar(hallazgos, categorias_def)
        if pide_experiencia and nota > 60:
            nota = sin_tope = 60      # la misma limitación que el porcentaje de encaje: pide años que un junior no tiene
            avisos.append(f"Pide experiencia: {pide_experiencia['evidencia']} Por eso no pasa de 60.")
        letra = puntuacion.tramo(nota)[0]
        etiqueta = datos.etiquetas("oferta")[letra]
    else:
        nota = sin_tope = -1
        categorias, letra, etiqueta = [], "", "Sin CV para comparar" if evidencia is None else "Sin requisitos reconocidos"
    detalle = []
    for i, r in enumerate(requisitos):
        c = coberturas[i] if coberturas else None
        detalle.append({"tecnologia": r.tecnologia, "clase": r.clase, "estado": c.estado if c else None, "valor": c.valor if c else None,
                        "por": c.por if c else None, "linea": r.linea, "o_con": r.alternativas,
                        "estados": estados(r, evidencia) if evidencia is not None else None,
                        "cubierto_con": c.con if c else None})
    mejor = mejores_lineas(requisitos, evidencia.texto_lineas) if (evidencia is not None and evidencia.texto_lineas and requisitos
                                                                      and datos.inteligencia()["sombra"]["bm25"]) else None
    parecidas = afines([d["tecnologia"] for d in detalle if d["estado"] == "falta"], evidencia.niveles)         if (evidencia is not None and datos.inteligencia()["sombra"]["afinidades"]) else []
    return Informe(
        modulo=MODULO, objetivo=objetivo or titulo_de(texto), nota=nota, nota_sin_tope=sin_tope, letra=letra, etiqueta=etiqueta,
        resumen=no_programacion + " No la comparo con tu CV." if no_programacion else _resumen(requisitos, coberturas, senales, evidencia is not None), categorias=categorias, hallazgos=hallazgos, avisos=avisos,
        extra={
            "titulo": titulo or titulo_de(texto), "cv": cv, "encaje": None if encaje is None else round(encaje, 1),
            "requisitos": detalle, "senales": senales, "no_programacion": no_programacion,
            "demostrados": [d["tecnologia"] for d in detalle if d["estado"] == "demostrado"],
            "nombrados": [d["tecnologia"] for d in detalle if d["estado"] == "nombrado"],
            "faltan": [d["tecnologia"] for d in detalle if d["estado"] == "falta"],
            "menciones_sin_reconocer": sin_reconocer,
            **({"mejor_linea": mejor} if mejor is not None else {}),
            **({"afinidades": parecidas} if parecidas else {}),
        },
        version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )
