"""A1: añade a `datos/vineta.jsonl` viñetas buenas en inglés y negativos de relleno (listas de tecnologías repetidas).

Uso: python entrenamiento/ampliar_vineta.py   (idempotente: no vuelve a añadir lo que ya está, se reconoce por `origen: "sintetico-a1"`).
Determinista: semilla fija. Cada plantilla va entera a entrenamiento o a evaluación (una de cada cinco), como en `generar.py`.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import List

RUTA = Path(__file__).resolve().parent / "datos" / "vineta.jsonl"
SEMILLA = 20261103

VERBOS = ["Built", "Developed", "Implemented", "Designed", "Deployed", "Automated", "Migrated", "Refactored", "Optimized", "Created", "Integrated", "Shipped"]
COSAS = ["a REST API", "a booking service", "an inventory dashboard", "a CLI tool", "a Telegram bot", "a payments module", "a search endpoint",
         "a reporting job", "a mobile app", "an authentication flow", "a data pipeline", "a notification service"]
TECNOLOGIAS = ["Python", "FastAPI", "Spring Boot", "React", "Node.js", "PostgreSQL", "Docker", "Redis", "TypeScript", "Django", "Kotlin", "Vue", "MongoDB"]
RESULTADOS = ["serving 500 requests per minute", "cutting response time from 800 ms to 120 ms", "covered by 35 tests", "saving 3 hours a week",
              "handling 2,000 daily users", "reducing errors by 40%", "with 92% test coverage", "processing 10k records per run"]
DECISIONES = ["to prevent duplicate records", "so deployments run on every pull request", "with a demo at https://demo.example.dev",
              "after comparing two caching strategies", "using an index to avoid a full scan"]
RELLENO_INGLES = ["Motivated team player with a passion for technology", "Hard-working and eager to learn new technologies",
                  "Responsible for various tasks in the project", "Knowledge of programming and software development"]


def _plantillas() -> List[dict]:
    azar = random.Random(SEMILLA)
    filas: List[dict] = []

    def poner(texto: str, etiqueta: int, plantilla: str, particion: str):
        filas.append({"texto": texto, "etiqueta": etiqueta, "idioma": "en", "origen": "sintetico-a1", "plantilla": plantilla, "particion": particion})

    def particion(i: int) -> str:
        return "evaluacion" if i % 5 == 4 else "entrenamiento"

    for i in range(10):          # buenas, con cifra (nivel 3)
        for _ in range(8):
            v, c, t, r = azar.choice(VERBOS), azar.choice(COSAS), azar.choice(TECNOLOGIAS), azar.choice(RESULTADOS)
            forma = i % 5
            texto = [f"{v} {c} with {t}, {r}.", f"{v} {c} in {t} {r}", f"{v} {c} using {t} and {azar.choice(TECNOLOGIAS)}, {r}.",
                     f"{c.capitalize()} built with {t}, {r}.", f"{v} {c} ({t}) {r}"][forma]
            poner(texto, 3, f"vineta-3-a1en{i}", particion(i))
    for i in range(5):           # buenas con decisión o enlace (nivel 3)
        for _ in range(8):
            v, c, t, d = azar.choice(VERBOS), azar.choice(COSAS), azar.choice(TECNOLOGIAS), azar.choice(DECISIONES)
            poner(f"{v} {c} with {t} {d}.", 3, f"vineta-3-a1endec{i}", particion(i))
    for i in range(5):           # correctas sin resultado (nivel 2)
        for _ in range(8):
            v, c, t = azar.choice(VERBOS), azar.choice(COSAS), azar.choice(TECNOLOGIAS)
            poner([f"{v} {c} with {t}", f"{v} {c} in {t}.", f"Worked on {c} using {t}", f"{c.capitalize()} with {t}", f"{v} {c} and learned {t}"][i], 2, f"vineta-2-a1en{i}", particion(i))
    for i in range(10):          # relleno de palabras clave: listas con repeticiones (nivel 0)
        for _ in range(6):
            tecs = [azar.choice(TECNOLOGIAS) for _ in range(azar.randint(5, 12))]
            tecs[:3] = [tecs[0]] * 3                     # repetidas a propósito
            azar.shuffle(tecs)
            lista = ", ".join(tecs) if i % 2 else " ".join(tecs)
            poner(["Skills: ", "", "Technologies: ", "Keywords: "][i % 4] + lista, 0, f"vineta-0-a1relleno{i}", particion(i))
    for i, base in enumerate(RELLENO_INGLES):
        for variante in ("", ".", " in a fast-paced environment", ", always learning"):
            poner(base + variante, 0, f"vineta-0-a1ingles{i}", particion(i))
    return filas


def main() -> int:
    existentes = [json.loads(ln) for ln in RUTA.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if any(f.get("origen") == "sintetico-a1" for f in existentes):
        print("Ya ampliado: nada que hacer.")
        return 0
    vistos = {f["texto"] for f in existentes}
    nuevas = []
    for f in _plantillas():
        if f["texto"] in vistos:
            continue
        vistos.add(f["texto"])
        f["id"] = f"vineta-a1-{len(nuevas):04d}"
        nuevas.append(f)
    with RUTA.open("a", encoding="utf-8", newline="\n") as salida:
        for f in nuevas:
            salida.write(json.dumps(f, ensure_ascii=False) + "\n")
    print(f"Añadidas {len(nuevas)} filas a {RUTA.name}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
