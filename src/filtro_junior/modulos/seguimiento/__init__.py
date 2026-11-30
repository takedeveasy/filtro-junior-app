"""Módulo seguimiento: tus candidaturas en `candidaturas.csv`, lo que toca hacer esta semana y el mensaje de cada momento.

No puntúa: devuelve un `Informe` sin nota (`nota = -1`) con las candidaturas, «Esta semana» y el embudo en `extra`.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

from ... import __version__
from ...nucleo import datos
from ...nucleo.modelo import Informe
from ...nucleo.textos import plural
from . import mensajes  # noqa: F401
from .reglas import (  # noqa: F401
    diagnostico,
    dias_desde,
    embudo,
    esta_semana,
    mensaje_de_envio,
    mensajes_por_enviar,
    mensajes_que_tocan,
    recuento,
)  # noqa: F401
from .tabla import (  # noqa: F401
    ARCHIVO,
    ErrorSeguimiento,
    Fila,
    Tabla,
    buscar_fila,
    cambiar_estado,
    clave_empresa,
    guardar,
    leer,
    marcar_hecha,
    normalizar_estado,
    nueva_fila,
    parsear_fecha,
)

MODULO = "seguimiento"
TIPO_EMPRESA = "Empresa"

# Dada una candidatura en estado «oferta», su oferta guardada en ofertas/ y la radiografía de ésta, si existe.
BuscarOferta = Callable[[Fila], Optional[Tuple[str, List[Dict[str, Any]]]]]


def _fila_a_dict(f: Fila, hoy: date) -> Dict[str, Any]:
    return {"numero": f.numero, "empresa": f.empresa, "tipo": f.get("tipo"), "puesto": f.get("puesto"), "canal": f.get("canal"),
            "contacto": f.get("contacto"), "enlace": f.get("enlace"), "proyecto_destacado": f.get("proyecto_destacado"),
            "estado": f.estado, "estado_texto": f.etiqueta_estado, "idioma": f.idioma, "fecha": f.get("fecha"), "actualizado": f.get("actualizado"),
            "dias": dias_desde(f, hoy), "notas": f.get("notas")}


def _resumen(tabla: Tabla, acciones: List[Dict[str, Any]], emb: Dict[str, Any]) -> str:
    n = len(tabla.validas())
    if not n:
        return "Todavía no tienes ninguna candidatura apuntada. Añade la primera con «filtro seguimiento añadir», desde la pantalla Candidaturas o importando ofertas."
    partes = [f"{n} candidatura{'s' if n != 1 else ''}", f"{emb['enviadas']} enviada{'s' if emb['enviadas'] != 1 else ''}"]
    if emb["respuestas"]:
        partes.append(f"{emb['respuestas']} con respuesta")
    por_enviar = mensajes_por_enviar(acciones)
    texto = " · ".join(partes) + "."
    if acciones:
        texto += f" Esta semana tienes {len(acciones)} cosa{'s' if len(acciones) != 1 else ''} que hacer"
        texto += f" ({por_enviar} mensaje{'s' if por_enviar != 1 else ''} que enviar)." if por_enviar else "."
    else:
        texto += " Esta semana no te toca nada: buen momento para enviar nuevas candidaturas."
    return texto


def analizar(tabla: Tabla, hoy: date, buscar_oferta: Optional[BuscarOferta] = None, encaje_medio: Optional[float] = None) -> Informe:
    """Informe del seguimiento: tabla, «Esta semana», embudo y, con candidaturas suficientes, por qué no te responden."""
    acciones = esta_semana(tabla, hoy)
    if buscar_oferta:
        por_numero = {f.numero: f for f in tabla.validas()}
        for a in acciones:
            if a["regla"] == "oferta":
                encontrada = buscar_oferta(por_numero[a["fila"]])
                if encontrada:
                    a["oferta"], a["radiografia"] = encontrada
    emb = embudo(tabla)
    avisos = list(tabla.avisos)
    desconocidos = sorted({f.get("estado") for f in tabla.validas() if f.estado not in datos.seguimiento()["estados"] and f.get("estado")})
    if desconocidos:
        avisos.append("Hay estados que no reconozco (" + ", ".join(f"«{d}»" for d in desconocidos) + "): los dejo como están. "
                      "Los estados son: " + ", ".join(datos.seguimiento()["estados"]) + ".")
    return Informe(
        modulo=MODULO, objetivo=str(tabla.ruta), nota=-1, nota_sin_tope=-1, letra="", etiqueta="", resumen=_resumen(tabla, acciones, emb),
        categorias=[], hallazgos=[], avisos=avisos,
        extra={"titulo": "Seguimiento de tus candidaturas", "hoy": hoy.isoformat(), "candidaturas": [_fila_a_dict(f, hoy) for f in tabla.validas()],
               "recuento": emb["recuento"], "esta_semana": acciones, "mensajes_por_enviar": mensajes_por_enviar(acciones), "embudo": emb,
               "diagnostico": diagnostico(tabla, emb, encaje_medio)},
        version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )


def añadir(tabla: Tabla, empresa: str, hoy: date, estado: str = "por-enviar", puesto: str = "", enlace: str = "", **campos: str) -> Fila:
    """Apunta una candidatura nueva (sin guardar). Falla si el estado no existe o si ya tienes esa misma candidatura."""
    nuevo = normalizar_estado(estado)
    if nuevo not in datos.seguimiento()["estados"]:
        raise ErrorSeguimiento(f"«{estado}» no es un estado. Los estados son: {', '.join(datos.seguimiento()['estados'])}.")
    clave = clave_empresa(empresa)
    for f in tabla.validas():
        if clave and clave_empresa(f.empresa) == clave and (f.get("puesto").lower() == puesto.strip().lower() or (enlace and f.get("enlace") == enlace)):
            raise ErrorSeguimiento(f"Ya tienes esa candidatura apuntada (la número {f.numero}: {f.empresa}" + (f", {f.get('puesto')}" if f.get("puesto") else "")
                                   + f"). Cambia su estado con: filtro seguimiento estado {f.numero} ESTADO")
    return nueva_fila(tabla, empresa, hoy, nuevo, puesto=puesto, enlace=enlace, **campos)


def añadir_empresas(tabla: Tabla, empresas: List[Dict[str, Any]], hoy: date) -> Dict[str, int]:
    """Añade cada empresa del informe de `filtro empresas` como «por enviar», sin duplicar (nombre normalizado). No guarda."""
    existentes = {clave_empresa(f.empresa) for f in tabla.filas if f.empresa}
    añadidas = repetidas = omitidas = 0
    for e in empresas:
        nombre = str(e.get("nombre", "")).strip()
        if not nombre or e.get("tipo", TIPO_EMPRESA) != TIPO_EMPRESA:
            omitidas += 1
            continue
        clave = clave_empresa(nombre)
        if clave in existentes:
            repetidas += 1
            continue
        existentes.add(clave)
        perfiles = e.get("perfiles") or 0
        notas = f"{plural(perfiles, 'perfil', 'perfiles')} en GitHub" if perfiles else "Organización en GitHub"
        nueva_fila(tabla, nombre, hoy, "por-enviar", tipo=TIPO_EMPRESA, canal=datos.seguimiento()["canal_espontanea"],
                   enlace=e.get("web") or e.get("github") or "", notas=notas,
                   proxima_accion="Mirar su web, sus ofertas y quién lleva el equipo")
        añadidas += 1
    return {"añadidas": añadidas, "repetidas": repetidas, "omitidas": omitidas}
