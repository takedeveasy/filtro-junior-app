"""Entrevista: preguntas que salen de leer el código (endpoints, errores tragados, SQL, tests, librerías) y tandas distintas con otra semilla."""
import random
import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_entrevista import Base, w

from filtro_junior.modulos import entrevista as modulo_entrevista
from filtro_junior.modulos.entrevista import codigo
from filtro_junior.modulos.repo.repo import cargar
from filtro_junior.nucleo import datos

CONTROLADOR = """package es.turnos.controller;

@RestController
@RequestMapping("/turnos")
public class TurnoController {
    @GetMapping("/{id}")
    public Turno uno(@PathVariable Long id) { return servicio.buscar(id); }

    @PostMapping("/reservas")
    public Turno crear(@RequestBody Turno t) {
        try {
            return servicio.guardar(t);
        } catch (Exception e) {}
        return null;
    }

    @DeleteMapping("/{id}")
    public void borrar(@PathVariable Long id) { servicio.borrar(id); }
}
"""
SERVICIO = """package es.turnos.service;

public class TurnoService {
    @Transactional
    public Turno guardar(Turno t) {
        // TODO: comprobar que el turno no se solapa con otro
        String sql = "SELECT * FROM turnos WHERE empleado = " + t.getEmpleado();
        for (Long id : ids) {
            turnoRepository.findById(id);
        }
        return t;
    }
}
"""
API_JS = """export function Lista() {
  useEffect(() => {
    fetch('http://localhost:8080/api/turnos').then(r => r.json()).then(setTurnos);
  }, []);
  localStorage.setItem('token', respuesta.token);
}
"""
PY = """def leer(d):
    return d.get('modalidad')
"""
TEST_JAVA = """class TurnoServiceTest {
    @Test
    @DisplayName("no deja reservar dos turnos que se solapan")
    void solapes() {}
}
"""


