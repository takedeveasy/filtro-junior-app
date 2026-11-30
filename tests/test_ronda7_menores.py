"""Ronda 7, hallazgos menores del Bloque 1 (0.7.1). Ninguno mueve una nota."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior import cli
from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.modulos.cv import lectura, reglas

OFERTA = "Desarrollador/a Java junior\nBuscamos a alguien con Java y Spring Boot.\n"


def correr(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class TestOfertaMinSinCv(unittest.TestCase):
    def test_min_sin_cv_es_un_error_de_uso_y_no_un_exito_en_silencio(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d, "oferta.txt")
            ruta.write_text(OFERTA, encoding="utf-8")
            codigo, _, error = correr("oferta", str(ruta), "--min", "101", "--sin-informe")
        self.assertEqual(codigo, 2, error)
        self.assertIn("--cv", error)

    def test_sin_min_la_oferta_sigue_funcionando_sin_cv(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d, "oferta.txt")
            ruta.write_text(OFERTA, encoding="utf-8")
            codigo, _, error = correr("oferta", str(ruta), "--sin-informe")
        self.assertEqual(codigo, 0, error)


class TestOfertaConBom(unittest.TestCase):
    def test_el_bom_no_se_cuela_en_el_texto_de_la_oferta(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d, "oferta.txt")
            ruta.write_bytes(b"\xef\xbb\xbf" + OFERTA.encode("utf-8"))
            texto = lectura.leer_oferta(str(ruta))
        self.assertFalse(texto.startswith("﻿"))
        self.assertTrue(texto.startswith("Desarrollador/a Java junior"))


class TestSalarioConDosPuntos(unittest.TestCase):
    def senales(self, linea):
        informe = modulo_oferta.analizar("Backend junior\nRequisitos\n- Java\n- Docker\n" + linea + "\n")
        return json.dumps(informe.extra, ensure_ascii=False)

    def test_salario_dos_puntos_competitivo_es_salario_sin_banda(self):
        for linea in ("Salario: competitivo.", "Salario competitivo", "Sueldo: competitivo", "Sueldo: a negociar"):
            self.assertIn("Salario sin banda", self.senales(linea), linea)

    def test_una_banda_publicada_no_es_salario_sin_banda(self):
        self.assertNotIn("Salario sin banda", self.senales("Salario: 24.000 - 28.000 € brutos al año"))

    def test_no_cambia_el_encaje(self):
        con = modulo_oferta.analizar("Backend junior\nRequisitos\n- Java\n- Docker\nSalario: competitivo.\n")
        sin = modulo_oferta.analizar("Backend junior\nRequisitos\n- Java\n- Docker\n")
        self.assertEqual(con.nota, sin.nota)


class TestTextoOcultoRedaccion(unittest.TestCase):
    def test_el_aviso_no_dice_se_ha_detectado_hay(self):
        doc = lectura.Documento("Ana Pérez\nDesarrolladora Java\n", 1, "docx", ocultos=["a", "b", "c"])
        resultado = reglas.texto_oculto(reglas.Contexto(doc, "Ana-Perez-CV.docx"))
        self.assertNotIn("detectado hay", resultado.detalle)
        self.assertIn("3 fragmentos", resultado.detalle)


if __name__ == "__main__":
    unittest.main()
