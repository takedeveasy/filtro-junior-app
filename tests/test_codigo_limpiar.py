"""El limpiador de código (modulos/codigo/limpiar.py): comentarios y cadenas fuera, saltos de línea intactos."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.codigo.limpiar import sin_comentarios_ni_cadenas as limpiar


class TestLimpiar(unittest.TestCase):
    def comprobar(self, texto, lenguaje, presentes=(), ausentes=()):
        limpio = limpiar(texto, lenguaje)
        self.assertEqual(len(texto), len(limpio))
        self.assertEqual(texto.count("\n"), limpio.count("\n"))
        for p in presentes:
            self.assertIn(p, limpio)
        for a in ausentes:
            self.assertNotIn(a, limpio)
        return limpio

    def test_url_dentro_de_una_cadena_no_es_un_comentario(self):
        self.comprobar('String u = "http://x.es/a"; int y = 1;', "java", presentes=["int y = 1;"], ausentes=["http", "x.es"])

    def test_llave_dentro_de_un_comentario_de_bloque(self):
        self.comprobar("a { /* } */ b }", "java", presentes=["a {", " b }"], ausentes=["*/"])

    def test_comentario_de_linea_conserva_el_salto(self):
        limpio = self.comprobar("int a; // cierra }\nint b;", "kotlin", presentes=["int a;", "int b;"], ausentes=["cierra"])
        self.assertEqual(2, len(limpio.splitlines()))

    def test_plantilla_de_js_con_expresiones_y_llaves(self):
        codigo = "const t = `hola ${ usuario.map(u => { return `${u}}`; }) } fin`; if (x) {}"
        self.comprobar(codigo, "javascript", presentes=["const t =", "if (x) {}"], ausentes=["hola", "fin"])

    def test_docstring_de_python(self):
        codigo = 'def f():\n    """Doc con # y { llave\n    en varias líneas"""\n    return 1\n'
        self.comprobar(codigo, "python", presentes=["def f():", "return 1"], ausentes=["Doc", "llave"])

    def test_almohadilla_dentro_de_una_cadena_de_python(self):
        self.comprobar("x = '#'; y = 2  # comentario\n", "python", presentes=["x =", "y = 2"], ausentes=["comentario", "#"])

    def test_cadena_verbatim_de_csharp(self):
        codigo = 'var r = @"C:\ruta\\"; var s = @"dice ""hola"" }"; int ok = 1;'
        self.comprobar(codigo, "csharp", presentes=["int ok = 1;"], ausentes=["ruta", "hola", "}"])

    def test_cadena_interpolada_verbatim_de_csharp(self):
        self.comprobar('var r = $@"x {y} }}"; int ok = 1;', "csharp", presentes=["int ok = 1;"], ausentes=["{y}"])

    def test_bloque_de_texto_de_java(self):
        codigo = 'String s = """\n  { "a": 1 } // no\n  """;\nint ok = 1;'
        self.comprobar(codigo, "java", presentes=["int ok = 1;"], ausentes=["no\n", '"a"'])

    def test_cadena_cruda_de_go(self):
        self.comprobar("s := `una \\ { cadena`\nx := 1", "go", presentes=["x := 1"], ausentes=["cadena"])

    def test_php_acepta_almohadilla_como_comentario(self):
        self.comprobar("$a = 1; # nota\n$b = 2;", "php", presentes=["$a = 1;", "$b = 2;"], ausentes=["nota"])

    def test_cadena_sin_cerrar_no_se_come_el_resto(self):
        self.comprobar("a = 'sin cerrar\nint b = 2;", "kotlin", presentes=["int b = 2;"])

    def test_escape_de_comillas(self):
        self.comprobar('s = "a\\"b } c"; int ok;', "typescript", presentes=["int ok;"], ausentes=["}", "b"])

    def test_extension_como_lenguaje(self):
        self.comprobar("x = 1 // c", ".ts", presentes=["x = 1"], ausentes=["//"])


