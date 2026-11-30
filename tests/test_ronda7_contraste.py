"""Ronda 7, K116 (0.7.1): contraste del panel (WCAG 1.4.3 texto 4,5:1 y 1.4.11 componentes 3:1). Sin red."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

RAIZ = Path(__file__).resolve().parents[1] / "src" / "filtro_junior"


def luminancia(color):
    h = color.lstrip("#")
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]

    def f(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contraste(a, b):
    la, lb = sorted([luminancia(a), luminancia(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mezcla(rgba, fondo):
    """Un rgba(r,g,b,a) sobre un fondo #RRGGBB, como #RRGGBB."""
    r, g, b, a = [float(x) for x in re.findall(r"[0-9.]+", rgba)]
    h = fondo.lstrip("#")
    f = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02X%02X%02X" % tuple(round(a * c + (1 - a) * x) for c, x in zip((r, g, b), f))


class TestK116ContrasteDelPanel(unittest.TestCase):
    CSS = (RAIZ / "panel" / "panel.css").read_text(encoding="utf-8")
    MARCA = (RAIZ / "marca" / "colores.css").read_text(encoding="utf-8")

    def valor(self, nombre, bloque):
        m = re.search(r"--" + re.escape(nombre) + r":\s*([^;]+);", bloque)
        self.assertIsNotNone(m, nombre)
        return m.group(1).strip()

    def bloques(self):
        claro = self.CSS.split(':root[data-tema=')[0]
        oscuro = re.search(r':root\[data-tema="oscuro"\]\{(.*?)\n\}', self.CSS, re.S).group(1)
        return claro, oscuro

    def test_el_marcador_se_lee_en_los_dos_temas(self):
        claro, oscuro = self.bloques()
        self.assertGreaterEqual(contraste(self.valor("fj-placeholder", claro), self.valor("fj-superficie", claro)), 4.5)
        self.assertGreaterEqual(contraste(self.valor("fj-placeholder", oscuro), self.valor("fj-superficie", oscuro)), 4.5)
        self.assertIn("color:var(--fj-placeholder)", self.CSS)

    def test_el_tema_oscuro_del_sistema_repite_los_mismos_valores(self):
        """El tema oscuro está dos veces (forzado a mano y por prefers-color-scheme): no pueden diferir."""
        for nombre in ("fj-placeholder", "fj-error-borde"):
            self.assertEqual(len(re.findall("--" + nombre + ":", self.CSS)), 3, nombre)      # claro + dos oscuros

    def test_el_texto_del_boton_coral_llega_a_4_5_tambien_con_el_raton_encima(self):
        claro, _ = self.bloques()
        tinta = self.valor("fj-tinta-boton", claro)
        self.assertGreaterEqual(contraste(tinta, self.valor("tde-coral", self.MARCA)), 4.5)
        self.assertGreaterEqual(contraste(tinta, self.valor("tde-coral-hover", claro)), 4.5)
        self.assertEqual(self.CSS.count("color:var(--fj-tinta-boton)"), 2)      # reposo y :hover

    def test_el_borde_del_aviso_de_error_se_ve_en_oscuro(self):
        _, oscuro = self.bloques()
        fondo = self.valor("fj-error-fondo", oscuro)
        borde = mezcla(self.valor("fj-error-borde", oscuro), fondo)
        self.assertGreaterEqual(contraste(borde, fondo), 3.0)
        self.assertIn("border-color:var(--fj-error-borde)", self.CSS)


if __name__ == "__main__":
    unittest.main()
