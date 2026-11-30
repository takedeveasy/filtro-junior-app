"""Fase 5 · seguimiento de candidaturas, mensajes, importar de offerscan y empresas a seguimiento (con fechas inyectadas y sin red)."""
import csv
import io
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixtures import base_offerscan, informe_offerscan
from test_empresas import github_falso

from filtro_junior import cli, red
from filtro_junior.informes import html as informe_html
from filtro_junior.informes import markdown as informe_md
from filtro_junior.modulos import seguimiento
from filtro_junior.modulos.empresas import radar
from filtro_junior.modulos.importar import offerscan as importar_offerscan
from filtro_junior.modulos.repo.repo import borrar_temporal
from filtro_junior.modulos.seguimiento import mensajes, reglas
from filtro_junior.nucleo import datos

RAIZ = Path(__file__).resolve().parents[1]
HOY = date(2026, 10, 26)


def hace(dias):
    return (HOY - timedelta(days=dias)).isoformat()


def ejecutar(*argv, hoy=HOY):
    """cli.main con la fecha de hoy inyectada para seguimiento e importar."""
    salida, error = io.StringIO(), io.StringIO()
    with redirect_stdout(salida), redirect_stderr(error):
        if argv and argv[0] == "seguimiento":
            codigo = cli.main_seguimiento(list(argv[1:]), hoy)
        elif argv and argv[0] == "importar":
            codigo = cli.main_importar(list(argv[1:]), hoy)
        else:
            codigo = cli.main(list(argv))
    return codigo, salida.getvalue(), error.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(borrar_temporal, Path(self.tmp))
        self.carpeta = self.tmp / "mi-candidatura"
        codigo, _, error = ejecutar("inicio", "--no-interactivo", "--carpeta", str(self.carpeta), "--nombre", "Lucía Ramos", "--formacion", "fp",
                                    "--stack", "Java,Spring Boot", "--ciudad", "Valencia")
        self.assertEqual(codigo, 0, error)
        self.csv = self.carpeta / "candidaturas.csv"

    def seg(self, *argv, hoy=HOY):
        return ejecutar("seguimiento", *argv, "--carpeta", str(self.carpeta), hoy=hoy)

    def escribir_csv(self, filas, columnas=None, delimitador=",", bom=True):
        columnas = columnas or datos.columnas_tracker()
        with self.csv.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
            escritor = csv.writer(f, delimiter=delimitador)
            escritor.writerow(columnas)
            for fila in filas:
                escritor.writerow([fila.get(c, "") for c in columnas])

    def tabla(self):
        return seguimiento.leer(self.csv)


class TestFormato(Base):
    def test_columnas_del_tracker_con_actualizado_y_estados(self):
        columnas = datos.columnas_tracker()
        self.assertEqual(columnas[:3], ["fecha", "empresa", "tipo"])
        self.assertIn("actualizado", columnas)
        self.assertEqual(columnas[columnas.index("estado") + 1], "actualizado")
        self.assertEqual(columnas[-2:], ["idioma", "hecho"])      # las que añadió el punto 5 van al final: los CSV antiguos las ganan al guardar
        self.assertLess(columnas.index("notas"), columnas.index("idioma"))
        self.assertEqual(list(datos.seguimiento()["estados"]), ["por-enviar", "enviada", "respuesta", "entrevista", "prueba", "oferta", "rechazada", "descartada"])

    def test_el_csv_va_en_utf8_con_bom_y_con_las_columnas_del_tracker(self):
        self.assertEqual(self.seg("añadir", "--empresa", "Acme Ñandú", "--puesto", "Desarrolladora")[0], 0)
        crudo = self.csv.read_bytes()
        self.assertTrue(crudo.startswith(b"\xef\xbb\xbf"))
        texto = crudo.decode("utf-8-sig")
        self.assertEqual(texto.splitlines()[:2], ["sep=,", ",".join(datos.columnas_tracker())])   # «sep=,» para que Excel en español lo abra en columnas
        self.assertIn("Acme Ñandú", texto)
        self.assertIn(HOY.isoformat(), texto)

    def test_el_csv_de_empresas_tiene_las_mismas_columnas(self):
        from filtro_junior.modulos import empresas as modulo_empresas
        from filtro_junior.modulos.empresas.radar import Empresa, ResultadoRadar
        informe = modulo_empresas._a_informe(ResultadoRadar(["valencia"], [], 1, 1, [Empresa("Acme")], 0))
        self.assertEqual(modulo_empresas.a_csv(informe).splitlines()[0], ",".join(datos.columnas_tracker()))

    def test_excel_con_punto_y_coma_fechas_dd_mm_aaaa_y_una_columna_extra_se_respetan(self):
        columnas = datos.columnas_tracker() + ["Mi columna"]
        self.escribir_csv([{"fecha": "01/10/2026", "empresa": "Acme", "puesto": "Dev", "estado": "Enviada", "actualizado": "10/10/2026", "Mi columna": "importante"},
                           {"fecha": "05/10/2026", "empresa": "Beta", "estado": "por enviar", "Mi columna": "otra"}], columnas, ";")
        t = self.tabla()
        self.assertEqual([f.estado for f in t.filas], ["enviada", "por-enviar"])
        self.assertEqual(t.filas[0].fecha_referencia(), date(2026, 10, 10))
        self.assertEqual(t.filas[1].fecha_referencia(), date(2026, 10, 5))
        codigo, salida, error = self.seg("estado", "Acme", "entrevista", "--nota", "con la CTO")
        self.assertEqual(codigo, 0, error)
        texto = self.csv.read_bytes().decode("utf-8-sig")
        self.assertEqual(texto.splitlines()[:2], ["sep=;", ";".join(columnas)])   # mismo separador y misma columna extra
        t = self.tabla()
        self.assertEqual([f.get("Mi columna") for f in t.filas], ["importante", "otra"])
        self.assertEqual((t.filas[0].estado, t.filas[0].get("actualizado")), ("entrevista", HOY.isoformat()))
        self.assertIn("con la CTO", t.filas[0].get("notas"))
        self.assertEqual(t.filas[1].get("estado"), "por enviar")   # lo que no se toca, no se toca

    def test_una_fila_mal_formada_se_senala_y_no_se_pierde(self):
        self.escribir_csv([{"fecha": hace(2), "empresa": "Acme", "estado": "enviada"}])
        with self.csv.open("a", encoding="utf-8", newline="") as f:
            f.write("2026-10-01,Mal,formada,con,demasiadas,celdas,y,más,y,más,y,más,y,otra,extra\n")
            f.write(",,,,,,,,enviada,,,sin empresa\n")
        t = self.tabla()
        self.assertEqual([bool(f.problema) for f in t.filas], [False, True, True])
        self.assertEqual(len(t.avisos), 2)
        self.assertTrue(any("Fila 2" in a for a in t.avisos))
        self.assertEqual(self.seg("añadir", "--empresa", "Nueva")[0], 0)
        despues = self.csv.read_bytes().decode("utf-8-sig")
        self.assertIn("demasiadas,celdas", despues)
        self.assertIn("sin empresa", despues)
        codigo, salida, _ = self.seg("--sin-informe", "--sin-color")
        self.assertEqual(codigo, 0)
        self.assertIn("Fila 2", salida)
        self.assertEqual(self.seg("estado", "2", "enviada")[0], 2)   # no se puede tocar una fila mal formada

    def test_sin_columna_empresa_da_error_claro_en_lugar_de_traceback(self):
        self.csv.write_text("nombre,estado\nAcme,enviada\n", encoding="utf-8")
        codigo, _, error = self.seg("--sin-informe")
        self.assertEqual(codigo, 2)
        self.assertIn("empresa", error)
        self.assertNotIn("Traceback", error)

    def test_el_estado_desconocido_se_conserva_y_se_avisa(self):
        self.escribir_csv([{"fecha": hace(1), "empresa": "Acme", "estado": "Por investigar"}])
        informe = seguimiento.analizar(self.tabla(), HOY)
        self.assertEqual(informe.extra["candidaturas"][0]["estado"], "por investigar")
        self.assertTrue(any("Por investigar" in a for a in informe.avisos))
        self.assertEqual(informe.extra["esta_semana"], [])


