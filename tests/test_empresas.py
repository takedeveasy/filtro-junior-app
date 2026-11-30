"""filtro empresas: agrega empresas a partir de perfiles públicos, sin guardar personas."""
import csv
import io
import json
import os
import socket
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior import cli, red
from filtro_junior.informes import json as informe_json
from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import empresas as modulo_empresas
from filtro_junior.modulos.empresas import radar
from filtro_junior.nucleo import datos

USUARIOS = {
    "ana": {"company": "@acme-labs"}, "luis": {"company": "Acme Labs S.L."}, "eva": {"company": "Freelance"},
    "raul": {"company": "Universitat Politècnica de València"}, "sara": {"company": "Nube Software | ex-@otra"},
    "pau": {"company": None}, "marta": {"company": "nube software"},
    "acme-labs": {"name": "Acme Labs", "html_url": "https://github.com/acme-labs", "blog": "acme.example", "public_repos": 12},
    "orgsola": {"name": "Org Sola", "html_url": "https://github.com/orgsola", "blog": "", "public_repos": 3},
}

# Sin `--carpeta`, `empresas` busca la candidatura desde la carpeta actual: los tests de «sin token» no deben leer la `mi-candidatura` real.
def sin_token_guardado():
    return mock.patch("filtro_junior.cli._token_guardado", return_value=None)


def github_falso(ruta, token=None, cuerpo=None, crudo=False):
    if ruta.startswith("/search/users"):
        if "type%3Aorg" in ruta:
            return {"total_count": 2, "items": [{"login": "acme-labs"}, {"login": "orgsola"}]}
        if "language%3Ajava" in ruta:
            return {"total_count": 5, "items": [{"login": x} for x in ("ana", "luis", "eva", "raul", "sara")]}
        return {"total_count": 3, "items": [{"login": x} for x in ("ana", "pau", "marta")]}
    return USUARIOS.get(ruta.rsplit("/", 1)[-1], {})


class TestRadar(unittest.TestCase):
    def setUp(self):
        self.gh = mock.patch.object(red, "github", side_effect=github_falso).start()
        mock.patch.object(radar.time, "sleep").start()
        self.addCleanup(mock.patch.stopall)

    def buscar(self, ciudades, lenguajes, **kw):
        return modulo_empresas.buscar(ciudades, lenguajes, "t", **kw)

    def test_limpia_nombres_de_empresa(self):
        self.assertEqual(radar.limpiar_empresa("@acme"), "acme")
        self.assertEqual(radar.limpiar_empresa("Acme Labs S.L."), "Acme Labs")
        self.assertEqual(radar.limpiar_empresa("Nube Software | ex-@otra"), "Nube Software")
        for no in ("Freelance", "estudiante", "-", "", None, "self-employed", "Open to work"):
            self.assertIsNone(radar.limpiar_empresa(no), no)

    def test_cuenta_empresas_y_une_variantes(self):
        res = radar.ejecutar(["valencia"], ["java", "typescript"], "t", max_perfiles=10)
        acme = next(c for c in res.empresas if radar.clave(c.nombre) == "acmelabs")
        self.assertEqual(acme.nombre, "Acme Labs")
        self.assertEqual(acme.perfiles, 2)
        self.assertEqual(acme.web, "https://acme.example")
        self.assertEqual(acme.github, "https://github.com/acme-labs")
        self.assertEqual(acme.lenguajes, {"java", "typescript"})
        nube = next(c for c in res.empresas if radar.clave(c.nombre) == "nubesoftware")
        self.assertEqual(nube.perfiles, 2)

    def test_marca_centros_educativos_y_los_pone_al_final(self):
        res = radar.ejecutar(["valencia"], ["java"], "t", max_perfiles=10)
        upv = next(c for c in res.empresas if "Universitat" in c.nombre)
        self.assertEqual(upv.tipo, "Centro educativo")
        self.assertEqual(res.empresas[-1].tipo, "Centro educativo")

    def test_las_organizaciones_sin_perfiles_tambien_salen(self):
        res = radar.ejecutar(["valencia"], ["java"], "t", max_perfiles=10)
        sola = next(c for c in res.empresas if c.nombre == "Org Sola")
        self.assertEqual(sola.perfiles, 0)

    def test_nunca_guarda_usuarios_de_personas(self):
        informe = self.buscar(["valencia"], ["java", "typescript"], max_perfiles=10)
        volcado = informe_json.renderizar(informe) + modulo_empresas.a_csv(informe) + informe_md.renderizar(informe) + repr(informe.extra)
        for persona in ("ana", "luis", "eva", "raul", "sara", "pau", "marta"):
            self.assertNotRegex(volcado, rf"\b{persona}\b")

    def test_el_informe_no_puntua_y_lleva_las_empresas_en_extra(self):
        informe = self.buscar(["valencia"], ["java"], max_perfiles=10)
        self.assertEqual((informe.modulo, informe.nota, informe.letra, informe.hallazgos, informe.categorias), ("empresas", -1, "", [], []))
        self.assertFalse(informe.puntua)
        self.assertEqual(informe.prioridades, [])
        nombres = [f["nombre"] for f in informe.extra["empresas"]]
        self.assertIn("Acme Labs", nombres)
        self.assertEqual(set(informe.extra["empresas"][0]), {"nombre", "tipo", "perfiles", "lenguajes", "web", "github", "linkedin"})
        self.assertEqual(informe.extra["ciudades"], ["valencia"])

    def test_csv_tiene_el_formato_del_tracker(self):
        informe = self.buscar(["valencia"], ["java"], max_perfiles=10)
        filas = list(csv.DictReader(io.StringIO(modulo_empresas.a_csv(informe))))
        # la fuente de verdad del formato es datos/tracker.json, no otro repositorio
        tracker = json.loads(datos.leer_recurso("datos/tracker.json").decode("utf-8"))["columnas"]
        self.assertEqual(list(filas[0].keys()), tracker)
        self.assertEqual(modulo_empresas.a_csv(informe).splitlines()[0], ",".join(tracker))
        self.assertEqual(filas[0]["estado"], "Por investigar")
        self.assertTrue(all(f["empresa"] and f["enlace"] for f in filas))

    def test_ciudades_con_espacio_van_entre_comillas(self):
        radar.ejecutar(["san sebastián"], [], "t", max_perfiles=5, max_orgs=0)
        primera = self.gh.call_args_list[0].args[0]
        self.assertIn("location%3A%22san%20sebasti", primera)

    def test_avisa_si_la_busqueda_se_queda_corta_o_vacia(self):
        self.assertTrue(any("--max" in a for a in self.buscar(["valencia"], ["java"], max_perfiles=2).avisos))
        with mock.patch.object(red, "github", return_value={"total_count": 0, "items": []}):
            vacio = self.buscar(["nowhere"], [], max_perfiles=5)
        self.assertTrue(any("No he encontrado empresas" in a for a in vacio.avisos))
        self.assertEqual(vacio.extra["empresas"], [])


