"""Módulo coherencia: comprueba que lo que dice el CV lo demuestran los repos, y al revés.

- Lo que dices y no demuestras: el CV afirma tests, CI, despliegue o una tecnología y ningún repo lo tiene (gravedad alta).
- Lo que demuestras y no dices: un repo tiene tests, CI, Docker, demo o una tecnología y el CV no la nombra; propone la línea del CV.
- Enlaces: los repos de GitHub que enlaza el CV y no están en la candidatura, y los de la candidatura que el CV no enlaza.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from ... import __version__
from ...nucleo import datos, puntuacion
from ...nucleo.modelo import Categoria, Hallazgo, Informe
from ..cv.lectura import Documento
from ..cv.reglas import lineas_de
from ..oferta import id_de
from .perfil import PerfilRepo, perfil_de  # noqa: F401

MODULO = "coherencia"
LENGUAJES = ["Java", "Kotlin", "JavaScript", "TypeScript", "Python", "C#", "PHP", "Go", "Rust", "Swift", "Dart"]


def _unir(items: List[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " y " + items[-1]


def _linea_con(lineas: List[str], rx: "re.Pattern[str]") -> str:
    for ln in lineas:
        if rx.search(ln):
            return ln if len(ln) <= 140 else ln[:137].rstrip() + "…"
    return ""


def afirmaciones_del_cv(texto: str) -> List[Tuple[str, str, str]]:
    """(clave, nombre visible, línea del CV) de cada cosa que el CV afirma y un repo puede demostrar."""
    cfg = datos.coherencia()
    lineas = lineas_de(texto)
    salida: List[Tuple[str, str, str]] = []
    for clave in ("tests", "ci", "despliegue"):
        rx = re.compile(cfg["afirmaciones"][clave]["cv"], re.I)
        if rx.search(texto):
            salida.append((clave, cfg["afirmaciones"][clave]["nombre"], _linea_con(lineas, rx)))
    verificables = set(cfg["tecnologias_verificables"])
    conocidas = datos.tecnologias()
    for t in datos.encontrar_tecnologias_sin_enlaces(texto):
        if t in verificables:
            salida.append((t, t, _linea_con(lineas, conocidas[t])))
    return salida


def _respaldan(clave: str, perfiles: List[PerfilRepo]) -> List[str]:
    """Nombres de los repos que demuestran la afirmación."""
    def cumple(p: PerfilRepo) -> bool:
        return {"tests": p.tests, "ci": p.ci, "despliegue": p.despliegue}.get(clave, clave in p.tecnologias)
    return [p.nombre for p in perfiles if cumple(p)]


def _hallazgo_cifra_de_tests(texto: str, perfiles: List[PerfilRepo]) -> Optional[Hallazgo]:
    """«40 tests» en el CV y menos de la mitad entre todos los repos: la cifra no se aguanta."""
    base = datos.coherencia()["afirmaciones"]["cifra_tests"]
    dicha = max((int(m.group(1)) for m in re.finditer(base["cv"], texto, re.I)), default=0)
    reales = sum(p.casos for p in perfiles)
    if not dicha or not any(p.tests for p in perfiles) or reales * 2 >= dicha:
        return None
    f = {"cv": dicha, "repos": reales}
    return Hallazgo(id=f"{MODULO}.dices-cifra-tests", modulo=MODULO, categoria="dices", titulo=base["titulo"].format(**f), peso=1.0, fraccion=0.0,
                    detalle=f"Tu CV habla de {dicha} tests y entre todos tus repos cuento {reales}.", por_que=base["por_que"], como=base["como"],
                    evidencia=[f"En el CV: «{_linea_con(lineas_de(texto), re.compile(base['cv'], re.I))}»"], gravedad="alta",
                    esfuerzo=base["esfuerzo"], ejemplo=base["ejemplo"].format(**f))


def _esfuerzo_de(clave: str) -> str:
    if clave in datos.coherencia()["afirmaciones"] and clave != "tecnologia":
        return datos.coherencia()["afirmaciones"][clave]["esfuerzo"]
    return "largo" if clave in datos.oferta()["esfuerzo_largo"] else datos.coherencia()["afirmaciones"]["tecnologia"]["esfuerzo"]


def _hallazgo_dices(clave: str, nombre: str, linea: str, repos: List[str]) -> Hallazgo:
    cfg = datos.coherencia()
    textos = cfg["textos"]["ok"]
    id_h = f"{MODULO}.dices-{clave if clave in cfg['afirmaciones'] else id_de(clave)}"
    if repos:
        return Hallazgo(id=id_h, modulo=MODULO, categoria="dices", titulo=textos["titulo"].format(nombre=nombre.capitalize() if nombre.islower() else nombre),
                        peso=1.0, fraccion=1.0, detalle=textos["detalle"].format(repos=_unir(repos)), por_que=textos["por_que"],
                        como=textos["como"], gravedad="baja", esfuerzo="rapido")
    base = cfg["afirmaciones"].get(clave, cfg["afirmaciones"]["tecnologia"])
    f = {"tecnologia": nombre}
    return Hallazgo(
        id=id_h, modulo=MODULO, categoria="dices", titulo=base["titulo"].format(**f), peso=1.0, fraccion=0.0,
        detalle=f"Tu CV dice «{nombre}» y ninguno de tus repos lo demuestra.", por_que=base["por_que"].format(**f), como=base["como"].format(**f),
        evidencia=[f"En el CV: «{linea}»"] if linea else [], gravedad="alta", esfuerzo=_esfuerzo_de(clave), ejemplo=base["ejemplo"].format(**f))


def _tipo_y_stack(p: PerfilRepo, extra: List[str]) -> str:
    cfg = datos.coherencia()
    presentes = set(p.tecnologias)
    implicadas = datos.cubiertas_por(p.tecnologias)
    back = [t for t in cfg["frameworks_backend"] if t in presentes]
    web = [t for t in cfg["frameworks_web"] if t in presentes and t not in implicadas]
    movil = [t for t in cfg["frameworks_movil"] if t in presentes and t not in implicadas]
    if movil:
        tipo, tecnologias = "app móvil en", movil[:2]
    elif web:
        tipo, tecnologias = "aplicación web en", (web + back)[:2]
    elif back:
        tipo, tecnologias = "API en", back[:2]
    else:
        tipo, tecnologias = "proyecto en", [t for t in LENGUAJES if t in presentes and t not in implicadas][:2]
    for t in extra:
        if t not in tecnologias and len(tecnologias) < 3:
            tecnologias.append(t)
    return f"{tipo} {_unir(tecnologias)}" if tecnologias else "proyecto"


def _hallazgo_no_dices(p: PerfilRepo, cv_texto: str, cv_tecnologias: Set[str]) -> Hallazgo:
    cfg = datos.coherencia()
    textos = cfg["textos"]
    cubiertas = cv_tecnologias | datos.cubiertas_por(cv_tecnologias)
    dice = {c: bool(re.search(cfg["afirmaciones"][c]["cv"], cv_texto, re.I)) for c in ("tests", "ci", "despliegue")}
    cosas: List[str] = []
    if p.tests and p.tests_solidos and not dice["tests"]:
        cosas.append(f"{p.casos} tests" if p.casos else "tests")
    if p.ci and not dice["ci"]:
        cosas.append(f"CI en {p.ci_nombre}")
    if p.docker and "Docker" not in cubiertas:
        cosas.append("Docker")
    if p.demo and not dice["despliegue"]:
        cosas.append("demo desplegada")
    implicadas = datos.cubiertas_por(p.tecnologias)
    saltar = set(cfg["no_se_proponen"]) | {"Docker"}
    hojas = [t for t in p.tecnologias if t in set(cfg["tecnologias_verificables"]) and t not in implicadas and t not in saltar]
    tecnologias_faltan = [t for t in hojas if t not in cubiertas]
    if not cosas and not tecnologias_faltan:
        t = textos["no_dices_ok"]
        return Hallazgo(id=f"{MODULO}.no-dices-{id_de(p.nombre)}", modulo=MODULO, categoria="demuestras", titulo=t["titulo"].format(repo=p.nombre),
                        peso=0.0, fraccion=1.0, detalle=t["detalle"].format(repo=p.nombre), por_que=t["por_que"], como=t["como"],
                        gravedad="baja", esfuerzo="rapido")
    linea = f"{p.nombre}: {_tipo_y_stack(p, tecnologias_faltan)}" + (f" con {_unir(cosas)}" if cosas else "")
    t = textos["no_dices"]
    todo = cosas + tecnologias_faltan
    return Hallazgo(
        id=f"{MODULO}.no-dices-{id_de(p.nombre)}", modulo=MODULO, categoria="demuestras", titulo=t["titulo"].format(repo=p.nombre), peso=0.0,
        fraccion=0.0, detalle=t["detalle"].format(repo=p.nombre, cosas=_unir(todo)), por_que=t["por_que"],
        como=t["como"].format(repo=p.nombre, linea=linea), evidencia=[f"{p.nombre}: {_unir(todo)}"], gravedad="media", esfuerzo="rapido",
        ejemplo=linea)


def enlaces_del_cv(texto: str) -> Set[Tuple[str, str]]:
    """Repos de GitHub (usuario, repo) en minúsculas que enlaza el CV."""
    salida = set()
    for u, r in re.findall(datos.coherencia()["enlace_github"], texto, re.I):
        r = re.sub(r"\.git$", "", r.rstrip(".,;:"))
        if r:
            salida.add((u.lower(), r.lower()))
    return salida


MAX_ENLACES_SUELTOS = 3     # repos con su propia falla «Tu CV no enlaza …»; los demás van en un solo resumen


def _hallazgos_enlaces(perfiles: List[PerfilRepo], enlaces: Set[Tuple[str, str]], usuario: str) -> List[Hallazgo]:
    textos = datos.coherencia()["textos"]
    salida: List[Hallazgo] = []
    sin_enlace: List[str] = []
    conocidos = set()
    for p in perfiles:
        nombre = p.nombre.lower()
        enlazado = (p.github in {f"{u}/{r}" for u, r in enlaces}) or any(r == nombre for _, r in enlaces)
        if p.github:
            conocidos.add(p.github)
        conocidos.add(nombre)
        if enlazado:
            continue
        if len(sin_enlace) >= MAX_ENLACES_SUELTOS:      # K103: con 25 repos no salen 25 tareas, sino 3 y un resumen del resto
            sin_enlace.append(p.nombre)
            continue
        sin_enlace.append(p.nombre)
        t = textos["enlace_sin_poner"]
        dueño = usuario or (p.github.split("/")[0] if p.github else "tu-usuario")
        f = {"repo": p.nombre, "usuario": dueño}
        salida.append(Hallazgo(
            id=f"{MODULO}.enlace-{id_de(p.nombre)}", modulo=MODULO, categoria="enlaces", titulo=t["titulo"].format(**f), peso=0.0, fraccion=0.0,
            detalle=t["detalle"].format(**f), por_que=t["por_que"], como=t["como"], gravedad="media", esfuerzo="rapido", ejemplo=t["ejemplo"].format(**f)))
    resto = sin_enlace[MAX_ENLACES_SUELTOS:]
    if resto:
        t = textos["enlace_sin_poner_resto"]
        f = {"n": len(resto), "lista": ", ".join(resto)}
        salida.append(Hallazgo(
            id=f"{MODULO}.enlace-otros", modulo=MODULO, categoria="enlaces", titulo=t["titulo"].format(**f), peso=0.0, fraccion=0.0,
            detalle=t["detalle"].format(**f), por_que=t["por_que"], como=t["como"], gravedad="baja", esfuerzo="rapido", ejemplo=t["ejemplo"]))
    for u, r in sorted(enlaces):
        if f"{u}/{r}" in conocidos or r in conocidos or (usuario and u != usuario):
            continue
        t = textos["enlace_propuesto"]
        f = {"repo": r, "ruta": f"{u}/{r}"}
        salida.append(Hallazgo(
            id=f"{MODULO}.propuesto-{id_de(u + '-' + r)}", modulo=MODULO, categoria="enlaces", titulo=t["titulo"].format(**f), peso=0.0,
            fraccion=0.0, detalle=t["detalle"].format(**f), por_que=t["por_que"], como=t["como"].format(**f), gravedad="media", esfuerzo="rapido",
            ejemplo=t["ejemplo"].format(**f)))
    return salida


def analizar(doc: Documento, nombre_cv: str, perfiles: List[PerfilRepo], usuario: str = "") -> Informe:
    """Compara el CV con los perfiles de los repos de la candidatura."""
    usuario = usuario.strip().lower().lstrip("@")
    texto = doc.texto
    cv_tecnologias = set(datos.encontrar_tecnologias_sin_enlaces(texto))
    dices = [_hallazgo_dices(clave, nombre, linea, _respaldan(clave, perfiles)) for clave, nombre, linea in afirmaciones_del_cv(texto)]
    cifra = _hallazgo_cifra_de_tests(texto, perfiles)
    if cifra:
        dices.append(cifra)
    demuestras = [_hallazgo_no_dices(p, texto, cv_tecnologias) for p in perfiles]
    enlaces = _hallazgos_enlaces(perfiles, enlaces_del_cv(texto), usuario)
    hallazgos = dices + demuestras + enlaces

    respaldadas = sum(1 for h in dices if h.fraccion == 1.0)
    nota = round(100 * respaldadas / len(dices)) if dices else -1   # sin afirmaciones no hay nada que comprobar: un 100 sería regalado
    if nota > 85 and any(h.fraccion == 0 for h in enlaces):
        nota = 85      # un CV que no enlaza tus repos no «se sostiene» del todo, aunque lo que afirma sea cierto
    nombres = datos.categorias(MODULO)
    categorias = [Categoria("dices", nombres["dices"], respaldadas, len(dices))] if dices else []
    for cid, grupo in (("demuestras", demuestras), ("enlaces", enlaces)):
        todos = [h for h in hallazgos if h.categoria == cid]
        if todos:
            categorias.append(Categoria(cid, nombres[cid], sum(1 for h in todos if h.fraccion == 1.0), len(todos)))
    sin = datos.coherencia()["sin_afirmaciones"]
    letra = puntuacion.tramo(nota)[0] if dices else ""
    etiqueta = datos.etiquetas(MODULO)[letra] if dices else sin["etiqueta"]
    if dices:
        resumen = f"{respaldadas} de las {len(dices)} cosas que dice tu CV (tests, CI, despliegue o tecnologías) las demuestran tus repos."
    else:
        resumen = sin["resumen"]
    avisos = ["Solo se miran los repos de tu candidatura: lo que hiciste en las prácticas o en otros proyectos que no estén aquí cuenta como no demostrado."]
    if not perfiles:
        avisos.append("No hay ningún repo que comparar: añade tus proyectos.")
    return Informe(
        modulo=MODULO, objetivo=nombre_cv, nota=nota, nota_sin_tope=nota, letra=letra, etiqueta=etiqueta, resumen=resumen,
        categorias=categorias, hallazgos=hallazgos, avisos=avisos,
        extra={
            "titulo": "Coherencia entre tu CV y tus repos", "cv": nombre_cv,
            "afirmaciones": {"total": len(dices), "respaldadas": respaldadas},
            "repos_comparados": [{"nombre": p.nombre, "origen": p.origen, "demuestra": _demuestra(p), "tecnologias": p.tecnologias} for p in perfiles],
            "dices_sin_demostrar": [h.titulo for h in dices if h.fraccion == 0],
            "demuestras_sin_decir": [h.titulo for h in demuestras if h.fraccion == 0],
            "enlaces_propuestos": [h.titulo for h in enlaces if h.id.startswith(f"{MODULO}.propuesto-")],
            "enlaces_sin_poner": [h.titulo for h in enlaces if h.id.startswith(f"{MODULO}.enlace-")],
        },
        version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )


def _demuestra(p: PerfilRepo) -> List[str]:
    """Lo que el repo demuestra, en frases cortas para mostrar."""
    salida: List[str] = []
    if p.tests:
        salida.append(f"tests ({p.casos} casos)" if p.casos else "tests")
    if p.ci:
        salida.append(f"CI en {p.ci_nombre}")
    if p.docker:
        salida.append("Docker")
    if p.demo:
        salida.append("demo desplegada")
    implicadas = datos.cubiertas_por(p.tecnologias)
    salida += [t for t in p.tecnologias if t not in implicadas and t != "Docker"]
    return salida


def nota_de(informe: Informe, arreglados: Optional[Set[str]] = None) -> int:
    """Nota de coherencia (0-100) si estuvieran resueltos los hallazgos con esos ids (para estimar el plan)."""
    arreglados = arreglados or set()
    dices = [h for h in informe.hallazgos if h.categoria == "dices"]
    if not dices:
        return -1
    return round(100 * sum(1 for h in dices if h.fraccion == 1.0 or h.id in arreglados) / len(dices))


def resumen_de(informe: Informe) -> Dict[str, Any]:
    """Lo que enseña el panel de la coherencia: nota, cuántas afirmaciones respalda y qué hay que decir o demostrar."""
    ex = informe.extra
    return {"nota": informe.nota, "respaldadas": ex.get("afirmaciones", {}).get("respaldadas", 0), "total": ex.get("afirmaciones", {}).get("total", 0),
            "dices_sin_demostrar": ex.get("dices_sin_demostrar", []), "demuestras_sin_decir": ex.get("demuestras_sin_decir", []),
            "enlaces_propuestos": ex.get("enlaces_propuestos", []), "enlaces_sin_poner": ex.get("enlaces_sin_poner", [])}
