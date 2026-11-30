"""Ronda 5: el SQL hecho juntando texto, que ya se detecta, se muestra en los avisos del informe (sin cambiar la nota)."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import w

from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

MALO = 'class Repo { String q(String t) { return "SELECT * FROM productos WHERE nombre LIKE \'%" + t + "%\'"; } }\n'
BUENO = 'class Repo { String q() { return "SELECT * FROM productos WHERE nombre LIKE ?"; } }\n'


class TestSqlVisible(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def auditar(self, java):
        ruta = self.tmp / "inv"
        borrar_temporal(Path(ruta))
        w(ruta, "README.md", "# inv\n")
        w(ruta, "src/main/java/Repo.java", java)
        return modulo_repo.auditar(cargar(str(ruta)))

    def test_el_sql_concatenado_sale_en_los_avisos_con_su_ruta_y_en_el_markdown(self):
        informe = self.auditar(MALO)
        aviso = next(a for a in informe.avisos if "SQL" in a)
        self.assertIn("Repo.java:1", aviso)
        self.assertIn("SQL", informe_md.renderizar(informe))

    def test_con_consulta_parametrizada_no_avisa(self):
        self.assertFalse([a for a in self.auditar(BUENO).avisos if "SQL" in a])

    def test_no_cambia_la_nota(self):
        con = self.auditar(MALO)
        sin = self.auditar(BUENO)
        self.assertEqual(sin.nota, con.nota)


if __name__ == "__main__":
    unittest.main()
