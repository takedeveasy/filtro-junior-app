"""Módulo entrevista: prepara la entrevista técnica a partir de lo que has hecho (tu repo), la oferta y tu CV.

Es determinista y no usa IA: cada pregunta sale de una plantilla de `datos/entrevista.json` que se activa con algo encontrado en el
repo, en la oferta o en el CV. No puntúa: devuelve un `Informe` sin nota (`nota = -1`) con las preguntas en `extra["preguntas"]`.
"""

from __future__ import annotations

import random
import re
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ... import __version__
from ...nucleo import datos
from ...nucleo.modelo import Informe
from ..coherencia.perfil import PerfilRepo
from ..repo.clase import es_readme_de_plantilla, etiqueta_demo, frase_demo, nombre_de_clase, stack_visible
from ..repo.ficha import primera_frase
from ..repo.repo import Repo
from . import codigo as lectura_de_codigo

MODULO = "entrevista"
DIRECCIONES = ("te_hacen", "haces_tu")
CLASES_CON_SU_LINTER = ("infra", "datos")     # su herramienta no depende del lenguaje (terraform fmt, nbqa): su variante gana a la del stack


class _Datos(dict):
    """Para `str.format_map`: lo que no se sabe queda como un hueco entre corchetes en lugar de fallar."""

    def __missing__(self, clave: str) -> str:
        if clave == "detalle":      # el detalle del hallazgo acompaña a la pregunta, pero sin él la pregunta se entiende igual
            return ""
        if clave in ("validacion", "linter"):     # herramientas del stack: sin saber cuál es, el texto neutro
            return lectura_de_codigo.cfg()["por_stack"]["sin_stack"][clave]
        return datos.entrevista()["sin_dato"]


def _rellenar(texto: str, valores: Dict[str, Any]) -> str:
    return " ".join(texto.format_map(_Datos(valores)).split())


