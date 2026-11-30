"""La huella de notas (scripts/huella.py): ninguna nota cambia salvo en una tarea de activación aprobada.

Si falla fuera de una activación, el código está mal, no la huella: no se regenera para hacer pasar el test."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import huella


class TestHuella(unittest.TestCase):
    def test_las_notas_no_han_cambiado(self):
        esperado = huella.json.loads(huella.DESTINO.read_text(encoding="utf-8"))
        actual = huella.json.loads(huella.serializar(huella.calcular()))
        self.assertEqual([], huella.diferencias(esperado, actual))


if __name__ == "__main__":
    unittest.main()
