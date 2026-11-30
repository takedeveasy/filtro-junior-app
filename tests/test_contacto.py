"""Contacto para incidencias: correo en el panel, la portada y el LEEME.txt, y el texto de la incidencia sin datos personales."""
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_panel import Base

from filtro_junior import __version__, cli
from filtro_junior.nucleo import contacto, datos

RAIZ = Path(__file__).resolve().parents[1]
CORREO = "contacto@takedeveasy.com"
TOKEN_GH = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"


class TestTexto(unittest.TestCase):
    def test_el_correo_vive_en_los_datos(self):
        self.assertEqual(datos.cargar("contacto")["correo"], CORREO)
        self.assertEqual(contacto.correo(), CORREO)
        self.assertIn(CORREO, contacto.linea_terminal())
        self.assertIn(CORREO, contacto.texto_leeme())

    def test_limpiar_quita_usuario_correos_y_tokens(self):
        sucio = (r"No puedo leer C:\Users\ana.garcia\Documents\CV Ana.pdf ni C:/Usuarios/Ana/cv.pdf ni /home/ana/cv.pdf ni /Users/ana/cv.pdf. "
                 f"Token {TOKEN_GH} y github_pat_11ABCDEFG0123456789_abcdef. Escríbeme a ana.garcia+cv@gmail.com.")
        limpio = contacto.limpiar(sucio)
        for dato in ("ana.garcia", "Ana/", "/ana/", "ghp_", "github_pat_", "gmail"):
            self.assertNotIn(dato, limpio)
        self.assertIn(r"C:\Users\[usuario]\Documents\CV", limpio)
        self.assertIn("/home/[usuario]/cv.pdf", limpio)
        self.assertIn("[token]", limpio)
        self.assertIn("[correo]", limpio)

    def test_limpiar_recorta_y_deja_una_linea(self):
        self.assertEqual(contacto.limpiar("uno\n\n  dos\tTres"), "uno dos Tres")
        largo = contacto.limpiar("x" * 2000)
        self.assertEqual(len(largo), contacto.LARGO_ERROR)
        self.assertTrue(largo.endswith("…"))
        self.assertEqual(contacto.limpiar(""), "")

    def test_texto_de_la_incidencia(self):
        t = contacto.texto_incidencia("9.9.9", "cv", r"No encuentro C:\Users\ana\cv.pdf")
        self.assertIn("Versión: Filtro Junior 9.9.9", t)
        self.assertIn("Sistema: ", t)
        self.assertIn("Pantalla: cv", t)
        self.assertIn(r"Último error: No encuentro C:\Users\[usuario]\cv.pdf", t)
        self.assertNotIn("ana", t)
        sin_error = contacto.texto_incidencia("9.9.9", "", "")
        self.assertIn("Pantalla: inicio", sin_error)
        self.assertIn("Último error: ninguno", sin_error)

    def test_el_sistema_no_lleva_el_nombre_del_equipo(self):
        import platform
        nodo = platform.node()
        if nodo:
            self.assertNotIn(nodo, contacto.sistema())

    def test_mailto_con_asunto_y_cuerpo(self):
        enlace = contacto.mailto("9.9.9", "Hola\nPantalla: cv & más")
        self.assertTrue(enlace.startswith(f"mailto:{CORREO}?subject="))
        self.assertNotIn(" ", enlace)
        self.assertNotIn("\n", enlace)
        asunto, cuerpo = enlace.split("?", 1)[1].split("&body=")
        self.assertEqual(unquote(asunto[len("subject="):]), "Incidencia en Filtro Junior 9.9.9")
        self.assertEqual(unquote(cuerpo), "Hola\nPantalla: cv & más")
        self.assertNotIn("&body=", contacto.mailto("9.9.9"))


class TestDondeSale(unittest.TestCase):
    def test_portada_de_la_terminal(self):
        salida = io.StringIO()
        with redirect_stdout(salida), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main([]), 0)
        self.assertIn(CORREO, salida.getvalue())

    def test_leeme_del_zip_en_los_tres_sistemas(self):
        sys.path.insert(0, str(RAIZ / "scripts"))
        import construir
        self.assertIn("{contacto}", (RAIZ / "scripts" / "LEEME.txt").read_text(encoding="utf-8"))
        for plataforma in ("windows", "macos", "linux"):
            texto = construir.texto_leeme("9.9.9", plataforma)
            self.assertIn(CORREO, texto)
            self.assertIn("Copiar datos para la incidencia", texto)

    def test_readme(self):
        self.assertIn(CORREO, (RAIZ / "README.md").read_text(encoding="utf-8"))


class TestPanel(Base):
    def test_el_estado_trae_el_contacto(self):
        _, e = self.api("/api/estado")
        c = e["contacto"]
        self.assertEqual(c["correo"], CORREO)
        self.assertTrue(c["mailto"].startswith(f"mailto:{CORREO}?subject="))
        self.assertEqual(c["boton"], "Copiar datos para la incidencia")

    def test_incidencia_sin_datos_personales(self):
        self.iniciar(repos="")
        error = rf"No he podido leer C:\Users\ana.perez\Desktop\CV.pdf (token {TOKEN_GH}, correo ana@example.com)"
        codigo, r = self.api("/api/incidencia", {"pantalla": "cv", "error": error})
        self.assertEqual(codigo, 200, r)
        self.assertIn(f"Filtro Junior {__version__}", r["texto"])
        self.assertIn("Pantalla: cv", r["texto"])
        crudo = json.dumps(r, ensure_ascii=False)
        for dato in ("ana.perez", "ghp_", "ana@example.com", "Ana Pérez", "Valencia", str(self.carpeta), str(self.tmp)):
            self.assertNotIn(dato, crudo)
        self.assertTrue(r["mailto"].startswith(f"mailto:{CORREO}?subject="))
        self.assertIn("&body=", r["mailto"])

    def test_incidencia_necesita_el_token(self):
        codigo, _, _ = self.pedir("POST", "/api/incidencia", {"pantalla": "cv", "error": ""}, token=False)
        self.assertEqual(codigo, 403)

    def test_el_panel_pinta_el_enlace_y_el_boton(self):
        codigo, js, _ = self.pedir("GET", "/static/panel.js", token=False)
        self.assertEqual(codigo, 200)
        texto = js.decode("utf-8")
        for trozo in ('"/api/incidencia"', "ultimoError", "pie-incidencia", "estado.contacto"):
            self.assertIn(trozo, texto)


if __name__ == "__main__":
    unittest.main()