class TestDetectores(Base):
    def repo(self):
        ruta = self.tmp / "turnos"
        w(ruta, "README.md", "# Turnos\n")
        w(ruta, "pom.xml", "<project><dependencies><dependency><artifactId>lombok</artifactId></dependency>"
                           "<dependency><artifactId>testcontainers</artifactId></dependency></dependencies></project>")
        w(ruta, "frontend/package.json", '{"dependencies":{"axios":"1"},"devDependencies":{"eslint":"9"}}')
        w(ruta, "src/main/java/es/turnos/controller/TurnoController.java", CONTROLADOR)
        w(ruta, "src/main/java/es/turnos/service/TurnoService.java", SERVICIO)
        w(ruta, "frontend/src/Lista.jsx", API_JS)
        w(ruta, "scripts/util.py", PY)
        w(ruta, "src/test/java/es/turnos/TurnoServiceTest.java", TEST_JAVA)
        return cargar(str(ruta))

    def test_encuentra_cada_patron_y_donde_esta(self):
        hechos = codigo.hechos_del_repo(self.repo())
        tipos = Counter(h.tipo for h in hechos)
        for tipo in ("endpoint", "transaccion", "captura-vacia", "todo", "sql-concatenado", "consulta-en-bucle", "localhost",
                     "efecto-sin-limpieza", "token-en-localstorage", "sin-validacion", "test", "libreria"):
            self.assertIn(tipo, tipos, tipo)
        endpoints = {(h.valores["metodo"], h.valores["ruta"]) for h in hechos if h.tipo == "endpoint"}
        self.assertEqual(endpoints, {("GET", "/{id}"), ("POST", "/reservas"), ("DELETE", "/{id}")})   # el dict.get('modalidad') de Python no cuenta
        todo = next(h for h in hechos if h.tipo == "todo")
        self.assertEqual((todo.archivo, todo.linea), ("src/main/java/es/turnos/service/TurnoService.java", 6))
        self.assertIn("solapa", todo.valores["texto"])
        self.assertEqual({h.valores["libreria"] for h in hechos if h.tipo == "libreria"}, {"lombok", "testcontainers", "axios", "eslint"})
        self.assertEqual(next(h for h in hechos if h.tipo == "test").valores["test"], "no deja reservar dos turnos que se solapan")

    def test_las_preguntas_citan_el_archivo_y_cambian_con_la_semilla(self):
        repo = self.repo()

        def tanda(semilla):
            return codigo.preguntas(repo, "turnos", random.Random(semilla), modulo_entrevista._pregunta, modulo_entrevista._rellenar)
        primera = tanda(1)
        textos = [q["texto"] for q in primera]
        self.assertTrue(any("TurnoService.java:6" in t and "TODO" in t for t in textos), textos)
        self.assertTrue(any("inyección SQL" in t for t in textos), textos)
        for q in primera:
            self.assertEqual(q["fuente"], "codigo")
            self.assertNotIn("[completa", q["texto"] + q["como_responder"] + q.get("repregunta", ""))
            self.assertIn(q["nivel"], ("basico", "medio", "reto"))
        # en un GET no se pregunta por el cuerpo de la petición
        self.assertFalse([t for t in textos if "GET" in t and "cuerpo llega vacío" in t])
        self.assertEqual(tanda(1), primera)                                    # misma semilla, misma tanda
        self.assertTrue(any(tanda(s) != primera for s in range(2, 8)))       # otra semilla, otra tanda

    def test_revision_del_codigo_en_el_informe_del_repo(self):
        from filtro_junior.modulos import repo as modulo_repo
        informe = modulo_repo.auditar(self.repo())
        revision = informe.extra["revision_codigo"]
        self.assertEqual(revision[0]["gravedad"], "alta")                     # lo más grave primero: el SQL concatenado
        self.assertEqual(revision[0]["donde"], "src/main/java/es/turnos/service/TurnoService.java:7")
        tipos = [r["tipo"] for r in revision]
        for tipo in ("sql-concatenado", "captura-vacia", "consulta-en-bucle", "token-en-localstorage", "localhost", "todo"):
            self.assertIn(tipo, tipos)
        self.assertTrue(all(r["como"] for r in revision))

    def test_ficha_del_proyecto(self):
        from filtro_junior.modulos import repo as modulo_repo
        from filtro_junior.modulos.coherencia.perfil import perfil_de
        from filtro_junior.modulos.repo.ficha import ficha, primera_frase
        repo = self.repo()
        informe = modulo_repo.auditar(repo)
        f = ficha(repo, perfil_de(repo, informe, str(repo.raiz)), informe)
        self.assertEqual(f["endpoints"], 3)
        self.assertIn("transacciones para no dejar datos a medias", f["practicas"])
        self.assertIn("tests de integración contra una base de datos real con Testcontainers", f["practicas"])
        self.assertIn("REST", f["tecnologias"])
        readme = "# Turnos\n\n![badge](x.svg)\n\nAplicación para repartir turnos\nentre el personal de una **tienda** pequeña. Segunda frase.\n"
        self.assertEqual(primera_frase(readme), "Aplicación para repartir turnos entre el personal de una tienda pequeña.")
        self.assertTrue(primera_frase("Texto " * 60).endswith("…"))

    def test_sin_codigo_no_inventa(self):
        ruta = self.tmp / "vacio"
        w(ruta, "README.md", "# Nada\n")
        self.assertEqual(codigo.hechos_del_repo(cargar(str(ruta))), [])