class TestComandos(Base):
    def test_anadir_estado_y_mensaje_con_fechas_inyectadas(self):
        codigo, salida, error = self.seg("añadir", "--empresa", "Acme Software", "--puesto", "Desarrolladora Java", "--canal", "LinkedIn", "--contacto", "Marta Ruiz",
                                         "--enlace", "https://acme.example/oferta")
        self.assertEqual(codigo, 0, error)
        self.assertIn("Apuntada la candidatura 1: Acme Software", salida)
        f = self.tabla().filas[0]
        self.assertEqual((f.get("fecha"), f.get("actualizado"), f.estado, f.get("canal")), (HOY.isoformat(), HOY.isoformat(), "por-enviar", "LinkedIn"))
        codigo, salida, error = self.seg("estado", "acme", "enviada", hoy=HOY + timedelta(days=1))
        self.assertEqual(codigo, 0, error)
        self.assertIn("Por enviar → Enviada (2026-10-27)", salida)
        f = self.tabla().filas[0]
        self.assertEqual((f.estado, f.get("fecha"), f.get("actualizado")), ("enviada", "2026-10-26", "2026-10-27"))
        # por número, y con un estado que no existe
        self.assertEqual(self.seg("estado", "1", "respuesta")[0], 0)
        codigo, _, error = self.seg("estado", "1", "inventado")
        self.assertEqual(codigo, 2)
        self.assertIn("no es un estado", error)
        self.assertEqual(self.seg("estado", "7", "enviada")[0], 2)
        self.assertEqual(self.seg("estado", "Zeta", "enviada")[0], 2)

    def test_no_duplica_la_misma_candidatura_y_varias_del_mismo_nombre_piden_numero(self):
        self.assertEqual(self.seg("añadir", "--empresa", "Acme", "--puesto", "Dev")[0], 0)
        codigo, _, error = self.seg("añadir", "--empresa", "ACME S.L.", "--puesto", "dev")
        self.assertEqual(codigo, 2)
        self.assertIn("Ya tienes esa candidatura", error)
        self.assertEqual(self.seg("añadir", "--empresa", "Acme", "--puesto", "QA")[0], 0)
        codigo, _, error = self.seg("estado", "acme", "enviada")
        self.assertEqual(codigo, 2)
        self.assertIn("varias candidaturas", error)
        self.assertEqual(self.seg("añadir")[0], 2)

    def test_g9_anadir_con_oferta_separa_puesto_y_empresa_del_titulo(self):
        for titulo, puesto, empresa in (("Desarrolladora Java junior — Acme Software (Valencia)", "Desarrolladora Java junior", "Acme Software"),
                                        ("Backend Developer · Globex", "Backend Developer", "Globex"),
                                        ("Programador junior - Initech (Madrid, híbrido)", "Programador junior", "Initech")):
            with self.subTest(titulo):
                oferta = self.tmp / "oferta.txt"
                oferta.write_text(f"{titulo}\n\nRequisitos: Java.\n", encoding="utf-8")
                codigo, _, error = self.seg("añadir", "--oferta", str(oferta))
                self.assertEqual(codigo, 0, error)
                fila = self.tabla().filas[-1]
                self.assertEqual((fila.empresa, fila.get("puesto")), (empresa, puesto))
                (self.carpeta / "ofertas" / next(p.name for p in (self.carpeta / "ofertas").glob("*.txt"))).unlink()

    def test_g9_la_carpeta_vale_antes_o_despues_de_la_accion(self):
        codigo, _, error = ejecutar("seguimiento", "--carpeta", str(self.carpeta), "añadir", "--empresa", "Zeta", "--puesto", "Dev")
        self.assertEqual(codigo, 0, error)
        self.assertEqual(self.tabla().filas[-1].empresa, "Zeta")

    def test_g9_en_ingles_un_dia_es_yesterday(self):
        for numero in (15, 16):
            with self.subTest(numero):
                texto = mensajes.preparar(numero, mensajes.valores_de({}, {"empresa": "Acme"}, 1))["texto"]
                self.assertIn("yesterday", texto)
                self.assertNotIn("days", texto)
                self.assertNotIn("1 days", texto)

    def test_g9_ayer_no_es_hace_unos_dias_y_el_rechazo_no_supone_una_prueba(self):
        ayer = mensajes.preparar(11, mensajes.valores_de({}, {"empresa": "Acme"}, 1))["texto"]
        self.assertIn("Ayer", ayer)
        self.assertNotIn("días", ayer)
        rechazo = mensajes.preparar(7, mensajes.valores_de({"usuario": "Ana"}, {"contacto": "Marta"}, None))["texto"]
        self.assertNotIn("(la prueba, ", rechazo)
        self.assertIn("si la hubo", rechazo)

    def test_anadir_con_oferta_saca_el_puesto_y_el_enlace_y_la_copia_a_ofertas(self):
        oferta = self.tmp / "oferta-acme.txt"
        oferta.write_text("Desarrolladora Java junior\nEmpresa: Acme Software\nEnlace: https://acme.example/o1\n\nRequisitos: Java y Spring Boot.\n", encoding="utf-8")
        codigo, salida, error = self.seg("añadir", "--oferta", str(oferta), "--canal", "LinkedIn")
        self.assertEqual(codigo, 0, error)
        f = self.tabla().filas[0]
        self.assertEqual((f.empresa, f.get("puesto"), f.get("enlace")), ("Acme Software", "Desarrolladora Java junior", "https://acme.example/o1"))
        copiada = list((self.carpeta / "ofertas").glob("*.txt"))
        self.assertEqual(len(copiada), 1)
        self.assertEqual(copiada[0].read_text(encoding="utf-8").strip(), oferta.read_text(encoding="utf-8").strip())
        # si la oferta ya está en ofertas/, no se copia otra vez
        self.assertEqual(self.seg("añadir", "--oferta", str(copiada[0]), "--empresa", "Otra", "--puesto", "Otro puesto")[0], 0)
        self.assertEqual(len(list((self.carpeta / "ofertas").glob("*.txt"))), 1)
        # sin empresa en la oferta, se pide
        sin = self.tmp / "sin-empresa.txt"
        sin.write_text("Programador web\n\nRequisitos: HTML.\n", encoding="utf-8")
        codigo, _, error = self.seg("añadir", "--oferta", str(sin))
        self.assertEqual(codigo, 2)
        self.assertIn("falta la empresa", error)

    def test_sin_candidatura_los_comandos_dicen_como_crearla(self):
        for argv in (["seguimiento", "--carpeta", str(self.tmp / "nada")], ["seguimiento", "añadir", "--carpeta", str(self.tmp / "nada"), "--empresa", "X"]):
            codigo, _, error = ejecutar(*argv)
            self.assertEqual(codigo, 2, argv)
            self.assertIn("filtro inicio", error)

    def test_ayudas_con_ejemplos(self):
        for argv, trozos in ((["seguimiento", "--help"], ("ejemplos:", "añadir", "estado", "mensaje", "candidaturas.csv", "Excel")),
                             (["seguimiento", "añadir", "--help"], ("--empresa", "--oferta", "--canal", "--contacto", "--enlace", "ejemplos:")),
                             (["seguimiento", "estado", "--help"], ("--nota", "ejemplos:", "entrevista")),
                             (["seguimiento", "mensaje", "--help"], ("--numero", "ejemplos:", "corchetes")),
                             (["importar", "--help"], ("--junior", "--max", "ejemplos:", "offerscan"))):
            salida = io.StringIO()
            with redirect_stdout(salida), self.assertRaises(SystemExit) as cm:
                cli.main(argv)
            self.assertEqual(cm.exception.code, 0, argv)
            for trozo in trozos:
                self.assertIn(trozo, salida.getvalue(), (argv, trozo))


    def test_todos_los_subcomandos_aceptan_sin_color(self):
        self.assertEqual(self.seg("añadir", "--empresa", "Acme", "--sin-color")[0], 0)
        self.assertEqual(self.seg("estado", "1", "enviada", "--sin-color")[0], 0)
        self.assertEqual(self.seg("mensaje", "1", "--sin-color")[0], 0)
        self.assertEqual(self.seg("--sin-color", "--sin-informe")[0], 0)


