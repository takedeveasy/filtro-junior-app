"""Lectura del CV (PDF, Word o texto) y de la oferta. Todo ocurre en tu ordenador: nada se sube a ningún sitio."""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ...nucleo import datos

FALTA_LECTOR_PDF = (
    "Para leer un PDF necesito uno de estos lectores y no encuentro ninguno:\n"
    "  pdftotext (poppler)\n"
    "    Windows:  winget install --id oschwartz10612.Poppler   (o: scoop install poppler)\n"
    "    macOS:    brew install poppler\n"
    "    Linux:    sudo apt install poppler-utils\n"
    "  pypdf (librería de Python, en cualquier sistema)\n"
    "    pip install pypdf\n"
    "También puedes guardar el CV como .docx o .txt y pasarlo así."
)


FALTA_LECTOR_PDF_PANEL = ("Este equipo no puede leer PDF. Guarda tu CV como Word (.docx) o como texto (.txt) y súbelo otra vez; "
                          "o pide que instalen un lector de PDF.")


class ErrorCV(RuntimeError):
    """Algo impide leer el CV o la oferta; el mensaje dice qué y cómo resolverlo."""


class ErrorCVDanado(ErrorCV):
    """El archivo del CV está dañado (no es que falte el lector): subirlo otra vez tal cual no lo arregla."""


logging.getLogger("pypdf").setLevel(logging.ERROR)      # un PDF dañado ya da su propio mensaje claro; sus avisos internos («EOF marker not found») solo asustan


@dataclass
class Documento:
    texto: str
    paginas: Optional[int]        # None si no se puede saber (texto plano)
    formato: str                  # pdf, docx, txt
    texto_maquetado: str = ""     # texto con la disposición de la página (solo PDF leído con pdftotext)
    tabla: bool = False           # el .docx coloca el contenido con tablas
    columnas: bool = False        # el .docx declara varias columnas
    avisos: List[str] = field(default_factory=list)  # límites de la lectura que el usuario debe saber
    ocultos: List[str] = field(default_factory=list)  # texto que el lector humano no ve (solo .docx): blanco, oculto o diminuto
    foto: bool = False            # hay una imagen con forma y tamaño de foto de carné (no un icono)


def _parece_foto(ancho: float, alto: float, minimo: float) -> bool:
    cfg = datos.ats()["foto"]
    return ancho >= minimo and alto > 0 and cfg["proporcion_min"] <= alto / ancho <= cfg["proporcion_max"]


def foto_en_docx(xml: str) -> bool:
    """Una imagen del cuerpo del .docx de al menos 1,5 cm de ancho y forma de retrato o cuadrada (los iconos son más pequeños)."""
    minimo = float(datos.ats()["foto"]["min_ancho_emu"])
    return any(_parece_foto(float(cx), float(cy), minimo) for cx, cy in re.findall(r'<wp:extent cx="(\d+)" cy="(\d+)"', xml))


def foto_en_pdf(lector) -> bool:
    """Una imagen de la primera página con tamaño y forma de foto (por píxeles: el PDF no siempre dice cuánto ocupa)."""
    minimo = float(datos.ats()["foto"]["min_pixeles"])
    try:
        recursos = lector.pages[0].get("/Resources") or {}
        xobjetos = recursos.get_object().get("/XObject") or {}
        for valor in xobjetos.get_object().values():
            imagen = valor.get_object()
            if imagen.get("/Subtype") == "/Image" and _parece_foto(float(imagen.get("/Width", 0)), float(imagen.get("/Height", 0)), minimo):
                return True
    except Exception:  # un PDF raro no debe impedir revisar el CV: sin foto detectada
        return False
    return False


