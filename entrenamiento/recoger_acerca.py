"""Recoge «Acerca de» reales (primer párrafo del README de perfil de GitHub) para un lote de etiquetado (docs/PLAN-ACERCA.md, R).

Uso: GH_TOKEN=$(gh auth token) python entrenamiento/recoger_acerca.py <raíz> <nombre> <cuántos> [--semilla N]
Escribe en entrenamiento/oro/ (no versionado): <nombre>.jsonl (campo "raw" vacío), ETIQUETAR_<nombre>.md (la hoja) y FUENTES_<nombre>.md (los perfiles).

- Las búsquedas son de rol o de etapa («junior developer», «estudiante DAW»…), **nunca de tecnologías**: filtrar por lo que mide la regla sesgaría el lote.
- Mitad español, mitad inglés; perfiles con al menos 3 repos (actividad). Selección aleatoria con semilla.
- Se excluyen los textos que ya están en cualquier otro oro/acerca*.jsonl. Solo biblioteca estándar.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BUSQUEDAS = {
    "es": ['"desarrollador junior"', '"desarrolladora junior"', '"estudiante de DAW"', '"estudiante de DAM"', '"desarrollador web"',
           '"estudiante de ingeniería informática"', '"bootcamp" desarrollador'],
    "en": ['"junior developer"', '"junior software engineer"', '"aspiring developer"', '"computer science student"',
           '"self-taught developer"', '"web developer" student', '"bootcamp graduate"'],
}
LOCALIZACION = {"es": ["Spain", "España", "Mexico", "Argentina", "Colombia", "Chile", "Peru"], "en": [""]}
TOKEN = os.environ.get("GH_TOKEN", "")


def pedir(url: str) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "filtro-junior-oro",
                                               **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):                    # límite de la búsqueda: 30 por minuto
                time.sleep(30)
                continue
            if e.code == 404:
                return {}
            raise
    return {}


def primer_parrafo(md: str) -> str:
    """Primer bloque de prosa: sin HTML, imágenes, insignias, títulos, tablas, listas de iconos ni código."""
    md = re.sub(r"```.*?```", "", md, flags=re.S)
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    md = re.sub(r"<(?:img|a|br|p|div|h\d|picture|source|span|center|b|i|strong|em|sub|sup)[^>]*>|</[^>]+>", "\n", md, flags=re.I)
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)                 # imágenes
    md = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", md)              # enlaces → su texto
    for bloque in re.split(r"\n\s*\n", md):
        lineas = [ln.strip() for ln in bloque.splitlines()
                  if ln.strip() and not re.match(r"^(?:#|\||>|-{3,}|={3,}|\[|<)", ln.strip())]
        texto = html.unescape(" ".join(lineas)).strip(" -*")
        palabras = re.findall(r"[^\W\d_]{2,}", texto)
        if len(texto) >= 60 and len(palabras) >= 8:
            texto = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "[CORREO]", texto)
            return re.sub(r"\+?\d[\d\s().-]{8,}\d", "[TELÉFONO]", texto)[:700]
    return ""


def candidatos(idioma: str, rnd: random.Random) -> list:
    logins = set()
    for q in BUSQUEDAS[idioma]:
        for loc in LOCALIZACION[idioma]:
            consulta = f"{q} in:bio type:user repos:>=3" + (f' location:"{loc}"' if loc else "")
            datos = pedir("https://api.github.com/search/users?" + urllib.parse.urlencode({"q": consulta, "per_page": 100}))
            logins |= {u["login"] for u in datos.get("items", [])}
    lista = sorted(logins)
    rnd.shuffle(lista)
    return lista


def main() -> None:
    raiz, nombre, cuantos = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
    semilla = int(sys.argv[sys.argv.index("--semilla") + 1]) if "--semilla" in sys.argv else 20261107
    oro = raiz / "entrenamiento" / "oro"
    vistos = set()
    for ruta in oro.glob("acerca*.jsonl"):
        vistos |= {json.loads(ln)["texto"].strip().lower() for ln in ruta.read_text(encoding="utf-8").splitlines() if ln.strip()}
    rnd = random.Random(semilla)
    filas, fuentes = [], []
    for idioma in ("es", "en"):
        meta, hechos = cuantos // 2 + (cuantos % 2 if idioma == "es" else 0), 0
        for login in candidatos(idioma, rnd):
            if hechos >= meta:
                break
            readme = pedir(f"https://api.github.com/repos/{login}/{login}/readme")
            if not readme.get("content"):
                continue
            texto = primer_parrafo(base64.b64decode(readme["content"]).decode("utf-8", "replace"))
            if not texto or texto.lower() in vistos:
                continue
            vistos.add(texto.lower())
            id_ = f"{nombre}-" + hashlib.sha1(texto.encode("utf-8")).hexdigest()[:10]
            filas.append({"id": id_, "texto": texto, "raw": "", "idioma": idioma, "origen": "github-perfil"})
            fuentes.append(f"- {id_}: https://github.com/{login}")
            hechos += 1
    rnd.shuffle(filas)
    (oro / f"{nombre}.jsonl").write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in filas), encoding="utf-8")
    (oro / f"FUENTES_{nombre}.md").write_text(f"# Fuentes de {nombre} (semilla {semilla})\n\n" + "\n".join(sorted(fuentes)) + "\n", encoding="utf-8")
    hoja = ["# Etiquetado ciego (0-3) · «Acerca de»\n",
            "Escribe 0, 1, 2 o 3 tras «Etiqueta:» (`2?` = duda, `quitar` = no es un «Acerca de»: anuncio, comunidad, plantilla, texto truncado o de una app). "
            "Rúbrica: entrenamiento/RUBRICA.md, sección «acerca» y sus aclaraciones. La seniority no es motivo para quitar. En la duda, la más baja.\n"]
    hoja += [f"### {i} · {f['id']}\n\n{f['texto']}\n\nEtiqueta:\n" for i, f in enumerate(filas, 1)]
    (oro / f"ETIQUETAR_{nombre}.md").write_text("\n".join(hoja), encoding="utf-8")
    print(f"{len(filas)} textos ({sum(f['idioma'] == 'es' for f in filas)} es) en {oro / (nombre + '.jsonl')}")


if __name__ == "__main__":
    main()