class TestEstaSemana(Base):
    def casos(self):
        return [
            {"fecha": hace(30), "empresa": "Enviada8", "estado": "enviada", "actualizado": hace(8), "contacto": "Marta"},
            {"fecha": hace(30), "empresa": "Enviada6", "estado": "enviada", "actualizado": hace(6)},
            {"fecha": hace(5), "empresa": "Entrevista1", "estado": "entrevista", "actualizado": hace(1)},
            {"fecha": hace(5), "empresa": "Entrevista2", "estado": "entrevista", "actualizado": hace(2)},
            {"fecha": hace(9), "empresa": "Prueba5", "estado": "prueba", "actualizado": hace(5)},
            {"fecha": hace(9), "empresa": "Prueba4", "estado": "prueba", "actualizado": hace(4)},
            {"fecha": hace(9), "empresa": "Rechazo3", "estado": "rechazada", "actualizado": hace(3)},
            {"fecha": hace(9), "empresa": "Rechazo4", "estado": "rechazada", "actualizado": hace(4)},
            {"fecha": hace(9), "empresa": "Oferta", "estado": "oferta", "actualizado": hace(0)},
            {"fecha": hace(3), "empresa": "Pendiente3", "estado": "por-enviar"},
            {"fecha": hace(2), "empresa": "Pendiente2", "estado": "por-enviar"},
            {"fecha": hace(40), "empresa": "Descartada", "estado": "descartada", "actualizado": hace(40)},
            {"fecha": hace(40), "empresa": "Respuesta", "estado": "respuesta", "actualizado": hace(40)},
        ]

    def test_las_seis_reglas(self):
        self.escribir_csv(self.casos())
        acciones = seguimiento.esta_semana(self.tabla(), HOY)
        por_empresa = {a["empresa"]: a for a in acciones}
        self.assertEqual(set(por_empresa), {"Enviada8", "Entrevista1", "Prueba5", "Rechazo3", "Oferta", "Pendiente3", "Pendiente2"})
        self.assertEqual({e: a["accion"] for e, a in por_empresa.items()}, {
            "Enviada8": "Haz un seguimiento", "Entrevista1": "Agradece la entrevista", "Prueba5": "Pregunta por la prueba", "Rechazo3": "Pide feedback",
            "Oferta": "Decide o pide plazo", "Pendiente3": "Envíala o descártala", "Pendiente2": "Envíala o descártala"})
        self.assertEqual({e: a["mensajes"] for e, a in por_empresa.items()}, {
            "Enviada8": [11], "Entrevista1": [6], "Prueba5": [5], "Rechazo3": [7], "Oferta": [9, 10], "Pendiente3": [12], "Pendiente2": [12]})
        self.assertEqual(por_empresa["Enviada8"]["dias"], 8)
        self.assertIn("8 días", por_empresa["Enviada8"]["explicacion"])

    def test_los_plazos_estan_en_los_datos(self):
        plazos = {r["id"]: {k: v for k, v in r.items() if k.startswith("dias_")} for r in datos.seguimiento()["reglas"]}
        self.assertEqual(plazos, {"seguimiento": {"dias_minimo": 7}, "agradecer": {"dias_maximo": 1}, "prueba": {"dias_minimo": 5}, "feedback": {"dias_maximo": 3},
                                  "oferta": {}, "enviar": {},
                                  "seguimiento-final": {"dias_desde_hecho": 7}, "cerrar": {"dias_desde_hecho": 7}})

    def test_el_limite_exacto_de_cada_plazo(self):
        for estado, dias, toca in (("enviada", 7, True), ("enviada", 6, False), ("entrevista", 1, True), ("entrevista", 2, False), ("prueba", 5, True),
                                   ("prueba", 4, False), ("rechazada", 3, True), ("rechazada", 4, False), ("por-enviar", 3, True), ("por-enviar", 0, True)):
            self.escribir_csv([{"fecha": hace(dias), "empresa": "X", "estado": estado, "actualizado": hace(dias)}])
            self.assertEqual(bool(seguimiento.esta_semana(self.tabla(), HOY)), toca, (estado, dias))

    def test_sin_actualizado_se_usa_la_fecha_de_alta(self):
        self.escribir_csv([{"fecha": hace(10), "empresa": "X", "estado": "enviada"}])
        self.assertEqual(seguimiento.esta_semana(self.tabla(), HOY)[0]["dias"], 10)
        self.escribir_csv([{"empresa": "Sin fechas", "estado": "enviada"}])
        self.assertEqual(seguimiento.esta_semana(self.tabla(), HOY), [])   # sin fecha no se puede saber

    def test_orden_primero_lo_vencido_y_lo_que_mas_lleva(self):
        self.escribir_csv(self.casos())
        acciones = seguimiento.esta_semana(self.tabla(), HOY)
        vencidas = [a["empresa"] for a in acciones if a["vencida"]]
        self.assertEqual(vencidas[0], "Enviada8")
        self.assertEqual([a["vencida"] for a in acciones], sorted((a["vencida"] for a in acciones), reverse=True))

    def test_el_informe_la_terminal_el_html_y_el_markdown_traen_esta_semana(self):
        self.escribir_csv(self.casos())
        codigo, salida, error = self.seg("--sin-informe", "--sin-color")
        self.assertEqual(codigo, 0, error)
        for trozo in ("Esta semana", "Haz un seguimiento · Enviada8", "Agradece la entrevista · Entrevista1", "Decide o pide plazo · Oferta", "Mensaje", "Tus candidaturas (13)"):
            self.assertIn(trozo, salida)
        informe = seguimiento.analizar(self.tabla(), HOY)
        self.assertEqual((informe.modulo, informe.nota), ("seguimiento", -1))
        self.assertEqual(informe.extra["mensajes_por_enviar"], 7)
        self.assertIn("7 mensajes que enviar", informe.resumen)
        pagina = informe_html.renderizar(informe)
        self.assertIn("Haz un seguimiento", pagina)
        self.assertIn("7 mensajes que enviar", pagina)
        self.assertIn("## Esta semana", informe_md.renderizar(informe))

    def test_oferta_en_estado_oferta_trae_la_radiografia_si_esta_en_ofertas(self):
        (self.carpeta / "ofertas" / "oferta-acme.txt").write_text(
            "Desarrolladora Java junior\nEnlace: https://acme.example/o1\nRequisitos: Java. Pedimos 3 años de experiencia. Salario competitivo. Proyecto en cliente final.\n", encoding="utf-8")
        self.escribir_csv([{"fecha": hace(9), "empresa": "Acme", "estado": "oferta", "actualizado": hace(1), "enlace": "https://acme.example/o1"}])
        codigo, salida, error = self.seg("--sin-informe", "--sin-color")
        self.assertEqual(codigo, 0, error)
        self.assertIn("Decide o pide plazo · Acme", salida)
        self.assertIn("Pregunta:", salida)
        d = json.loads(self.seg("--sin-informe", "--json", "-")[1])
        accion = d["extra"]["esta_semana"][0]
        self.assertEqual(accion["oferta"], "oferta-acme.txt")
        self.assertTrue(accion["radiografia"])


