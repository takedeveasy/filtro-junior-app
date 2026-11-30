"""Ronda 7, Bloque 1 (0.7.1): arreglos que no mueven ninguna nota."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior import cli
from filtro_junior.modulos import coherencia
from filtro_junior.modulos.coherencia import PerfilRepo
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.linkedin import propuestas
from filtro_junior.modulos.profundo import prompt
from filtro_junior.plan import calculo
from filtro_junior.plan import candidatura as cand


class TestK115RutasDeRepo(unittest.TestCase):
    def test_rutas_de_red_se_rechazan_sin_tocar_el_disco(self):
        b = chr(92)
        for ruta in (b + b + "servidor" + b + "c$", b + b + "10.0.0.9" + b + "share" + b + "proyecto", "//servidor/share"):
            with mock.patch.object(Path, "is_dir", side_effect=AssertionError("no debe comprobar la ruta")):
                with self.assertRaises(cand.ErrorCandidatura, msg=ruta) as e:
                    cand.validar_repo(ruta)
            self.assertIn("red", str(e.exception))

    def test_carpetas_del_sistema_se_rechazan(self):
        with tempfile.TemporaryDirectory() as d:
            sistema = Path(d, "Windows")
            sub = sistema / "System32"
            sub.mkdir(parents=True)
            with mock.patch.dict(os.environ, {"SystemRoot": str(sistema)}):
                for ruta in (sistema, sub):
                    with self.assertRaises(cand.ErrorCandidatura, msg=str(ruta)) as e:
                        cand.validar_repo(str(ruta))
                    self.assertIn("sistema", str(e.exception))

    def test_una_carpeta_normal_y_una_url_siguen_valiendo(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d, "mi-proyecto")
            repo.mkdir()
            self.assertEqual(cand.validar_repo(str(repo)), str(repo.resolve()))
        self.assertEqual(cand.validar_repo("https://github.com/ana/turnos"), "https://github.com/ana/turnos")


class TestAnonimizadorK83K84(unittest.TestCase):
    def test_k83_cordoba_no_se_confunde_con_dob_ni_se_come_la_linea(self):
        for frase in ("Córdoba · 3 años de experiencia · Python", "Vivo en Cordoba, Argentina", "Universidad de Córdoba 2018-2022"):
            texto, quitados = prompt.anonimizar(frase)
            self.assertEqual(texto, frase)
            self.assertNotIn("fecha de nacimiento", quitados)

    def test_k83_dob_como_etiqueta_sigue_quitandose(self):
        for frase in ("DOB: 03/05/1998", "dob 1998-05-03"):
            texto, quitados = prompt.anonimizar(frase)
            self.assertNotIn("1998", texto)
            self.assertIn("fecha de nacimiento", quitados)

    def test_k84_el_alias_de_itch_io_se_quita(self):
        texto, _ = prompt.anonimizar("Mis juegos: lramos-dev.itch.io/mi-juego y https://lramos-dev.itch.io")
        self.assertNotIn("lramos-dev", texto)
        texto, _ = prompt.anonimizar("lramos.github.io y lramos.gitlab.io")
        self.assertNotIn("lramos", texto)


def correr(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class TestK102EntrevistaSinRepos(unittest.TestCase):
    def test_con_carpeta_y_sin_repos_da_error_claro_y_no_analiza_la_carpeta_actual(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("filtro_junior.cli.cargar", side_effect=AssertionError("no debe analizar nada")):
            carpeta = Path(d, "mi-candidatura")
            correr("inicio", "--no-interactivo", "--carpeta", str(carpeta), "--nombre", "Ana Pérez", "--formacion", "fp", "--ciudad", "Valencia")
            codigo, salida, error = correr("entrevista", "--carpeta", str(carpeta), "--sin-informe")
        self.assertEqual(codigo, 2, error)
        self.assertIn("repositorio", error)
        self.assertNotIn("Mi proyecto se llama", salida + error)

    def test_con_carpeta_usa_el_primer_repo_de_la_candidatura(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("filtro_junior.cli.cargar", side_effect=FileNotFoundError()) as cargar:
            repo = Path(d, "pistalibre")
            repo.mkdir()
            carpeta = Path(d, "mi-candidatura")
            correr("inicio", "--no-interactivo", "--carpeta", str(carpeta), "--nombre", "Ana Pérez", "--formacion", "fp", "--ciudad", "Valencia",
                   "--repo", str(repo))
            codigo, _, error = correr("entrevista", "--carpeta", str(carpeta), "--sin-informe")
        self.assertEqual(codigo, 2)
        self.assertIn("pistalibre", error)
        cargar.assert_called_once_with(str(repo.resolve()))

    def test_sin_carpeta_sigue_analizando_la_carpeta_actual(self):
        with mock.patch("filtro_junior.cli.cargar", side_effect=FileNotFoundError()) as cargar:
            codigo, _, _ = correr("entrevista", "--sin-informe")
        self.assertEqual(codigo, 2)
        cargar.assert_called_once_with(".")


class TestK103EnlacesDelCv(unittest.TestCase):
    CV = chr(10).join(["Ana Pérez", "Desarrolladora backend junior · Java", "Proyecto", "Un proyecto con Java", "Habilidades", "Java, Git", ""])

    def enlaces(self, n):
        perfiles = [PerfilRepo(nombre=f"repo{i}", github=f"ana/repo{i}", tecnologias=["Java"]) for i in range(n)]
        informe = coherencia.analizar(Documento(self.CV, 1, "pdf"), "cv.pdf", perfiles, "")
        return [h for h in informe.hallazgos if h.categoria == "enlaces"], informe

    def test_hasta_tres_repos_una_falla_por_repo(self):
        hallazgos, _ = self.enlaces(3)
        self.assertEqual([h.titulo for h in hallazgos], ["Tu CV no enlaza repo0", "Tu CV no enlaza repo1", "Tu CV no enlaza repo2"])

    def test_con_25_repos_no_salen_25_tareas(self):
        hallazgos, informe = self.enlaces(25)
        self.assertEqual(len(hallazgos), 4)
        resto = hallazgos[-1]
        self.assertIn("22", resto.titulo)
        self.assertIn("repo3", resto.detalle)
        self.assertEqual(resto.peso, 0.0)
        self.assertTrue(all(h.fraccion == 0.0 for h in hallazgos))      # el tope de 85 por CV sin enlaces se mantiene
        self.assertLessEqual(informe.nota, 85)


NL = chr(10)


class TestK45EmpresaDeLaOferta(unittest.TestCase):
    def test_la_empresa_no_sale_recortada_con_puntos_suspensivos(self):
        puesto = "Buscamos incorporar a una persona desarrolladora backend junior con Java y Spring Boot para nuestro equipo"
        d = cli._datos_de_oferta(puesto + " · Soluciones Tecnológicas del Mediterráneo S.L." + NL + "Resto de la oferta")
        self.assertEqual(d.get("empresa"), "Soluciones Tecnológicas del Mediterráneo S.L.")
        self.assertNotIn("…", d.get("empresa", ""))
        self.assertTrue(d["puesto"].startswith("Buscamos incorporar"))

    def test_sin_separador_no_se_inventa_empresa(self):
        d = cli._datos_de_oferta("Buscamos incorporar a una persona desarrolladora backend junior con Java y Spring Boot para nuestro equipo de Valencia" + NL + "Resto")
        self.assertNotIn("empresa", d)
        self.assertTrue(d["puesto"].endswith("…"))      # el puesto sí se recorta, pero no es empresa

    def test_el_formato_de_siempre_sigue_igual(self):
        d = cli._datos_de_oferta("Desarrollador/a Java junior — Acme Labs (Valencia)" + NL + "Texto")
        self.assertEqual((d["puesto"], d["empresa"]), ("Desarrollador/a Java junior", "Acme Labs"))
        d = cli._datos_de_oferta("QA tester · Nube Software" + NL + "Empresa: Nube Software S.L.")
        self.assertEqual(d["empresa"], "Nube Software S.L.")


class TestK16K17TextosDeLinkedIn(unittest.TestCase):
    PROYECTO = PerfilRepo(nombre="PistaLibre", github="ana/pistalibre", tecnologias=["Java", "Spring Boot"], tests=True, casos=24, ci=True,
                          ci_nombre="GitHub Actions")

    def test_k16_un_autodidacta_no_tiene_formacion_en_formacion(self):
        texto = propuestas.acerca_de("Ana", "autodidacta", ["Java", "Spring Boot"], "Valencia", self.PROYECTO)
        self.assertNotIn("formación en formación", texto)
        self.assertIn("junior autodidacta", texto)

    def test_k16_las_demas_formaciones_siguen_igual(self):
        texto = propuestas.acerca_de("Ana", "fp", ["Java"], "Valencia", self.PROYECTO)
        self.assertIn("junior con formación en un ciclo de FP", texto)

    def test_k16_sin_especializado_barra_a_y_sin_afirmar_lo_que_no_sabemos(self):
        texto = propuestas.acerca_de("Ana", "fp", ["Java", "Spring Boot"], "Valencia", self.PROYECTO)
        self.assertNotIn("especializado/a", texto)
        self.assertNotIn("escribo lo que decido", texto)
        self.assertIn("con foco en Java y Spring Boot", texto)

    def test_k16_el_proyecto_destacado_lleva_verbo(self):
        texto = propuestas.acerca_de("Ana", "fp", ["Java"], "Valencia", self.PROYECTO)
        self.assertIn("Mi proyecto destacado es PistaLibre con 24 tests", texto)
        self.assertNotIn("destacado, ", texto)
        sin = propuestas.acerca_de("Ana", "fp", ["Java"], "Valencia", None)
        self.assertIn("Mi proyecto destacado es [nombre de tu proyecto]", sin)

    def test_k17_una_herramienta_de_qa_no_vuelve_qa_a_un_full_stack(self):
        self.assertEqual(propuestas.rol_de(["Spring Boot", "React", "Cypress"]), "full stack")
        self.assertEqual(propuestas.rol_de(["Django", "Postman"]), "backend")

    def test_k17_pero_quien_enseña_solo_herramientas_de_qa_sigue_siendo_qa(self):
        self.assertEqual(propuestas.rol_de(["Cypress", "Postman"]), "de QA")
        self.assertEqual(propuestas.rol_de(["Selenium", "Java"]), "de QA")


class TestK107PlanHtml(unittest.TestCase):
    def test_plan_html_guarda_una_copia_donde_se_pide(self):
        with tempfile.TemporaryDirectory() as d:
            carpeta = Path(d, "mi-candidatura")
            correr("inicio", "--no-interactivo", "--carpeta", str(carpeta), "--nombre", "Ana Pérez", "--formacion", "fp", "--ciudad", "Valencia")
            destino = Path(d, "salida", "mi-plan.html")
            destino.parent.mkdir()
            codigo, salida, error = correr("plan", "--carpeta", str(carpeta), "--sin-red", "--sin-color", "--html", str(destino))
            self.assertEqual(codigo, 0, error)
            self.assertTrue(destino.is_file())
            self.assertEqual(destino.read_bytes(), (carpeta / "plan.html").read_bytes())
            self.assertIn("mi-plan.html", salida)


class TestK105RepososFueraDelPlan(unittest.TestCase):
    def test_el_aviso_explica_el_criterio_y_como_cambiarlo(self):
        texto = calculo.aviso_repos_fuera(["d", "e"], 3)
        self.assertIn("3 mejores repositorios", texto)
        self.assertIn("mayor nota", texto)
        self.assertIn("Mis proyectos", texto)
        self.assertIn("d y e", texto)

    def test_con_muchos_repos_fuera_no_los_lista_todos(self):
        fuera = [f"ejercicio-{i:02d}" for i in range(4, 26)]
        texto = calculo.aviso_repos_fuera(fuera, 3)
        self.assertIn("ejercicio-04", texto)
        self.assertNotIn("ejercicio-25", texto)
        self.assertIn("y 17 más", texto)


class TestK106Homologando(unittest.TestCase):
    def test_un_titulo_extranjero_en_homologacion_es_una_formacion_valida(self):
        self.assertEqual(cand.validar_formacion("homologando"), "homologando")
        self.assertIn("homologando", cand.formaciones())

    def test_el_orden_de_siempre_se_mantiene_y_la_nueva_va_al_final(self):
        self.assertEqual(list(cand.formaciones())[:4], ["fp", "bootcamp", "grado", "autodidacta"])

    def test_el_acerca_de_lo_dice_con_naturalidad(self):
        texto = propuestas.acerca_de("Ana", "homologando", ["Java"], "Valencia", None)
        self.assertIn("junior con formación en un título extranjero en proceso de homologación", texto)

    def test_inicio_lo_acepta_por_linea_de_comandos(self):
        with tempfile.TemporaryDirectory() as d:
            carpeta = Path(d, "mi-candidatura")
            codigo, _, error = correr("inicio", "--no-interactivo", "--carpeta", str(carpeta), "--nombre", "Ana Pérez", "--formacion", "homologando")
            self.assertEqual(codigo, 0, error)
            self.assertEqual(cand.leer(carpeta).formacion, "homologando")


if __name__ == "__main__":
    unittest.main()
