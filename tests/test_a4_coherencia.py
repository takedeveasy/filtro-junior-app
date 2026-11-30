"""A-4 (G8): coherencia sin falsos positivos: MySQL por el .env, SQL por Room/@Query/Django, y «Demo» dentro de un nombre propio no es una demo."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import w

from filtro_junior.modulos import coherencia
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia import PerfilRepo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

CASOS = {
    "laravel-mysql-env": ({"composer.json": '{"require": {"laravel/framework": "^10.0"}}', "artisan": "#!/usr/bin/env php",
                           ".env.example": "APP_NAME=Reservas\nDB_CONNECTION=mysql\nDB_HOST=127.0.0.1\n"}, {"MySQL", "SQL"}),
    "laravel-mysql-config": ({"composer.json": '{"require": {"laravel/framework": "^10.0"}}', "artisan": "#!/usr/bin/env php",
                              "config/database.php": "<?php return ['default' => env('DB_CONNECTION', 'mysql')];"}, {"MySQL"}),
    "android-room": ({"app/build.gradle.kts": 'dependencies { implementation("androidx.room:room-runtime:2.6.0") }',
                      "app/src/main/AndroidManifest.xml": "<manifest/>", "app/src/main/java/Dao.kt": "interface D"}, {"SQL"}),
    "android-query": ({"app/src/main/java/Dao.kt": '@Dao interface D { @Query("SELECT * FROM t") fun todos(): List<T> }',
                       "app/src/main/AndroidManifest.xml": "<manifest/>"}, {"SQL"}),
    "django-orm": ({"requirements.txt": "django==5.0\n", "app/settings.py": "DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3'}}\n",
                    "manage.py": "import django"}, {"SQL", "Python"}),
}


class TestTecnologiasDeBaseDeDatos(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))

    def test_cada_caso_detecta_su_base_de_datos(self):
        for nombre, (archivos, esperadas) in CASOS.items():
            with self.subTest(nombre):
                carpeta = self.tmp / nombre
                for ruta, texto in archivos.items():
                    w(carpeta, ruta, texto)
                repo = cargar(str(carpeta))
                perfil = perfil_de(repo, modulo_repo.auditar(repo))
                self.assertLessEqual(esperadas, set(perfil.tecnologias), perfil.tecnologias)

    def test_un_laravel_con_sqlite_no_es_mysql(self):
        w(self.tmp, "composer.json", '{"require": {"laravel/framework": "^11.0"}}')
        w(self.tmp, "artisan", "#!/usr/bin/env php")
        w(self.tmp, ".env.example", "DB_CONNECTION=sqlite\n")
        repo = cargar(str(self.tmp))
        self.assertNotIn("MySQL", perfil_de(repo, modulo_repo.auditar(repo)).tecnologias)


class TestDemoEnUnNombrePropio(unittest.TestCase):
    def dices(self, linea):
        informe = coherencia.analizar(Documento(f"Ana Pérez\nJava, Git\n{linea}\n", 1, "pdf"), "cv.pdf", [PerfilRepo(nombre="apuntes", tecnologias=["Python"])], "")
        return " | ".join(informe.extra["dices_sin_demostrar"])

    def test_demo_con_mayuscula_dentro_de_un_nombre_no_cuenta(self):
        for linea in ("Prácticas en el Restaurante Demo de Valencia", "App para la Taberna Demo S.L.", "Cliente: Demo Estudio"):
            self.assertNotIn("una demo", self.dices(linea), linea)

    def test_lo_que_ya_contaba_sigue_contando(self):
        for linea in ("Demo: https://ana.vercel.app", "Proyecto con demo desplegada", "Mira la demo.", "App desplegada en Vercel"):
            self.assertIn("una demo", self.dices(linea), linea)


if __name__ == "__main__":
    unittest.main()
