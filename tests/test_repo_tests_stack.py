"""A-1 (G3, G4): `terraform test` cuenta como test y las plataformas de `flutter create` no son Kotlin ni Swift."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import commit, git, w

from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.codigo.fuentes import ES_TEST, _fuentes
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.repo.calidad import casos_en, es_ruta_de_test
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

TFTEST = '''
run "subred_privada" {
  command = plan
  assert {
    condition     = !aws_subnet.privada.map_public_ip_on_launch
    error_message = "La subred privada no debe tener IP pública"
  }
}

run "cidr" {
  command = plan
  variables {
    cidr = "10.0.0.0/16"
  }
}
'''

FLUTTER = {
    "pubspec.yaml": "name: tapeo\ndependencies:\n  flutter:\n    sdk: flutter\n",
    "lib/main.dart": "void main() {}\n",
    "test/widget_test.dart": "void main() { testWidgets('arranca', (t) async {}); }\n",
    "android/build.gradle": "buildscript {}\n",
    "android/settings.gradle": "include ':app'\n",
    "android/app/build.gradle": "android {}\n",
    "android/app/src/main/kotlin/com/x/MainActivity.kt": "class MainActivity : FlutterActivity()\n",
    "ios/Runner/AppDelegate.swift": "import UIKit\n@UIApplicationMain class AppDelegate {}\n",
    "README.md": "# Tapeo\n",
}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def repo(self, archivos):
        git(self.tmp, "init", "-q")
        for ruta, texto in archivos.items():
            w(self.tmp, ruta, texto)
        commit(self.tmp, "init", "2026-01-01T10:00:00")
        return cargar(str(self.tmp))


class TestTerraformTest(Base):
    def test_ruta_y_casos(self):
        self.assertTrue(es_ruta_de_test("tests/red.tftest.hcl"))
        self.assertTrue(es_ruta_de_test("modulo/red.tftest.hcl"))
        self.assertEqual(casos_en(TFTEST), 2)

    def test_repo_con_tftest_tiene_tests(self):
        r = self.repo({"main.tf": 'resource "aws_subnet" "privada" {}\n', "tests/red.tftest.hcl": TFTEST})
        h = next(h for h in modulo_repo.auditar(r).hallazgos if h.id == "repo.tests")
        self.assertGreater(h.fraccion, 0, h.detalle)
        self.assertIn("2 casos", h.detalle)

    def test_run_fuera_de_un_test_no_cuenta(self):
        self.assertEqual(casos_en('run "x" {\n}\n'.replace("run", "# run")), 0)


class TestFlutterPlataformas(Base):
    def test_android_e_ios_no_son_kotlin_ni_swift(self):
        r = self.repo(FLUTTER)
        self.assertNotIn("kotlin", r.stacks)
        tec = perfil_de(r, modulo_repo.auditar(r)).tecnologias
        self.assertIn("Dart", tec)
        self.assertIn("Flutter", tec)
        self.assertNotIn("Kotlin", tec)
        self.assertNotIn("Swift", tec)
        self.assertEqual([f for f in _fuentes(r) if f.startswith(("android/", "ios/"))], [])

    def test_kotlin_propio_en_un_proyecto_que_no_es_flutter_se_mantiene(self):
        r = self.repo({"build.gradle.kts": "plugins {}\n", "src/main/kotlin/App.kt": "fun main() {}\n", "README.md": "# x\n"})
        self.assertIn("Kotlin", perfil_de(r, modulo_repo.auditar(r)).tecnologias)

    def test_android_nativo_con_carpeta_android_sin_pubspec_se_mantiene(self):
        r = self.repo({"android/build.gradle": "x\n", "android/app/Main.kt": "class A\n", "README.md": "# x\n"})
        self.assertIn("Kotlin", perfil_de(r, modulo_repo.auditar(r)).tecnologias)


def _tests(r):
    return next(h for h in modulo_repo.auditar(r).hallazgos if h.id == "repo.tests")


class TestAndroidTestYApoyos(Base):
    def test_android_test_cuenta_como_tests(self):
        self.assertTrue(es_ruta_de_test("app/src/androidTest/java/com/x/ListaTest.kt"))
        r = self.repo({"app/src/androidTest/java/com/x/ListaTest.kt": "class ListaTest {\n@Test fun a() {}\n@Test fun b() {}\n@Test fun c() {}\n}\n",
                       "app/src/main/java/com/x/Main.kt": "fun main() {}\n"})
        h = _tests(r)
        self.assertGreater(h.fraccion, 0, h.detalle)
        self.assertIn("3 casos", h.detalle)

    def test_android_test_es_codigo_de_test_para_el_analisis_de_codigo(self):
        self.assertTrue(ES_TEST.search("app/src/androidTest/java/com/x/ListaTest.kt"))
        self.assertTrue(ES_TEST.search("app/src/androidTest/java/com/x/Helper.kt"))      # no solo el que acaba en Test

    def test_testcase_y_createsapplication_de_laravel_no_son_archivos_de_test(self):
        r = self.repo({"tests/TestCase.php": "<?php abstract class TestCase {}\n", "tests/CreatesApplication.php": "<?php trait CreatesApplication {}\n",
                       "tests/Feature/ReservaTest.php": "<?php class ReservaTest { public function test_a() {} }\n"})
        h = _tests(r)
        self.assertIn("1 archivo de test", h.detalle)
        self.assertEqual(h.fraccion, 0.3)

    def test_los_fakes_sin_casos_no_son_archivos_de_test(self):
        r = self.repo({"app/src/test/java/com/x/FakeRepositorio.kt": "class FakeRepositorio\n", "app/src/test/java/com/x/MockApi.kt": "class MockApi\n",
                       "app/src/test/java/com/x/ListaTest.kt": "class ListaTest {\n@Test fun a() {}\n}\n"})
        self.assertIn("1 archivo de test", _tests(r).detalle)

    def test_un_fake_con_casos_si_cuenta(self):
        r = self.repo({"app/src/test/java/com/x/FakeRepositorioTest.kt": "class FakeRepositorioTest {\n@Test fun a() {}\n}\n"})
        self.assertIn("1 archivo de test", _tests(r).detalle)


if __name__ == "__main__":
    unittest.main()