class TestLimpiarCasosDificiles(unittest.TestCase):
    """Entradas que encontró la prueba con agentes: desbordaban la pila o dejaban llaves y comillas falsas."""

    comprobar = TestLimpiar.comprobar

    def test_plantillas_anidadas_sin_fin_no_desbordan_la_pila(self):
        for texto in ("`${" * 3000, "`${ ${ " * 50000):
            salida = limpiar(texto, "js")
            self.assertEqual(len(salida), len(texto))

    def test_literal_regex_de_js_con_barras_y_comillas(self):
        c = limpiar
        self.assertEqual(c(r"/\//.test(a); x = 1 // z", "js").split(";")[1].strip(), "x = 1")
        self.assertNotIn('"', c('/"/.test(a); { }', "js"))
        self.assertIn("{ }", c('/"/.test(a); { }', "js"))

    def test_una_division_no_es_un_regex(self):
        self.assertEqual(limpiar("a = b / c; d = e / f // y", "js").rstrip(), "a = b / c; d = e / f")

    def test_cadena_interpolada_de_csharp(self):
        salida = limpiar('var s = $"{(a ? "x" : "y")} hola {{no}}"; z', "cs")
        self.assertNotIn("x", salida.replace("var", ""))
        self.assertTrue(salida.rstrip().endswith("; z"))

    def test_los_saltos_de_linea_se_conservan(self):
        texto = "a /* uno\ndos */ b\n`p\nq` // c\nfin"
        self.assertEqual(limpiar(texto, "js").count("\n"), texto.count("\n"))

    def test_comentarios_de_bloque_anidados_en_kotlin_swift_y_rust(self):
        for lenguaje in ("kotlin", "swift", "rust"):
            with self.subTest(lenguaje):
                self.comprobar("val a = 1 /* fuera /* dentro */ sigue fuera */ val b = 2", lenguaje,
                               presentes=["val a = 1", "val b = 2"], ausentes=["fuera", "dentro", "sigue"])
        # en Java los comentarios no se anidan: el primer «*/» cierra
        self.comprobar("a /* uno /* dos */ resto */ b", "java", presentes=["resto"], ausentes=["uno", "dos"])

    def test_cadenas_crudas_de_swift(self):
        self.comprobar('let r = #"dice "hola" y \\n"#; let z = 1', "swift", presentes=["let r =", "let z = 1"], ausentes=["dice", "hola"])
        self.comprobar('let r = ##"a "# b"##; let z = 1', "swift", presentes=["let z = 1"], ausentes=["a ", "b"])
        self.comprobar('let m = #"""\nlinea con "comillas" y }\n"""#\nlet z = 1', "swift", presentes=["let z = 1"], ausentes=["linea", "comillas", "}"])
        # una directiva no es una cadena cruda
        self.comprobar("#if DEBUG\nlet a = 1\n#endif", "swift", presentes=["#if DEBUG", "let a = 1", "#endif"])

    def test_lifetimes_de_rust_no_abren_una_cadena(self):
        codigo = "fn largo<'a>(x: &'a str, y: &'a str) -> &'a str { if x.len() > 1 { x } else { y } }"
        limpio = self.comprobar(codigo, "rust", presentes=["fn largo<'a>", "if x.len() > 1 { x } else { y } }"])
        self.assertEqual(codigo, limpio)
        # un literal de carácter sí es un literal: su llave no cuenta
        self.comprobar("let c = '{'; let d = '\\n'; let e = 'x'; fin", "rs", presentes=["let c =", "fin"], ausentes=["{'", "\\n", "'x'"])
        self.comprobar('let s = "texto con \'a"; fin', "rust", presentes=["fin"], ausentes=["texto"])

    def test_heredoc_y_nowdoc_de_php(self):
        codigo = "<?php\n$a = <<<EOT\nTexto con # almohadilla, // barras y {llaves}\nEOT;\n$b = <<<'RAW'\n$no = 'x';\nRAW;\n$c = 1;\n"
        limpio = self.comprobar(codigo, "php", presentes=["$a =", "$b =", "$c = 1;"], ausentes=["Texto", "almohadilla", "llaves", "$no"])
        self.assertEqual(";", limpio.split("\n")[3].strip())
        # el cierre puede ir indentado (PHP 7.3) y entre comillas
        self.comprobar('$x = <<<"FIN"\n  hola {\n  FIN;\n$y = 2;', "php", presentes=["$y = 2;"], ausentes=["hola"])


if __name__ == "__main__":
    unittest.main()
