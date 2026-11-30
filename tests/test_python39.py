"""Compatibilidad con Python 3.9: lo que el venv de desarrollo (3.12) acepta pero 3.9 no, y que la suite no ve si se pasa con 3.12."""
import ast
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from filtro_junior.modulos.linkedin.lectura import leer_csv

RAIZ = Path(__file__).resolve().parents[1]
CARPETAS = ("src", "scripts", "entrenamiento")
# Método → argumentos con nombre que no existen en 3.9 (None: el método entero no existe).
NO_EXISTEN_EN_39 = {
    "write_text": {"newline"},
    "removeprefix": None,
    "removesuffix": None,
    "bit_count": None,
}


def _llamadas_prohibidas(arbol):
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, ast.Call):
            continue
        if isinstance(nodo.func, ast.Attribute) and nodo.func.attr in NO_EXISTEN_EN_39:
            args = NO_EXISTEN_EN_39[nodo.func.attr]
            if args is None or any(k.arg in args for k in nodo.keywords):
                yield nodo.lineno, nodo.func.attr
        if isinstance(nodo.func, ast.Name) and nodo.func.id == "zip" and any(k.arg == "strict" for k in nodo.keywords):
            yield nodo.lineno, "zip(strict=)"


class TestSinApisDe310(unittest.TestCase):
    def test_el_codigo_no_usa_apis_que_no_existen_en_python_39(self):
        hallados = []
        for carpeta in CARPETAS:
            for ruta in sorted((RAIZ / carpeta).rglob("*.py")):
                arbol = ast.parse(ruta.read_text(encoding="utf-8"), str(ruta))
                hallados += [f"{ruta.relative_to(RAIZ)}:{linea} {que}" for linea, que in _llamadas_prohibidas(arbol)]
        self.assertEqual([], hallados)

    def test_el_codigo_no_usa_match(self):
        match = getattr(ast, "Match", None)
        if match is None:  # Python 3.9: si hubiera un match, ast.parse ya habría fallado en el test anterior.
            return
        hallados = [str(ruta.relative_to(RAIZ)) for carpeta in CARPETAS for ruta in sorted((RAIZ / carpeta).rglob("*.py"))
                    if any(isinstance(n, match) for n in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))))]
        self.assertEqual([], hallados)


class TestCsvConBytesNulos(unittest.TestCase):
    def test_un_csv_del_export_con_un_byte_nulo_se_lee(self):
        filas = leer_csv(b"First Name,Last Name,Headline\nAna\x00,P\xc3\xa9rez,Junior\n", "Profile.csv")
        self.assertEqual([{"first name": "Ana", "last name": "Pérez", "headline": "Junior"}], filas)


if __name__ == "__main__":
    unittest.main()
