"""Módulo repo: audita un repositorio como lo haría un tech lead y devuelve un `Informe`."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

from ... import __version__
from ...nucleo import datos, puntuacion
from ...nucleo.hallazgos import construir
from ...nucleo.modelo import Hallazgo, Informe, Resultado
from . import calidad, ci, documentacion, estatico, historial, primera_impresion, seguridad  # noqa: F401  (registran sus comprobaciones)
from .clase import consejo, titulo_de_clase
from .comprobacion import COMPROBACIONES
from .paginas import avisos as avisos_paginas
from .paginas import revisar as revisar_paginas
from .principiante import evaluar as evaluar_principiante
from .repo import Repo
from .sobrantes import archivos_que_sobran
from .sobrantes import aviso as aviso_sobrantes

MODULO = "repo"


def _tecnologias(repo: Repo) -> List[str]:
    """Las tecnologías que demuestra el repo (las usan los mensajes de candidatura)."""
    from ..coherencia.perfil import _tecnologias as de_repo  # aquí y no arriba: coherencia importa este paquete
    return de_repo(repo)


def tipos() -> List[str]:
    """Tipos de repositorio admitidos (`--tipo`)."""
    return sorted(datos.tipos_repo())


def _avisos_de_revision(revision: List[Dict[str, Any]]) -> List[str]:
    """Lo grave que ya ha visto la revisión del código (SQL hecho juntando texto…): sin peso, pero a la vista y con su ruta."""
    plantilla = datos.inteligencia()["informe_codigo"]["aviso_revision"]
    return [plantilla.format(titulo=r["titulo"], donde=r["donde"], como=r["como"]) for r in revision if r.get("gravedad") == "alta"][:3]


def _avisos(repo: Repo, hallazgos: List[Hallazgo]) -> List[str]:
    """Sugerencias de uso que dependen de lo encontrado."""
    por_id = {h.id: h for h in hallazgos}
    avisos = []
    ci_externo = "repo.ci-tests" in por_id and not por_id["repo.ci-tests"].aplica and "plantillas externas" in por_id["repo.ci-tests"].detalle
    if repo.tipo == "portfolio" and ci_externo and por_id["repo.licencia"].estado == "falla":
        avisos.append("Parece un repositorio de empresa (CI con plantillas corporativas y sin licencia). "
                      "Prueba con --tipo empresa para no penalizar demo, capturas ni licencia.")
    if repo.subcarpeta_de_git:
        avisos.append(f"Estás analizando la subcarpeta «{repo.subcarpeta_de_git.rstrip('/')}» de un repositorio mayor: la licencia, el CI y, si la carpeta no tiene el suyo, el README se toman de la raíz del repositorio. "
                      "El historial y los archivos son solo los de la carpeta.")
    return avisos


def auditar(repo: Repo, objetivo: str = "") -> Informe:
    """Ejecuta todas las comprobaciones y construye el informe."""
    tipos_repo = datos.tipos_repo()
    omitidas = tipos_repo.get(repo.tipo, tipos_repo["portfolio"])["no_cuentan"]
    hallazgos: List[Hallazgo] = []
    for id, funcion in COMPROBACIONES.items():
        if id in omitidas:
            res = Resultado(None, f"Con el tipo «{repo.tipo}» no se evalúa {omitidas[id]}.")
        else:
            try:
                res = funcion(repo)
            except Exception as exc:  # una comprobación rota no debe tumbar la auditoría
                res = Resultado(None, f"No se pudo comprobar ({exc.__class__.__name__}).")
            if res.fraccion is not None and res.fraccion < 1 and res.como is None:
                propio = consejo(repo, id)   # el genérico supone una web con Node
                if propio:
                    res.como, res.ejemplo = propio["como"], propio.get("ejemplo") or res.ejemplo
        h = construir(id, MODULO, res)
        h.titulo = titulo_de_clase(repo, id) or h.titulo      # un juego no «despliega una demo»: tiene una build
        hallazgos.append(h)

    nota, nota_sin_tope, categorias = puntuacion.puntuar(hallazgos, datos.categorias(MODULO))
    letra, etiqueta, resumen = puntuacion.tramo(nota)
    from ..entrevista import codigo  # aquí y no arriba: entrevista importa este paquete
    try:
        revision = codigo.revision(repo)
    except Exception:  # la revisión del código es un extra: si falla, el informe sale igual
        revision = []
    sobran = archivos_que_sobran(repo)      # informativo: solo un aviso, sin peso
    paginas = revisar_paginas(repo)         # igual: alt, etiquetas semánticas y sumar .value
    extra = {"repo": repo.nombre, "stacks": list(repo.stacks), "tipo": repo.tipo, "clase": repo.clase, "ecosistema": repo.ecosistema, "tecnologias": _tecnologias(repo), "archivos": len(repo.archivos),
             "commits": len(repo.commits), "es_git": repo.es_git, "revision_codigo": revision,
             "archivos_que_sobran": sobran, "paginas_web": paginas, "principiante": evaluar_principiante(repo)}
    if datos.inteligencia()["sombra"]["codigo"]:       # en sombra: se calcula y se enseña, pero no cuenta para la nota
        del_codigo = estatico.analisis(repo)
        if del_codigo is not None:       # un extra: si falla, el informe sale igual
            extra["codigo"] = del_codigo
    return Informe(
        modulo=MODULO, objetivo=objetivo or str(repo.raiz), nota=nota, nota_sin_tope=nota_sin_tope, letra=letra,
        etiqueta=etiqueta, resumen=resumen, categorias=categorias, hallazgos=hallazgos, avisos=_avisos(repo, hallazgos) + ([aviso_sobrantes(sobran)] if sobran else []) + avisos_paginas(paginas) + _avisos_de_revision(revision),
        extra=extra, version=__version__, fecha=datetime.now().isoformat(timespec="seconds"),
    )
