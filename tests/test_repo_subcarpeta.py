"""A4: `filtro repo <subcarpeta>` analiza solo esa carpeta y su historial, no todo el monorepo."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.repo import repo as modulo_repo


def git(carpeta, *args):
    subprocess.run(["git", "-C", str(carpeta), "-c", "user.name=t", "-c", "user.email=t@t.t", *args], check=True, capture_output=True)


class TestSubcarpeta(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.raiz = Path(self._tmp.name)
        git(self.raiz, "init", "-q")
        for carpeta, archivo in (("apps/web", "package.json"), ("apps/api", "pyproject.toml")):
            (self.raiz / carpeta).mkdir(parents=True)
            (self.raiz / carpeta / archivo).write_text("{}\n" if archivo.endswith("json") else "[project]\nname='x'\n", encoding="utf-8")
            (self.raiz / carpeta / "main.txt").write_text("hola\n", encoding="utf-8")
            git(self.raiz, "add", ".")
            git(self.raiz, "commit", "-q", "-m", "añade " + carpeta)

    def test_una_subcarpeta_solo_ve_sus_archivos_y_sus_commits(self):
        r = modulo_repo.cargar(str(self.raiz / "apps" / "web"))
        self.assertEqual(["main.txt", "package.json"], r.archivos)
        self.assertEqual(["añade apps/web"], [c.asunto for c in r.commits])
        self.assertEqual("web", r.nombre)

    def test_la_raiz_sigue_viendo_todo(self):
        r = modulo_repo.cargar(str(self.raiz))
        self.assertIn("apps/api/pyproject.toml", r.archivos)
        self.assertEqual(2, len(r.commits))
        self.assertIn("apps/web/", r.carpetas_proyecto)

    def test_el_historial_de_secretos_se_limita_a_la_subcarpeta(self):
        (self.raiz / "apps" / "api" / ".env").write_text("SECRET_KEY=abc123abc123abc123\n", encoding="utf-8")
        git(self.raiz, "add", "-f", ".")
        git(self.raiz, "commit", "-q", "-m", "env")
        git(self.raiz, "rm", "-q", "--cached", "apps/api/.env")
        git(self.raiz, "commit", "-q", "-m", "quita env")
        web = modulo_repo.cargar(str(self.raiz / "apps" / "web"))
        api = modulo_repo.cargar(str(self.raiz / "apps" / "api"))
        self.assertNotIn("apps/api/.env", (web.git("log", "--all", "--format=", "--name-only", "--relative", "--", ".") or ""))
        self.assertIn(".env", (api.git("log", "--all", "--format=", "--name-only", "--relative", "--", ".") or ""))


if __name__ == "__main__":
    unittest.main()
