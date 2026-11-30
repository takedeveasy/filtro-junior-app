"""Detección de tecnologías por la forma en que aparecen en un repo (rutas y dependencias), no por cómo se nombran en un CV."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import w

from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

CASOS = {
    "android-compose": ({
        "app/build.gradle.kts": 'plugins { id("org.jetbrains.kotlin.plugin.compose") }\ndependencies { implementation("androidx.compose.ui:ui") }',
        "app/src/main/AndroidManifest.xml": "<manifest/>",
        "app/src/main/java/Main.kt": "fun main() {}",
    }, {"Gradle", "Jetpack Compose", "Android", "Kotlin"}),
    "unity": ({
        "ProjectSettings/ProjectVersion.txt": "m_EditorVersion: 2022.3.1f1",
        "Assets/Scripts/Player.cs": "class Player {}",
    }, {"Unity", "C#"}),
    "flutter": ({"pubspec.yaml": "name: app\ndependencies:\n  flutter:\n    sdk: flutter\n", "lib/main.dart": "void main() {}"}, {"Flutter", "Dart"}),
    "laravel": ({"composer.json": '{"require": {"laravel/framework": "^10.0"}}', "artisan": "#!/usr/bin/env php"}, {"Laravel", "PHP"}),
    "csharp-sql": ({"App.csproj": '<Project><ItemGroup><PackageReference Include="Microsoft.Data.SqlClient" Version="5.1.0"/></ItemGroup></Project>',
                    "Program.cs": "class P {}"}, {"SQL", "SQL Server", "C#"}),
    "python-sql": ({"requirements.txt": "sqlalchemy==2.0\n", "main.py": "x = 1\n"}, {"SQL", "Python"}),
    "godot": ({"project.godot": "config_version=5", "player.gd": "extends Node"}, {"Godot"}),
    "infra": ({
        "main.tf": 'resource "null_resource" "a" {}',
        "ansible.cfg": "[defaults]",
        "playbook.yml": "- hosts: all",
    }, {"Terraform", "Ansible"}),
    "next": ({"package.json": '{"dependencies": {"next": "14.0.0", "react": "18"}}', "next.config.js": "module.exports = {}"}, {"Next.js", "React"}),
    "vite-tailwind": ({"package.json": '{"devDependencies": {"tailwindcss": "^3.4.0", "vite": "5"}}'}, {"Tailwind"}),
    "java-junit": ({
        "pom.xml": "<project><dependencies><dependency><artifactId>junit-jupiter</artifactId></dependency></dependencies></project>",
        "src/main/java/App.java": "class App {}",
    }, {"Maven", "JUnit", "Java"}),
}


class TestFirmasDeRepo(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def test_cada_caso_detecta_sus_tecnologias(self):
        for nombre, (archivos, esperadas) in CASOS.items():
            with self.subTest(nombre):
                carpeta = self.tmp / nombre
                for ruta, texto in archivos.items():
                    w(carpeta, ruta, texto)
                repo = cargar(str(carpeta))
                perfil = perfil_de(repo, modulo_repo.auditar(repo))
                self.assertLessEqual(esperadas, set(perfil.tecnologias), perfil.tecnologias)

    def test_la_cabecera_del_informe_nombra_el_stack_de_cualquier_proyecto(self):
        from filtro_junior.informes import comun
        for nombre in ("unity", "godot", "flutter", "next", "vite-tailwind"):
            with self.subTest(nombre):
                carpeta = self.tmp / ("c-" + nombre)
                for ruta, texto in CASOS[nombre][0].items():
                    w(carpeta, ruta, texto)
                repo = cargar(str(carpeta))
                cabecera = comun.meta(modulo_repo.auditar(repo))[0]
                self.assertNotIn("no detectado", cabecera)

    def test_unity_godot_e_infra_no_salen_como_stack_no_detectado(self):
        for nombre in ("unity", "godot", "infra"):
            with self.subTest(nombre):
                carpeta = self.tmp / ("s-" + nombre)
                for ruta, texto in CASOS[nombre][0].items():
                    w(carpeta, ruta, texto)
                repo = cargar(str(carpeta))
                informe = modulo_repo.auditar(repo)
                detalles = " ".join(r.detalle for r in informe.hallazgos)
                self.assertNotIn("Stack no detectado", detalles)


if __name__ == "__main__":
    unittest.main()
