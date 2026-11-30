"""Frases vacías aprendidas (3.6): las saca el entrenamiento del propio modelo y LinkedIn las enseña sin tocar la nota."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import escribir_export_linkedin

from filtro_junior.modulos import linkedin as modulo_linkedin
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo import clasificador


class TestFrasesDelModelo(unittest.TestCase):
    def test_titular_y_acerca_tienen_su_lista(self):
        for tipo in ("titular", "acerca"):
            with self.subTest(tipo):
                frases = clasificador._frases(tipo)
                self.assertGreaterEqual(len(frases), 10)
                self.assertTrue(all(2 <= len(f.split()) <= 3 for f in frases))

    def test_encuentra_y_une_las_que_se_pisan(self):
        frases = clasificador.frases_que_restan("titular", "Desarrollador junior | Open to work | Busco nuevos retos")
        self.assertIn("open to work", frases)
        self.assertIn("busco nuevos retos", frases)

    def test_un_titular_concreto_no_tiene_ninguna(self):
        self.assertEqual([], clasificador.frases_que_restan("titular", "Backend junior · Java y Spring Boot · API de reservas con 24 tests y CI"))

    def test_no_resta_si_detras_viene_una_tecnologia_una_cifra_o_un_nombre_propio(self):
        for tipo, texto in (("acerca", "Me encanta resolver problemas con Python y SQL."),
                            ("titular", "Junior backend | Busco nuevos retos técnicos en Java y Spring Boot"),
                            ("acerca", "Desarrollo profesional de 3 apps Android publicadas."),
                            ("acerca", "Hice mis prácticas de desarrollo profesional en Ejemplosoft."),
                            ("acerca", "Me gusta resolver problemas reales de 200 usuarios.")):
            with self.subTest(texto):
                self.assertEqual([], clasificador.frases_que_restan(tipo, texto))

    def test_sigue_restando_sin_nada_concreto_detras_aunque_vaya_en_mayusculas(self):
        self.assertEqual(["persona proactiva", "ganas de aprender", "resolver problemas"],
                         clasificador.frases_que_restan("acerca", "Persona proactiva con ganas de aprender y resolver problemas y trabajar en equipo."))
        self.assertEqual(["busco nuevos retos"], clasificador.frases_que_restan("titular", "Busco Nuevos Retos Profesionales"))
        self.assertEqual(["new challenges"], clasificador.frases_que_restan("acerca", "Looking for new challenges I can grow with."))

    def test_la_frase_sale_con_sus_tildes(self):
        self.assertEqual(["búsqueda activa de empleo"], clasificador.frases_que_restan("titular", "Junior | En búsqueda activa de empleo"))

    def test_sin_modelo_no_hay_frases(self):
        self.assertEqual([], clasificador.frases_que_restan("readme", "Busco nuevos retos"))


class TestEnLinkedIn(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def test_salen_en_extra_y_no_mueven_la_nota(self):
        perfil = "First Name,Last Name,Headline,Summary\nAna,Ruiz,\"Desarrolladora junior | Busco nuevos retos\",\"Soy una persona proactiva con ganas de crecer profesionalmente.\"\n"
        informe = modulo_linkedin.analizar_ruta(escribir_export_linkedin(self.tmp / "e", sustituye={"Profile.csv": perfil}))
        frases = informe.extra["frases_que_restan"]
        self.assertIn("busco nuevos retos", frases["titular"])
        self.assertIn("crecer profesionalmente", frases["acerca"])
        nota = informe.nota
        informe.extra.pop("frases_que_restan")
        self.assertEqual(nota, informe.nota)


if __name__ == "__main__":
    unittest.main()
