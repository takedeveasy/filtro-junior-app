"""Ayudas comunes de los tests del módulo repo."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from filtro_junior.modulos.repo import auditar  # noqa: E402
from filtro_junior.modulos.repo.repo import cargar  # noqa: E402


def hallazgo(informe, id_corto):
    """El hallazgo `repo.<id_corto>` de un informe."""
    return next(h for h in informe.hallazgos if h.id == "repo." + id_corto)


def resultado(ruta, id_corto, **atributos):
    """(hallazgo, informe) de auditar la ruta; los atributos se ponen en el Repo antes (tipo=…, online=…)."""
    repo = cargar(str(ruta))
    for clave, valor in atributos.items():
        setattr(repo, clave, valor)
    informe = auditar(repo)
    return hallazgo(informe, id_corto), informe
