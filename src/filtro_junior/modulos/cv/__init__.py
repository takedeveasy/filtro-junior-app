"""Módulo cv: revisa un CV como lo haría quien lo filtra y, si le das una oferta, lo compara con ella."""

from __future__ import annotations

from datetime import datetime
from typing import Callable, List, Optional

from ... import __version__
from ...nucleo import datos, puntuacion, vinetas
from ...nucleo.bm25 import mejores_lineas
from ...nucleo.hallazgos import construir
from ...nucleo.modelo import Hallazgo, Informe, Resultado
from ..oferta.afinidades import afines
from ..oferta.requisitos import clasificar
from .lectura import Documento, ErrorCV, leer, leer_oferta, leer_oferta_pasada  # noqa: F401
from .reglas import OPCIONALES, REGLAS, Contexto, evidencia, ilegible, lineas_de_logros  # noqa: F401

MODULO = "cv"


def analizar(doc: Documento, nombre_archivo: str, oferta: Optional[str] = None,
             sondeo: Optional[Callable[[str], str]] = None) -> Informe:
    """Pasa todas las reglas al CV. `sondeo` (solo con --online) comprueba que un enlace responde."""
    ctx = Contexto(doc, nombre_archivo, oferta, sondeo)
    activas = {"sondeo": sondeo is not None, "oferta": bool(oferta)}
    hallazgos: List[Hallazgo] = []
    for id, funcion in REGLAS.items():
        if id in OPCIONALES and not activas[OPCIONALES[id]]:
            continue
        try:
            res = funcion(ctx)
        except Exception as exc:  # una regla rota no debe tumbar la revisión
            res = Resultado(None, f"No se pudo comprobar ({exc.__class__.__name__}).")
        hallazgos.append(construir(id, MODULO, res))

    avisos_de_nota: List[str] = []      # sin peso: explica qué mide la nota
    if ilegible(ctx):
        # Sin texto, las demás reglas fallarían todas por no ver nada, y esa nota sería inventada: no se da, y se explica cómo arreglarlo.
        hallazgos = [h for h in hallazgos if h.id == "cv.texto-plano"]
        nota = nota_sin_tope = -1
        letra, categorias = "", []
        sin_texto = datos.ats()["sin_texto_plano" if doc.formato in ("txt", "md") else "sin_texto"]      # un texto plano nunca es «una imagen o un PDF escaneado»
        etiqueta, resumen = sin_texto["etiqueta"], sin_texto["resumen"]
    else:
        nota, nota_sin_tope, categorias = puntuacion.puntuar(hallazgos, datos.categorias(MODULO))
        letra, etiqueta, resumen = puntuacion.tramo(nota)
        avisos_de_nota.append(datos.ats()["nota_formato"])
    extra = {"formato": doc.formato, "paginas": doc.paginas, "palabras": ctx.palabras, "foto": doc.foto}
    avisos = list(doc.avisos) + ([datos.ats()["foto"]["aviso"]] if doc.foto else []) + avisos_de_nota      # aviso sin peso: no cambia la nota
    if ctx.encaje is not None:
        extra["oferta"] = ctx.encaje
        extra["resaltados_ats"] = list(ctx.encaje["requisitos"])
        if ctx.evidencia.texto_lineas and datos.inteligencia()["sombra"]["bm25"]:
            extra["mejor_linea"] = mejores_lineas(clasificar(ctx.oferta), ctx.evidencia.texto_lineas)
        if datos.inteligencia()["sombra"]["afinidades"]:
            parecidas = afines(ctx.encaje["faltan"], ctx.evidencia.niveles)
            if parecidas:
                extra["afinidades"] = parecidas
    # Vista ATS: el texto tal como lo extrae un sistema de selección, con sus secciones marcadas (no va al JSON salvo --incluir-texto).
    cabeceras = {inicio: nombre for nombre, inicio in ctx.secs}
    extra["secciones"] = ctx.nombres_de_secciones
    if not ilegible(ctx) and datos.inteligencia()["sombra"]["vinetas"]:       # en sombra: se enseña, no puntúa
        extra["vinetas"] = vinetas.resumen(lineas_de_logros(ctx))
    extra["texto_ats"] = [{"texto": ln, "seccion": cabeceras.get(i)} for i, ln in enumerate(ctx.lineas)]
    return Informe(
        modulo=MODULO, objetivo=nombre_archivo, nota=nota, nota_sin_tope=nota_sin_tope, letra=letra, etiqueta=etiqueta,
        resumen=resumen, categorias=categorias, hallazgos=hallazgos, avisos=avisos, extra=extra,
        version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )
