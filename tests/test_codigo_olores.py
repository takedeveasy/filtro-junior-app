"""Olores sencillos (modulos/codigo/olores.py), cada uno con su ejemplo."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_entrevista import w

from filtro_junior.modulos.codigo import olores
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

PRECIOS = """package es.x;

public class Precios {
    private static final int IVA = 21;
    enum Tramo { BAJO(10), ALTO(300) }

    public double final_(double base, int unidades) {
        double d = base * 0.15;
        int n = unidades + 37;
        double total = base * 1.21 + 4.5 + n * 12;
        int resto = unidades % 2 + 100 - 1;
        for (int i = 0; i < 77; i++) { total += i; }
        return total;
    }
}
"""
COMENTADO = """package es.x;

public class Viejo {
    public void hazlo() {
        // La idea es que esto sea rápido y simple, sin más.
        // int total = calcular(a, b);
        // if (total > 0) {
        //     imprimir(total);
        // }
        hecho();
    }

    public void prosa() {
        // Esto es una explicación larga de lo que pasa aquí (de verdad).
        // Y esta otra línea sigue explicándolo con detalle sin ser código
        // hasta que acaba de contarlo todo (ya).
    }
}
"""
CAPTURA = """class Almacen {
    void guardar() {
        try { escribir(); } catch (Exception e) {}
    }
}
"""
CONTROLADOR = """package es.x.controller;

@RestController
public class TurnoController {
    private final TurnoRepository turnoRepository;

    @GetMapping("/turnos")
    public List<Turno> todos() { return turnoRepository.findAll(); }
}
"""
CONTROLADOR_BIEN = CONTROLADOR.replace("TurnoRepository turnoRepository", "TurnoService servicio").replace("turnoRepository", "servicio")
PY = """def f():
    a = 1
    t = 2
    x = 3
    for n in range(3):
        pass
"""


class TestOlores(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def repo(self, clase="web-back", **archivos):
        for ruta, texto in archivos.items():
            w(self.tmp, ruta.replace("__", "/").replace("_punto_", "."), texto)
        r = cargar(str(self.tmp))
        r.clase = clase
        return r

    def test_nombres_de_una_letra_en_python_ignora_kwargs_typevar_y_constantes(self):
        sano = 'T = TypeVar("T")\nN = 5\nresultado = llamar(\n    a=1,\n    b=2,\n)\n'
        malo = "def f():\n    a = 1\n    return a\n"
        r = self.repo(**{"src__sano_punto_py": sano, "src__malo_punto_py": malo})
        self.assertEqual([("src/malo.py", 2)], [(h.archivo, h.linea) for h in olores.nombres_de_una_letra(r)])

    def test_numeros_magicos_ignora_constantes_enums_y_los_permitidos(self):
        r = self.repo(**{"src__Precios_punto_java": PRECIOS})
        hechos = olores.numeros_magicos(r)
        self.assertEqual(1, len(hechos))
        # 0.15, 37, 1.21, 4.5, 12, 77 → 6; fuera: IVA = 21, el enum (10, 300), 2, 100 y 1
        self.assertEqual(6, hechos[0].valores["cantidad"])
        self.assertEqual(8, hechos[0].linea)

    def test_nombres_de_una_letra_permite_los_de_siempre(self):
        r = self.repo(**{"src__Precios_punto_java": PRECIOS, "src__f_punto_py": PY})
        nombres = {(h.archivo.rsplit("/", 1)[-1], h.valores["nombre"]) for h in olores.nombres_de_una_letra(r)}
        self.assertEqual({("Precios.java", "d"), ("Precios.java", "n"), ("f.py", "a"), ("f.py", "t")}, nombres)

    def test_codigo_comentado_y_no_prosa(self):
        r = self.repo(**{"src__Viejo_punto_java": COMENTADO})
        hechos = olores.codigo_comentado(r)
        self.assertEqual(1, len(hechos))
        self.assertEqual((6, 4), (hechos[0].linea, hechos[0].valores["lineas"]))

    def test_prosa_que_empieza_por_for_if_o_return_no_es_codigo_comentado(self):
        prosa = "def f():\n    # for each user we send an email\n    # if the token expires we ask again\n    # return the list sorted by date\n    pass\n"
        real = "def h():\n    # for u in usuarios:\n    #     enviar(u)\n    # return total\n    pass\n"
        r = self.repo(**{"src__prosa_punto_py": prosa, "src__real_punto_py": real})
        self.assertEqual([("src/real.py", 2, 3)], [(h.archivo, h.linea, h.valores["lineas"]) for h in olores.codigo_comentado(r)])

    def test_un_comentario_dentro_de_un_docstring_o_una_plantilla_no_es_codigo_comentado(self):
        docstring = 'def g():\n    """Ejemplo de uso:\n\n    # x = cargar(ruta)\n    # y = limpiar(x)\n    # guardar(y)\n    """\n    return 1\n'
        plantilla = "const ayuda = `\n// npm install;\n// npm run build;\n// npm start;\n`;\nexport default ayuda;\n"
        r = self.repo(**{"src__doc_punto_py": docstring, "src__ayuda_punto_js": plantilla})
        self.assertEqual([], olores.codigo_comentado(r))

    def test_catch_vacio(self):
        r = self.repo(**{"src__Almacen_punto_java": CAPTURA})
        self.assertEqual(3, olores.capturas_vacias(r)[0].linea)

    def test_capa_saltada_solo_en_back(self):
        r = self.repo(**{"src__TurnoController_punto_java": CONTROLADOR})
        hechos = olores.capas_saltadas(r)
        self.assertEqual(("TurnoController", "TurnoRepository"), (hechos[0].valores["controlador"], hechos[0].valores["acceso"]))
        r.clase = "web-front"
        self.assertEqual([], olores.capas_saltadas(r))

    def test_controlador_que_pasa_por_el_servicio_no_sale(self):
        r = self.repo(**{"src__TurnoController_punto_java": CONTROLADOR_BIEN})
        self.assertEqual([], olores.capas_saltadas(r))

    def test_g8_un_contexto_con_prefijo_tambien_es_acceso_a_datos(self):
        codigo = "@RestController\npublic class PedidoController {\n    private readonly AppDbContext db;\n}\n"
        r = self.repo(**{"src__PedidoController_punto_java": codigo})
        self.assertEqual("AppDbContext", olores.capas_saltadas(r)[0].valores["acceso"])

    def test_analizar_devuelve_los_cinco(self):
        r = self.repo(**{"src__A_punto_java": "class A {}\n"})
        self.assertEqual({"numeros_magicos", "nombres_de_una_letra", "codigo_comentado", "capturas_vacias", "capas_saltadas"}, set(olores.analizar(r)))


