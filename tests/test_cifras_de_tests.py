"""Conteo de tests con tablas literales y cifra de tests del CV frente a la real."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import w

from filtro_junior.modulos import coherencia
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.repo.calidad import casos_en, hay_tabla_sin_contar
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

EACH = """test.each([
  [1, 1, 2],
  [2, 2, 4],
  [3, 3, 6],
])('suma %i + %i', (a, b, esperado) => {});
it('otro', () => {});
"""
PARAMETRIZE = """@pytest.mark.parametrize("a,b", [(1, 2), (2, 3), (3, 4), (4, 5)])
def test_suma(a, b):
    pass
"""
CSV = """@ParameterizedTest
@CsvSource({"a,1", "b,2", "c,3"})
void prueba(String x, int y) {}
"""


class TestConteo(unittest.TestCase):
    def test_cada_fila_de_una_tabla_cuenta_como_un_caso(self):
        self.assertEqual(casos_en(EACH), 4)
        self.assertEqual(casos_en(PARAMETRIZE), 4)
        self.assertEqual(casos_en(CSV), 3)

    def test_phpunit_con_data_provider_y_nunit_con_test_case(self):
        php = ("class P {\n  public function casos() { return [[1, 2], [2, 3], [3, 4]]; }\n"
               "  /** @dataProvider casos */\n  public function test_iva($a, $b) {}\n  public function test_otro() {}\n}\n")
        self.assertEqual(casos_en(php), 4)
        self.assertEqual(casos_en("[TestCase(1)] [TestCase(2)] [TestCase(3)]\nvoid T(int x) {}"), 3)

    def test_sin_tabla_literal_cuenta_el_test_una_vez(self):
        self.assertEqual(casos_en("@pytest.mark.parametrize('x', casos)\ndef test_a(x):\n    pass\n"), 1)
        self.assertEqual(casos_en("it('a', () => {});\nit('b', () => {});\n"), 2)


class TestTablasSinContar(unittest.TestCase):
    def test_se_avisa_cuando_la_tabla_no_es_literal(self):
        self.assertTrue(hay_tabla_sin_contar("test.each(casos)('x', () => {});"))
        self.assertFalse(hay_tabla_sin_contar(EACH))


class TestCifraDelCV(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def perfil(self, casos):
        carpeta = self.tmp / "app"
        w(carpeta, "package.json", '{"scripts": {"test": "jest"}}')
        w(carpeta, "tests/a.test.js", "".join(f"it('caso {i}', () => {{}});\n" for i in range(casos)))
        repo = cargar(str(carpeta))
        return perfil_de(repo, modulo_repo.auditar(repo), str(carpeta))

    def informe(self, cv, perfil):
        return coherencia.analizar(Documento(texto=cv, paginas=1, formato="txt"), "cv.txt", [perfil])

    def test_cv_con_40_tests_y_repo_con_2(self):
        perfil = self.perfil(2)
        self.assertTrue(perfil.tests)
        informe = self.informe("Ana\nProyecto\nTienda · 40 tests y CI\n", perfil)
        ids = [h.id for h in informe.hallazgos if h.fraccion == 0]
        self.assertIn("coherencia.dices-cifra-tests", ids)
        self.assertIn("40 tests", [h for h in informe.hallazgos if h.id == "coherencia.dices-cifra-tests"][0].titulo.replace("Tu CV dice ", "")[:8])

    def test_cifra_creible_no_da_hallazgo(self):
        perfil = self.perfil(12)
        informe = self.informe("Ana\nProyecto\nTienda · 20 tests\n", perfil)
        self.assertNotIn("coherencia.dices-cifra-tests", [h.id for h in informe.hallazgos])


if __name__ == "__main__":
    unittest.main()