def _version_pdftotext() -> Optional[str]:
    """La versión que dice `pdftotext -v` (la escribe por stderr), o `None` si no se puede saber."""
    try:
        salida = subprocess.run(["pdftotext", "-v"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"version\s+(\d+(?:\.\d+)*)", (salida.stderr or "") + (salida.stdout or ""))
    return m.group(1) if m else None


def _pdftotext_antiguo() -> Optional[str]:
    """La versión de `pdftotext` si es anterior a la mínima de `datos/ats.json`; `None` si es reciente, no está o no se sabe."""
    if not shutil.which("pdftotext"):
        return None
    version = _version_pdftotext()
    minima = int(datos.ats()["pdftotext"]["version_minima"])
    return version if version and int(version.split(".")[0]) < minima else None


def _pdf_con_pdftotext(ruta: Path) -> Optional[Documento]:
    if not shutil.which("pdftotext"):
        return None
    try:
        plano = subprocess.run(["pdftotext", "-enc", "UTF-8", str(ruta), "-"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=60).stdout or ""
        maquetado = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", str(ruta), "-"], capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=60).stdout or ""
    except (OSError, subprocess.SubprocessError):
        return None
    paginas = None
    if shutil.which("pdfinfo"):
        info = subprocess.run(["pdfinfo", str(ruta)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=60).stdout or ""
        m = re.search(r"^Pages:\s+(\d+)", info, re.M)
        paginas = int(m.group(1)) if m else None
    if paginas is None:
        paginas = plano.count("\f") + (0 if plano.endswith("\f") else 1) if plano else None
    ocultos: List[str] = []
    foto = False
    try:
        from pypdf import PdfReader
        lector = PdfReader(str(ruta))
        ocultos = texto_oculto_pdf(lector)
        foto = foto_en_pdf(lector)
    except Exception:  # sin pypdf o con un PDF que pypdf no entiende: pdftotext ya ha leído el texto
        pass
    return Documento(plano.replace("\f", "\n"), paginas, "pdf", maquetado.replace("\f", "\n"), ocultos=ocultos, foto=foto)


def _pdf_con_pypdf(ruta: Path) -> Optional[Documento]:
    """Lee el PDF con pypdf (incluido en el ejecutable; opcional con pip). Su modo *layout* da la disposición para detectar columnas."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return None
    try:
        lector = PdfReader(str(ruta))
        texto = "\n".join((pagina.extract_text() or "") for pagina in lector.pages)
        try:
            maquetado = "\n".join((pagina.extract_text(extraction_mode="layout") or "") for pagina in lector.pages)
        except TypeError:  # pypdf antiguo, sin modo layout: se aproxima con el texto plano
            maquetado = texto
    except Exception as exc:  # pypdf lanza muchos tipos distintos con PDF dañados
        raise ErrorCVDanado("El PDF está dañado. Ábrelo y guárdalo de nuevo desde tu editor (o expórtalo otra vez a PDF).") from exc
    try:
        ocultos = texto_oculto_pdf(lector)
    except Exception:  # un contenido raro no debe impedir revisar el resto del CV
        ocultos = []
    return Documento(texto, len(lector.pages), "pdf", maquetado, ocultos=ocultos, foto=foto_en_pdf(lector))


# ---------------------------------------------------------------------------
# Texto que quien lee no ve en un PDF: en blanco sobre fondo blanco, invisible (modo 3) o diminuto
MAX_PAGINAS_OCULTO = 4
TEXTO_MUESTRA = ("Tj", "TJ", "'", '"')
RELLENOS = ("f", "F", "f*", "B", "B*", "b", "b*")


def _escala(m: List[float]) -> float:
    return abs(m[0] * m[3] - m[1] * m[2]) ** 0.5


def _punto(cm: List[float], x: float, y: float) -> Tuple[float, float]:
    return x * cm[0] + y * cm[2] + cm[4], x * cm[1] + y * cm[3] + cm[5]


def _rectangulo(cm: List[float], x: float, y: float, ancho: float, alto: float) -> Tuple[float, float, float, float]:
    esquinas = [_punto(cm, x + dx, y + dy) for dx in (0, ancho) for dy in (0, alto)]
    xs, ys = [e[0] for e in esquinas], [e[1] for e in esquinas]
    return min(xs), min(ys), max(xs), max(ys)


def _es_blanco(valores: List[float]) -> bool:
    """Un color de relleno casi blanco en gris (1 valor), RGB (3) o CMYK (4)."""
    if len(valores) in (1, 3):
        return all(v >= 0.94 for v in valores)
    if len(valores) == 4:
        return all(v <= 0.06 for v in valores)
    return False


def texto_oculto_pdf(lector, minimo_pt: float = 4) -> List[str]:
    """Fragmentos de un PDF que no se ven: blancos fuera de cualquier fondo de color o imagen, invisibles o de menos de `minimo_pt`.

    Conservador a propósito (quitarlo da una alerta crítica): el texto blanco sobre una barra lateral de color, el texto invisible
    sobre una imagen (el OCR de un CV escaneado) y los trozos con partes visibles y ocultas mezcladas no se marcan.
    """
    salida: List[str] = []
    for pagina in list(lector.pages)[:MAX_PAGINAS_OCULTO]:
        estado = {"blanco": False, "modo": 0, "tam": 12.0}
        pila: List[Dict[str, Any]] = []
        ruta: List[Tuple[float, float, float, float]] = []
        fondos: List[Tuple[float, float, float, float]] = []
        imagenes: List[Tuple[float, float, float, float]] = []
        pendientes: List[str] = []   # el motivo (o "") de cada texto pintado desde el último que entregó pypdf

        def dentro(x: float, y: float, zonas: List[Tuple[float, float, float, float]]) -> bool:
            return any(a - 1 <= x <= c + 1 and b - 1 <= y <= d + 1 for a, b, c, d in zonas)

        def antes(op: bytes, args: List[Any], cm: List[float], tm: List[float]) -> None:
            nombre = op.decode("latin-1")
            if nombre == "q":
                pila.append(dict(estado))
            elif nombre == "Q" and pila:
                estado.update(pila.pop())
            elif nombre in ("g", "rg", "k", "sc", "scn"):
                valores = [float(a) for a in args if isinstance(a, (int, float))]
                estado["blanco"] = _es_blanco(valores)
            elif nombre == "Tr" and args:
                estado["modo"] = int(args[0])
            elif nombre == "Tf" and len(args) >= 2:
                estado["tam"] = float(args[1])
            elif nombre == "re" and len(args) == 4:
                ruta.append(_rectangulo(cm, *(float(a) for a in args)))
            elif nombre in RELLENOS:
                if not estado["blanco"]:
                    fondos.extend(ruta)
                ruta.clear()
            elif nombre in ("n", "S", "s", "W", "W*"):
                ruta.clear()
            elif nombre == "Do":
                imagenes.append(_rectangulo(cm, 0, 0, 1, 1))
            elif nombre in TEXTO_MUESTRA:
                x, y = _punto(cm, tm[4], tm[5])
                tam = estado["tam"] * _escala(tm) * _escala(cm)
                motivo = ""
                if estado["modo"] in (3, 7):
                    motivo = "" if dentro(x, y, imagenes) else "texto invisible"
                elif 0 < tam < minimo_pt:
                    motivo = f"letra de {tam:.1f} pt".replace(".0 ", " ")
                elif estado["blanco"] and not dentro(x, y, fondos + imagenes):
                    motivo = "texto en blanco"
                pendientes.append(motivo)

        def texto(t: str, cm: List[float], tm: List[float], fuente: Any, tam: float) -> None:
            limpio = re.sub(r"\s+", " ", t).strip()
            if not limpio:
                return
            motivos = set(pendientes)
            pendientes.clear()
            if len(motivos) == 1 and "" not in motivos and len(re.sub(r"\W", "", limpio)) >= 3:
                salida.append(f"{motivos.pop()}: «{limpio[:70]}»")

        pagina.extract_text(visitor_operand_before=antes, visitor_text=texto)
    return salida[:20]


def _desescapar(s: str) -> str:
    return s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'").replace("&amp;", "&")


def _color_claro(valor: str) -> bool:
    """Un color hexadecimal casi blanco (cada canal por encima de 0xF0)."""
    return len(valor) == 6 and all(int(valor[i:i + 2], 16) >= 0xF0 for i in (0, 2, 4))


def _fondo_oscuro(propiedades: str) -> bool:
    """¿El párrafo o la celda tienen un relleno que no es blanco? Entonces el texto claro sí se ve."""
    for relleno in re.findall(r'<w:shd\b[^>]*w:fill="([0-9A-Fa-f]{6})"', propiedades):
        if not _color_claro(relleno):
            return True
    return bool(re.search(r'<w:highlight\s+w:val="(?!white|none)', propiedades, re.I))


def _ocultos_de(fragmento: str, fondo_oscuro: bool) -> List[str]:
    salida: List[str] = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", fragmento, re.S):
        ppr = re.search(r"<w:pPr>.*?</w:pPr>", p, re.S)
        fondo = fondo_oscuro or bool(ppr and _fondo_oscuro(ppr.group(0)))
        for run in re.findall(r"<w:r[ >].*?</w:r>", p, re.S):
            texto = _desescapar("".join(re.findall(r"<w:t(?: [^>]*)?>(.*?)</w:t>", run, re.S))).strip()
            if not texto:
                continue
            rpr = re.search(r"<w:rPr>.*?</w:rPr>", run, re.S)
            props = rpr.group(0) if rpr else ""
            motivo = ""
            if re.search(r"<w:vanish\s*/>|<w:vanish\s+w:val=\"(?:1|true|on)\"", props, re.I):
                motivo = "texto oculto"
            else:
                tam = re.search(r'<w:sz\s+w:val="(\d+)"', props)
                color = re.search(r'<w:color\s+[^>]*w:val="([0-9A-Fa-f]{6})"', props)
                if tam and int(tam.group(1)) < 8:
                    motivo = f"letra de {int(tam.group(1)) / 2:g} pt"
                elif color and _color_claro(color.group(1)) and not fondo and not _fondo_oscuro(props):
                    motivo = "texto en blanco"
            if motivo:
                salida.append(f"{motivo}: «{texto[:70]}»")
    return salida


def texto_oculto_docx(xml: str) -> List[str]:
    """Fragmentos de un .docx que el lector humano no ve: en blanco sobre fondo blanco, ocultos (`w:vanish`) o de menos de 4 pt."""
    salida: List[str] = []
    for celda in re.findall(r"<w:tc>.*?</w:tc>", xml, re.S):
        tcpr = re.search(r"<w:tcPr>.*?</w:tcPr>", celda, re.S)
        salida += _ocultos_de(celda, bool(tcpr and _fondo_oscuro(tcpr.group(0))))
    salida += _ocultos_de(re.sub(r"<w:tc>.*?</w:tc>", "", xml, flags=re.S), False)
    return salida


def _docx(ruta: Path) -> Documento:
    try:
        with zipfile.ZipFile(ruta) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="replace")
            app = z.read("docProps/app.xml").decode("utf-8", errors="replace") if "docProps/app.xml" in z.namelist() else ""
    except (zipfile.BadZipFile, KeyError, OSError) as exc:
        raise ErrorCVDanado("El .docx no se puede abrir. Guárdalo de nuevo desde Word o Google Docs.") from exc
    parrafos = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        trozos = re.findall(r"<w:t(?: [^>]*)?>(.*?)</w:t>", p, re.S)
        linea = "".join(trozos)
        if "<w:numPr>" in p and linea:
            linea = "• " + linea
        parrafos.append(_desescapar(linea))
    m = re.search(r"<Pages>(\d+)</Pages>", app)
    return Documento(
        "\n".join(parrafos), int(m.group(1)) if m else None, "docx",
        tabla="<w:tbl>" in xml or "<w:tbl " in xml, columnas=bool(re.search(r'<w:cols [^>]*w:num="[2-9]"', xml)),
        ocultos=texto_oculto_docx(xml), foto=foto_en_docx(xml),
    )


def leer(ruta: Path) -> Documento:
    """Lee un CV en .pdf, .docx, .txt o .md."""
    if not ruta.is_file():
        raise ErrorCV(f"No encuentro el archivo «{ruta}».")
    ext = ruta.suffix.lower()
    if ext == ".pdf":
        antiguo = _pdftotext_antiguo()
        doc = _pdf_con_pypdf(ruta) if antiguo else None      # un pdftotext viejo lee mal columnas y acentos: pypdf, si está, lo hace mejor
        if doc is None:
            doc = _pdf_con_pdftotext(ruta)
            if doc is not None and antiguo:
                doc.avisos.append(datos.ats()["pdftotext"]["aviso"].format(version=antiguo))
            doc = doc or _pdf_con_pypdf(ruta)
        if doc is None:
            raise ErrorCV(FALTA_LECTOR_PDF)
        return doc
    if ext == ".docx":
        return _docx(ruta)
    if ext in (".txt", ".md"):
        return Documento(ruta.read_text(encoding="utf-8", errors="replace"), None, "txt")
    raise ErrorCV("Formatos admitidos: .pdf, .docx, .txt o .md.")


def comprobar_legible(ruta: Path) -> Documento:
    """Como `leer`, pero también levanta `ErrorCVDanado` con un PDF roto: pdftotext lo perdona y devuelve texto vacío, y pypdf distingue un PDF roto de uno escaneado."""
    doc = leer(ruta)
    if ruta.suffix.lower() == ".pdf" and not doc.texto.strip():
        _pdf_con_pypdf(ruta)
    return doc


def leer_oferta_pasada(fuente: str) -> str:
    """La oferta que pasas con --oferta: como `leer_oferta`, pero un archivo vacío es un error y no una oferta que «no pide nada» (F6).
    El plan sigue leyendo las de ofertas/ con `leer_oferta`, para no cambiar sus notas."""
    texto = leer_oferta(fuente)
    if not texto.strip():
        raise ErrorCV(f"La oferta «{Path(fuente).name}» está vacía. Copia en ella el texto completo del anuncio.")
    return texto


def leer_oferta(fuente: str) -> str:
    """Texto de la oferta: la ruta de un archivo de texto o el texto pegado directamente."""
    p = Path(fuente).expanduser()
    if p.is_file():
        return p.read_text(encoding="utf-8-sig", errors="replace")      # sin el BOM que mete el Bloc de notas: no se cuela en el título
    es_ruta ="\n" not in fuente and bool(re.search(r"\.(?:txt|md)$", fuente.strip(), re.I) or re.fullmatch(r"\S*[\\/]\S*", fuente.strip()))
    if (len(fuente) > 40 or len(fuente.split()) >= 3) and not es_ruta:      # texto pegado directamente («Junior Java Spring» también lo es; «oferta.txt» o «a/b» no)
        return fuente
    raise ErrorCV(f"No encuentro la oferta «{fuente}». Guarda el texto de la oferta en un .txt y pasa su ruta.")
