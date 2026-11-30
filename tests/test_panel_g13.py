"""G-13: panel: nombres de oferta en palabra entera, URL que no es de GitHub, borrar el usuario, puerto ocupado y CSS a 360 px."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_panel import OFERTA, Base

from filtro_junior.panel import crear_servidor

CSS = (Path(__file__).resolve().parents[1] / "src" / "filtro_junior" / "panel" / "panel.css").read_text(encoding="utf-8")


class TestPanelG13(Base):
    def test_el_nombre_de_la_oferta_no_corta_una_palabra(self):
        self.iniciar()
        titulo = "Desarrollador Backend Junior Especialista en Microservicios Empresa"
        _, r = self.api("/api/oferta", {"texto": titulo + "\n" + OFERTA})
        self.assertLessEqual(len(r["oferta"]), 40)
        self.assertTrue(titulo.lower().replace(" ", "-").startswith(r["oferta"]), r["oferta"])
        self.assertIn(titulo.lower().replace(" ", "-")[len(r["oferta"]):][:1], ("-", ""), r["oferta"])

    def test_una_url_que_no_es_de_github_se_rechaza(self):
        self.iniciar()
        codigo, _ = self.api("/api/repos/agregar", {"repo": "https://ejemplo.com/ana/proyecto"})
        self.assertEqual(codigo, 400)
        codigo, _ = self.api("/api/repos/agregar", {"repo": "http://github.com.malo.com/ana/proyecto"})
        self.assertEqual(codigo, 400)
        self.assertEqual(self.api("/api/repos/agregar", {"repo": "https://github.com/ana/proyecto"})[0], 200)

    def test_borrar_el_usuario_de_github_desde_el_perfil(self):
        self.iniciar(github="ana")
        self.assertEqual(self.api("/api/estado")[1]["candidatura"]["github"], "ana")
        self.iniciar(github="")
        self.assertEqual(self.api("/api/estado")[1]["candidatura"]["github"], "")

    def test_el_segundo_servidor_en_el_mismo_puerto_falla(self):
        with self.assertRaises(OSError):
            crear_servidor(self.carpeta, self.puerto, token="x", base_programa=self.tmp)

    def test_select_y_ruta_caben_a_360_px(self):
        self.assertRegex(CSS, r"select\s*\{[^}]*min-width:\s*0")
        self.assertRegex(CSS, r"\.ruta\s*\{[^}]*max-width:\s*100%")


if __name__ == "__main__":
    unittest.main()
