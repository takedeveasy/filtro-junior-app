"""Importar desde `offerscan`: su base de datos (solo lectura) o el informe `.jsonl` / `.csv` de `offerscan report`.

De la base de datos se guardan las ofertas evaluadas con encaje «top» o «review»: un `.txt` en `ofertas/` y una fila «por enviar»
en el seguimiento. El informe no trae la descripción, así que solo crea filas. El enlace de la oferta es la clave: repetir la
importación no duplica nada.
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..seguimiento.tabla import Tabla, nueva_fila

BUCKETS = ("top", "review")
MAX_POR_DEFECTO = 30
CANAL = "offerscan"
TIPO = "Oferta"
TABLAS = {"offers": {"id", "status", "data"}, "matches": {"offer_id", "junior_slug", "data"}}
RUTAS_BASE = ("data/offerscan.sqlite", "offerscan.sqlite")
CAMPOS_INFORME = {"title", "company", "url"}
AYUDA_ESQUEMA = ("Esperaba la base de datos data/offerscan.sqlite (o el informe .jsonl o .csv de «offerscan report»). "
                 "Si has cambiado de versión de offerscan, vuelve a generar el informe con «offerscan report».")


class ErrorImportar(ValueError):
    """Lo que se quiere importar no se puede leer; el mensaje dice qué falla y qué hacer."""


def _clave_url(url: Any) -> str:
    return re.sub(r"#.*$", "", str(url).strip().lower()).rstrip("/")


def _slug(texto: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60].strip("-") or "oferta"


def _numero(valor: Any) -> Optional[float]:
    try:
        return None if valor in (None, "") else float(valor)
    except (TypeError, ValueError):
        return None


def _json(valor: Any) -> Dict[str, Any]:
    if isinstance(valor, (bytes, bytearray)):
        valor = valor.decode("utf-8", errors="replace")
    if isinstance(valor, str):
        try:
            valor = json.loads(valor)
        except ValueError:
            return {}
    return valor if isinstance(valor, dict) else {}


# ---------------------------------------------------------------------------
def _resolver(ruta: Path) -> Path:
    if ruta.is_dir():
        for rel in RUTAS_BASE:
            if (ruta / rel).is_file():
                return ruta / rel
        raise ErrorImportar(f"En «{ruta}» no encuentro data/offerscan.sqlite. {AYUDA_ESQUEMA}")
    if not ruta.is_file():
        raise ErrorImportar(f"No encuentro «{ruta}». {AYUDA_ESQUEMA}")
    return ruta


def _es_sqlite(ruta: Path) -> bool:
    try:
        with ruta.open("rb") as f:
            return f.read(16) == b"SQLite format 3\x00"
    except OSError:
        return False


def _abrir_solo_lectura(ruta: Path) -> sqlite3.Connection:
    try:
        return sqlite3.connect(ruta.resolve().as_uri() + "?mode=ro", uri=True)
    except sqlite3.Error as exc:
        raise ErrorImportar(f"No puedo abrir la base de datos «{ruta.name}» ({exc}). {AYUDA_ESQUEMA}") from None


def _comprobar_esquema(con: sqlite3.Connection, ruta: Path) -> None:
    try:
        for tabla, columnas in TABLAS.items():
            existentes = {fila[1] for fila in con.execute(f"PRAGMA table_info({tabla})")}
            if not columnas <= existentes:
                raise ErrorImportar(f"«{ruta.name}» no tiene el formato de offerscan que conozco (falta la tabla «{tabla}» o alguna de sus columnas). "
                                    + AYUDA_ESQUEMA)
    except sqlite3.DatabaseError:
        raise ErrorImportar(f"«{ruta.name}» no es una base de datos de offerscan. {AYUDA_ESQUEMA}") from None


def _candidatas(con: sqlite3.Connection) -> List[Dict[str, Any]]:
    """Ofertas evaluadas con un encaje «top» o «review»: una por oferta y perfil, con su puntuación."""
    salida: List[Dict[str, Any]] = []
    try:
        cursor = con.execute("SELECT o.id, o.data, m.junior_slug, m.data FROM offers o JOIN matches m ON m.offer_id = o.id WHERE o.status = 'evaluated'")
        for id_oferta, datos_oferta, perfil, datos_match in cursor:
            m, o = _json(datos_match), _json(datos_oferta)
            if m.get("bucket") in BUCKETS and o:
                salida.append({"id": id_oferta, "perfil": str(perfil), "oferta": o, "puntuacion": _numero(m.get("final_score")) or 0.0,
                               "bucket": m.get("bucket")})
    except sqlite3.DatabaseError as exc:
        raise ErrorImportar(f"No he podido leer las ofertas de la base de datos ({exc}). {AYUDA_ESQUEMA}") from None
    return salida


def perfiles(ruta: Path) -> List[str]:
    """Perfiles (`junior_slug`) con ofertas «top» o «review» en la base de datos, o [] si es un informe."""
    ruta = _resolver(ruta)
    if not _es_sqlite(ruta):
        return []
    con = _abrir_solo_lectura(ruta)
    try:
        _comprobar_esquema(con, ruta)
        return sorted({c["perfil"] for c in _candidatas(con)})
    finally:
        con.close()


def _euros(valor: float) -> str:
    return f"{int(round(valor)):,}".replace(",", ".")


def _salario(o: Dict[str, Any]) -> str:
    bajo, alto = _numero(o.get("salary_min")), _numero(o.get("salary_max"))
    moneda = str(o.get("salary_currency") or "EUR").upper()
    simbolo = "€" if moneda == "EUR" else moneda
    if bajo and alto and bajo != alto:
        return f"{_euros(bajo)} - {_euros(alto)} {simbolo}"
    if bajo or alto:
        return f"{_euros(bajo or alto or 0)} {simbolo}"
    return ""


def texto_de_oferta(o: Dict[str, Any]) -> str:
    """El `.txt` de una oferta: título, empresa, ubicación, salario, enlace y descripción."""
    cabecera = [str(o.get("title") or "Oferta").strip()]
    for etiqueta, valor in (("Empresa", o.get("company")), ("Ubicación", o.get("location")), ("Modalidad", o.get("work_mode")),
                            ("Salario", _salario(o)), ("Contrato", o.get("contract_type")), ("Enlace", o.get("url"))):
        if valor:
            cabecera.append(f"{etiqueta}: {str(valor).strip()}")
    return "\n".join(cabecera) + "\n\n" + str(o.get("description_md") or "").strip() + "\n"


def _urls_guardadas(carpeta_ofertas: Path) -> Dict[str, Path]:
    salida: Dict[str, Path] = {}
    for p in sorted(carpeta_ofertas.glob("*.txt")) if carpeta_ofertas.is_dir() else []:
        try:
            cabecera = p.read_text(encoding="utf-8", errors="replace")[:3000]
        except OSError:
            continue
        m = re.search(r"^Enlace:\s*(\S+)", cabecera, re.M)
        if m:
            salida[_clave_url(m.group(1))] = p
    return salida


def _nombre_libre(carpeta: Path, base: str) -> Path:
    ruta, n = carpeta / f"{base}.txt", 2
    while ruta.exists():
        ruta = carpeta / f"{base}-{n}.txt"
        n += 1
    return ruta


# ---------------------------------------------------------------------------
def _filas_de_informe(ruta: Path) -> List[Dict[str, Any]]:
    try:
        texto = ruta.read_bytes().decode("utf-8-sig", errors="replace")
    except OSError as exc:
        raise ErrorImportar(f"No puedo leer «{ruta}» ({exc.strerror or exc}).") from None
    filas: List[Dict[str, Any]] = []
    if ruta.suffix.lower() == ".csv":
        # Sin bytes nulos: el csv de Python 3.9 y 3.10 se para en ellos («line contains NUL»).
        filas = [dict(f) for f in csv.DictReader(texto.replace("\x00", "").splitlines())]
    else:
        for numero, linea in enumerate(texto.splitlines(), 1):
            if not linea.strip():
                continue
            try:
                fila = json.loads(linea)
            except ValueError:
                raise ErrorImportar(f"La línea {numero} de «{ruta.name}» no es JSON. {AYUDA_ESQUEMA}") from None
            if not isinstance(fila, dict):
                raise ErrorImportar(f"La línea {numero} de «{ruta.name}» no es una oferta. {AYUDA_ESQUEMA}")
            filas.append(fila)
    if not filas or not CAMPOS_INFORME <= set(filas[0]):
        raise ErrorImportar(f"«{ruta.name}» no tiene el formato del informe de offerscan (necesito al menos title, company y url). {AYUDA_ESQUEMA}")
    return filas


def _importar_informe(ruta: Path, tabla: Tabla, hoy: date, maximo: int) -> Dict[str, Any]:
    filas = [f for f in _filas_de_informe(ruta) if not f.get("bucket") or f.get("bucket") in BUCKETS]
    filas.sort(key=lambda f: -(_numero(f.get("final_score")) or 0.0))
    existentes = {_clave_url(f.get("enlace")) for f in tabla.filas if f.get("enlace")}
    nuevas = repetidas = 0
    for f in filas[:maximo]:
        url = str(f.get("url") or "").strip()
        if not url or not str(f.get("company") or "").strip():
            continue
        if _clave_url(url) in existentes:
            repetidas += 1
            continue
        existentes.add(_clave_url(url))
        nueva_fila(tabla, str(f["company"]), hoy, "por-enviar", puesto=str(f.get("title") or ""), tipo=TIPO, canal=CANAL, enlace=url,
                   notas=f"Importada del informe de offerscan (encaje {f.get('final_score') or '—'})")
        nuevas += 1
    return {"origen": "informe", "perfil": "", "ofertas": 0, "filas": nuevas, "repetidas": repetidas, "archivos": [],
            "avisos": ["El informe de offerscan no trae la descripción de las ofertas, así que solo he creado las filas del seguimiento. "
                       "Para guardar también el texto de cada oferta, importa la base de datos data/offerscan.sqlite."]}


def _importar_base(ruta: Path, carpeta_ofertas: Path, tabla: Tabla, hoy: date, junior: Optional[str], maximo: int) -> Dict[str, Any]:
    con = _abrir_solo_lectura(ruta)
    try:
        _comprobar_esquema(con, ruta)
        candidatas = _candidatas(con)
    finally:
        con.close()
    disponibles = sorted({c["perfil"] for c in candidatas})
    if junior:
        elegido = next((p for p in disponibles if p.lower() == junior.strip().lower()), None)
        if elegido is None:
            raise ErrorImportar(f"En la base de datos no hay ofertas para el perfil «{junior}». Perfiles con ofertas: {', '.join(disponibles) or 'ninguno'}.")
    elif len(disponibles) > 1:
        raise ErrorImportar("La base de datos tiene varios perfiles: " + ", ".join(disponibles) + ". Elige uno con --junior PERFIL.")
    else:
        elegido = disponibles[0] if disponibles else ""
    seleccion = sorted((c for c in candidatas if c["perfil"] == elegido), key=lambda c: (-c["puntuacion"], str(c["id"])))
    guardadas = _urls_guardadas(carpeta_ofertas)
    en_tabla = {_clave_url(f.get("enlace")) for f in tabla.filas if f.get("enlace")}
    archivos: List[str] = []
    filas = repetidas = 0
    vistas = set()
    for c in seleccion[:maximo]:
        o = c["oferta"]
        url = str(o.get("url") or "").strip() or f"offerscan:{c['id']}"
        clave = _clave_url(url)
        if clave in vistas:
            continue
        vistas.add(clave)
        falta_txt, falta_fila = clave not in guardadas, clave not in en_tabla
        if not falta_txt and not falta_fila:
            repetidas += 1
            continue
        if falta_txt:
            carpeta_ofertas.mkdir(parents=True, exist_ok=True)
            destino = _nombre_libre(carpeta_ofertas, _slug(f"{o.get('company') or ''} {o.get('title') or ''}"))
            destino.write_text(texto_de_oferta({**o, "url": url}), encoding="utf-8")
            archivos.append(destino.name)
        if falta_fila:
            nueva_fila(tabla, str(o.get("company") or "Sin nombre"), hoy, "por-enviar", puesto=str(o.get("title") or ""), tipo=TIPO, canal=CANAL,
                       enlace=url, notas=f"Importada de offerscan (encaje {c['puntuacion']:g}, {c['bucket']})")
            filas += 1
    avisos = [] if seleccion else ["No hay ofertas evaluadas con encaje «top» o «review» en esa base de datos."]
    return {"origen": "base de datos", "perfil": elegido, "ofertas": len(archivos), "filas": filas, "repetidas": repetidas, "archivos": archivos,
            "avisos": avisos}


def importar(ruta: Path, carpeta_ofertas: Path, tabla: Tabla, hoy: date, junior: Optional[str] = None, maximo: int = MAX_POR_DEFECTO) -> Dict[str, Any]:
    """Importa ofertas de la base de datos de offerscan o de su informe. Cambia `tabla` (quien llama la guarda) y escribe los `.txt`."""
    ruta = _resolver(ruta)
    maximo = max(1, int(maximo))
    if _es_sqlite(ruta):
        return _importar_base(ruta, carpeta_ofertas, tabla, hoy, junior, maximo)
    if ruta.suffix.lower() in (".jsonl", ".json", ".csv"):
        return _importar_informe(ruta, tabla, hoy, maximo)
    raise ErrorImportar(f"No sé qué es «{ruta.name}». {AYUDA_ESQUEMA}")
