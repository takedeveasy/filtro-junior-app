"""Los textos que propone `filtro linkedin`: titulares, «Acerca de», aptitudes, proyectos, puestos y publicaciones.

Salen de los datos del usuario, de la ficha de cada repo (qué es, tests, endpoints, prácticas, fallos arreglados) y de lo que piden sus
ofertas. Lo que no se sabe queda entre corchetes para que lo escriba la persona: nunca se inventa.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from ...nucleo import datos
from ..coherencia.perfil import PerfilRepo
from ..repo.clase import etiqueta_demo
from ..repo.ficha import cifras

LENGUAJES_BACKEND = ("Java", "Python", "Go", "PHP", "C#", ".NET", "Kotlin", "Node.js")


def unir(items: List[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " y " + items[-1]


def rol_de(tecnologias: List[str], declaradas: Optional[List[str]] = None) -> str:
    """El rol según las tecnologías; manda lo que el usuario dice que enseña (`declaradas`), y un repo suelto de otra cosa no cambia su rol."""
    if declaradas:
        rol = _rol(list(declaradas))
        if rol != "de software":
            return rol
    return _rol(tecnologias)


def _frase_formacion(formacion: str) -> str:
    """«con formación en un ciclo de FP»; para quien aprendió por su cuenta, «autodidacta» (K16: no «con formación en formación por mi cuenta»)."""
    cfg = datos.linkedin()
    return cfg.get("formaciones_frase", {}).get(formacion) or f"con formación en {cfg['formaciones'].get(formacion, '[tu formación]')}"


def _rol(tecnologias: List[str]) -> str:
    """«backend», «frontend», «full stack», «móvil» o «de software», según las tecnologías."""
    cfg = datos.linkedin()
    hay = set(tecnologias)
    if hay & set(cfg["movil"]):
        return "móvil"
    # Una herramienta de QA (Cypress, Postman…) no vuelve «de QA» a quien ya enseña un framework web (K17: «Analista QA» a una persona full stack).
    desarrolla_web = bool(hay & set(cfg["backend"])) or bool(hay & set(cfg["frontend"]))
    for clave, rol in (("qa", "de QA"), ("juegos", "de videojuegos"), ("escritorio", "de escritorio"), ("datos", "de datos"), ("infra", "de infraestructura")):
        if clave == "qa" and desarrolla_web:
            continue
        if hay & set(cfg[clave]):
            return rol
    back = bool(hay & set(cfg["backend"])) or (bool(hay & set(LENGUAJES_BACKEND)) and not hay & set(cfg["frontend"]))
    front = bool(hay & set(cfg["frontend"]))
    if back and front:
        return "full stack"
    if back:
        return "backend"
    if front:
        return "frontend"
    return "de software"


def puesto_de(rol: str) -> str:
    """«Analista de datos» y «Analista QA» para esos roles y «Desarrollador/a …» para el resto."""
    if rol == "de QA":
        return "Analista QA"
    return "Analista de datos" if rol == "de datos" else f"Desarrollador/a {rol}"


def stack_de(stack: List[str], extra: List[str], maximo: int = 3) -> List[str]:
    """Las tecnologías que se nombran: las del stack del usuario y, si no hay, las que demuestra (sin las que otra ya implica)."""
    base = list(stack) or list(extra)
    implicadas = datos.cubiertas_por(base)
    hojas = [t for t in base if t not in implicadas or t in stack]
    return hojas[:maximo]


def prueba_corta(proyecto: Optional[PerfilRepo]) -> str:
    """«Mi proyecto con [N] tests y demo online»: lo comprobable del mejor repo."""
    if proyecto is None:
        return "[tu proyecto con una cifra, p. ej. «[N] tests» o «demo online»]"
    cosas: List[str] = []
    if proyecto.tests and proyecto.casos:
        cosas.append(f"{proyecto.casos} tests")
    elif proyecto.tests:
        cosas.append("tests")
    if proyecto.demo:
        cosas.append(etiqueta_demo(proyecto.clase))
    elif proyecto.ci:
        cosas.append(f"CI en {proyecto.ci_nombre}")
    return f"{proyecto.nombre} con {unir(cosas)}" if cosas else f"{proyecto.nombre}, proyecto propio en GitHub"


def titular(stack: List[str], proyecto: Optional[PerfilRepo], tecnologias_extra: Optional[List[str]] = None) -> str:
    """Rol · stack · una prueba, en 120 caracteres como máximo."""
    todas = list(stack) + list((proyecto.tecnologias if proyecto else []) or []) + list(tecnologias_extra or [])
    rol = f"{puesto_de(rol_de(todas, stack))} junior"
    nombres = stack_de(stack, list(tecnologias_extra or []) or (proyecto.tecnologias if proyecto else []))
    partes = [rol, unir(nombres) if nombres else "[tu stack]", prueba_corta(proyecto)]
    texto = " · ".join(partes)
    if len(texto) > int(datos.linkedin()["titular_max"]):
        partes[1] = unir(nombres[:2]) if nombres else partes[1]
        texto = " · ".join(partes)
    return texto


def acerca_de(nombre: str, formacion: str, stack: List[str], ciudad: str, proyecto: Optional[PerfilRepo],
              cv_tecnologias: Optional[List[str]] = None) -> str:
    """Cuatro líneas: quién eres, cómo trabajas, qué has hecho que se pueda comprobar y qué buscas. Sin stack ni repo, nombra lo que cuenta tu CV."""
    demostradas =(proyecto.tecnologias if proyecto else []) or list(cv_tecnologias or [])
    rol = rol_de(stack + demostradas, stack)
    nombres = stack_de(stack, demostradas, 4)
    trabajo = "con tests" if proyecto is not None and proyecto.tests else "con proyectos propios"
    quien = (f"{puesto_de(rol)} junior {_frase_formacion(formacion)}"
             + (f", con foco en {unir(nombres)}." if nombres else ", con foco en [las tecnologías con las que trabajas]."))
    como = f"Trabajo {trabajo} y [cómo usas la IA, p. ej. «reviso cada cambio que propone antes de integrarlo»]."
    if proyecto is not None:
        hecho = f"Mi proyecto destacado es {prueba_corta(proyecto)}"
        hecho += " (el enlace está en Destacados)." if proyecto.demo or proyecto.github else "."
    else:
        hecho = ("Mi proyecto destacado es [nombre de tu proyecto]: [qué hace y una cifra que se pueda comprobar: «[N] tests», «demo online», "
                 "«3 usuarios reales»].")
    donde = ciudad or "[tu ciudad]"
    busco = f"Busco mi primer puesto en un equipo de producto o de consultoría en {donde} o en remoto, donde aprender a llevar software a producción."
    return " ".join([quien, como, hecho, busco])


def aptitudes(stack: List[str], cv_tecnologias: List[str], tiene: List[str]) -> List[str]:
    """Las aptitudes que añadir: las del stack y las del CV que no están ya en LinkedIn."""
    existentes = " ".join(tiene).lower()
    salida: List[str] = []
    for t in list(stack) + list(cv_tecnologias):
        if t not in salida and t.lower() not in existentes:
            salida.append(t)
    return salida[:10]


def proyecto_linea(nombre: str, tecnologias: List[str], casos: int, enlace: str, clase: str = "") -> str:
    """Una línea para la sección «Proyectos» de LinkedIn. «API con …» solo si el proyecto es un servidor web (G12)."""
    hojas = stack_de([], tecnologias, 2)
    partes = [nombre]
    descripcion = ((f"API con {unir(hojas)}" if clase in ("web-back", "web-full") else f"proyecto con {unir(hojas)}") if hojas else "proyecto propio") + (f" y {casos} tests" if casos else "")
    partes.append(descripcion)
    partes.append(enlace or "[enlace a tu repositorio o a tu demo]")
    return " · ".join(partes)


# ---------------------------------------------------------------------------
# Con la ficha de cada repo y lo que piden las ofertas
INGLES = {"backend": "Backend", "frontend": "Frontend", "full stack": "Full Stack", "móvil": "Mobile", "de software": "Software",
           "de datos": "Data", "de infraestructura": "Infrastructure", "de QA": "QA", "de escritorio": "Desktop", "de videojuegos": "Game"}


def puesto_en(rol: str) -> str:
    return "Data Analyst" if rol == "de datos" else "QA Analyst" if rol == "de QA" else f"{INGLES.get(rol, rol)} Developer"


# Se dan por supuestas o no definen un perfil: no se usan para presentarte (sí como aptitudes).
GENERICAS = {"Git", "Inglés", "Testing", "CI/CD", "REST", "HTML", "CSS", "Linux", "Agile", "Scrum", "Jira"}


def _por_demanda(tecnologias: List[str], demanda: Dict[str, int], demostradas: Optional[set] = None, declaradas: Optional[set] = None) -> List[str]:
    """Las tecnologías para presentarte: primero las que demuestras en un repo y, entre ellas, las que más piden tus ofertas."""
    demostradas = demostradas or set()
    # Lo implícito (Python bajo FastAPI) se nombra si lo piden más ofertas que lo que lo implica: es la palabra que buscan.
    implicadas = {t for t in datos.cubiertas_por(tecnologias) if not demanda.get(t)}
    hojas = [t for t in dict.fromkeys(tecnologias) if t not in implicadas and t not in GENERICAS]
    declaradas = declaradas or set()
    return sorted(hojas, key=lambda t: (t not in declaradas, t not in demostradas, -demanda.get(t, 0)))      # lo que dices que enseñas, primero


def _minuscula(frase: str) -> str:
    """Para seguir a dos puntos: «Audita tu repo…» -> «audita tu repo…» (las siglas y los nombres propios se dejan)."""
    return frase[0].lower() + frase[1:] if len(frase) > 1 and frase[0].isupper() and frase[1].islower() else frase


def _prueba_de_ficha(f: Optional[Dict[str, Any]]) -> str:
    if not f:
        return "[tu proyecto con una cifra, p. ej. «[N] tests» o «demo online»]"
    c = cifras(f)
    return f"{f['nombre']} con {unir(c[:2])}" if c else f"{f['nombre']}, proyecto propio en GitHub"


def titulares(stack: List[str], fichas: List[Dict[str, Any]], demanda: Dict[str, int], total_ofertas: int, cv_tecnologias: List[str]) -> List[Dict[str, str]]:
    """Dos titulares más, además del de siempre: uno con las tecnologías que más piden tus ofertas y otro en inglés."""
    maximo = int(datos.linkedin()["titular_max"])
    tienes = list(stack) + [t for f in fichas for t in f["tecnologias"]] + list(cv_tecnologias)
    demostradas = {t for f in fichas for t in f["tecnologias"]}
    rol = rol_de(tienes, stack)
    principal = fichas[0] if fichas else None
    salida: List[Dict[str, str]] = []
    if demanda and total_ofertas:
        pedidas = [t for t in _por_demanda(tienes, demanda, demostradas) if demanda.get(t)][:3]
        if pedidas:
            texto = " · ".join([f"{puesto_de(rol)} junior", unir(pedidas), _prueba_de_ficha(principal)])
            if len(texto) > maximo:
                texto = " · ".join([f"{puesto_de(rol)} junior", unir(pedidas[:2]), _prueba_de_ficha(principal)])
            cuentas = ", ".join(f"{t} ({demanda[t]})" for t in pedidas)
            salida.append({"id": "titular-demanda", "titulo": "Titular · con lo que más piden tus ofertas", "donde": "Editar perfil → Titular", "texto": texto,
                           "nota": f"Ordenado por cuántas de tus {total_ofertas} ofertas lo piden: {cuentas}. Los reclutadores buscan por esas palabras."})
    # Lo que dices que enseñas va en el orden de tu stack, como en el titular en español; lo demás, detrás.
    nombres = sorted(_por_demanda(tienes, demanda, demostradas, set(stack)), key=lambda t: stack.index(t) if t in stack else len(stack))[:3]
    lenguaje = next((t for t in stack if t in datos.cubiertas_por(nombres) and t not in nombres), None)
    if lenguaje:
        nombres = [lenguaje, *nombres[:2]]      # «Laravel, MySQL» sin PHP no dice el lenguaje: se nombra
    # Sin nada que nombrar (stack vacío o solo «Git») el titular en inglés sale igual, con el hueco para que lo rellenes, como en español.
    en = (" & ".join([", ".join(nombres[:-1]), nombres[-1]]) if len(nombres) > 1 else nombres[0]) if nombres else "[your stack]"
    prueba = principal["nombre"] if principal else "[your project]"
    c = cifras(principal) if principal else []
    clase_principal = principal.get("clase", "") if principal else ""
    traducidas = [x.replace(etiqueta_demo(clase_principal), etiqueta_demo(clase_principal, True)) for x in c[:2]]
    texto = f"Junior {puesto_en(rol)} · {en} · {prueba}" + (f" ({', '.join(traducidas)})" if traducidas else "")
    salida.append({"id": "titular-en", "titulo": "Titular · en inglés", "donde": "Editar perfil → Titular (o el perfil en otro idioma)", "texto": texto[:maximo],
                   "nota": "Muchas empresas buscan en inglés aunque la oferta esté en español. Úsalo si apuntas a empresas internacionales o en remoto."})
    return salida


def acerca_de_fichas(nombre: str, formacion: str, stack: List[str], ciudad: str, fichas: List[Dict[str, Any]], demanda: Dict[str, int]) -> str:
    """«Acerca de» con lo que hay de verdad en tus repos: qué es cada proyecto, con qué está hecho, cómo trabajas y lo que se puede comprobar."""
    tienes =list(stack) + [t for f in fichas for t in f["tecnologias"]]
    rol = rol_de(tienes, stack)
    nombres = _por_demanda(tienes, demanda, {t for f in fichas for t in f["tecnologias"]}, set(stack))[:4]
    partes = [f"{puesto_de(rol)} junior {_frase_formacion(formacion)}" + (f". Trabajo sobre todo con {unir(nombres)}." if nombres else ".")]
    f = fichas[0]
    que_es = _minuscula(f["que_es"]) if f["que_es"] else "[qué hace y para quién, en una frase]."
    frase = f"Mi proyecto principal es {f['nombre']}: {que_es}"
    if f["principales"]:
        frase += f" Lo he hecho con {unir(f['principales'][:3])}"
        frase += f" e incluye {unir(f['practicas'][:3])}." if f["practicas"] else "."
    c = cifras(f)
    if c:
        frase += f" Tiene {unir(c)}" + (f" (el código está en {f['url']})." if f["url"] else ".")
    elif f["url"]:
        frase += f" El código está en {f['url']}."
    partes.append(frase)
    for otra in fichas[1:3]:
        texto = f"También he hecho {otra['nombre']}" + (f" ({unir(otra['principales'][:2])})" if otra["principales"] else "")
        texto += f": {_minuscula(otra['que_es'])}" if otra["que_es"] else "."
        partes.append(texto)
    donde = ciudad or "[tu ciudad]"
    partes.append(f"Busco mi primer puesto como {puesto_de(rol)[0].lower() + puesto_de(rol)[1:]} en {donde} o en remoto, en un equipo donde aprender a llevar software a producción.")
    return " ".join(partes)


def aptitudes_por_demanda(stack: List[str], cv_tecnologias: List[str], fichas: List[Dict[str, Any]], tiene: List[str],
                          demanda: Dict[str, int], total_ofertas: int) -> Tuple[List[str], str]:
    """(aptitudes que añadir, explicación): primero las que demuestras en tus repos y más piden tus ofertas."""
    existentes = " ".join(tiene).lower()
    en_repos = {t: f["nombre"] for f in reversed(fichas) for t in f["tecnologias"]}
    candidatas = [t for t in dict.fromkeys(list(stack) + list(cv_tecnologias) + list(en_repos)) if t.lower() not in existentes
                  and not (t in ("CI/CD", "Docker", "Testing") and t not in en_repos)]      # no se propone como aptitud lo que ningún repo demuestra
    candidatas.sort(key=lambda t: (t not in stack, -demanda.get(t, 0), t not in en_repos))      # lo que dices que enseñas, primero
    elegidas = candidatas[:10]
    motivos = []
    for t in elegidas[:4]:
        trozos = []
        if demanda.get(t) and total_ofertas:
            trozos.append(f"la piden {demanda[t]} de tus {total_ofertas} ofertas")
        if t in en_repos:
            trozos.append(f"la usas en {en_repos[t]}")
        if trozos:
            motivos.append(f"{t}: {' y '.join(trozos)}")
    return elegidas, ("Primero las que más cuentan. " + "; ".join(motivos) + ".") if motivos else ""


def proyecto_de_ficha(f: Dict[str, Any]) -> str:
    """El texto de la sección «Proyectos»: qué es, con qué está hecho, cómo trabajaste y lo que se puede comprobar."""
    partes = [f["que_es"] or "[Qué hace y para quién, en una frase.]"]
    if f["principales"]:
        partes.append(f"Hecho con {unir(f['principales'][:4])}.")
    if f["practicas"]:
        partes.append(f"Incluye {unir(f['practicas'][:3])}.")
    c = cifras(f)
    if c:
        lista = unir(c)
        partes.append(lista[0].upper() + lista[1:] + ".")
    partes.append(f["demo"] or f["url"] or "[enlace a tu repositorio o a tu demo]")
    return " ".join(partes)


def puesto(titulo: str, empresa: str, stack: Optional[List[str]] = None) -> str:
    """Tres líneas para un puesto que no cuenta nada concreto: con ejemplos de desarrollo si el puesto lo es, o de lo que se pueda
    llevar a un primer empleo en tecnología si no."""
    cabecera = f"{titulo or 'Puesto'} · {empresa or 'Empresa'}\n"
    # Unas «Prácticas» o una «Beca» de quien tiene un stack son de desarrollo aunque el título no lo diga (F2): no llevan «cuadrar caja».
    en_practicas = bool(stack) and bool(re.search(datos.linkedin()["puesto_en_practicas"], titulo or "", re.I))
    if en_practicas or re.search(datos.linkedin()["rol"], titulo or "", re.I):
        con =unir(list(stack or [])[:2]) or "[tu stack]"
        return (cabecera + f"• [Qué construiste o mantuviste, con qué y para quién. Ej.: «Desarrollé [tu proyecto] con {con} para un cliente del sector seguros».]\n"
                "• [Un problema que resolviste y su resultado. Ej.: «Bajé el tiempo de la consulta principal de 4 s a 1 s con un índice».]\n"
                "• [Cómo trabajabas: revisiones de código, tests, despliegues, Scrum.]")
    return (cabecera + "• [Verbo en pasado + qué hiciste + para quién o cuánto. Ej.: «Atendí a unos 40 clientes al día y resolví incidencias de caja».]\n"
            "• [Algo que mejoraste o automatizaste, aunque fuera con una hoja de cálculo.]\n"
            "• [Una responsabilidad que demuestre confianza: abrir y cerrar, formar a alguien nuevo, cuadrar caja…]")


def publicaciones(fichas: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Ideas de publicación con borrador, cada una sobre algo real de tus repos (como mucho cuatro)."""
    salida: List[Dict[str, str]] = []
    donde = "Inicio → Crear publicación (pon el enlace en el primer comentario)"
    for f in fichas[:2]:
        enlace = f["demo"] or f["url"]
        if enlace:
            c = cifras(f)
            salida.append({"id": "publicacion", "titulo": f"Publicación · presenta {f['nombre']}", "donde": donde, "texto":
                           f"He terminado {f['nombre']}. {f['que_es'] or '[Qué hace y para quién.]'}\n\n"
                           f"Lo he hecho con {unir(f['principales'][:3]) or '[tu stack]'}." + (f" Tiene {unir(c)}." if c else "") + "\n\n"
                           "Lo que más me costó: [una decisión o un fallo concreto, en dos frases].\n"
                           "Lo que haría distinto: [una cosa].\n\n"
                           "El enlace, en el primer comentario. Si lo pruebas, cualquier comentario me ayuda."})
        if f["arreglos"]:
            salida.append({"id": "publicacion", "titulo": f"Publicación · un fallo que arreglaste en {f['nombre']}", "donde": donde, "texto":
                           f"El fallo que más me costó en {f['nombre']}: «{f['arreglos'][0]}».\n\n"
                           "Qué pasaba: [el síntoma, como lo veía alguien que usaba la aplicación].\n"
                           "Cómo di con la causa: [logs, depurador, un test que lo reproducía…].\n"
                           "Qué hice para que no vuelva: [el test o la comprobación que añadí].\n\n"
                           "Lo que aprendí: [una frase]."})
        tecnica = next((p for p in f["practicas"] if "Testcontainers" in p or "migraciones" in p or "OpenAPI" in p or "transacciones" in p), "")
        if tecnica:
            salida.append({"id": "publicacion", "titulo": f"Publicación · una decisión técnica de {f['nombre']}", "donde": donde, "texto":
                           f"En {f['nombre']} uso {tecnica}. Por qué:\n\n"
                           "1. El problema que tenía sin ello: [en una frase].\n"
                           "2. Lo que me dio: [en una frase].\n"
                           "3. Lo que me costó: [tiempo, complejidad, algo que no esperaba].\n\n"
                           "¿Vosotros lo hacéis igual? [pregunta abierta para que comenten]"})
        if f["casos"] >= 10:
            salida.append({"id": "publicacion", "titulo": f"Publicación · los tests de {f['nombre']}", "donde": donde, "texto":
                           f"{f['casos']} tests en {f['nombre']}: qué pruebo y qué no.\n\n"
                           "Pruebo: [las reglas de negocio que no pueden fallar].\n"
                           "No pruebo: [lo que dejé fuera y por qué].\n"
                           "El test que me salvó: [uno que detectó un fallo antes de subirlo]."})
    return salida[:4]