class TestConsejosDelStack(Base):
    """E2a (D3): los consejos nombran las herramientas del stack del repo, no las de otros."""

    FLASK = "\n".join(["from flask import Flask, request", "app = Flask(__name__)", "",
                       "@app.route('/reservas', methods=['POST'])", "def crear():", "    return request.json", ""])

    def como_de_validacion(self, repo):
        from filtro_junior.modulos import repo as modulo_repo
        revision = {r["tipo"]: r["como"] for r in modulo_repo.auditar(repo).extra["revision_codigo"]}
        return revision["sin-validacion"]

    def test_la_validacion_nombra_la_herramienta_del_stack(self):
        ruta = self.tmp / "api-flask"
        w(ruta, "README.md", "# Reservas\n")
        w(ruta, "requirements.txt", "flask\n")
        w(ruta, "app.py", self.FLASK)
        como = self.como_de_validacion(cargar(str(ruta)))
        self.assertIn("Pydantic", como)
        for ajeno in ("Bean Validation", "zod", "class-validator"):
            self.assertNotIn(ajeno, como)
        como = self.como_de_validacion(TestDetectores.repo(self))
        self.assertIn("Bean Validation", como)
        self.assertNotIn("Pydantic", como)

    def test_el_consejo_se_elige_por_tecnologia_y_sin_ella_es_neutro(self):
        por_stack = codigo.cfg()["por_stack"]
        self.assertEqual(codigo.consejo_de_stack("validacion", ["Go"]), por_stack["validacion"]["go"])
        self.assertEqual(codigo.consejo_de_stack("validacion", ["Cobol"]), "")
        self.assertEqual(codigo.consejo_de_stack("linter", ["Dart", "Flutter"]), por_stack["linter"]["flutter"])
        for clave in ("validacion", "linter"):
            self.assertTrue(por_stack["sin_stack"][clave])

    def test_el_linter_de_la_entrevista_es_el_del_stack_del_repo(self):
        casos = (
            ("servicio-go", {"go.mod": "module x\n\ngo 1.22\n", "main.go": "package main\n\nfunc main() {}\n"}, "golangci-lint"),
            ("app-rust", {"Cargo.toml": "[package]\nname = \"x\"\n", "src/main.rs": "fn main() {}\n"}, "clippy"),
        )
        for nombre, archivos, esperado in casos:
            ruta = self.tmp / nombre
            w(ruta, "README.md", "# proyecto\n")
            for archivo, texto in archivos.items():
                w(ruta, archivo, texto)
            informe = self.entrevista(ruta)
            comos = [p["como_responder"] for p in informe.extra["preguntas"] if p.get("hallazgo") == "repo.linter"]
            self.assertTrue(comos, nombre)
            self.assertIn(esperado, comos[0], nombre)
            for ajeno in ("Ruff", "ktlint", "Checkstyle", "dotnet format"):
                self.assertNotIn(ajeno, comos[0], nombre)


class TestNMasUno(unittest.TestCase):
    """E2b (D3): la consulta solo es un N+1 si está dentro del cuerpo del bucle, no si viene justo después."""

    def hechos(self, ruta, texto):
        return [h for h in codigo._en_el_codigo(None, ruta, texto) if h.tipo == "consulta-en-bucle"]

    def test_una_consulta_despues_del_bucle_no_es_n_mas_uno(self):
        falsos = {
            "A.java": "void f() {\n    for (Turno t : turnos) { total += t.getHoras(); }\n    repo.save(total);\n}\n",
            "B.java": "void f() {\n    for (Turno t : turnos)\n        total += t.getHoras();\n    turnoRepository.findAll();\n}\n",
            "c.js": "items.forEach(i => total += i);\nconst r = await fetch(url);\n",
            "d.py": "def f():\n    for t in turnos:\n        total += t.horas\n    return Turno.objects.get(id=1)\n",
            "e.js": "while (cola.length) {\n  cola.pop();\n}\nawait axios.get(url);\n",
        }
        for ruta, texto in falsos.items():
            self.assertEqual(self.hechos(ruta, texto), [], ruta)

    def test_una_consulta_dentro_del_bucle_sigue_siendo_n_mas_uno(self):
        verdaderos = {
            "A.java": "void f() {\n    for (Long id : ids) {\n        repo.findById(id);\n    }\n}\n",
            "B.java": "void f() {\n    for (Long id : ids)\n        turnoRepository.findById(id);\n}\n",
            "c.js": "const r = ids.map(async id => await fetch(`/api/${id}`));\n",
            "d.py": "def f(ids):\n    for i in ids:\n        t = Turno.objects.get(id=i)\n        print(t)\n",
            "e.js": "ids.forEach(id => {\n  const u = await axios.get('/u/' + id);\n});\n",
        }
        for ruta, texto in verdaderos.items():
            self.assertEqual(len(self.hechos(ruta, texto)), 1, ruta)


