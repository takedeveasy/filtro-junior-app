"""Punto 5 del plan de mejoras · candidaturas: «Ya lo he enviado», mensajes según los días y el idioma, y «por qué no me responden»."""
import csv
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_panel_fase5 import HOY as HOY_PANEL
from test_panel_fase5 import BasePanel

from filtro_junior import cli
from filtro_junior.modulos import seguimiento
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.modulos.seguimiento import mensajes
from filtro_junior.modulos.seguimiento.tabla import Fila, vacia
from filtro_junior.nucleo import datos
from filtro_junior.plan import candidatura as cand

HOY = date(2026, 10, 27)


def hace(dias):
    return (HOY - timedelta(days=dias)).isoformat()


def tabla_con(filas):
    """Una tabla con esas candidaturas (diccionarios con las columnas que importan)."""
    t = seguimiento.Tabla(Path("candidaturas.csv"), datos.columnas_tracker())
    for i, campos in enumerate(filas, 1):
        base = {c: "" for c in t.columnas}
        base.update(campos)
        t.filas.append(Fila(base, i))
    return t


def acciones(t, dia=HOY):
    return [(a["regla"], a["fila"]) for a in seguimiento.esta_semana(t, dia)]


class YaLoHeEnviadoTest(unittest.TestCase):
    def test_el_primer_seguimiento_se_marca_y_no_vuelve_a_salir(self):
        t = tabla_con([{"empresa": "Acme", "estado": "enviada", "actualizado": hace(8)}])
        self.assertEqual(acciones(t), [("seguimiento", 1)])
        seguimiento.marcar_hecha(t.filas[0], "seguimiento", HOY)
        self.assertEqual(acciones(t), [])
        self.assertIn("seguimiento=2026-10-27", t.filas[0].get("hecho"))
        self.assertIn("hecho · Haz un seguimiento", t.filas[0].get("notas"))

    def test_el_ultimo_seguimiento_llega_una_semana_despues_del_primero(self):
        t = tabla_con([{"empresa": "Acme", "estado": "enviada", "actualizado": hace(20)}])
        seguimiento.marcar_hecha(t.filas[0], "seguimiento", HOY - timedelta(days=6))
        self.assertEqual(acciones(t), [])                                  # aún no ha pasado una semana
        self.assertEqual(acciones(t, HOY + timedelta(days=1)), [("seguimiento-final", 1)])

    def test_el_ultimo_seguimiento_es_otro_mensaje_que_el_primero(self):
        t = tabla_con([{"empresa": "Acme", "estado": "enviada", "actualizado": hace(30), "hecho": "seguimiento=" + hace(10)}])
        (a,) = seguimiento.esta_semana(t, HOY)
        self.assertEqual((a["regla"], a["mensajes"]), ("seguimiento-final", [13]))
        self.assertNotEqual(mensajes.por_numero(13)["texto"], mensajes.por_numero(11)["texto"])

    def test_tras_dos_seguimientos_sin_respuesta_toca_cerrarla(self):
        t = tabla_con([{"empresa": "Acme", "estado": "enviada", "actualizado": hace(40), "hecho": f"seguimiento={hace(20)};seguimiento-final={hace(8)}"}])
        (a,) = seguimiento.esta_semana(t, HOY)
        self.assertEqual((a["regla"], a["pasa_a"], a["boton"]), ("cerrar", "descartada", "Pasarla a descartada"))
        self.assertEqual(seguimiento.marcar_hecha(t.filas[0], "cerrar", HOY), "descartada")
        self.assertEqual(t.filas[0].estado, "descartada")

    def test_una_candidatura_por_enviar_pasa_a_enviada(self):
        t = tabla_con([{"empresa": "Acme", "estado": "por-enviar", "actualizado": hace(5)}])
        (a,) = seguimiento.esta_semana(t, HOY)
        self.assertEqual((a["regla"], a["boton"]), ("enviar", "Ya la he enviado"))
        self.assertEqual(seguimiento.marcar_hecha(t.filas[0], "enviar", HOY), "enviada")
        self.assertEqual(t.filas[0].get("actualizado"), HOY.isoformat())
        self.assertEqual(acciones(t), [])

    def test_las_acciones_de_plazo_corto_tambien_desaparecen(self):
        t = tabla_con([{"empresa": "Acme", "estado": "entrevista", "actualizado": hace(0)}])
        self.assertEqual(acciones(t), [("agradecer", 1)])
        seguimiento.marcar_hecha(t.filas[0], "agradecer", HOY)
        self.assertEqual(acciones(t), [])            # sigue dentro del plazo (0 días), pero ya está hecha

    def test_cambiar_de_estado_empieza_de_cero(self):
        t = tabla_con([{"empresa": "Acme", "estado": "enviada", "actualizado": hace(9), "hecho": "seguimiento=" + hace(2)}])
        seguimiento.cambiar_estado(t.filas[0], "entrevista", HOY)
        self.assertEqual(t.filas[0].get("hecho"), "")

    def test_no_se_marca_una_accion_que_ya_no_toca(self):
        t = tabla_con([{"empresa": "Acme", "estado": "entrevista", "actualizado": hace(0)}])
        with self.assertRaises(seguimiento.ErrorSeguimiento):
            seguimiento.marcar_hecha(t.filas[0], "seguimiento", HOY)
        with self.assertRaises(seguimiento.ErrorSeguimiento):
            seguimiento.marcar_hecha(t.filas[0], "no-existe", HOY)

    def test_lo_hecho_se_guarda_en_el_csv_y_se_conserva(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "candidaturas.csv"
            t = vacia(ruta)
            seguimiento.añadir(t, "Acme", HOY - timedelta(days=9), "enviada")
            seguimiento.marcar_hecha(t.filas[0], "seguimiento", HOY)
            seguimiento.guardar(t)
            otra = seguimiento.leer(ruta)
            self.assertEqual(otra.filas[0].hechas(), {"seguimiento": HOY})
            self.assertEqual(acciones(otra), [])

    def test_un_csv_antiguo_sin_las_columnas_nuevas_sigue_funcionando(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = Path(d) / "candidaturas.csv"
            ruta.write_text("fecha,empresa,estado,actualizado\n" + f"{hace(9)},Acme,enviada,{hace(9)}\n", encoding="utf-8")
            t = seguimiento.leer(ruta)
            self.assertEqual(acciones(t), [("seguimiento", 1)])
            seguimiento.marcar_hecha(t.filas[0], "seguimiento", HOY)
            seguimiento.guardar(t)
            cabecera = list(csv.reader(io.StringIO(ruta.read_text(encoding="utf-8-sig"))))[1]     # la primera línea es «sep=,» (para Excel)
            self.assertIn("hecho", cabecera)
            self.assertIn("idioma", cabecera)


class IdiomaDeLosMensajesTest(unittest.TestCase):
    def test_cada_mensaje_clave_tiene_su_version_en_ingles(self):
        for es, en in ((3, 19), (6, 17), (7, 18), (11, 15), (12, 14), (13, 16)):
            self.assertEqual(mensajes.para_idioma(es, "en"), en)
            self.assertEqual(mensajes.para_idioma(es, "es"), es)
            self.assertEqual(mensajes.por_numero(en)["idioma"], "en")
        self.assertEqual(mensajes.para_idioma(9, "en"), 9)       # sin versión en inglés, el original

    def test_una_candidatura_en_ingles_recibe_los_mensajes_en_ingles(self):
        t = tabla_con([{"empresa": "Acme", "estado": "enviada", "actualizado": hace(8), "idioma": "en"},
                       {"empresa": "Beta", "estado": "enviada", "actualizado": hace(8)}])
        por_fila = {a["fila"]: a["mensajes"] for a in seguimiento.esta_semana(t, HOY)}
        self.assertEqual(por_fila, {1: [15], 2: [11]})

    def test_los_corchetes_en_ingles_se_rellenan(self):
        valores = mensajes.valores_de({"usuario": "Ana", "proyecto": "PistaLibre", "enlace": "https://x.dev", "stack": "Java"},
                                      {"empresa": "Acme", "puesto": "Junior Developer", "contacto": "Marta"}, 8)
        m = mensajes.preparar(15, valores)
        self.assertEqual(m["pendientes"], [])
        for dato in ("Marta", "Acme", "Junior Developer", "PistaLibre", "https://x.dev", "Java", "8 days"):
            self.assertIn(dato, m["texto"])

    def test_el_idioma_se_lee_de_la_columna(self):
        for valor, esperado in (("en", "en"), ("EN", "en"), ("inglés", "en"), ("english", "en"), ("es", "es"), ("", "es"), ("fr", "es")):
            self.assertEqual(Fila({"idioma": valor}).idioma, esperado, valor)

    def test_anadir_con_idioma_lo_guarda(self):
        t = vacia(Path("c.csv"))
        fila = seguimiento.añadir(t, "Acme", HOY, "enviada", idioma="en")
        self.assertEqual(fila.idioma, "en")


class MensajesDeCandidaturaTest(unittest.TestCase):
    def test_en_ingles_la_lista_se_une_con_and(self):
        from filtro_junior.plan import contexto
        self.assertEqual(contexto._unir(["C#", "Unity", "Godot"], "en"), "C#, Unity and Godot")
        self.assertEqual(contexto._unir(["C#", "Unity", "Godot"]), "C#, Unity y Godot")

    def test_el_stack_es_el_del_repo_de_esa_candidatura(self):
        from types import SimpleNamespace
        from unittest import mock

        from filtro_junior.plan import contexto
        c = SimpleNamespace(nombre="Ana", github="", stack=["Node.js", "React"], formacion="fp", repos=[], ciudad_principal=lambda: "Valencia")
        informes = [{"nota": 80, "objetivo": "juego", "extra": {"repo": "juego", "tecnologias": ["C#", "Unity"]}, "hallazgos": []}]
        with mock.patch.object(contexto, "_informes_de_repos", return_value=informes):
            self.assertEqual(contexto.contexto_mensajes(c, "en")["stack"], "Unity")
        with mock.patch.object(contexto, "_informes_de_repos", return_value=[]):
            self.assertEqual(contexto.contexto_mensajes(c)["stack"], "Node.js y React")

    def test_la_nota_que_acompana_la_candidatura_no_dice_que_ya_se_envio(self):
        for numero in (12, 14):
            texto = mensajes.por_numero(numero)["texto"].lower()
            self.assertNotIn("acabo de enviar", texto)
            self.assertNotIn("just sent", texto)

    def test_el_ultimo_seguimiento_no_se_titula_a_las_dos_semanas(self):
        for numero in (13, 16):
            self.assertNotIn("dos semanas", mensajes.por_numero(numero)["titulo"])


class DiagnosticoTest(unittest.TestCase):
    def diagnostico(self, filas, encaje=None):
        t = tabla_con(filas)
        emb = seguimiento.embudo(t)
        return {d["id"]: d["texto"] for d in seguimiento.diagnostico(t, emb, encaje)}

    def enviadas(self, n, estado="enviada", canal="LinkedIn"):
        return [{"empresa": f"E{canal}{estado}{i}", "estado": estado, "canal": canal, "actualizado": hace(1)} for i in range(n)]

    def test_con_pocas_candidaturas_no_diagnostica(self):
        self.assertEqual(self.diagnostico(self.enviadas(9)), {})

    def test_muchas_enviadas_y_ninguna_respuesta_manda_a_revisar_el_cv(self):
        d = self.diagnostico(self.enviadas(10))
        self.assertIn("sin-respuestas", d)
        self.assertIn("Has enviado 10 candidaturas", d["sin-respuestas"])
        self.assertIn("CV", d["sin-respuestas"])
        self.assertNotIn("encaje medio", d["sin-respuestas"])

    def test_el_encaje_medio_separa_a_que_te_presentas_de_el_cv(self):
        bajo = self.diagnostico(self.enviadas(10), encaje=32.4)["sin-respuestas"]
        alto = self.diagnostico(self.enviadas(10), encaje=78)["sin-respuestas"]
        self.assertIn("del 32 %", bajo)
        self.assertIn("se parezcan más a lo que ya demuestras", bajo)
        self.assertIn("del 78 %", alto)
        self.assertIn("no parece un problema de a qué te presentas", alto)

    def test_respuestas_sin_entrevistas_manda_a_preparar_la_primera_llamada(self):
        d = self.diagnostico(self.enviadas(8) + self.enviadas(3, "respuesta", "correo") + self.enviadas(2, "rechazada", "correo"))
        self.assertIn("sin-entrevistas", d)
        self.assertIn("primera llamada", d["sin-entrevistas"])
        self.assertNotIn("sin-respuestas", d)

    def test_si_ya_hay_entrevistas_no_lo_dice(self):
        d = self.diagnostico(self.enviadas(8) + self.enviadas(3, "respuesta", "correo") + self.enviadas(1, "entrevista", "correo"))
        self.assertNotIn("sin-entrevistas", d)

    def test_un_canal_que_funciona_mejor(self):
        filas = (self.enviadas(6, "enviada", "portal") + self.enviadas(4, "enviada", "LinkedIn") + self.enviadas(1, "respuesta", "portal") * 0
                 + [{"empresa": f"R{i}", "estado": "respuesta", "canal": "LinkedIn", "actualizado": hace(1)} for i in range(3)])
        d = self.diagnostico(filas)
        self.assertIn("canal", d)
        self.assertIn("Por LinkedIn responde el 43 %", d["canal"])
        self.assertIn("frente al 0 % por portal", d["canal"])

    def test_dos_canales_parecidos_no_son_noticia(self):
        filas = [{"empresa": f"{c}{i}", "estado": e, "canal": c, "actualizado": hace(1)}
                 for c in ("A", "B") for i, e in enumerate(["respuesta", "enviada", "enviada", "enviada", "enviada", "enviada"])]
        self.assertNotIn("canal", self.diagnostico(filas))

    def test_va_en_el_informe_y_en_el_html(self):
        t = tabla_con(self.enviadas(10))
        informe = seguimiento.analizar(t, HOY)
        self.assertEqual([d["id"] for d in informe.extra["diagnostico"]], ["sin-respuestas"])
        from filtro_junior.informes import html as informe_html
        self.assertIn("¿Por qué no me responden?", informe_html.renderizar(informe, top=10))


class ComandoHechoTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.d))
        self.carpeta = self.d / cand.NOMBRE_CARPETA
        cand.guardar(cand.Candidatura(nombre="Ana", carpeta=self.carpeta))
        t = vacia(self.carpeta / seguimiento.ARCHIVO)
        seguimiento.añadir(t, "Acme", HOY - timedelta(days=9), "enviada")
        seguimiento.guardar(t)

    def ejecutar(self, *argv):
        salida, error = io.StringIO(), io.StringIO()
        with redirect_stdout(salida), redirect_stderr(error):
            codigo = cli.main_seguimiento(list(argv) + ["--carpeta", str(self.carpeta)], HOY)
        return codigo, salida.getvalue(), error.getvalue()

    def test_hecho_marca_la_accion_y_la_quita_de_esta_semana(self):
        codigo, salida, _ = self.ejecutar("hecho", "Acme")
        self.assertEqual(codigo, 0)
        self.assertIn("hecho · Haz un seguimiento", salida)
        self.assertEqual(acciones(seguimiento.leer(self.carpeta / seguimiento.ARCHIVO)), [])

    def test_hecho_sin_accion_pendiente_lo_dice(self):
        self.ejecutar("hecho", "Acme")
        codigo, _, error = self.ejecutar("hecho", "Acme")
        self.assertNotEqual(codigo, 0)
        self.assertIn("no hay ninguna acción pendiente", error)

    def test_anadir_con_idioma_y_el_mensaje_sale_en_ingles(self):
        self.assertEqual(self.ejecutar("añadir", "--empresa", "Globex", "--puesto", "Junior Developer", "--estado", "enviada", "--idioma", "en")[0], 0)
        codigo, salida, _ = self.ejecutar("mensaje", "Globex")
        self.assertEqual(codigo, 0)
        self.assertIn("Hi ", salida)
        self.assertIn("Globex", salida)