class TestComandoEmpresas(unittest.TestCase):
    def setUp(self):
        mock.patch.object(red, "github", side_effect=github_falso).start()
        mock.patch.object(radar.time, "sleep").start()
        self.addCleanup(mock.patch.stopall)

    def ejecutar(self, *argv):
        salida, error = io.StringIO(), io.StringIO()
        with redirect_stdout(salida), redirect_stderr(error):
            codigo = cli.main(list(argv))
        return codigo, salida.getvalue(), error.getvalue()

    def test_sin_token_explica_como_conseguirlo(self):
        with mock.patch("filtro_junior.red.token_github", return_value=None), sin_token_guardado():
            codigo, _, error = self.ejecutar("empresas", "--ciudad", "valencia")
        self.assertEqual(codigo, 2)
        for pista in ("GITHUB_TOKEN", "sin permisos", "gh auth login", "settings/personal-access-tokens"):
            self.assertIn(pista, error)
        self.assertNotIn("Traceback", error)

    def test_token_del_entorno_o_de_gh(self):
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "", "GH_TOKEN": "del-entorno"}):
            self.assertEqual(red.token_github(), "del-entorno")
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "", "GH_TOKEN": ""}), mock.patch("shutil.which", return_value=None):
            self.assertIsNone(red.token_github())
        ejecucion = mock.Mock(stdout="token-de-gh\n")
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "", "GH_TOKEN": ""}), mock.patch("shutil.which", return_value="gh"), \
                mock.patch("subprocess.run", return_value=ejecucion):
            self.assertEqual(red.token_github(), "token-de-gh")

    def test_escribe_csv_json_html_y_markdown(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("filtro_junior.red.token_github", return_value="t"):
            codigo, salida, _ = self.ejecutar("empresas", "--ciudad", "valencia", "--lenguaje", "Java", "--csv", f"{d}/r.csv", "--json", f"{d}/r.json",
                                              "--html", f"{d}/r.html", "--md", f"{d}/r.md", "--sin-color")
            self.assertEqual(codigo, 0)
            self.assertIn("4 empresas", salida)
            self.assertIn("Acme Labs", salida)
            self.assertNotIn("NOTA", salida)
            datos_json = json.loads(Path(f"{d}/r.json").read_text(encoding="utf-8"))
            self.assertEqual((datos_json["herramienta"], datos_json["modulo"], datos_json["nota"]), ("filtro-junior", "empresas", -1))
            self.assertEqual(datos_json["extra"]["lenguajes"], ["java"])
            self.assertTrue(Path(f"{d}/r.csv").read_text(encoding="utf-8").startswith("fecha,empresa"))
            self.assertIn("Acme Labs", Path(f"{d}/r.html").read_text(encoding="utf-8"))
            self.assertIn("| Acme Labs |", Path(f"{d}/r.md").read_text(encoding="utf-8"))

    def test_json_por_stdout_no_escribe_nada_mas(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("filtro_junior.red.token_github", return_value="t"):
            csv_ruta = Path(d, "r.csv")
            codigo, salida, _ = self.ejecutar("empresas", "--ciudad", "valencia", "--json", "-", "--csv", str(csv_ruta))
            self.assertEqual(codigo, 0)
            self.assertEqual(json.loads(salida)["modulo"], "empresas")
            self.assertFalse(csv_ruta.exists())

    def test_g11_avisa_de_que_tarda_minutos_y_de_que_usa_el_token_de_gh(self):
        entorno = {k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GH_TOKEN")}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, entorno, clear=True), sin_token_guardado(), \
                mock.patch("shutil.which", return_value="/usr/bin/gh"), \
                mock.patch("subprocess.run", return_value=mock.Mock(stdout="token-de-gh\n")):
            codigo, _, error = self.ejecutar("empresas", "--ciudad", "valencia", "--usar-gh", "--sin-informe", "--csv", str(Path(d, "e.csv")))
        self.assertEqual(codigo, 0, error)
        self.assertIn("minutos", error)
        self.assertIn("token de tu sesión de gh", error)
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {**entorno, "GITHUB_TOKEN": "mio"}, clear=True):
            _, _, error = self.ejecutar("empresas", "--ciudad", "valencia", "--sin-informe", "--csv", str(Path(d, "e.csv")))
        self.assertNotIn("sesión de gh", error)

    def test_g25_sin_usar_gh_el_token_de_la_sesion_no_se_toca(self):
        entorno = {k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GH_TOKEN")}
        with mock.patch.dict(os.environ, entorno, clear=True), sin_token_guardado(), mock.patch("shutil.which", return_value="/usr/bin/gh"), \
                mock.patch("subprocess.run", return_value=mock.Mock(stdout="token-de-gh\n")) as ejecutar_gh:
            codigo, _, error = self.ejecutar("empresas", "--ciudad", "valencia", "--sin-informe", "--csv", os.devnull)
        self.assertEqual(codigo, 2)
        for pista in ("GITHUB_TOKEN", "--usar-gh", "gh auth login"):
            self.assertIn(pista, error)
        ejecutar_gh.assert_not_called()

    def test_g25_el_token_guardado_en_la_candidatura_sirve(self):
        entorno = {k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GH_TOKEN")}
        with tempfile.TemporaryDirectory() as d:
            carpeta = Path(d, "mi-candidatura")
            self.ejecutar("inicio", "--no-interactivo", "--carpeta", str(carpeta), "--nombre", "Ana Pérez", "--formacion", "fp", "--ciudad", "Valencia")
            ruta = carpeta / "candidatura.json"
            guardado = json.loads(ruta.read_text(encoding="utf-8"))
            guardado["token_github"] = "ghp_guardado"
            ruta.write_text(json.dumps(guardado), encoding="utf-8")
            with mock.patch.dict(os.environ, entorno, clear=True), mock.patch("shutil.which", return_value=None):
                codigo, _, error = self.ejecutar("empresas", "--ciudad", "valencia", "--carpeta", str(carpeta), "--sin-informe", "--csv", str(Path(d, "e.csv")))
        self.assertEqual(codigo, 0, error)
        self.assertNotIn("sesión de gh", error)

    def test_ayuda_con_ejemplos_y_opciones_comunes(self):
        salida = io.StringIO()
        with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
            cli.main(["empresas", "--help"])
        self.assertEqual(cm.exception.code, 0)
        for opcion in ("--ciudad", "--lenguaje", "--max", "--max-orgs", "--csv", "--top", "--html", "--md", "--json", "--sin-informe", "--abrir", "--sin-color"):
            self.assertIn(opcion, salida.getvalue())
        self.assertIn("ejemplos:", salida.getvalue())
        self.assertIn("gh auth login", salida.getvalue())


class TestTimeoutDeRed(unittest.TestCase):
    def test_g11_un_timeout_no_es_no_hay_conexion(self):
        for fallo in (socket.timeout("timed out"), urllib.error.URLError(socket.timeout("timed out"))):
            with mock.patch("urllib.request.urlopen", side_effect=fallo):
                for llamada in (lambda: red.github("/x", "t"), lambda: red.descargar("https://api.github.com/x")):
                    with self.assertRaises(red.ErrorGitHub) as cm:
                        llamada()
                    self.assertIn("no responde", str(cm.exception))
                    self.assertNotIn("No hay conexión", str(cm.exception))
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("sin red")), self.assertRaises(red.ErrorGitHub) as cm:
            red.github("/x", "t")
        self.assertIn("No hay conexión", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
