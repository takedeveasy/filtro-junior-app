"""`filtro profundo`: saca el prompt anonimizado y lee la respuesta de la IA sin tocar la nota."""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import escribir_export_linkedin, good_repo
from test_profundo_prompt import CV, SENSIBLES

from filtro_junior import cli
from filtro_junior.modulos.repo.repo import borrar_temporal

RESPUESTA = {"esquema": 1, "tipo": "cv", "puntos_fuertes": ["Proyecto arriba."],
             "mejoras": [{"donde": "Experiencia", "problema": "Sin resultado.", "propuesta": "Añade cifras reales."}],
             "reescrituras": [{"original": "Hice una API", "nueva": "Construí una API con [tecnología]."}]}


def ejecutar(*argv):
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class TestFiltroProfundo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cv = self.tmp / "Lucia-Ramos-CV.txt"
        self.cv.write_text(CV, encoding="utf-8")

    def tearDown(self):
        borrar_temporal(Path(self.tmp))

    def test_aparece_en_la_ayuda_general_y_tiene_ayuda_propia(self):
        self.assertIn("filtro profundo", ejecutar("--help")[1])
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
            cli.main(["profundo", "--help"])
        self.assertEqual(0, cm.exception.code)
        self.assertIn("ejemplos:", salida.getvalue())

    def test_prompt_del_cv_sin_datos_personales(self):
        codigo, salida, error = ejecutar("profundo", "cv", str(self.cv), "--prompt")
        self.assertEqual(0, codigo, error)
        self.assertIn("SOLO con un bloque JSON", salida)
        self.assertIn("API con Node.js", salida)
        for s in ("lucia.ramos@example.com", "612 345 678", "12345678Z", "01/02/2003"):
            self.assertNotIn(s, salida)
        self.assertIn("correo", error)

    def test_avisa_si_no_ha_detectado_el_nombre(self):
        repo = self.tmp / "repo-sin-nombre"
        repo.mkdir()
        good_repo(repo)
        antes = os.getcwd()
        os.chdir(self.tmp)                       # fuera del repo, para que no encuentre la mi-candidatura de verdad
        try:
            _, _, error = ejecutar("profundo", "repo", str(repo), "--prompt")
        finally:
            os.chdir(antes)
        self.assertIn("No he detectado tu nombre", error)
        _, _, error = ejecutar("profundo", "cv", str(self.cv), "--prompt")
        self.assertNotIn("No he detectado tu nombre", error)

    def test_un_cv_sin_texto_se_rechaza_en_vez_de_armar_un_prompt_vacio(self):
        vacio = self.tmp / "vacio.txt"
        vacio.write_text("  \n\n", encoding="utf-8")
        codigo, salida, error = ejecutar("profundo", "cv", str(vacio), "--prompt")
        self.assertEqual(2, codigo)
        self.assertIn("no tiene texto", error)
        self.assertNotIn("=== fin ===", salida)

    def test_una_carpeta_vacia_se_rechaza_en_profundo_repo(self):
        vacia = self.tmp / "vacia"
        vacia.mkdir()
        codigo, salida, error = ejecutar("profundo", "repo", str(vacia), "--prompt")
        self.assertEqual(2, codigo)
        self.assertIn("no tiene archivos", error)
        self.assertEqual("", salida)

    def test_salida_a_archivo(self):
        destino = self.tmp / "p.txt"
        codigo, salida, _ = ejecutar("profundo", "cv", str(self.cv), "--salida", str(destino))
        self.assertEqual(0, codigo)
        self.assertEqual("", salida)
        self.assertIn("SOLO con un bloque JSON", destino.read_text(encoding="utf-8"))

    def test_salida_a_una_carpeta_que_no_existe_da_un_error_claro(self):
        codigo, _, error = ejecutar("profundo", "cv", str(self.cv), "--salida", str(self.tmp / "no" / "existe" / "p.txt"))
        self.assertEqual(2, codigo)
        self.assertIn("no puedo escribir", error)
        self.assertNotIn("Traceback", error)

    def test_prompt_de_linkedin_y_de_repo(self):
        export = escribir_export_linkedin(self.tmp / "export")
        codigo, salida, error = ejecutar("profundo", "linkedin", str(export), "--prompt")
        self.assertEqual(0, codigo, error)
        self.assertIn("headline", salida)
        repo = self.tmp / "repo"
        repo.mkdir()
        good_repo(repo)
        codigo, salida, error = ejecutar("profundo", "repo", str(repo), "--prompt")
        self.assertEqual(0, codigo, error)
        self.assertIn("README", salida)

    def test_sin_flags_o_sin_objetivo_pide_lo_que_falta(self):
        codigo, _, error = ejecutar("profundo", "cv", str(self.cv))
        self.assertEqual(2, codigo)
        self.assertIn("--prompt", error)
        codigo, _, error = ejecutar("profundo", "cv", "--prompt", "--carpeta", str(self.tmp / "no-existe"))
        self.assertEqual(2, codigo)
        self.assertNotIn("Traceback", error)

    def test_respuesta_valida_se_muestra_y_se_guarda_en_el_historial(self):
        carpeta = self.tmp / "mi-candidatura"
        for sub in ("cv", "ofertas", "historial"):
            (carpeta / sub).mkdir(parents=True)
        (carpeta / "candidatura.json").write_text(json.dumps({"esquema": 1, "nombre": "Lucía Ramos", "formacion": "fp", "stack": ["Java"],
                                                              "ciudad": "Madrid", "github": "", "repos": [], "horas_semana": 10}), encoding="utf-8")
        archivo = self.tmp / "r.json"
        archivo.write_text("Aquí va:\n```json\n" + json.dumps(RESPUESTA) + "\n```", encoding="utf-8")
        codigo, salida, error = ejecutar("profundo", "cv", "--respuesta", str(archivo), "--carpeta", str(carpeta))
        self.assertEqual(0, codigo, error)
        self.assertIn("Opinión de tu IA", salida)
        self.assertIn("Añade cifras reales.", salida)
        guardadas = list((carpeta / "historial").glob("*-profundo-cv.json"))
        self.assertEqual(1, len(guardadas))
        self.assertEqual("profundo", json.loads(guardadas[0].read_text(encoding="utf-8"))["modulo"])

    def test_respuesta_rota_da_un_error_claro(self):
        archivo = self.tmp / "r.json"
        archivo.write_text('{"puntos_fuertes": [', encoding="utf-8")
        codigo, _, error = ejecutar("profundo", "cv", "--respuesta", str(archivo))
        self.assertEqual(2, codigo)
        self.assertIn("pega solo el bloque JSON", error)
        self.assertNotIn("Traceback", error)

    def test_la_respuesta_no_cambia_la_nota(self):
        nota_antes = cli.modulo_cv.analizar(cli.modulo_cv.leer(self.cv), self.cv.name).nota
        archivo = self.tmp / "r.json"
        archivo.write_text(json.dumps(RESPUESTA), encoding="utf-8")
        ejecutar("profundo", "cv", "--respuesta", str(archivo))
        self.assertEqual(nota_antes, cli.modulo_cv.analizar(cli.modulo_cv.leer(self.cv), self.cv.name).nota)

    def test_ningun_dato_sensible_de_las_fixtures_en_el_prompt(self):
        _, salida, _ = ejecutar("profundo", "cv", str(self.cv), "--prompt")
        for s in SENSIBLES:
            if s not in ("luciaramos", "Lucía Ramos", "García"):          # sin candidatura no se conoce el nombre; el resto sí se quita
                self.assertNotIn(s, salida, s)


if __name__ == "__main__":
    unittest.main()
