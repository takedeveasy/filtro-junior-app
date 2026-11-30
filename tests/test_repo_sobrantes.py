"""E4a (D8): `filtro repo` avisa, sin puntuar, de los archivos que sobran (.DS_Store, Thumbs.db, «copia de…», «… (1)»)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import w

from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.repo import sobrantes
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

INDEX = "<html><body><h1>Mi calculadora</h1></body></html>\n"


class TestArchivosQueSobran(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def repo(self, *archivos):
        ruta = self.tmp / "calculadora"
        w(ruta, "README.md", "# calculadora\n")
        w(ruta, "index.html", INDEX)
        for a in archivos:
            w(ruta, a, "x\n")
        return cargar(str(ruta))

    def test_detecta_los_del_sistema_y_las_copias(self):
        repo = self.repo(".DS_Store", "img/Thumbs.db", "copia de index.html", "app (1).js", "notas - copia.txt", "._index.html")
        encontrados = {s["archivo"] for s in sobrantes.archivos_que_sobran(repo)}
        self.assertEqual(encontrados, {".DS_Store", "img/Thumbs.db", "copia de index.html", "app (1).js", "notas - copia.txt", "._index.html"})

    def test_un_repo_normal_no_tiene_ninguno(self):
        repo = self.repo("src/app.js", "docs/copiar-datos.md", "src/copiador.js", "src/copia_de_seguridad.py")
        self.assertEqual(sobrantes.archivos_que_sobran(repo), [])

    def test_el_informe_lo_avisa_sin_puntuar(self):
        con = modulo_repo.auditar(self.repo(".DS_Store", "copia de index.html"))
        self.assertEqual({s["archivo"] for s in con.extra["archivos_que_sobran"]}, {".DS_Store", "copia de index.html"})
        aviso = next(a for a in con.avisos if ".DS_Store" in a)
        self.assertIn("copia de index.html", aviso)
        self.assertTrue(all("sobran" not in h.id for h in con.hallazgos))        # informativo: ninguna comprobación con peso

    def test_sin_archivos_que_sobren_no_hay_aviso(self):
        informe = modulo_repo.auditar(self.repo())
        self.assertEqual(informe.extra["archivos_que_sobran"], [])
        self.assertFalse([a for a in informe.avisos if "sobran" in a])


if __name__ == "__main__":
    unittest.main()
