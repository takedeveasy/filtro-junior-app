"""Genera el dataset SINTÉTICO de entrenamiento (sin datos reales de terceros) siguiendo `RUBRICA.md`.

Cómo evita que el modelo aprenda «la plantilla» en vez de la calidad:
- Perfiles coherentes (backend Java, frontend React, móvil Flutter, datos Python…): cada uno con su stack, sus proyectos, sus cifras plausibles y
  sus decisiones técnicas. Nada de «hecha con JUnit que atiende peticiones» ni de «500 horas a la semana».
- Varias plantillas por etiqueta y casos difíciles (relleno de tecnologías, resultado vago sin cifra, años y versiones que no son prueba,
  frases hechas mezcladas con algo concreto), para que las etiquetas vecinas compartan vocabulario.
- Cada fila lleva `plantilla` y `particion`: la última plantilla de cada etiqueta va ENTERA a evaluación, así la evaluación
  mide si el modelo generaliza a frases que no ha visto nunca (ver `division.py`).

Semilla fija: dos ejecuciones dan los mismos archivos. Uso: python entrenamiento/generar.py
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Tuple

DESTINO = Path(__file__).resolve().parent / "datos"
OBJETIVO = {"vineta": 1500, "titular": 600, "acerca": 400, "readme": 400}


@dataclass
class Perfil:
    rol_es: List[str]
    rol_en: List[str]
    stack: List[str]                     # tecnologías coherentes entre sí; se eligen 1-3
    principal: List[str]                 # con qué está «hecho» el proyecto (lenguaje o framework), nunca una herramienta de tests o de CI
    proyectos_es: List[str]
    proyectos_en: List[str]
    resultados_es: List[str]             # con {n}, {a}, {b}, {p}: cifras plausibles para este perfil
    resultados_en: List[str]
    decisiones_es: List[str]
    decisiones_en: List[str]
    para_quien_es: List[str] = field(default_factory=lambda: ["para un club deportivo", "para la asociación de vecinos", "para una academia pequeña", "para un taller mecánico"])


PERFILES = [
    Perfil(["Desarrollador backend junior", "Desarrolladora backend junior", "Desarrollador Java junior"], ["Junior backend developer", "Junior Java developer"],
           ["Java", "Spring Boot", "PostgreSQL", "Docker", "JUnit"],
           ["Java", "Spring Boot"],
           ["una API REST de reservas de pistas", "un servicio de gestión de pedidos", "una API de inventario", "un sistema de citas para una clínica"],
           ["a booking REST API", "an order management service", "an inventory API", "an appointment system for a clinic"],
           ["con {nt} tests de JUnit en CI", "que responde en {b} ms en vez de {a} ms", "con un {p} % de cobertura de tests", "que atiende {nr} peticiones al día en la demo"],
           ["with {nt} JUnit tests running in CI", "cutting response time from {a} ms to {b} ms", "with {p}% test coverage"],
           ["y una restricción en PostgreSQL que impide registros duplicados", "y documenté en un ADR por qué separé dominio y controladores", "con migraciones versionadas con Flyway"],
           ["using a PostgreSQL constraint to prevent duplicate records", "and an ADR explaining the layered design"]),
    Perfil(["Desarrollador Node.js junior", "Desarrolladora backend junior", "Desarrollador full stack junior"], ["Junior Node.js developer", "Junior full stack developer"],
           ["Node.js", "Express", "NestJS", "MongoDB", "PostgreSQL", "Jest"],
           ["Node.js", "NestJS", "Express"],
           ["una API para un gestor de tareas", "un bot de Telegram para avisos de turnos", "un backend de chat en tiempo real", "una API de recetas"],
           ["a task manager API", "a Telegram bot for shift alerts", "a real-time chat backend", "a recipes API"],
           ["con {nt} tests de Jest", "que usan {nu} personas de mi ciclo", "que bajó de {a} ms a {b} ms al añadir índices"],
           ["with {nt} Jest tests", "used by {nu} classmates", "dropping from {a} ms to {b} ms after adding indexes"],
           ["y validación de entrada con esquemas para no fiarme del cliente", "con colas para no bloquear las peticiones lentas", "y despliegue automático en cada push"],
           ["with schema validation on every input", "with a queue so slow jobs don't block requests"]),
    Perfil(["Desarrolladora frontend junior", "Desarrollador frontend junior", "Desarrolladora web junior"], ["Junior frontend developer", "Junior web developer"],
           ["React", "TypeScript", "Vitest", "Tailwind", "Next.js"],
           ["React", "Next.js"],
           ["una web de reservas para un club deportivo", "un panel de métricas", "una tienda en línea de prueba", "un portfolio con blog"],
           ["a booking site for a sports club", "a metrics dashboard", "a demo online shop", "a portfolio with a blog"],
           ["con {np} pantallas y accesibilidad AA", "que pasó de {a2} a {b2} puntos en Lighthouse", "con {nt} tests de componentes", "que carga en {c} s en móvil"],
           ["with {np} screens and AA accessibility", "raising Lighthouse from {a2} to {b2}", "with {nt} component tests"],
           ["y elegí Vitest porque comparte configuración con Vite", "con estado en la URL para poder compartir los filtros", "y demo publicada en Vercel"],
           ["choosing Vitest because it shares the Vite config", "with the filters kept in the URL so they can be shared"]),
    Perfil(["Desarrolladora Angular junior", "Desarrollador frontend junior"], ["Junior Angular developer"],
           ["Angular", "TypeScript", "RxJS"],
           ["Angular"],
           ["una aplicación de gestión de incidencias", "un formulario de matrícula por pasos"],
           ["an incident management app", "a step-by-step enrolment form"],
           ["con {np} pantallas y pruebas de los formularios", "que redujo los errores de envío un {p} %"],
           ["with {np} screens and form tests"],
           ["con formularios reactivos y validación en cada paso", "y carga diferida de módulos para que la primera carga sea rápida"],
           ["with reactive forms validated at every step"]),
    Perfil(["Desarrollador de aplicaciones móviles junior", "Desarrolladora Flutter junior"], ["Junior mobile developer", "Junior Flutter developer"],
           ["Flutter", "Dart", "Firebase"],
           ["Flutter"],
           ["una app de control de gastos", "una app de horarios para mi ciclo", "una app de rutas en bici"],
           ["an expenses tracking app", "a class timetable app", "a cycling routes app"],
           ["publicada en Google Play con {d} descargas", "con {np} pantallas y modo sin conexión", "con una valoración de 4,{v} en la tienda"],
           ["published on Google Play with {d} downloads", "with {np} screens and offline mode"],
           ["y guardé los datos en local para que funcione sin cobertura", "con los widgets separados de la lógica para poder probarla"],
           ["storing data locally so it works offline", "keeping widgets apart from the logic so it can be tested"]),
    Perfil(["Desarrollador Android junior", "Desarrolladora Android junior"], ["Junior Android developer"],
           ["Kotlin", "Jetpack Compose", "Room"],
           ["Kotlin", "Jetpack Compose"],
           ["una app de control de gastos", "una app para reservar aulas", "una app de lista de la compra compartida"],
           ["an expenses tracking app", "a classroom booking app", "a shared shopping list app"],
           ["publicada en Google Play con {d} descargas", "con {np} pantallas", "con {nt} tests de la capa de datos"],
           ["published on Google Play with {d} downloads", "with {nt} data-layer tests"],
           ["con arquitectura MVVM para poder probar la lógica", "y Room para que funcione sin conexión"],
           ["with an MVVM architecture to keep the logic testable", "using Room so it works offline"]),
    Perfil(["Desarrollador Python junior", "Analista de datos junior", "Desarrolladora Python junior"], ["Junior Python developer", "Junior data analyst"],
           ["Python", "Pandas", "FastAPI", "Django", "Scikit-learn"],
           ["Python"],
           ["un script que automatiza los informes de ventas", "un modelo que clasifica incidencias", "una API de consulta de horarios"],
           ["a script that automates sales reports", "a model that classifies support tickets", "a timetable lookup API"],
           ["que ahorra {h} horas a la semana", "que procesa {d} registros en segundos", "con {nt} tests de pytest"],
           ["saving {h} hours a week", "processing {d} records in seconds", "with {nt} pytest tests"],
           ["y separé los datos de prueba antes de entrenar para no engañarme", "con los pasos documentados en un notebook reproducible"],
           ["keeping a held-out set aside before training", "with a reproducible notebook"]),
    Perfil(["Desarrollador PHP junior", "Desarrolladora web junior"], ["Junior PHP developer"],
           ["PHP", "Laravel", "MySQL"],
           ["Laravel", "PHP"],
           ["una web de reservas para un restaurante", "un gestor de socios para una asociación"],
           ["a restaurant booking site", "a membership manager"],
           ["que usan {nu} personas", "con {nt} tests de funcionalidades"],
           ["used by {nu} people", "with {nt} feature tests"],
           ["con roles y permisos para que cada socio vea solo lo suyo"],
           ["with roles so each member only sees their own data"]),
    Perfil(["Desarrollador .NET junior", "Desarrolladora C# junior"], ["Junior .NET developer"],
           ["C#", ".NET", "SQL Server"],
           ["C#", ".NET"],
           ["una aplicación de escritorio de inventario", "una API de fichajes"],
           ["an inventory desktop app", "a time-tracking API"],
           ["con {nt} tests unitarios", "que sustituyó una hoja de cálculo que usaban {nu} personas"],
           ["with {nt} unit tests", "replacing a spreadsheet used by {nu} people"],
           ["con Entity Framework y migraciones para no tocar la base de datos a mano"],
           ["with Entity Framework migrations"]),
]

VERBOS_ES = ["Desarrollé", "Construí", "Implementé", "Diseñé y programé", "Programé", "Creé", "Monté"]
VERBOS_EN = ["Built", "Developed", "Implemented", "Designed and built", "Created"]
VACIAS_ES_GENERO = {
    "m": ["Apasionado por la tecnología", "Motivado y resolutivo", "Siempre dispuesto a aprender", "Comprometido con mi desarrollo profesional", "Curioso por naturaleza",
          "Orientado a resultados", "Responsable y trabajador"],
    "f": ["Apasionada por la tecnología", "Motivada y resolutiva", "Siempre dispuesta a aprender", "Comprometida con mi desarrollo profesional", "Curiosa por naturaleza",
          "Orientada a resultados", "Responsable y trabajadora"],
}
VACIAS_ES_NEUTRAS = ["Con muchas ganas de aprender", "Busco nuevos retos", "Amante de la innovación", "Capacidad de trabajo en equipo", "Gran capacidad de adaptación",
                     "En búsqueda activa de empleo", "Me encanta resolver problemas", "Perfil polivalente", "Proactividad y dinamismo"]
VACIAS_ES = VACIAS_ES_NEUTRAS + VACIAS_ES_GENERO["m"]          # solo para listados de una frase


def vacias(r: random.Random, es: bool) -> List[str]:
    """Frases hechas con el mismo género en todo el texto (nada de «Comprometida… y motivado»)."""
    if not es:
        return VACIAS_EN
    return VACIAS_ES_NEUTRAS + VACIAS_ES_GENERO[r.choice("mf")]


VACIAS_EN = ["Passionate about technology", "Eager to learn", "Proactive and dynamic", "Looking for new challenges", "Results-oriented", "Hard-working team player",
             "Open to work", "Motivated self-starter", "Problem solver", "Fast learner"]
TODAS = sorted({t for p in PERFILES for t in p.stack} | {"AWS", "Kubernetes", "Git", "Linux", "HTML", "CSS", "JavaScript", "MongoDB", "Redis"})


def cifras(rng: random.Random) -> Dict[str, object]:
    a = rng.choice([450, 600, 800, 1200, 2000])
    return {"n": rng.choice([3, 4, 6, 8, 12, 15, 24, 35, 40, 60, 120, 300]), "nt": rng.choice([12, 18, 24, 35, 48, 60, 120]),
            "np": rng.choice([4, 6, 8, 10, 12, 15]), "nu": rng.choice([8, 12, 15, 20, 40, 120]), "nr": rng.choice([200, 500, 1200, 3000]), "a": a, "b": rng.choice([60, 90, 120, 180, 250]),
            "p": rng.choice([45, 60, 70, 78, 85, 92]), "p2": rng.choice([82, 86, 89, 91, 93]), "c": rng.choice(["1,2", "1,8", "2,1"]),
            "a2": rng.choice([48, 55, 62, 70]), "b2": rng.choice([88, 92, 95, 98]), "d": rng.choice([50, 120, 300, 1000]), "v": rng.choice([3, 5, 6, 7]),
            "h": rng.choice([2, 3, 4, 6, 8])}


def stack(rng: random.Random, p: Perfil, k: int) -> List[str]:
    """k tecnologías del perfil, siempre empezando por la principal (nunca «con JUnit» o «con Docker» a secas)."""
    primera = rng.choice(p.principal)
    resto = [t for t in p.stack if t != primera]
    return [primera] + rng.sample(resto, min(k - 1, len(resto)))


def y(es: bool, items: List[str]) -> str:
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + (" y " if es else " and ") + items[-1]


def mayus(texto: str) -> str:
    """Primera letra en mayúscula sin tocar el resto («Una API», no «Una api»)."""
    return texto[:1].upper() + texto[1:]


def minus(texto: str) -> str:
    """Primera letra en minúscula sin tocar el resto («desarrollador .NET junior», no «.net»)."""
    return texto[:1].lower() + texto[1:]


def sin_prefijo(texto: str) -> str:
    for prefijo in ("y ", "con ", "and ", "with ", "using "):
        if texto.startswith(prefijo):
            return texto[len(prefijo):]
    return texto


def destino(r: random.Random, p: Perfil, proyecto: str) -> str:
    """El proyecto con su destinatario, salvo que ya lo diga («web de reservas para un restaurante» no lleva otro «para»)."""
    return proyecto if " para " in proyecto else proyecto + " " + r.choice(p.para_quien_es)


def con_quien(r: random.Random, p: Perfil, proyectos: List[str]) -> str:
    """Un proyecto con su destinatario explícito: README de nivel 2 = qué es y PARA QUIÉN (RUBRICA). «Para reservar aulas» dice para qué, no para quién."""
    sin_para = [x for x in proyectos if " para " not in x] or proyectos
    return r.choice(sin_para) + " " + r.choice(p.para_quien_es)


def principal(r: random.Random, p: Perfil) -> str:
    return r.choice(p.principal)


def adorno(rng: random.Random, texto: str) -> str:
    """Cambios de forma que no cambian el fondo: viñeta y punto final."""
    if rng.random() < 0.3:
        texto = rng.choice(["• ", "- ", "– "]) + texto
    if rng.random() < 0.5 and not texto.endswith((".", ")")):
        texto += "."
    return texto


# Una plantilla es una función (rng, perfil, es) -> texto. La etiqueta la da la lista donde está, según la rúbrica.
Plantilla = Callable[[random.Random, Perfil, bool], str]


def _v(rng: random.Random, es: bool) -> str:
    return rng.choice(VERBOS_ES if es else VERBOS_EN)


VINETA: Dict[int, List[Plantilla]] = {
    0: [
        lambda r, p, es: (lambda v: v[0] + ", " + minus(v[1]))(r.sample(vacias(r, es), 2)),
        lambda r, p, es: ("Responsable de tareas varias en " + r.choice(["el departamento", "el proyecto", "la empresa"])) if es else "Responsible for various tasks in the team",
        lambda r, p, es: ("Funciones: apoyo al equipo, tareas de desarrollo y otras tareas asignadas") if es else "Duties: supporting the team and other assigned tasks",
        lambda r, p, es: ("Aporté valor en un entorno dinámico y exigente") if es else "Added value in a fast-paced environment",
        lambda r, p, es: ("Experiencia en el sector tecnológico " + r.choice(["(2022-2023)", "durante dos años", "en 2023"])) if es else "Experience in the tech sector (2022-2023)",
        lambda r, p, es: ("Buen manejo de herramientas informáticas y ofimática") if es else "Good computer skills",
    ],
    1: [
        lambda r, p, es: (f"Escribí, mantuve y probé código en {principal(r, p)}") if es else f"Wrote, maintained, and tested {principal(r, p)} code",
        lambda r, p, es: (f"Curso de {r.choice([40, 60, 113, 200])} horas de {principal(r, p)}") if es else f"Completed {r.choice([40, 60, 113])}+ hours of {principal(r, p)} training",
        lambda r, p, es: r.choice(["Conversor de texto a voz", "Proyecto de fin de grado en equipo", "Participación en retos de programación"] if es
                                  else ["Text-to-speech converter", "Team final project", "Mainly worked on the e-commerce project"]),
        lambda r, p, es: ("Participé en el desarrollo de " + r.choice(p.proyectos_es)) if es else "Took part in the development of " + r.choice(p.proyectos_en),
        lambda r, p, es: ("Colaboré con el equipo en " + r.choice(p.proyectos_es)) if es else "Helped the team with " + r.choice(p.proyectos_en),
        lambda r, p, es: f"{_v(r, es)} {r.choice(p.proyectos_es if es else p.proyectos_en)}",
        lambda r, p, es: ("Tecnologías: " if es else "Tech: ") + ", ".join(r.sample(TODAS, r.choice([6, 8, 10]))),       # relleno: dice con qué, no qué hizo
        lambda r, p, es: ("Prácticas de desarrollo en una empresa de software haciendo tareas de " + r.choice(["frontend", "backend", "mantenimiento"])) if es else "Software internship doing maintenance tasks",
        lambda r, p, es: ("Uso de " + y(es, stack(r, p, 2)) + " en proyectos de clase") if es else "Used " + y(es, stack(r, p, 2)) + " in class projects",
    ],
    2: [
        lambda r, p, es: (f"{mayus(r.choice(p.proyectos_es))} en {principal(r, p)}") if es else f"{mayus(r.choice(p.proyectos_en))} in {principal(r, p)}",
        lambda r, p, es: f"{mayus(r.choice(p.proyectos_es if es else p.proyectos_en))} ({' + '.join(stack(r, p, 2))})",
        lambda r, p, es: (f"En mis prácticas trabajé con {y(es, stack(r, p, 2))} en {r.choice(['mantenimiento web', 'resolución de incidencias', 'nuevas pantallas'])}")
        if es else f"During my internship I worked with {y(es, stack(r, p, 2))} on bug fixing",
        lambda r, p, es: f"{_v(r, es)} {r.choice(p.proyectos_es if es else p.proyectos_en)} {'con' if es else 'with'} {y(es, stack(r, p, r.choice([1, 2, 3])))}",
        lambda r, p, es: (f"{_v(r, es)} {r.choice(p.proyectos_es)} con {y(es, stack(r, p, 2))}, mejorando el rendimiento") if es else f"{_v(r, es)} {r.choice(p.proyectos_en)} with {y(es, stack(r, p, 2))}, improving performance",
        lambda r, p, es: (f"{_v(r, es)} {r.choice(p.proyectos_es)} con {principal(r, p)} durante las prácticas de 2024") if es else f"{_v(r, es)} {r.choice(p.proyectos_en)} with {principal(r, p)} during my 2024 internship",
        lambda r, p, es: (f"{principal(r, p)}: {r.choice(p.proyectos_es)} que hice en el proyecto final del ciclo") if es else f"{principal(r, p)}: {r.choice(p.proyectos_en)} for my final project",
        lambda r, p, es: (f"Migré {r.choice(p.proyectos_es)} a la última versión de {principal(r, p)}") if es else f"Migrated {r.choice(p.proyectos_en)} to the latest {principal(r, p)}",
        lambda r, p, es: (f"{_v(r, es)} {r.choice(p.proyectos_es)} con {y(es, stack(r, p, 2))}, con muchas ganas de aprender") if es else f"{_v(r, es)} {r.choice(p.proyectos_en)} with {y(es, stack(r, p, 2))}, eager to learn",
    ],
    3: [
        lambda r, p, es: f"{_v(r, es)} {r.choice(p.proyectos_es if es else p.proyectos_en)} {'con' if es else 'with'} {y(es, stack(r, p, 2))} " + r.choice(p.resultados_es if es else p.resultados_en).format(**cifras(r)),
        lambda r, p, es: f"{_v(r, es)} {r.choice(p.proyectos_es if es else p.proyectos_en)} {'con' if es else 'with'} {principal(r, p)} " + r.choice(p.decisiones_es if es else p.decisiones_en),
        lambda r, p, es: (f"{mayus(r.choice(p.proyectos_es))} en {principal(r, p)} " + r.choice(p.resultados_es).format(**cifras(r)) + "; demo y código en github.com/[usuario]/proyecto")
        if es else f"{_v(r, es)} {r.choice(p.proyectos_en)} in {principal(r, p)} " + r.choice(p.resultados_en).format(**cifras(r)) + "; code at github.com/[user]/project",
        lambda r, p, es: (f"Reduje de {cifras(r)['a']} ms a {cifras(r)['b']} ms el tiempo de respuesta de {r.choice(p.proyectos_es)} con {r.choice(['una caché', 'un índice en la base de datos', 'consultas paginadas'])}") if es
        else f"Cut response time of {r.choice(p.proyectos_en)} from {cifras(r)['a']} ms to {cifras(r)['b']} ms with {r.choice(['a cache', 'a database index', 'paginated queries'])}",
        lambda r, p, es: f"{_v(r, es)} {r.choice(p.proyectos_es if es else p.proyectos_en)} {'con' if es else 'with'} {y(es, stack(r, p, 2))} " + r.choice(p.resultados_es if es else p.resultados_en).format(**cifras(r))
        + ", " + r.choice(p.decisiones_es if es else p.decisiones_en),
        lambda r, p, es: (f"Automaticé con {r.choice(['Python', 'un script de Bash', 'GitHub Actions'])} una tarea manual del equipo y ahora lleva minutos en vez de {cifras(r)['h']} horas") if es
        else f"Automated a manual team task with {r.choice(['Python', 'a Bash script', 'GitHub Actions'])}, from {cifras(r)['h']} hours to minutes",
    ],
}


def _rol(r: random.Random, p: Perfil, es: bool) -> str:
    return r.choice(p.rol_es if es else p.rol_en)


TITULAR: Dict[int, List[Plantilla]] = {
    0: [
        lambda r, p, es: " | ".join(r.sample(vacias(r, es), r.choice([1, 2, 3]))),
        lambda r, p, es: ("Estudiante en busca de nuevos retos" if es else "Student looking for new challenges"),
        lambda r, p, es: ("🚀 " + r.choice(VACIAS_ES) + " 💻") if es else "🚀 " + r.choice(VACIAS_EN) + " 💻",
        lambda r, p, es: ("Open to work" + (" · " + r.choice(VACIAS_ES) if r.random() < 0.6 else "")),
        lambda r, p, es: ("Recién titulado con ganas de aprender" if es else "Recent graduate eager to learn") + (" · " + r.choice(VACIAS_ES if es else VACIAS_EN) if r.random() < 0.5 else ""),
    ],
    1: [
        lambda r, p, es: (r.choice(["Desarrollador web", "Desarrolladora Full Stack", "Programador"]) + " en búsqueda de nuevas oportunidades en el desarrollo de software") if es
        else r.choice(ROL_SIN_JUNIOR_EN) + " Looking for New Opportunities in Software Development",
        lambda r, p, es: r.choice(ROL_LLANO_ES if es else ROL_LLANO_EN) + r.choice([" | ", " · ", " "]) + r.choice(VACIAS_ES_NEUTRAS if es else VACIAS_EN),
        lambda r, p, es: r.choice(ROL_LLANO_ES if es else ROL_LLANO_EN) + " | " + " | ".join(r.sample(FORMACION[es], 2)),
        lambda r, p, es: r.choice(["Desarrollador web", "Desarrolladora de software", "Programador", "Desarrollador", "Programadora junior"] if es else ["Software developer", "Developer", "Junior developer"]),
        lambda r, p, es: " | ".join(stack(r, p, r.choice([2, 3]))),
        lambda r, p, es: " | ".join(r.sample(TODAS, r.choice([8, 10, 12]))),                    # relleno de palabras clave
        lambda r, p, es: ("Estudiante de " + r.choice(["DAW", "DAM", "ASIR", "Ingeniería Informática"])) if es else "Computer science student",
        lambda r, p, es: ("Especialista en " + stack(r, p, 1)[0]) if es else stack(r, p, 1)[0] + " expert",
        lambda r, p, es: r.choice(["Desarrollador web", "Programadora", "Desarrolladora junior"] if es else ["Junior developer"]) + (" en " if es else " in ") + r.choice(["Madrid", "Valencia", "Sevilla", "Bilbao", "Málaga", "Zaragoza"]),
        # Un título o un curso no es un rol (RUBRICA, titular 1): con stack sigue siendo 1.
        lambda r, p, es: r.choice(FORMACION[es]) + " | " + ", ".join(stack(r, p, 3)) + " | " + r.choice(FOCO[es]),
        lambda r, p, es: (f"Técnico Superior en {r.choice(['DAW', 'DAM'])} | {y(es, stack(r, p, 2))}") if es else f"{r.choice(FORMACION[False])} | {' · '.join(stack(r, p, 2))}",
    ],
    2: [
        lambda r, p, es: (r.choice(ROL_SIN_JUNIOR_EN) if not es or r.random() < 0.4 else r.choice(["Desarrollador web", "Desarrolladora de software", "Programador"]))
        + " | " + ", ".join(stack(r, p, r.choice([2, 3]))) + " | " + r.choice(FOCO[es]),
        lambda r, p, es: f"{principal(r, p)} Developer | " + " | ".join(stack(r, p, 3)[1:] or [principal(r, p)]),
        lambda r, p, es: f"{_rol(r, p, es)} · {y(es, stack(r, p, 2))}",
        lambda r, p, es: f"{_rol(r, p, es)} | {' | '.join(stack(r, p, 3))}",
        lambda r, p, es: r.choice(ROL_SIN_JUNIOR_EN + ["Full-Stack Developer", "Full Stack Developer"]) + r.choice([" · ", " • ", " | "]).join([""] + stack(r, p, r.choice([2, 3])) + [r.choice(VACIAS_EN)]),
        lambda r, p, es: f"{_rol(r, p, es)} · {y(es, stack(r, p, 2))} · " + r.choice(VACIAS_ES_NEUTRAS if es else VACIAS_EN),
        lambda r, p, es: f"{_rol(r, p, es)} ({y(es, stack(r, p, 2))}) · " + ("buscando primer empleo" if es else "open to my first role"),
    ],
    3: [
        lambda r, p, es: f"{_rol(r, p, es)} · {y(es, stack(r, p, 2))} · " + r.choice(p.proyectos_es if es else p.proyectos_en) + " " + r.choice(p.resultados_es if es else p.resultados_en).format(**cifras(r)),
        lambda r, p, es: f"{_rol(r, p, es)} | {' · '.join(stack(r, p, 2))} | " + ("mi proyecto: " if es else "built ") + r.choice(p.proyectos_es if es else p.proyectos_en) + (" (demo y código abiertos)" if es else " (live demo + code)"),
        lambda r, p, es: (f"{_rol(r, p, es)} · {principal(r, p)} · prácticas en [empresa] " + r.choice(["migrando una API antigua", "añadiendo tests a un módulo heredado", "automatizando despliegues con GitHub Actions"]))
        if es else f"{_rol(r, p, es)} · {principal(r, p)} · intern at [company] adding tests to legacy code",
        lambda r, p, es: f"{_rol(r, p, es)} · {y(es, stack(r, p, 2))} · " + r.choice(["app en Google Play con 300 descargas", "API con 24 tests y CI", "web en producción para un club", "proyecto con demo en Vercel"]
                                                                                 if es else ["app on Google Play, 300 downloads", "API with 24 tests and CI", "live site for a local club"]),
        lambda r, p, es: f"{_rol(r, p, es)} | {' · '.join(stack(r, p, 2))} | " + r.choice([x for x in (p.resultados_es if es else p.resultados_en) if "egistros" not in x and "records" not in x]).format(**cifras(r)) + (" en mi proyecto principal" if es else " in my main project"),
    ],
}

CIUDADES = ["Madrid", "Valencia", "Sevilla", "Bilbao", "Málaga", "Zaragoza", "Granada", "Vigo"]


ROL_LLANO_ES = ["Desarrollador junior", "Desarrolladora junior", "Desarrollador Web Junior", "Desarrolladora Web Junior", "Programador junior",
                "Desarrollador junior en formación", "Desarrolladora junior en formación"]
ROL_LLANO_EN = ["Junior developer", "Junior Software Developer", "Junior Web Developer", "Aspiring developer"]
ROL_SIN_JUNIOR_EN = ["Software Developer", "Software Engineer", "Full Stack Developer", "Web Developer", "Entry-Level Software Engineer"]
FOCO = {True: ["Interés en backend", "Buscando prácticas", "Abierto a remoto", "Buscando mi primera oportunidad"],
        False: ["Seeking Backend Opportunities", "Open to Remote", "Ready to Build", "Looking for my first role"]}
FORMACION = {True: ["Estudiante FP DAW", "Estudiante de 2º de DAM", "Bootcamp Full Stack", "Técnico Superior en DAM"],
             False: ["Bootcamp graduate", "CS student", "DAM student"]}


def _frases(r: random.Random, es: bool, n: int, neutras: bool = False) -> str:
    return ". ".join(r.sample(VACIAS_ES_NEUTRAS if (es and neutras) else vacias(r, es), n)) + "."


ACERCA: Dict[int, List[Plantilla]] = {
    0: [
        lambda r, p, es: _frases(r, es, r.choice([3, 4])),
        lambda r, p, es: ("Soy una persona " + r.choice(["proactiva", "trabajadora", "responsable"]) + ", " + r.choice(["dinámica", "resolutiva", "creativa"]) + " y con muchas ganas de crecer profesionalmente. "
                          + _frases(r, es, 2, neutras=True)) if es else "I am a hard-working and dynamic person, eager to grow. " + _frases(r, es, 2),
        lambda r, p, es: ("Me apasiona la tecnología desde pequeño y sueño con trabajar en una gran empresa donde pueda aportar todo mi potencial. " + _frases(r, es, 1))
        if es else "I have loved technology since I was a child and I want to bring all my potential to a big company. " + _frases(r, es, 1),
    ],
    1: [
        lambda r, p, es: (r.choice(ROL_LLANO_ES) + f" con formación en {r.choice(['Desarrollo de Aplicaciones Web (DAW)', 'Desarrollo de Aplicaciones Multiplataforma (DAM)'])}. "
                          + "Aprendo construyendo proyectos y " + r.choice(["me apasiona la programación.", "quiero seguir creciendo profesionalmente."]) + " " + _frases(r, es, 1, neutras=True))
        if es else r.choice(ROL_LLANO_EN) + " focused on learning and improving daily. I rely on feedback and refactoring to get better. " + _frases(r, es, 1),
        lambda r, p, es: ("Estudiante de " + r.choice(["DAM", "DAW", "Ingeniería Informática"]) + ". Me interesa el desarrollo de software y la creación de soluciones para necesidades reales. " + _frases(r, es, 1, neutras=True))
        if es else "Software Engineering student. I am seeking a career as a back-end developer to gain practical experience. " + _frases(r, es, 1),
        lambda r, p, es: (f"Soy de {r.choice(CIUDADES)} y acabo de terminar {r.choice(['el ciclo de DAW', 'el ciclo de DAM', 'un bootcamp', 'la carrera'])}. Me gusta aprender cosas nuevas y trabajar en equipo.")
        if es else f"I am from {r.choice(CIUDADES)} and I just finished my studies. I like learning and working in a team.",
        lambda r, p, es: (f"Trabajé {r.choice(['cuatro', 'seis', 'diez'])} años en {r.choice(['hostelería', 'atención al cliente', 'logística'])} y ahora me estoy reconvirtiendo a la programación. " + _frases(r, es, 1))
        if es else "I worked in hospitality for years and I am now moving into programming. " + _frases(r, es, 1),
        lambda r, p, es: (f"{_rol(r, p, es)} en {r.choice(CIUDADES)}. En mi tiempo libre me gusta el deporte y la música. " + _frases(r, es, 1, neutras=True))
        if es else f"{_rol(r, p, es)} based in {r.choice(CIUDADES)}. I enjoy sports and music. " + _frases(r, es, 1),
    ],
    2: [
        lambda r, p, es: ("Soy " + minus(r.choice(ROL_LLANO_ES)) + f" con formación en {r.choice(['DAW', 'DAM'])} y experiencia trabajando con tecnologías como {y(es, stack(r, p, 3))}. "
                          + _frases(r, es, 1, neutras=True))
        if es else f"I am a junior developer with hands-on experience with {y(es, stack(r, p, 3))}. " + _frases(r, es, 1),
        lambda r, p, es: (f"Soy {minus(_rol(r, p, es))} y trabajo con {y(es, stack(r, p, 2))}. Busco mi primer puesto en un equipo de producto donde seguir aprendiendo.")
        if es else f"I am a {minus(_rol(r, p, es))} working with {y(es, stack(r, p, 2))}. I am looking for my first role in a product team.",
        lambda r, p, es: (f"Terminé {r.choice(['DAW', 'DAM'])} en {r.choice(CIUDADES)}. Durante el ciclo he hecho proyectos con {y(es, stack(r, p, 3))}. " + _frases(r, es, 1) + " Busco prácticas o un primer empleo.")
        if es else f"I finished my studies and built projects with {y(es, stack(r, p, 3))}. " + _frases(r, es, 1) + " Looking for a first job.",
        lambda r, p, es: (f"Vengo de {r.choice(['hostelería', 'atención al cliente', 'logística'])} y llevo un año programando con {y(es, stack(r, p, 2))}. Quiero trabajar como {minus(_rol(r, p, es))}.")
        if es else f"I come from customer service and have been coding with {y(es, stack(r, p, 2))} for a year. I want to work as a {minus(_rol(r, p, es))}.",
    ],
    3: [
        lambda r, p, es: (f"Soy {minus(_rol(r, p, es))} y trabajo con {y(es, stack(r, p, 2))}. Mi proyecto principal es {r.choice(p.proyectos_es)} " + r.choice(p.resultados_es).format(**cifras(r))
                          + "; el código está en github.com/[usuario]. Busco un equipo donde se revise el código.")
        if es else f"I am a {minus(_rol(r, p, es))} working with {y(es, stack(r, p, 2))}. I built {r.choice(p.proyectos_en)} " + r.choice(p.resultados_en).format(**cifras(r)) + "; code on GitHub. Looking for a team with code review.",
        lambda r, p, es: (f"Terminé {r.choice(['DAW', 'DAM'])} y en las prácticas {r.choice(['añadí tests a un módulo que no tenía ninguno', 'migré un proyecto antiguo a ' + principal(r, p), 'automaticé el despliegue con GitHub Actions'])}. "
                          f"Por mi cuenta hice {r.choice(p.proyectos_es)} en {principal(r, p)} " + r.choice(p.resultados_es).format(**cifras(r)) + ". " + _frases(r, es, 1))
        if es else f"During my internship I added tests to an untested module. I also built {r.choice(p.proyectos_en)} in {principal(r, p)} " + r.choice(p.resultados_en).format(**cifras(r)) + ".",
        lambda r, p, es: (f"Vengo de {r.choice(['hostelería', 'atención al cliente', 'logística'])}, donde aprendí a escuchar a quien usa el producto. Ahora programo con {y(es, stack(r, p, 2))}: "
                          f"hice {r.choice(p.proyectos_es)} " + r.choice(p.resultados_es).format(**cifras(r)) + ". Puedes ver la demo desde Destacados.")
        if es else f"I come from customer service. Now I code with {y(es, stack(r, p, 2))}: I built {r.choice(p.proyectos_en)} " + r.choice(p.resultados_en).format(**cifras(r)) + ". Demo in Featured.",
    ],
}

NOMBRES = ["PistaLibre", "TareasYa", "Recetario", "GastoClaro", "Turnos", "CitaFácil", "BiciRuta", "SocioNet", "Inventa", "Fichaje"]
ARRANQUE = {"Java": "`./mvnw spring-boot:run`", "Spring Boot": "`./mvnw spring-boot:run`", "Node.js": "`npm install && npm run dev`", "NestJS": "`npm run start:dev`",
            "Express": "`npm start`", "React": "`npm run dev`", "Next.js": "`npm run dev`", "Python": "`python -m app`", "FastAPI": "`uvicorn app.main:app`",
            "Django": "`python manage.py runserver`", "Laravel": "`php artisan serve`", "PHP": "`php -S localhost:8000`", "Flutter": "`flutter run`", "Kotlin": "`./gradlew installDebug`", "Jetpack Compose": "`./gradlew installDebug`",
            ".NET": "`dotnet run`", "C#": "`dotnet run`", "Angular": "`ng serve`"}


def _arranque(r: random.Random, p: Perfil) -> Tuple[str, str]:
    con = [t for t in p.principal if t in ARRANQUE] or ["Docker"]
    t = r.choice(con)
    return t, ARRANQUE.get(t, "`docker compose up`")


README: Dict[int, List[Plantilla]] = {
    0: [
        lambda r, p, es: f"# {r.choice(['ProyectoFinal', 'frontend', 'my-app'])}\nThis project was generated using [Angular CLI](https://github.com/angular/angular-cli) version {r.choice(['16.2.0', '17.3.8', '20.3.24'])}.\n## Development server\nRun `ng serve`",
        lambda r, p, es: "ZendSkeletonApplication\nIntroduction\nThis is a simple, skeleton application using the ZF2 MVC layer and module systems.",
        lambda r, p, es: r.choice(["# proyecto", "# app", "# practica-final", "# test"]) + ("\n" + r.choice(["Proyecto de clase.", "TODO", ""]) if r.random() < 0.6 else ""),
        lambda r, p, es: "# Getting Started with Create React App\nThis project was bootstrapped with Create React App.",
        lambda r, p, es: "# Laravel\nLaravel is a web application framework with expressive, elegant syntax.",
        lambda r, p, es: ("Descripción del proyecto" if es else "Project description") + r.choice(["", ".", " (pendiente)"]),
        lambda r, p, es: "# " + r.choice(["proyecto-daw", "practica", "trabajo-final", "tfg"]) + "\n" + ("Proyecto de " + r.choice(["DAW", "DAM", "clase", "fin de ciclo"]) if es else "School project"),
        lambda r, p, es: "# " + r.choice(NOMBRES) + "\n## " + ("Instalación" if es else "Installation") + "\n" + r.choice(["npm install", "pip install -r requirements.txt", "composer install", "mvn install"]),
    ],
    1: [
        lambda r, p, es: (f"# {r.choice(NOMBRES)}\nProyecto final del ciclo de {r.choice(['DAW', 'DAM'])}. Se ha desarrollado {destino(r, p, r.choice(p.proyectos_es))} "
                          + "que permite a los usuarios registrarse, consultar y gestionar sus datos.")
        if es else f"# {r.choice(NOMBRES)}\nFinal project. {mayus(r.choice(p.proyectos_en))} that lets users sign up and manage their data.",
        lambda r, p, es: (f"# README\nHola, esta es una aplicación web desarrollada para el curso de {r.choice(['Desarrollo de Aplicaciones Web', 'Programación'])}. "
                          + f"Para utilizar este repo necesitas {principal(r, p)}.") if es else f"# README\nThis is a web app for my course. You need {principal(r, p)} to run it.",
        lambda r, p, es: f"# {r.choice(NOMBRES)}\n" + mayus(r.choice(p.proyectos_es if es else p.proyectos_en)),
        lambda r, p, es: f"{r.choice(NOMBRES)}: " + r.choice(p.proyectos_es if es else p.proyectos_en),
        lambda r, p, es: f"# {r.choice(NOMBRES)}\n" + ("Mi proyecto final del ciclo." if es else "My final project."),
        lambda r, p, es: f"# {r.choice(NOMBRES)}\n" + ("Tecnologías: " if es else "Tech: ") + ", ".join(stack(r, p, 3)),
    ],
    2: [
        lambda r, p, es: (lambda n, t: (f"# {n}\n{n} es {con_quien(r, p, p.proyectos_es)} desarrollada como proyecto {r.choice(['intermodular de 2º DAW', 'final de DAM', 'de fin de ciclo'])}. "
                                        + f"El proyecto está desarrollado con {y(es, t)}" + r.choice([".", " y está dividido en backend y frontend."])) if es else
                          f"# {n}\n{n} is {con_quien(r, p, p.proyectos_en)} built as my final project. It is developed with {y(es, t)}, split into backend and frontend.")(r.choice(NOMBRES), stack(r, p, 3)),
        lambda r, p, es: (f"# {r.choice(NOMBRES)}\n{principal(r, p)}\n{mayus(con_quien(r, p, p.proyectos_es))}.") if es else f"# {r.choice(NOMBRES)}\n{principal(r, p)}\n{mayus(con_quien(r, p, p.proyectos_en))}.",
        lambda r, p, es: (f"# {r.choice(NOMBRES)}\n{mayus(con_quien(r, p, p.proyectos_es))}. Usa {y(es, stack(r, p, 2))}.")
        if es else f"# {r.choice(NOMBRES)}\n{mayus(r.choice(p.proyectos_en))} for a small local club, built with {y(es, stack(r, p, 2))}.",
        lambda r, p, es: (f"{r.choice(NOMBRES)} es {con_quien(r, p, p.proyectos_es)}. Usa {y(es, stack(r, p, 2))}.")
        if es else f"{r.choice(NOMBRES)} is {r.choice(p.proyectos_en)} for small teams. It uses {y(es, stack(r, p, 2))}.",
        lambda r, p, es: (f"# {r.choice(NOMBRES)}\n{mayus(con_quien(r, p, p.proyectos_es))} con {y(es, stack(r, p, 2))}. " + r.choice(["Proyecto en desarrollo.", "Cualquier sugerencia es bienvenida."]))
        if es else f"# {r.choice(NOMBRES)}\n{mayus(r.choice(p.proyectos_en))} for a small team, with {y(es, stack(r, p, 2))}. Work in progress.",
    ],
    3: [
        lambda r, p, es: (lambda t: (f"# {r.choice(NOMBRES)}\n{mayus(destino(r, p, r.choice(p.proyectos_es)))}, en {t[0]}. Se arranca con {t[1]} y los tests se pasan en CI. "
                                     + mayus(sin_prefijo(r.choice(p.decisiones_es))) + ".") if es else
                          f"# {r.choice(NOMBRES)}\n{mayus(r.choice(p.proyectos_en))} for a local club, built with {t[0]}. Run it with {t[1]}; tests run in CI. " + mayus(sin_prefijo(r.choice(p.decisiones_en))) + ".")(_arranque(r, p)),
        lambda r, p, es: (lambda t: (f"{r.choice(NOMBRES)} es {destino(r, p, r.choice(p.proyectos_es))} en {t[0]}, " + r.choice(p.resultados_es).format(**cifras(r))
                                     + f". Para probarlo: {t[1]}. Demo: [enlace a la demo].") if es else
                          f"{r.choice(NOMBRES)} is {r.choice(p.proyectos_en)} in {t[0]}, " + r.choice(p.resultados_en).format(**cifras(r)) + f". Try it: {t[1]}. Live demo: [link].")(_arranque(r, p)),
        lambda r, p, es: (lambda t: (f"# {r.choice(NOMBRES)}\n{mayus(destino(r, p, r.choice(p.proyectos_es)))} con {t[0]}. **Por qué así:** " + sin_prefijo(r.choice(p.decisiones_es))
                                     + f". **Cómo ejecutarlo:** {t[1]}.") if es else
                          f"# {r.choice(NOMBRES)}\n{mayus(r.choice(p.proyectos_en))} for a local club, with {t[0]}. **Why:** " + r.choice(p.decisiones_en) + f". **Run:** {t[1]}.")(_arranque(r, p)),
    ],
}

PLANTILLAS: Dict[str, Dict[int, List[Plantilla]]] = {"vineta": VINETA, "titular": TITULAR, "acerca": ACERCA, "readme": README}
# A partes iguales. Se probó 20/30/30/20 (como los textos reales de oro/) y no mejoró ahí; README empeoró (F1 0,73 -> 0,67).
REPARTO = {0: 0.25, 1: 0.25, 2: 0.25, 3: 0.25}
PROPORCION_INGLES = {"vineta": 0.2, "titular": 0.25, "acerca": 0.2, "readme": 0.3}


def es_de_evaluacion(indice_plantilla: int, total: int) -> bool:
    """La última plantilla de cada etiqueta va entera a evaluación: el modelo nunca ha visto esa forma de escribir."""
    return indice_plantilla == total - 1


def generar(tipo: str) -> List[dict]:
    rng = random.Random(f"filtro-junior-{tipo}-v2")
    vistos = set()
    filas: List[dict] = []
    for etiqueta, plantillas in PLANTILLAS[tipo].items():
        por_etiqueta = round(OBJETIVO[tipo] * REPARTO[etiqueta])
        hechos = intentos = 0
        while hechos < por_etiqueta and intentos < por_etiqueta * 300:
            intentos += 1
            i = rng.randrange(len(plantillas))
            es = rng.random() >= PROPORCION_INGLES[tipo]
            texto = plantillas[i](rng, rng.choice(PERFILES), es)
            if tipo == "vineta":
                texto = adorno(rng, texto)
            if texto in vistos:
                continue
            vistos.add(texto)
            filas.append({"id": f"{tipo}-{len(filas):04d}", "texto": texto, "etiqueta": etiqueta, "idioma": "es" if es else "en", "origen": "sintetico",
                          "plantilla": f"{tipo}-{etiqueta}-{i}", "particion": "evaluacion" if es_de_evaluacion(i, len(plantillas)) else "entrenamiento"})
            hechos += 1
    rng.shuffle(filas)
    return filas


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    for tipo in OBJETIVO:
        filas = generar(tipo)
        with (DESTINO / f"{tipo}.jsonl").open("w", encoding="utf-8", newline="\n") as salida:
            salida.write("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in filas))
        reparto = {e: sum(1 for f in filas if f["etiqueta"] == e) for e in range(4)}
        evaluacion = sum(1 for f in filas if f["particion"] == "evaluacion")
        print(f"{tipo}: {len(filas)} ejemplos {reparto} · evaluación {evaluacion} (plantillas que no se ven al entrenar)")


if __name__ == "__main__":
    main()
