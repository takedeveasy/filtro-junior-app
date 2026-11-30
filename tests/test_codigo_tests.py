"""Tests que no prueban nada (modulos/codigo/tests.py), con un repo escrito para la prueba que tiene de los tres casos."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_entrevista import w

from filtro_junior.modulos.codigo import tests as tests_vacios
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

JAVA = """package es.x;

import org.junit.jupiter.api.Test;

class ReservaTest {
    @Test
    void creaLaReservaConDosPersonas() {
        Reserva r = servicio.crear(2);
        assertEquals(2, r.personas());
    }

    @Test
    void test1() {
        servicio.crear(2);
    }

    @Test
    void lanzaSiNoHaySitio() {
        // assertThrows aquí dentro de un comentario no cuenta
        servicio.crear(99);
    }
}
"""
PY = """import unittest


class TestPrecio(unittest.TestCase):
    def test_iva_del_21(self):
        self.assertEqual(121, iva(100))

    def test_it(self):
        iva(100)


def test_descuento():
    assert descuento(100) == 90


def test_a():
    descuento(1)
"""
JS = """describe('carrito', () => {
  it('suma los productos del carrito', () => {
    expect(total([1, 2])).toBe(3);
  });
  it('works', () => {
    total([1]);
  });
  test('no hay aserción', async () => {
    await total([]);
  });
});
"""
PRODUCCION = "class Reserva {\n" + "  int x;\n" * 30 + "}\n"


PAGINA = """class LoginPage {
    void comprobarQueEntra() {
        assertTrue(driver.findElement(By.id("panel")).isDisplayed());
    }
}
"""
TEST_CON_PAGINA = """class LoginTest {
    @Test
    void entraConUnUsuarioValido() {
        loginPage.comprobarQueEntra();
    }

    @Test
    void esperaSinComprobar() {
        Thread.sleep(2000);
        loginPage.abrir();
    }
}
"""


class TestG8(unittest.TestCase):
    def test_la_asercion_en_un_metodo_auxiliar_cuenta_y_el_sleep_se_detecta(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(tmp))
        w(tmp, "src/test/java/es/x/LoginPage.java", PAGINA)
        w(tmp, "src/test/java/es/x/LoginTest.java", TEST_CON_PAGINA)
        r = tests_vacios.analizar(cargar(str(tmp)))
        self.assertEqual(["esperaSinComprobar"], [h.valores["test"] for h in r["sin_asercion"]])      # el primero comprueba por el Page Object
        self.assertEqual(["esperaSinComprobar"], [h.valores["test"] for h in r["con_espera"]])


class TestTestsVacios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        w(cls.tmp, "src/main/java/es/x/Reserva.java", PRODUCCION)
        w(cls.tmp, "src/test/java/es/x/ReservaTest.java", JAVA)
        w(cls.tmp, "tests/test_precio.py", PY)
        w(cls.tmp, "src/carrito.test.js", JS)
        cls.resultado = tests_vacios.analizar(cargar(str(cls.tmp)))

    @classmethod
    def tearDownClass(cls):
        borrar_temporal(Path(cls.tmp))

    def donde(self, hechos, nombre):
        return [h.valores["test"] for h in hechos if nombre in h.archivo]

    def test_cuenta_los_casos(self):
        self.assertEqual(3 + 4 + 3, self.resultado["casos"])

    def test_tests_sin_asercion_en_cada_lenguaje(self):
        sin = self.resultado["sin_asercion"]
        self.assertEqual({"test1", "lanzaSiNoHaySitio"}, set(self.donde(sin, "ReservaTest")))
        self.assertEqual({"test_it", "test_a"}, set(self.donde(sin, "test_precio")))
        self.assertEqual({"works", "no hay aserción"}, set(self.donde(sin, "carrito.test")))

    def test_los_que_si_comprueban_no_salen(self):
        todos = [h.valores["test"] for h in self.resultado["sin_asercion"]]
        for bueno in ("creaLaReservaConDosPersonas", "test_iva_del_21", "test_descuento", "suma los productos del carrito"):
            self.assertNotIn(bueno, todos)

    def test_nombres_que_no_dicen_nada(self):
        vacios = {h.valores["test"] for h in self.resultado["nombres_vacios"]}
        self.assertEqual({"test1", "test_it", "test_a", "works"}, vacios)

    def test_cada_hecho_tiene_archivo_y_linea(self):
        for h in self.resultado["sin_asercion"] + self.resultado["nombres_vacios"]:
            self.assertGreater(h.linea, 0)
            self.assertTrue(h.archivo)
        linea = {h.valores["test"]: h.linea for h in self.resultado["sin_asercion"]}["test1"]
        self.assertEqual(13, linea)

    def test_proporcion_de_test_y_produccion(self):
        self.assertGreater(self.resultado["lineas_test"], 0)
        self.assertEqual(round(self.resultado["lineas_test"] / self.resultado["lineas_produccion"], 2), self.resultado["proporcion"])

    def test_repo_sin_tests(self):
        vacio = Path(tempfile.mkdtemp())
        try:
            w(vacio, "src/a.py", "x = 1\n")
            r = tests_vacios.analizar(cargar(str(vacio)))
            self.assertEqual((0, [], 0.0), (r["casos"], r["sin_asercion"], r["proporcion"]))
        finally:
            borrar_temporal(Path(vacio))


class TestCasosJS(unittest.TestCase):
    def test_un_test_comentado_no_cuenta(self):
        js = "// it('crea la reserva', () => { expect(x).toBe(1) })\n/* test('borra', () => { }) */\nit('cobra', () => { expect(1).toBe(1) })\n"
        self.assertEqual(["cobra"], [c["nombre"] for c in tests_vacios._casos("a.test.js", js)])

    def test_comilla_escapada_en_el_nombre(self):
        js = "it('it\\'s ok', () => { expect(1).toBe(1) })\n"
        self.assertEqual(["it\\'s ok"], [c["nombre"] for c in tests_vacios._casos("a.test.js", js)])

    def test_formas_de_js_que_antes_no_se_contaban(self):
        js = "\n".join([
            "it('flecha sin llaves', () => expect(1).toBe(1))",
            "it.only('solo este', () => { expect(1).toBe(1) })",
            "it.skip('saltado', () => { expect(1).toBe(1) })",
            "it.each([[1, 2], [3, 4]])('suma %s', (a, b) => { expect(a + b).toBeGreaterThan(0) })",
            "test.each`\n  a | b\n  ${1} | ${2}\n`('tabla $a', ({ a }) => { expect(a).toBe(1) })",
            "test.each([1, 2])('sin aserción %s', (n) => { console.log(n) })",
        ])
        casos = tests_vacios._casos("a.test.js", js)
        self.assertEqual(["flecha sin llaves", "solo este", "saltado", "suma %s", "tabla $a", "sin aserción %s"], [c["nombre"] for c in casos])
        self.assertTrue(tests_vacios._tiene_asercion(casos[0]["cuerpo"]))
        self.assertFalse(tests_vacios._tiene_asercion(casos[5]["cuerpo"]))


# Una aserción de cada familia: ninguno de estos tests debe salir como «no comprueba nada».
ASERCIONES_JAVA = {
    "mockMvc": "mvc.perform(get(\"/x\")).andExpect(status().isOk());",
    "mockito": "verifyNoMoreInteractions(repo);",
    "assertj": "result.Should().Be(3);",
    "kotest": "x shouldBe 3",
    "phpunit": "$this->expectException(Foo::class);",
    "mock": "$mock->expects($this->once())->method('a');",
    "restassured": "given().when().get(\"/x\").then().statusCode(200);",
    "gomock": "m.EXPECT().Algo()",
    "kotlin": "assertFailsWith<IllegalStateException> { f() }",
}


class TestAsercionesReconocidas(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def _sin_asercion(self, ruta, texto):
        w(self.tmp, ruta, texto)
        w(self.tmp, "src/main/java/Prod.java", PRODUCCION)
        return [h.valores["test"] for h in tests_vacios.analizar(cargar(str(self.tmp)))["sin_asercion"]]

    def test_las_aserciones_de_otros_frameworks_cuentan(self):
        for nombre, linea in ASERCIONES_JAVA.items():
            with self.subTest(nombre):
                texto = "class XTest {\n    @Test\n    void comprueba() {\n        " + linea + "\n    }\n}\n"
                self.assertEqual([], self._sin_asercion(f"src/test/java/{nombre}/XTest.java", texto))

    def test_test_con_expected_en_la_anotacion_si_comprueba(self):
        texto = "class XTest {\n    @Test(expected = IllegalStateException.class)\n    void lanza() {\n        servicio.crear(99);\n    }\n}\n"
        self.assertEqual([], self._sin_asercion("src/test/java/XTest.java", texto))

    def test_un_auxiliar_tras_un_test_no_es_un_test(self):
        texto = "class XTest {\n    @Test\n    void ok() { assertEquals(1, f()); }\n    void ayuda() {\n        servicio.preparar();\n    }\n}\n"
        self.assertEqual([], self._sin_asercion("src/test/java/XTest.java", texto))

    def test_un_test_sin_nada_sigue_marcandose(self):
        texto = "class XTest {\n    @Test\n    void vacio() {\n        servicio.crear(1);\n    }\n}\n"
        self.assertEqual(["vacio"], self._sin_asercion("src/test/java/XTest.java", texto))

    def test_el_test_con_la_anotacion_en_la_misma_linea_se_cuenta(self):
        texto = ("class XTest {\n    @Test public void suma() {\n        assertEquals(2, 1 + 1);\n    }\n"
                 "    @Test void vacio() { servicio.crear(1); }\n    @Test(expected = IllegalStateException.class) void lanza() { servicio.crear(99); }\n"
                 "    void ayuda() { servicio.preparar(); }\n}\n")
        w(self.tmp, "src/test/java/XTest.java", texto)
        w(self.tmp, "src/main/java/Prod.java", PRODUCCION)
        r = tests_vacios.analizar(cargar(str(self.tmp)))
        self.assertEqual(3, r["casos"])
        self.assertEqual(["vacio"], [h.valores["test"] for h in r["sin_asercion"]])

    def test_latest_y_contest_no_son_tests_pero_si_lo_son_cypress_y_django(self):
        from filtro_junior.modulos.codigo.fuentes import ES_TEST
        for ruta in ("src/Latest.java", "src/Contest.java", "src/Protest.kt"):
            self.assertFalse(ES_TEST.search(ruta), ruta)
        for ruta in ("src/ReservaTest.java", "src/ReservaTests.cs", "Test.java", "cypress/e2e/login.cy.js", "app/tests.py", "src/Foo.spec.ts"):
            self.assertTrue(ES_TEST.search(ruta), ruta)


if __name__ == "__main__":
    unittest.main()
