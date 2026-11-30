"""A-3 · Repo: la demo y las capturas se comprueban (hallazgo G5 de la sexta ronda).

Un enlace a `example.com`, a una URL de plantilla (`tu-`/`mi-`) o a una release sin comprobar no es una «demo desplegada»; un PNG de
3 bytes o de color liso no es una captura; sin `--online` la demo solo es «posible» (0,5)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ayudas import resultado
from fixtures import captura_real, commit, git, png, w, wb

from filtro_junior import red
from filtro_junior.modulos import entrevista as modulo_entrevista
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.repo.repo import cargar

MOVIL = "# NotasApp\n\nApp Android para tomar notas rápidas.\n\n## Tecnologías\n\nKotlin, Jetpack Compose.\n"


def web(d, extra=""):
    w(d, "README.md", "# Tienda\n\nTienda online con React para vender camisetas a mano.\n\n" + extra + "\n")
    w(d, "package.json", '{"name":"tienda","dependencies":{"react":"18.0.0"}}')


def movil(d, extra=""):
    w(d, "README.md", MOVIL + extra + "\n")
    w(d, "app/src/main/AndroidManifest.xml", "<manifest/>")
    w(d, "app/build.gradle.kts", 'plugins { id("com.android.application") }\n')
    w(d, "app/src/main/java/App.kt", "class App")


def png_con_relleno(ancho, alto, color, relleno=3000):
    """Un PNG liso de un solo color al que se añade un trozo de texto para que pese más de 2 KB (así solo lo delata el color)."""
    import struct
    import zlib
    base = png(ancho, alto, lambda x, y: color)
    texto = b"Comment\x00" + b"x" * relleno
    trozo = struct.pack(">I", len(texto)) + b"tEXt" + texto + struct.pack(">I", zlib.crc32(b"tEXt" + texto) & 0xFFFFFFFF)
    fin = base.rfind(b"\x00\x00\x00\x00IEND")
    return base[:fin] + trozo + base[fin:]


class DemoInventadaTest(unittest.TestCase):
    def demo(self, preparar, extra, **atributos):
        with tempfile.TemporaryDirectory() as d:
            preparar(d, extra)
            return resultado(d, "demo", **atributos)[0]

    def test_un_dominio_de_ejemplo_no_es_una_demo(self):
        for url in ("https://example.com", "https://www.example.org/app", "https://demo.example.net", "http://example.com/tienda"):
            with self.subTest(url):
                h = self.demo(web, f"**Demo:** {url}")
                self.assertLess(h.fraccion, 0.5, h.detalle)
                self.assertNotIn(url, " ".join(h.evidencia))

    def test_una_url_de_plantilla_no_es_una_demo(self):
        for url in ("https://tu-usuario.vercel.app", "https://mi-tienda.onrender.com", "https://tu-usuario.github.io/mi-proyecto"):
            with self.subTest(url):
                h = self.demo(web, f"**Demo:** {url}")
                self.assertLess(h.fraccion, 0.5, h.detalle)

    def test_una_url_de_plantilla_no_vale_ni_con_online(self):
        with mock.patch.object(red, "probe", return_value="ok") as probe:
            h = self.demo(web, "**Demo:** https://tu-usuario.vercel.app", online=True)
        self.assertLess(h.fraccion, 0.5)
        probe.assert_not_called()

    def test_una_release_de_plantilla_no_es_la_demo_de_una_app(self):
        h = self.demo(movil, "**Descarga:** [APK v1.0](https://github.com/tu-usuario/tu-app/releases)")
        self.assertEqual(h.fraccion, 0)

    def test_un_enlace_a_example_no_es_el_notebook_publicado(self):
        def datos(d, extra):
            w(d, "README.md", "# Ventas\n\nAnálisis de ventas con pandas.\n\n## Tecnologías\n\nPython, pandas, Jupyter.\n\n" + extra + "\n")
            w(d, "requirements.txt", "pandas\nscikit-learn\njupyter\n")
            w(d, "notebooks/analisis.ipynb", '{"cells":[]}')
        h = self.demo(datos, "Notebook: https://example.com/colab.research.google.com/ventas/analisis")
        self.assertEqual(h.fraccion, 0)


class DemoSinComprobarTest(unittest.TestCase):
    def demo(self, preparar, extra, **atributos):
        with tempfile.TemporaryDirectory() as d:
            preparar(d, extra)
            return resultado(d, "demo", **atributos)[0]

    def test_sin_online_una_demo_es_solo_posible(self):
        h = self.demo(web, "Demo: https://reservas.vercel.app")
        self.assertEqual(h.fraccion, 0.5)
        self.assertEqual(h.estado, "parcial")
        self.assertIn("--online", h.detalle + h.como)

    def test_un_enlace_de_markdown_mal_cerrado_no_rompe_la_comprobacion(self):
        h = self.demo(web, "**Live demo:** [https://reservas.vercel.app](https://reservas.vercel.app)")
        self.assertEqual(h.fraccion, 0.5)

    def test_con_online_una_demo_que_responde_vale_entera(self):
        with mock.patch.object(red, "probe", return_value="ok"):
            self.assertEqual(self.demo(web, "Demo: https://reservas.vercel.app", online=True).fraccion, 1)

    def test_sin_online_una_release_es_solo_posible(self):
        h = self.demo(movil, "**Descarga:** https://github.com/ana/notasapp/releases")
        self.assertEqual(h.fraccion, 0.5)

    def test_con_online_se_sondea_la_release(self):
        with mock.patch.object(red, "probe", return_value="ok") as probe:
            self.assertEqual(self.demo(movil, "**Descarga:** https://github.com/ana/notasapp/releases", online=True).fraccion, 1)
        probe.assert_called_once_with("https://github.com/ana/notasapp/releases")
        with mock.patch.object(red, "probe", return_value="HTTP 404"):
            self.assertEqual(self.demo(movil, "**Descarga:** https://github.com/ana/notasapp/releases", online=True).fraccion, 0.2)

    def test_la_posible_demo_generica_tambien_queda_en_posible(self):
        h = self.demo(web, "Demo en vivo: https://tienda-camisetas.es")
        self.assertEqual(h.fraccion, 0.5)

    def test_la_coherencia_y_la_entrevista_no_dan_la_demo_por_demostrada(self):
        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-q")
            web(d, "Demo: https://reservas.vercel.app")
            commit(d, "init", "2026-10-01T10:00:00")
            repo = cargar(d)
            informe = modulo_repo.auditar(repo)
            perfil = perfil_de(repo, informe, d)
            self.assertFalse(perfil.demo)
            entrevista = modulo_entrevista.analizar(repo, informe, perfil)
            volcado = json.dumps(entrevista.extra, ensure_ascii=False)
            self.assertNotIn("Está desplegado", volcado)      # la frase que afirma la demo en el pitch
            self.assertNotIn("Hay un notebook publicado", volcado)
            self.assertNotIn("Se puede instalar el APK", volcado)

    def test_la_entrevista_si_afirma_la_demo_comprobada(self):
        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-q")
            web(d, "Demo: https://reservas.vercel.app")
            commit(d, "init", "2026-10-01T10:00:00")
            repo = cargar(d)
            repo.online = True
            with mock.patch.object(red, "probe", return_value="ok"):
                informe = modulo_repo.auditar(repo)
            perfil = perfil_de(repo, informe, d)
            self.assertTrue(perfil.demo)
            volcado = json.dumps(modulo_entrevista.analizar(repo, informe, perfil).extra, ensure_ascii=False)
            self.assertIn("reservas.vercel.app", volcado)


class DespliegueInventadoTest(unittest.TestCase):
    def test_un_enlace_de_plantilla_no_cuenta_como_demo_publicada_en_el_despliegue(self):
        with tempfile.TemporaryDirectory() as d:
            web(d, "**Demo:** https://tu-usuario.vercel.app")
            self.assertEqual(resultado(d, "despliegue")[0].fraccion, 0)
            web(d, "**Demo:** https://reservas.vercel.app")
            self.assertEqual(resultado(d, "despliegue")[0].fraccion, 0.6)


class CapturasFalsasTest(unittest.TestCase):
    def capturas(self, imagenes, extra=""):
        """imagenes: {ruta: bytes}; el README enlaza todas."""
        with tempfile.TemporaryDirectory() as d:
            web(d, "\n".join(f"![x]({ruta})" for ruta in imagenes) + "\n" + extra)
            for ruta, datos in imagenes.items():
                wb(d, ruta, datos)
            return resultado(d, "capturas")[0]

    def test_una_captura_real_cuenta(self):
        self.assertEqual(self.capturas({"docs/panel.png": captura_real()}).fraccion, 1)

    def test_un_png_de_tres_bytes_no_cuenta(self):
        self.assertEqual(self.capturas({"docs/panel.png": b"png"}).fraccion, 0)

    def test_un_png_de_color_liso_de_64x64_no_cuenta(self):
        self.assertEqual(self.capturas({"docs/panel.png": png(64, 64, lambda x, y: (200, 30, 30))}).fraccion, 0)

    def test_un_png_de_un_solo_color_no_cuenta_aunque_pese(self):
        datos = png_con_relleno(64, 64, (10, 20, 30))
        self.assertGreater(len(datos), 2048)
        self.assertEqual(self.capturas({"docs/panel.png": datos}).fraccion, 0)

    def test_una_imagen_de_menos_de_2_kb_no_cuenta(self):
        pequena = png(8, 8, lambda x, y: (x * 30, y * 30, 5))
        self.assertLess(len(pequena), 2048)
        self.assertEqual(self.capturas({"docs/panel.png": pequena}).fraccion, 0)
        self.assertEqual(self.capturas({"docs/demo.gif": b"GIF89a" + b"\x00" * 100}).fraccion, 0)

    def test_basta_con_una_buena_entre_varias_falsas(self):
        h = self.capturas({"docs/a.png": b"png", "docs/b.png": captura_real()})
        self.assertEqual(h.fraccion, 1)
        self.assertIn("1 imagen", h.detalle)

    def test_una_imagen_remota_no_se_puede_juzgar_y_cuenta(self):
        with tempfile.TemporaryDirectory() as d:
            web(d, "![Panel](https://raw.githubusercontent.com/ana/tienda/main/docs/panel.png)")
            self.assertEqual(resultado(d, "capturas")[0].fraccion, 1)

    def test_un_svg_pequeno_cuenta(self):
        self.assertEqual(self.capturas({"docs/arq.svg": b"<svg xmlns='http://www.w3.org/2000/svg'><rect width='9' height='9'/></svg>"}).fraccion, 1)

    def test_las_imagenes_sueltas_falsas_tampoco_cuentan_como_no_mostradas(self):
        with tempfile.TemporaryDirectory() as d:
            web(d, "")
            wb(d, "docs/panel.png", b"png")
            self.assertEqual(resultado(d, "capturas")[0].fraccion, 0)
            wb(d, "docs/panel.png", captura_real())
            self.assertEqual(resultado(d, "capturas")[0].fraccion, 0.4)


if __name__ == "__main__":
    unittest.main()
