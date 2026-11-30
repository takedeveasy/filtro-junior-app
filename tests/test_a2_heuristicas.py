"""A-2 (G14, G11 b, G23): heurísticas del repo sin falsos positivos: README, decisiones, linter, lockfile, .gitignore, tipado y monorepo."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import commit, git, w

from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

INTRO = "# Reservas\n\nAplicación para gestionar las reservas de pistas deportivas de un club pequeño, con disponibilidad en tiempo real y avisos.\n\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def repo(self, archivos, carpeta=None):
        raiz = carpeta or self.tmp
        git(raiz, "init", "-q")
        for ruta, texto in archivos.items():
            w(raiz, ruta, texto)
        commit(raiz, "init", "2026-01-01T10:00:00")
        return cargar(str(raiz))

    def hallazgo(self, r, id_corto):
        return next(h for h in modulo_repo.auditar(r).hallazgos if h.id == "repo." + id_corto)


class TestReadme(Base):
    def test_una_lista_de_tecnologias_bajo_cualquier_titulo_es_el_stack(self):
        r = self.repo({"README.md": INTRO + "## Qué incluye\n\n- Java 17, Spring Boot y PostgreSQL\n"})
        self.assertEqual(self.hallazgo(r, "readme-stack").fraccion, 1)

    def test_una_sola_tecnologia_suelta_no_es_una_lista(self):
        r = self.repo({"README.md": INTRO + "## Notas\n\nEscrita en Java.\n"})
        self.assertEqual(self.hallazgo(r, "readme-stack").fraccion, 0)

    def test_lanzar_correr_y_run_con_comando_son_arrancar(self):
        for titulo in ("## Lanzar la aplicación", "## Cómo correr el proyecto", "## Levantar el entorno"):
            with self.subTest(titulo):
                w(self.tmp, "README.md", INTRO + titulo + "\n\n```\nnpm start\n```\n")
                r = cargar(str(self.tmp))
                self.assertEqual(self.hallazgo(r, "readme-arrancar").fraccion, 1)

    def test_run_con_dos_puntos_y_comando_bajo_otro_titulo(self):
        r = self.repo({"README.md": INTRO + "## Notas\n\nRun:\n\n```\nnpm start\n```\n"})
        self.assertEqual(self.hallazgo(r, "readme-arrancar").fraccion, 1)

    def test_correo_en_un_titulo_no_es_correr(self):
        r = self.repo({"README.md": INTRO + "## Contacto por correo\n\n```\nhola@ejemplo.es\n```\n"})
        self.assertEqual(self.hallazgo(r, "readme-arrancar").fraccion, 0.5)


class TestDecisiones(Base):
    def test_docs_decisiones_md_cuenta(self):
        r = self.repo({"README.md": INTRO, "docs/decisiones.md": "# Decisiones\n\nElegí SQLite porque es un proyecto pequeño.\n"})
        self.assertEqual(self.hallazgo(r, "decisiones").fraccion, 0.6)


class TestLinter(Base):
    def test_pint_json_y_laravel_pint(self):
        r = self.repo({"README.md": INTRO, "pint.json": "{}"})
        self.assertEqual(self.hallazgo(r, "linter").fraccion, 1)
        w(self.tmp, "composer.json", '{"require-dev": {"laravel/pint": "^1.0"}}')
        (self.tmp / "pint.json").unlink()
        self.assertEqual(self.hallazgo(cargar(str(self.tmp)), "linter").fraccion, 1)

    def test_dotnet_format_en_el_ci(self):
        r = self.repo({"README.md": INTRO, "App.csproj": "<Project/>", "Program.cs": "class P {}",
                       ".github/workflows/ci.yml": "on: push\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - run: dotnet format --verify-no-changes\n"})
        self.assertEqual(self.hallazgo(r, "linter").fraccion, 1)


class TestLockfile(Base):
    def test_go_sin_dependencias_externas_no_pide_lockfile(self):
        r = self.repo({"README.md": INTRO, "go.mod": "module ejemplo.com/uptime\n\ngo 1.22\n", "main.go": "package main\nfunc main() {}\n"})
        self.assertIsNone(self.hallazgo(r, "lockfile").fraccion)

    def test_js_sin_dependencias_no_pide_lockfile(self):
        r = self.repo({"README.md": INTRO, "package.json": '{"name": "x", "scripts": {"start": "node index.js"}}', "index.js": "console.log(1)\n"})
        self.assertIsNone(self.hallazgo(r, "lockfile").fraccion)

    def test_con_dependencias_sigue_pidiendolo(self):
        r = self.repo({"README.md": INTRO, "package.json": '{"name": "x", "dependencies": {"express": "^4"}}', "index.js": "console.log(1)\n"})
        self.assertEqual(self.hallazgo(r, "lockfile").fraccion, 0)


class TestGitignore(Base):
    def test_env_backup_no_cubre_env(self):
        r = self.repo({"README.md": INTRO, "composer.json": "{}", "artisan": "x", ".env.example": "APP_KEY=\n", ".gitignore": ".env.backup\n/vendor\n"})
        h = self.hallazgo(r, "gitignore")
        self.assertLess(h.fraccion, 1, h.detalle)
        self.assertIn(".env", h.detalle)

    def test_env_como_linea_completa_si_lo_cubre(self):
        for linea in (".env", "/.env", ".env*", "**/.env"):
            with self.subTest(linea):
                w(self.tmp, ".gitignore", f"{linea}\n")
                if not (self.tmp / "README.md").exists():
                    self.repo({"README.md": INTRO, "composer.json": "{}", "artisan": "x", ".env.example": "APP_KEY=\n"})
                self.assertEqual(self.hallazgo(cargar(str(self.tmp)), "gitignore").fraccion, 1)

    def test_sin_uso_de_env_no_se_pide(self):
        r = self.repo({"README.md": INTRO, "go.mod": "module x\n\ngo 1.22\n", "main.go": "package main\nfunc main() {}\n", ".gitignore": "bin/\n"})
        self.assertEqual(self.hallazgo(r, "gitignore").fraccion, 1)


class TestTipado(Base):
    def test_el_javascript_de_las_plantillas_de_laravel_no_pide_tipos(self):
        r = self.repo({"README.md": INTRO, "composer.json": '{"require": {"laravel/framework": "^10"}}', "artisan": "x", "app/Http/X.php": "<?php class X {}",
                       "resources/js/app.js": "import './bootstrap';\n", "resources/js/bootstrap.js": "window.x = 1;\n"})
        self.assertIsNone(self.hallazgo(r, "tipado").fraccion)

    def test_un_proyecto_de_javascript_sigue_sin_tipos(self):
        r = self.repo({"README.md": INTRO, "package.json": '{"name": "x"}', "index.js": "console.log(1)\n"})
        self.assertEqual(self.hallazgo(r, "tipado").fraccion, 0)


class TestMonorepo(Base):
    def test_una_subcarpeta_de_un_repo_mayor_avisa_de_lo_que_no_cuenta(self):
        self.repo({"README.md": INTRO, "LICENSE": "MIT", ".github/workflows/ci.yml": "on: push\n", "back/main.py": "x = 1\n", "back/README.md": INTRO})
        informe = modulo_repo.auditar(cargar(str(self.tmp / "back")))
        self.assertTrue([a for a in informe.avisos if "subcarpeta" in a and "raíz" in a], informe.avisos)

    def test_la_subcarpeta_hereda_licencia_ci_y_readme_de_la_raiz(self):
        ci = "on: push\njobs:\n  t:\n    steps:\n      - run: pytest\n"
        self.repo({"README.md": INTRO, "LICENSE": "MIT License\n" * 5, ".github/workflows/ci.yml": ci, "back/main.py": "x = 1\n"})
        sub = cargar(str(self.tmp / "back"))
        self.assertTrue(sub.existe("LICENSE"))
        self.assertTrue(sub.existe(".github/workflows/ci.yml"))
        self.assertIn("MIT", sub.leer("LICENSE"))
        self.assertTrue(sub.readme.startswith("# Reservas"))
        self.assertEqual("README.md", sub.ruta_readme)
        self.assertEqual("ok", self.hallazgo(sub, "licencia").estado)

    def test_el_readme_propio_de_la_subcarpeta_manda(self):
        propio = INTRO + "propio\n"
        self.repo({"README.md": INTRO, "back/main.py": "x = 1\n", "back/README.md": propio})
        sub = cargar(str(self.tmp / "back"))
        self.assertTrue(sub.readme.endswith("propio\n"))
        self.assertNotIn("README.md", sub.heredados)

    def test_la_raiz_no_hereda_nada(self):
        r = self.repo({"README.md": INTRO, "LICENSE": "MIT", "back/main.py": "x = 1\n"})
        self.assertEqual({}, r.heredados)

    def test_la_raiz_no_avisa(self):
        self.repo({"README.md": INTRO, "back/main.py": "x = 1\n"})
        self.assertEqual([], [a for a in modulo_repo.auditar(cargar(str(self.tmp))).avisos if "subcarpeta" in a])


if __name__ == "__main__":
    unittest.main()