class TestEmbudo(Base):
    def filas(self, n, canales):
        return [{"fecha": hace(30), "empresa": f"E{i}", "estado": "respuesta" if i % 2 == 0 else "enviada", "actualizado": hace(30), "canal": canales[i % len(canales)],
                 "proyecto_destacado": "PistaLibre" if i % 3 == 0 else ""} for i in range(n)]

    def test_con_menos_de_diez_enviadas_solo_hay_recuentos_y_la_frase(self):
        self.escribir_csv(self.filas(9, ["LinkedIn", "correo"]))
        emb = reglas.embudo(self.tabla())
        self.assertIsNone(emb["tasas"])
        self.assertEqual(emb["enviadas"], 9)
        self.assertEqual(emb["frase"], "Con 10 candidaturas ya podrás ver qué canal te responde más.")
        _, salida, _ = self.seg("--sin-informe", "--sin-color")
        self.assertIn("Con 10 candidaturas ya podrás ver qué canal te responde más.", salida)
        self.assertNotIn("Han respondido", salida)

    def test_las_pendientes_y_descartadas_no_cuentan_como_enviadas(self):
        self.escribir_csv(self.filas(9, ["LinkedIn"]) + [{"fecha": hace(3), "empresa": "P", "estado": "por-enviar"}, {"fecha": hace(3), "empresa": "D", "estado": "descartada"}])
        self.assertIsNone(reglas.embudo(self.tabla())["tasas"])
        self.assertEqual(reglas.embudo(self.tabla())["recuento"]["por-enviar"], 1)

    def test_con_diez_o_mas_tasa_global_por_canal_y_por_proyecto(self):
        self.escribir_csv(self.filas(12, ["LinkedIn", "correo"]))
        emb = reglas.embudo(self.tabla())
        tasas = emb["tasas"]
        self.assertEqual((emb["enviadas"], emb["respuestas"], tasas["global"]), (12, 6, 50))
        canales = {c["nombre"]: (c["enviadas"], c["respuestas"], c["tasa"]) for c in tasas["por_canal"]}
        self.assertEqual(canales, {"LinkedIn": (6, 6, 100), "correo": (6, 0, 0)})
        self.assertEqual(tasas["por_canal"][0]["nombre"], "LinkedIn")
        proyectos = {c["nombre"]: c["enviadas"] for c in tasas["por_proyecto"]}
        self.assertEqual(proyectos, {"PistaLibre": 4, "sin indicar": 8})
        _, salida, _ = self.seg("--sin-informe", "--sin-color")
        self.assertIn("Han respondido 6 de 12", salida)
        self.assertIn("Proyecto destacado", salida)

    def test_sin_proyecto_destacado_no_hay_tabla_por_proyecto(self):
        filas = self.filas(10, ["LinkedIn", "correo"])
        for f in filas:
            f["proyecto_destacado"] = ""
        self.escribir_csv(filas)
        self.assertEqual(reglas.embudo(self.tabla())["tasas"]["por_proyecto"], [])


