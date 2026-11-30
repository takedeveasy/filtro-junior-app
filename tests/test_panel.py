"""Fase 3: panel local (servidor real en un puerto libre, sin navegador), descarga sin git y lectura de PDF sin pdftotext."""
import http.client
import io
import json
import re
import shutil
import sys
import tempfile
import threading
import time
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import good_repo, w, zip_de_repo
from test_cv import BUENO

from filtro_junior import cli, entorno, red
from filtro_junior.modulos import cv as modulo_cv
from filtro_junior.modulos import empresas as modulo_empresas
from filtro_junior.modulos.empresas.radar import Empresa, ResultadoRadar
from filtro_junior.modulos.repo import repo as modulo_repo_repo
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.nucleo.hallazgos import construir
from filtro_junior.nucleo.modelo import Informe, Resultado
from filtro_junior.panel import crear_servidor
from filtro_junior.panel.acciones import Acciones
from filtro_junior.plan import candidatura as cand

RAIZ = Path(__file__).resolve().parents[1]
TOKEN = "token-de-prueba-123"
OFERTA = "Buscamos junior con Java, Spring Boot, PostgreSQL y Docker. Se valora Angular y Kubernetes."


def informe_de_perfil(usuario, **kw):
    hs = [construir("github.bio", "github", Resultado(0.0, "Sin bio.")), construir("github.readme", "github", Resultado(1.0, "Hay README."))]
    nota = round(100 * sum(h.puntos for h in hs) / sum(h.peso for h in hs))
    return Informe("github", usuario, nota, nota, "C", "", "", [], hs, extra={"nota_perfil": nota, "repos": []})


