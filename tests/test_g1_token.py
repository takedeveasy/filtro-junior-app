"""G1: el token de GitHub se guarda en claro en candidatura.json (diseño documentado), pero la carpeta no debe acabar en un repositorio por accidente."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import git

from filtro_junior import cli
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.plan import candidatura as cand


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class TestGitignoreDeLaCandidatura(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))
        self.carpeta = self.tmp / "mi-candidatura"

    def inicio(self):
        return ejecutar("inicio", "--no-interactivo", "--carpeta", str(self.carpeta), "--nombre", "Ana Pérez", "--formacion", "fp", "--ciudad", "Valencia")

    def test_inicio_crea_un_gitignore_con_candidatura_json(self):
        codigo, _, error = self.inicio()
        self.assertEqual(0, codigo, error)
        lineas = (self.carpeta / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("candidatura.json", lineas)

    def test_repetir_inicio_no_duplica_la_linea(self):
        self.inicio()
        self.inicio()
        lineas = (self.carpeta / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertEqual(1, lineas.count("candidatura.json"))

    def test_un_gitignore_existente_se_respeta_y_se_completa(self):
        self.carpeta.mkdir()
        (self.carpeta / ".gitignore").write_text("*.log\nnotas-privadas/\n", encoding="utf-8")
        self.inicio()
        lineas = (self.carpeta / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertEqual(["*.log", "notas-privadas/", "candidatura.json"], lineas)

    def test_guardar_con_token_tambien_lo_protege(self):
        self.carpeta.mkdir()
        c = cand.Candidatura(nombre="Ana", carpeta=self.carpeta, token_github="ghp_secreto")
        cand.guardar(c)
        self.assertIn("candidatura.json", (self.carpeta / ".gitignore").read_text(encoding="utf-8").splitlines())

    def test_git_realmente_ignora_el_archivo(self):
        git(self.tmp, "init", "-q")
        self.inicio()
        resultado = __import__("subprocess").run(["git", "-C", str(self.tmp), "check-ignore", "mi-candidatura/candidatura.json"], capture_output=True, text=True)
        self.assertEqual(0, resultado.returncode, resultado.stderr)


class TestEstaDentroDeUnRepo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def test_detecta_un_repositorio_git_por_encima_de_la_carpeta(self):
        carpeta = self.tmp / "web" / "mi-candidatura"
        carpeta.mkdir(parents=True)
        self.assertFalse(cand.en_repo_git(carpeta))
        git(self.tmp, "init", "-q")
        self.assertTrue(cand.en_repo_git(carpeta))


class TestPanelAvisaDelRepo(unittest.TestCase):
    def test_el_estado_dice_si_la_carpeta_esta_en_un_repo(self):
        from filtro_junior.panel.acciones import Acciones
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(tmp))
        carpeta = tmp / "mi-candidatura"
        cand.guardar(cand.Candidatura(nombre="Ana", carpeta=carpeta, token_github="ghp_x"))
        acciones = Acciones(carpeta, base_programa=tmp, carpeta_de_plantillas=tmp / "plantillas")
        self.assertFalse(acciones.estado()["candidatura"]["carpeta_en_git"])
        git(tmp, "init", "-q")
        self.assertTrue(acciones.estado()["candidatura"]["carpeta_en_git"])
        self.assertNotIn("ghp_x", repr(acciones.estado()))      # el token no sale nunca por /api/estado


if __name__ == "__main__":
    unittest.main()
