"""Las copias temporales de un repo clonado se borran del todo, también en Windows (git deja los packs de .git en solo lectura)."""
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import good_repo

from filtro_junior.modulos.repo.repo import borrar_temporal, clonar


class TestBorrarTemporal(unittest.TestCase):
    def test_borra_archivos_de_solo_lectura(self):
        tmp = Path(tempfile.mkdtemp(prefix="filtro-prueba-"))
        archivo = tmp / "repo" / ".git" / "objects" / "pack" / "pack-1.pack"
        archivo.parent.mkdir(parents=True)
        archivo.write_bytes(b"x")
        os.chmod(archivo, stat.S_IREAD)
        borrar_temporal(tmp)
        self.assertFalse(tmp.exists())

    def test_un_clon_real_no_deja_rastro(self):
        with tempfile.TemporaryDirectory() as d:
            origen = Path(d, "origen")
            origen.mkdir()
            good_repo(origen)
            copia = clonar(str(origen))
            self.assertTrue((copia / ".git").is_dir())
            borrar_temporal(copia.parent)
            self.assertFalse(copia.parent.exists())

    def test_una_carpeta_que_no_existe_no_falla(self):
        borrar_temporal(Path(tempfile.gettempdir(), "filtro-no-existe-nunca"))


if __name__ == "__main__":
    unittest.main()