class TestLineaDelTest(Base):
    """E2c (D3): la línea que se cita es la del test, aunque haya líneas en blanco o anotaciones delante."""

    def lineas(self, archivo, texto):
        ruta = self.tmp / "repo"
        w(ruta, "README.md", "# repo\n")
        w(ruta, archivo, texto)
        return {h.valores["test"]: (h.linea, texto.split("\n")[h.linea - 1]) for h in codigo._tests(cargar(str(ruta)), []) if h.archivo == archivo}

    def test_python_con_lineas_en_blanco_antes_del_def(self):
        texto = "import pytest\n\n\n\ndef test_calcula_el_total_del_pedido():\n    assert 1\n\n\nasync def test_rechaza_pedidos_vacios():\n    assert 1\n"
        lineas = self.lineas("tests/test_pedidos.py", texto)
        self.assertEqual(lineas["test calcula el total del pedido"][0], 5)
        self.assertEqual(lineas["test rechaza pedidos vacios"][0], 9)
        for _, linea in lineas.values():
            self.assertIn("def test_", linea)

    def test_java_cita_la_linea_del_metodo_no_la_de_la_anotacion(self):
        texto = "class T {\n\n    @Test\n\n    void calculaElTotalDelPedido() {\n    }\n}\n"
        lineas = self.lineas("src/test/java/T.java", texto)
        self.assertEqual(lineas["calculaElTotalDelPedido"][0], 5)


class TestAfirmarValidacion(Base):
    """E2d (D3): «Validas la entrada» solo se dice con una validación clara; con un simple `throw new Error` no se afirma ni se niega."""

    CONTROLADOR_SIN = "\n".join(["@RestController", "public class ReservaController {",
                                 "    @PostMapping(\"/reservas\")", "    public Reserva crear(@RequestBody Reserva r) { return servicio.guardar(r); }", "}", ""])

    def tipos(self, extra, controlador=None):
        ruta = self.tmp / "api"
        w(ruta, "README.md", "# api\n")
        w(ruta, "pom.xml", "<project></project>")
        w(ruta, "src/main/java/es/ReservaController.java", controlador or self.CONTROLADOR_SIN)
        for archivo, texto in extra.items():
            w(ruta, archivo, texto)
        return {h.tipo for h in codigo.hechos_del_repo(cargar(str(ruta)))}

    def test_sin_ninguna_validacion_se_dice_que_falta(self):
        tipos = self.tipos({})
        self.assertIn("sin-validacion", tipos)
        self.assertNotIn("validacion", tipos)

    def test_un_error_generico_en_otro_archivo_no_es_validar_la_entrada(self):
        tipos = self.tipos({"src/main/java/es/Util.java": "class Util { void f(int n) { if (n < 0) throw new IllegalArgumentException(\"n\"); } }\n",
                            "src/main/java/es/Otro.java": "class Otro { void g() { throw new RuntimeException(\"x\"); } }\n"})
        self.assertNotIn("validacion", tipos)
        self.assertNotIn("sin-validacion", tipos)

    def test_una_validacion_clara_si_se_afirma(self):
        controlador = self.CONTROLADOR_SIN.replace("@RequestBody Reserva r", "@Valid @RequestBody Reserva r")
        tipos = self.tipos({}, controlador)
        self.assertIn("validacion", tipos)
        self.assertNotIn("sin-validacion", tipos)