def con_tratamiento(texto: str, tratamiento: str) -> str:
    """«Desarrollador/a» como prefiere el usuario: Desarrollador, Desarrolladora o «Perfil de desarrollo» (`datos/linkedin.json`)."""
    t = datos.linkedin()["tratamientos"].get(tratamiento) or datos.linkedin()["tratamientos"]["ambos"]
    return texto.replace("Desarrollador/a", t["puesto"]).replace("desarrollador/a", t["persona"])


def todas(nombre: str, formacion: str, stack: List[str], ciudad: str, github: str, proyecto: Optional[PerfilRepo], cv_tecnologias: List[str],
          skills: List[str], fichas: Optional[List[Dict[str, Any]]] = None, demanda: Optional[Dict[str, int]] = None, total_ofertas: int = 0,
          puestos_flojos: Optional[List[Tuple[str, str]]] = None, tratamiento: str = "ambos") -> List[Dict[str, str]]:
    """Las propuestas completas (para copiar): titulares, «Acerca de», aptitudes, proyectos, puestos, sitio web y publicaciones."""
    fichas = list(fichas or [])
    demanda = dict(demanda or {})
    salida = [{"id": "titular", "titulo": "Titular", "donde": "Editar perfil → Titular", "texto": titular(stack, proyecto, cv_tecnologias)}]
    salida += titulares(stack, fichas, demanda, total_ofertas, cv_tecnologias)
    acerca = acerca_de_fichas(nombre, formacion, stack, ciudad, fichas, demanda) if fichas else acerca_de(nombre, formacion, stack, ciudad, proyecto, cv_tecnologias)
    salida.append({"id": "acerca-de", "titulo": "Acerca de", "donde": "Editar perfil → Acerca de", "texto": acerca})
    faltan, motivo = aptitudes_por_demanda(stack, cv_tecnologias, fichas, skills, demanda, total_ofertas)
    if faltan:
        salida.append({"id": "aptitudes", "titulo": "Aptitudes que añadir", "donde": "Perfil → Aptitudes → Añadir una aptitud", "texto": ", ".join(faltan),
                       **({"nota": motivo} if motivo else {})})
    if fichas:
        for n, f in enumerate(fichas[:4]):
            salida.append({"id": "proyecto" if n == 0 else f"proyecto-{n + 1}", "titulo": f"Proyecto · {f['nombre']}", "donde": "Perfil → Añadir sección → Proyectos",
                           "texto": proyecto_de_ficha(f)})
    elif proyecto is not None:
        enlace = f"https://github.com/{proyecto.github}" if proyecto.github else ""
        salida.append({"id": "proyecto", "titulo": "Proyecto", "donde": "Perfil → Añadir sección → Proyectos",
                       "texto": proyecto_linea(proyecto.nombre, proyecto.tecnologias, proyecto.casos, enlace, proyecto.clase)})
    for titulo_puesto, empresa in list(dict.fromkeys(puestos_flojos or []))[:3]:
        salida.append({"id": "puesto", "titulo": f"Puesto · {titulo_puesto or 'sin título'}", "donde": "Perfil → Experiencia → editar el puesto",
                       "texto": puesto(titulo_puesto, empresa, list(stack) or list(cv_tecnologias)), "nota": "Cuenta qué hiciste, no qué eras: verbos en pasado y una cifra aunque sea pequeña."})
    if github:
        salida.append({"id": "sitio-web", "titulo": "Sitio web", "donde": "Editar perfil → Información de contacto → Sitio web", "texto": f"https://github.com/{github}"})
    salida += publicaciones(fichas)
    return [{**p, "texto": con_tratamiento(p["texto"], tratamiento)} for p in salida]
