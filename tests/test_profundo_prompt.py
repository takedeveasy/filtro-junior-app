"""Prompt del análisis profundo (modulos/profundo/prompt.py): ningún dato personal llega al texto que se copia."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import escribir_export_linkedin

from filtro_junior.modulos.linkedin.lectura import leer
from filtro_junior.modulos.profundo import prompt
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo import datos

CV = """Lucía Ramos García
Desarrolladora web junior · Node.js
lucia.ramos@example.com · +34 612 345 678 · linkedin.com/in/luciaramos
DNI 12345678Z · Fecha de nacimiento: 01/02/2003 · C/ Mayor 12, 28013 Madrid
Proyecto
• Construí una API con Node.js y 24 tests, demo en github.com/luciaramos/pista
"""
SENSIBLES = ["lucia.ramos@example.com", "612 345 678", "12345678Z", "01/02/2003", "Mayor 12", "luciaramos", "Lucía Ramos", "García"]


class TestAnonimizar(unittest.TestCase):
    def test_no_queda_ningun_dato_personal(self):
        texto, quitados = prompt.anonimizar(CV, "Lucía Ramos García")
        for s in SENSIBLES:
            self.assertNotIn(s, texto, s)
        for marca in ("[CORREO]", "[TELÉFONO]", "[DNI]", "[NOMBRE]", "[FECHA DE NACIMIENTO]", "linkedin.com/in/[USUARIO]"):
            self.assertIn(marca, texto)
        self.assertIn("correo", quitados)
        self.assertIn("nombre", quitados)

    def test_lo_que_no_es_personal_se_queda(self):
        texto, _ = prompt.anonimizar(CV, "Lucía Ramos García")
        self.assertIn("API con Node.js y 24 tests", texto)

    def test_sin_nombre_no_se_inventa_nada(self):
        texto, quitados = prompt.anonimizar("Construí una API con 24 tests.")
        self.assertEqual("Construí una API con 24 tests.", texto)
        self.assertEqual([], quitados)

    def test_el_telefono_no_se_confunde_con_cifras_del_cv(self):
        texto, _ = prompt.anonimizar("Atiende 2.000 peticiones, 24 tests y bajó de 800 ms a 90 ms en 2023")
        self.assertNotIn("[TELÉFONO]", texto)


    def test_telefono_con_separadores_dobles_se_quita(self):
        for tel in ("600  000  001", "600 000 001", "600.000.001", "600 - 000 - 001"):
            texto, quitados = prompt.anonimizar("Contacto: %s · Valencia" % tel)
            self.assertNotIn("000", texto, tel)
            self.assertIn("[TELÉFONO]", texto, tel)
            self.assertIn("teléfono", quitados, tel)

    def test_un_periodo_de_anios_no_es_telefono(self):
        texto, _ = prompt.anonimizar("FP DAW 2020-2022 4 años de estudio")
        self.assertNotIn("[TELÉFONO]", texto)


class TestConstruir(unittest.TestCase):
    def test_el_prompt_lleva_instrucciones_rubrica_y_material_sin_datos(self):
        p = prompt.construir("cv", CV, "Lucía Ramos García")
        self.assertIn("SOLO con un bloque JSON", p.texto)
        self.assertIn('"tipo": "cv"', p.texto)
        self.assertIn(datos.analisis_profundo()["tipos"]["cv"]["rubrica"][0], p.texto)
        for s in SENSIBLES:
            self.assertNotIn(s, p.texto, s)
        self.assertNotIn("{max_", p.texto)

    def test_respeta_el_limite_de_longitud(self):
        p = prompt.construir("cv", "Construí una API con muchas cosas. " * 2000)
        self.assertLessEqual(len(p.texto), datos.analisis_profundo()["max_prompt"])
        self.assertTrue(p.recortado)

    def test_tipo_desconocido(self):
        with self.assertRaises(ValueError):
            prompt.construir("otro", "x")

    def test_linkedin_no_lleva_el_nombre_del_export(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            export = leer(escribir_export_linkedin(tmp / "e"))
            material = prompt.material_linkedin(export)
            self.assertNotIn("Last Name", material)
            self.assertNotIn("First Name", material)
            p = prompt.construir("linkedin", material, "Ana Pérez")
            self.assertIn("headline", p.texto)
            for suelto in ("Ana Pérez", "ana-perez", "Pérez"):
                self.assertNotIn(suelto, p.texto)
        finally:
            borrar_temporal(Path(tmp))

    def test_sin_candidatura_el_nombre_sale_del_cv(self):
        from filtro_junior.modulos.profundo import uso
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "cv.txt").write_text(CV, encoding="utf-8")
            p = uso.prompt_de("cv", str(tmp / "cv.txt"), "")
            for s in SENSIBLES:
                self.assertNotIn(s, p.texto, s)
            self.assertIn("nombre", p.quitados)
        finally:
            borrar_temporal(Path(tmp))

    def test_nombre_parcial_de_la_candidatura_no_deja_el_apellido_del_cv(self):
        from filtro_junior.modulos.profundo import uso
        tmp = Path(tempfile.mkdtemp())
        try:
            (tmp / "cv.txt").write_text("Marta Gil Ortega\nDesarrolladora frontend\nResumen: soy Marta, Gil Ortega para los amigos.\n", encoding="utf-8")
            for nombre in ("Marta Gil", "Marta", "Ortega"):
                p = uso.prompt_de("cv", str(tmp / "cv.txt"), nombre)
                for s in ("Marta", "Gil", "Ortega"):
                    self.assertNotIn(s, p.texto, f"{s} con la candidatura «{nombre}»")
        finally:
            borrar_temporal(Path(tmp))

    def test_anonimizar_acepta_varios_nombres(self):
        texto, quitados = prompt.anonimizar("Lucía Ramos García y también Lucia R. García", ["Lucía Ramos", "Lucía Ramos García"])
        self.assertNotIn("García", texto)
        self.assertNotIn("Ramos", texto)
        self.assertIn("nombre", quitados)

    def test_nombre_probable_no_confunde_un_rol_con_un_nombre(self):
        self.assertEqual("Lucía Ramos García", prompt.nombre_probable(["", "Lucía Ramos García", "Desarrolladora"]))
        self.assertEqual("Ana de la Torre", prompt.nombre_probable(["Ana de la Torre"]))
        for no in ("Desarrollador Backend Junior", "Java Spring Developer", "Curriculum Vitae 2026", "Hola"):
            self.assertEqual("", prompt.nombre_probable([no]), no)

    def test_linkedin_sin_candidatura_ni_codigo_postal_ni_web(self):
        from filtro_junior.modulos.profundo import uso
        tmp = Path(tempfile.mkdtemp())
        try:
            perfil = ("First Name,Last Name,Headline,Summary,Zip Code,Geo Location,Websites,Instant Messengers\n"
                      "Ana,Pérez,Desarrolladora junior,Soy Ana Pérez y hago APIs,28045,\"Madrid, Comunidad de Madrid\",[PERSONAL:anaperez.dev],[SKYPE:ana.p]\n")
            p = uso.prompt_de("linkedin", str(escribir_export_linkedin(tmp / "e", sustituye={"Profile.csv": perfil})), "")
            for s in ("28045", "Comunidad de Madrid", "anaperez.dev", "ana.p", "Ana Pérez", "Pérez"):
                self.assertNotIn(s, p.texto, s)
            self.assertIn("Desarrolladora junior", p.texto)
        finally:
            borrar_temporal(Path(tmp))

    def test_repo_lleva_readme_y_hechos(self):
        p = prompt.construir("repo", prompt.material_repo("mi-app", "# mi-app\nUna API.", ["Hay 3 tests sin aserción."]))
        self.assertIn("Hay 3 tests sin aserción.", p.texto)
        self.assertIn("Una API.", p.texto)


class TestAnonimizarFugas(unittest.TestCase):
    """Fugas que encontró la prueba con agentes: nada de esto puede llegar al texto que se pega en la IA."""

    def _sin(self, entrada, *prohibido, nombre=""):
        texto, _ = prompt.anonimizar(entrada, nombre)
        for p in prohibido:
            self.assertNotIn(p, texto, entrada)

    def test_telefonos_en_varios_formatos(self):
        for tel in ("612 34 56 78", "91 123 45 67", "612.34.56.78", "415-555-2671", "+1 (415) 555-2671"):
            self._sin(f"Tel: {tel}", tel)

    def test_fechas_y_rangos_no_son_telefonos(self):
        texto, _ = prompt.anonimizar("2020 - 2022 4 años · Python 3.9 · 2021-2023")
        self.assertEqual(texto, "2020 - 2022 4 años · Python 3.9 · 2021-2023")

    def test_usuario_de_github_y_otras_redes(self):
        self._sin("github.com/lramos-dev/proyecto", "lramos-dev")
        self._sin("twitter.com/luciar y x.com/luciar", "luciar")
        self._sin("lramos.github.io", "lramos")
        texto, _ = prompt.anonimizar("github.com/lramos-dev/proyecto")
        self.assertIn("/proyecto", texto)

    def test_fecha_de_nacimiento_en_frases(self):
        for frase in ("Nacido en Madrid el 3 de mayo de 1998", "Nací el 03/05/1998", "Born 3 May 1998", "Birthday: 1998-05-03", "Fecha nac.: 03/05/1998"):
            self._sin(frase, "1998")

    def test_k98_nacida_en_un_año_y_la_edad_se_quitan(self):
        for frase, dato in (("Nacida en 1979", "1979"), ("Nacido en el año 1985, en Cádiz", "1985"), ("Born in 1990", "1990"),
                            ("Año de nacimiento: 1979", "1979"), ("Tengo 25 años y vivo en Bilbao", "25"), ("Edad: 34", "34"),
                            ("34 años de edad", "34"), ("I am 27 years old", "27"), ("27-year-old developer", "27")):
            self._sin(frase, dato)
        texto, _ = prompt.anonimizar("Nacida en 1979, vivo en Bilbao")
        self.assertIn("vivo en Bilbao", texto)

    def test_k98_los_años_de_experiencia_no_son_la_edad(self):
        for frase in ("15 años de experiencia en ventas", "10 años programando", "20 años en banca", "Tengo 15 años de experiencia",
                      "Tengo 12 años trabajando en logística", "12 years of experience"):
            texto, quitados = prompt.anonimizar(frase)
            self.assertEqual(texto, frase)
            self.assertEqual(quitados, [])

    def test_direcciones_habituales(self):
        for d in ("Paseo de la Castellana 100", "C/ Mayor, nº 5", "Avenida de América s/n", "Gran Vía 12 4ºA", "Camino Real, 12", "Rúa do Vilar 4", "Carrer de Mallorca 200"):
            self._sin(f"Vivo en {d}.", d.split()[-1] if d[-1].isdigit() else "América")
        self._sin("Calle Mayor 5, 3ºB, Madrid", "ºB", "Mayor")

    def test_dni_con_puntos(self):
        self._sin("DNI 12.345.678-Z", "12.345.678")

    def test_seguridad_social_pasaporte_y_codigo_postal(self):
        self._sin("Nº Seguridad Social: 28/12345678/40", "12345678")
        self._sin("NSS 281234567840", "281234567840")
        self._sin("Pasaporte: PAB123456", "PAB123456")
        self._sin("Passport number X1234567", "X1234567")
        self._sin("C.P. 28045, Madrid", "28045")
        self._sin("Código postal: 08001", "08001")
        texto, quitados = prompt.anonimizar("Nº Seguridad Social: 28/12345678/40\nPasaporte PAB123456\nCP 28045")
        for marca in ("[Nº SEGURIDAD SOCIAL]", "[PASAPORTE]", "[CÓDIGO POSTAL]"):
            self.assertIn(marca, texto)
        self.assertEqual({"nº de la Seguridad Social", "pasaporte", "código postal"}, set(quitados))

    def test_codigo_postal_con_ciudad_si_y_cifras_de_prosa_no(self):
        for dirigida, codigo in (("28001 Madrid, España", "28001"), ("Vivo en 08001 Barcelona", "08001"), ("46002 Valencia", "46002")):
            self._sin(dirigida, codigo)
        for prosa in ("API con 45000 usuarios activos", "Procesa 12000 peticiones al día", "Cache de 60000 Entradas"):      # fuera del rango postal; «30000 Usuarios» con mayúscula sí se oculta: ante la duda, se oculta
            texto, quitados = prompt.anonimizar(prosa)
            self.assertEqual((prosa, []), (texto, quitados), prosa)

    def test_no_confunde_prosa_con_pasaporte_ni_cifras_con_seguridad_social(self):
        texto, quitados = prompt.anonimizar("Passport required for travel. 2020-2022, 4500 usuarios, CP de pruebas")
        self.assertEqual([], quitados)
        self.assertIn("4500 usuarios", texto)

    def test_secretos_de_un_repo(self):
        for s in ("API_KEY=sk-abcdefghijklmnopqrstuv", "token ghp_abcdefghijklmnopqrstuvwxyz0123", "AKIAABCDEFGHIJKLMNOP", "password=hunter2",
                  "jdbc:mysql://root:hunter2@db/app", "ES91 2100 0418 4502 0005 1332"):
            self._sin(s, "abcdefghijkl", "hunter2", "2100 0418")

    def test_nombre_tras_un_titulo_y_con_apellidos_primero(self):
        self.assertEqual(prompt.nombre_probable(["CURRICULUM VITAE", "", "Lucía Ramos García", "Desarrolladora web"]), "Lucía Ramos García")
        self.assertEqual(prompt.nombre_probable(["Ramos García, Lucía"]), "Lucía Ramos García")
        self.assertEqual(prompt.nombre_probable(["Desarrollador Backend", "Python"]), "")
        texto, _ = prompt.anonimizar("Escrito por Lucía Ramos García", "Ramos García, Lucía")
        self.assertNotIn("Lucía", texto)
        self.assertNotIn("García", texto)

    def test_apellido_compuesto_y_nombre_parcial_no_dejan_ni_un_trozo(self):
        nombre = "María del Carmen Fernández-Ruiz"
        entrada = ("Soy María Fernandez\nFernández me llaman en clase\nRuiz\nWeb: https://mariafernandez.dev\n"
                   "Resolví el problema del plan de la zona con 3 tests.")
        texto, quitados = prompt.anonimizar(entrada, nombre)
        for resto in ("Fernandez", "Fernández", "Ruiz", "mariafernandez", "María"):
            self.assertNotIn(resto, texto)
        self.assertIn("nombre", quitados)
        # Las partículas sueltas no son el nombre: «del» y «de la» siguen en la prosa.
        self.assertIn("problema del", texto)
        self.assertIn("de la zona", texto)

    def test_nombre_probable_acepta_apellido_compuesto_con_guion(self):
        self.assertEqual(prompt.nombre_probable(["María del Carmen Fernández-Ruiz", "Desarrolladora web"]), "María del Carmen Fernández-Ruiz")


if __name__ == "__main__":
    unittest.main()
