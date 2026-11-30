"""El hallazgo que devuelve cada detector de código: qué es, dónde está y los valores para escribirlo en una frase."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class Hecho:
    tipo: str
    archivo: str
    linea: int
    valores: Dict[str, Any] = field(default_factory=dict)

    @property
    def donde(self) -> str:
        return f"{self.archivo}:{self.linea}" if self.linea else self.archivo
