"""E4c (D8): `filtro repo` avisa, sin puntuar, de imágenes sin alt, páginas sin etiquetas semánticas y de sumar .value."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import w

from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.repo import paginas
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

MALA = "<html><body><div><div><div><img src='a.png'><img src='b.png' alt='b'></div></div></div></body></html>\n"
BUENA = "<html><body><header><nav></nav></header><main><img src='a.png' alt='Logo'></main></body></html>\n"


class TestPaginas(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def repo(self, **archivos):
        ruta = self.tmp / "web"
        w(ruta, "README.md", "# web\n")
        for nombre, texto in archivos.items():
            w(ruta, nombre.replace("__", "."), texto)
        return cargar(str(ruta))

    def test_imagen_sin_alt_y_sin_semantica(self):
        r = paginas.revisar(self.repo(index__html=MALA))
        self.assertEqual(["index.html (1)"], r["alt"])
        self.assertEqual(["index.html"], r["semantica"])

    def test_una_pagina_bien_hecha_no_avisa(self):
        self.assertEqual({}, paginas.revisar(self.repo(index__html=BUENA)))

    def test_sumar_value_avisa_pero_no_si_se_convierte(self):
        mal = paginas.revisar(self.repo(app__js="const t = a.value + b.value;\n"))
        self.assertEqual(["app.js"], mal["suma_de_value"])
        for ok in ("const t = Number(a.value) + Number(b.value);\n", "const t = parseFloat(a.value) + parseFloat(b.value);\n"):
            with self.subTest(ok):
                self.assertEqual({}, paginas.revisar(self.repo(app__js=ok)))

    def test_g8_sumar_value_con_acumulador_o_con_variables_tambien_avisa(self):
        for mal in ("let total = 0;\nfor (let i = 0; i < c.length; i++) { total = total + c[i].value; }\n",
                    "let total = '';\ncampos.forEach(c => { total += c.value; });\n",
                    "const a = document.getElementById('a').value;\nconst b = document.getElementById('b').value;\nconst t = a + b;\n"):
            with self.subTest(mal):
                self.assertEqual(["app.js"], paginas.revisar(self.repo(app__js=mal))["suma_de_value"])
        for ok in ("let total = 0;\ncampos.forEach(c => { total += Number(c.value); });\n",
                   "const a = Number(x.value);\nconst b = Number(y.value);\nconst t = a + b;\n",
                   "const nombre = x.value;\nconst saludo = 'Hola ' + nombre;\n"):
            with self.subTest(ok):
                self.assertEqual({}, paginas.revisar(self.repo(app__js=ok)))

    def test_aparece_en_el_informe_sin_cambiar_la_nota(self):
        sin = modulo_repo.auditar(self.repo(index__html=BUENA))
        shutil.rmtree(self.tmp / "web")
        con = modulo_repo.auditar(self.repo(index__html=MALA))
        self.assertTrue([a for a in con.avisos if "alt" in a])
        self.assertEqual(["alt", "semantica"], sorted(con.extra["paginas_web"]))
        self.assertEqual(sin.nota, con.nota)


if __name__ == "__main__":
    unittest.main()
