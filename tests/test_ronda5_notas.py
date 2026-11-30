"""Quinta ronda (F1, F4, F6): arreglos aprobados por takedeveasy el 5-11-2026 que mueven notas."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import escribir_export_linkedin, w

from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos import linkedin as modulo_linkedin
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.codigo import resumen
from filtro_junior.modulos.cv import lectura
from filtro_junior.modulos.oferta import menciones, requisitos
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

RELLENO = "Me gusta programar en Python y aprender cada día. Trabajo en equipo y escucho con atención. " * 4


def _acerca(tmp: Path, resumen: str):
    export = modulo_linkedin.leer(escribir_export_linkedin(tmp, sustituye={"Profile.csv": f"First Name,Summary\nAna,\"{resumen}\"\n"}))
    informe = modulo_linkedin.analizar(export)
    return next(h for h in informe.hallazgos if h.id == "linkedin.acerca-de")


class TestF1AcercaDe(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def test_cifras_con_personas_y_milisegundos_cuentan(self):
        for n, cifra in enumerate(("La usan 40 personas cada semana.", "Bajé la respuesta a 120 ms.", "Atiende 300 peticiones por minuto.")):
            h = _acerca(self.tmp / str(n), f"{RELLENO} Mi proyecto es una web. {cifra}")
            self.assertEqual(h.estado, "ok", f"{cifra}: {h.detalle}")

    def test_construi_x_con_una_tecnologia_es_un_proyecto(self):
        h = _acerca(self.tmp / "c", f"{RELLENO} Construí un gestor de reservas con Django y PostgreSQL que usan 40 personas.")
        self.assertEqual(h.estado, "ok", h.detalle)

    def test_construi_algo_sin_tecnologia_no_es_un_proyecto(self):
        h = _acerca(self.tmp / "s", f"{RELLENO} Desarrollé mis habilidades con mucha paciencia. Lo usan 40 personas.")
        self.assertIn("proyecto", h.detalle)


class TestF6Repo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def test_sin_ci_no_se_cobra_dos_veces(self):
        w(self.tmp, "app.py", "def suma(a, b):\n    return a + b\n")
        estados = {h.id: h.estado for h in modulo_repo.auditar(cargar(str(self.tmp))).hallazgos}
        self.assertEqual("falla", estados["repo.ci"])
        self.assertEqual("no-aplica", estados["repo.ci-tests"])

    def test_el_json_cuenta_los_mismos_casos_que_el_texto(self):
        w(self.tmp, "app.py", "def suma(a, b):\n    return a + b\n")
        w(self.tmp, "tests/test_app.py", "import pytest\nfrom app import suma\n\n"
                                         "@pytest.mark.parametrize('a,b', [(1, 2), (2, 3), (3, 4), (4, 5)])\n"
                                         "def test_suma(a, b):\n    assert suma(a, b) == a + b\n")
        repo = cargar(str(self.tmp))
        texto = next(h for h in modulo_repo.auditar(repo).hallazgos if h.id == "repo.tests").detalle
        tests = resumen.analizar(repo)["tests"]
        self.assertIn("4 casos", texto)
        self.assertEqual(4, tests["casos"])
        self.assertEqual(1, tests["funciones_de_test"])


class TestF6Ofertas(unittest.TestCase):
    def test_lo_que_la_oferta_descarta_no_es_un_requisito(self):
        oferta = "Requisitos:\n- Kotlin (no Java)\n- No buscamos perfiles PHP\n- TypeScript, no Python\n"
        self.assertEqual(["Kotlin", "TypeScript"], sorted(r.tecnologia for r in requisitos.clasificar(oferta)))

    def test_no_solo_no_es_una_negacion(self):
        tecnologias = [r.tecnologia for r in requisitos.clasificar("Requisitos:\n- No solo Java: también Kotlin\n")]
        self.assertIn("Java", tecnologias)

    def test_elixir_y_trpc_salen_entre_las_menciones_sin_reconocer(self):
        oferta = "Requisitos:\n- Experiencia con Elixir y Phoenix\n- API con tRPC y TypeScript\n"
        self.assertEqual(["Elixir", "Phoenix", "tRPC"], menciones.sin_reconocer(oferta))

    def test_las_palabras_de_la_oferta_no_son_menciones(self):
        self.assertEqual([], menciones.sin_reconocer("Stack: Java, Spring Boot.\nDesarrollo de APIs con Java para Clientes del sector banca.\n"))


class _Lector:
    """Un lector de pypdf mínimo: una página con una imagen de ancho × alto píxeles."""
    class _Nodo(dict):
        def get_object(self):
            return self

    def __init__(self, ancho, alto):
        imagen = self._Nodo({"/Subtype": "/Image", "/Width": ancho, "/Height": alto})
        self.pages = [self._Nodo({"/Resources": self._Nodo({"/XObject": self._Nodo({"/Im0": imagen})})})]


class TestF6Foto(unittest.TestCase):
    def test_una_foto_en_el_docx_se_detecta_y_un_icono_no(self):
        self.assertTrue(lectura.foto_en_docx('<w:drawing><wp:extent cx="1080000" cy="1350000"/></w:drawing>'))
        self.assertFalse(lectura.foto_en_docx('<w:drawing><wp:extent cx="180000" cy="180000"/></w:drawing>'))     # icono de 0,5 cm
        self.assertFalse(lectura.foto_en_docx('<w:drawing><wp:extent cx="5400000" cy="360000"/></w:drawing>'))    # una línea o un banner

    def test_una_foto_en_el_pdf_se_detecta_y_un_icono_no(self):
        self.assertTrue(lectura.foto_en_pdf(_Lector(300, 400)))
        self.assertFalse(lectura.foto_en_pdf(_Lector(32, 32)))
        self.assertFalse(lectura.foto_en_pdf(object()))     # un PDF raro: sin foto, sin error

    def test_la_foto_es_un_aviso_y_no_cambia_la_nota(self):
        texto = "Ana Pérez\nDesarrolladora backend junior\n\nProyectos\n- Turnos: API con Java y Spring Boot, 12 tests.\n" * 3
        sin = modulo_cv.analizar(lectura.Documento(texto, 1, "docx"), "cv.docx")
        con = modulo_cv.analizar(lectura.Documento(texto, 1, "docx", foto=True), "cv.docx")
        self.assertEqual(sin.nota, con.nota)
        self.assertTrue(any("foto" in a for a in con.avisos))
        self.assertFalse(any("foto" in a for a in sin.avisos))
        self.assertTrue(con.extra["foto"])


if __name__ == "__main__":
    unittest.main()


class Prueba26MenosRuido(unittest.TestCase):
    def test_una_linea_sin_relacion_con_programar_no_pide_tecnologia(self):
        from filtro_junior.nucleo import vinetas
        v = vinetas.analizar("En este trabajo ejercí como barista haciendo café y limpiando el local y también como cajero.")
        self.assertNotIn("Nombra la tecnología con la que lo hiciste.", vinetas.falta_visible(v))
        self.assertNotIn("tecnología", vinetas.propuesta(v))

    def test_una_linea_de_programacion_sigue_pidiendo_tecnologia(self):
        from filtro_junior.nucleo import vinetas
        v = vinetas.analizar("Desarrollé una aplicación web de reservas para un club deportivo.")
        self.assertIn("Nombra la tecnología con la que lo hiciste.", vinetas.falta_visible(v))
