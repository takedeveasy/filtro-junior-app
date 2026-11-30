"""Las fechas de `git log --date=iso-strict` en UTC terminan en «Z», que Python 3.9 y 3.10 no leen con `fromisoformat`: sin arreglo,
el repo se quedaba sin historial y cambiaba la nota (la CI con 3.9 en runners en UTC lo destapó)."""
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos.repo import repo as modulo_repo
from filtro_junior.modulos.repo.repo import borrar_temporal


class TestFechaGit(unittest.TestCase):
    def test_z_es_utc(self):
        self.assertEqual(datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc), modulo_repo.fecha_git("2026-01-01T10:00:00Z"))

    def test_con_desfase(self):
        self.assertEqual(timedelta(hours=1), modulo_repo.fecha_git("2026-01-01T10:00:00+01:00").utcoffset())

    def test_basura(self):
        self.assertIsNone(modulo_repo.fecha_git("ayer"))
        self.assertIsNone(modulo_repo.fecha_git(""))


class TestCommitsEnUTC(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def test_un_commit_en_utc_se_lee(self):
        entorno = {**os.environ, "GIT_AUTHOR_NAME": "Ana", "GIT_AUTHOR_EMAIL": "ana@ejemplo.es", "GIT_COMMITTER_NAME": "Ana",
                   "GIT_COMMITTER_EMAIL": "ana@ejemplo.es", "GIT_AUTHOR_DATE": "2026-01-01T10:00:00+00:00",
                   "GIT_COMMITTER_DATE": "2026-01-01T10:00:00+00:00"}
        (self.tmp / "README.md").write_text("# x\n", encoding="utf-8")
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "primero"]):
            subprocess.run(["git", *args], cwd=self.tmp, env=entorno, capture_output=True, check=True)
        commits = modulo_repo._leer_commits(self.tmp)
        self.assertEqual(["primero"], [c.asunto for c in commits])
        self.assertEqual(datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc), commits[0].fecha)


if __name__ == "__main__":
    unittest.main()
