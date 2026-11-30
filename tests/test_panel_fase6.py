"""Panel: Perfil (selectores y repos de GitHub), buscador de ofertas, candidaturas automáticas, revisar todos los proyectos y plantillas."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_buscador import Red
from test_panel_fase5 import BasePanel

from filtro_junior.modulos.buscador import ARCHIVO as BUSQUEDA

REPOS = [{"name": "pistalibre", "html_url": "https://github.com/ana/pistalibre", "description": "Reservas", "language": "Java",
          "stargazers_count": 3, "fork": False, "archived": False, "pushed_at": "2026-10-01T10:00:00Z"},
         {"name": "fork-de-algo", "html_url": "https://github.com/ana/fork-de-algo", "fork": True, "pushed_at": "2025-01-01T00:00:00Z"}]


class BaseFase6(BasePanel):
    def setUp(self):
        super().setUp()
        self.pedidos_github = []

        def repos_github(usuario, token):
            self.pedidos_github.append(usuario)
            return None if usuario == "nadie" else REPOS
        self.servidor.acciones.repos_github_fn = repos_github
        self.servidor.acciones.descargar = Red()
        self.servidor.acciones.dormir = lambda s: None

    def buscar(self, **cuerpo):
        t = self.trabajo("/api/busqueda/buscar", cuerpo)
        self.assertEqual(t["estado"], "hecho", t)
        return t["resultado"]


class TestPerfil(BaseFase6):
    def test_ciudades_varias_y_tecnologias_nuevas(self):
        self.iniciar(ciudades=["Madrid", "Remoto", "madrid"], stack=["java", "Spring Boot", "Quarkus"])
        _, e = self.api("/api/estado")
        self.assertEqual(e["candidatura"]["ciudades"], ["Madrid", "Remoto"])
        self.assertEqual(e["candidatura"]["stack"], ["Java", "Spring Boot", "Quarkus"])   # las conocidas, bien escritas; las nuevas, tal cual
        self.assertIn("Remoto", e["ciudades"])
        self.assertIn("Valencia", e["ciudades"])

    def test_una_tecnologia_demasiado_larga_se_rechaza(self):
        codigo, r = self.api("/api/inicio", {"nombre": "Ana", "formacion": "fp", "stack": ["x" * 60], "ciudad": "Madrid", "horas_semana": 10})
        self.assertEqual(codigo, 400)
        self.assertIn("demasiado largo", r["error"])

    def test_repos_de_github_para_elegir(self):
        codigo, r = self.api("/api/github/repos?usuario=%40ana")
        self.assertEqual(codigo, 200, r)
        self.assertEqual(r["usuario"], "ana")
        self.assertEqual([x["nombre"] for x in r["repos"]], ["pistalibre", "fork-de-algo"])
        self.assertTrue(r["repos"][1]["bifurcacion"])
        self.assertEqual(r["repos"][0]["actualizado"], "2026-10-01")
        self.assertEqual(self.api("/api/github/repos?usuario=nadie")[0], 400)
        self.assertEqual(self.api("/api/github/repos?usuario=no%20vale%21")[0], 400)
        self.assertEqual(self.api("/api/github/repos?usuario=")[1], {"usuario": "", "repos": []})

    def test_cambiar_de_usuario_borra_el_informe_del_anterior(self):
        self.iniciar(github="ana")
        informes = self.carpeta / "informes"
        informes.mkdir(parents=True, exist_ok=True)
        (informes / "github.html").write_text("<p>ana</p>", encoding="utf-8")
        codigo, r = self.api("/api/inicio", {"nombre": "Ana", "formacion": "fp", "stack": ["Java"], "ciudades": ["Madrid"], "github": "otra", "horas_semana": 10})
        self.assertEqual(codigo, 200)
        self.assertTrue(r["github_cambiado"])
        self.assertFalse((informes / "github.html").exists())

    def test_github_guardar_no_cambia_el_usuario(self):
        self.iniciar(github="ana")
        self.assertEqual(self.api("/api/github/guardar", {"token": "", "quitar_token": False})[0], 200)
        self.assertEqual(self.api("/api/estado")[1]["candidatura"]["github"], "ana")


class TestBuscador(BaseFase6):
    def test_buscar_guardar_y_apuntar_candidaturas(self):
        self.iniciar(ciudades=["Madrid", "Remoto"])
        r = self.buscar()
        self.assertIn("para ti", r["resumen"])
        self.assertEqual(r["errores"], [])
        self.assertTrue((self.carpeta / BUSQUEDA).is_file())

        _, b = self.api("/api/busqueda")
        ofertas = b["busqueda"]["ofertas"]
        junior = next(o for o in ofertas if o["titulo"] == "Desarrollador Java Junior")
        self.assertNotIn("descripcion", junior)        # a la página solo le llega un resumen
        self.assertLessEqual(len(junior["resumen"]), 280)
        self.assertIsNone(junior["candidatura"])
        self.assertIn("tecnoempleo", [p["id"] for p in b["portales"]])

        # «Ya me he presentado»: se apunta sola como enviada
        codigo, a = self.api("/api/busqueda/candidatura", {"id": junior["id"], "estado": "enviada"})
        self.assertEqual(codigo, 200, a)
        self.assertTrue(a["nueva"])
        self.assertEqual(a["estado"], "enviada")
        # pedir después «por enviar» no la devuelve hacia atrás ni la repite
        _, otra = self.api("/api/busqueda/candidatura", {"id": junior["id"], "estado": "por-enviar"})
        self.assertFalse(otra["nueva"])
        self.assertEqual(otra["estado"], "enviada")
        _, lista = self.api("/api/candidaturas")
        self.assertEqual([(c["empresa"], c["estado"]) for c in lista["candidaturas"]], [("Acme Software", "enviada")])
        self.assertEqual(lista["candidaturas"][0]["canal"], "Tecnoempleo")
        _, b = self.api("/api/busqueda")
        junior = next(o for o in b["busqueda"]["ofertas"] if o["id"] == junior["id"])
        self.assertEqual(junior["candidatura"]["estado"], "enviada")
        acme = next(e for e in b["busqueda"]["empresas"] if e["empresa"] == "Acme Software")
        self.assertEqual(acme["candidatura"]["estado"], "enviada")

        # Guardar y analizar: pasa a Ofertas con su radiografía
        codigo, g = self.api("/api/busqueda/guardar", {"id": junior["id"]})
        self.assertEqual(codigo, 200, g)
        self.assertTrue(g["clave"].startswith("oferta-"))
        _, b = self.api("/api/busqueda")
        junior = next(o for o in b["busqueda"]["ofertas"] if o["id"] == junior["id"])
        self.assertEqual(junior["clave"], g["clave"])
        self.assertIn(junior["guardada"], [o["nombre"] for o in self.api("/api/estado")[1]["ofertas"]])
        texto = next((self.carpeta / "ofertas").glob("*.txt")).read_text(encoding="utf-8")
        self.assertTrue(texto.startswith("Desarrollador Java Junior · Acme Software"))
        # guardarla otra vez no crea un segundo archivo
        codigo, otra = self.api("/api/busqueda/guardar", {"id": junior["id"]})
        self.assertEqual((codigo, otra["oferta"], otra.get("ya_guardada")), (200, g["oferta"], True))
        self.assertEqual(len(list((self.carpeta / "ofertas").glob("*.txt"))), 1)

        # Una búsqueda nueva conserva lo que ya habías guardado
        self.buscar()
        _, b = self.api("/api/busqueda")
        self.assertEqual(next(o for o in b["busqueda"]["ofertas"] if o["id"] == junior["id"])["clave"], g["clave"])

    def test_empresas_a_candidaturas(self):
        self.iniciar(ciudades=["Madrid"])
        self.buscar()
        codigo, a = self.api("/api/empresas/candidatura", {"empresa": "Acme Software", "estado": "por-enviar"})
        self.assertEqual(codigo, 200, a)
        self.assertTrue(a["nueva"])
        _, lista = self.api("/api/candidaturas")
        self.assertEqual(lista["candidaturas"][0]["estado"], "por-enviar")
        self.assertEqual(self.api("/api/empresas/candidatura", {"empresa": "", "estado": "enviada"})[0], 400)
        self.assertEqual(self.api("/api/empresas/candidatura", {"empresa": "Acme", "estado": "contratada"})[0], 400)

    def test_errores_amables(self):
        self.iniciar(ciudades=["Madrid"])
        self.assertEqual(self.api("/api/busqueda/guardar", {"id": "tecnoempleo:no-existe"})[0], 404)
        self.assertIsNone(self.api("/api/busqueda")[1]["busqueda"])
        self.servidor.acciones.descargar = Red(fallan=("tecnoempleo", "getmanfred"))
        r = self.buscar()
        self.assertEqual(len(r["errores"]), 2)

    def test_sin_token_403(self):
        for metodo, ruta in (("GET", "/api/busqueda"), ("GET", "/api/github/repos?usuario=ana"), ("POST", "/api/busqueda/buscar"),
                             ("POST", "/api/busqueda/guardar"), ("POST", "/api/busqueda/candidatura"), ("POST", "/api/empresas/candidatura"),
                             ("POST", "/api/repos/revisar-todos")):
            self.assertEqual(self.pedir(metodo, ruta, {"id": "x"} if metodo == "POST" else None, token=False)[0], 403, ruta)
        self.assertEqual(self.pedidos_github, [])


class TestProyectosYPlantillas(BaseFase6):
    def test_revisar_todos_avisa_de_cada_proyecto(self):
        bueno = self.repo_local("pistalibre")
        self.iniciar(repos=[str(bueno)])
        t = self.trabajo("/api/repos/revisar-todos")
        self.assertEqual(t["estado"], "hecho", t)
        lineas = [m for m in t["mensajes"] if m.startswith("@@repo|")]
        self.assertEqual([x.split("|")[2] for x in lineas], ["analizando", "hecho"])
        self.assertIsInstance(t["resultado"]["repos"][0]["nota"], int)
        _, e = self.api("/api/estado")
        resumen = e["repos"][0]["resumen"]
        self.assertEqual(resumen["nota"], t["resultado"]["repos"][0]["nota"])
        self.assertLessEqual(len(resumen["pendientes"]), 5)
        if resumen["pendientes"]:
            self.assertEqual(set(resumen["pendientes"][0]), {"titulo", "detalle", "gravedad", "critico", "puntos"})

    def test_revisar_todos_sin_proyectos(self):
        self.iniciar()
        codigo, r = self.api("/api/repos/revisar-todos", {})
        self.assertEqual(codigo, 400)
        self.assertIn("proyecto", r["error"])

    def test_plantillas_por_seccion(self):
        _, e = self.api("/api/estado")
        por_nombre = {p["nombre"]: p for p in e["plantillas"]}
        self.assertEqual(por_nombre["CV-FP.docx"]["seccion"], "word")
        self.assertEqual(por_nombre["mensajes.md"]["seccion"], "texto")
        self.assertEqual(por_nombre["mensajes.md"]["titulo"], "Mensajes de seguimiento")   # de datos/plantillas.json
        self.assertNotIn("notas.exe", por_nombre)


class TestPlantillasDelKit(unittest.TestCase):
    def test_todas_tienen_titulo_y_descripcion(self):
        from filtro_junior.nucleo import datos
        info = datos.cargar("plantillas")["archivos"]
        carpeta = Path(__file__).resolve().parents[1] / "plantillas"
        for p in carpeta.iterdir():
            self.assertIn(p.name, info, p.name)
            self.assertTrue(info[p.name]["titulo"] and info[p.name]["descripcion"], p.name)
        for nombre in info:
            self.assertTrue((carpeta / nombre).is_file(), nombre)


if __name__ == "__main__":
    unittest.main()
