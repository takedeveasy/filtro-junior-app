"""Punto 6 del plan de mejoras · accesibilidad del panel: tema oscuro con buen contraste, página con estructura, avisos y plantillas con vista previa."""
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_panel import Base

from filtro_junior.informes import html as informe_html
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.oferta.encaje import EvidenciaCV

RAIZ = Path(__file__).resolve().parents[1]
PANEL = RAIZ / "src" / "filtro_junior" / "panel"
CSS = re.sub(r"/\*.*?\*/", "", (PANEL / "panel.css").read_text(encoding="utf-8"), flags=re.S)
JS = (PANEL / "panel.js").read_text(encoding="utf-8")


def _bloque(selector):
    """El contenido de la regla que empieza por `selector` (sin anidar)."""
    m = re.search(re.escape(selector) + r"\s*\{([^{}]*)\}", CSS)
    assert m, selector
    return m.group(1)


def _tokens(texto):
    return {k: v.strip() for k, v in re.findall(r"(--[a-z0-9-]+)\s*:\s*(#[0-9A-Fa-f]{6})\b", texto)}


def _luminancia(hexa):
    r, g, b = (int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contraste(a, b):
    la, lb = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# Texto sobre fondo: lo que el panel pinta de verdad (nombre del token de texto, nombre del token de fondo).
PARES_DE_TEXTO = [
    ("--tde-petroleo", "--tde-crema"), ("--tde-petroleo", "--fj-superficie"), ("--tde-petroleo", "--fj-hielo-suave"), ("--tde-petroleo", "--tde-hielo"),
    ("--fj-texto-2", "--tde-crema"), ("--fj-texto-2", "--fj-superficie"), ("--fj-texto-2", "--fj-hielo-suave"),
    ("--tde-cobalto", "--tde-crema"), ("--tde-cobalto", "--fj-superficie"),
    ("--fj-ok-texto", "--fj-ok-fondo"), ("--fj-error-texto", "--fj-error-fondo"),
    ("--tde-error", "--tde-crema"), ("--tde-ok", "--tde-crema"),
]
PARES_FIJOS = [("--fj-claro", "--fj-boton"), ("--fj-claro", "--fj-marca"), ("--fj-claro", "--fj-error-fijo"), ("--fj-claro", "--tde-tinta")]


class TemaOscuroTest(unittest.TestCase):
    def test_los_dos_bloques_oscuros_son_el_mismo(self):
        manual = _bloque(':root[data-tema="oscuro"]')
        automatico = re.search(r"@media \(prefers-color-scheme:dark\)\{\s*:root:not\(\[data-tema=\"claro\"\]\)\{([^{}]*)\}\s*\}", CSS)
        self.assertIsNotNone(automatico)
        self.assertEqual(" ".join(manual.split()), " ".join(automatico.group(1).split()))
        self.assertIn("color-scheme:dark", manual)

    def test_el_oscuro_cambia_los_tokens_de_fondo_texto_y_enlace(self):
        oscuro = _tokens(_bloque(':root[data-tema="oscuro"]'))
        for token in ("--tde-crema", "--tde-petroleo", "--tde-cobalto", "--fj-superficie", "--fj-texto-2", "--tde-error", "--tde-ok"):
            self.assertIn(token, oscuro)
        self.assertGreater(_luminancia(oscuro["--tde-petroleo"]), _luminancia(oscuro["--tde-crema"]))   # el texto es más claro que el fondo

    def test_el_texto_se_lee_en_los_dos_temas(self):
        raiz = re.search(r":root\{([^{}]*)\}", CSS).group(1)
        claro = {**_tokens((RAIZ / "src/filtro_junior/marca/colores.css").read_text(encoding="utf-8")), **_tokens(raiz)}
        oscuro = {**claro, **_tokens(_bloque(':root[data-tema="oscuro"]'))}
        for nombre, tokens in (("claro", claro), ("oscuro", oscuro)):
            for texto, fondo in PARES_DE_TEXTO:
                self.assertGreaterEqual(contraste(tokens[texto], tokens[fondo]), 4.5, f"{nombre}: {texto} sobre {fondo}")
            for texto, fondo in PARES_FIJOS:
                self.assertGreaterEqual(contraste(tokens[texto], tokens[fondo]), 4.5, f"{nombre}: {texto} sobre {fondo}")

    def test_el_coral_no_cambia_ni_aparece_en_el_oscuro(self):
        self.assertNotIn("coral", _bloque(':root[data-tema="oscuro"]'))
        usos = re.findall(r"[^{}]*\{[^{}]*var\(--tde-coral(?:-hover)?\)[^{}]*\}", CSS)
        self.assertTrue(usos)
        for regla in usos:
            self.assertRegex(regla, r"\.btn\.principal|\.wm b")

    def test_el_texto_claro_de_las_superficies_oscuras_no_depende_del_tema(self):
        # --tde-crema es el fondo de la página: si cambiara con el tema, el texto de la barra lateral y de los botones desaparecería
        self.assertNotIn("color:var(--tde-crema)", CSS)
        self.assertNotRegex(CSS, r"background:var\(--tde-petroleo\)")      # el petroleo claro del oscuro no puede ser un fondo
        self.assertNotRegex(CSS, r"\.btn\{[^}]*var\(--tde-cobalto\)")

    def test_el_tema_forzado_a_claro_gana_al_sistema(self):
        self.assertRegex(CSS, r":root:not\(\[data-tema=\"claro\"\]\)")


class PaginaTest(Base):
    def test_estructura_de_la_pagina(self):
        _, cuerpo, cab = self.pedir("GET", "/")
        html = cuerpo.decode("utf-8")
        self.assertIn('<h1 class="producto">Filtro Junior</h1>', html)
        self.assertEqual(html.count("<h1"), 1)
        self.assertRegex(html, r'<a class="saltar" href="#contenido">Saltar al contenido</a>')
        self.assertIn('<main class="wrap" id="contenido" tabindex="-1">', html)
        self.assertRegex(html, r'<label for="tema">Tema</label><select id="tema">')
        self.assertIn('<html lang="es">', html)
        # el tema se aplica antes de pintar: script propio (la política de seguridad no admite scripts en la página) antes de la hoja de estilos
        self.assertLess(html.index('src="/static/tema.js"'), html.index('href="/static/panel.css"'))
        self.assertNotRegex(html, r"<script>[^<]")
        self.assertIn("script-src 'self'", cab["Content-Security-Policy"])

    def test_el_script_del_tema_se_sirve_y_no_rompe_sin_almacenamiento(self):
        codigo, cuerpo, cab = self.pedir("GET", "/static/tema.js", token=False)
        self.assertEqual(codigo, 200)
        self.assertIn("javascript", cab["Content-Type"])
        js = cuerpo.decode("utf-8")
        self.assertIn("data-tema", js)
        self.assertRegex(js, r"try\s*\{[^}]*localStorage[^}]*\}\s*catch")

    def test_las_plantillas_de_texto_se_pueden_ver_sin_abrir_nada(self):
        codigo, r = self.api("/api/plantillas/vista?nombre=mensajes.md")
        self.assertEqual((codigo, r["nombre"], r["texto"]), (200, "mensajes.md", "MENSAJES"))
        self.assertEqual(self.abiertas, [])                     # no se abre ningún programa
        codigo, r = self.api("/api/plantillas/vista?nombre=CV-FP.docx")
        self.assertEqual(codigo, 400)
        self.assertIn("Guardar copia", r["error"])
        for malo in ("notas.exe", "../secreto", "", "mensajes.md/../x"):
            self.assertEqual(self.api(f"/api/plantillas/vista?nombre={malo}")[0], 404, malo)

    def test_la_vista_previa_pide_token_como_todo_lo_demas(self):
        self.assertEqual(self.pedir("GET", "/api/plantillas/vista?nombre=mensajes.md", token=False)[0], 403)


class ScriptDelPanelTest(unittest.TestCase):
    def test_los_avisos_se_cierran_con_un_boton_y_los_errores_no_se_van_solos(self):
        self.assertIn('"aria-label": "Cerrar el aviso"', JS)
        self.assertIn("enfocar(caja)", JS)
        # solo los «ok» tienen temporizador; el de los errores no existe
        temporizador = re.search(r'if \(tipo === "ok"\) \{(.*?)\n    \}', JS, re.S)
        self.assertIsNotNone(temporizador)
        self.assertIn("setTimeout", temporizador.group(1))
        self.assertNotRegex(JS, r'tipo !== "ok"\)\s*setTimeout')

    def test_el_foco_no_se_pierde_al_repintar_ni_al_cambiar_de_pantalla(self):
        self.assertRegex(JS, r"activo === document\.body \|\| !activo\.isConnected")
        self.assertIn('enfocar(document.querySelector("#p-" + actual + " h2"))', JS)
        self.assertIn("primeraPantalla", JS)

    def test_los_enlaces_externos_avisan_y_las_plantillas_ya_no_abren_nada(self):
        self.assertIn("se abre en otra pestaña", JS)
        self.assertNotIn('api("/api/plantillas/abrir"', JS)
        self.assertIn('"Guardar copia"', JS)
        self.assertIn('"Ver el texto"', JS)
        self.assertIn('"aria-expanded"', JS)

    def test_los_selectores_de_archivo_ocultos_tienen_nombre(self):
        for id_ in ("archivo-cv", "archivo-linkedin", "f-repo-otro"):
            self.assertRegex(JS, rf'id: "{id_}", "aria-label": ')

    @unittest.skipUnless(shutil.which("node"), "sin node no se comprueba la sintaxis")
    def test_la_sintaxis_del_javascript_es_valida(self):
        for archivo in ("panel.js", "tema.js"):
            res = subprocess.run(["node", "--check", str(PANEL / archivo)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)


class TitulosDeLosInformesTest(unittest.TestCase):
    def comprobar(self, informe):
        niveles = [int(n) for n in re.findall(r"<h([1-6])[ >]", informe_html.renderizar(informe, top=5))]
        self.assertEqual(niveles[0], 1)
        self.assertEqual(niveles.count(1), 1)
        for anterior, actual in zip(niveles, niveles[1:]):
            self.assertLessEqual(actual - anterior, 1, niveles)

    def test_un_informe_de_cv_tiene_un_h1_y_no_salta_niveles(self):
        self.comprobar(modulo_cv.analizar(Documento("Ana Pérez\nPerfil\nDesarrolladora junior con Java y SQL. " * 12, 1, "txt"), "cv.txt"))

    def test_un_informe_de_oferta_tampoco(self):
        self.comprobar(modulo_oferta.analizar("Requisitos\n- Java\n- Docker\nSe valorará\n- Redis", EvidenciaCV()))


if __name__ == "__main__":
    unittest.main()
