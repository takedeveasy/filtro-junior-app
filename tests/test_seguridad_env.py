"""Una clave vacía en un .env no convierte la línea siguiente en un secreto (el patrón no debe cruzar el salto de línea)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.repo import seguridad


class TestAsignacionEnUnaLinea(unittest.TestCase):
    def test_clave_vacia_no_toma_la_linea_siguiente(self):
        self.assertFalse(seguridad._texto_sensible("APP_KEY=\nAPP_DEBUG=true\n"))
        self.assertFalse(seguridad._texto_sensible("APP_KEY=   \n\nAPP_URL=http://localhost\n"))
        self.assertFalse(seguridad._texto_sensible("//registry.npmjs.org/:_authToken=\nalways-auth=true\n"))

    def test_una_clave_con_valor_sigue_contando(self):
        self.assertTrue(seguridad._texto_sensible("APP_KEY=base64:Zx8kQ2mVn4Lr7Tp1Wy6Hs3Jd9Fb5Gc0A\nAPP_DEBUG=true\n"))
        self.assertTrue(seguridad._texto_sensible("  export API_TOKEN = 'Qm7xR2vK9pL4sT8w'\n"))
        self.assertTrue(seguridad._texto_sensible("//registry.npmjs.org/:_authToken=Qm7xR2vK9pL4sT8w\n"))


if __name__ == "__main__":
    unittest.main()