class TestMensajes(Base):
    def test_mensajes_json_tiene_los_diez_de_siempre_y_el_de_seguimiento(self):
        todos = datos.mensajes()["mensajes"]
        self.assertEqual([m["numero"] for m in todos], list(range(1, 20)))
        self.assertEqual(todos[10]["clave"], "seguimiento")
        self.assertEqual(todos[0]["titulo"], "Responder a una consultora que te escribe")
        self.assertEqual(len({m["clave"] for m in todos}), 19)
        self.assertEqual(todos[11]["clave"], "oferta")
        for m in todos:
            self.assertTrue(m["texto"].strip())

    def test_mensajes_md_se_genera_desde_el_json_y_coincide(self):
        generado = mensajes.generar_md()
        actual = (RAIZ / "plantillas" / "mensajes.md").read_text(encoding="utf-8")
        self.assertEqual(actual.replace("\r\n", "\n"), generado)
        for m in datos.mensajes()["mensajes"]:
            self.assertIn(f"## {m['numero']}. {m['titulo']}", generado)
            for palabra in m["texto"].split()[:6]:
                self.assertIn(palabra, generado.replace("\n> ", " "))
        # sin referencias al libro ni a sus capítulos (las palabras se montan a trozos para que esta línea no las contenga)
        prohibidas = ["cap" + "ítulo", "li" + "bro", "e" + "book", "junior " + "aumentado", "pa" + "ck"]
        for palabra in prohibidas:
            self.assertNotIn(palabra, generado.lower())

    def test_construir_genera_el_md_desde_el_json(self):
        fuente = (RAIZ / "scripts" / "construir.py").read_text(encoding="utf-8")
        self.assertIn("generar_md", fuente)
        self.assertIn("mensajes.md", fuente)

    def test_se_rellena_con_lo_que_se_sabe_y_lo_demas_queda_entre_corchetes(self):
        valores = mensajes.valores_de({"usuario": "Lucía Ramos", "ciudad": "Valencia", "formacion": "fp", "stack": "Java y Spring Boot", "proyecto": "PistaLibre",
                                       "enlace": "https://pistalibre.example"},
                                      {"empresa": "Acme", "puesto": "Dev", "contacto": "Marta", "proyecto_destacado": ""}, 9)
        m = mensajes.preparar(11, valores)
        self.assertIn("Hola, Marta.", m["texto"])
        self.assertIn("Hace 9 días", m["texto"])
        self.assertIn("para Dev en Acme", m["texto"])
        self.assertIn("en PistaLibre he trabajado con Java y Spring Boot", m["texto"])
        self.assertIn("https://pistalibre.example", m["texto"])
        self.assertEqual(m["pendientes"], [])
        m3 = mensajes.preparar(3, valores)
        self.assertIn("Estudié el ciclo de FP", m3["texto"])
        self.assertEqual(m3["pendientes"], ["[producto o proyecto]"])
        m2 = mensajes.preparar(2, valores)
        self.assertIn("ofertas parecidas de Valencia", m2["texto"])
        self.assertEqual(m2["pendientes"], ["[mínimo]", "[objetivo]"])
        self.assertIn("[mínimo] y [objetivo]", m2["texto"])
        sin_nada = mensajes.preparar(11, mensajes.valores_de({}, {"empresa": "Acme"}, None))
        self.assertIn("[nombre]", sin_nada["texto"])
        self.assertIn("unos días", sin_nada["texto"])
        self.assertIn("Acme", sin_nada["texto"])
        self.assertEqual(sin_nada["pendientes"], ["[nombre]", "[puesto]", "[proyecto]", "[stack]", "[enlace]"])

    def test_el_proyecto_destacado_de_la_candidatura_manda(self):
        valores = mensajes.valores_de({"proyecto": "PistaLibre"}, {"empresa": "Acme", "proyecto_destacado": "Turnos"}, 8)
        self.assertEqual(valores["proyecto"], "Turnos")

    def test_mensaje_que_toca_por_estado_en_la_linea_de_comandos(self):
        self.escribir_csv([
            {"fecha": hace(9), "empresa": "Enviada", "estado": "enviada", "actualizado": hace(8), "contacto": "Marta", "puesto": "Dev"},
            {"fecha": hace(9), "empresa": "Entrevista", "estado": "entrevista", "actualizado": hace(1)},
            {"fecha": hace(9), "empresa": "Oferta", "estado": "oferta", "actualizado": hace(1)},
            {"fecha": hace(9), "empresa": "Frio", "estado": "por-enviar", "canal": "portal de empleo"},
            {"fecha": hace(9), "empresa": "Espontanea", "estado": "por-enviar", "canal": "espontánea"},
        ])
        _, salida, _ = self.seg("mensaje", "Enviada", "--sin-color")
        self.assertIn("Mensaje 11: Seguimiento de una candidatura enviada", salida)
        self.assertIn("Hola, Marta. Hace 8 días", salida)
        self.assertIn("Completa lo que está entre corchetes", salida)
        _, salida, _ = self.seg("mensaje", "2", "--sin-color")
        self.assertIn("Mensaje 6: Agradecer después de una entrevista", salida)
        _, salida, _ = self.seg("mensaje", "Oferta", "--sin-color")
        self.assertIn("Mensaje 9", salida)
        self.assertIn("Mensaje 10", salida)
        self.assertIn("Mensaje 12", self.seg("mensaje", "Frio", "--sin-color")[1])    # a una oferta: la nota que acompaña la candidatura
        self.assertIn("Mensaje 3", self.seg("mensaje", "Espontanea", "--sin-color")[1])
        _, salida, _ = self.seg("mensaje", "Frio", "--numero", "4", "--sin-color")
        self.assertIn("Mensaje 4", salida)
        self.assertEqual(self.seg("mensaje", "Frio", "--numero", "99")[0], 2)

    def test_resalta_los_corchetes_con_color(self):
        self.escribir_csv([{"fecha": hace(9), "empresa": "Enviada", "estado": "enviada", "actualizado": hace(8)}])
        with mock.patch("filtro_junior.informes.terminal.color_activo", return_value=True):
            _, salida, _ = self.seg("mensaje", "1")
        self.assertIn("\033[33m[nombre]\033[0m", salida)

    def test_usa_el_mejor_repo_del_historial_y_su_demo(self):
        historial = self.carpeta / "historial"
        for nombre, nota, demo in (("flojo", 40, ""), ("pistalibre", 90, "https://pistalibre.example")):
            (historial / f"2026-10-20-1000-repo-{nombre}.json").write_text(json.dumps({
                "herramienta": "filtro-junior", "esquema": 2, "modulo": "repo", "objetivo": nombre, "nota": nota, "extra": {"repo": nombre},
                "hallazgos": [{"id": "repo.demo", "estado": "ok" if demo else "falla", "evidencia": [demo] if demo else []}]}), encoding="utf-8")
        self.escribir_csv([{"fecha": hace(9), "empresa": "Acme", "estado": "enviada", "actualizado": hace(8), "contacto": "Marta", "puesto": "Dev"}])
        _, salida, _ = self.seg("mensaje", "Acme", "--sin-color")
        self.assertIn("en pistalibre he trabajado con Java y Spring Boot", salida)
        self.assertIn("https://pistalibre.example", salida)
        self.assertNotIn("[proyecto]", salida)


