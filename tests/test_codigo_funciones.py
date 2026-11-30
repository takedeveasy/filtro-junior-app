"""Métricas por función (modulos/codigo/funciones.py), con la complejidad calculada a mano."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.codigo.funciones import funciones

PY = '''import os


def simple(a):
    return a


def decide(a, b, c=1, *args, **kw):
    """Un docstring con if y while que no cuentan."""
    if a and b:          # +1 if, +1 and
        for x in args:   # +1
            while x:     # +1
                x -= 1
    elif c or a:         # +1 elif, +1 or
        return [y for y in args if y]    # +1 comprensión (su if no suma)
    try:
        pass
    except ValueError:   # +1
        pass
    return 0


class Servicio:
    def metodo(self, uno, dos):
        return uno if dos else None      # +1 ternario
'''

JAVA = '''public class Reserva {
    // if (x) { esto no es código }
    public Reserva crear(String a, Map<String, Integer> m, int c) {
        String url = "http://x.es/if (a && b) {";
        if (a != null && c > 0) {                // +1 if, +1 &&
            for (int i = 0; i < c; i++) {        // +1
                while (c > 1 || a == null) {     // +1 while, +1 ||
                    c--;
                }
            }
        }
        switch (c) {
            case 1: return null;                 // +1
            case 2: return null;                 // +1
        }
        try { c = 1; } catch (Exception e) { }   // +1
        return c > 0 ? this : null;              // +1
    }
}
'''

JS = '''export function pinta(a, b) {
  if (a) { return b; }
  return a ?? b;
}
const flecha = async (x, y, z) => {
  const t = `plantilla con if (x) { ${x} }`;
  return x && y ? z : t;
};
'''


class TestFunciones(unittest.TestCase):
    def por_nombre(self, ruta, texto):
        return {f.nombre: f for f in funciones(ruta, texto)}

    def test_python_complejidad_a_mano(self):
        f = self.por_nombre("a.py", PY)
        self.assertEqual(1, f["simple"].complejidad)
        self.assertEqual(9, f["decide"].complejidad)
        self.assertEqual(2, f["metodo"].complejidad)

    def test_python_parametros_sin_self_y_con_args(self):
        f = self.por_nombre("a.py", PY)
        self.assertEqual(1, f["simple"].parametros)
        self.assertEqual(5, f["decide"].parametros)
        self.assertEqual(2, f["metodo"].parametros)

    def test_python_anidamiento_y_lineas(self):
        f = self.por_nombre("a.py", PY)
        self.assertEqual(3, f["decide"].anidamiento)
        self.assertEqual(4, f["simple"].linea)
        self.assertEqual(4, f["simple"].lineas)       # como siempre: la función llega hasta la siguiente línea con menos sangría

    def test_python_roto_cae_al_metodo_por_sangria(self):
        f = self.por_nombre("a.py", "def vieja(a):\n    print a\n    if a:\n        return 1\n")
        self.assertEqual(5, f["vieja"].lineas)
        self.assertEqual(2, f["vieja"].complejidad)

    def test_java_complejidad_parametros_y_anidamiento(self):
        f = self.por_nombre("Reserva.java", JAVA)["crear"]
        self.assertEqual(10, f.complejidad)
        self.assertEqual(3, f.parametros)       # el genérico Map<String, Integer> no se parte por su coma
        self.assertEqual(3, f.anidamiento)       # if > for > while
        self.assertEqual(3, f.linea)
        self.assertEqual(16, f.lineas)

    def test_js_y_flechas(self):
        f = self.por_nombre("a.js", JS)
        self.assertEqual(2, f["pinta"].complejidad)
        self.assertEqual(3, f["flecha"].complejidad)
        self.assertEqual(3, f["flecha"].parametros)
        self.assertEqual(5, f["flecha"].linea)

    def test_sin_funciones_no_falla(self):
        self.assertEqual([], funciones("a.js", "const a = 1;\n"))
        self.assertEqual([], funciones("a.py", ""))


class TestFuncionesEscalan(unittest.TestCase):
    """Antes era cuadrático: miles de funciones o de llaves sin cerrar tardaban minutos."""

    def test_miles_de_llaves_sin_cerrar_no_se_atascan(self):
        import time
        t = time.time()
        fs = funciones("x.java", "\n".join("void f%d() {" % i for i in range(3000)))
        self.assertEqual(len(fs), 3000)
        self.assertLess(time.time() - t, 3)

    def test_miles_de_funciones_pequenas(self):
        import time
        t = time.time()
        fs = funciones("x.js", "\n".join("function g%d(a){ if(a){ return 1 } }" % i for i in range(20000)))
        self.assertEqual(len(fs), 20000)
        self.assertLess(time.time() - t, 5)

    def test_metricas_con_funciones_anidadas_y_una_sin_cerrar(self):
        codigo = "function a(x) {\n  if (x) {\n    for (;;) { g(); }\n  }\n  return 1;\n}\nfunction b() {\n  if (a && b) {\n"
        a, b = funciones("x.js", codigo)
        self.assertEqual((a.linea, a.lineas, a.complejidad, a.anidamiento), (1, 6, 3, 2))
        self.assertEqual((b.linea, b.lineas, b.complejidad, b.anidamiento), (7, 3, 3, 1))


class TestFuncionesDeMasLenguajes(unittest.TestCase):
    def nombres(self, ruta, texto):
        return [(f.nombre, f.parametros) for f in funciones(ruta, texto)]

    def test_go_con_retorno(self):
        codigo = "func add(a, b int) int {\n  return a\n}\nfunc dos(x int) (int, error) {\n  return 1, nil\n}\n"
        self.assertEqual([("add", 2), ("dos", 1)], self.nombres("a.go", codigo))

    def test_swift_con_flecha_de_retorno(self):
        self.assertEqual([("f", 1)], self.nombres("a.swift", "func f(a: Int) -> Int {\n  return a\n}\n"))

    def test_typescript_con_genericos_tipos_y_flechas_sin_parentesis(self):
        codigo = ("function load<T>(id: string): Promise<T|null> {\n  return null\n}\nconst h: Handler = async (e) => {\n  go()\n}\n"
                  "const g = x => {\n  y()\n}\n")
        self.assertEqual([("load", 1), ("h", 1), ("g", 1)], self.nombres("a.ts", codigo))

    def test_parametros_por_defecto_con_parentesis_o_llaves(self):
        self.assertEqual([("hola", 2)], self.nombres("a.php", "<?php\nfunction hola($a,$b=array(1,2)){\n  return 1;\n}\n"))
        self.assertEqual([("g", 2)], self.nombres("a.js", "function g(a={x:1}, {p,q}) {\n  return 1\n}\n"))

    def test_un_if_o_un_while_no_son_funciones(self):
        codigo = "class A {\n  void f() {\n    if (a) {\n    }\n    while (b) {\n    }\n  }\n}\n"
        self.assertEqual(["f"], [n for n, _ in self.nombres("a.java", codigo)])

    def test_g8_un_record_no_cuenta_sus_parametros_como_los_de_una_funcion(self):
        codigo = "public record Reserva(String a, String b, String c, String d, String e, String f, String g) {}\nclass A {\n  void f(int x) {\n  }\n}\n"
        self.assertEqual(["f"], [n for n, _ in self.nombres("a.java", codigo)])


if __name__ == "__main__":
    unittest.main()
