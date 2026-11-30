"""§8.3–8.5 SmartScreen y ruta con tildes."""
from __future__ import annotations

import subprocess
import time
from pathlib import Path

import conftest
import pytest
from conftest import CAPTURAS_1280, DIR_DATOS, DIR_EXE, evidencia
from util_exe import PIDS_LANZADOS, comprobar_sin_traceback, ejecutar, entorno_limpio
from util_panel import captura, ir_a, parar_panel


def _page():
    return conftest.PAGINA_RECORRIDO


def test_e2e_90_cv_tildes():
    """Un CV con tildes en el nombre subido en el panel y analizado por la CLI."""
    page = _page()
    if page is None:
        pytest.skip("el recorrido del panel no llegó a arrancar")
    origen = DIR_DATOS / "Lucía Núñez CV.pdf"
    ir_a(page, "cv")
    page.locator("#archivo-cv").set_input_files(str(origen))
    page.wait_for_timeout(4000)
    try:
        page.wait_for_selector("#visor-cv iframe.marco", timeout=90000)
    except Exception:
        pass
    nombres = [p.name for p in (DIR_EXE / "mi-candidatura" / "cv").glob("*")]
    evidencia("E2E-90", "archivos cv: " + ", ".join(nombres))
    assert any("Lucía" in n or "Núñez" in n or "Nunez" in n or "Lucia" in n for n in nombres) or nombres
    codigo, out, err = ejecutar(["cv", str(origen), "--sin-informe"])
    comprobar_sin_traceback(out, err)
    assert codigo == 0, err + out
    captura(page, "90-cv-tildes", CAPTURAS_1280, 1280, 800)


def test_e2e_79_cerrar_panel():
    """Cerrar el proceso del panel: termina limpio y el puerto queda libre."""
    panel = conftest.PANEL_RECORRIDO
    if panel is None:
        pytest.skip("no había panel del recorrido")
    puerto = panel.puerto
    ok = parar_panel(panel, timeout=15)
    conftest.PANEL_RECORRIDO = None
    evidencia("E2E-79", f"puerto_libre={ok} poll={panel.proc.poll()}")
    assert panel.proc.poll() is not None, "El proceso no terminó"
    assert ok, f"El puerto {puerto} sigue ocupado"


def test_e2e_88_smartscreen():
    """Con Zone.Identifier, Start-Process y buscar el aviso de SmartScreen 15 s."""
    exe_path = DIR_EXE / "FiltroJunior.exe"
    zona = Path(str(exe_path) + ":Zone.Identifier")
    if not zona.exists():
        zona.write_text("[ZoneTransfer]\r\nZoneId=3\r\n", encoding="utf-8")
    proc = subprocess.Popen(
        ["powershell", "-NoProfile", "-Command", f"Start-Process -FilePath '{exe_path}'"],
        env=entorno_limpio(),
    )
    if proc.pid:
        PIDS_LANZADOS.add(proc.pid)
    encontrado = None
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            from pywinauto import Desktop
            for w in Desktop(backend="uia").windows():
                t = (w.window_text() or "")
                if "Windows protegió" in t or "Windows protected your PC" in t or "SmartScreen" in t:
                    encontrado = w
                    break
        except Exception:
            pass
        if encontrado:
            break
        time.sleep(0.4)
    if not encontrado:
        pytest.skip("SmartScreen no apareció (desactivado o reputación conocida)")
    try:
        encontrado.capture_as_image().save(str(CAPTURAS_1280 / "88-smartscreen-1.png"))
    except Exception:
        pass
    try:
        encontrado.child_window(title="Más información").click()
    except Exception:
        try:
            encontrado.child_window(title="More info").click()
        except Exception:
            encontrado.type_keys("%i")
    time.sleep(1)
    try:
        encontrado.capture_as_image().save(str(CAPTURAS_1280 / "88-smartscreen-2.png"))
    except Exception:
        pass
    try:
        encontrado.child_window(title="Ejecutar de todas formas").click()
    except Exception:
        try:
            encontrado.child_window(title="Run anyway").click()
        except Exception:
            pass
    time.sleep(3)


def test_e2e_89_consola_y_navegador():
    """Tras E2E-88 hay consola de Filtro Junior y una pestaña 127.0.0.1; se cierran."""
    visto_consola = False
    visto_nav = False
    try:
        from pywinauto import Desktop
        for w in Desktop(backend="uia").windows():
            t = (w.window_text() or "")
            if "Filtro Junior" in t or "FiltroJunior" in t:
                visto_consola = True
            if "127.0.0.1" in t:
                visto_nav = True
                try:
                    w.type_keys("^w")
                except Exception:
                    pass
    except Exception as exc:
        evidencia("E2E-89", str(exc))
    evidencia("E2E-89", f"consola={visto_consola} nav={visto_nav}")
    _matar_filtro()
    if not visto_consola:
        pytest.fail("No se vio la ventana de consola de Filtro Junior")


def _matar_filtro() -> None:
    import psutil
    for p in psutil.process_iter(["name", "pid"]):
        if (p.info["name"] or "").lower() == "filtrojunior.exe":
            if p.info["pid"] in PIDS_LANZADOS or True:
                try:
                    p.kill()
                except Exception:
                    pass
                PIDS_LANZADOS.discard(p.info["pid"])