class TestEmpresasASeguimiento(Base):
    def setUp(self):
        super().setUp()
        mock.patch.object(red, "github", side_effect=github_falso).start()
        mock.patch.object(radar.time, "sleep").start()
        mock.patch("filtro_junior.red.token_github", return_value="t").start()
        self.addCleanup(mock.patch.stopall)

    def buscar(self, *extra):
        return ejecutar("empresas", "--ciudad", "valencia", "--lenguaje", "java", "--a-seguimiento", "--carpeta", str(self.carpeta), "--sin-informe",
                        "--csv", str(self.tmp / "e.csv"), *extra)

    def test_anade_cada_empresa_como_por_enviar_espontanea_y_sin_duplicar(self):
        codigo, _, error = self.buscar()
        self.assertEqual(codigo, 0, error)
        t = self.tabla()
        nombres = [f.empresa for f in t.filas]
        self.assertIn("Acme Labs", nombres)
        self.assertEqual(len(nombres), len(set(nombres)))
        for f in t.filas:
            self.assertEqual((f.estado, f.get("tipo"), f.get("canal")), ("por-enviar", "Empresa", "espontánea"))
            self.assertEqual(f.get("fecha"), f.get("actualizado"))
        self.assertNotIn("Universitat Politècnica de València", nombres)   # un centro educativo no es una empresa
        antes = len(t.filas)
        codigo, _, error = self.buscar()
        self.assertEqual(codigo, 0, error)
        self.assertIn("que ya tenías", error)
        self.assertEqual(len(self.tabla().filas), antes)

    def test_no_duplica_con_el_nombre_normalizado_aunque_ya_estuviera(self):
        self.escribir_csv([{"fecha": hace(5), "empresa": "ACME LABS, S.L.", "estado": "enviada", "actualizado": hace(5)}])
        self.assertEqual(self.buscar()[0], 0)
        nombres = [f.empresa for f in self.tabla().filas]
        self.assertEqual(sum(1 for n in nombres if "acme" in n.lower()), 1)
        self.assertEqual(self.tabla().filas[0].estado, "enviada")

    def test_sin_candidatura_falla_antes_de_buscar(self):
        with mock.patch.object(red, "github", side_effect=AssertionError("no debe buscar")):
            codigo, _, error = ejecutar("empresas", "--ciudad", "valencia", "--a-seguimiento", "--carpeta", str(self.tmp / "no"))
        self.assertEqual(codigo, 2)
        self.assertIn("filtro inicio", error)

    def test_con_json_por_stdout_tambien_anade(self):
        codigo, salida, _ = self.buscar("--json", "-")
        self.assertEqual(codigo, 0)
        self.assertEqual(json.loads(salida)["modulo"], "empresas")
        self.assertGreater(len(self.tabla().filas), 0)


