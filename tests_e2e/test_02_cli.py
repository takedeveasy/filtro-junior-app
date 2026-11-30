"""§5 La CLI desde el exe."""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from conftest import DIR_DATOS, DIR_SALIDA_RAIZ, RAIZ, evidencia
from util_exe import PIDS_LANZADOS, comprobar_sin_traceback, ejecutar, lanzar
from util_panel import URL_RE

COMANDOS = [
    "inicio", "plan", "repo", "cv", "oferta", "coherencia", "linkedin",
    "entrevista", "demanda", "seguimiento", "importar", "github", "empresas", "panel",
]


def _ok(args, esperado=0, eid="cli"):
    codigo, out, err = ejecutar(args)
    evidencia(eid, f"args={args!r}\ncódigo={codigo}\nSTDOUT:\n{out}\nSTDERR:\n{err}")
    comprobar_sin_traceback(out, err)
    assert codigo == esperado, f"{args} → código {codigo} (esperado {esperado})\n{out}\n{err}"
    return out, err


def test_e2e_10_version():
    """--version contiene 0.8.0."""
    out, err = _ok(["--version"], 0, "E2E-10")
    texto = out + err
    assert "0.8.0" in texto


def test_e2e_11_help():
    """--help lista los 14 comandos."""
    out, err = _ok(["--help"], 0, "E2E-11")
    texto = out + err
    faltan = [c for c in COMANDOS if c not in texto]
    assert not faltan, f"Faltan en --help: {faltan}"


def test_e2e_12_help_de_cada_comando():
    """<comando> --help de cada uno de los 14 incluye un ejemplo."""
    fallos = []
    for c in COMANDOS:
        codigo, out, err = ejecutar([c, "--help"])
        comprobar_sin_traceback(out, err)
        texto = (out + err).lower()
        if codigo != 0:
            fallos.append(f"{c}: código {codigo}")
        elif "ejemplo" not in texto:
            fallos.append(f"{c}: la ayuda no incluye un ejemplo")
    assert not fallos, "\n".join(fallos)


def test_e2e_13_repo_bueno():
    """repo bueno --sin-informe muestra una nota."""
    out, err = _ok(["repo", str(DIR_DATOS / "repo-bueno"), "--sin-informe"], 0, "E2E-13")
    texto = out + err
    assert any(c.isdigit() for c in texto), "No se ve una nota"


def test_e2e_14_repo_json():
    """repo --json con herramienta, esquema 2 y modulo repo."""
    destino = DIR_SALIDA_RAIZ / "repo.json"
    _ok(["repo", str(DIR_DATOS / "repo-bueno"), "--json", str(destino), "--sin-informe"], 0, "E2E-14")
    datos = json.loads(destino.read_text(encoding="utf-8"))
    assert datos.get("herramienta") == "filtro-junior"
    assert datos.get("esquema") == 2
    assert datos.get("modulo") == "repo"


def test_e2e_15_cv_pdf():
    """cv PDF --sin-informe se lee y muestra una nota."""
    out, err = _ok(["cv", str(DIR_DATOS / "Lucia-Ramos-CV.pdf"), "--sin-informe"], 0, "E2E-15")
    texto = out + err
    assert any(c.isdigit() for c in texto)


def test_e2e_16_cv_json_sin_texto_ats():
    """cv DOCX --json no contiene texto_ats."""
    destino = DIR_SALIDA_RAIZ / "cv.json"
    _ok(["cv", str(DIR_DATOS / "cv.docx"), "--json", str(destino), "--sin-informe"], 0, "E2E-16")
    datos = json.loads(destino.read_text(encoding="utf-8"))
    blob = json.dumps(datos)
    assert "texto_ats" not in blob


def test_e2e_17_cv_con_texto_ats():
    """El mismo comando con --incluir-texto sí contiene texto_ats."""
    destino = DIR_SALIDA_RAIZ / "cv-texto.json"
    _ok(["cv", str(DIR_DATOS / "cv.docx"), "--json", str(destino), "--incluir-texto", "--sin-informe"], 0, "E2E-17")
    datos = json.loads(destino.read_text(encoding="utf-8"))
    blob = json.dumps(datos)
    assert "texto_ats" in blob


def test_e2e_18_oferta_junior_experiencia():
    """oferta 06-junior-con-experiencia: Junior que pide experiencia y Salario sin banda."""
    f = DIR_DATOS / "ofertas" / "06-junior-con-experiencia.txt"
    out, err = _ok(["oferta", str(f), "--sin-informe"], 0, "E2E-18")
    texto = out + err
    assert "Junior que pide experiencia" in texto
    assert "Salario sin banda" in texto


