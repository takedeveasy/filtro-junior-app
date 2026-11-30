"""§6 Seguridad del panel."""
from __future__ import annotations

import http.client
import io
import subprocess
import time
import zipfile
from pathlib import Path

import conftest
import pytest
import requests
from conftest import DIR_EXE, RAIZ, evidencia, vaciar_mi_candidatura
from util_panel import Panel, api, arrancar_panel, parar_panel

PANEL_SEG: Panel | None = None


@pytest.fixture(scope="module")
def panel():
    global PANEL_SEG
    vaciar_mi_candidatura()
    PANEL_SEG = arrancar_panel()
    conftest.PANEL_SEG = PANEL_SEG
    yield PANEL_SEG
    parar_panel(PANEL_SEG)
    PANEL_SEG = None
    conftest.PANEL_SEG = None
    vaciar_mi_candidatura()


def test_e2e_40_solo_localhost(panel: Panel):
    """Get-NetTCPConnection: solo escucha en 127.0.0.1."""
    pid = panel.proc.pid
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"Get-NetTCPConnection -State Listen -OwningProcess {pid} -ErrorAction SilentlyContinue | "
         "Select-Object -ExpandProperty LocalAddress"],
        capture_output=True, text=True, timeout=20,
    )
    addrs = [a.strip() for a in (r.stdout or "").splitlines() if a.strip()]
    if not addrs:
        r2 = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=15)
        addrs = []
        for linea in (r2.stdout or "").splitlines():
            if str(pid) in linea and "LISTENING" in linea.upper():
                addrs.append(linea)
        evidencia("E2E-40", "netstat:\n" + "\n".join(addrs))
        for linea in addrs:
            assert "0.0.0.0" not in linea
            assert "[::]" not in linea
        assert addrs, "No se vio ningún socket en escucha"
        return
    evidencia("E2E-40", "\n".join(addrs))
    for a in addrs:
        assert a in ("127.0.0.1", "::1"), f"Escucha en {a}, no en localhost"


def test_e2e_41_estado_sin_token(panel: Panel):
    """GET /api/estado sin token → 403."""
    r = requests.get(f"http://127.0.0.1:{panel.puerto}/api/estado", timeout=10)
    evidencia("E2E-41", f"{r.status_code} {r.text[:300]}")
    assert r.status_code == 403


def test_e2e_42_inicio_sin_token(panel: Panel):
    """POST /api/inicio sin token → 403."""
    r = requests.post(f"http://127.0.0.1:{panel.puerto}/api/inicio", json={"nombre": "x"}, timeout=10)
    evidencia("E2E-42", f"{r.status_code} {r.text[:300]}")
    assert r.status_code == 403


def test_e2e_43_token_incorrecto(panel: Panel):
    """POST /api/inicio con token incorrecto → 403."""
    r = requests.post(
        f"http://127.0.0.1:{panel.puerto}/api/inicio?t=token-falso",
        json={"nombre": "x"},
        headers={"X-Filtro-Token": "token-falso", "Content-Type": "application/json"},
        timeout=10,
    )
    evidencia("E2E-43", f"{r.status_code} {r.text[:300]}")
    assert r.status_code == 403


def test_e2e_44_origin_evil(panel: Panel):
    """POST con token correcto y Origin: http://evil.example → 403."""
    r = api(panel, "/api/inicio", "POST",
            cuerpo={"nombre": "Lucía", "formacion": "fp", "stack": ["Java"], "ciudad": "Valencia", "horas_semana": 10},
            extra_headers={"Origin": "http://evil.example"})
    evidencia("E2E-44", f"{r.status_code} {r.text[:300]}")
    assert r.status_code == 403


def test_e2e_45_host_evil(panel: Panel):
    """GET /api/estado con token y Host: evil.example → 403."""
    con = http.client.HTTPConnection("127.0.0.1", panel.puerto, timeout=10)
    try:
        con.putrequest("GET", f"/api/estado?t={panel.token}", skip_host=True)
        con.putheader("Host", "evil.example")
        con.putheader("X-Filtro-Token", panel.token)
        con.endheaders()
        resp = con.getresponse()
        cuerpo = resp.read()
        evidencia("E2E-45", f"{resp.status} {cuerpo[:300]!r}")
        assert resp.status == 403
    finally:
        con.close()


