"""Servidor del panel: `http.server` de la biblioteca estándar, solo en 127.0.0.1, con un token distinto en cada sesión."""

from __future__ import annotations

import hmac
import json
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlsplit

from .. import __version__, red
from ..modulos.cv import ErrorCV
from ..nucleo.textos import para_panel
from ..plan.candidatura import ErrorCandidatura
from . import pagina
from .acciones import MAX_CV, Acciones
from .trabajos import ErrorPanel, Trabajos, mensaje_amable

MAX_JSON = 1_000_000
CABECERA_TOKEN = "X-Filtro-Token"
SIN_TOKEN = "Esta dirección no es válida. Abre Filtro Junior con la dirección que aparece en la ventana del programa."
CSP_PANEL = ("default-src 'none'; script-src 'self'; style-src 'self'; font-src data:; img-src data:; connect-src 'self'; "
             "frame-src 'self'; base-uri 'none'; form-action 'none'")
CSP_INFORME = "default-src 'none'; style-src 'unsafe-inline'; font-src data:; img-src data:; base-uri 'none'; frame-ancestors 'self'"


class PanelHTTP(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = sys.platform != "win32"      # en Windows SO_REUSEADDR deja que dos servidores usen el mismo puerto

    def __init__(self, direccion: Tuple[str, int], acciones: Acciones, token: str):
        super().__init__(direccion, Manejador)
        self.acciones = acciones
        self.token = token
        self.trabajos = Trabajos()

    @property
    def puerto(self) -> int:
        return int(self.server_address[1])

    def url(self) -> str:
        return f"http://127.0.0.1:{self.puerto}/?t={self.token}"


def crear_servidor(carpeta: Path, puerto: int = 0, token: Optional[str] = None, **inyecciones: Any) -> PanelHTTP:
    """Servidor listo para `serve_forever()`. `inyecciones` sustituye lo que usa la red o el sistema (para probar sin ellos)."""
    return PanelHTTP(("127.0.0.1", puerto), Acciones(carpeta, **inyecciones), token or secrets.token_urlsafe(24))


class Manejador(BaseHTTPRequestHandler):
    server: PanelHTTP
    server_version = "FiltroJunior"
    sys_version = ""

    def log_message(self, formato: str, *args: Any) -> None:  # la URL lleva el token: no se escribe en la consola
        pass

    # -- respuestas ----------------------------------------------------
    def _enviar(self, codigo: int, cuerpo: bytes, tipo: str, extra: Optional[Dict[str, str]] = None) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for clave, valor in (extra or {}).items():
            self.send_header(clave, valor)
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, codigo: int, datos: Dict[str, Any]) -> None:
        self._enviar(codigo, para_panel(json.dumps(datos, ensure_ascii=False)).encode("utf-8"), "application/json; charset=utf-8")

    def _error(self, codigo: int, mensaje: str) -> None:
        self._json(codigo, {"error": mensaje})

    # -- comprobaciones ------------------------------------------------
    def _host_valido(self) -> bool:
        """Contra el «DNS rebinding»: solo se atiende a quien pide 127.0.0.1 o localhost con nuestro puerto."""
        return self.headers.get("Host", "") in (f"127.0.0.1:{self.server.puerto}", f"localhost:{self.server.puerto}")

    def _origen_valido(self) -> bool:
        origen = self.headers.get("Origin")
        return origen is None or origen in (f"http://127.0.0.1:{self.server.puerto}", f"http://localhost:{self.server.puerto}")

    def _token_valido(self, consulta: Dict[str, Any]) -> bool:
        dado = self.headers.get(CABECERA_TOKEN) or (consulta.get("t") or [""])[0]
        return hmac.compare_digest(dado.encode("utf-8"), self.server.token.encode("utf-8"))

    # -- entrada -------------------------------------------------------
    def do_GET(self) -> None:
        self._atender("GET")

    def do_POST(self) -> None:
        self._atender("POST")

    def do_PUT(self) -> None:
        self._error(405, "Método no admitido.")

    do_DELETE = do_PUT
    do_PATCH = do_PUT

    def _atender(self, metodo: str) -> None:
        try:
            partes = urlsplit(self.path)
            consulta = parse_qs(partes.query)
            ruta = unquote(partes.path)
            if metodo == "POST":
                self._leer_cuerpo()
            if not self._host_valido():
                return self._error(403, "Petición no permitida.")
            if ruta.startswith("/static/") and metodo == "GET":
                return self._estatico(ruta[len("/static/"):])
            if not self._token_valido(consulta):
                return self._enviar(403, SIN_TOKEN.encode("utf-8"), "text/plain; charset=utf-8")
            if metodo == "POST":
                if not self._origen_valido():
                    return self._error(403, "Petición no permitida.")
                return self._post(ruta, consulta)
            return self._get(ruta, consulta)
        except ErrorPanel as exc:
            self._error(exc.codigo, exc.mensaje)
        except (ErrorCandidatura, ErrorCV, red.ErrorGitHub) as exc:
            self._error(400, str(exc))
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:  # el usuario ve un mensaje claro, nunca un traceback
            if not isinstance(exc, (OSError, ValueError)):
                print(f"  (fallo interno en el panel: {exc.__class__.__name__})", file=sys.stderr)
            try:
                self._error(500, mensaje_amable(exc))
            except OSError:
                pass

    # -- GET -----------------------------------------------------------
    def _estatico(self, nombre: str) -> None:
        recursos = {"panel.css": ("text/css; charset=utf-8", pagina.css), "panel.js": ("application/javascript; charset=utf-8", pagina.js),
                    "tema.js": ("application/javascript; charset=utf-8", pagina.tema_js)}
        if nombre not in recursos:
            return self._error(404, "No existe.")
        tipo, funcion = recursos[nombre]
        self._enviar(200, funcion().encode("utf-8"), tipo)

    def _get(self, ruta: str, consulta: Dict[str, Any]) -> None:
        a = self.server.acciones
        if ruta == "/":
            html = pagina.pagina(self.server.token, __version__)
            return self._enviar(200, html.encode("utf-8"), "text/html; charset=utf-8", {"Content-Security-Policy": CSP_PANEL})
        if ruta == "/api/estado":
            return self._json(200, a.estado())
        if ruta == "/api/ofertas":
            return self._json(200, {"ofertas": a.ofertas()})
        if ruta == "/api/candidaturas":
            return self._json(200, a.candidaturas())
        if ruta == "/api/linkedin":
            return self._json(200, a.linkedin())
        if ruta == "/api/busqueda":
            return self._json(200, a.busqueda())
        if ruta == "/api/github/repos":
            return self._json(200, a.github_repos((consulta.get("usuario") or [""])[0]))
        if ruta == "/api/trabajo":
            trabajo = self.server.trabajos.obtener((consulta.get("id") or [""])[0])
            return self._json(200, trabajo.a_dict()) if trabajo else self._error(404, "No encuentro esa operación.")
        if ruta.startswith("/informe/"):
            archivo = a.ruta_informe(ruta[len("/informe/"):])
            if archivo is None:
                return self._enviar(404, "Todavía no hay informe. Pulsa el botón de esta pantalla para crearlo.".encode("utf-8"),
                                    "text/plain; charset=utf-8")
            html = a.informe_para_panel(archivo)
            return self._enviar(200, html.encode("utf-8"), "text/html; charset=utf-8", {"Content-Security-Policy": CSP_INFORME})
        if ruta == "/descargar/empresas.csv":
            csv = a.ruta_csv()
            if csv is None:
                return self._error(404, "Todavía no hay CSV.")
            return self._enviar(200, csv.read_bytes(), "text/csv; charset=utf-8", {"Content-Disposition": 'attachment; filename="empresas.csv"'})
        if ruta == "/api/plantillas/vista":
            return self._json(200, a.vista_plantilla((consulta.get("nombre") or [""])[0]))
        if ruta.startswith("/plantillas/"):
            archivo = a.ruta_plantilla(ruta[len("/plantillas/"):])
            if archivo is None:
                return self._error(404, "No encuentro esa plantilla.")
            return self._enviar(200, archivo.read_bytes(), "application/octet-stream",
                                {"Content-Disposition": f"attachment; filename*=UTF-8''{_codificar(archivo.name)}"})
        self._error(404, "No existe.")

    # -- POST ----------------------------------------------------------
    def _leer_cuerpo(self) -> None:
        """Lee el cuerpo de un POST antes de responder, también cuando se va a rechazar: si no, el navegador ve un corte de conexión."""
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            largo = -1
        self._largo, self._bytes = largo, b""
        if largo <= 0:
            return
        if largo <= MAX_CV:
            self._bytes = self.rfile.read(largo)
            return
        restante = min(largo, 4 * MAX_CV)   # demasiado grande: se descarta para poder contestar
        while restante > 0:
            trozo = self.rfile.read(min(restante, 1_000_000))
            if not trozo:
                break
            restante -= len(trozo)

    def _cuerpo(self, limite: int) -> bytes:
        if self._largo < 0:
            raise ErrorPanel("Petición no válida.")
        if self._largo > limite:
            raise ErrorPanel("El archivo es demasiado grande.", 413)
        return self._bytes

    def _datos(self) -> Dict[str, Any]:
        cuerpo = self._cuerpo(MAX_JSON)
        if not cuerpo:
            return {}
        try:
            datos = json.loads(cuerpo.decode("utf-8"))
        except ValueError:
            raise ErrorPanel("Petición no válida.") from None
        if not isinstance(datos, dict):
            raise ErrorPanel("Petición no válida.")
        return datos

    def _lanzar(self, tipo: str, hacer: Callable[[Callable[[str], None]], Optional[Dict[str, Any]]]) -> None:
        self._json(200, {"trabajo": self.server.trabajos.lanzar(tipo, hacer).id})

    def _post(self, ruta: str, consulta: Dict[str, Any]) -> None:
        a = self.server.acciones
        if ruta == "/api/cv/subir":
            nombre = (consulta.get("nombre") or [""])[0]
            return self._json(200, a.subir_cv(nombre, self._cuerpo(MAX_CV)))
        if ruta == "/api/linkedin/subir":
            return self._json(200, a.linkedin_subir(self._cuerpo(MAX_CV)))
        d = self._datos()
        texto = lambda clave: str(d.get(clave) or "")  # noqa: E731
        if ruta == "/api/incidencia":
            return self._json(200, a.incidencia(texto("pantalla"), texto("error")))
        if ruta == "/api/inicio":
            return self._json(200, a.guardar_inicio(d))
        if ruta == "/api/cv/revisar":
            return self._json(200, a.revisar_mi_cv())
        if ruta == "/api/oferta":
            return self._json(200, a.guardar_oferta(texto("texto")))
        if ruta == "/api/oferta/quitar":
            return self._json(200, a.quitar_oferta(texto("nombre")))
        if ruta == "/api/ofertas/revisar":
            return self._json(200, {"problema": a.revisar_cv(a.exigir()), "ofertas": a.ofertas()})
        if ruta == "/api/repos/carpeta":
            return self._json(200, a.elegir_carpeta())
        if ruta == "/api/repos/agregar":
            return self._json(200, a.repos_agregar(texto("repo")))
        if ruta == "/api/repos/quitar":
            return self._json(200, a.repos_quitar(texto("repo")))
        if ruta == "/api/repos/revisar":
            return self._lanzar("repo", a.trabajo_repo(texto("repo")))
        if ruta == "/api/repos/revisar-todos":
            return self._lanzar("repos", a.trabajo_repos_todos())
        if ruta == "/api/busqueda/buscar":
            return self._lanzar("busqueda", a.trabajo_buscar(d.get("tecnologias") or [], d.get("ciudades") or []))
        if ruta == "/api/busqueda/guardar":
            return self._json(200, a.busqueda_guardar(texto("id")))
        if ruta == "/api/busqueda/candidatura":
            return self._json(200, a.busqueda_candidatura(texto("id"), texto("estado") or "enviada"))
        if ruta == "/api/empresas/candidatura":
            return self._json(200, a.empresa_candidatura(texto("empresa"), texto("estado") or "por-enviar"))
        if ruta == "/api/repos/entrevista":
            return self._lanzar("entrevista", a.trabajo_entrevista(texto("repo"), texto("oferta"), bool(d.get("corta"))))
        if ruta == "/api/linkedin/revisar":
            return self._lanzar("linkedin", a.trabajo_linkedin())
        if ruta == "/api/linkedin/borrar":
            return self._json(200, a.linkedin_borrar())
        if ruta == "/api/candidaturas/anadir":
            return self._json(200, a.candidatura_anadir(d))
        if ruta == "/api/candidaturas/estado":
            return self._json(200, a.candidatura_estado(d.get("numero"), texto("estado"), texto("nota")))
        if ruta == "/api/candidaturas/hecha":
            return self._json(200, a.candidatura_hecha(d.get("numero"), texto("regla")))
        if ruta == "/api/candidaturas/mensaje":
            return self._json(200, a.candidatura_mensaje(d.get("numero"), int(d["mensaje"]) if str(d.get("mensaje") or "").isdigit() else None))
        if ruta == "/api/empresas/a-candidaturas":
            return self._json(200, a.empresas_a_candidaturas())
        if ruta == "/api/github/guardar":
            return self._json(200, a.github_guardar(texto("usuario"), texto("token"), bool(d.get("quitar_token"))))
        if ruta == "/api/github/revisar":
            return self._lanzar("github", a.trabajo_github())
        if ruta == "/api/empresas/buscar":
            return self._lanzar("empresas", a.trabajo_empresas(texto("ciudad"), d.get("lenguajes") or "", int(d.get("maximo") or 150)))
        if ruta == "/api/profundo/prompt":
            return self._json(200, a.profundo_prompt(texto("tipo"), texto("repo")))
        if ruta == "/api/profundo/respuesta":
            return self._json(200, a.profundo_respuesta(texto("tipo"), texto("texto")))
        if ruta == "/api/plan/actualizar":
            return self._lanzar("plan", a.trabajo_plan())
        if ruta == "/api/plantillas/abrir":
            return self._json(200, a.abrir_plantilla(texto("nombre")))
        self._error(404, "No existe.")


def _codificar(nombre: str) -> str:
    from urllib.parse import quote
    return quote(nombre, safe="")
