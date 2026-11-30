"""Entrena el clasificador de un tipo con regresión logística (solo biblioteca estándar) y escribe `datos/modelo_<tipo>.json`.

Uso: python scripts/entrenar.py <vineta|titular|acerca|readme> [--salida ARCHIVO]
Determinista: semilla y número de épocas fijos; dos ejecuciones con los mismos datos dan el mismo archivo byte a byte.
Etiqueta binaria: la etiqueta de la rúbrica >= 2 es «bueno». La división la fija `entrenamiento/division.py` (por plantilla); si existe
`entrenamiento/oro/<tipo>.jsonl` (textos reales etiquetados a mano), sus métricas salen aparte en `metricas.oro`.
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
sys.path.insert(0, str(RAIZ / "entrenamiento"))

from division import dividir  # noqa: E402

from filtro_junior.nucleo import clasificador, datos  # noqa: E402

SEMILLA = 2026
EPOCAS = 30
TASA = 0.5
L2 = 1e-5
UMBRAL = 0.5
ESQUEMA = 1


def cargar(tipo: str) -> Tuple[List[dict], str]:
    ruta = RAIZ / "entrenamiento" / "datos" / f"{tipo}.jsonl"
    crudo = ruta.read_bytes()
    filas = [json.loads(ln) for ln in crudo.decode("utf-8").splitlines() if ln.strip()]
    return filas, hashlib.sha256(crudo).hexdigest()


def entrenar(filas: List[dict], tipo: str = "") -> Tuple[Dict[int, float], float]:
    datos = [(clasificador.rasgos(f["texto"], tipo), 1 if f["etiqueta"] >= 2 else 0) for f in filas]
    pesos: Dict[int, float] = {}
    sesgo = 0.0
    azar = random.Random(SEMILLA)
    orden = list(range(len(datos)))
    for _ in range(EPOCAS):
        azar.shuffle(orden)
        for i in orden:
            x, y = datos[i]
            z = sesgo + sum(pesos.get(k, 0.0) * v for k, v in x.items())
            error = clasificador.sigmoide(z) - y
            for k, v in x.items():
                pesos[k] = pesos.get(k, 0.0) - TASA * (error * v + L2 * pesos.get(k, 0.0))
            sesgo -= TASA * error
    return pesos, sesgo


def regla_actual(texto: str) -> bool:
    """El método de antes del modelo para las viñetas (`cv.reglas`): una línea «prueba algo» si tiene cifra, enlace o decisión."""
    from filtro_junior.modulos.cv.reglas import DECISION, NUMERO, URL
    return bool(NUMERO.search(texto) or URL.search(texto) or DECISION.search(texto))


def metricas(modelo: Dict[str, Any], filas: List[dict], predecir: Optional[Callable[[str], bool]] = None) -> Dict[str, float]:
    vp = fp = fn = vn = 0
    for f in filas:
        pred = predecir(f["texto"]) if predecir else clasificador.puntuacion_cruda(modelo, f["texto"]) >= modelo["umbral"]
        real = f["etiqueta"] >= 2
        vp, fp, fn, vn = vp + (pred and real), fp + (pred and not real), fn + (not pred and real), vn + (not pred and not real)
    n = len(filas)
    precision = vp / (vp + fp) if vp + fp else 0.0
    recuerdo = vp / (vp + fn) if vp + fn else 0.0
    return {"ejemplos": n, "exactitud": round((vp + vn) / n, 4) if n else 0.0, "precision": round(precision, 4), "recuerdo": round(recuerdo, 4),
            "f1": round(2 * precision * recuerdo / (precision + recuerdo), 4) if precision + recuerdo else 0.0}


FRASES_TIPOS = ("titular", "acerca")
FRASES_CUANTAS = 25
FRASES_MIN_VECES = 5


def frases_que_restan(filas: List[dict], pesos: Dict[int, float]) -> List[str]:
    """Las expresiones de 2-3 palabras que más bajan la puntuación, sacadas del propio modelo (3.6): sin mantener la lista a mano.

    Se leen las del entreno, se quedan las que salen bastantes veces y casi solo en textos flojos, y se ordenan por la suma de los pesos de
    sus rasgos (palabras, pares y trigramas de letras). Así salen «apasionado por la tecnologia» y no «de la».
    """
    vacias = set(datos.lexico()["palabras_vacias"]) | {"y", "en", "a", "mi", "me", "con", "por", "que", "and", "i", "am", "to"}
    veces: Dict[str, int] = {}
    ceros: Dict[str, int] = {}
    for f in filas:
        vistas = set()
        for trozo in clasificador.SEPARADOR_FRASES.split(clasificador._plano(f["texto"])):    # una frase no cruza un punto ni un «|»
            palabras = clasificador.PALABRA.findall(trozo)
            vistas |= {tuple(palabras[i:i + n]) for n in (2, 3) for i in range(len(palabras) - n + 1)}
        for g in vistas:
            if g[0] in vacias or g[-1] in vacias:
                continue
            clave = " ".join(g)
            veces[clave] = veces.get(clave, 0) + 1
            ceros[clave] = ceros.get(clave, 0) + (f["etiqueta"] == 0)
    # Frase hecha = sale sobre todo en textos de nivel 0 (solo frases hechas); así no entran nombres de ciclos ni de roles.
    candidatas = [g for g, n in veces.items() if n >= FRASES_MIN_VECES and ceros[g] / n >= 0.6 and not any(c.isdigit() for c in g)]
    nota = {g: sum(pesos.get(k, 0.0) * x for k, x in clasificador.rasgos(g).items()) for g in candidatas}
    elegidas: List[str] = []
    for g in sorted(candidatas, key=lambda g: (nota[g], g)):
        if nota[g] >= 0:
            break
        pares = set(zip(g.split(), g.split()[1:]))
        if not any(pares & set(zip(e.split(), e.split()[1:])) for e in elegidas):   # sin solapes: dos frases no comparten un par de palabras
            elegidas.append(g)
        if len(elegidas) == FRASES_CUANTAS:
            break
    return elegidas


def construir(tipo: str) -> Dict[str, Any]:
    filas, sha = cargar(tipo)
    entreno, evaluacion = dividir(f for f in filas if f.get("etiqueta") is not None)
    pesos, sesgo = entrenar(entreno, tipo)
    modelo: Dict[str, Any] = {
        "esquema": ESQUEMA, "tipo": tipo, "version": 1, "estado": "sombra: sin peso en ninguna nota hasta la activacion 3.8", "dataset_sha256": sha,
        "dimension": clasificador.DIMENSION, "epocas": EPOCAS, "semilla": SEMILLA, "umbral": UMBRAL, "sesgo": round(sesgo, 4),
        "pesos": {str(k): round(v, 4) for k, v in sorted(pesos.items()) if round(v, 4) != 0},
    }
    if tipo in FRASES_TIPOS:
        modelo["frases_que_restan"] = frases_que_restan(entreno, pesos)
    modelo["metricas"] = {"entrenamiento": metricas(modelo, entreno), "evaluacion": metricas(modelo, evaluacion)}
    # Textos reales etiquetados a mano: no entran en el sha del dataset ni en el entreno. `oro` ya se ha usado para ajustar el
    # generador; `prueba` es un lote que nadie ha mirado para ajustar nada, y es la cifra que vale para activar.
    for nombre, archivo in (("oro", f"{tipo}.jsonl"), ("prueba", f"{tipo}_prueba.jsonl")):
        ruta = RAIZ / "entrenamiento" / "oro" / archivo
        if ruta.exists():
            reales = [json.loads(ln) for ln in ruta.read_text(encoding="utf-8").splitlines() if ln.strip()]
            reales = [f for f in reales if f.get("etiqueta") is not None]
            if reales:
                modelo["metricas"][nombre] = metricas(modelo, reales)
                if tipo == "vineta":
                    modelo["metricas"][nombre + "_regla_actual"] = metricas(modelo, reales, regla_actual)
    return modelo


def main(argv: List[str]) -> int:
    if not argv or argv[0] not in clasificador.TIPOS:
        print(__doc__)
        return 2
    tipo = argv[0]
    destino = Path(argv[argv.index("--salida") + 1]) if "--salida" in argv else RAIZ / "src" / "filtro_junior" / "datos" / f"modelo_{tipo}.json"
    modelo = construir(tipo)
    frases = modelo.pop("frases_que_restan", None)
    with destino.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(modelo, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
    if frases is not None:
        # Las frases van en su propio archivo, junto al modelo: el JSON del modelo tiene un esquema fijo (pesos, métricas…).
        ruta = destino.parent / "frases_que_restan.json"
        todas = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {"esquema": 1}
        todas[tipo] = frases
        with ruta.open("w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(todas, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    m = modelo["metricas"].get("prueba") or modelo["metricas"]["evaluacion"]
    lote = "prueba (textos reales)" if "prueba" in modelo["metricas"] else "evaluación sintética (falta oro/<tipo>_prueba.jsonl)"
    print(f"{tipo}: {len(modelo['pesos'])} pesos · {lote}: exactitud {m['exactitud']}, F1 {m['f1']} -> {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
