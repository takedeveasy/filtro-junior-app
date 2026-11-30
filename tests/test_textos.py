"""Textos para el usuario: plurales bien escritos y sin «(s)» ni «null» a la vista."""
import io
import re
import sys
import tokenize
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.oferta import analizar
from filtro_junior.nucleo.textos import plural

RAIZ = Path(__file__).resolve().parents[1]
SRC = RAIZ / "src" / "filtro_junior"


class TestPlural(unittest.TestCase):
    def test_singular_y_plural(self):
        self.assertEqual(plural(1, "señal", "señales"), "1 señal")
        self.assertEqual(plural(0, "señal", "señales"), "0 señales")
        self.assertEqual(plural(3, "imagen", "imágenes"), "3 imágenes")

    def test_ningun_texto_usa_parentesis_de_plural(self):
        """Solo dentro de cadenas: `float(s)` es código, «oferta(s)» es un texto a medias."""
        patron = re.compile(r"[a-záéíóúñ]\((?:s|es)\)", re.I)
        encontrados = []
        for ruta in SRC.rglob("*.py"):
            for tok in tokenize.generate_tokens(io.StringIO(ruta.read_text(encoding="utf-8")).readline):
                if tok.type == tokenize.STRING and patron.search(tok.string) and "en vez de" not in tok.string:
                    encontrados.append(f"{ruta.relative_to(SRC)}:{tok.start[0]}")
        cadena = re.compile(r'"(?:[^"\
]|\.)*"')
        for ruta in list(SRC.rglob("*.js")) + list(SRC.rglob("*.json")):
            for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
                if any(patron.search(c) for c in cadena.findall(linea)):
                    encontrados.append(f"{ruta.relative_to(SRC)}:{n}")
        self.assertEqual(encontrados, [])

    def test_resumen_de_oferta_con_un_deseable(self):
        texto = (RAIZ / "tests" / "corpus" / "ofertas" / "06-junior-con-experiencia.txt").read_text(encoding="utf-8")
        resumen = analizar(texto, objetivo="06.txt").resumen
        self.assertIn("1 deseable o sin clasificar", resumen)
        self.assertIn("2 señales", resumen)


class TestPanelSinNull(unittest.TestCase):
    def test_las_listas_de_coherencia_no_pasan_nulos_a_append(self):
        js = (SRC / "panel" / "panel.js").read_text(encoding="utf-8")
        bloque = js[js.index("function resumenCoherencia"):]
        bloque = bloque[:bloque.index("return caja;")]
        self.assertIn(".filter(Boolean)", bloque)


if __name__ == "__main__":
    unittest.main()
