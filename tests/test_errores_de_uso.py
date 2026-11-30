"""G-12 (G30): errores de uso con un mensaje claro y el código 2; ninguna nota cambia."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from filtro_junior import cli
from filtro_junior.modulos.profundo import prompt as modulo_prompt
from filtro_junior.modulos.profundo import respuesta
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.plan import ejecucion


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class TestErroresDeUso(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def test_un_cv_vacio_da_codigo_2_como_una_oferta_vacia(self):
        vacio = self.tmp / "cv.txt"
        vacio.write_text("  \n\n", encoding="utf-8")
        codigo, _, error = ejecutar("cv", str(vacio), "--sin-informe")
        self.assertEqual(2, codigo)
        self.assertIn("vacío", error)

    def test_linkedin_valida_el_export_antes_de_revisar_los_repos(self):
        repo = self.tmp / "repo"
        repo.mkdir()
        with mock.patch.object(ejecucion, "revisar_repos") as revisar:
            codigo, _, error = ejecutar("linkedin", str(self.tmp / "no-existe.zip"), "--repo", str(repo), "--sin-informe")
        self.assertEqual(2, codigo, error)
        revisar.assert_not_called()

    def test_la_respuesta_de_la_ia_dice_si_falla_el_json_o_el_esquema(self):
        with self.assertRaises(respuesta.ErrorRespuesta) as cm:
            respuesta.leer('{"puntos_fuertes": ["a", ', "cv")
        self.assertIn("no es un JSON válido", str(cm.exception))
        self.assertIn("pega solo el bloque JSON", str(cm.exception))
        with self.assertRaises(respuesta.ErrorRespuesta) as cm:
            respuesta.leer('{"hola": 1}', "cv")
        self.assertIn("campos", str(cm.exception))
        self.assertNotIn("hola", str(cm.exception))      # no se vuelca lo que ha pegado
        self.assertIn("pega solo el bloque JSON", str(cm.exception))

    def test_repetir_inicio_con_otro_stack_avisa_del_que_se_reemplaza(self):
        carpeta = self.tmp / "mi-candidatura"
        base = ["inicio", "--no-interactivo", "--carpeta", str(carpeta), "--nombre", "Lucía Ramos", "--formacion", "fp", "--ciudad", "Valencia"]
        self.assertEqual(0, ejecutar(*base, "--stack", "Java,Spring Boot")[0])
        codigo, salida, _ = ejecutar(*base, "--stack", "Python")
        self.assertEqual(0, codigo)
        self.assertIn("Java, Spring Boot", salida)
        self.assertIn("reemplaza", salida)
        _, salida, _ = ejecutar(*base, "--stack", "Python")      # el mismo stack: nada que avisar
        self.assertNotIn("reemplaza", salida)

    def test_el_prompt_de_repo_sin_readme_dice_sin_datos(self):
        texto = modulo_prompt.material_repo("demo", "   ", ["Una función larga."])
        self.assertIn("README:\n(sin datos)", texto)


if __name__ == "__main__":
    unittest.main()
