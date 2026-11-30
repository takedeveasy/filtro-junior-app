"""A-8 (G22): `filtro linkedin export --carpeta X` guarda en `linkedin/` los CSV permitidos, como el panel, para que el plan los use."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import LINKEDIN_PROHIBIDOS, escribir_export_linkedin, zip_de_export_linkedin

from filtro_junior import cli
from filtro_junior.modulos.linkedin import lectura
from filtro_junior.modulos.repo.repo import borrar_temporal


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class TestGuardarElExportDesdeLaCli(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))
        self.carpeta = self.tmp / "mi-candidatura"
        codigo, _, error = ejecutar("inicio", "--no-interactivo", "--carpeta", str(self.carpeta), "--nombre", "Ana Pérez", "--formacion", "fp",
                                    "--ciudad", "Valencia", "--stack", "Java")
        self.assertEqual(0, codigo, error)

    def _revisar(self, export):
        codigo, _, error = ejecutar("linkedin", str(export), "--carpeta", str(self.carpeta), "--sin-informe", "--sin-red")
        self.assertEqual(0, codigo, error)

    def test_un_zip_guarda_solo_los_csv_permitidos(self):
        self._revisar(zip_de_export_linkedin(self.tmp / "export.zip"))
        guardado = self.carpeta / "linkedin"
        self.assertTrue(lectura.hay_export(guardado))
        self.assertTrue((guardado / "Profile.csv").is_file())
        for prohibido in LINKEDIN_PROHIBIDOS:
            self.assertFalse((guardado / prohibido).exists(), prohibido)
        self.assertEqual([], list(guardado.glob("*.zip")))

    def test_una_carpeta_tambien(self):
        self._revisar(escribir_export_linkedin(self.tmp / "descomprimido"))
        guardado = self.carpeta / "linkedin"
        self.assertTrue((guardado / "Skills.csv").is_file())
        for prohibido in LINKEDIN_PROHIBIDOS:
            self.assertFalse((guardado / prohibido).exists(), prohibido)

    def test_un_export_nuevo_sustituye_al_anterior(self):
        self._revisar(escribir_export_linkedin(self.tmp / "viejo"))
        self._revisar(escribir_export_linkedin(self.tmp / "nuevo", sin=("Skills.csv",)))
        self.assertFalse((self.carpeta / "linkedin" / "Skills.csv").exists())

    def test_sin_carpeta_explicita_no_se_guarda_nada(self):
        zip_ruta = zip_de_export_linkedin(self.tmp / "export.zip")
        codigo, _, error = ejecutar("linkedin", str(zip_ruta), "--sin-informe", "--sin-red")
        self.assertEqual(0, codigo, error)
        self.assertFalse(lectura.hay_export(self.carpeta / "linkedin"))


if __name__ == "__main__":
    unittest.main()
