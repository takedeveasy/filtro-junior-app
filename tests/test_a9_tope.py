"""A-9: un CV que afirma tecnologías que ningún repo demuestra no pasa de «Casi listo»."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.nucleo import datos
from filtro_junior.nucleo.modelo import Informe
from filtro_junior.plan import ejecucion


def informe(modulo, nota, letra, etiqueta, **extra):
    return Informe(modulo=modulo, objetivo="x", nota=nota, nota_sin_tope=nota, letra=letra, etiqueta=etiqueta, resumen="", categorias=[], hallazgos=[], extra=extra)


class TestTopeDeCoherencia(unittest.TestCase):
    def test_con_afirmaciones_sin_demostrar_el_cv_no_pasa_de_casi_listo(self):
        cv = informe("cv", 97, "A", "Listo para enviar")
        ejecucion.aplicar_tope_de_coherencia(cv, informe("coherencia", 60, "C", "Mejorable", dices_sin_demostrar=["Dices Kafka y ningún repo lo usa"]))
        self.assertEqual((cv.nota, cv.letra, cv.etiqueta), (89, "B", "Casi listo"))
        self.assertEqual(cv.nota_sin_tope, 97)
        self.assertIn(datos.coherencia()["tope_cv"], cv.avisos)

    def test_sin_afirmaciones_sin_demostrar_no_se_toca(self):
        cv = informe("cv", 97, "A", "Listo para enviar")
        ejecucion.aplicar_tope_de_coherencia(cv, informe("coherencia", 100, "A", "Coherente", dices_sin_demostrar=[]))
        self.assertEqual((cv.nota, cv.letra), (97, "A"))
        self.assertEqual(cv.avisos, [])

    def test_un_cv_por_debajo_del_tope_no_cambia(self):
        cv = informe("cv", 70, "C", "Mejorable")
        ejecucion.aplicar_tope_de_coherencia(cv, informe("coherencia", 50, "D", "x", dices_sin_demostrar=["a"]))
        self.assertEqual(cv.nota, 70)
        self.assertEqual(cv.avisos, [])


if __name__ == "__main__":
    unittest.main()
