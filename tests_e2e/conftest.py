"""Preparación del arnés: $RAIZ, PATH limpio, datos de prueba, informe final."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

HARNESS = Path(__file__).resolve().parent
REPO = HARNESS.parent
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(REPO / "tests"))

from util_exe import PATH_LIMPIO, matar_lanzados  # noqa: E402

RAIZ = Path(os.environ["USERPROFILE"]) / "Descargas Prueba" / "Filtro Júnior E2E"
DIR_EXE = RAIZ / "FiltroJunior"
DIR_DATOS = RAIZ / "datos"
DIR_SALIDA_RAIZ = RAIZ / "salida"
SALIDA = HARNESS / "salida"
CAPTURAS_1280 = SALIDA / "capturas" / "1280"
CAPTURAS_360 = SALIDA / "capturas" / "360"
REGISTROS = SALIDA / "registros"
TOKEN_FALSO = "ghp_PRUEBAE2E0000000000000000000000000000"
ZIP_WINDOWS = REPO / "dist" / "FiltroJunior-0.8.0-windows.zip"

TEXTOS_DISTINTOS: list[str] = []
RESULTADOS: dict[str, dict] = {}
MAQUINA: dict[str, str] = {}
EVIDENCIAS: dict[str, list[str]] = {}
PANEL_RECORRIDO = None
PANEL_SEG = None
PAGINA_RECORRIDO = None
PW_RECORRIDO = None

OFERTAS_ELEGIDAS = [
    "01-producto-java.txt",
    "02-consultora-fullstack.txt",
    "03-startup-react-node.txt",
    "04-practicas-daw.txt",
    "05-remoto-python.txt",
    "06-junior-con-experiencia.txt",
]


def anotar_texto_distinto(plan: str, real: str) -> None:
    TEXTOS_DISTINTOS.append(f"plan: «{plan}» → app: «{real}»")


def evidencia(eid: str, texto: str) -> None:
    seguro = re.sub(r"[^A-Za-z0-9._-]+", "_", str(eid))[:80] or "evidencia"
    EVIDENCIAS.setdefault(eid, []).append(texto)
    REGISTROS.mkdir(parents=True, exist_ok=True)
    try:
        (REGISTROS / f"{seguro}.txt").write_text("\n".join(EVIDENCIAS[eid]), encoding="utf-8")
    except OSError:
        (REGISTROS / "evidencia.txt").write_text(texto, encoding="utf-8")


def _marcar_internet(ruta: Path) -> None:
    zona = Path(str(ruta) + ":Zone.Identifier")
    zona.write_text("[ZoneTransfer]\r\nZoneId=3\r\n", encoding="utf-8")


def _where(comando: str) -> str:
    r = subprocess.run(
        ["where.exe", comando],
        capture_output=True, text=True,
        env={"PATH": PATH_LIMPIO, "PATHEXT": os.environ.get("PATHEXT", ".EXE;.BAT;.CMD"),
             "SYSTEMROOT": os.environ.get("SYSTEMROOT", r"C:\Windows")},
    )
    return (r.stdout or "").strip()


def _borrar(ruta: Path) -> None:
    """Borra una carpeta aunque lleve `.git`: en Windows sus objetos son de solo lectura y `rmtree` los deja, y el arnés no podía relanzarse."""
    def quitar_solo_lectura(funcion, camino, _info):
        try:
            os.chmod(camino, 0o700)
            funcion(camino)
        except OSError:      # algo sigue abierto: se deja y el arnés lo dirá al crear la carpeta
            pass
    shutil.rmtree(ruta, onerror=quitar_solo_lectura)


def _generar_datos() -> None:
    import fixtures
    DIR_DATOS.mkdir(parents=True, exist_ok=True)
    DIR_SALIDA_RAIZ.mkdir(parents=True, exist_ok=True)
    bueno = DIR_DATOS / "repo-bueno"
    flojo = DIR_DATOS / "repo-flojo"
    if bueno.exists():
        _borrar(bueno)
    if flojo.exists():
        _borrar(flojo)
    bueno.mkdir(parents=True)
    flojo.mkdir(parents=True)
    fixtures.good_repo(bueno)
    fixtures.bad_repo(flojo)

    shutil.copy2(REPO / "plantillas" / "Nombre-Apellido-CV-FP.pdf", DIR_DATOS / "Lucia-Ramos-CV.pdf")
    shutil.copy2(REPO / "plantillas" / "Nombre-Apellido-CV-bootcamp.docx", DIR_DATOS / "cv.docx")
    shutil.copy2(REPO / "plantillas" / "Nombre-Apellido-CV-FP.pdf", DIR_DATOS / "Lucía Núñez CV.pdf")

    ofertas = DIR_DATOS / "ofertas"
    ofertas.mkdir(exist_ok=True)
    for nombre in OFERTAS_ELEGIDAS:
        shutil.copy2(REPO / "tests" / "corpus" / "ofertas" / nombre, ofertas / nombre)
    pocas = DIR_DATOS / "ofertas-4"
    pocas.mkdir(exist_ok=True)
    for nombre in OFERTAS_ELEGIDAS[:4]:
        shutil.copy2(ofertas / nombre, pocas / nombre)

    fixtures.zip_de_export_linkedin(
        DIR_DATOS / "linkedin.zip",
        miembros={"Basic/Connections.csv": "SECRETO_CONTACTOS", "messages/messages.csv": "SECRETO_MENSAJES"},
    )
    fixtures.base_offerscan(DIR_DATOS / "offerscan.sqlite")
    fixtures.informe_offerscan(DIR_DATOS / "offerscan.jsonl", "jsonl")


def _maquina() -> dict[str, str]:
    info = {
        "windows": "",
        "idioma": "",
        "antivirus": "",
        "navegador": "",
    }
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_OperatingSystem | Select-Object -ExpandProperty Caption) + ' ' + "
             "(Get-CimInstance Win32_OperatingSystem | Select-Object -ExpandProperty Version)"],
            capture_output=True, text=True, timeout=30,
        )
        info["windows"] = (r.stdout or "").strip()
    except Exception as exc:
        info["windows"] = f"(no se pudo leer: {exc})"
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-Culture).Name + ' / ' + (Get-WinSystemLocale).Name"],
            capture_output=True, text=True, timeout=15,
        )
        info["idioma"] = (r.stdout or "").strip()
    except Exception:
        info["idioma"] = os.environ.get("LANG", "")
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct | "
             "Select-Object -ExpandProperty displayName"],
            capture_output=True, text=True, timeout=20,
        )
        info["antivirus"] = (r.stdout or "").strip() or "(ninguno)"
    except Exception:
        info["antivirus"] = "(desconocido)"
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\Shell\\Associations\\UrlAssociations\\http\\UserChoice').ProgId"],
            capture_output=True, text=True, timeout=15,
        )
        info["navegador"] = (r.stdout or "").strip()
    except Exception:
        info["navegador"] = "(desconocido)"
    return info


def preparar() -> None:
    SALIDA.mkdir(parents=True, exist_ok=True)
    CAPTURAS_1280.mkdir(parents=True, exist_ok=True)
    CAPTURAS_360.mkdir(parents=True, exist_ok=True)
    REGISTROS.mkdir(parents=True, exist_ok=True)

    if RAIZ.exists():
        _borrar(RAIZ)
    RAIZ.mkdir(parents=True, exist_ok=True)
    for resto in list(RAIZ.iterdir()) if RAIZ.exists() else []:
        if resto.is_dir():
            shutil.rmtree(resto, ignore_errors=True)
        else:
            try:
                resto.unlink()
            except OSError:
                pass

    if not ZIP_WINDOWS.is_file():
        raise FileNotFoundError(f"No existe {ZIP_WINDOWS}. Constrúyelo con scripts/construir.py (fuera de este arnés).")
    zip_c = ZIP_WINDOWS
    destino_zip = RAIZ / zip_c.name
    shutil.copy2(zip_c, destino_zip)
    _marcar_internet(destino_zip)

    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"Expand-Archive -LiteralPath '{destino_zip}' -DestinationPath '{RAIZ}' -Force"],
        capture_output=True, text=True,
    )
    if r.returncode != 0 or not (DIR_EXE / "FiltroJunior.exe").is_file():
        with zipfile.ZipFile(destino_zip) as z:
            z.extractall(RAIZ)
    if not (DIR_EXE / "FiltroJunior.exe").is_file():
        raise RuntimeError("Tras descomprimir no está FiltroJunior.exe.\n" + (r.stdout or "") + (r.stderr or ""))
    _marcar_internet(DIR_EXE / "FiltroJunior.exe")

    py = _where("python")
    git = _where("git")
    if py or git:
        raise RuntimeError(
            f"PATH no está limpio: where python → {py!r}; where git → {git!r}. "
            f"PATH usado: {PATH_LIMPIO}"
        )
    _generar_datos()
    MAQUINA.update(_maquina())
    (SALIDA / "maquina.json").write_text(json.dumps(MAQUINA, ensure_ascii=False, indent=2), encoding="utf-8")


def vaciar_mi_candidatura() -> None:
    carpeta = DIR_EXE / "mi-candidatura"
    if carpeta.exists():
        shutil.rmtree(carpeta, ignore_errors=True)
    carpeta.mkdir(parents=True, exist_ok=True)


def pytest_sessionstart(session):
    preparar()


def pytest_sessionfinish(session, exitstatus):
    global PAGINA_RECORRIDO, PW_RECORRIDO
    from util_panel import parar_panel
    try:
        parar_panel(PANEL_RECORRIDO)
    except Exception:
        pass
    try:
        parar_panel(PANEL_SEG)
    except Exception:
        pass
    try:
        if PAGINA_RECORRIDO is not None:
            PAGINA_RECORRIDO.context.close()
    except Exception:
        pass
    try:
        if PW_RECORRIDO is not None:
            PW_RECORRIDO.stop()
    except Exception:
        pass
    matar_lanzados()
    try:
        import psutil
        for p in psutil.process_iter(["name", "pid"]):
            if (p.info["name"] or "").lower() == "filtrojunior.exe":
                try:
                    p.kill()
                except Exception:
                    pass
    except Exception:
        pass
    try:
        from generar_informe import escribir_informe
        junit = SALIDA / "junit.xml"
        escribir_informe(junit if junit.is_file() else None)
    except Exception as exc:
        (SALIDA / "INFORME.md").write_text(
            f"# Informe E2E\n\nNo se pudo generar el informe: {exc}\n", encoding="utf-8"
        )
    if RAIZ.exists():
        _borrar(RAIZ)


def _id_de(fragmento: str) -> str:
    return "E2E-" + fragmento


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when not in ("setup", "call"):
        return
    m = re.search(r"e2e_(\d+[a-z]?)", item.name, re.I)
    if not m:
        return
    eid = _id_de(m.group(1))
    titulo = (item.function.__doc__ or item.name).strip().splitlines()[0]
    if report.when == "setup" and report.skipped:
        RESULTADOS[eid] = {"id": eid, "titulo": titulo, "resultado": "OMITIDA",
                           "motivo": str(report.longrepr)[:500]}
        return
    if report.when != "call":
        return
    if report.skipped:
        motivo = ""
        try:
            motivo = report.longrepr[-1] if isinstance(report.longrepr, tuple) else str(report.longrepr)
        except Exception:
            motivo = "omitida"
        RESULTADOS[eid] = {"id": eid, "titulo": titulo, "resultado": "OMITIDA", "motivo": str(motivo)[:500]}
        return
    if report.failed:
        msg = str(report.longrepr)[-1500:]
        tipo = "FALLO PARCIAL" if "FALLO PARCIAL" in msg else "FALLO"
        if "tiempo agotado" in msg.lower():
            tipo = "FALLO"
            msg = "FALLO (tiempo agotado). " + msg
        RESULTADOS[eid] = {"id": eid, "titulo": titulo, "resultado": tipo, "motivo": msg}
        return
    RESULTADOS.setdefault(eid, {"id": eid, "titulo": titulo, "resultado": "OK", "motivo": ""})
    (SALIDA / "resultados.json").write_text(
        json.dumps(RESULTADOS, ensure_ascii=False, indent=2), encoding="utf-8"
    )


@pytest.fixture(scope="session")
def raiz():
    return RAIZ


@pytest.fixture(scope="session")
def dir_exe():
    return DIR_EXE


@pytest.fixture(scope="session")
def datos():
    return DIR_DATOS