def test_e2e_19_oferta_con_cv():
    """oferta 01-producto-java con CV muestra encaje en porcentaje."""
    f = DIR_DATOS / "ofertas" / "01-producto-java.txt"
    cv = DIR_DATOS / "Lucia-Ramos-CV.pdf"
    out, err = _ok(["oferta", str(f), "--cv", str(cv), "--sin-informe"], 0, "E2E-19")
    texto = out + err
    assert "%" in texto, "No se ve el encaje en porcentaje"


def test_e2e_20_coherencia():
    """coherencia --sin-red --sin-informe código 0."""
    _ok([
        "coherencia",
        "--cv", str(DIR_DATOS / "Lucia-Ramos-CV.pdf"),
        "--repo", str(DIR_DATOS / "repo-bueno"),
        "--sin-red", "--sin-informe",
    ], 0)


def test_e2e_21_linkedin():
    """linkedin zip --sin-informe muestra una nota."""
    out, err = _ok(["linkedin", str(DIR_DATOS / "linkedin.zip"), "--sin-informe"], 0)
    texto = out + err
    assert any(c.isdigit() for c in texto)


def test_e2e_22_entrevista():
    """entrevista repo-flojo incluye una pregunta sobre tests."""
    out, err = _ok([
        "entrevista", str(DIR_DATOS / "repo-flojo"),
        "--oferta", str(DIR_DATOS / "ofertas" / "01-producto-java.txt"),
        "--sin-informe",
    ], 0)
    texto = (out + err).lower()
    assert "test" in texto, "No hay pregunta sobre tests"


def test_e2e_23_demanda_6():
    """demanda --carpeta con 6 ofertas → código 0."""
    _ok(["demanda", "--carpeta", str(DIR_DATOS / "ofertas")], 0)


def test_e2e_24_demanda_4():
    """demanda sobre 4 ofertas → código 2 y mensaje claro."""
    out, err = _ok(["demanda", "--carpeta", str(DIR_DATOS / "ofertas-4")], 2)
    texto = out + err
    assert texto.strip(), "Sin mensaje de error"


def test_e2e_25_cv_inexistente():
    """cv de un PDF que no existe → código 2."""
    out, err = _ok(["cv", str(DIR_DATOS / "no-existe.pdf")], 2)
    assert (out + err).strip()


def test_e2e_26_repo_min_101():
    """repo --min 101 → código 1."""
    _ok(["repo", str(DIR_DATOS / "repo-bueno"), "--min", "101", "--sin-informe"], 1)


def test_e2e_27_comando_xyz():
    """comando inexistente xyz → código 2 y lista de comandos."""
    out, err = _ok(["xyz"], 2)
    texto = out + err
    for c in ("inicio", "panel", "repo"):
        assert c in texto, f"La lista de comandos no incluye {c}"


def test_e2e_28_sin_argumentos():
    """Exe sin argumentos imprime que está abierto en el navegador y una URL, en menos de 15 s."""
    proc = lanzar([])
    deadline = time.time() + 15
    buf = ""
    while time.time() < deadline:
        if proc.stdout:
            linea = proc.stdout.readline()
            if linea:
                buf += linea.decode("utf-8", errors="replace")
        if "Filtro Junior está abierto en tu navegador" in buf and URL_RE.search(buf):
            break
        if proc.poll() is not None:
            rest = proc.stdout.read() if proc.stdout else b""
            buf += rest.decode("utf-8", errors="replace")
            break
        time.sleep(0.1)
    evidencia("E2E-28", buf)
    try:
        proc.kill()
        proc.wait(timeout=5)
    except Exception:
        pass
    PIDS_LANZADOS.discard(proc.pid or 0)
    _cerrar_navegador_local()
    assert "Filtro Junior está abierto en tu navegador" in buf
    assert URL_RE.search(buf), "No salió una URL http://127.0.0.1:"


def _cerrar_navegador_local() -> None:
    try:
        from pywinauto import Desktop
        for w in Desktop(backend="uia").windows():
            t = (w.window_text() or "")
            if "127.0.0.1" in t or ("Filtro Junior" in t and "Cursor" not in t):
                try:
                    w.type_keys("^w")
                except Exception:
                    pass
    except Exception:
        pass


def _cli_cand() -> Path:
    return RAIZ / "cli-candidatura"