class TestEntrevistaVariada(Base):
    def test_el_banco_de_stack_rota_con_la_semilla(self):
        ruta = self.repo_java()
        tandas = set()
        for semilla in range(6):
            repo = cargar(str(ruta))
            from filtro_junior.modulos import repo as modulo_repo
            from filtro_junior.modulos.coherencia.perfil import perfil_de
            informe_repo = modulo_repo.auditar(repo)
            informe = modulo_entrevista.analizar(repo, informe_repo, perfil_de(repo, informe_repo, str(ruta)), semilla=semilla)
            tandas.add(tuple(p["texto"] for p in self.preguntas(informe, "stack")))
        self.assertGreater(len(tandas), 1)

    def test_los_datos_de_codigo_no_dejan_huecos(self):
        c = datos.cargar("entrevista_codigo")
        rellenar = modulo_entrevista._rellenar
        valores = {"proyecto": "P", "archivo": "a.py", "linea": 3, "donde": "a.py:3", "metodo": "POST", "ruta": "/x", "codigo": "x", "marca": "TODO",
                   "texto": "t", "url": "http://localhost", "deps": "[]", "funcion": "f", "lineas": 80, "test": "t", "commit": "c", "sha": "abc1234",
                   "libreria": "lib"}
        for tipo, p in c["hechos"].items():
            for v in p.get("variantes") or [p]:
                for campo in ("texto", "repregunta"):
                    self.assertNotIn("[completa", rellenar(v.get(campo, ""), valores), (tipo, campo))
            self.assertIn(p.get("nivel", "medio"), ("basico", "medio", "reto"), tipo)
        import re
        for patron, lib in c["librerias"].items():
            re.compile(patron)
            self.assertNotIn("[completa", rellenar(lib["texto"] + lib["como"], valores), patron)


class TestAnalisisEstaticoEnSombra(Base):
    def test_no_cambia_las_preguntas_de_siempre_ni_la_chuleta(self):
        from unittest import mock
        ruta = self.repo_flojo()
        w(ruta, "src/reservas/reservas.test.js", "it('test', () => { reservar() })\nit('test 2', () => { reservar() })\n")
        w(ruta, "src/util.js", "".join(f"// const v{i} = calcular({i});\n" for i in range(12)) + "module.exports = 1;\n")
        bloque = "".join(f"  total = total + precio * {i} - descuento;\n" for i in range(8))
        for n in ("a", "b"):    # tres tipos del análisis estático: antes bastaban para quitar las preguntas genéricas
            w(ruta, f"src/{n}.js", f"function {n}(precio, descuento) {{\n  let total = 0;\n" + bloque + "  return total;\n}\n")
        con = self.entrevista(ruta)
        with mock.patch.object(codigo, "_estaticos", return_value=[]):
            sin = self.entrevista(ruta)
        estaticas = [p for p in con.extra["preguntas"] if p.get("hecho") in codigo.TIPOS_ESTATICOS]
        self.assertTrue(estaticas, "el repo de la prueba debe dar alguna pregunta del análisis estático")
        self.assertEqual([p["texto"] for p in sin.extra["preguntas"]], [p["texto"] for p in con.extra["preguntas"] if p not in estaticas])
        self.assertEqual(sin.extra["chuleta"], con.extra["chuleta"])


if __name__ == "__main__":
    unittest.main()


