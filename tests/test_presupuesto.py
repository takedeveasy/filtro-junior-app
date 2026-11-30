"""Presupuesto de tiempo y tamaño: ningún analizador nuevo puede volver lento el ordenador del comprador."""
import json
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

RAIZ = Path(__file__).resolve().parents[1]
HUELLA = RAIZ / "tests" / "huella"
DATOS = RAIZ / "src" / "filtro_junior" / "datos"


class TestPresupuesto(unittest.TestCase):
    def test_auditar_el_corpus_no_tarda_mas_de_3_veces_lo_de_antes(self):
        base = json.loads((HUELLA / "tiempos.json").read_text(encoding="utf-8"))["auditar_corpus_s"]
        tmp = Path(tempfile.mkdtemp())
        try:
            for carpeta in sorted((RAIZ / "tests" / "corpus_agentes").iterdir()):
                shutil.copytree(carpeta, tmp / carpeta.name)
            inicio = time.perf_counter()
            for carpeta in sorted(tmp.iterdir()):
                modulo_repo.auditar(cargar(str(carpeta)))
            tardado = time.perf_counter() - inicio
        finally:
            borrar_temporal(Path(tmp))
        self.assertLess(tardado, 3 * base, f"{tardado:.2f} s frente a {base} s de partida")

    def test_ningun_modelo_pesa_mas_de_600_kb(self):
        for modelo in DATOS.glob("modelo_*.json"):
            with self.subTest(modelo.name):
                self.assertLess(modelo.stat().st_size, 600 * 1024)

    def test_analizar_un_cv_tarda_menos_de_un_segundo(self):
        for plantilla in sorted((RAIZ / "plantillas").glob("*.docx")):
            with self.subTest(plantilla.name):
                inicio = time.perf_counter()
                modulo_cv.analizar(modulo_cv.leer(plantilla), plantilla.name)
                self.assertLess(time.perf_counter() - inicio, 1.0)


if __name__ == "__main__":
    unittest.main()
