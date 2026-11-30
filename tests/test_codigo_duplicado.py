"""Detección de código duplicado (modulos/codigo/duplicado.py)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_entrevista import w

from filtro_junior.modulos.codigo import duplicado
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

ORIGINAL = """package es.x;

public class PedidoService {
    public double total(List<Linea> lineas) {
        double suma = 0;
        for (Linea l : lineas) {
            if (l.cantidad() > 0 && l.precio() > 0) {
                suma += l.cantidad() * l.precio();
            }
        }
        return suma;
    }

    public String saludo() {
        return "hola";
    }
}
"""
# Misma función con otros nombres de variable: sigue siendo un bloque copiado.
COPIA = """package es.y;

public class ReservaService {
    public double importe(List<Item> items) {
        double acumulado = 0;
        for (Item it : items) {
            if (it.cantidad() > 0 && it.precio() > 0) {
                acumulado += it.cantidad() * it.precio();
            }
        }
        return acumulado;
    }

    public String despedida() {
        return "adios";
    }
}
"""
PARECIDO = """package es.z;

public class Otro {
    public int cuenta(List<String> xs) {
        int n = 0;
        while (n < xs.size()) {
            n += 2;
        }
        try {
            xs.clear();
        } catch (RuntimeException e) {
            throw new IllegalStateException(e);
        }
        return n;
    }
}
"""


class TestDuplicado(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def analizar(self, **archivos):
        for nombre, texto in archivos.items():
            w(self.tmp, f"src/main/java/{nombre}.java", texto)
        return duplicado.analizar(cargar(str(self.tmp)))

    def test_bloque_copiado_con_otros_nombres_se_detecta(self):
        r = self.analizar(PedidoService=ORIGINAL, ReservaService=COPIA)
        self.assertEqual(1, len(r["bloques"]))
        self.assertGreater(r["porcentaje"], 40)
        mayor = r["bloques"][0]
        self.assertGreaterEqual(mayor.valores["lineas"], 8)
        self.assertRegex(mayor.valores["otro"], r"(PedidoService|ReservaService)\.java:\d+")
        self.assertNotIn(mayor.archivo, mayor.valores["otro"])

    def test_el_par_simetrico_sale_una_sola_vez(self):
        r = self.analizar(PedidoService=ORIGINAL, ReservaService=COPIA)
        pares = {frozenset((f"{h.archivo}:{h.linea}", h.valores["otro"])) for h in r["bloques"]}
        self.assertEqual(len(pares), len(r["bloques"]))
        self.assertEqual(1, len(r["bloques"]))

    def test_getters_setters_y_constructores_de_entidades_no_son_duplicado(self):
        def entidad(nombre, campos):
            ctor = "".join(f"        this.{c} = {c};\n" for c in campos)
            gs = "".join(f"    public String get{c.title()}() {{\n        return this.{c};\n    }}\n    public void set{c.title()}(String {c}) {{\n        this.{c} = {c};\n    }}\n" for c in campos)
            return f"public class {nombre} {{\n    public {nombre}(String {', String '.join(campos)}) {{\n{ctor}    }}\n{gs}}}\n"
        r = self.analizar(Cliente=entidad("Cliente", ["nombre", "email", "telefono"]), Proveedor=entidad("Proveedor", ["nombre", "email", "telefono"]))
        self.assertEqual([], r["bloques"])

    def test_una_cadena_larga_no_hace_explotar_el_tiempo(self):
        # El limpiador deja las cadenas como huecos de espacios; con una regex sin anclar eso crecía al cubo (2000 espacios: 11 s).
        import time
        sql = 'String CONSULTA = "' + " " * 3000 + '";\n'
        antes = time.perf_counter()
        self.analizar(Consultas=f"public class Consultas {{\n{sql}}}\n")
        self.assertLess(time.perf_counter() - antes, 5)

    def test_archivos_parecidos_pero_distintos_no_cuentan(self):
        r = self.analizar(PedidoService=ORIGINAL, Otro=PARECIDO)
        self.assertEqual([], r["bloques"])
        self.assertEqual(0.0, r["porcentaje"])

    def test_una_repeticion_dentro_del_mismo_archivo_si_cuenta(self):
        cuerpo = ORIGINAL.split("    public String saludo")[0]
        doble = cuerpo + cuerpo.split("{\n", 1)[1].replace("total", "total2") + "}\n"
        r = self.analizar(Doble=doble)
        self.assertTrue(r["bloques"])

    def test_los_tests_no_cuentan_como_duplicado(self):
        w(self.tmp, "src/test/java/ATest.java", ORIGINAL)
        w(self.tmp, "src/test/java/BTest.java", COPIA)
        self.assertEqual([], duplicado.analizar(cargar(str(self.tmp)))["bloques"])

    def test_los_comentarios_no_cuentan(self):
        con = ORIGINAL.replace("double suma = 0;", "// un comentario distinto\n        double suma = 0;")
        r = self.analizar(PedidoService=ORIGINAL, ReservaService=con)
        self.assertGreater(r["porcentaje"], 40)

    def test_la_misma_linea_repetida_no_es_una_funcion_copiada(self):
        r = self.analizar(Tabla="class Tabla {\n" + "  log(valor);\n" * 40 + "}\n")
        self.assertEqual([], r["bloques"])

    def test_repo_sin_codigo(self):
        w(self.tmp, "README.md", "# nada\n")
        self.assertEqual(0.0, duplicado.analizar(cargar(str(self.tmp)))["porcentaje"])


if __name__ == "__main__":
    unittest.main()