class TestPremisasFalsas(Base):
    """G-3 (G15): ninguna pregunta da por hecho algo que el repo no tiene."""

    def hechos(self, archivos):
        ruta = self.tmp / "r"
        for rel, texto in archivos.items():
            w(ruta, rel, texto)
        return codigo.hechos_del_repo(cargar(str(ruta)))

    def tipos(self, archivos):
        return {h.tipo for h in self.hechos(archivos)}

    ENDPOINT = "@RestController\npublic class C {\n    @PostMapping(\"/x\")\n    public void f(@RequestBody Dto d) {}\n}\n"

    def test_password_de_la_base_de_datos_no_es_un_modelo_de_usuario(self):
        config = {"config/database.php": "<?php return ['password' => env('DB_PASSWORD', '')];\n", "src/main/java/C.java": self.ENDPOINT}
        tipos = self.tipos(config)
        self.assertNotIn("contrasenas-sin-hash", tipos)
        self.assertNotIn("contrasenas-con-hash", tipos)

    def test_con_modelo_de_usuario_y_contrasena_si_se_pregunta(self):
        usuario = {"src/main/java/Usuario.java": "@Entity\npublic class Usuario { private String password; }\n", "src/main/java/C.java": self.ENDPOINT}
        self.assertIn("contrasenas-sin-hash", self.tipos(usuario))

    def test_validas_la_entrada_cita_un_endpoint_con_cuerpo(self):
        java = ("@RestController\npublic class C {\n    @PutMapping(\"/reservas/{id}/cancelar\")\n    public void cancelar(@PathVariable Long id) {}\n\n"
                "    @PostMapping(\"/reservas\")\n    public void crear(@Valid @RequestBody Reserva r) {}\n}\n")
        validas = [h for h in self.hechos({"src/main/java/C.java": java}) if h.tipo == "validacion"]
        self.assertEqual(["/reservas"], [h.valores["ruta"] for h in validas])

    def test_sin_endpoint_con_cuerpo_no_se_afirma_ni_se_niega_la_validacion(self):
        java = "@RestController\npublic class C {\n    @PutMapping(\"/reservas/{id}/cancelar\")\n    public void cancelar(@PathVariable Long id) {}\n}\n"
        tipos = self.tipos({"src/main/java/C.java": java})
        self.assertFalse({"validacion", "sin-validacion"} & tipos)

    def test_validar_en_el_servicio_cuenta(self):
        servicio = ("@Service\npublic class S {\n    public void crear(Reserva r) {\n        if (r.getNombre() == null || r.getNombre().isBlank()) {\n"
                    "            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, \"nombre\");\n        }\n    }\n}\n")
        tipos = self.tipos({"src/main/java/C.java": self.ENDPOINT, "src/main/java/S.java": servicio})
        self.assertNotIn("sin-validacion", tipos)

    def test_localhost_por_defecto_de_una_variable_de_entorno_no_cuenta(self):
        por_defecto = {"config/app.php": "<?php return ['url' => env('APP_URL', 'http://localhost')];\n",
                       "api.js": "const base = process.env.API_URL || 'http://localhost:3000';\n"}
        self.assertNotIn("localhost", self.tipos(por_defecto))
        self.assertIn("localhost", self.tipos({"api.js": "fetch('http://localhost:3000/turnos');\n"}))

    def _stack(self, tecnologia, archivos):
        ruta = self.tmp / "p"
        for rel, texto in archivos.items():
            w(ruta, rel, texto)
        return [q["texto"] for q in modulo_entrevista._con_premisa_cumplida(datos.entrevista()["stack"][tecnologia], cargar(str(ruta)))]

    def test_promesas_solo_si_el_codigo_las_usa(self):
        self.assertFalse([t for t in self._stack("JavaScript", {"app.js": "document.title = 'hola';\n"}) if "Qué es una promesa" in t])
        self.assertTrue([t for t in self._stack("JavaScript", {"app.js": "const r = await fetch('/x');\n"}) if "Qué es una promesa" in t])

    def test_flexbox_solo_si_el_css_lo_usa(self):
        self.assertFalse([t for t in self._stack("CSS", {"index.html": "<p>hola</p>", "estilos.css": "p { color: red; }\n"}) if "Flexbox" in t])
        self.assertTrue([t for t in self._stack("CSS", {"estilos.css": ".fila { display: flex; }\n"}) if "Flexbox" in t])

    def test_where_y_having_solo_si_hay_sql(self):
        self.assertFalse([t for t in self._stack("SQL", {"app.py": "x = 1\n"}) if "WHERE" in t])
        self.assertTrue([t for t in self._stack("SQL", {"schema.sql": "SELECT id FROM turnos WHERE activo = 1;\n"}) if "WHERE" in t])

    def test_muy_pocos_commits_no_se_dice_con_diez_o_mas(self):
        def debil(fraccion):
            h = SimpleNamespace(id="repo.git-volumen", gravedad="media", titulo="Commits", como="", detalle="", evidencia=[], fraccion=fraccion)
            informe = SimpleNamespace(prioridades=[h])
            return [p for p in modulo_entrevista._debiles(informe, "p", "a") if "pocos commits" in p["texto"]]

        self.assertTrue(debil(0.2))
        self.assertFalse(debil(0.6))
