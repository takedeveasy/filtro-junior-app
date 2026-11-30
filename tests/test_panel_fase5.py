"""Fase 5 · panel: LinkedIn, Candidaturas, «Prepárate la entrevista», mapa de demanda, importar de offerscan y empresas a candidaturas."""
import json
import re
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import LINKEDIN_BUENO, LINKEDIN_PROHIBIDOS, zip_de_export_linkedin
from test_cv import BUENO
from test_demanda import ofertas_del_corpus
from test_panel import RAIZ, Base, w

HOY = date(2026, 10, 26)


def hace(dias):
    return (HOY - timedelta(days=dias)).isoformat()


class BasePanel(Base):
    def setUp(self):
        super().setUp()
        self.servidor.acciones.hoy = lambda: HOY

    def subir_linkedin(self, zip_ruta):
        codigo, cuerpo, _ = self.pedir("POST", "/api/linkedin/subir", Path(zip_ruta).read_bytes())
        return codigo, json.loads(cuerpo.decode("utf-8"))

    def subir_cv(self):
        codigo, _, _ = self.pedir("POST", "/api/cv/subir?nombre=Ana-CV.txt", BUENO.encode("utf-8"))
        self.assertEqual(codigo, 200)


class TestPaginaYSeguridad(BasePanel):
    def test_diez_pantallas_y_menu_desplegable_en_ventanas_estrechas(self):
        _, cuerpo, _ = self.pedir("GET", "/")
        pagina = cuerpo.decode("utf-8")
        nombres = ["Inicio", "Perfil", "Mi CV", "Ofertas", "Mis proyectos", "LinkedIn", "GitHub", "Empresas", "Candidaturas", "Plantillas"]
        self.assertEqual(re.findall(r'<a href="#(\w+)" data-pantalla', pagina), ["inicio", "perfil", "cv", "ofertas", "proyectos", "linkedin", "github", "empresas", "candidaturas", "plantillas"])
        self.assertEqual(len(re.findall(r'<section class="pantalla"', pagina)), 10)
        opciones = re.findall(r'<option value="(\w+)">([^<]+)</option>', pagina.split('id="menu-movil"')[1].split("</select>")[0])
        self.assertEqual([n for _, n in opciones], nombres)
        css = self.pedir("GET", "/static/panel.css", token=False)[1].decode("utf-8")
        self.assertRegex(css, r"@media \(max-width:1199px\)\{\.menu \.enlaces\{display:none\}\.menu-movil\{display:block\}\}")
        js = self.pedir("GET", "/static/panel.js", token=False)[1].decode("utf-8")
        self.assertIn('getElementById("menu-movil")', js.replace("$(\"menu-movil\")", 'getElementById("menu-movil")'))
        for pantalla in ("linkedin", "candidaturas"):
            self.assertIn(f'"{pantalla}"', js)

    def test_sin_token_todo_lo_nuevo_es_403_y_no_cambia_nada(self):
        for metodo, ruta in (("GET", "/api/candidaturas"), ("GET", "/api/linkedin"), ("POST", "/api/linkedin/subir"), ("POST", "/api/linkedin/revisar"),
                             ("POST", "/api/linkedin/borrar"), ("POST", "/api/candidaturas/anadir"), ("POST", "/api/candidaturas/estado"),
                             ("POST", "/api/candidaturas/mensaje"), ("POST", "/api/candidaturas/hecha"), ("POST", "/api/repos/entrevista"), ("POST", "/api/empresas/a-candidaturas")):
            self.assertEqual(self.pedir(metodo, ruta, {"empresa": "X"} if metodo == "POST" else None, token=False)[0], 403, ruta)
            self.assertEqual(self.pedir(metodo, ruta, {"empresa": "X"} if metodo == "POST" else None, token=False, cabeceras={"Origin": "https://malo.example"})[0], 403, ruta)
        self.assertFalse(self.carpeta.exists())

    def test_hay_un_solo_boton_coral_por_pantalla_y_el_coral_solo_esta_en_el_principal(self):
        js = self.pedir("GET", "/static/panel.js", token=False)[1].decode("utf-8")
        secciones = re.split(r"\n  // -{20,} ", js)
        con_principal = {}
        for sec in secciones:
            nombre = sec.split("\n", 1)[0].strip()
            n = sec.count('"btn principal"')
            if n:
                con_principal[nombre] = n
        for nombre, n in con_principal.items():
            if nombre != "Inicio":   # el formulario de Inicio sirve para la primera vez (principal) y para editar (normal)
                self.assertEqual(n, 1, nombre)
        for pantalla in ("Perfil", "Mi CV", "Ofertas", "Mis proyectos", "LinkedIn", "GitHub", "Empresas", "Candidaturas"):
            self.assertIn(pantalla, con_principal, pantalla)
        css = (RAIZ / "src/filtro_junior/panel/panel.css").read_text(encoding="utf-8")
        for regla in re.findall(r"[^{}]*\{[^{}]*var\(--tde-coral(?:-hover)?\)[^{}]*\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
            self.assertRegex(regla, r"\.btn\.principal|\.wm b")


class TestLinkedInEnElPanel(BasePanel):
    def test_la_subida_solo_extrae_los_siete_csv_y_el_zip_no_se_guarda(self):
        self.iniciar()
        zip_ruta = zip_de_export_linkedin(self.tmp / "export.zip")
        codigo, r = self.subir_linkedin(zip_ruta)
        self.assertEqual(codigo, 200, r)
        self.assertEqual(sorted(r["archivos"]), sorted(LINKEDIN_BUENO))
        guardados = sorted(p.name for p in (self.carpeta / "linkedin").iterdir())
        self.assertEqual(guardados, sorted(LINKEDIN_BUENO))
        for prohibido in LINKEDIN_PROHIBIDOS:
            self.assertNotIn(prohibido, guardados)
        self.assertEqual([p for p in self.carpeta.rglob("*.zip")], [])
        for p in self.carpeta.rglob("*"):
            if p.is_file():
                self.assertNotIn(b"SECRETO", p.read_bytes(), p)

    def test_una_subida_con_rutas_con_puntos_no_escribe_fuera_de_linkedin(self):
        self.iniciar()
        zip_ruta = zip_de_export_linkedin(self.tmp / "e.zip", miembros={"../Profile.csv": "First Name,Headline\nMalo,Intruso\n", "../../fuera.csv": "x",
                                                                         "..\\..\\evil.csv": "x", "a/../../Skills.csv": "Name\nIntruso\n", "../candidatura.json": "{}"})
        antes = sorted(p.relative_to(self.tmp).as_posix() for p in self.tmp.rglob("*") if p.is_file())
        codigo, r = self.subir_linkedin(zip_ruta)
        self.assertEqual(codigo, 200, r)
        despues = sorted(p.relative_to(self.tmp).as_posix() for p in self.tmp.rglob("*") if p.is_file())
        nuevos = sorted(set(despues) - set(antes))
        self.assertTrue(nuevos)
        self.assertTrue(all(n.startswith("mi-candidatura/linkedin/") for n in nuevos), nuevos)
        self.assertEqual(sorted(Path(n).name for n in nuevos), sorted(LINKEDIN_BUENO))
        self.assertEqual(json.loads((self.carpeta / "candidatura.json").read_text(encoding="utf-8"))["nombre"], "Ana Pérez")
        self.assertFalse((self.tmp / "fuera.csv").exists())
        self.assertFalse((self.tmp / "evil.csv").exists())

    def test_zip_malo_vacio_o_ajeno_se_explican(self):
        self.iniciar()
        codigo, cuerpo, _ = self.pedir("POST", "/api/linkedin/subir", b"no soy un zip")
        self.assertEqual(codigo, 400)
        self.assertIn("zip", json.loads(cuerpo)["error"])
        codigo, cuerpo, _ = self.pedir("POST", "/api/linkedin/subir", b"")
        self.assertEqual(codigo, 400)
        solo = self.tmp / "solo.zip"
        import zipfile
        with zipfile.ZipFile(solo, "w") as z:
            z.writestr("Connections.csv", "x")
        codigo, r = self.subir_linkedin(solo)
        self.assertEqual(codigo, 400)
        self.assertIn("Profile.csv", r["error"])
        self.assertFalse((self.carpeta / "linkedin").exists())
        codigo, cuerpo, _ = self.pedir("POST", "/api/linkedin/revisar", {})
        self.assertEqual(codigo, 400)
        self.assertIn("zip", json.loads(cuerpo)["error"])

    def test_sin_candidatura_pide_empezar(self):
        codigo, cuerpo, _ = self.pedir("POST", "/api/linkedin/subir", zip_de_export_linkedin(self.tmp / "e.zip").read_bytes())
        self.assertEqual(codigo, 400)
        self.assertIn("Inicio", json.loads(cuerpo)["error"])

    def test_revisar_da_la_nota_el_informe_y_los_textos_para_copiar(self):
        self.iniciar()
        self.subir_cv()
        self.assertEqual(self.subir_linkedin(zip_de_export_linkedin(self.tmp / "e.zip", sustituye={"Profile.csv": "First Name,Headline\nAna,Apasionada\n"}))[0], 200)
        _, e = self.api("/api/estado")
        self.assertEqual(e["linkedin"], {"hay_export": True, "informe": False, "del_pdf": False})
        t = self.trabajo("/api/linkedin/revisar")
        self.assertEqual(t["estado"], "hecho", t)
        self.assertIsInstance(t["resultado"]["nota"], int)
        _, r = self.api("/api/linkedin")
        self.assertTrue(r["informe"])
        self.assertEqual(r["nota"], t["resultado"]["nota"])
        ids = [p["id"] for p in r["propuestas"]]
        self.assertIn("titular", ids)
        self.assertIn("acerca-de", ids)
        self.assertTrue(all(p["texto"].strip() and p["donde"] for p in r["propuestas"]))
        self.assertGreaterEqual(len(r["manual"]), 5)
        codigo, html, cab = self.pedir("GET", "/informe/linkedin")
        self.assertEqual(codigo, 200)
        self.assertIn("Textos que te propongo", html.decode("utf-8"))
        self.assertIn("default-src 'none'", cab["Content-Security-Policy"])
        _, e = self.api("/api/estado")
        self.assertTrue(e["linkedin"]["informe"])
        self.assertTrue(e["informes"]["linkedin"])

    def test_borrar_quita_los_csv_y_el_informe(self):
        self.iniciar()
        self.subir_linkedin(zip_de_export_linkedin(self.tmp / "e.zip"))
        self.trabajo("/api/linkedin/revisar")
        codigo, _ = self.api("/api/linkedin/borrar", {})
        self.assertEqual(codigo, 200)
        self.assertEqual(list((self.carpeta / "linkedin").iterdir()), [])
        self.assertFalse((self.carpeta / "informes" / "linkedin.html").exists())
        self.assertFalse((self.carpeta / "informes" / "linkedin.json").exists())
        _, r = self.api("/api/linkedin")
        self.assertFalse(r["informe"])

    def test_el_plan_del_panel_incluye_linkedin_cuando_se_ha_subido(self):
        self.iniciar()
        self.subir_cv()
        self.subir_linkedin(zip_de_export_linkedin(self.tmp / "e.zip"))
        t = self.trabajo("/api/plan/actualizar")
        self.assertEqual(t["estado"], "hecho", t)
        self.assertTrue((self.carpeta / "informes" / "linkedin.html").is_file())
        html = self.pedir("GET", "/informe/plan")[1].decode("utf-8")
        self.assertIn("LinkedIn", html)


class TestCandidaturasEnElPanel(BasePanel):
    def fechar(self, numero, fecha):
        """Pone la fecha de «actualizado» de una candidatura (como si la hubieras cambiado hace días)."""
        import csv
        ruta = self.carpeta / "candidaturas.csv"
        with ruta.open(encoding="utf-8-sig", newline="") as f:
            sep = f.readline()                      # la primera línea es «sep=,» (para Excel)
            filas = list(csv.reader(f))
        filas[numero][filas[0].index("actualizado")] = fecha
        with ruta.open("w", encoding="utf-8-sig", newline="") as f:
            f.write(sep)
            csv.writer(f).writerows(filas)

    def anadir(self, **datos):
        return self.api("/api/candidaturas/anadir", datos)

    def test_alta_cambio_de_estado_y_tabla_con_fechas_inyectadas(self):
        self.iniciar()
        codigo, r = self.anadir(empresa="Acme Software", puesto="Dev Java", canal="LinkedIn", contacto="Marta Ruiz", enlace="https://acme.example/o1", proyecto="PistaLibre")
        self.assertEqual((codigo, r), (200, {"numero": 1}))
        codigo, r = self.anadir(empresa="")
        self.assertEqual(codigo, 400)
        codigo, r = self.anadir(empresa="ACME Software, S.L.", puesto="dev java")
        self.assertEqual(codigo, 400)
        self.assertIn("Ya tienes esa candidatura", r["error"])
        _, c = self.api("/api/candidaturas")
        fila = c["candidaturas"][0]
        self.assertEqual((fila["empresa"], fila["estado"], fila["fecha"], fila["actualizado"], fila["proyecto_destacado"]), ("Acme Software", "por-enviar", hoy_iso(), hoy_iso(), "PistaLibre"))
        self.assertEqual(list(c["estados"]), ["por-enviar", "enviada", "respuesta", "entrevista", "prueba", "oferta", "rechazada", "descartada"])
        codigo, r = self.api("/api/candidaturas/estado", {"numero": 1, "estado": "enviada", "nota": "por LinkedIn"})
        self.assertEqual((codigo, r), (200, {"numero": 1, "estado": "enviada"}))
        self.assertEqual(self.api("/api/candidaturas/estado", {"numero": 1, "estado": "inventado"})[0], 400)
        self.assertEqual(self.api("/api/candidaturas/estado", {"numero": 9, "estado": "enviada"})[0], 400)
        self.assertIn("por LinkedIn", (self.carpeta / "candidaturas.csv").read_text(encoding="utf-8-sig"))

    def test_esta_semana_y_el_mensaje_que_toca_con_los_huecos(self):
        self.iniciar()
        self.api("/api/candidaturas/anadir", {"empresa": "Acme", "puesto": "Dev", "contacto": "Marta", "estado": "enviada"})
        self.fechar(1, hace(8))
        _, c = self.api("/api/candidaturas")
        self.assertEqual(c["mensajes_por_enviar"], 1)
        a = c["esta_semana"][0]
        self.assertEqual((a["accion"], a["empresa"], a["dias"], a["vencida"]), ("Haz un seguimiento", "Acme", 8, True))
        self.assertEqual(a["mensajes"], [{"numero": 11, "titulo": "Seguimiento de una candidatura enviada"}])
        codigo, m = self.api("/api/candidaturas/mensaje", {"numero": 1})
        self.assertEqual(codigo, 200, m)
        msg = m["mensajes"][0]
        self.assertEqual(msg["numero"], 11)
        self.assertIn("Hola, Marta. Hace 8 días", msg["texto"])
        self.assertIn("[proyecto]", msg["pendientes"])
        self.assertIn("[proyecto]", msg["texto"])
        codigo, m = self.api("/api/candidaturas/mensaje", {"numero": 1, "mensaje": 4})
        self.assertEqual(m["mensajes"][0]["numero"], 4)
        self.assertEqual(self.api("/api/candidaturas/mensaje", {"numero": 1, "mensaje": 99})[0], 400)
        self.api("/api/candidaturas/anadir", {"empresa": "Fria", "canal": "portal de empleo"})
        codigo, r = self.api("/api/candidaturas/mensaje", {"numero": 2})   # por enviar a una oferta: la nota que la acompaña
        self.assertEqual(codigo, 200, r)
        self.assertEqual(r["mensajes"][0]["numero"], 12)
        _, e = self.api("/api/estado")
        self.assertEqual(e["candidaturas"], {"total": 2, "acciones": 2, "mensajes": 2})

    def test_embudo_en_la_pantalla(self):
        self.iniciar()
        for i in range(10):
            self.api("/api/candidaturas/anadir", {"empresa": f"E{i}", "canal": "LinkedIn" if i % 2 else "correo", "estado": "enviada"})
        _, c = self.api("/api/candidaturas")
        self.assertEqual(c["embudo"]["tasas"]["global"], 0)
        for i in (1, 3):
            self.api("/api/candidaturas/estado", {"numero": i, "estado": "respuesta"})
        _, c = self.api("/api/candidaturas")
        self.assertEqual((c["embudo"]["respuestas"], c["embudo"]["tasas"]["global"]), (2, 20))
        self.assertEqual({x["nombre"]: x["tasa"] for x in c["embudo"]["tasas"]["por_canal"]}, {"correo": 40, "LinkedIn": 0})

    def test_tabla_ilegible_se_explica(self):
        self.iniciar()
        (self.carpeta / "candidaturas.csv").write_text("nombre,estado\nAcme,enviada\n", encoding="utf-8")
        codigo, r = self.api("/api/candidaturas")
        self.assertEqual(codigo, 400)
        self.assertIn("empresa", r["error"])
        _, e = self.api("/api/estado")
        self.assertIn("error", e["candidaturas"])

    def test_el_plan_resume_las_candidaturas_en_el_inicio(self):
        self.iniciar()
        self.subir_cv()
        self.api("/api/candidaturas/anadir", {"empresa": "Acme", "estado": "enviada"})
        self.fechar(1, hace(9))
        self.assertEqual(self.trabajo("/api/plan/actualizar")["estado"], "hecho")
        _, e = self.api("/api/estado")
        ca = e["plan"]["candidaturas"]
        self.assertEqual((ca["total"], ca["mensajes"], ca["vencida"]["empresa"]), (1, 1, "Acme"))


def hoy_iso():
    return HOY.isoformat()


class TestEntrevistaEnElPanel(BasePanel):
    def preparar(self):
        self.iniciar()
        self.subir_cv()
        ruta = self.tmp / "pistalibre"
        ruta.mkdir()
        w(ruta, "README.md", "# proyecto\n")
        w(ruta, "package.json", '{"name":"x"}')
        w(ruta, "src/app.js", "console.log('x');\n" * 30)
        self.assertEqual(self.api("/api/repos/agregar", {"repo": str(ruta)})[0], 200)
        return str(ruta)

    def test_prepara_la_entrevista_y_muestra_el_informe_con_la_chuleta(self):
        ruta = self.preparar()
        t = self.trabajo("/api/repos/entrevista", {"repo": ruta, "oferta": ""})
        self.assertEqual(t["estado"], "hecho", t)
        self.assertEqual(t["resultado"]["clave"], "entrevista-pistalibre")
        self.assertGreater(t["resultado"]["preguntas"], 10)
        codigo, html, _ = self.pedir("GET", "/informe/entrevista-pistalibre")
        self.assertEqual(codigo, 200)
        pagina = html.decode("utf-8")
        self.assertIn("Chuleta para imprimir", pagina)
        self.assertIn("src/app.js", pagina)
        self.assertEqual(len(re.findall(r"<b>\d+\. ", pagina)), t["resultado"]["preguntas"])   # el informe lleva todas
        self.assertNotIn("Preguntas para hacer tú", pagina)

    def test_con_oferta_incluye_las_preguntas_de_lo_que_pide(self):
        ruta = self.preparar()
        self.assertEqual(self.api("/api/oferta", {"texto": "Desarrollador junior\nRequisitos\n- Docker\n- Kafka\nOfrecemos salario competitivo y proyecto en cliente final."})[0], 200)
        _, o = self.api("/api/ofertas")
        nombre = o["ofertas"][0]["nombre"]
        t = self.trabajo("/api/repos/entrevista", {"repo": ruta, "oferta": nombre})
        self.assertEqual(t["estado"], "hecho", t)
        pagina = self.pedir("GET", "/informe/entrevista-pistalibre")[1].decode("utf-8")
        self.assertIn("Docker", pagina)
        self.assertIn("No lo he usado en un proyecto", pagina)
        self.assertIn("Preguntas para hacer tú al final", pagina)

    def test_errores_amables(self):
        ruta = self.preparar()
        codigo, r = self.api("/api/repos/entrevista", {"repo": str(self.tmp / "otro")})
        self.assertEqual(codigo, 404)
        self.assertIn("no está en tu lista", r["error"])
        codigo, r = self.api("/api/repos/entrevista", {"repo": ruta, "oferta": "no-existe"})
        self.assertEqual(codigo, 404)
        self.assertEqual(r["error"], "No encuentro esa oferta.")

    def test_un_repo_por_url_se_prepara_con_el_clonador_simulado(self):
        self.iniciar()
        clon = self.tmp / "clon"
        carpeta = clon / "repo"
        carpeta.mkdir(parents=True)
        w(carpeta, "README.md", "# turnos\n")
        w(carpeta, "package.json", '{"name":"turnos"}')
        self.servidor.acciones.clonador = lambda url: carpeta
        self.assertEqual(self.api("/api/repos/agregar", {"repo": "https://github.com/ana/turnos"})[0], 200)
        t = self.trabajo("/api/repos/entrevista", {"repo": "https://github.com/ana/turnos"})
        self.assertEqual(t["estado"], "hecho", t)
        self.assertEqual(t["resultado"]["clave"], "entrevista-turnos")
        self.assertFalse(clon.exists())    # el clon temporal se borra como en el resto de revisiones


class TestOfertasEnElPanel(BasePanel):
    def guardar_ofertas(self, n):
        for _, texto in ofertas_del_corpus(n):
            self.assertEqual(self.api("/api/oferta", {"texto": texto})[0], 200)

    def test_con_cinco_ofertas_aparece_el_mapa_de_demanda_y_con_menos_no(self):
        self.iniciar()
        self.subir_cv()
        self.guardar_ofertas(4)
        self.assertEqual(self.pedir("GET", "/informe/demanda")[0], 404)
        _, e = self.api("/api/estado")
        self.assertFalse(e["informes"]["demanda"])
        self.guardar_ofertas(5)
        self.assertEqual(self.pedir("GET", "/informe/demanda")[0], 200)
        _, e = self.api("/api/estado")
        self.assertTrue(e["informes"]["demanda"])
        pagina = self.pedir("GET", "/informe/demanda")[1].decode("utf-8")
        for trozo in ("Qué aprender o demostrar primero", "El mercado de tus ofertas", "Tu CV"):
            self.assertIn(trozo, pagina)
        # al quitar una oferta quedan menos de cinco y el mapa desaparece
        _, o = self.api("/api/ofertas")
        self.assertGreaterEqual(len(o["ofertas"]), 5)
        for oferta in o["ofertas"][: len(o["ofertas"]) - 4]:
            self.api("/api/oferta/quitar", {"nombre": oferta["nombre"]})
        self.assertEqual(len(self.api("/api/ofertas")[1]["ofertas"]), 4)
        self.assertEqual(self.pedir("GET", "/informe/demanda")[0], 404)

class TestEmpresasACandidaturas(BasePanel):
    def test_anade_las_empresas_buscadas_sin_duplicar(self):
        self.iniciar()
        codigo, r = self.api("/api/empresas/a-candidaturas", {})
        self.assertEqual(codigo, 400)
        self.assertIn("Todavía no has buscado empresas", r["error"])
        self.api("/api/github/guardar", {"usuario": "ana", "token": "t"})
        t = self.trabajo("/api/empresas/buscar", {"ciudad": "valencia", "lenguajes": ["java"]})
        self.assertEqual(t["estado"], "hecho", t)
        self.assertTrue((self.carpeta / "informes" / "empresas.json").is_file())
        codigo, r = self.api("/api/empresas/a-candidaturas", {})
        self.assertEqual((codigo, r["añadidas"], r["repetidas"]), (200, 1, 0))
        _, c = self.api("/api/candidaturas")
        fila = c["candidaturas"][0]
        self.assertEqual((fila["empresa"], fila["estado"], fila["tipo"], fila["canal"]), ("Acme Software", "por-enviar", "Empresa", "espontánea"))
        _, r = self.api("/api/empresas/a-candidaturas", {})
        self.assertEqual((r["añadidas"], r["repetidas"]), (0, 1))
        self.assertEqual(len(self.api("/api/candidaturas")[1]["candidaturas"]), 1)


class TestSubidaYEnlaces(BasePanel):
    def test_un_nombre_de_cv_demasiado_largo_da_un_error_claro(self):
        self.iniciar()
        codigo, cuerpo, _ = self.pedir("POST", "/api/cv/subir?nombre=" + "a" * 300 + ".txt", BUENO.encode("utf-8"))
        self.assertEqual(400, codigo)
        self.assertIn("demasiado largo", cuerpo.decode("utf-8"))

    def test_los_enlaces_externos_solo_llevan_href_si_son_http(self):
        js = self.pedir("GET", "/static/panel.js", token=False)[1].decode("utf-8")
        self.assertRegex(js, r"const fuera = \(href, texto, clase\) => el\(\"a\", \{ href: /\^https\?:")


if __name__ == "__main__":
    unittest.main()
