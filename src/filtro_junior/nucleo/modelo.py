"""Modelo único: todos los módulos devuelven un `Informe` hecho de `Hallazgo`s."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# Estado: "ok", "parcial", "falla" o "no-aplica".
# Gravedad: "critica", "alta", "media" o "baja".
# Esfuerzo: "rapido" (menos de 30 min), "medio" (unas horas) o "largo" (varios días).
GRAVEDADES = ("critica", "alta", "media", "baja")
ESFUERZOS = ("rapido", "medio", "largo")


@dataclass
class Hallazgo:
    id: str                    # con espacio de nombres: "repo.tests", "cv.una-pagina", "github.bio"
    modulo: str                # repo | cv | github | empresas
    categoria: str             # p. ej. "seguridad"; en CV y GitHub, una única categoría
    titulo: str
    peso: float
    fraccion: Optional[float]  # 0..1; None = no aplica
    detalle: str               # lo encontrado en este caso concreto
    por_que: str               # por qué le importa a quien evalúa
    como: str                  # cómo arreglarlo (el caso concreto manda sobre el genérico)
    evidencia: List[str] = field(default_factory=list)  # rutas, líneas del CV, commits…
    gravedad: str = "media"
    esfuerzo: str = "medio"
    critico: bool = False      # activa el tope por secretos
    ejemplo: str = ""          # ejemplo concreto de cómo dejarlo bien

    @property
    def estado(self) -> str:
        if self.fraccion is None:
            return "no-aplica"
        if self.fraccion >= 0.999:
            return "ok"
        return "parcial" if self.fraccion > 0 else "falla"

    @property
    def urgente(self) -> bool:
        """Se marca «CRÍTICO» en los informes: lo que activa el tope por secretos y lo que tiene gravedad crítica (texto oculto en el CV)."""
        return self.critico or self.gravedad == "critica"

    @property
    def aplica(self) -> bool:
        return self.fraccion is not None

    @property
    def puntos(self) -> float:
        return 0.0 if self.fraccion is None else round(self.peso * self.fraccion, 1)

    @property
    def perdidos(self) -> float:
        return 0.0 if self.fraccion is None else round(self.peso - self.puntos, 1)


@dataclass
class Resultado:
    """Lo que devuelve una comprobación: una fracción de 0 a 1 de sus puntos y lo que ha encontrado.

    Las que no aplican devuelven ``fraccion=None`` y no cuentan para la nota. Título, peso, textos,
    gravedad y esfuerzo viven en `datos/comprobaciones.json`.
    """

    fraccion: Optional[float]  # None = no aplica
    detalle: str
    evidencia: List[str] = field(default_factory=list)
    # False rebaja una comprobación crítica a normal en este caso (p. ej. un .env antiguo sin credenciales).
    critico: Optional[bool] = None
    # Sustituye al "cómo arreglarlo" genérico cuando el caso concreto necesita otro consejo.
    como: Optional[str] = None
    # Ejemplo propio del caso concreto, si el genérico no encaja.
    ejemplo: Optional[str] = None
    # Sustituye al peso de los datos en este caso: 0 en una comprobación que solo resta (pasa sin sumar puntos, pero se ve como correcta).
    peso: Optional[float] = None


@dataclass
class Categoria:
    id: str
    nombre: str
    puntos: float
    max: float

    @property
    def porcentaje(self) -> int:
        return 0 if not self.max else round(100 * self.puntos / self.max)


@dataclass
class Comparacion:
    nota_anterior: int
    fecha_anterior: str
    mejorados: List[str]
    empeorados: List[str]
    mismo_objetivo: bool = True

    def delta(self, nota: int) -> int:
        return nota - self.nota_anterior


@dataclass
class Informe:
    modulo: str
    objetivo: str              # ruta, URL, archivo de CV o usuario
    nota: int                  # 0..100; -1 = el módulo no puntúa (empresas)
    nota_sin_tope: int
    letra: str                 # A..E ("" si no hay nota)
    etiqueta: str              # «Listo para enviar»…
    resumen: str
    categorias: List[Categoria]
    hallazgos: List[Hallazgo]
    avisos: List[str] = field(default_factory=list)       # notas de lectura, límites del análisis
    extra: Dict[str, Any] = field(default_factory=dict)   # datos propios del módulo
    comparacion: Optional[Comparacion] = None
    version: str = ""
    fecha: str = ""            # ISO 8601

    @property
    def puntua(self) -> bool:
        return self.nota >= 0

    @property
    def prioridades(self) -> List[Hallazgo]:
        """Hallazgos `parcial` o `falla`: críticos primero, luego gravedad, puntos perdidos y menor esfuerzo."""
        pendientes = [h for h in self.hallazgos if h.estado in ("parcial", "falla")]
        return sorted(pendientes, key=lambda h: (not h.critico, GRAVEDADES.index(h.gravedad), -h.perdidos, ESFUERZOS.index(h.esfuerzo)))

    @property
    def criticos(self) -> List[Hallazgo]:
        return [h for h in self.hallazgos if h.critico]
