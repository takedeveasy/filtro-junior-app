"""§4 El paquete."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest
from conftest import DIR_EXE, RAIZ, REPO, SALIDA, evidencia

PROHIBIDAS_05 = ("capítulo", "capitulo", "junior aumentado", "ebook")
# Las palabras de E2E-06 (nombres internos) no se versionan: una por línea en tests_e2e/palabras-prohibidas.txt.
ARCHIVO_PROHIBIDAS_06 = Path(__file__).resolve().parent / "palabras-prohibidas.txt"
TEXTOS = {".txt", ".md", ".tex", ".json", ".js", ".css", ".html", ".svg", ".xml", ".csv", ".py", ".yml", ".yaml"}


def test_e2e_01_tamano_zip():
    """Tamaño de dist\\FiltroJunior-0.8.0-windows.zip < 40 MB."""
    z = REPO / "dist" / "FiltroJunior-0.8.0-windows.zip"
    assert z.is_file(), f"No existe {z}"
    mb = z.stat().st_size / (1024 * 1024)
    evidencia("E2E-01", f"{z} = {mb:.2f} MB")
    assert mb < 40, f"El zip pesa {mb:.2f} MB (límite 40)"


def test_e2e_02_contenido():
    """Contenido de $RAIZ\\FiltroJunior\\."""
    esperados = ["FiltroJunior.exe", "LEEME.txt"]
    for n in esperados:
        assert (DIR_EXE / n).exists(), f"Falta {n}"
    assert (DIR_EXE / "plantillas").is_dir()
    assert (DIR_EXE / "mi-candidatura").is_dir()
    resto = [p.name for p in (DIR_EXE / "mi-candidatura").iterdir()]
    assert resto == [], f"mi-candidatura no está vacía: {resto}"
    assert (DIR_EXE / "_internal").is_dir()


def test_e2e_04_plantillas():
    """plantillas con docx, pdf, tex, linkedin.md, mensajes.md (## 1. … ## 12.)."""
    p = DIR_EXE / "plantillas"
    nombres = [x.name for x in p.iterdir() if x.is_file()]
    assert any(n.endswith(".docx") for n in nombres)
    assert any(n.endswith(".pdf") for n in nombres)
    assert any(n.endswith(".tex") for n in nombres)
    assert "linkedin.md" in nombres
    assert "mensajes.md" in nombres
    texto = (p / "mensajes.md").read_text(encoding="utf-8")
    for i in range(1, 13):
        assert f"## {i}." in texto, f"Falta ## {i}. en mensajes.md"


def _iter_archivos(raiz: Path):
    for p in raiz.rglob("*"):
        if p.is_file() and ":Zone.Identifier" not in str(p):
            yield p


def test_e2e_05_sin_capitulo():
    """Ningún LEEME/md/tex/json de _internal contiene capítulo, Junior Aumentado ni ebook."""
    hits = []
    candidatos = [DIR_EXE / "LEEME.txt"]
    candidatos += list((DIR_EXE / "plantillas").glob("*.md"))
    candidatos += list((DIR_EXE / "plantillas").glob("*.tex"))
    candidatos += list((DIR_EXE / "_internal").rglob("*.json"))
    for p in candidatos:
        if not p.is_file():
            continue
        try:
            t = p.read_text(encoding="utf-8", errors="ignore").lower()
        except Exception:
            continue
        for pal in PROHIBIDAS_05:
            if re.search(rf"(?<!\w){re.escape(pal)}(?!\w)", t):      # «ebook» no es «notebook»
                hits.append(f"{p.relative_to(DIR_EXE)}: {pal}")
    evidencia("E2E-05", "\n".join(hits) or "sin coincidencias")
    assert not hits, "Coincidencias prohibidas:\n" + "\n".join(hits)


def _prohibidas_06() -> list:
    if not ARCHIVO_PROHIBIDAS_06.is_file():
        return []
    return [ln.strip().lower() for ln in ARCHIVO_PROHIBIDAS_06.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]


def test_e2e_06_sin_nombres_internos():
    """Sin los nombres internos de palabras-prohibidas.txt, salvo el diccionario de tecnologías y el patrón de claves sk-ant-."""
    prohibidas = _prohibidas_06()
    if not prohibidas:
        pytest.skip("no hay tests_e2e/palabras-prohibidas.txt (no se versiona): crea uno con una palabra por línea")
    hits = []
    for p in _iter_archivos(DIR_EXE):
        if p.suffix.lower() in {".dll", ".pyd", ".exe", ".woff2", ".png", ".jpg", ".zip", ".pyc"}:
            continue
        if p.stat().st_size > 5_000_000:
            continue
        try:
            crudo = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        bajo = crudo.lower()
        rel = str(p.relative_to(DIR_EXE)).replace("\\", "/")
        for pal in prohibidas:
            if pal not in bajo:
                continue
            # Excepciones: el diccionario de tecnologías (herramientas de IA) y el patrón que detecta claves sk-ant-.
            if "tecnologias.json" in rel or ("sk-ant-" in crudo and rel.endswith((".py", ".json"))):
                continue
            hits.append(f"{rel}: {pal}")
    evidencia("E2E-06", "\n".join(hits) or "sin coincidencias")
    assert not hits, "Coincidencias prohibidas:\n" + "\n".join(hits)


def test_e2e_07_leeme():
    """LEEME.txt tiene los 3 pasos y explica SmartScreen (Más información → Ejecutar de todas formas)."""
    t = (DIR_EXE / "LEEME.txt").read_text(encoding="utf-8")
    assert "1." in t and "2." in t and "3." in t
    bajo = t.lower()
    assert "más información" in bajo or "mas informacion" in bajo
    assert "ejecutar de todas formas" in bajo
    assert "smartscreen" in bajo or "windows protegió" in bajo or "windows protegio" in bajo


def test_e2e_08_defender():
    """Microsoft Defender escanea la carpeta sin amenazas."""
    mp = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Windows Defender" / "MpCmdRun.exe"
    av = _antivirus()
    if not mp.is_file():
        pytest.skip(f"Defender no está en esta máquina. Antivirus: {av}")
    if av and "defender" not in av.lower() and "windows" not in av.lower():
        pytest.skip(f"Defender no es el antivirus activo ({av})")
    cmd = [str(mp), "-Scan", "-ScanType", "3", "-File", str(DIR_EXE), "-DisableRemediation"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    salida = (r.stdout or "") + "\n" + (r.stderr or "")
    (SALIDA / "defender.txt").write_text(salida, encoding="utf-8")
    evidencia("E2E-08", f"código {r.returncode}\n{salida[-3000:]}")
    assert r.returncode == 0, f"Defender código {r.returncode}: {salida[-1500:]}"
    try:
        det = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-MpThreatDetection | Select-Object -Property * | Out-String -Width 200"],
            capture_output=True, text=True, timeout=30,
        )
        if str(RAIZ) in (det.stdout or ""):
            raise AssertionError("Get-MpThreatDetection menciona la carpeta de prueba:\n" + det.stdout[-1500:])
    except FileNotFoundError:
        pass


def _antivirus() -> str:
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct | "
         "Select-Object -ExpandProperty displayName"],
        capture_output=True, text=True, timeout=20,
    )
    return (r.stdout or "").strip()