def test_e2e_46_path_traversal(panel: Panel):
    """Ninguna ruta de recorrido devuelve 200 con el contenido del archivo."""
    rutas = [
        "/informe/..%2F..%2FLEEME.txt",
        "/informe/..\\..\\LEEME.txt",
        "/plantillas/..%2F..%2FLEEME.txt",
        "/plantillas/..%5C..%5Cmi-candidatura%5Ccandidatura.json",
        "/static/..%2F..%2FLEEME.txt",
    ]
    leeme = (DIR_EXE / "LEEME.txt").read_text(encoding="utf-8-sig")
    fallos = []
    for ruta in rutas:
        r = api(panel, ruta)
        evidencia("E2E-46", f"{ruta} → {r.status_code} {r.text[:120]!r}")
        if r.status_code == 200 and leeme[:20] in (r.text or ""):
            fallos.append(ruta)
    assert not fallos, "Filtraron contenido: " + ", ".join(fallos)


def test_e2e_47_zip_slip_linkedin(panel: Panel):
    """Subir zip con rutas maliciosas no escribe fuera de linkedin/ ni guarda Connections.csv."""
    r = api(panel, "/api/inicio", "POST", cuerpo={
        "nombre": "Lucía Ramos", "formacion": "fp", "stack": ["Java", "Spring Boot"],
        "ciudad": "Valencia", "horas_semana": 10,
    })
    assert r.status_code == 200, r.text
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("../../fuera.csv", b"x")
        z.writestr("..\\fuera2.csv", b"x")
        z.writestr("C:/fuera3.csv", b"x")
        z.writestr("Profile.csv", b"\xef\xbb\xbfFirst Name,Last Name,Headline,Summary,Industry,Geo Location,Websites\nAna,Perez,Dev,Hola,Software,Valencia,\n")
        z.writestr("Connections.csv", b"SECRETO")
    r = api(panel, "/api/linkedin/subir", "POST", crudo=buf.getvalue())
    evidencia("E2E-47", f"subir {r.status_code} {r.text[:400]}")
    linkedin = DIR_EXE / "mi-candidatura" / "linkedin"
    for prohibido in [
        DIR_EXE / "fuera.csv", DIR_EXE / "fuera2.csv", Path("C:/fuera3.csv"),
        RAIZ / "fuera.csv", DIR_EXE / "mi-candidatura" / "fuera.csv",
    ]:
        assert not prohibido.is_file(), f"Se escribió {prohibido}"
    if linkedin.is_dir():
        nombres = [p.name for p in linkedin.iterdir() if p.is_file()]
        assert "Connections.csv" not in nombres
        permitidos = {"Profile.csv", "Positions.csv", "Education.csv", "Skills.csv",
                      "Projects.csv", "Certifications.csv", "Languages.csv"}
        extra = [n for n in nombres if n not in permitidos]
        assert not extra, f"Archivos no permitidos en linkedin/: {extra}"


def test_e2e_48_put_delete(panel: Panel):
    """PUT y DELETE en / → 405."""
    for metodo in ("PUT", "DELETE"):
        r = requests.request(metodo, f"http://127.0.0.1:{panel.puerto}/?t={panel.token}",
                             headers={"X-Filtro-Token": panel.token}, timeout=10)
        evidencia("E2E-48", f"{metodo} {r.status_code}")
        assert r.status_code == 405, f"{metodo} → {r.status_code}"


def test_e2e_49_cuerpo_grande(panel: Panel):
    """Cuerpo de más de 50 MB en /api/cv/subir → 413 o error claro; /api/estado sigue."""
    grande = b"X" * (51 * 1024 * 1024)
    try:
        r = api(panel, "/api/cv/subir?nombre=gordo.bin", "POST", crudo=grande, timeout=60)
        evidencia("E2E-49", f"{r.status_code} {r.text[:300]}")
        assert r.status_code in (413, 400, 500) or "grande" in (r.text or "").lower() or "demasiado" in (r.text or "").lower()
        if r.status_code == 200:
            raise AssertionError("El servidor aceptó 51 MB")
    except requests.RequestException as exc:
        evidencia("E2E-49", f"excepción {exc}")
    time.sleep(0.5)
    est = api(panel, "/api/estado")
    evidencia("E2E-49", f"estado posterior {est.status_code}")
    assert est.status_code == 200, "El proceso no responde a /api/estado después del cuerpo grande"
    assert panel.proc.poll() is None, "El proceso del panel se cayó"
