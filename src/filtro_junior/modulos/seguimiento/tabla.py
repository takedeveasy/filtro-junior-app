"""El archivo `candidaturas.csv`: lectura tolerante (Excel, otros separadores, columnas extra) y escritura sin perder nada."""

from __future__ import annotations

import csv
import io
import os
import re
import tempfile
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

from ...nucleo import datos
from ..empresas.radar import clave as clave_de_nombre
from ..empresas.radar import limpiar_empresa

ARCHIVO = "candidaturas.csv"
SEPARADORES = (",", ";", "\t")
FORMATOS_FECHA = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%Y/%m/%d")


class ErrorSeguimiento(ValueError):
    """Algo impide leer o cambiar el seguimiento; el mensaje dice qué y cómo arreglarlo."""


@dataclass
class Fila:
    campos: Dict[str, str]                       # todas las columnas, también las que el programa no conoce
    numero: int = 0                              # posición (1 es la primera candidatura)
    problema: str = ""                           # por qué está mal formada (se conserva tal cual al guardar)
    crudo: List[str] = field(default_factory=list)   # las celdas originales de una fila mal formada

    def get(self, columna: str) -> str:
        return self.campos.get(columna, "").strip()

    @property
    def empresa(self) -> str:
        return self.get("empresa")

    @property
    def estado(self) -> str:
        """El estado como identificador («por-enviar»…); si el usuario escribió otra cosa, tal cual en minúsculas."""
        return normalizar_estado(self.get("estado"))

    @property
    def etiqueta_estado(self) -> str:
        estados = datos.seguimiento()["estados"]
        return estados.get(self.estado) or self.get("estado") or "Sin estado"

    @property
    def idioma(self) -> str:
        """«en» si la candidatura es en inglés (columna `idioma`); «es» en cualquier otro caso."""
        return "en" if self.get("idioma").lower() in ("en", "ingles", "inglés", "english") else "es"

    def hechas(self) -> Dict[str, date]:
        """Las acciones de «Esta semana» que ya has hecho en este estado: la columna `hecho` guarda «regla=AAAA-MM-DD;…»."""
        salida: Dict[str, date] = {}
        for trozo in self.get("hecho").split(";"):
            regla, _, cuando = trozo.partition("=")
            fecha = parsear_fecha(cuando)
            if regla.strip() and fecha is not None:
                salida[regla.strip()] = fecha
        return salida

    def fecha_referencia(self) -> Optional[date]:
        """Cuándo cambió por última vez: `actualizado` y, si está vacío o ilegible, `fecha`."""
        return parsear_fecha(self.get("actualizado")) or parsear_fecha(self.get("fecha"))


@dataclass
class Tabla:
    ruta: Path
    columnas: List[str]
    filas: List[Fila] = field(default_factory=list)
    separador: str = ","
    avisos: List[str] = field(default_factory=list)

    def renumerar(self) -> None:
        for i, f in enumerate(self.filas, 1):
            f.numero = i

    def validas(self) -> List[Fila]:
        return [f for f in self.filas if not f.problema]


def _sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def normalizar_estado(texto: str) -> str:
    """«Por enviar», «por-enviar» o «ENVIADO» -> el identificador del estado; lo desconocido se devuelve en minúsculas."""
    clave = re.sub(r"[\s_-]+", " ", _sin_acentos(str(texto)).strip().lower())
    if not clave:
        return ""
    for estado in datos.seguimiento()["estados"]:
        if clave == estado.replace("-", " "):
            return estado
    return datos.seguimiento()["sinonimos"].get(clave, clave)


