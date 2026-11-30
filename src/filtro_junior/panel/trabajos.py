"""Operaciones largas del panel: se ejecutan en un hilo y la página pregunta cada poco cómo van."""

from __future__ import annotations

import secrets
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from .. import red
from ..modulos.cv import ErrorCV
from ..plan.candidatura import ErrorCandidatura

MAX_MENSAJES = 200


class ErrorPanel(Exception):
    """Algo que el usuario puede arreglar: el mensaje se le muestra tal cual."""

    def __init__(self, mensaje: str, codigo: int = 400):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo


def mensaje_amable(exc: BaseException) -> str:
    """Texto para el usuario a partir de cualquier fallo: nunca un traceback."""
    if isinstance(exc, (ErrorPanel, ErrorCandidatura, ErrorCV, red.ErrorGitHub)):
        return str(exc)
    if isinstance(exc, PermissionError):
        return ("No puedo escribir en la carpeta de tu candidatura. Mueve la carpeta de Filtro Junior a Documentos "
                "(no la dejes en una carpeta protegida como Archivos de programa) y vuelve a abrirlo.")
    if isinstance(exc, FileNotFoundError):
        return "No encuentro un archivo o carpeta que hace falta. Comprueba que no lo has movido o borrado."
    if isinstance(exc, (ConnectionError, TimeoutError, OSError)):
        return "No he podido terminar la operación. Comprueba tu conexión y que no tienes el archivo abierto en otro programa, y vuelve a probar."
    return "Algo no ha salido como esperaba. Vuelve a probar; si sigue pasando, cierra el programa y ábrelo de nuevo."


class Trabajo:
    def __init__(self, tipo: str):
        self.id = secrets.token_hex(6)
        self.tipo = tipo
        self.estado = "corriendo"   # corriendo | hecho | error
        self.mensajes: List[str] = []
        self.resultado: Dict[str, Any] = {}
        self.error = ""
        self.inicio = time.time()
        self._cerrojo = threading.Lock()

    def progreso(self, texto: str) -> None:
        with self._cerrojo:
            self.mensajes.append(str(texto))
            del self.mensajes[:-MAX_MENSAJES]

    def a_dict(self) -> Dict[str, Any]:
        with self._cerrojo:
            return {"id": self.id, "tipo": self.tipo, "estado": self.estado, "mensajes": list(self.mensajes[-30:]),
                    "resultado": self.resultado, "error": self.error}


class Trabajos:
    """Lanza y recuerda los trabajos. Solo corre uno de cada tipo a la vez: pedir otro devuelve el que ya está en marcha."""

    def __init__(self) -> None:
        self._por_id: Dict[str, Trabajo] = {}
        self._cerrojo = threading.Lock()

    def lanzar(self, tipo: str, funcion: Callable[[Callable[[str], None]], Optional[Dict[str, Any]]]) -> Trabajo:
        with self._cerrojo:
            en_marcha = next((t for t in self._por_id.values() if t.tipo == tipo and t.estado == "corriendo"), None)
            if en_marcha:
                return en_marcha
            trabajo = Trabajo(tipo)
            self._por_id[trabajo.id] = trabajo

        def ejecutar() -> None:
            try:
                trabajo.resultado = funcion(trabajo.progreso) or {}
                trabajo.estado = "hecho"
            except Exception as exc:  # el usuario ve un mensaje claro; en la consola, solo el tipo de fallo
                trabajo.error = mensaje_amable(exc)
                trabajo.estado = "error"
                if not isinstance(exc, (ErrorPanel, ErrorCandidatura, ErrorCV, red.ErrorGitHub)):
                    print(f"  (fallo interno en «{tipo}»: {exc.__class__.__name__})", file=sys.stderr)

        threading.Thread(target=ejecutar, name=f"trabajo-{tipo}", daemon=True).start()
        return trabajo

    def obtener(self, id: str) -> Optional[Trabajo]:
        with self._cerrojo:
            return self._por_id.get(id)

    def activos(self) -> List[str]:
        with self._cerrojo:
            return [t.tipo for t in self._por_id.values() if t.estado == "corriendo"]
