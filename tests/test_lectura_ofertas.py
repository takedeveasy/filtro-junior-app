"""Punto 2 del plan de mejoras · lectura de ofertas: «X o Y», años de la empresa y puestos que no son de desarrollo."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.modulos import oferta as modulo_oferta
from filtro_junior.modulos.buscador import motor
from filtro_junior.modulos.oferta import senales
from filtro_junior.modulos.oferta.encaje import EvidenciaCV
from filtro_junior.modulos.oferta.requisitos import clasificar

AHORA = datetime(2026, 10, 27, tzinfo=timezone.utc)


def _por_nombre(texto):
    return {r.tecnologia: r for r in clasificar(texto)}


class AlternativasTest(unittest.TestCase):
    def test_x_o_y_es_un_solo_requisito(self):
        r = _por_nombre("Requisitos\n- Experiencia con Java, Kotlin o Python\n- Git")
        self.assertEqual(set(r), {"Java", "Git"})
        self.assertEqual(r["Java"].alternativas, ["Kotlin", "Python"])

    def test_una_lista_con_y_no_son_alternativas(self):
        r = _por_nombre("Requisitos\n- Java, Python y Go\n- HTML y CSS")
        self.assertTrue(all(not x.alternativas for x in r.values()))
        self.assertIn("Python", r)

    def test_java_o_javascript_son_dos_tecnologias(self):
        r = _por_nombre("Requisitos\n- Java o JavaScript")
        self.assertEqual(r["Java"].alternativas, ["JavaScript"])

    def test_con_una_alternativa_demostrada_el_requisito_esta_cubierto(self):
        evidencia = EvidenciaCV(niveles={"Kotlin": "demostrado"}, lineas={"Kotlin": "App de notas con Kotlin"})
        informe = modulo_oferta.analizar("Requisitos\n- Java o Kotlin", evidencia)
        (req,) = informe.extra["requisitos"]
        self.assertEqual((req["tecnologia"], req["estado"], req["cubierto_con"]), ("Java", "demostrado", "Kotlin"))
        self.assertEqual(informe.extra["faltan"], [])
        self.assertIn("Kotlin", informe.hallazgos[0].detalle)

    def test_si_no_tienes_ninguna_se_explica_que_basta_una(self):
        informe = modulo_oferta.analizar("Requisitos\n- Java o Kotlin", EvidenciaCV())
        self.assertEqual(informe.extra["faltan"], ["Java"])
        self.assertIn("Kotlin", informe.hallazgos[0].por_que)
        self.assertIn("basta", informe.hallazgos[0].por_que)

    def test_gana_la_alternativa_mejor_cubierta(self):
        evidencia = EvidenciaCV(niveles={"Java": "nombrado", "Kotlin": "demostrado"}, lineas={"Kotlin": "x"})
        informe = modulo_oferta.analizar("Requisitos\n- Java o Kotlin", evidencia)
        self.assertEqual(informe.extra["requisitos"][0]["estado"], "demostrado")


class ReposComoPruebaTest(unittest.TestCase):
    def test_una_tecnologia_que_solo_esta_en_un_repo_cuenta_como_demostrada(self):
        evidencia = EvidenciaCV(repos={"Docker": "pistalibre"})
        informe = modulo_oferta.analizar("Requisitos\n- Docker", evidencia)
        self.assertEqual(informe.extra["requisitos"][0]["estado"], "demostrado")
        self.assertIn("pistalibre", informe.hallazgos[0].detalle)
        self.assertIn("tu CV no lo cuenta", informe.hallazgos[0].detalle)

    def test_sin_repo_sigue_faltando(self):
        informe = modulo_oferta.analizar("Requisitos\n- Docker", EvidenciaCV())
        self.assertEqual(informe.extra["faltan"], ["Docker"])


class EncajeDelBuscadorTest(unittest.TestCase):
    def oferta(self, descripcion):
        return motor.normalizar({"portal": "t", "id": "1", "titulo": "Desarrollador junior", "descripcion": descripcion, "publicada": "2026-10-25"}, AHORA)

    def test_x_o_y_cuenta_una_vez_aunque_tengas_las_dos(self):
        o = self.oferta("Requisitos\n- Java o Kotlin\n- Python o Go")
        solo_una = motor.encaje(o, ["Java", "Docker", "Git"], [])[0]
        las_dos = motor.encaje(o, ["Java", "Kotlin", "Docker"], [])[0]
        self.assertEqual(solo_una, las_dos)

    def test_lo_valorable_pesa_menos_que_lo_imprescindible(self):
        exigido = motor.encaje(self.oferta("Requisitos\n- Java"), ["Java", "Docker", "Git"], [])[0]
        valorado = motor.encaje(self.oferta("Se valorará\n- Java"), ["Java", "Docker", "Git"], [])[0]
        self.assertGreater(exigido, valorado)


class PocasOfertasLocalesTest(unittest.TestCase):
    def locales(self, n):
        return [{"en_tu_zona": True, "modalidad": "presencial"}] * n

    def test_avisa_si_hay_pocas_en_tu_provincia(self):
        self.assertEqual(motor.aviso_pocas_locales(self.locales(2), ["Madrid"]), "Solo 2 en Madrid: mira también remoto.")

    def test_si_ya_buscas_remoto_no_te_lo_sugiere(self):
        self.assertIn("el resto son remotas", motor.aviso_pocas_locales(self.locales(1), ["Madrid", "Remoto"]))

    def test_no_avisa_si_hay_suficientes_o_no_buscas_sitio(self):
        self.assertEqual(motor.aviso_pocas_locales(self.locales(5), ["Madrid"]), "")
        self.assertEqual(motor.aviso_pocas_locales([], []), "")


class AñosDeLaEmpresaTest(unittest.TestCase):
    EMPRESA = "Somos una empresa con más de 20 años de experiencia en el sector. Buscamos junior para nuestro equipo."

    def test_los_años_de_la_empresa_no_son_experiencia_exigida(self):
        self.assertIsNone(senales.años_de_experiencia(self.EMPRESA))
        self.assertIsNone(motor.anios_de_experiencia(self.EMPRESA))

    def test_los_años_exigidos_siguen_contando(self):
        texto = "Somos una consultora.\nRequisitos: 3 años de experiencia con Java."
        self.assertEqual(senales.años_de_experiencia(texto)["años"], 3)
        self.assertEqual(motor.anios_de_experiencia(texto), 3)

    def test_una_oferta_junior_de_una_empresa_veterana_no_se_descarta(self):
        bruta = {"portal": "t", "id": "1", "titulo": "Desarrollador junior", "descripcion": self.EMPRESA + " " + "Aprenderás Java. " * 20,
                 "publicada": "2026-10-25"}
        o = motor.normalizar(bruta, AHORA)
        self.assertIsNone(o["anios"])
        self.assertEqual(motor.motivo_de_descarte(o, AHORA), "")


class PuestosQueNoSonDesarrolloTest(unittest.TestCase):
    def test_se_descartan(self):
        for titulo in ("QA manual junior", "Tester manual", "Preventa técnico", "Formador/a de programación", "Técnico comercial IT",
                       "Sales Engineer junior"):
            o = motor.normalizar({"portal": "t", "id": "1", "titulo": titulo, "descripcion": "x", "publicada": "2026-10-25"}, AHORA)
            self.assertIn("No es un puesto de programación", motor.motivo_de_descarte(o, AHORA), titulo)

    def test_un_qa_automatizado_pasa(self):
        o = motor.normalizar({"portal": "t", "id": "1", "titulo": "QA automation junior", "descripcion": "x", "publicada": "2026-10-25"}, AHORA)
        self.assertEqual(motor.motivo_de_descarte(o, AHORA), "")


if __name__ == "__main__":
    unittest.main()
