"""Módulo github: revisa tu perfil de GitHub como lo ve un tech lead y audita los repos que enseñas.

Lee el perfil y el README de perfil con la API pública de GitHub, elige los repos que enseñas (los fijados si hay
GITHUB_TOKEN; si no, los propios más recientes y con más estrellas), los clona en una carpeta temporal y le pasa a cada
uno la auditoría de `filtro repo`. Cada repo auditado es un `Informe` del módulo repo dentro de `extra["repos"]`.
"""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from ... import __version__, red
from ...nucleo import puntuacion
from ...nucleo.hallazgos import construir
from ...nucleo.modelo import Categoria, Hallazgo, Informe, Resultado
from .. import repo as modulo_repo
from ..repo.repo import AVISO_SIN_HISTORIAL, borrar_temporal, cargar
from ..repo.repo import obtener as obtener_repo
from .perfil import REGLAS, Contexto

MODULO = "github"
PESO_PROYECTOS = 0.75   # lo que más pesa son los proyectos: el perfil es el escaparate
PESO_PERFIL = 0.25
MAX_REPOS = 6

CONSULTA_FIJADOS = """query($login: String!) { user(login: $login) { pinnedItems(first: 6, types: REPOSITORY) { nodes {
  ... on Repository { name url isFork isPrivate description stargazerCount pushedAt } } } } }"""

Obtener = Callable[..., object]


def limpiar_usuario(usuario: str) -> str:
    """Admite «ana», «@ana», «https://github.com/ana/»…"""
    return usuario.strip().lstrip("@").rstrip("/").split("/")[-1]


def _elegir_repos(usuario: str, token: Optional[str], obtener: Obtener, n: int) -> Tuple[List[Dict[str, Any]], bool]:
    """Repos a auditar y si son los fijados."""
    if token:
        respuesta = obtener("/graphql", token, {"query": CONSULTA_FIJADOS, "variables": {"login": usuario}})
        nodos = (((respuesta or {}).get("data") or {}).get("user") or {}).get("pinnedItems", {}).get("nodes", []) if isinstance(respuesta, dict) else []
        fijados = [x for x in nodos if x and not x.get("isPrivate")]
        if fijados:
            return [dict(name=x["name"], url=x["url"], description=x.get("description") or "", fork=x.get("isFork")) for x in fijados][:n], True
    repos = obtener(f"/users/{usuario}/repos?per_page=100&type=owner&sort=pushed", token) or []
    propios = [x for x in repos if not x.get("fork") and not x.get("archived") and not x.get("private") and x.get("name") != usuario]
    propios.sort(key=lambda x: (x.get("stargazers_count", 0), x.get("pushed_at") or ""), reverse=True)
    return [dict(name=x["name"], url=x["html_url"], description=x.get("description") or "", fork=False) for x in propios[:n]], False


def _auditar_repo(p: Dict[str, Any], clonador: Callable[[str], Path]) -> Dict[str, Any]:
    entrada: Dict[str, Any] = {"nombre": p["name"], "url": p["url"], "descripcion": p["description"], "informe": None, "error": ""}
    tmp = None
    try:
        ruta = clonador(p["url"] + ".git" if p["url"].startswith("https://github.com/") else p["url"])
        tmp = ruta.parent
        repo = cargar(str(ruta))
        repo.nombre = p["name"]
        entrada["informe"] = modulo_repo.auditar(repo, p["url"])
    except Exception as exc:  # un repo que no se puede clonar no tumba el resto
        entrada["error"] = str(exc) or exc.__class__.__name__
    finally:
        if tmp:
            borrar_temporal(tmp)
    return entrada


def auditar(usuario: str, token: Optional[str] = None, n: int = 4, obtener: Optional[Obtener] = None,
            clonador: Optional[Callable[[str], Path]] = None, progreso: Callable[[str], None] = lambda s: None) -> Informe:
    """Audita el perfil de `usuario` y los `n` repos que enseña. Lanza `red.ErrorGitHub` si no se puede leer GitHub.

    `obtener` y `clonador` sustituyen a la API de GitHub y a `git clone` (para probar sin red).
    """
    obtener = obtener or red.github
    sin_git = clonador is None and shutil.which("git") is None
    clonador = clonador or (lambda url: obtener_repo(url, token))
    usuario = limpiar_usuario(usuario)
    info = obtener(f"/users/{usuario}", token)
    if not info:
        raise red.ErrorGitHub(f"No existe el usuario «{usuario}» en GitHub.")
    readme = obtener(f"/repos/{usuario}/{usuario}/readme", token, None, True) or ""
    elegidos, fijados = _elegir_repos(usuario, token, obtener, max(1, min(MAX_REPOS, n)))
    ctx = Contexto(usuario, info, readme if isinstance(readme, str) else "", elegidos, fijados, token)

    hallazgos: List[Hallazgo] = []
    for id, funcion in REGLAS.items():
        try:
            res = funcion(ctx)
        except Exception as exc:  # una comprobación rota no debe tumbar la revisión
            res = Resultado(None, f"No se pudo comprobar ({exc.__class__.__name__}).")
        hallazgos.append(construir(id, MODULO, res))

    repos = []
    for p in elegidos:
        progreso(f"Auditando {p['name']}…")
        repos.append(_auditar_repo(p, clonador))

    aplicables = [h for h in hallazgos if h.aplica]
    total = sum(h.peso for h in aplicables) or 1
    nota_perfil = round(100 * sum(h.peso * h.fraccion for h in aplicables) / total)
    notas = [r["informe"].nota for r in repos if r["informe"]]
    nota_repos = round(sum(notas) / len(notas)) if notas else 0
    fijo = PESO_PROYECTOS * nota_repos if notas else 0.0
    nota = round(fijo + PESO_PERFIL * nota_perfil)
    letra, etiqueta, resumen = puntuacion.tramo(nota)
    categorias = [Categoria("proyectos", f"Proyectos ({round(PESO_PROYECTOS * 100)} %)", nota_repos, 100),
                  Categoria("perfil", f"Perfil ({round(PESO_PERFIL * 100)} %)", nota_perfil, 100)]
    nombre = info.get("name") or usuario
    avisos = [AVISO_SIN_HISTORIAL] if sin_git and repos else []
    return Informe(
        modulo=MODULO, objetivo=usuario, nota=nota, nota_sin_tope=nota, letra=letra, etiqueta=etiqueta, resumen=resumen,
        categorias=categorias, hallazgos=hallazgos, avisos=avisos,
        extra={"usuario": usuario, "nombre": nombre, "titulo": f"{nombre} (@{usuario})", "fijados": fijados,
               "nota_perfil": nota_perfil, "nota_repos": nota_repos, "repos": repos,
               # La nota del perfil entera es esto: el peso de los proyectos ya sumado más el peso del perfil.
               "mezcla": {"fijo": round(fijo, 2), "peso": PESO_PERFIL}},
        version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )

