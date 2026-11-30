"""Los consejos y la entrevista de un proyecto que no es web con Node no hablan de Vercel, npm ni ESLint."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import w

from filtro_junior import red
from filtro_junior.modulos import entrevista as modulo_entrevista
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

NL = chr(10)
PROHIBIDO = re.compile(r"Vercel|Netlify|\bnpm\b|pnpm|ESLint|package-lock|FROM node|process\.env|PistaLibre|reservas-api|Fastify|misma pista|Reservas API|reservas", re.I)

PROYECTOS = {
    "java-sin-web": ("otro", {"pom.xml": "<project><artifactId>calc</artifactId></project>", "src/main/java/Calc.java": "class Calc {}", "README.md": "# Calc\n"}),
    "script-python": ("otro", {"requirements.txt": "requests\n", "main.py": "print(1)\n", "README.md": "# Script\n"}),
    "unity": ("videojuego", {"ProjectSettings/ProjectVersion.txt": "m_EditorVersion: 2022.3.1f1", "Assets/Player.cs": "class Player {}", "README.md": "# Juego\n"}),
    "godot": ("videojuego", {"project.godot": "config_version=5", "player.gd": "extends Node", "README.md": "# Juego\n"}),
    "infra": ("infra", {"main.tf": 'resource "null_resource" "a" {}', "README.md": "# Infra\n"}),
    "android": ("movil", {"app/build.gradle.kts": 'plugins { id("com.android.application") }', "app/src/main/AndroidManifest.xml": "<manifest/>", "README.md": "# App\n"}),
}


def textos(informe):
    return "\n".join(f"{h.por_que}\n{h.como}\n{h.ejemplo}" for h in informe.hallazgos if h.fraccion is None or h.fraccion < 0.999)


class TestSinNodeEnProyectosQueNoLoSon(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def test_informe_y_entrevista_sin_textos_de_node(self):
        for nombre, (clase, archivos) in PROYECTOS.items():
            with self.subTest(nombre):
                carpeta = self.tmp / nombre
                for ruta, texto in archivos.items():
                    w(carpeta, ruta, texto)
                repo = cargar(str(carpeta))
                self.assertEqual(repo.clase, clase)
                informe = modulo_repo.auditar(repo)
                self.assertIsNone(PROHIBIDO.search(textos(informe)), PROHIBIDO.search(textos(informe)))
                perfil = perfil_de(repo, informe, str(carpeta))
                entrevista = modulo_entrevista.analizar(repo, informe, perfil)
                texto = json.dumps(entrevista.extra["preguntas"], ensure_ascii=False)
                self.assertIsNone(PROHIBIDO.search(texto), PROHIBIDO.search(texto))

    def test_un_proyecto_node_sigue_con_sus_consejos(self):
        carpeta = self.tmp / "node"
        w(carpeta, "package.json", '{"name": "x", "dependencies": {"express": "4"}}')
        w(carpeta, "README.md", "# X\n")
        informe = modulo_repo.auditar(cargar(str(carpeta)))
        self.assertRegex(textos(informe), r"npm|node_modules")


    def test_escritorio_con_release_no_dice_desplegado_ni_online(self):
        carpeta = self.tmp / "escritorio"
        w(carpeta, "App.xaml", "<Application/>")
        w(carpeta, "README.md", NL.join(["# Inventario", "", "Gestiona el inventario de un taller pequeño sin hojas de cálculo.", "",
                                         "[Descargar](https://github.com/ana/inventario/releases)", ""]))
        repo = cargar(str(carpeta))
        repo.online = True      # A-3: sin --online la release solo es una demo «posible»; aquí se da por comprobada
        with mock.patch.object(red, "probe", return_value="ok"):
            informe = modulo_repo.auditar(repo)
        perfil = perfil_de(repo, informe, str(carpeta))
        self.assertEqual(perfil.clase, "escritorio")
        self.assertTrue(perfil.demo)
        entrevista = modulo_entrevista.analizar(repo, informe, perfil)
        texto = json.dumps(entrevista.extra, ensure_ascii=False)
        self.assertNotRegex(texto, r"(?i)desplegado y se puede probar|demo online")
        self.assertIn("instalador descargable", texto)

    def test_readme_de_vite_no_llega_al_pitch(self):
        carpeta = self.tmp / "vite"
        w(carpeta, "package.json", '{"dependencies": {"react": "18"}, "devDependencies": {"vite": "5"}}')
        w(carpeta, "README.md", NL.join(["# React + Vite", "", "This template provides a minimal setup to get React working in Vite with HMR and some ESLint rules.", ""]))
        repo = cargar(str(carpeta))
        informe = modulo_repo.auditar(repo)
        perfil = perfil_de(repo, informe, str(carpeta))
        entrevista = modulo_entrevista.analizar(repo, informe, perfil)
        self.assertNotIn("This template", json.dumps(entrevista.extra, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