class Base(unittest.TestCase):
    """Un panel real escuchando en un puerto libre de 127.0.0.1, con la red y el sistema sustituidos."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))
        self.carpeta = self.tmp / "mi-candidatura"
        self.abiertas = []
        self.elegida = None
        self.plantillas = self.tmp / "plantillas"
        self.plantillas.mkdir()
        (self.plantillas / "CV-FP.docx").write_bytes(b"docx")
        (self.plantillas / "mensajes.md").write_text("# Mensajes\n", encoding="utf-8")
        (self.plantillas / "notas.exe").write_bytes(b"no")
        self.recibidos = {}

        def auditar_github(usuario, token=None, n=4, progreso=lambda s: None, **kw):
            self.recibidos["token"] = token
            progreso("Leyendo GitHub…")
            return informe_de_perfil(usuario)

        def buscar_empresas(ciudades, lenguajes, token, **kw):
            self.recibidos["token_empresas"] = token
            return modulo_empresas._a_informe(ResultadoRadar(ciudades, lenguajes, 10, 4, [Empresa("Acme Software", perfiles=3, lenguajes={"java"})], 1))

        self.servidor = crear_servidor(
            self.carpeta, 0, token=TOKEN, base_programa=self.tmp, carpeta_de_plantillas=self.plantillas, auditar_github=auditar_github,
            buscar_empresas=buscar_empresas, elegir_carpeta=lambda: self.elegida, abrir_archivo=self.abiertas.append)
        self.hilo = threading.Thread(target=self.servidor.serve_forever, daemon=True)
        self.hilo.start()
        self.addCleanup(self._parar)
        sin_token = mock.patch("filtro_junior.red.token_github", return_value=None)   # ni el del entorno ni el de gh
        sin_token.start()
        self.addCleanup(sin_token.stop)
        self.puerto = self.servidor.puerto

    def _parar(self):
        self.servidor.shutdown()
        self.servidor.server_close()

    # -- cliente ---------------------------------------------------------
    def pedir(self, metodo, ruta, cuerpo=None, token=True, cabeceras=None):
        """(código, cuerpo en bytes, cabeceras) con la ruta tal cual, sin que nadie la normalice."""
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=30)
        try:
            ruta_final = ruta
            if token:
                ruta_final += ("&" if "?" in ruta else "?") + "t=" + TOKEN
            datos = cuerpo
            if isinstance(cuerpo, (dict, list)):
                datos = json.dumps(cuerpo).encode("utf-8")
            con.request(metodo, ruta_final, body=datos, headers=cabeceras or {})
            r = con.getresponse()
            return r.status, r.read(), dict(r.getheaders())
        finally:
            con.close()

    def api(self, ruta, cuerpo=None, **kw):
        codigo, datos, _ = self.pedir("GET" if cuerpo is None else "POST", ruta, cuerpo, **kw)
        return codigo, json.loads(datos.decode("utf-8"))

    def esperar(self, id_trabajo, segundos=60):
        fin = time.time() + segundos
        while time.time() < fin:
            _, t = self.api("/api/trabajo?id=" + id_trabajo)
            if t["estado"] != "corriendo":
                return t
            time.sleep(0.1)
        self.fail("el trabajo no terminó")

    def trabajo(self, ruta, cuerpo=None):
        codigo, r = self.api(ruta, cuerpo or {})
        self.assertEqual(codigo, 200, r)
        return self.esperar(r["trabajo"])

    def iniciar(self, **extra):
        datos = {"nombre": "Ana Pérez", "formacion": "fp", "stack": ["Java", "Spring Boot"], "ciudad": "Valencia", "github": "", "horas_semana": 10}
        datos.update(extra)
        codigo, r = self.api("/api/inicio", datos)
        self.assertEqual(codigo, 200, r)

    def repo_local(self, nombre="pistalibre"):
        ruta = self.tmp / nombre
        ruta.mkdir()
        w(ruta, "README.md", "# proyecto\n")
        w(ruta, "package.json", '{"name":"x"}')
        return ruta


class TestSeguridad(Base):
    def test_solo_escucha_en_127_0_0_1(self):
        self.assertEqual(self.servidor.server_address[0], "127.0.0.1")
        self.assertTrue(self.servidor.url().startswith(f"http://127.0.0.1:{self.puerto}/?t="))

    def test_sin_token_o_con_token_malo_es_403_en_todo(self):
        for ruta in ("/", "/api/estado", "/informe/plan", "/descargar/empresas.csv", "/plantillas/CV-FP.docx"):
            self.assertEqual(self.pedir("GET", ruta, token=False)[0], 403, ruta)
            self.assertEqual(self.pedir("GET", ruta + ("&" if "?" in ruta else "?") + "t=otro", token=False)[0], 403, ruta)

    def test_post_sin_token_es_403_y_no_cambia_nada(self):
        for ruta in ("/api/inicio", "/api/cv/subir?nombre=a.txt", "/api/oferta", "/api/repos/agregar", "/api/plan/actualizar", "/api/plantillas/abrir"):
            codigo, _, _ = self.pedir("POST", ruta, {"nombre": "Ana"}, token=False)
            self.assertEqual(codigo, 403, ruta)
        self.assertFalse(self.carpeta.exists())
        codigo, _, _ = self.pedir("POST", "/api/inicio", {"nombre": "Ana"}, token=False, cabeceras={"X-Filtro-Token": "mal"})
        self.assertEqual(codigo, 403)

    def test_el_token_tambien_vale_en_la_cabecera(self):
        codigo, _, _ = self.pedir("GET", "/api/estado", token=False, cabeceras={"X-Filtro-Token": TOKEN})
        self.assertEqual(codigo, 200)

    def test_otra_web_no_puede_usarlo(self):
        # DNS rebinding: otro nombre en Host. Petición de otra web: otro Origin.
        self.assertEqual(self.pedir("GET", "/api/estado", cabeceras={"Host": "malo.example"})[0], 403)
        self.assertEqual(self.pedir("POST", "/api/inicio", {"nombre": "Ana"}, cabeceras={"Origin": "https://malo.example"})[0], 403)
        self.assertEqual(self.pedir("POST", "/api/inicio", {"nombre": "Ana", "formacion": "fp"}, cabeceras={"Origin": f"http://127.0.0.1:{self.puerto}"})[0], 200)

    def test_travesia_de_rutas(self):
        (self.tmp / "secreto.txt").write_text("no debe salir", encoding="utf-8")
        intentos = ["/static/../../secreto.txt", "/static/..%2f..%2fsecreto.txt", "/static/%2e%2e/%2e%2e/secreto.txt", "/static/panel.css/../../x",
                    "/informe/../candidatura", "/informe/..%2f..%2fcandidatura", "/informe/%2e%2e%2fcandidatura", "/informe/....//x",
                    "/plantillas/../secreto.txt", "/plantillas/..%2fsecreto.txt", "/plantillas/%2e%2e%5csecreto.txt",
                    "/plantillas/C:%5CWindows%5Cwin.ini", "/etc/passwd", "//etc/passwd", "/%2e%2e/%2e%2e/secreto.txt"]
        for ruta in intentos:
            for token in (False, True):
                codigo, cuerpo, _ = self.pedir("GET", ruta, token=token)
                self.assertIn(codigo, (403, 404), f"{ruta} token={token}")
                self.assertNotIn(b"no debe salir", cuerpo)
        # y con token, lo que sí es del panel funciona
        self.assertEqual(self.pedir("GET", "/plantillas/CV-FP.docx")[0], 200)

    def test_solo_sirve_los_estaticos_del_panel(self):
        self.assertEqual(self.pedir("GET", "/static/panel.css", token=False)[0], 200)
        self.assertEqual(self.pedir("GET", "/static/panel.js", token=False)[0], 200)
        self.assertEqual(self.pedir("GET", "/static/__init__.py", token=False)[0], 404)
        self.assertEqual(self.pedir("GET", "/static/servidor.py", token=False)[0], 404)

    def test_la_pagina_no_carga_nada_de_fuera(self):
        codigo, cuerpo, cab = self.pedir("GET", "/")
        pagina = cuerpo.decode("utf-8")
        self.assertEqual(codigo, 200)
        self.assertNotRegex(pagina, r'(?:src|href)="https?://')
        self.assertIn("script-src 'self'", cab["Content-Security-Policy"])
        css = self.pedir("GET", "/static/panel.css", token=False)[1].decode("utf-8")
        self.assertNotRegex(css, r"https?://")
        self.assertNotIn("@import", css)
        js = self.pedir("GET", "/static/panel.js", token=False)[1].decode("utf-8")
        self.assertNotRegex(js, r"(?:src|href)\s*[:=]\s*[\"']https?://")
        # marca: coral solo en el wordmark y en el botón principal
        codigo_css = re.sub(r"/\*.*?\*/", "", (RAIZ / "src/filtro_junior/panel/panel.css").read_text(encoding="utf-8"), flags=re.S)
        usos = [m for m in re.findall(r"[^{}]*\{[^{}]*var\(--tde-coral(?:-hover)?\)[^{}]*\}", codigo_css)]
        self.assertTrue(usos)
        for regla in usos:
            self.assertRegex(regla, r"\.btn\.principal|\.wm b")

    def test_errores_amables_y_sin_traceback(self):
        for cuerpo in (b"{no es json", b"[1,2]"):
            codigo, datos, _ = self.pedir("POST", "/api/inicio", cuerpo)
            self.assertEqual(codigo, 400)
            self.assertNotIn(b"Traceback", datos)
            self.assertIn("error", json.loads(datos))
        codigo, r = self.api("/api/inicio", {"nombre": "Ana", "formacion": "inventada"})
        self.assertEqual(codigo, 400)
        self.assertIn("formación", r["error"])
        codigo, r = self.api("/api/oferta", {"texto": "Java"})
        self.assertEqual(codigo, 400)
        self.assertEqual(self.pedir("DELETE", "/api/estado")[0], 405)
        self.assertEqual(self.pedir("GET", "/api/no-existe")[0], 404)
        # un fallo inesperado tampoco enseña nada técnico
        with mock.patch.object(Acciones, "estado", side_effect=RuntimeError("detalle interno x.py línea 3")):
            codigo, datos, _ = self.pedir("GET", "/api/estado")
        self.assertEqual(codigo, 500)
        self.assertNotIn(b"x.py", datos)
        self.assertNotIn(b"Traceback", datos)


class TestPantallas(Base):
    def test_estado_sin_candidatura_y_asistente(self):
        _, e = self.api("/api/estado")
        self.assertFalse(e["hay_candidatura"])
        self.assertEqual(e["version"], "0.8.0")
        self.assertIn("fp", e["formaciones"])
        self.iniciar(repos="")
        _, e = self.api("/api/estado")
        self.assertTrue(e["hay_candidatura"])
        self.assertEqual((e["candidatura"]["nombre"], e["candidatura"]["stack"]), ("Ana Pérez", ["Java", "Spring Boot"]))
        for sub in ("cv", "ofertas", "historial"):
            self.assertTrue((self.carpeta / sub).is_dir())

    def test_la_pagina_lleva_marca_y_pie(self):
        _, cuerpo, _ = self.pedir("GET", "/")
        pagina = cuerpo.decode("utf-8")
        self.assertIn("take<b>dev</b>easy", pagina)
        self.assertIn(f'content="{TOKEN}"', pagina)
        for nombre in ("Inicio", "Mi CV", "Mis proyectos", "GitHub", "Empresas", "Plantillas"):
            self.assertIn(nombre, pagina)

    def test_candidatura_rota_se_explica_y_deja_rehacerla(self):
        self.carpeta.mkdir()
        (self.carpeta / "candidatura.json").write_text("{esto no es json", encoding="utf-8")
        _, e = self.api("/api/estado")
        self.assertFalse(e["hay_candidatura"])
        self.assertIn("JSON", e["error_candidatura"])
        codigo, datos, _ = self.pedir("POST", "/api/cv/subir?nombre=a.txt", b"Texto")
        self.assertEqual(codigo, 400)
        self.assertIn("JSON", json.loads(datos)["error"])

    def test_subida_de_cv_y_su_informe(self):
        self.iniciar()
        codigo, r, _ = self.pedir("POST", "/api/cv/subir?nombre=Ana-Perez-CV.txt", BUENO.encode("utf-8"))
        self.assertEqual(codigo, 200)
        r = json.loads(r)
        self.assertEqual((r["cv"], r["problema"]), ("Ana-Perez-CV.txt", ""))
        self.assertEqual((self.carpeta / "cv" / "Ana-Perez-CV.txt").read_text(encoding="utf-8"), BUENO)
        codigo, html, cab = self.pedir("GET", "/informe/cv")
        self.assertEqual(codigo, 200)
        self.assertIn(b"Filtro Junior", html)
        self.assertIn("frame-ancestors 'self'", cab["Content-Security-Policy"])
        _, e = self.api("/api/estado")
        self.assertEqual(e["cv"], {"nombre": "Ana-Perez-CV.txt", "informe": True, "problema": "", "por_revisar": False})

    def test_la_subida_valida_nombre_extension_y_tamano(self):
        self.iniciar()
        self.assertEqual(self.pedir("POST", "/api/cv/subir?nombre=virus.exe", b"x")[0], 400)
        self.assertEqual(self.pedir("POST", "/api/cv/subir?nombre=cv.txt", b"")[0], 400)
        self.assertEqual(self.pedir("POST", "/api/cv/subir?nombre=cv.txt", b"x" * (20 * 1024 * 1024 + 1))[0], 413)
        # un nombre con carpetas se queda en su nombre: nunca sale de cv/
        for nombre in ("..%2f..%2fmalo.txt", "..%5C..%5Cmalo.txt", "C%3A%5CWindows%5Cmalo.txt"):
            codigo, _, _ = self.pedir("POST", "/api/cv/subir?nombre=" + nombre, b"Texto del CV")
            self.assertEqual(codigo, 200, nombre)
        self.assertEqual(sorted(p.name for p in (self.carpeta / "cv").iterdir()), ["malo.txt"])
        self.assertFalse((self.tmp / "malo.txt").exists())
        self.assertFalse((self.carpeta / "malo.txt").exists())

    def test_cv_ilegible_se_guarda_pero_dice_por_que_no_se_analiza(self):
        self.iniciar()
        with mock.patch("shutil.which", return_value=None), mock.patch.dict(sys.modules, {"pypdf": None}):
            codigo, r, _ = self.pedir("POST", "/api/cv/subir?nombre=cv.pdf", b"%PDF-1.4\n")
        self.assertEqual(codigo, 200)
        problema = json.loads(r)["problema"]
        self.assertIn("no puede leer PDF", problema)
        self.assertNotIn("pdftotext", problema)
        self.assertNotIn("pip install", problema)
        # el problema se queda fijo en la pantalla, no solo en el aviso de la subida
        _, e = self.api("/api/estado")
        self.assertEqual(e["cv"]["problema"], problema)
        self.assertFalse(e["cv"]["informe"])
        self.assertFalse(e["cv"]["por_revisar"])

    def test_un_pdf_corrupto_se_rechaza_al_subirlo_y_no_pisa_el_cv_anterior(self):
        self.iniciar()
        self.pedir("POST", "/api/cv/subir?nombre=Ana-Perez-CV.txt", BUENO.encode("utf-8"))
        codigo, r, _ = self.pedir("POST", "/api/cv/subir?nombre=roto.pdf", b"%PDF-1.4\nesto no es un pdf de verdad")
        self.assertEqual(codigo, 400)
        self.assertIn("dañado", json.loads(r)["error"])
        self.assertEqual(["Ana-Perez-CV.txt"], sorted(p.name for p in (self.carpeta / "cv").iterdir()))
        _, e = self.api("/api/estado")
        self.assertEqual((e["cv"]["nombre"], e["cv"]["problema"]), ("Ana-Perez-CV.txt", ""))
        codigo, _, _ = self.pedir("POST", "/api/cv/subir?nombre=roto.docx", b"no es un zip")
        self.assertEqual(codigo, 400)

    def test_cv_copiado_por_la_terminal_se_revisa_con_un_boton(self):
        self.iniciar()
        (self.carpeta / "cv").mkdir(exist_ok=True)
        (self.carpeta / "cv" / "Ana.txt").write_text(BUENO, encoding="utf-8")
        _, e = self.api("/api/estado")
        self.assertEqual((e["cv"]["informe"], e["cv"]["por_revisar"]), (False, True))
        codigo, r = self.api("/api/cv/revisar", {})
        self.assertEqual((codigo, r["problema"]), (200, ""))
        _, e = self.api("/api/estado")
        self.assertEqual((e["cv"]["informe"], e["cv"]["por_revisar"]), (True, False))

    def test_oferta_pegada_se_guarda_con_nombre_de_su_primera_linea_y_da_encaje(self):
        self.iniciar()
        self.pedir("POST", "/api/cv/subir?nombre=cv.txt", BUENO.encode("utf-8"))
        codigo, r = self.api("/api/oferta", {"texto": "Desarrollador/a Java Junior · Acme\n" + OFERTA})
        self.assertEqual(codigo, 200)
        self.assertEqual(r["oferta"], "desarrollador-a-java-junior-acme")
        self.assertTrue((self.carpeta / "ofertas" / "desarrollador-a-java-junior-acme.txt").is_file())
        self.assertEqual(self.pedir("GET", "/informe/" + r["clave"])[0], 200)
        # la misma primera línea no pisa la anterior
        _, repetida = self.api("/api/oferta", {"texto": "Desarrollador/a Java Junior · Acme\n" + OFERTA})
        self.assertEqual((repetida["oferta"], repetida.get("ya_guardada")), (r["oferta"], True))
        _, r2 = self.api("/api/oferta", {"texto": "Desarrollador/a Java Junior · Acme\n" + OFERTA + "\nSe ofrece teletrabajo."})
        self.assertEqual(r2["oferta"], "desarrollador-a-java-junior-acme-2")
        _, e = self.api("/api/estado")
        self.assertEqual(len(e["ofertas"]), 2)
        self.assertEqual(self.api("/api/oferta/quitar", {"nombre": "../x"})[0], 404)
        self.assertEqual(self.api("/api/oferta/quitar", {"nombre": r2["oferta"]})[0], 200)
        self.assertFalse((self.carpeta / "ofertas" / "desarrollador-a-java-junior-acme-2.txt").exists())

    def test_oferta_sin_cv_se_guarda_y_avisa(self):
        self.iniciar()
        _, r = self.api("/api/oferta", {"texto": OFERTA})
        self.assertIn("Sube tu CV", r["problema"])

    def test_elegir_carpeta_y_anadir_quitar_y_revisar_repos(self):
        self.iniciar()
        ruta = self.repo_local()
        self.assertEqual(self.api("/api/repos/carpeta", {})[1], {"ruta": None})
        self.elegida = str(ruta)
        self.assertEqual(self.api("/api/repos/carpeta", {})[1], {"ruta": str(ruta)})
        _, r = self.api("/api/repos/agregar", {"repo": str(ruta)})
        self.assertEqual(r["clave"], "repo-pistalibre")
        self.api("/api/repos/agregar", {"repo": str(ruta)})   # repetir no duplica
        self.assertEqual(self.api("/api/repos/agregar", {"repo": str(self.tmp / "no-existe")})[0], 400)
        _, e = self.api("/api/estado")
        self.assertEqual([x["nombre"] for x in e["repos"]], ["pistalibre"])
        self.assertFalse(e["repos"][0]["informe"])
        t = self.trabajo("/api/repos/revisar", {"repo": str(ruta)})
        self.assertEqual(t["estado"], "hecho", t)
        self.assertEqual(self.pedir("GET", "/informe/repo-pistalibre")[0], 200)
        self.assertEqual(self.api("/api/repos/revisar", {"repo": "C:/otro"})[0], 404)
        con_barras = str(ruta).replace("\\", "/")   # misma carpeta escrita con otras barras
        self.assertEqual(self.trabajo("/api/repos/revisar", {"repo": con_barras})["estado"], "hecho")
        self.assertEqual(self.api("/api/repos/quitar", {"repo": str(ruta)})[0], 200)
        self.assertEqual(self.pedir("GET", "/informe/repo-pistalibre")[0], 404)
        self.assertEqual(self.api("/api/estado")[1]["repos"], [])

    def test_una_carpeta_vacia_no_recibe_nota(self):
        self.iniciar()
        vacia = self.tmp / "vacia"
        vacia.mkdir()
        self.assertEqual(self.api("/api/repos/agregar", {"repo": str(vacia)})[0], 200)
        t = self.trabajo("/api/repos/revisar", {"repo": str(vacia)})
        self.assertEqual(t["estado"], "error", t)
        self.assertIn("no tiene archivos que analizar", t["error"])
        self.assertEqual(self.pedir("GET", "/informe/repo-vacia")[0], 404)

    def test_repo_por_url_sin_git_se_descarga_y_el_plan_lo_avisa(self):
        origen = self.tmp / "origen"
        origen.mkdir()
        good_repo(origen)
        llamadas = []

        def descargar(url, token=None, limite=0):
            llamadas.append((url, token))
            return zip_de_repo(origen)
        self.iniciar(github="")
        self.api("/api/github/guardar", {"usuario": "", "token": "ghp_para_la_descarga"})
        self.api("/api/repos/agregar", {"repo": "https://github.com/ana/pistalibre"})
        with mock.patch("shutil.which", return_value=None), mock.patch("filtro_junior.red.descargar", descargar):
            t = self.trabajo("/api/repos/revisar", {"repo": "https://github.com/ana/pistalibre"})
        self.assertEqual(t["estado"], "hecho", t)
        self.assertEqual(llamadas, [("https://api.github.com/repos/ana/pistalibre/zipball", "ghp_para_la_descarga")])
        html = self.pedir("GET", "/informe/repo-pistalibre")[1].decode("utf-8")
        self.assertIn("sin git", html)

    def test_plan_completo_desde_el_panel_con_progreso(self):
        self.iniciar()
        repo = self.repo_local()
        self.pedir("POST", "/api/cv/subir?nombre=cv.txt", BUENO.encode("utf-8"))
        self.api("/api/oferta", {"texto": OFERTA})
        self.api("/api/repos/agregar", {"repo": str(repo)})
        t = self.trabajo("/api/plan/actualizar")
        self.assertEqual(t["estado"], "hecho", t)
        self.assertTrue(t["mensajes"])
        self.assertGreaterEqual(t["resultado"]["nota"], 0)
        _, e = self.api("/api/estado")
        self.assertIsNotNone(e["plan"])
        self.assertEqual(e["plan"]["nota"], t["resultado"]["nota"])
        self.assertTrue(e["plan"]["siguiente"]["titulo"])
        self.assertEqual(self.pedir("GET", "/informe/plan")[0], 200)
        self.assertEqual(self.pedir("GET", "/informe/cv")[0], 200)
        self.assertEqual(self.pedir("GET", "/informe/repo-pistalibre")[0], 200)
        # fase 4: coherencia en el resumen, radiografía de la oferta y vista ATS en el informe del CV
        self.assertIsNotNone(e["plan"]["coherencia"])
        self.assertTrue(e["ofertas"][0]["informe"])
        self.assertEqual(self.pedir("GET", "/informe/coherencia")[0], 200)
        radiografia = self.pedir("GET", "/informe/" + e["ofertas"][0]["clave"])[1].decode("utf-8")
        self.assertIn("Qué pide la oferta", radiografia)
        self.assertIn("Lo que ve un ATS", self.pedir("GET", "/informe/cv")[1].decode("utf-8"))
        # segunda vez: progreso respecto a la anterior
        t2 = self.trabajo("/api/plan/actualizar")
        self.assertEqual(t2["estado"], "hecho")
        self.assertIsNotNone(self.api("/api/estado")[1]["plan"]["progreso"])

    def test_dos_planes_a_la_vez_comparten_trabajo(self):
        self.iniciar()
        puerta = threading.Event()
        original = Acciones.trabajo_plan

        def lento(self_):
            hacer = original(self_)

            def esperar(progreso):
                puerta.wait(10)
                return hacer(progreso)
            return esperar
        with mock.patch.object(Acciones, "trabajo_plan", lento):
            _, a = self.api("/api/plan/actualizar", {})
            _, b = self.api("/api/plan/actualizar", {})
            self.assertEqual(a["trabajo"], b["trabajo"])
            self.assertEqual(self.api("/api/trabajo?id=" + a["trabajo"])[1]["estado"], "corriendo")
            puerta.set()
            self.assertEqual(self.esperar(a["trabajo"])["estado"], "hecho")

    def test_un_fallo_en_el_trabajo_llega_como_mensaje_claro(self):
        self.iniciar()
        codigo, r = self.api("/api/github/revisar", {})
        self.assertEqual(codigo, 400)   # sin usuario: se dice antes de lanzar nada
        self.assertIn("usuario de GitHub", r["error"])
        self.api("/api/github/guardar", {"usuario": "ana"})
        self.servidor.acciones.auditar_github = mock.Mock(side_effect=red.ErrorGitHub("GitHub ha limitado las peticiones."))
        t = self.trabajo("/api/github/revisar")
        self.assertEqual(t["estado"], "error")
        self.assertIn("limitado", t["error"])
        self.assertNotIn("Traceback", json.dumps(t))
        self.servidor.acciones.auditar_github = mock.Mock(side_effect=ZeroDivisionError("interno"))
        t = self.trabajo("/api/github/revisar")
        self.assertEqual(t["estado"], "error")
        self.assertIn("No se pudo revisar el perfil", t["error"])
        self.assertNotIn("Traceback", t["error"])

    def test_github_y_empresas(self):
        self.iniciar()
        codigo, r = self.api("/api/empresas/buscar", {"ciudad": "Valencia", "lenguajes": ["java"]})
        self.assertEqual(codigo, 400)
        self.assertIn("token de GitHub", r["error"])
        self.api("/api/github/guardar", {"usuario": "@ana", "token": "ghp_EL_SECRETO_9"})
        self.assertEqual(self.api("/api/estado")[1]["candidatura"]["github"], "ana")
        t = self.trabajo("/api/github/revisar")
        self.assertEqual(t["estado"], "hecho", t)
        self.assertEqual(self.recibidos["token"], "ghp_EL_SECRETO_9")
        self.assertEqual(self.pedir("GET", "/informe/github")[0], 200)
        self.assertEqual(self.api("/api/empresas/buscar", {"ciudad": "", "lenguajes": []})[0], 400)
        t = self.trabajo("/api/empresas/buscar", {"ciudad": "Valencia", "lenguajes": "java, kotlin"})
        self.assertEqual((t["estado"], t["resultado"]), ("hecho", {"empresas": 1}))
        self.assertEqual(self.recibidos["token_empresas"], "ghp_EL_SECRETO_9")
        codigo, csv, cab = self.pedir("GET", "/descargar/empresas.csv")
        self.assertEqual(codigo, 200)
        self.assertIn(b"Acme Software", csv)
        self.assertIn("attachment", cab["Content-Disposition"])
        self.assertEqual(self.pedir("GET", "/informe/empresas")[0], 200)

    def test_g25_empresas_no_usa_el_token_de_la_sesion_de_gh(self):
        self.iniciar()
        def con_gh(usar_gh=True):          # hay sesión de gh, pero ni GITHUB_TOKEN ni token guardado
            return "token-de-gh" if usar_gh else None

        with mock.patch("filtro_junior.red.token_github", side_effect=con_gh):
            codigo, r = self.api("/api/empresas/buscar", {"ciudad": "Valencia", "lenguajes": ["java"]})
        self.assertEqual(codigo, 400)
        self.assertIn("token de GitHub", r["error"])
        self.assertNotIn("token_empresas", self.recibidos)

    def test_el_token_de_github_solo_esta_en_candidatura_json(self):
        secreto = "ghp_NUNCA_EN_UN_INFORME_42"
        self.iniciar()
        repo = self.repo_local()
        self.pedir("POST", "/api/cv/subir?nombre=cv.txt", BUENO.encode("utf-8"))
        self.api("/api/repos/agregar", {"repo": str(repo)})
        self.api("/api/github/guardar", {"usuario": "ana", "token": secreto})
        self.trabajo("/api/github/revisar")
        self.trabajo("/api/empresas/buscar", {"ciudad": "Valencia", "lenguajes": []})
        self.assertEqual(self.trabajo("/api/plan/actualizar")["estado"], "hecho")
        # ninguna respuesta del panel lo devuelve
        for ruta in ("/api/estado", "/", "/informe/plan", "/informe/github", "/informe/cv"):
            self.assertNotIn(secreto.encode(), self.pedir("GET", ruta)[1], ruta)
        # y en disco solo está en candidatura.json
        en_disco = [p for p in self.carpeta.rglob("*") if p.is_file() and secreto.encode() in p.read_bytes()]
        self.assertEqual([p.name for p in en_disco], ["candidatura.json"])
        # quitarlo lo borra
        self.api("/api/github/guardar", {"usuario": "ana", "quitar_token": True})
        self.assertNotIn(secreto, (self.carpeta / "candidatura.json").read_text(encoding="utf-8"))
        self.assertFalse(self.api("/api/estado")[1]["candidatura"]["tiene_token"])

    def test_cambiar_las_respuestas_no_pierde_el_token(self):
        self.iniciar()
        self.api("/api/github/guardar", {"usuario": "ana", "token": "ghp_conservar"})
        self.iniciar(ciudad="Sevilla")
        self.assertIn("ghp_conservar", (self.carpeta / "candidatura.json").read_text(encoding="utf-8"))

    def test_plantillas_listar_abrir_y_descargar(self):
        _, e = self.api("/api/estado")
        self.assertEqual([p["nombre"] for p in e["plantillas"]], ["mensajes.md", "CV-FP.docx"])   # mensajes.md tiene orden en datos/plantillas.json
        self.assertEqual(self.api("/api/plantillas/abrir", {"nombre": "CV-FP.docx"})[0], 200)
        self.assertEqual(self.abiertas, [self.plantillas / "CV-FP.docx"])
        for malo in ("notas.exe", "../secreto", "..\\secreto", str(self.plantillas / "CV-FP.docx"), ""):
            self.assertEqual(self.api("/api/plantillas/abrir", {"nombre": malo})[0], 404, malo)
        self.assertEqual(len(self.abiertas), 1)
        codigo, datos, cab = self.pedir("GET", "/plantillas/CV-FP.docx")
        self.assertEqual((codigo, datos), (200, b"docx"))
        self.assertIn("attachment", cab["Content-Disposition"])
        self.assertEqual(self.pedir("GET", "/plantillas/notas.exe")[0], 404)


class TestEmpaquetado(unittest.TestCase):
    def test_junto_al_ejecutable_se_busca_primero(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(tmp))
        (tmp / "mi-candidatura").mkdir()
        (tmp / "mi-candidatura" / "candidatura.json").write_text("{}", encoding="utf-8")
        with mock.patch.object(entorno, "carpeta_programa", return_value=tmp):
            encontrada, probadas = cand.buscar(None)
            self.assertEqual(encontrada, tmp / "mi-candidatura")
            self.assertEqual(probadas[0], tmp / "mi-candidatura")
            self.assertEqual(cand.carpeta_por_defecto(), tmp / "mi-candidatura")
        with mock.patch.object(entorno, "carpeta_programa", return_value=None):
            self.assertEqual(cand.carpeta_por_defecto(), Path("mi-candidatura"))

    def test_sin_argumentos_empaquetado_abre_el_panel_y_sin_empaquetar_la_portada(self):
        with mock.patch.object(entorno, "congelado", return_value=True), mock.patch("filtro_junior.panel.arrancar", return_value=0) as arrancar:
            self.assertEqual(cli.main([]), 0)
        arrancar.assert_called_once_with(None, 0, True)
        salida = io.StringIO()
        with mock.patch.object(entorno, "congelado", return_value=False), mock.patch("sys.stdout", salida):
            self.assertEqual(cli.main([]), 0)
        self.assertIn("filtro panel", salida.getvalue())

    def test_filtro_panel_sin_navegador_pasa_las_opciones(self):
        with mock.patch("filtro_junior.panel.arrancar", return_value=0) as arrancar:
            self.assertEqual(cli.main(["panel", "--puerto", "8765", "--sin-navegador", "--carpeta", "x"]), 0)
        arrancar.assert_called_once_with("x", 8765, False)

    def test_los_recursos_del_panel_estan_en_el_paquete(self):
        from filtro_junior.nucleo.datos import leer_recurso
        self.assertTrue(leer_recurso("panel/panel.css"))
        self.assertTrue(leer_recurso("panel/panel.js"))
        raiz = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('"panel/*.css"', raiz)
        self.assertIn('"panel/*.js"', raiz)


class TestConstruccion(unittest.TestCase):
    def test_el_icono_es_un_ico_valido_con_varios_tamanos(self):
        import struct
        sys.path.insert(0, str(RAIZ / "scripts"))
        import construir
        with tempfile.TemporaryDirectory() as d:
            datos = construir.generar_ico(Path(d, "icono.ico")).read_bytes()
        reservado, tipo, cuantos = struct.unpack("<HHH", datos[:6])
        self.assertEqual((reservado, tipo, cuantos), (0, 1, 5))
        tamanos = []
        for i in range(cuantos):
            ancho, alto, _, _, planos, bpp, largo, desplazamiento = struct.unpack("<BBBBHHII", datos[6 + 16 * i:22 + 16 * i])
            tamanos.append(ancho or 256)
            self.assertEqual((planos, bpp), (1, 32))
            self.assertEqual(datos[desplazamiento:desplazamiento + 8], b"\x89PNG\r\n\x1a\n")
            self.assertLessEqual(desplazamiento + largo, len(datos))
        self.assertEqual(tamanos, [16, 32, 48, 64, 256])

    def test_el_leeme_del_zip_es_texto_llano_con_el_aviso_de_cada_sistema(self):
        sys.path.insert(0, str(RAIZ / "scripts"))
        import construir
        plantilla = (RAIZ / "scripts" / "LEEME.txt").read_text(encoding="utf-8")
        for marcador in ("{version}", "{pasos}", "{aviso}", "{ejecutable}", "{fallos_escritura}"):
            self.assertIn(marcador, plantilla)
        win = construir.texto_leeme("9.9.9", "windows")
        for frase in ("Más información", "Ejecutar de todas formas", "FiltroJunior.exe", "_internal", "plantillas", "mi-candidatura", "9.9.9"):
            self.assertIn(frase, win)
        mac = construir.texto_leeme("9.9.9", "macos")
        for frase in ("FiltroJunior", "Abrir de todas formas", "_internal", "9.9.9"):
            self.assertIn(frase, mac)
        self.assertNotIn("FiltroJunior.exe", mac)
        self.assertNotIn("Windows protegió", mac)
        lin = construir.texto_leeme("9.9.9", "linux")
        self.assertIn("Permitir ejecutar como un programa", lin)
        self.assertNotIn("FiltroJunior.exe", lin)
        for texto in (win, mac, lin, plantilla):
            self.assertIsNone(re.search(r"cap[ií]" r"tulo|junior " r"aumentado|e" r"book|terminal|pip |python", texto, re.I))

    def test_el_workflow_de_release_construye_windows_macos_y_linux(self):
        texto = (RAIZ / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn('tags: ["v*"]', texto)
        self.assertRegex(texto, r"windows:\n    runs-on: windows-latest")
        self.assertRegex(texto, r"macos:\n    runs-on: macos-latest")
        self.assertRegex(texto, r"linux:\n    runs-on: ubuntu-latest")
        self.assertNotIn("if: false", texto)
        self.assertIn("scripts/construir.py", texto)
        for zip_name in ("FiltroJunior-*-windows.zip", "FiltroJunior-*-macos.zip", "FiltroJunior-*-linux.zip"):
            self.assertIn(zip_name, texto)
            self.assertGreaterEqual(texto.count(zip_name), 2)

    def test_extras_de_pyproject(self):
        texto = (RAIZ / "pyproject.toml").read_text(encoding="utf-8")
        self.assertRegex(texto, r'pdf = \["pypdf')
        self.assertRegex(texto, r'build = \["pyinstaller[^\]]*pypdf')
        self.assertIn("dependencies = []", texto)


class TestDescargaSinGit(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))
        self.origen = self.tmp / "origen"
        self.origen.mkdir()
        good_repo(self.origen)

    def test_extrae_sin_la_carpeta_madre_y_sin_git(self):
        pedidos = []
        ruta = modulo_repo_repo.descargar_zip("https://github.com/ana/pistalibre.git", "tok",
                                              descargar=lambda url, token: pedidos.append((url, token)) or zip_de_repo(self.origen))
        self.addCleanup(borrar_temporal, Path(ruta.parent))
        self.assertEqual(pedidos, [("https://api.github.com/repos/ana/pistalibre/zipball", "tok")])
        self.assertEqual(ruta.name, "repo")
        self.assertTrue((ruta / "README.md").is_file())
        self.assertTrue((ruta / "src" / "index.ts").is_file())
        repo = modulo_repo_repo.cargar(str(ruta))
        self.assertFalse(repo.es_git)
        self.assertEqual(repo.commits, [])
        self.assertIsNotNone(repo.ruta_readme)

    def test_no_escribe_fuera_de_su_carpeta_temporal(self):
        malo = io.BytesIO()
        with zipfile.ZipFile(malo, "w") as z:
            z.writestr("x-y-1/README.md", "# ok")
            z.writestr("x-y-1/../../fuera.txt", "no")
            z.writestr("x-y-1/../../../fuera2.txt", "no")
        ruta = modulo_repo_repo.descargar_zip("https://github.com/a/b", descargar=lambda u, t: malo.getvalue())
        self.addCleanup(borrar_temporal, Path(ruta.parent))
        self.assertTrue((ruta / "README.md").is_file())
        self.assertFalse((ruta.parent / "fuera.txt").exists())
        self.assertFalse((ruta.parent.parent / "fuera.txt").exists())
        self.assertFalse((ruta.parent.parent / "fuera2.txt").exists())

    def test_errores_de_red_y_de_formato_son_mensajes_claros(self):
        def sin_conexion(url, token):
            raise red.ErrorGitHub("No hay conexión con GitHub.")
        with self.assertRaises(RuntimeError) as cm:
            modulo_repo_repo.descargar_zip("https://github.com/a/b", descargar=sin_conexion)
        self.assertIn("conexión", str(cm.exception))
        with self.assertRaises(RuntimeError) as cm:
            modulo_repo_repo.descargar_zip("https://github.com/a/b", descargar=lambda u, t: b"no es un zip")
        self.assertIn("zip", str(cm.exception))
        with self.assertRaises(RuntimeError) as cm:
            modulo_repo_repo.descargar_zip("https://gitlab.com/a/b", descargar=lambda u, t: b"")
        self.assertIn("github.com", str(cm.exception))

    def test_red_descargar_traduce_los_errores_http(self):
        import urllib.error
        for codigo, texto in ((404, "No encuentro"), (403, "limitado"), (500, "HTTP 500")):
            error = urllib.error.HTTPError("u", codigo, "x", {}, None)
            with mock.patch("urllib.request.urlopen", side_effect=error), self.assertRaises(red.ErrorGitHub) as cm:
                red.descargar("https://api.github.com/x")
            self.assertIn(texto, str(cm.exception))
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("sin red")), self.assertRaises(red.ErrorGitHub):
            red.descargar("https://api.github.com/x")

    def test_obtener_usa_git_si_esta_y_el_zip_si_no(self):
        with mock.patch("shutil.which", return_value="/usr/bin/git"), mock.patch.object(modulo_repo_repo, "clonar", return_value=Path("clon")) as clon:
            self.assertEqual(modulo_repo_repo.obtener("https://github.com/a/b"), Path("clon"))
        clon.assert_called_once()
        with mock.patch("shutil.which", return_value=None), mock.patch.object(modulo_repo_repo, "descargar_zip", return_value=Path("zip")) as desc:
            self.assertEqual(modulo_repo_repo.obtener("https://github.com/a/b", "t"), Path("zip"))
        desc.assert_called_once_with("https://github.com/a/b", "t")

    def test_el_perfil_de_github_sin_git_audita_con_zips_y_avisa(self):
        from test_github import TestPerfilDeGitHub

        from filtro_junior.modulos import github as modulo_github

        obtener_falso = TestPerfilDeGitHub.obtener_falso(None)
        with mock.patch("shutil.which", return_value=None), mock.patch("filtro_junior.red.descargar", lambda url, token=None, limite=0: zip_de_repo(self.origen)):
            informe = modulo_github.auditar("ana", obtener=obtener_falso)
        auditados = [r for r in informe.extra["repos"] if r["informe"]]
        self.assertTrue(auditados)
        self.assertTrue(any("sin git" in a for a in informe.avisos))


class TestPdfSinPdftotext(unittest.TestCase):
    """pypdf va dentro del ejecutable: sin pdftotext el PDF se lee igual, columnas incluidas."""

    def falso_pypdf(self, plano, maquetado):
        modulo = types.ModuleType("pypdf")

        class Pagina:
            def extract_text(self, extraction_mode="plain", **kw):
                return maquetado if extraction_mode == "layout" else plano

        class PdfReader:
            def __init__(self, ruta):
                self.pages = [Pagina()]
        modulo.PdfReader = PdfReader
        return modulo

    def leer(self, falso):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "cv.pdf")
            p.write_bytes(b"%PDF-1.4\n")
            with mock.patch("shutil.which", return_value=None), mock.patch.dict(sys.modules, {"pypdf": falso}):
                return modulo_cv.leer(p)

    def test_usa_el_modo_layout_y_detecta_dos_columnas(self):
        izq = ["Experiencia en proyectos de Java", "Spring Boot, PostgreSQL y Docker", "Tests con JUnit en cada cambio", "Despliegue en Render con CI"] * 4
        der = ["Formación: DAW (2024)", "Inglés B2 certificado", "GitHub: github.com/ana", "LinkedIn: linkedin.com/in/ana"] * 4
        dos = "\n".join(f"{a:<45}{' ' * 12}{b}" for a, b in zip(izq, der))
        doc = self.leer(self.falso_pypdf("\n".join(izq + der), dos))
        self.assertEqual(doc.texto_maquetado, dos)
        informe = modulo_cv.analizar(doc, "cv.pdf")
        texto_plano = next(h for h in informe.hallazgos if h.id == "cv.texto-plano")
        self.assertNotEqual(texto_plano.estado, "ok")
        self.assertIn("columnas", texto_plano.detalle)

    def test_una_columna_con_layout_no_da_falsa_alarma(self):
        doc = self.leer(self.falso_pypdf(BUENO, BUENO))
        texto_plano = next(h for h in modulo_cv.analizar(doc, "cv.pdf").hallazgos if h.id == "cv.texto-plano")
        self.assertEqual(texto_plano.estado, "ok")

    def test_pypdf_antiguo_sin_layout_sigue_funcionando(self):
        modulo = types.ModuleType("pypdf")

        class Pagina:
            def extract_text(self):
                return BUENO

        class PdfReader:
            def __init__(self, ruta):
                self.pages = [Pagina()]
        modulo.PdfReader = PdfReader
        doc = self.leer(modulo)
        # Sin modo de maquetación se usa el texto normal: sin avisos que resten confianza.
        self.assertEqual(doc.texto_maquetado, doc.texto)
        self.assertEqual(doc.avisos, [])

    def test_las_plantillas_puntuan_igual_con_pdftotext_y_con_pypdf(self):
        try:
            import pypdf  # noqa: F401
        except ImportError:
            self.skipTest("pypdf no está instalado (pip install -e .[pdf])")
        if not shutil.which("pdftotext"):
            self.skipTest("pdftotext no está instalado")
        from filtro_junior.modulos.cv import lectura
        for pdf in sorted((RAIZ / "plantillas").glob("*.pdf")):
            con_poppler = modulo_cv.analizar(lectura._pdf_con_pdftotext(pdf), pdf.name)
            con_pypdf = modulo_cv.analizar(lectura._pdf_con_pypdf(pdf), pdf.name)
            self.assertEqual(con_poppler.nota, con_pypdf.nota, pdf.name)
            self.assertEqual({h.id: h.estado for h in con_poppler.hallazgos}, {h.id: h.estado for h in con_pypdf.hallazgos}, pdf.name)


class TestPlantillasDelKit(unittest.TestCase):
    def test_estan_todas_y_no_mencionan_el_libro(self):
        carpeta = RAIZ / "plantillas"
        nombres = sorted(p.name for p in carpeta.iterdir())
        for esperado in ("First-Last-CV-english.docx", "Nombre-Apellido-CV-FP.docx", "Nombre-Apellido-CV-bootcamp.docx", "Nombre-Apellido-CV-grado.docx",
                         "Nombre-Apellido-CV-FP.pdf", "Nombre-Apellido-CV.tex", "linkedin.md", "mensajes.md"):
            self.assertIn(esperado, nombres)
        self.assertNotIn("generar.py", nombres)
        prohibido = re.compile(r"cap[ií]" r"tulo|junior " r"aumentado|e" r"book|tde[-_]" r"audit|\bel libro\b", re.I)
        for p in carpeta.iterdir():
            if p.suffix in (".md", ".tex"):
                self.assertIsNone(prohibido.search(p.read_text(encoding="utf-8")), p.name)
            elif p.suffix == ".docx":
                with zipfile.ZipFile(p) as z:
                    for n in z.namelist():
                        self.assertIsNone(prohibido.search(z.read(n).decode("utf-8", errors="ignore")), f"{p.name}:{n}")

    def test_los_docx_sacan_nota_alta(self):
        for docx in sorted((RAIZ / "plantillas").glob("*.docx")):
            informe = modulo_cv.analizar(modulo_cv.leer(docx), docx.name)
            self.assertGreaterEqual(informe.nota, 95, docx.name)


if __name__ == "__main__":
    unittest.main()