def parsear_fecha(texto: str) -> Optional[date]:
    """Fecha en AAAA-MM-DD o en los formatos que guarda Excel (31/12/2026); None si no se entiende."""
    t = str(texto).strip()[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", str(texto).strip()) else str(texto).strip()
    for formato in FORMATOS_FECHA:
        try:
            return datetime.strptime(t, formato).date()
        except ValueError:
            continue
    return None


def clave_empresa(nombre: str) -> str:
    """Nombre normalizado para no duplicar: sin tildes, mayúsculas, signos ni «S.L.»."""
    return clave_de_nombre(limpiar_empresa(nombre) or nombre)


def _separador(muestra: str) -> str:
    cabecera = muestra.splitlines()[0] if muestra.strip() else ""
    return max(SEPARADORES, key=lambda s: cabecera.count(s)) if any(s in cabecera for s in SEPARADORES) else ","


def _nombre_de_columna(texto: str) -> str:
    return re.sub(r"[\s-]+", "_", _sin_acentos(texto.strip().lower()))


def vacia(ruta: Path) -> Tabla:
    return Tabla(ruta, datos.columnas_tracker())


def leer(ruta: Path) -> Tabla:
    """Lee el CSV si existe (si no, una tabla vacía). Nunca falla por una fila rara: la señala y la conserva."""
    if not ruta.is_file():
        return vacia(ruta)
    try:
        texto = ruta.read_bytes().decode("utf-8-sig", errors="replace")
    except OSError as exc:
        raise ErrorSeguimiento(f"No puedo leer «{ruta}» ({exc.strerror or exc}). Ciérralo si lo tienes abierto en Excel.") from None
    # Sin bytes nulos: el csv de Python 3.9 y 3.10 se para en ellos («line contains NUL»).
    texto = texto.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    if not texto.strip():
        return vacia(ruta)
    separador = _separador(texto)
    declarado = re.match(r"sep=(.)\n", texto)     # la línea «sep=,» que Excel en español necesita para no meterlo todo en una columna
    if declarado:
        separador, texto = declarado.group(1), texto[declarado.end():]
    lector = list(csv.reader(io.StringIO(texto), delimiter=separador))
    conocidas = datos.columnas_tracker()
    # Las columnas conocidas se reconocen aunque cambien mayúsculas o tildes; las demás se conservan con su nombre original.
    cabecera = [(_nombre_de_columna(c) if _nombre_de_columna(c) in conocidas else c.strip()) for c in lector[0]]
    tabla = Tabla(ruta, [c for c in cabecera if c], separador=separador)
    if "empresa" not in cabecera:
        raise ErrorSeguimiento(f"«{ruta.name}» no tiene la columna «empresa». Las columnas son: {', '.join(conocidas)}. "
                               "Si lo has cambiado, vuelve a poner la cabecera.")
    for c in conocidas:                      # las columnas que faltan se añaden al guardar
        if c not in tabla.columnas:
            tabla.columnas.append(c)
    for celdas in lector[1:]:
        if not any(c.strip() for c in celdas):
            continue
        fila = Fila({}, 0)
        if len(celdas) > len(cabecera):
            fila.problema = "tiene más celdas que columnas (¿una coma sin comillas?)"
            fila.crudo = celdas
        else:
            for i, nombre in enumerate(cabecera):
                if nombre:
                    fila.campos[nombre] = celdas[i] if i < len(celdas) else ""
            if not fila.empresa:
                fila.problema = "no tiene el nombre de la empresa"
                fila.crudo = celdas
        tabla.filas.append(fila)
    tabla.renumerar()
    for f in tabla.filas:
        if f.problema:
            tabla.avisos.append(f"Fila {f.numero} de {ruta.name}: {f.problema}. La he dejado como estaba; arréglala en el archivo.")
    return tabla


def guardar(tabla: Tabla) -> Path:
    """Escribe el CSV en UTF-8 con BOM (para Excel), con el mismo separador que tenía, sin perder columnas ni filas raras."""
    salida = io.StringIO()
    salida.write(f"sep={tabla.separador}\n")
    escritor = csv.writer(salida, delimiter=tabla.separador, lineterminator="\n")
    escritor.writerow(tabla.columnas)
    for f in tabla.filas:
        if f.problema:
            escritor.writerow(f.crudo)
        else:
            escritor.writerow([f.campos.get(c, "") for c in tabla.columnas])
    tabla.ruta.parent.mkdir(parents=True, exist_ok=True)
    # Escritura atómica: si algo falla a medias (o Excel lo tiene abierto), el archivo anterior no se estropea.
    try:
        descriptor, temporal = tempfile.mkstemp(dir=str(tabla.ruta.parent), prefix=".candidaturas-", suffix=".tmp")
        with os.fdopen(descriptor, "wb") as destino:
            destino.write(b"\xef\xbb\xbf" + salida.getvalue().replace("\n", "\r\n").encode("utf-8"))
        os.replace(temporal, tabla.ruta)
    except OSError as exc:
        raise ErrorSeguimiento(f"No puedo guardar «{tabla.ruta.name}» ({exc.strerror or exc}). Si lo tienes abierto en Excel, ciérralo y repite.") from None
    return tabla.ruta


# ---------------------------------------------------------------------------
# Cambios
def buscar_fila(tabla: Tabla, referencia: str) -> Fila:
    """La candidatura por su número (1, 2…) o por el nombre de la empresa (basta un trozo)."""
    ref = str(referencia).strip()
    validas = tabla.validas()
    if not validas:
        raise ErrorSeguimiento("Todavía no tienes ninguna candidatura. Añade la primera con: filtro seguimiento añadir --empresa «Nombre»")
    if ref.isdigit():
        for f in tabla.filas:
            if f.numero == int(ref):
                if f.problema:
                    raise ErrorSeguimiento(f"La fila {ref} está mal formada ({f.problema}). Arréglala en {tabla.ruta.name}.")
                return f
        raise ErrorSeguimiento(f"No hay ninguna candidatura número {ref}. Tienes de la 1 a la {len(tabla.filas)}.")
    clave = clave_empresa(ref)
    if not clave:
        raise ErrorSeguimiento("Dime el número de la candidatura o el nombre de la empresa.")
    exactas = [f for f in validas if clave_empresa(f.empresa) == clave]
    parciales = exactas or [f for f in validas if clave in clave_empresa(f.empresa)]
    if not parciales:
        raise ErrorSeguimiento(f"No encuentro ninguna candidatura de «{ref}». Mira la lista con: filtro seguimiento")
    if len(parciales) > 1:
        cuales = "; ".join(f"{f.numero}. {f.empresa}" + (f" ({f.get('puesto')})" if f.get("puesto") else "") for f in parciales)
        raise ErrorSeguimiento(f"«{ref}» coincide con varias candidaturas ({cuales}). Usa su número.")
    return parciales[0]


def nueva_fila(tabla: Tabla, empresa: str, hoy: date, estado: str = "por-enviar", **campos: str) -> Fila:
    """Añade una candidatura al final con la fecha de hoy. No guarda."""
    empresa = empresa.strip()
    if not empresa:
        raise ErrorSeguimiento("Falta el nombre de la empresa.")
    base = {c: "" for c in tabla.columnas}
    base.update({k: str(v).strip() for k, v in campos.items() if v is not None})
    base.update({"empresa": empresa, "estado": estado, "fecha": hoy.isoformat(), "actualizado": hoy.isoformat()})
    fila = Fila(base, len(tabla.filas) + 1)
    tabla.filas.append(fila)
    return fila


def marcar_hecha(fila: Fila, regla: str, hoy: date) -> str:
    """Marca como hecha una acción de «Esta semana» y devuelve el estado de la candidatura. No guarda.

    Si la acción termina en un cambio de estado («Ya la he enviado»: de por enviar a enviada), lo cambia; si no, la apunta en `hecho` para
    que no vuelva a salir hasta que toque la siguiente (el último seguimiento, una semana después del primero).
    """
    reglas = {r["id"]: r for r in datos.seguimiento()["reglas"]}
    if regla not in reglas:
        raise ErrorSeguimiento(f"No conozco la acción «{regla}». Las acciones son: {', '.join(reglas)}.")
    definicion = reglas[regla]
    if definicion["estado"] != fila.estado:
        raise ErrorSeguimiento(f"La candidatura {fila.numero} ({fila.empresa}) ya no está en «{datos.seguimiento()['estados'][definicion['estado']]}»: "
                               f"esa acción ya no toca.")
    if definicion.get("pasa_a"):
        return cambiar_estado(fila, definicion["pasa_a"], hoy)
    hechas = fila.hechas()
    hechas[regla] = hoy
    fila.campos["hecho"] = ";".join(f"{r}={f.isoformat()}" for r, f in hechas.items())
    previa = fila.get("notas")
    fila.campos["notas"] = (previa + " | " if previa else "") + f"{hoy.isoformat()}: hecho · {definicion['accion']}"
    return fila.estado


def cambiar_estado(fila: Fila, estado: str, hoy: date, nota: str = "") -> str:
    """Pasa la candidatura a otro estado (con su fecha) y devuelve el identificador del estado. No guarda."""
    nuevo = normalizar_estado(estado)
    estados = datos.seguimiento()["estados"]
    if nuevo not in estados:
        raise ErrorSeguimiento(f"«{estado}» no es un estado. Los estados son: {', '.join(estados)}.")
    fila.campos["estado"] = nuevo
    fila.campos["actualizado"] = hoy.isoformat()
    fila.campos["hecho"] = ""        # lo hecho era de la etapa anterior: en la nueva toca empezar de cero
    if nota.strip():
        previa = fila.get("notas")
        fila.campos["notas"] = (previa + " | " if previa else "") + f"{hoy.isoformat()}: {nota.strip()}"
    return nuevo