def _unir(items: List[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " y " + items[-1]


def _pregunta(texto: str, por_que: str, como: str, fuente: str, evidencia: List[str], probabilidad: int, **extra: Any) -> Dict[str, Any]:
    return {"texto": texto, "por_que_te_la_hacen": por_que, "como_responder": como, "fuente": fuente, "fuente_nombre": datos.entrevista()["fuentes"][fuente],
            "evidencia": evidencia, "probabilidad": probabilidad, **extra}


# ---------------------------------------------------------------------------
# Lo que se encuentra en el repo
def archivos_clave(repo: Repo) -> List[Dict[str, Any]]:
    """Los archivos de código más grandes (sin tests, dependencias ni generados), con su número de líneas."""
    cfg = datos.entrevista()["codigo"]
    excluir = re.compile(cfg["excluir"], re.I)
    candidatos = [f for f in repo.archivos if Path(f).suffix.lower() in cfg["extensiones"] and not excluir.search(f)]
    candidatos.sort(key=lambda f: (-repo.tamano(f), f))
    salida = []
    for f in candidatos[: int(cfg["max_archivos"])]:
        texto = repo.leer(f)
        salida.append({"ruta": f, "lineas": len(texto.splitlines()) if texto else 0, "bytes": repo.tamano(f)})
    salida.sort(key=lambda a: (-a["lineas"], a["ruta"]))      # se informa en líneas, así que se ordena por líneas
    return salida


def _carpetas(repo: Repo) -> List[str]:
    """Carpetas «de arquitectura» que usa el repo (controller, service, components…) con su primera ruta."""
    buscadas = set(datos.entrevista()["decisiones"]["estructura"]["carpetas"])
    vistas: Dict[str, str] = {}
    for f in repo.archivos:
        partes = f.split("/")[:-1]
        for i, p in enumerate(partes):
            if p.lower() in buscadas and p.lower() not in vistas:
                vistas[p.lower()] = "/".join(partes[: i + 1]) + "/"
    return list(vistas.values())


def _autenticacion(repo: Repo) -> List[str]:
    cfg = datos.entrevista()["decisiones"]["autenticacion"]
    por_ruta = [f for f in repo.archivos if re.search(cfg["ruta"], f, re.I) and Path(f).suffix.lower() in (".java", ".kt", ".py", ".js", ".ts", ".tsx", ".php", ".cs")]
    manifiestos = [f for f in repo.archivos if re.search(datos.coherencia()["manifiestos"], f, re.I)][:20]
    por_contenido = [f for f in manifiestos if re.search(cfg["contenido"], repo.leer(f, 200_000), re.I)]
    return (por_ruta + por_contenido)[:3]


def _url_demo(informe: Informe) -> str:
    for h in informe.hallazgos:
        if h.id == "repo.demo" and h.estado == "ok":
            return next((e for e in h.evidencia if e.startswith("http")), "")
    return ""


def _decisiones(repo: Repo, perfil: PerfilRepo, informe: Informe, proyecto: str) -> List[Dict[str, Any]]:
    cfg = datos.entrevista()["decisiones"]
    salida: List[Dict[str, Any]] = []
    for t in (x for x in perfil.tecnologias if x in (perfil.fuera_de_compose or perfil.tecnologias)):
        alternativa = cfg["base-de-datos"]["alternativas"].get(t)
        if alternativa:
            c = cfg["base-de-datos"]
            salida.append(_pregunta(_rellenar(c["texto"], {"tecnologia": t, "alternativa": alternativa, "proyecto": proyecto}), c["por_que"], c["como"],
                                    "decisiones", [f"Tu proyecto usa {t}"], c["probabilidad"], clave="base-de-datos", tecnologia=t))
            break
    carpetas = _carpetas(repo)
    if len(carpetas) >= 2:
        c = cfg["estructura"]
        nombres = [x.rstrip("/").split("/")[-1] for x in carpetas[:4]]
        salida.append(_pregunta(_rellenar(c["texto"], {"proyecto": proyecto, "carpetas": ", ".join(nombres)}), c["por_que"], c["como"], "decisiones",
                                carpetas[:4], c["probabilidad"], clave="estructura"))
    auth = _autenticacion(repo)
    if auth:
        c = cfg["autenticacion"]
        salida.append(_pregunta(_rellenar(c["texto"], {"proyecto": proyecto}), c["por_que"], c["como"], "decisiones", auth, c["probabilidad"], clave="autenticacion"))
    if perfil.despliegue or repo.buscar(r"(^|/)(render\.yaml|vercel\.json|netlify\.toml|fly\.toml|Procfile|app\.yaml)$"):
        c = cfg["despliegue"]
        evidencia = [_url_demo(informe)] if _url_demo(informe) else repo.buscar(r"(^|/)(render\.yaml|vercel\.json|netlify\.toml|fly\.toml|Procfile|app\.yaml)$")[:2]
        salida.append(_pregunta(_rellenar(c["texto"], {"proyecto": proyecto}), c["por_que"], c["como"], "decisiones", evidencia or ["Tu proyecto tiene configuración de despliegue"],
                                c["probabilidad"], clave="despliegue"))
    if perfil.ci:
        c = cfg["ci"]
        salida.append(_pregunta(_rellenar(c["texto"], {"proyecto": proyecto}), c["por_que"], c["como"], "decisiones", [f"CI en {perfil.ci_nombre}"],
                                c["probabilidad"], clave="ci"))
    return salida


def _elegir(preguntas: List[Dict[str, Any]], n: int, rng: random.Random) -> List[Dict[str, Any]]:
    """`n` preguntas al azar, con más opciones para las más probables (muestreo ponderado sin repetición)."""
    return sorted(preguntas, key=lambda q: rng.random() ** (1.0 / max(1, int(q["probabilidad"]))), reverse=True)[:n]


EXTENSIONES_CON_CODIGO = re.compile(r"\.(?:java|kt|kts|scala|cs|py|js|jsx|ts|tsx|php|rb|go|rs|swift|dart|sql|xml|ya?ml|properties|gradle|html?|css|scss|vue|svelte)$", re.I)
MAX_ARCHIVOS_PREMISA = 400


def _repo_contiene(repo: Repo, patron: str) -> bool:
    """¿Alguno de los archivos de código del repo (hasta `MAX_ARCHIVOS_PREMISA`) contiene el patrón?"""
    rx = re.compile(patron)
    return any(rx.search(repo.leer(f)) for f in [f for f in repo.archivos if EXTENSIONES_CON_CODIGO.search(f)][:MAX_ARCHIVOS_PREMISA])


def _con_premisa_cumplida(preguntas: List[Dict[str, Any]], repo: Repo) -> List[Dict[str, Any]]:
    """Quita las preguntas que dan por hecho algo que el repo no tiene («¿dónde has usado @Transactional?» sin ningún @Transactional)."""
    reglas = [(re.compile(r["pregunta"]), r["repo"]) for r in datos.entrevista().get("premisas", [])]
    salida = []
    for q in preguntas:
        necesarias = [patron for rx, patron in reglas if rx.search(q["texto"])]
        if all(_repo_contiene(repo, patron) for patron in necesarias):
            salida.append(q)
    return salida


def _de_stack(repo: Repo, perfil: PerfilRepo, proyecto: str, rng: random.Random) -> List[Dict[str, Any]]:
    """Preguntas por cada tecnología del repo con plantilla (primero los frameworks). Cada tanda saca otras del banco."""
    cfg = datos.entrevista()
    plantillas = cfg["stack"]
    web = repo.clase in ("", "web-front", "web-full", "web-back")
    presentes = [t for t in perfil.tecnologias if (t != "Java" or "Kotlin" not in perfil.tecnologias) and (t not in ("HTML", "CSS") or web) and (t != ".NET" or repo.clase not in ("videojuego", "movil"))]
    if perfil.tests and "Testing" not in presentes:
        presentes.append("Testing")
    if perfil.ci:
        presentes.append("CI/CD")
    if repo.es_git:
        presentes.append("Git")
    if set(presentes) & {"Spring Boot", "Express", "NestJS", "FastAPI", "Django", "Flask", "Laravel", "Symfony"}:
        presentes.append("REST")
    plantillas = {t: _con_premisa_cumplida(qs, repo) for t, qs in plantillas.items()}
    frameworks = set(datos.implicaciones())
    orden = list(datos.tecnologias())
    elegidas = sorted((t for t in dict.fromkeys(presentes) if t in plantillas),
                      key=lambda t: (t not in frameworks, orden.index(t) if t in orden else 999))
    salida: List[Dict[str, Any]] = []
    for n, t in enumerate(elegidas[: int(cfg["max_tecnologias"])]):
        propias = [q for q in plantillas[t] if web or not SOLO_WEB.search(q["texto"])]     # sin ASP.NET en un juego ni en una app de escritorio
        for q in _elegir(propias or plantillas[t], 3 if n < 2 else 2, rng):
            valores = {"proyecto": proyecto}
            salida.append(_pregunta(_rellenar(q["texto"], valores), _rellenar(q["por_que"], valores), _rellenar(q["como"], valores), "stack",
                                    [f"Tu proyecto usa {t}" if t in perfil.tecnologias else f"Tu proyecto tiene {t}"], q["probabilidad"], tecnologia=t,
                                    repregunta=_rellenar(q.get("repregunta", ""), valores), nivel=q.get("nivel", "medio")))
    return salida


_YA_DICE_ARREGLALO = re.compile(r"antes de la entrevista|mejor aún|\bmejor:|añádelo antes|despliégala antes", re.I)


def _contradice(id_hallazgo: str, perfil: Optional[PerfilRepo]) -> bool:
    """¿La pregunta diría algo que el perfil del repo desmiente (por ejemplo, «no veo tests» cuando sí los hay)?"""
    regla = datos.entrevista()["contradicen_perfil"].get(id_hallazgo)
    if perfil is None or not regla:
        return False
    return {"tests": bool(perfil.tests), "ci": bool(perfil.ci), "demo": bool(perfil.demo),
            "sin_ci": not perfil.ci, "sin_tests": not perfil.tests}.get(regla, False)


def _debiles(informe: Informe, proyecto: str, archivo: str, perfil: Optional[PerfilRepo] = None, clase: str = "") -> List[Dict[str, Any]]:
    """Cada hallazgo no resuelto de gravedad crítica, alta o media, convertido en la pregunta incómoda y en cómo contestarla con honestidad."""
    cfg = datos.entrevista()
    salida: List[Dict[str, Any]] = []
    por_familia: Dict[str, int] = {}
    tope = {"repo.readme": 2, "repo.git": 1, "repo.ci": 1}      # varias comprobaciones del mismo tema no son varias preguntas
    for h in informe.prioridades:
        if h.gravedad == "baja" or _contradice(h.id, perfil):
            continue
        if h.fraccion is not None and h.fraccion >= cfg.get("debiles_desde", {}).get(h.id, 2):      # «muy pocos commits» no se dice con diez o más
            continue
        familia = h.id.split("-")[0]
        if por_familia.get(familia, 0) >= tope.get(familia, 99):
            continue
        por_familia[familia] = por_familia.get(familia, 0) + 1
        plantilla = cfg["debiles"].get(h.id) or cfg["debil_generico"]
        linter = lectura_de_codigo.consejo_de_stack("linter", perfil.tecnologias) if perfil else ""
        if not (linter and "{linter}" in plantilla["como"] and clase not in CLASES_CON_SU_LINTER):   # la herramienta de su stack gana a la de su clase
            plantilla = {**plantilla, **plantilla.get("por_clase", {}).get(clase, {})}   # variante propia de su clase de proyecto
        valores = {"proyecto": proyecto, "archivo": archivo, "titulo": h.titulo, "como": h.como, "detalle": h.detalle,
                   **({"linter": linter} if linter else {})}
        como = _rellenar(plantilla["como"], valores)
        como += " " + (cfg["enlace_plan_corto"] if _YA_DICE_ARREGLALO.search(como) else cfg["enlace_plan"]).format(titulo=h.titulo)
        evidencia = [f"{h.titulo}: {h.detalle}"] + list(h.evidencia[:2])
        salida.append(_pregunta(_rellenar(plantilla["texto"], valores), plantilla["por_que"], como, "puntos-debiles", evidencia, plantilla["probabilidad"],
                                hallazgo=h.id, gravedad=h.gravedad))
    return salida


def _demuestra(repo: Repo, perfil: PerfilRepo) -> set:
    """Tecnologías que el repo demuestra (con las que implican otras) y las herramientas que se detectan por sus archivos."""
    hay = set(perfil.tecnologias) | datos.cubiertas_por(perfil.tecnologias)
    if repo.es_git:
        hay.add("Git")
    if perfil.tests:
        hay.add("Testing")
    if perfil.ci:
        hay.add("CI/CD")
    return hay


def _de_oferta(oferta: Informe, repo: Repo, perfil: PerfilRepo, proyecto: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(preguntas que te harán, preguntas que puedes hacer tú) a partir de una oferta ya analizada."""
    cfg = datos.entrevista()["oferta"]
    demuestra = _demuestra(repo, perfil)
    te_hacen: List[Dict[str, Any]] = []
    for r in oferta.extra.get("requisitos", []):
        t = r["tecnologia"]
        if r["clase"] != "imprescindible" or t in demuestra or r.get("estado") == "demostrado":
            continue
        evidencia = [f"La oferta dice: «{r['linea']}»"] if r.get("linea") else [f"La oferta pide {t} como imprescindible"]
        if r.get("estado") == "nombrado":
            c = cfg["nombrado"]
            evidencia.append(f"En tu CV solo aparece nombrado: {t}")
            te_hacen.append(_pregunta(_rellenar(c["texto"], {"tecnologia": t}), c["por_que"], _rellenar(c["como"], {"tecnologia": t}), "oferta", evidencia,
                                      c["probabilidad"], tecnologia=t))
            continue
        c = cfg["imprescindible"]
        accion = c["acciones"].get(t, c["accion_generica"])
        valores = {"tecnologia": t, "proyecto": proyecto, "accion": _rellenar(accion, {"tecnologia": t, "proyecto": proyecto})}
        te_hacen.append(_pregunta(_rellenar(c["texto"], valores), c["por_que"], _rellenar(c["como"], valores), "oferta", evidencia,
                                  8 if t in ("Docker", "Testing", "SQL", "Git") else 7, tecnologia=t))
    para_hacer: List[Dict[str, Any]] = []
    c = cfg["haces_tu"]
    for s in oferta.extra.get("senales", []):
        valores = {"pregunta": s["pregunta"], "titulo": s["titulo"].lower(), "explicacion": s["explicacion"]}
        para_hacer.append(_pregunta(_rellenar(c["texto"], valores), _rellenar(c["por_que"], valores), c["como"], "oferta",
                                    [f"En la oferta: «{s['evidencia']}»"], c["probabilidad"], direccion="haces_tu", senal=s["id"]))
    return te_hacen, para_hacer


# ---------------------------------------------------------------------------
# Datos del proyecto para rellenar las guías y el pitch
def _que_es(repo: Repo, stack: str = "") -> str:
    """La primera frase con contenido del README o, si no hay (o es la de una plantilla sin tocar), el hueco para escribirla."""
    if es_readme_de_plantilla(repo.readme):
        clase = nombre_de_clase(repo.clase) or "Proyecto"
        return f"{clase} hecho con {stack}. [Di en una frase qué hace y para quién.]" if stack else datos.entrevista()["sin_dato"].replace("completa", "di en una frase qué hace y para quién")
    return primera_frase(repo.readme) or datos.entrevista()["sin_dato"].replace("completa", "di en una frase qué hace y para quién")


def _datos_del_proyecto(repo: Repo, informe: Informe, perfil: PerfilRepo, decisiones: List[Dict[str, Any]], proyecto: str) -> Dict[str, str]:
    cfg = datos.entrevista()
    stack = _unir(stack_visible([t for t in perfil.tecnologias if t in (perfil.fuera_de_compose or perfil.tecnologias) or t == "Docker"], perfil.clase, 4)) or cfg["sin_dato"]
    tests = ((f"Tiene {perfil.casos} test automático." if perfil.casos == 1 else f"Tiene {perfil.casos} tests automáticos.") if perfil.casos else "Tiene tests automáticos.") if perfil.tests else ""
    ci = f"Tiene integración continua en {perfil.ci_nombre}." if perfil.ci else ""
    demo_url = _url_demo(informe)
    demo = frase_demo(perfil.clase, demo_url) if perfil.demo else ""
    hecho = [x for x in (tests, ci, demo) if x]
    resultado = " ".join(hecho) if hecho else "[Qué consigue: una cifra o un resultado que se pueda comprobar.]"
    base_datos = next((d for d in decisiones if d.get("clave") == "base-de-datos"), None)
    decision = (f"elegir {base_datos['tecnologia']} para guardar los datos. [Explica por qué y qué alternativa descartaste.]" if base_datos
                else "[Cuenta el problema técnico más difícil que resolviste y cómo.]")
    mejora = next((cfg["mejoras"][h.id] for h in informe.prioridades if h.id in cfg["mejoras"]), "[lo siguiente que añadirías: una función, más pruebas, un mejor diseño]")
    if mejora == cfg["mejoras"].get("repo.demo") and perfil.clase not in ("", "web-front", "web-back", "web-full"):
        mejora = f"publicar {etiqueta_demo(perfil.clase)} para que se pueda probar sin instalar nada"
    return {"proyecto": proyecto, "que_es": _que_es(repo, stack), "stack": stack, "tests": tests, "ci": ci, "demo": demo, "resultado": resultado,
            "decision": decision, "mejora": mejora, "hice": " ".join(hecho) if hecho else cfg["sin_dato"],
            "prueba": "escribo el test que lo comprueba" if perfil.tests else "lo pruebo a mano con los casos que más importan"}


def _siempre(valores: Dict[str, str]) -> List[Dict[str, Any]]:
    salida = []
    for q in datos.entrevista()["siempre"]:
        guia = {k: _rellenar(v, valores) for k, v in q["guia"].items()}
        como = "Respóndela con la fórmula situación (dónde y cuándo), qué hice (tu parte, en primera persona) y resultado (qué cambió gracias a ello). " + guia["situacion"] + " " + guia["hice"] + " " + guia["resultado"]
        salida.append(_pregunta(_rellenar(q["texto"], valores), q["por_que"], como, "siempre", [f"Pregunta habitual en entrevistas junior (proyecto: {valores['proyecto']})"],
                                q["probabilidad"], guia=guia, id=q["id"]))
    return salida


# Preguntas de la parte «de stack» que solo tienen sentido si el repo tiene ese problema (hallazgos que lo prueban).
SOLO_SI = [(re.compile(r"subiste por error una contraseña"), ("repo.secretos", "repo.env-versionado", "repo.historial-secretos"))]


def _sin_las_que_no_vienen_a_cuento(preguntas: List[Dict[str, Any]], informe: Informe) -> List[Dict[str, Any]]:
    """Quita «si subiste una contraseña por error…» cuando el repo no tiene ninguna: sería una pregunta sin motivo."""
    fallan = {h.id for h in informe.hallazgos if h.fraccion is not None and h.fraccion < 1}
    return [p for p in preguntas if not any(rx.search(p["texto"]) and not fallan & set(ids) for rx, ids in SOLO_SI)]


SOLO_WEB = re.compile(r"ASP" + chr(92) + r".NET|Entity Framework|Blazor")
SIMILITUD_MAXIMA = 0.8   # a partir de aquí (difflib) dos preguntas se consideran la misma


def _palabras(texto: str) -> set:
    return {w for w in re.findall(r"\w{4,}", texto.lower())}


def _sin_parecidas(preguntas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Quita las que preguntan casi lo mismo que otra anterior (más de dos tercios de las palabras en común); se queda la primera."""
    salida: List[Dict[str, Any]] = []
    vistas: List[Tuple[set, str]] = []
    textos: List[Tuple[str, str]] = []
    for p in preguntas:
        w, archivo = _palabras(p["texto"]), p.get("archivo") or ""
        if any(w and v and (not archivo or not a or archivo == a) and len(w & v) / min(len(w), len(v)) > 0.66 for v, a in vistas):
            continue   # sobre archivos distintos no se repiten aunque la frase se parezca
        if any((not archivo or not a or archivo == a) and SequenceMatcher(None, p["texto"].lower(), t).ratio() >= SIMILITUD_MAXIMA for t, a in textos):
            continue   # casi la misma frase con otras palabras (arrancar / README)
        textos.append((p["texto"].lower(), archivo))
        salida.append(p)
        vistas.append((w, archivo))
    return salida


def _resumen_fuentes(por_fuente: Dict[str, int]) -> str:
    """«3 sobre puntos débiles, 2 sobre la oferta y 7 de las de siempre»: todas las fuentes que hay, para que la suma cuadre."""
    nombres = datos.entrevista()["resumen_fuentes"]
    partes = [f"{n} {nombres[f][0] if n == 1 else nombres[f][1]}" for f, n in por_fuente.items() if n]
    return _unir(partes)


def _ordenar(preguntas: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Por fuente (puntos débiles, oferta, decisiones, stack, código y las de siempre); dentro de cada una, lo más probable primero."""
    orden = datos.entrevista()["orden_fuentes"]
    return sorted(preguntas, key=lambda p: (orden.index(p["fuente"]), -p["probabilidad"] if p["fuente"] != "puntos-debiles" else 0))


def _de_codigo(repo: Repo, proyecto: str, clave: List[Dict[str, Any]], rng: random.Random) -> List[Dict[str, Any]]:
    """Preguntas sobre lo que hay escrito en el código (endpoints, errores, tests, librerías, commits). Si no se encuentra nada concreto,
    la pregunta genérica de explicar el archivo más grande."""
    todas = lectura_de_codigo.preguntas(repo, proyecto, rng, _pregunta, _rellenar)
    # Las del análisis estático (en sombra) van aparte: no cuentan para decidir si hacen falta las genéricas.
    estaticas = [p for p in todas if p.get("hecho") in lectura_de_codigo.TIPOS_ESTATICOS]
    concretas = [p for p in todas if p not in estaticas]
    if len(concretas) >= 3:
        return concretas + estaticas
    c = datos.entrevista()["codigo"]
    citados = {p.get("archivo") for p in concretas}
    genericas = [_pregunta(_rellenar(c["texto"], {"archivo": a["ruta"]}), c["por_que"], c["como"], "codigo", [f"{a['ruta']} ({a['lineas']} líneas)"],
                           c["probabilidad"], archivo=a["ruta"]) for a in clave if a["ruta"] not in citados]
    return concretas + genericas[: 3 - len(concretas)] + estaticas


def analizar(repo: Repo, informe_repo: Informe, perfil: PerfilRepo, oferta: Optional[Informe] = None, cv: str = "",
             objetivo: str = "", semilla: Optional[int] = None, corta: bool = False) -> Informe:
    """Prepara la entrevista de un repo ya auditado (`informe_repo`) y perfilado (`perfil`). `oferta` es el informe del módulo oferta (con o sin CV).

    `semilla` decide qué preguntas salen del banco: sin ella el resultado es siempre el mismo (para los tests); el panel pasa una
    distinta cada vez para que cada preparación traiga otra tanda. Con `corta`, solo las preguntas más probables (las de la chuleta)."""
    rng = random.Random(0 if semilla is None else semilla)
    proyecto = repo.nombre or perfil.nombre
    cfg = datos.entrevista()
    clave = archivos_clave(repo)
    principal = clave[0]["ruta"] if clave else "tu archivo principal"
    decisiones = _decisiones(repo, perfil, informe_repo, proyecto)
    valores = _datos_del_proyecto(repo, informe_repo, perfil, decisiones, proyecto)
    preguntas = _debiles(informe_repo, proyecto, principal, perfil, repo.clase) + decisiones + _de_stack(repo, perfil, proyecto, rng) + _de_codigo(repo, proyecto, clave, rng)
    preguntas = _sin_las_que_no_vienen_a_cuento(preguntas, informe_repo)
    para_hacer: List[Dict[str, Any]] = []
    if oferta is not None:
        de_oferta, para_hacer = _de_oferta(oferta, repo, perfil, proyecto)
        preguntas += de_oferta
    preguntas += _siempre(valores)
    # Sombra: las preguntas del análisis estático se añaden después de quitar las parecidas y no entran en la chuleta, así que
    # las de siempre, su orden y la chuleta no cambian.
    estaticas = [p for p in preguntas if p.get("hecho") in lectura_de_codigo.TIPOS_ESTATICOS]
    preguntas = _sin_parecidas(_ordenar([p for p in preguntas if p not in estaticas]))
    probables = [p for p in sorted(preguntas, key=lambda p: -p["probabilidad"]) if p.get("id") != "proyecto-2-minutos"][: int(cfg["chuleta_preguntas"])]
    nuevas = _sin_parecidas(preguntas + estaticas)[len(preguntas):]
    preguntas = _ordenar(preguntas + nuevas)
    pitch = _rellenar(cfg["pitch"]["plantilla"], valores)
    if corta:
        preguntas = probables
    por_fuente: Dict[str, int] = {f: 0 for f in cfg["orden_fuentes"]}
    for p in preguntas:
        por_fuente[p["fuente"]] = por_fuente.get(p["fuente"], 0) + 1
    resumen = (f"{len(preguntas)} preguntas preparadas con lo que he visto en {proyecto}"
               + (", en la oferta y en tu CV" if oferta is not None else "")
               + f": {_resumen_fuentes(por_fuente)}. Las primeras son las que más te conviene preparar.")
    if corta:
        resumen = cfg["resumen_corta"].format(n=len(preguntas), proyecto=proyecto, oferta=" y la oferta" if oferta is not None else "")
    avisos: List[str] = []
    if not repo.es_git:
        avisos.append("No he podido leer el historial de git de este proyecto: no hay preguntas sobre cómo has trabajado.")
    return Informe(
        modulo=MODULO, objetivo=objetivo or str(repo.raiz), nota=-1, nota_sin_tope=-1, letra="", etiqueta="", resumen=resumen, categorias=[], hallazgos=[],
        avisos=avisos,
        extra={"proyecto": proyecto, "titulo": f"Entrevista · {proyecto}", "max_mostradas": len(preguntas) if corta else int(cfg["max_mostradas"]), "corta": corta, "oferta": oferta.objetivo if oferta else "", "cv": cv,
               "preguntas": preguntas, "preguntas_para_hacer": para_hacer, "archivos_clave": clave, "pitch": pitch,
               "chuleta": [p["texto"] for p in probables], "chuleta_detalle": [{"texto": p["texto"], "como_responder": p["como_responder"]} for p in probables],
               "por_fuente": por_fuente, "hallazgos_repo": [h.id for h in informe_repo.prioridades]},
        version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )

