"""D5: la oferta avisa de la experiencia que pide aunque no diga «junior», y de las menciones que no reconoce (modo sombra: sin peso)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.modulos.oferta import menciones

CORPUS = Path(__file__).resolve().parent / "corpus" / "ofertas"


BASE = "Requisitos\n- Python\n- Git\n"


def avisos(texto):
    return modulo_oferta.analizar(texto).avisos


class TestExperienciaPedida(unittest.TestCase):
    def test_dos_anios_sin_la_palabra_junior_avisan(self):
        a = [x for x in avisos("Backend\nRequisitos\n- Java y Spring Boot\n- 2 años de experiencia en desarrollo") if "experiencia" in x]
        self.assertEqual(len(a), 1)
        self.assertIn("2 años", a[0])

    def test_un_anio_avisa_en_singular(self):
        a = [x for x in avisos("Requisitos\n- Java\n- Al menos 1 año de experiencia con Java") if "experiencia" in x]
        self.assertEqual(len(a), 1)
        self.assertIn("1 año ", a[0] + " ")
        self.assertNotIn("1 años", a[0])

    def test_no_avisa_si_la_alerta_ya_lo_dice_ni_si_no_pide_experiencia(self):
        con_alerta = avisos("Junior Java\nRequisitos\n- Java\n- 3 años de experiencia")
        self.assertEqual([x for x in con_alerta if "La oferta pide" in x], [])            # ya la cubre la señal «Junior que pide experiencia»
        self.assertEqual([x for x in avisos("Requisitos\n- Java y Spring Boot\n- Ganas de aprender") if "experiencia" in x], [])
        self.assertEqual([x for x in avisos("Requisitos\n- Java\n- 1-2 años de experiencia") if "experiencia" in x], [])

    def test_no_cambia_el_encaje(self):
        sin = modulo_oferta.analizar("Requisitos\n- Java\n- Docker")
        con = modulo_oferta.analizar("Requisitos\n- Java\n- Docker\n- 2 años de experiencia")
        self.assertEqual((sin.nota, sin.extra["encaje"]), (con.nota, con.extra["encaje"]))


class TestMencionesSinReconocer(unittest.TestCase):
    def test_lista_las_que_no_estan_en_el_diccionario(self):
        self.assertEqual(menciones.sin_reconocer("Requisitos\n- Java, Helm y Pulumi\n- Conocimientos de Docker"), ["Helm", "Pulumi"])

    def test_no_repite_ni_incluye_las_reconocidas_ni_palabras_corrientes(self):
        texto = "Requisitos\n- Java, Spring Boot, Docker y Helm\n- Se valora Helm con Kubernetes\n- Experiencia en Java, Madrid o Valencia"
        self.assertEqual(menciones.sin_reconocer(texto), ["Helm"])

    def test_aparecen_en_el_informe_sin_puntuar(self):
        sin = modulo_oferta.analizar("Requisitos\n- Java y Docker")
        con = modulo_oferta.analizar("Requisitos\n- Java y Docker\n- Helm, Pulumi")
        self.assertEqual(con.extra["menciones_sin_reconocer"], ["Helm", "Pulumi"])
        self.assertEqual(sin.extra["menciones_sin_reconocer"], [])
        self.assertTrue([a for a in con.avisos if "Helm" in a and "Pulumi" in a])
        self.assertEqual((sin.nota, sin.extra["encaje"]), (con.nota, con.extra["encaje"]))

    def test_las_ofertas_del_corpus_no_se_llenan_de_ruido(self):
        for oferta in sorted(CORPUS.glob("*.txt")):
            encontradas = menciones.sin_reconocer(oferta.read_text(encoding="utf-8"))
            with self.subTest(oferta=oferta.name):
                self.assertLessEqual(len(encontradas), 6, encontradas)

    def test_g14_palabras_de_relleno_y_paises_no_son_tecnologias_sin_reconocer(self):
        texto = ("Requisitos\n- Java, Spring, Build, Auth y Firestore\n- Conocimientos de Flexbox y Grid\n"
                 "- Equipo en Spain, Portugal, Francia, Alemania, Italia, Mexico\n- Importante: Helm")
        self.assertEqual(menciones.sin_reconocer(texto), ["Helm"])


class TestOfertaCortaYSpam(unittest.TestCase):
    def test_una_oferta_de_una_linea_avisa_y_no_cambia_el_encaje(self):
        corta = modulo_oferta.analizar("Dev / Python")
        self.assertTrue([a for a in avisos("Dev / Python") if "solo 3 palabras" in a])
        largo = BASE + "Trabajarás con un equipo de ingeniería en proyectos web de clientes. " * 3
        self.assertEqual([], [a for a in avisos(largo) if "palabras" in a])
        self.assertEqual(-1, corta.nota)

    def test_el_spam_avisa_sin_puntuar(self):
        base = BASE + "Trabajarás con un equipo de ingeniería en proyectos web de clientes. " * 3
        con = modulo_oferta.analizar(base + "GANA 5000 € al mes desde casa")
        sin = modulo_oferta.analizar(base)
        self.assertTrue([a for a in con.avisos if "reclamo" in a])
        self.assertEqual([], [a for a in sin.avisos if "reclamo" in a])
        self.assertEqual((sin.nota, sin.extra["encaje"]), (con.nota, con.extra["encaje"]))

    def test_las_ofertas_del_corpus_no_saltan(self):
        for oferta in sorted(CORPUS.glob("*.txt")):
            a = avisos(oferta.read_text(encoding="utf-8"))
            with self.subTest(oferta=oferta.name):
                self.assertEqual([], [x for x in a if "palabras:" in x or "reclamo" in x])


if __name__ == "__main__":
    unittest.main()