class TestImportarOfferscan(Base):
    def importar(self, ruta, *extra):
        return ejecutar("importar", "offerscan", str(ruta), "--carpeta", str(self.carpeta), *extra)

    def test_base_de_datos_crea_los_txt_y_las_filas_solo_de_top_y_review(self):
        base = base_offerscan(self.tmp / "offerscan.sqlite")
        codigo, salida, error = self.importar(base)
        self.assertEqual(codigo, 0, error)
        self.assertIn("2 ofertas nuevas", salida)
        txt = sorted(p.name for p in (self.carpeta / "ofertas").glob("*.txt"))
        self.assertEqual(txt, ["acme-software-desarrolladora-java-junior.txt", "beta-labs-backend-python.txt"])
        texto = (self.carpeta / "ofertas" / txt[0]).read_text(encoding="utf-8")
        self.assertEqual(texto.splitlines()[0], "Desarrolladora Java junior")
        for linea in ("Empresa: Acme Software", "Ubicación: Valencia", "Modalidad: hybrid", "Salario: 24.000 - 28.000 €", "Enlace: https://empleo.example/o1"):
            self.assertIn(linea, texto)
        self.assertIn("Requisitos: Java, Spring Boot y PostgreSQL", texto)
        filas = self.tabla().filas
        self.assertEqual([(f.empresa, f.get("puesto"), f.estado, f.get("enlace"), f.get("canal")) for f in filas], [
            ("Acme Software", "Desarrolladora Java junior", "por-enviar", "https://empleo.example/o1", "offerscan"),
            ("Beta Labs", "Backend Python", "por-enviar", "https://empleo.example/o2", "offerscan")])
        self.assertEqual(filas[0].get("fecha"), HOY.isoformat())
        # la oferta importada se lee con el módulo oferta como cualquier otra
        from filtro_junior.modulos import oferta as modulo_oferta
        informe = modulo_oferta.analizar(texto)
        self.assertIn("Java", [r["tecnologia"] for r in informe.extra["requisitos"]])
        self.assertIn("banda-salarial", [s["id"] for s in informe.extra["senales"]])

    def test_repetir_no_duplica_nada(self):
        base = base_offerscan(self.tmp / "offerscan.sqlite")
        self.importar(base)
        antes = (sorted(p.name for p in (self.carpeta / "ofertas").glob("*.txt")), self.csv.read_bytes())
        codigo, salida, _ = self.importar(base)
        self.assertEqual(codigo, 0)
        self.assertIn("2 ya estaban", salida)
        self.assertEqual((sorted(p.name for p in (self.carpeta / "ofertas").glob("*.txt")), self.csv.read_bytes()), antes)

    def test_si_borras_la_oferta_pero_la_fila_sigue_solo_se_repone_el_txt(self):
        base = base_offerscan(self.tmp / "offerscan.sqlite")
        self.importar(base)
        for p in (self.carpeta / "ofertas").glob("*.txt"):
            p.unlink()
        self.importar(base)
        self.assertEqual(len(list((self.carpeta / "ofertas").glob("*.txt"))), 2)
        self.assertEqual(len(self.tabla().filas), 2)

    def test_la_base_de_datos_se_abre_en_solo_lectura_y_no_cambia(self):
        base = base_offerscan(self.tmp / "offerscan.sqlite")
        antes = base.read_bytes()
        original = sqlite3.connect
        llamadas = []

        def espia(*a, **k):
            llamadas.append((a, k))
            return original(*a, **k)

        with mock.patch.object(sqlite3, "connect", espia):
            self.assertEqual(self.importar(base)[0], 0)
        self.assertTrue(llamadas)
        for a, k in llamadas:
            self.assertTrue(k.get("uri"))
            self.assertTrue(a[0].startswith("file:") and a[0].endswith("?mode=ro"), a[0])
        self.assertEqual(base.read_bytes(), antes)
        self.assertEqual([p.name for p in self.tmp.iterdir() if p.name.startswith("offerscan")], ["offerscan.sqlite"])   # ni -journal ni -wal

    def test_varios_perfiles_piden_elegir_y_junior_los_lista(self):
        base = base_offerscan(self.tmp / "offerscan.sqlite", perfiles=("lucia", "pablo"))
        codigo, _, error = self.importar(base)
        self.assertEqual(codigo, 2)
        self.assertIn("lucia, pablo", error)
        self.assertIn("--junior", error)
        self.assertEqual(self.importar(base, "--junior", "PABLO")[0], 0)
        self.assertEqual(len(self.tabla().filas), 2)
        codigo, _, error = self.importar(base, "--junior", "nadie")
        self.assertEqual(codigo, 2)
        self.assertIn("lucia, pablo", error)
        self.assertEqual(importar_offerscan.perfiles(base), ["lucia", "pablo"])

    def test_max_limita_por_orden_de_encaje(self):
        base = base_offerscan(self.tmp / "offerscan.sqlite")
        self.assertEqual(self.importar(base, "--max", "1")[0], 0)
        self.assertEqual([f.empresa for f in self.tabla().filas], ["Acme Software"])   # la de mayor final_score
        self.assertEqual(len(list((self.carpeta / "ofertas").glob("*.txt"))), 1)

    def test_solo_las_evaluadas_cuentan(self):
        base = base_offerscan(self.tmp / "offerscan.sqlite", ofertas=[
            {"id": "d1", "title": "Duplicada", "company": "Dup", "url": "https://x.example/d1", "description_md": "x", "final_score": 90, "bucket": "top", "status": "duplicate"},
            {"id": "p1", "title": "Prefiltrada", "company": "Pre", "url": "https://x.example/p1", "description_md": "x", "final_score": 90, "bucket": "top", "status": "prefiltered"},
            {"id": "e1", "title": "Buena", "company": "Ok", "url": "https://x.example/e1", "description_md": "Requisitos: Java.", "final_score": 50, "bucket": "review"}])
        self.assertEqual(self.importar(base)[0], 0)
        self.assertEqual([f.empresa for f in self.tabla().filas], ["Ok"])

    def test_el_informe_jsonl_y_csv_crean_solo_filas_y_avisan(self):
        for formato in ("jsonl", "csv"):
            shutil.rmtree(self.carpeta / "ofertas")
            (self.carpeta / "ofertas").mkdir()
            if self.csv.exists():
                self.csv.unlink()
            informe = informe_offerscan(self.tmp / f"informe.{formato}", formato)
            codigo, salida, error = self.importar(informe)
            self.assertEqual(codigo, 0, error)
            self.assertIn("no trae la descripción", salida)
            self.assertIn("0 ofertas nuevas", salida)
            self.assertEqual(list((self.carpeta / "ofertas").glob("*.txt")), [])
            self.assertEqual([(f.empresa, f.get("enlace")) for f in self.tabla().filas],
                             [("Acme Software", "https://empleo.example/o1"), ("Beta Labs", "https://empleo.example/o2")], formato)
            salida2 = self.importar(informe)[1]
            self.assertIn("2 ya estaban", salida2)
            self.assertEqual(len(self.tabla().filas), 2)

    def test_esquema_desconocido_da_error_claro_con_codigo_2(self):
        raro = self.tmp / "raro.sqlite"
        con = sqlite3.connect(str(raro))
        con.execute("CREATE TABLE ofertas (id INTEGER)")
        con.commit()
        con.close()
        no_base = self.tmp / "no-es.sqlite"
        no_base.write_text("esto no es una base de datos", encoding="utf-8")
        mala = self.tmp / "mala.jsonl"
        mala.write_text('{"otra": 1}\n', encoding="utf-8")
        sin_json = self.tmp / "sin.jsonl"
        sin_json.write_text("no es json\n", encoding="utf-8")
        for ruta in (raro, no_base, mala, sin_json, self.tmp / "no-existe.sqlite", self.tmp):
            codigo, _, error = self.importar(ruta)
            self.assertEqual(codigo, 2, ruta)
            self.assertNotIn("Traceback", error)
            self.assertIn("filtro importar", error)
            self.assertTrue("offerscan" in error, ruta)
        self.assertFalse(self.csv.exists())

    def test_acepta_la_carpeta_de_offerscan(self):
        raiz = self.tmp / "offerscan"
        (raiz / "data").mkdir(parents=True)
        base_offerscan(raiz / "data" / "offerscan.sqlite")
        self.assertEqual(self.importar(raiz)[0], 0)
        self.assertEqual(len(self.tabla().filas), 2)

    def test_las_importadas_aparecen_en_el_seguimiento_y_en_la_demanda_si_son_cinco(self):
        ofertas = [{"id": f"o{i}", "title": f"Dev {i}", "company": f"Empresa {i}", "location": "Valencia", "url": f"https://x.example/{i}",
                    "description_md": "Requisitos: Java, Spring Boot y Docker.", "final_score": 80 - i, "bucket": "top"} for i in range(6)]
        self.assertEqual(self.importar(base_offerscan(self.tmp / "o.sqlite", ofertas))[0], 0)
        self.assertEqual(len(self.tabla().filas), 6)
        codigo, salida, error = ejecutar("demanda", "--carpeta", str(self.carpeta), "--sin-informe", "--json", "-")
        self.assertEqual(codigo, 0, error)
        d = json.loads(salida)
        self.assertEqual(d["extra"]["tecnologias"][0]["piden"], 6)
        self.assertEqual(d["extra"]["mercado"]["ciudades"], [{"ciudad": "Valencia", "ofertas": 6}])

    def test_sin_candidatura_pide_crearla(self):
        codigo, _, error = ejecutar("importar", "offerscan", str(base_offerscan(self.tmp / "o.sqlite")), "--carpeta", str(self.tmp / "no"))
        self.assertEqual(codigo, 2)
        self.assertIn("filtro inicio", error)


