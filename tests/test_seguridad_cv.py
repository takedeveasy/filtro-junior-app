"""Punto 4 del plan de mejoras · seguridad y CV: secretos en configuración, credenciales locales, SQL concatenado y CV sin texto."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixtures import commit, git, w
from test_cv import BUENO

from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos.cv.lectura import Documento
from filtro_junior.modulos.entrevista import codigo
from filtro_junior.modulos.repo.comprobacion import COMPROBACIONES
from filtro_junior.modulos.repo.repo import cargar
from filtro_junior.plan import ejecucion


def comprobar(id_, archivos):
    """Resultado de una comprobación de repo sobre un repositorio con esos archivos."""
    with tempfile.TemporaryDirectory() as t:
        git(t, "init", "-q")
        for ruta, texto in archivos.items():
            w(t, ruta, texto)
        commit(t, "init", "2026-10-01T10:00:00")
        return COMPROBACIONES[id_](cargar(t))


def secretos(archivos):
    return comprobar("repo.secretos", archivos)


class SecretosEnConfiguracionTest(unittest.TestCase):
    def test_una_contrasena_sin_comillas_en_un_properties(self):
        r = secretos({"src/main/resources/application.properties": "spring.datasource.url=jdbc:mysql://db.empresa.com/app\n"
                                                                    "spring.datasource.password=Zx81kLm3Qp77\n"})
        self.assertEqual(r.fraccion, 0)
        self.assertIn("application.properties:2", r.evidencia[0])

    def test_una_contrasena_en_un_yaml(self):
        r = secretos({"config/application.yml": "spring:\n  datasource:\n    username: app\n    password: Zx81kLm3Qp77\n"})
        self.assertEqual(r.fraccion, 0)

    def test_una_contrasena_dentro_de_una_cadena_de_conexion_de_appsettings(self):
        r = secretos({"appsettings.json": '{"ConnectionStrings": {"Default": "Server=db.empresa.com;Database=app;User Id=app;Password=Qw3rty9Lmn22;"}}\n'})
        self.assertEqual(r.fraccion, 0)

    def test_un_secreto_jwt_largo(self):
        r = secretos({"application.properties": "jwt.secret=k3Jd9sLmQ2xP7vBn4tYw8RfH5gAz1CeU6oIq\n"})
        self.assertEqual(r.fraccion, 0)

    def test_un_secreto_de_formato_real_se_penaliza_en_cualquier_archivo(self):
        r = secretos({"src/App.java": 'String clave = "AKIAJ3K5L7M9N2P4Q6R8";\n'})
        self.assertEqual(r.fraccion, 0)

    def test_las_credenciales_locales_evidentes_no_se_penalizan(self):
        r = secretos({
            "docker-compose.yml": "services:\n  db:\n    image: postgres:16\n    environment:\n      POSTGRES_PASSWORD: postgres\n"
                                  "      MYSQL_ROOT_PASSWORD: root\n",
            "src/main/resources/application.properties": "spring.datasource.url=jdbc:postgresql://localhost:5432/app\n"
                                                         "spring.datasource.username=postgres\nspring.datasource.password=postgres\n",
            "README.md": "Conecta con postgres://postgres:postgres@localhost:5432/app\n",
        })
        self.assertEqual(r.fraccion, 1, r.evidencia)

    def test_una_conexion_a_otro_servidor_con_contrasena_real_si_se_penaliza(self):
        r = secretos({"src/db.js": 'const url = "postgresql://admin:Zk93LpQ7vw@db.empresa.com/app";\n'})
        self.assertEqual(r.fraccion, 0)

    def test_lo_que_viene_del_entorno_no_es_un_secreto(self):
        r = secretos({"application.properties": "spring.datasource.password=${DB_PASSWORD}\njwt.secret=${JWT_SECRET:}\n"
                                                "security.token-expiration=3600000\napp.password-encoder=bcrypt\n"
                                                "app.token.file=/run/secrets/token\n",
                      "application.yml": "app:\n  password: ${DB_PASSWORD}\n  token-ttl: 3600\n"})
        self.assertEqual(r.fraccion, 1, r.evidencia)

    def test_los_textos_de_traduccion_no_son_secretos(self):
        r = secretos({"src/locales/es.json": '{"password": "Contraseña de la cuenta", "token": "Código de acceso"}\n',
                      "src/i18n/en.yml": "password: Account password here\n"})
        self.assertEqual(r.fraccion, 1, r.evidencia)

    def test_un_env_con_credenciales_locales_no_cuenta_como_secreto_versionado(self):
        r = comprobar("repo.env-versionado", {".env": "DB_USER=postgres\nDB_PASSWORD=postgres\n"})
        self.assertEqual(r.fraccion, 0.5)         # sigue sin deber estar en el repo, pero no es una credencial real
        self.assertFalse(r.critico)

    def test_un_env_con_una_clave_real_si_es_critico(self):
        r = comprobar("repo.env-versionado", {".env": "DB_PASSWORD=Zx81kLm3Qp77\n"})
        self.assertEqual(r.fraccion, 0)

    def test_una_contrasena_real_con_almohadilla_no_se_corta(self):
        r = comprobar("repo.env-versionado", {".env": "DB_USERNAME=root\nDB_PASSWORD=Xk9#mQ2vL7pR!zT4\n"})
        self.assertEqual(r.fraccion, 0)


class SqlConcatenadoTest(unittest.TestCase):
    def hechos(self, ruta, texto):
        return [h for h in codigo._en_el_codigo(None, ruta, texto) if h.tipo == "sql-concatenado"]

    def test_java(self):
        self.assertEqual(len(self.hechos("A.java", 'em.createQuery("SELECT u FROM User u WHERE u.name = \'" + name + "\'");\n')), 1)
        self.assertEqual(len(self.hechos("A.java", 'String q = String.format("SELECT * FROM users WHERE id = %d", id);\n')), 1)

    def test_una_cadena_partida_en_varias_lineas(self):
        texto = 'String q = "SELECT * FROM users " +\n    "WHERE name = \'" + name + "\'";\n'
        self.assertEqual(len(self.hechos("A.java", texto)), 1)

    def test_csharp_interpolado_y_concatenado(self):
        self.assertEqual(len(self.hechos("A.cs", 'var cmd = new SqlCommand($"SELECT * FROM Users WHERE Id = {id}", conn);\n')), 1)
        self.assertEqual(len(self.hechos("A.cs", 'var cmd = new SqlCommand("SELECT * FROM Users WHERE Id = " + id, conn);\n')), 1)

    def test_php(self):
        self.assertEqual(len(self.hechos("a.php", '$r = mysqli_query($c, "SELECT * FROM users WHERE id = $id");\n')), 1)
        self.assertEqual(len(self.hechos("a.php", '$r = mysqli_query($c, "SELECT * FROM users WHERE id = " . $id);\n')), 1)

    def test_las_consultas_con_parametros_no_se_marcan(self):
        for ruta, texto in (("A.java", 'em.createQuery("SELECT u FROM User u WHERE u.name = :name");\n'),
                            ("A.java", 'String q = "SELECT * FROM users " + "WHERE id = ?";\n'),
                            ("A.cs", 'var cmd = new SqlCommand("SELECT * FROM Users WHERE Id = @id", conn);\n'),
                            ("a.php", '$s = $pdo->prepare("SELECT * FROM users WHERE id = ?");\n')):
            self.assertEqual(self.hechos(ruta, texto), [], texto)

    def test_php_solo_se_mira_en_archivos_php(self):
        self.assertEqual(self.hechos("a.js", 'const precio = "SELECT es una palabra y $5 un precio";\n'), [])


class CVSinTextoTest(unittest.TestCase):
    def test_un_cv_que_es_una_imagen_no_tiene_nota(self):
        informe = modulo_cv.analizar(Documento("", 1, "pdf"), "canva.pdf")
        self.assertFalse(informe.puntua)
        self.assertEqual(informe.nota, -1)
        self.assertEqual(informe.etiqueta, "No puedo leer tu CV")
        self.assertIn("PDF con texto", informe.resumen)
        self.assertEqual([h.id for h in informe.hallazgos], ["cv.texto-plano"])

    def test_un_texto_plano_vacio_no_se_achaca_a_un_pdf_escaneado(self):
        for formato, nombre in (("txt", "cv.txt"), ("md", "cv.md")):
            informe = modulo_cv.analizar(Documento("  \n\n", 0, formato), nombre)
            self.assertFalse(informe.puntua)
            self.assertEqual("Tu CV está vacío", informe.etiqueta)
            self.assertNotIn("escaneado", informe.resumen)
            self.assertNotIn("imagen", informe.resumen)
            self.assertIn("vacío", informe.resumen)

    def test_el_texto_corrupto_tampoco_se_puntua(self):
        informe = modulo_cv.analizar(Documento("(cid:12)(cid:45)" * 20 + " Ana Pérez", 1, "pdf"), "raro.pdf")
        self.assertFalse(informe.puntua)

    def test_un_cv_corto_pero_de_texto_si_se_puntua(self):
        corto = "Pedro Gómez\nCFGS DAM\nPrácticas en empresa de software haciendo tareas de desarrollo variadas durante tres meses\nJava, SQL y Git\n" * 3
        informe = modulo_cv.analizar(Documento(corto, 1, "txt"), "cv.txt")
        self.assertTrue(informe.puntua)

    def test_un_cv_normal_sigue_igual(self):
        informe = modulo_cv.analizar(Documento(BUENO, None, "txt"), "cv.txt")
        self.assertTrue(informe.puntua)
        self.assertGreater(len(informe.hallazgos), 5)


class EnElPlanTest(unittest.TestCase):
    def test_un_cv_sin_texto_no_entra_en_las_notas_y_se_explica_en_los_problemas(self):
        from filtro_junior.plan import calculo
        ej = ejecucion.Ejecucion()
        ej.documento = Documento("", 1, "pdf")
        ej.cv = modulo_cv.analizar(ej.documento, "canva.pdf")
        ej.problemas.append(ejecucion.Problema("cv", "canva.pdf", "No puedo leer tu CV.", "Expórtalo con texto."))
        notas, _ = calculo._notas_de_areas(ej, set())
        self.assertNotIn("cv", notas)
        self.assertEqual(calculo._items(ej), [])


if __name__ == "__main__":
    unittest.main()