def test_e2e_29_inicio():
    """inicio --no-interactivo crea candidatura.json, cv/, ofertas/ e historial/."""
    carpeta = _cli_cand()
    if carpeta.exists():
        shutil.rmtree(carpeta, ignore_errors=True)
    _ok([
        "inicio", "--no-interactivo", "--carpeta", str(carpeta),
        "--nombre", "Lucía Ramos", "--formacion", "fp",
        "--stack", "Java", "--stack", "Spring Boot",
        "--ciudad", "Valencia", "--cv", str(DIR_DATOS / "Lucia-Ramos-CV.pdf"),
    ], 0)
    assert (carpeta / "candidatura.json").is_file()
    assert (carpeta / "cv").is_dir()
    assert list((carpeta / "cv").iterdir()), "cv/ está vacía"
    assert (carpeta / "ofertas").is_dir()
    assert (carpeta / "historial").is_dir()


def test_e2e_30_inicio_no_borra_cv():
    """Repetir inicio no borra cv/."""
    carpeta = _cli_cand()
    antes = {p.name for p in (carpeta / "cv").iterdir()}
    _ok([
        "inicio", "--no-interactivo", "--carpeta", str(carpeta),
        "--nombre", "Lucía Ramos", "--formacion", "fp",
        "--stack", "Java", "--stack", "Spring Boot",
        "--ciudad", "Valencia", "--cv", str(DIR_DATOS / "Lucia-Ramos-CV.pdf"),
    ], 0)
    despues = {p.name for p in (carpeta / "cv").iterdir()}
    assert antes <= despues, f"Se perdió algo de cv/: {antes - despues}"


def test_e2e_31_plan():
    """plan --sin-red genera plan.html, plan.md y JSON en historial."""
    carpeta = _cli_cand()
    for f in (DIR_DATOS / "ofertas").glob("*.txt"):
        shutil.copy2(f, carpeta / "ofertas" / f.name)
    cand = json.loads((carpeta / "candidatura.json").read_text(encoding="utf-8"))
    cand["repos"] = [str(DIR_DATOS / "repo-bueno")]
    (carpeta / "candidatura.json").write_text(json.dumps(cand, ensure_ascii=False, indent=2), encoding="utf-8")
    _ok(["plan", "--carpeta", str(carpeta), "--sin-red"], 0)
    assert (carpeta / "plan.html").is_file()
    assert (carpeta / "plan.md").is_file()
    jsons = list((carpeta / "historial").glob("*.json"))
    assert jsons, "historial/ no tiene JSON"


def test_e2e_32_seguimiento():
    """seguimiento añadir, estado rechazada y mensaje de pedir feedback; CSV con BOM."""
    carpeta = _cli_cand()
    _ok(["seguimiento", "añadir", "--carpeta", str(carpeta), "--empresa", "Acme", "--puesto", "Junior Java"], 0)
    _ok(["seguimiento", "estado", "1", "rechazada", "--carpeta", str(carpeta)], 0)
    out, err = _ok(["seguimiento", "mensaje", "1", "--carpeta", str(carpeta)], 0)
    texto = (out + err).lower()
    assert "feedback" in texto or "rechazo" in texto
    csv = carpeta / "candidaturas.csv"
    crudo = csv.read_bytes()
    assert crudo.startswith(b"\xef\xbb\xbf"), "candidaturas.csv no empieza por BOM UTF-8"


def test_e2e_33_importar_sqlite_idempotente():
    """importar sqlite dos veces: la segunda no añade filas ni .txt nuevos."""
    carpeta = _cli_cand()
    ofertas = carpeta / "ofertas"
    csv = carpeta / "candidaturas.csv"

    def cuenta():
        n_txt = len(list(ofertas.glob("*.txt")))
        n_filas = 0
        if csv.is_file():
            n_filas = max(0, csv.read_text(encoding="utf-8-sig").count("\n") - 1)
        return n_txt, n_filas

    _ok(["importar", "offerscan", str(DIR_DATOS / "offerscan.sqlite"), "--carpeta", str(carpeta)], 0)
    a = cuenta()
    _ok(["importar", "offerscan", str(DIR_DATOS / "offerscan.sqlite"), "--carpeta", str(carpeta)], 0)
    b = cuenta()
    assert a == b, f"La segunda importación cambió el recuento {a} → {b}"


def test_e2e_34_importar_jsonl():
    """importar jsonl avisa de que solo crea filas."""
    carpeta = _cli_cand()
    out, err = _ok(["importar", "offerscan", str(DIR_DATOS / "offerscan.jsonl"), "--carpeta", str(carpeta)], 0)
    texto = (out + err).lower()
    assert "fila" in texto, "No avisa de que solo crea filas"


def test_e2e_35_importar_docx():
    """importar un docx → código 2 y mensaje claro."""
    out, err = _ok(["importar", "offerscan", str(DIR_DATOS / "cv.docx"), "--carpeta", str(_cli_cand())], 2)
    assert (out + err).strip()