class TestCapturasVaciasLimpias(unittest.TestCase):
    """`capturas_vacias` mira el código sin comentarios ni cadenas y reconoce más lenguajes."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def _lineas(self, ruta, texto):
        carpeta = Path(tempfile.mkdtemp(dir=self.tmp))
        w(carpeta, ruta, texto)
        return [h.linea for h in olores.capturas_vacias(cargar(str(carpeta)))]

    def test_en_un_comentario_o_en_un_texto_no_cuenta(self):
        self.assertEqual([], self._lineas("src/a.js", '// catch (e) {}\nconst t = "try { } catch (e) {}";\nfunction f() { try { g(); } catch (e) { log(e); throw e; } }\n'))

    def test_un_comentario_dentro_del_catch_sigue_siendo_un_catch_vacio(self):
        self.assertEqual([2], self._lineas("src/a.js", "function f() {\n  try { g(); } catch (e) { /* ignorar */ }\n}\n"))

    def test_otras_formas(self):
        self.assertEqual([2], self._lineas("src/A.cs", "class A {\n  void F() { try { G(); } catch { } }\n}\n"))
        self.assertEqual([2], self._lineas("src/B.kt", "fun f() {\n  try { g() } catch (e: Exception) {}\n}\n"))
        self.assertEqual([2], self._lineas("src/c.php", "<?php\ntry { g(); } catch (Exception $e) {}\n"))
        self.assertEqual([1], self._lineas("src/d.js", "fetch(u).catch(() => {})\n"))
        self.assertEqual([3], self._lineas("src/e.py", "try:\n    x()\nexcept:\n    pass  # nada\n"))


class TestNumerosHabituales(unittest.TestCase):
    def test_codigos_http_y_puertos_no_son_numeros_magicos(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            w(tmp, "src/app.js", "res.status(404).send(x);\nres.status(500);\napp.listen(3000);\nconst p = 8080 + 443;\nfoo(77);\n")
            self.assertEqual([], olores.numeros_magicos(cargar(str(tmp))))
            w(tmp, "src/otro.js", "a(77);\nb(78);\nc(79);\n")
            self.assertEqual(["src/otro.js"], [h.archivo for h in olores.numeros_magicos(cargar(str(tmp)))])
        finally:
            borrar_temporal(Path(tmp))


if __name__ == "__main__":
    unittest.main()