if __name__ == "__main__":
    unittest.main()


class TestSepParaExcel(Base):
    def test_h_d2_la_linea_sep_se_escribe_se_lee_y_no_se_acumula(self):
        self.assertEqual(self.seg("añadir", "--empresa", "Acme, S.L.", "--puesto", "Backend (Java; Spring)")[0], 0)
        self.assertEqual(self.seg("estado", "1", "enviada")[0], 0)
        texto = self.csv.read_bytes().decode("utf-8-sig")
        self.assertEqual(1, texto.count("sep="))
        t = self.tabla()
        self.assertEqual(("Acme, S.L.", "Backend (Java; Spring)"), (t.filas[0].empresa, t.filas[0].get("puesto")))

    def test_h_d2_un_csv_sin_la_linea_sep_se_sigue_leyendo_y_se_guarda_con_ella(self):
        self.escribir_csv([{"fecha": hace(2), "empresa": "Acme", "estado": "enviada"}])
        self.csv.write_bytes(b"\xef\xbb\xbf" + self.csv.read_bytes().decode("utf-8-sig").replace("sep=,\r\n", "").encode("utf-8"))
        self.assertEqual(self.seg("añadir", "--empresa", "Beta")[0], 0)
        self.assertTrue(self.csv.read_bytes().decode("utf-8-sig").startswith("sep=,\r\n"))
        self.assertEqual(["Acme", "Beta"], [f.empresa for f in self.tabla().filas])
