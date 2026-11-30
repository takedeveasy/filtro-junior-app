"""Tercera ronda de pruebas con agentes: cabecera con lenguaje, SQL en PHP, CV de texto corto, plan desde dentro de la candidatura y mensajes del primer día."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import w

from filtro_junior.informes import comun
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.entrevista import codigo
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar
from filtro_junior.modulos.seguimiento import mensajes
from filtro_junior.plan import candidatura as cand


class TestTanda3(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def repo(self, nombre, archivos):
        carpeta = self.tmp / nombre
        for ruta, texto in archivos.items():
            w(carpeta, ruta, texto)
        return cargar(str(carpeta))

    def test_la_cabecera_siempre_nombra_el_lenguaje(self):
        casos = {
            "flask": ({"requirements.txt": "flask\nsqlalchemy\n", "app.py": "x = 1\n"}, "Python"),
            "wpf": ({"App.xaml": "<Application/>", "App.csproj": "<Project><ItemGroup><PackageReference Include=\"Microsoft.Data.SqlClient\"/></ItemGroup></Project>",
                     "P.cs": "class P {}"}, "C#"),
            "android": ({"app/build.gradle.kts": "plugins { id(\"org.jetbrains.kotlin.plugin.compose\") }", "app/src/main/java/M.kt": "fun m() {}"}, "Kotlin"),
            "laravel": ({"composer.json": "{\"require\": {\"laravel/framework\": \"10\"}}", "artisan": "x", "app/U.php": "<?php echo 1;"}, "PHP"),
        }
        for nombre, (archivos, lenguaje) in casos.items():
            with self.subTest(nombre):
                repo = self.repo(nombre, archivos)
                self.assertIn(lenguaje, comun.meta(modulo_repo.auditar(repo))[0])

    def test_mysqli_en_el_codigo_cuenta_como_mysql(self):
        repo = self.repo("php", {"composer.json": "{}", "app/db.php": "<?php $c = mysqli_connect('h', 'u', 'p');"})
        self.assertIn("MySQL", perfil_de(repo, modulo_repo.auditar(repo)).tecnologias)

    def test_sql_concatenado_en_php_con_comilla_simple_dentro(self):
        texto = '<?php\n$r = $db->query("SELECT * FROM users WHERE name = \'" . $nombre . "\'");\n'
        self.assertEqual(len([h for h in codigo._en_el_codigo(None, "a.php", texto) if h.tipo == "sql-concatenado"]), 1)

    def test_un_cv_en_texto_de_siete_palabras_no_es_ilegible(self):
        informe = modulo_cv.analizar(Documento("Ana Pérez Android Kotlin junior Valencia", None, "txt"), "cv.txt")
        self.assertNotEqual(informe.etiqueta, "No puedo leer tu CV")

    def test_el_primer_dia_el_seguimiento_no_deja_el_hueco_de_dias(self):
        valores = mensajes.valores_de({"usuario": "Ana"}, {"contacto": "Marta"}, 0)
        texto = mensajes.preparar(11, valores)["texto"]
        self.assertNotIn("[días]", texto)
        self.assertIn("unos días", texto)

    def test_estando_dentro_de_la_carpeta_de_la_candidatura_se_encuentra(self):
        c = cand.Candidatura(carpeta=self.tmp / "mi-candidatura", nombre="Ana")
        cand.guardar(c)
        antes = Path.cwd()
        os.chdir(self.tmp / "mi-candidatura")
        try:
            encontrada, _ = cand.buscar(None)
        finally:
            os.chdir(antes)
        self.assertEqual(Path(encontrada).resolve(), (self.tmp / "mi-candidatura").resolve())


if __name__ == "__main__":
    unittest.main()
