"""G-10 (G28): comparar un CV o un LinkedIn con su informe anterior no depende del nombre del archivo."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo.puntuacion import comparar


def informe(modulo, objetivo, repo=None):
    return SimpleNamespace(modulo=modulo, objetivo=objetivo, hallazgos=[], extra={"repo": repo} if repo else {})


def anterior(modulo, objetivo):
    return {"modulo": modulo, "objetivo": objetivo, "nota": 80, "fecha": "2026-11-01", "hallazgos": [], "extra": {}}


class TestCompararMismaPersona(unittest.TestCase):
    def test_un_cv_con_otro_nombre_de_archivo_es_el_mismo_cv(self):
        self.assertTrue(comparar(informe("cv", "cv-v2.pdf"), anterior("cv", "cv.pdf")).mismo_objetivo)

    def test_un_linkedin_con_otra_carpeta_es_el_mismo_linkedin(self):
        self.assertTrue(comparar(informe("linkedin", "export-nov"), anterior("linkedin", "export-oct")).mismo_objetivo)

    def test_dos_ofertas_o_dos_repos_distintos_siguen_siendo_otro_objetivo(self):
        self.assertFalse(comparar(informe("oferta", "Dev Java"), anterior("oferta", "Dev PHP")).mismo_objetivo)
        self.assertFalse(comparar(informe("repo", "/a"), anterior("repo", "/b")).mismo_objetivo)


if __name__ == "__main__":
    unittest.main()