class PanelTest(BasePanel):
    def candidatura_enviada_hace(self, dias, **extra):
        self.iniciar()
        self.assertEqual(self.api("/api/candidaturas/anadir", {"empresa": "Acme", "estado": "enviada", **extra})[0], 200)
        ruta = self.carpeta / seguimiento.ARCHIVO
        t = seguimiento.leer(ruta)
        t.filas[0].campos["actualizado"] = (HOY_PANEL - timedelta(days=dias)).isoformat()
        seguimiento.guardar(t)

    def test_ya_lo_he_enviado_quita_la_accion_de_esta_semana(self):
        self.candidatura_enviada_hace(9)
        _, r = self.api("/api/candidaturas")
        (accion,) = r["esta_semana"]
        self.assertEqual((accion["regla"], accion["boton"]), ("seguimiento", "Ya lo he enviado"))
        codigo, h = self.api("/api/candidaturas/hecha", {"numero": 1, "regla": "seguimiento"})
        self.assertEqual(codigo, 200, h)
        self.assertEqual(self.api("/api/candidaturas")[1]["esta_semana"], [])

    def test_una_accion_desconocida_es_un_error_claro(self):
        self.candidatura_enviada_hace(9)
        codigo, r = self.api("/api/candidaturas/hecha", {"numero": 1, "regla": "inventada"})
        self.assertEqual(codigo, 400)
        self.assertIn("No conozco la acción", r["error"])

    def test_una_candidatura_en_ingles_ofrece_el_mensaje_en_ingles(self):
        self.candidatura_enviada_hace(9, idioma="en")
        _, r = self.api("/api/candidaturas")
        self.assertEqual(r["candidaturas"][0]["idioma"], "en")
        self.assertEqual([m["numero"] for m in r["esta_semana"][0]["mensajes"]], [15])
        _, m = self.api("/api/candidaturas/mensaje", {"numero": 1})
        self.assertIn("Hi ", m["mensajes"][0]["texto"])

    def test_ver_el_mensaje_que_toca_es_el_de_la_tarjeta(self):
        self.candidatura_enviada_hace(30)
        ruta = self.carpeta / seguimiento.ARCHIVO
        t = seguimiento.leer(ruta)
        t.filas[0].campos["hecho"] = "seguimiento=" + (HOY_PANEL - timedelta(days=8)).isoformat()
        seguimiento.guardar(t)
        _, r = self.api("/api/candidaturas")
        self.assertEqual([m["numero"] for m in r["esta_semana"][0]["mensajes"]], [13])
        _, m = self.api("/api/candidaturas/mensaje", {"numero": 1})
        self.assertEqual([x["numero"] for x in m["mensajes"]], [13])

    def test_con_los_dos_seguimientos_hechos_el_mensaje_sigue_siendo_el_ultimo(self):
        self.candidatura_enviada_hace(40)
        t = seguimiento.leer(self.carpeta / seguimiento.ARCHIVO)
        t.filas[0].campos["hecho"] = f"seguimiento={(HOY_PANEL - timedelta(days=20)).isoformat()};seguimiento-final={(HOY_PANEL - timedelta(days=8)).isoformat()}"
        seguimiento.guardar(t)
        _, m = self.api("/api/candidaturas/mensaje", {"numero": 1})
        self.assertEqual([x["numero"] for x in m["mensajes"]], [13])

    def test_la_respuesta_trae_el_diagnostico(self):
        self.iniciar()
        self.assertEqual(self.api("/api/candidaturas")[1]["diagnostico"], [])


if __name__ == "__main__":
    unittest.main()
