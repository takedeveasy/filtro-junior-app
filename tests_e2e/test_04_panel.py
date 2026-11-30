"""§7 Recorrido completo del panel con Playwright."""
from __future__ import annotations

import csv
import io
import json
import os
import time
import zipfile
from pathlib import Path

import conftest
import pytest
from conftest import (
    CAPTURAS_1280,
    DIR_DATOS,
    DIR_EXE,
    TOKEN_FALSO,
    anotar_texto_distinto,
    evidencia,
    vaciar_mi_candidatura,
)
from util_dialogos import capturar_dialogo, cerrar_dialogo_escape, elegir_carpeta
from util_panel import api, arrancar_panel, captura, enganchar_red, esperar_trabajo, ir_a, texto_visible

PANEL = None
PAGE = None
DIALOG_CARPETA_OK = False


def _shot(nombre: str):
    captura(PAGE, nombre, CAPTURAS_1280, 1280, 800)


@pytest.fixture(scope="module")
def recorrido():
    global PANEL, PAGE
    vaciar_mi_candidatura()
    PANEL = arrancar_panel()
    conftest.PANEL_RECORRIDO = PANEL
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    conftest.PW_RECORRIDO = pw
    try:
        browser = pw.chromium.launch(headless=False)
    except Exception:
        browser = pw.chromium.launch(headless=True)
    ctx = browser.new_context(
        viewport={"width": 1280, "height": 800},
        locale="es-ES",
        permissions=["clipboard-read", "clipboard-write"],
    )
    PAGE = ctx.new_page()
    conftest.PAGINA_RECORRIDO = PAGE
    enganchar_red(PAGE, PANEL)
    PAGE.goto(PANEL.url, wait_until="domcontentloaded")
    origen = PANEL.url.split("?")[0].rstrip("/")
    try:
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=origen)
    except Exception:
        pass
    PAGE.wait_for_selector("#p-inicio", timeout=20000)
    yield {"panel": PANEL, "page": PAGE}
    # El panel lo cierra E2E-79 / sessionfinish; el navegador, sessionfinish.


def test_e2e_50_bienvenida(recorrido):
    """Formulario de bienvenida y pie con la versión."""
    page = PAGE
    page.wait_for_selector("#f-nombre", timeout=15000)
    pie = page.locator("#pie").inner_text()
    assert "Filtro Junior v" in pie, pie
    assert page.locator("#f-nombre").is_visible()
    _shot("50-bienvenida")


def test_e2e_51_formulario_inicio(recorrido):
    """Rellenar bienvenida: Lucía Ramos, FP, Java y Spring Boot, Valencia, 10 h."""
    page = PAGE
    page.fill("#f-nombre", "Lucía Ramos")
    page.select_option("#f-formacion", "fp")
    page.fill("#f-stack", "Java, Spring Boot")
    page.fill("#f-ciudad", "Valencia")
    page.fill("#f-horas", "10")
    boton = page.get_by_role("button", name="Guardar y empezar")
    if not boton.count():
        anotar_texto_distinto("Guardar y empezar", page.locator("#p-inicio button").first.inner_text())
        boton = page.locator("#p-inicio button[type=submit]").first
    boton.click()
    # Tras guardar, la app salta sola a #cv: el saludo de Inicio solo se ve un fotograma, así que se comprueba que está pintado, no que se vea.
    page.wait_for_selector("#p-inicio h2:has-text('Hola')", state="attached", timeout=20000)
    cand = json.loads((DIR_EXE / "mi-candidatura" / "candidatura.json").read_text(encoding="utf-8"))
    assert cand["nombre"] == "Lucía Ramos"
    assert cand["formacion"] == "fp"
    assert "Java" in cand["stack"]
    assert cand["ciudad"] == "Valencia"
    texto = texto_visible(page, "inicio")
    assert "CV" in texto
    _shot("51-inicio-lleno")


def test_e2e_52_subir_cv(recorrido):
    """Pantalla #cv: subir Lucia-Ramos-CV.pdf."""
    page = PAGE
    ir_a(page, "cv")
    page.locator("#archivo-cv").set_input_files(str(DIR_DATOS / "Lucia-Ramos-CV.pdf"))
    page.wait_for_selector("#visor-cv iframe.marco", timeout=90000)
    cvs = list((DIR_EXE / "mi-candidatura" / "cv").glob("*"))
    assert cvs, "El CV no se copió a mi-candidatura/cv"
    _shot("52-cv")


def test_e2e_53_informe_ats(recorrido):
    """El informe del CV contiene «Lo que ve un ATS»."""
    page = PAGE
    ir_a(page, "cv")
    frame = page.frame_locator("#visor-cv iframe.marco")
    frame.get_by_text("Lo que ve un ATS").first.wait_for(timeout=20000)
    _shot("53-cv-informe")


def test_e2e_54_analizar_oferta(recorrido):
    """Pegar 06-junior-con-experiencia y Analizar la oferta."""
    page = PAGE
    ir_a(page, "ofertas")
    texto = (DIR_DATOS / "ofertas" / "06-junior-con-experiencia.txt").read_text(encoding="utf-8")
    page.fill("#texto-oferta", texto)
    page.get_by_role("button", name="Analizar la oferta").click()
    page.wait_for_selector("section#p-ofertas iframe.marco, section#p-ofertas .lista li", timeout=90000)
    time.sleep(1)
    ofertas = list((DIR_EXE / "mi-candidatura" / "ofertas").glob("*.txt"))
    assert ofertas, "No se guardó el .txt de la oferta"
    cuerpo = texto_visible(page, "ofertas")
    iframe = ""
    try:
        iframe = page.frame_locator("section#p-ofertas iframe.marco").locator("body").inner_text()
    except Exception:
        pass
    conjunto = cuerpo + "\n" + iframe
    assert "Junior que pide experiencia" in conjunto
    _shot("54-ofertas")


def test_e2e_55_mapa_demanda(recorrido):
    """Pegar 4 ofertas más, hasta 5: aparece el mapa de demanda."""
    page = PAGE
    ir_a(page, "ofertas")
    extras = [
        "01-producto-java.txt", "02-consultora-fullstack.txt",
        "03-startup-react-node.txt", "04-practicas-daw.txt",
    ]
    for nombre in extras:
        ir_a(page, "ofertas")
        t = (DIR_DATOS / "ofertas" / nombre).read_text(encoding="utf-8")
        page.fill("#texto-oferta", t)
        page.get_by_role("button", name="Analizar la oferta").click()
        page.wait_for_timeout(1500)
        try:
            page.wait_for_selector(".aviso", timeout=20000)
        except Exception:
            pass
    ir_a(page, "ofertas")
    page.wait_for_timeout(1000)
    texto = texto_visible(page, "ofertas")
    assert "demanda" in texto.lower(), texto[:500]
    _shot("55-demanda")


def test_e2e_56_importar_offerscan(recorrido):
    """Offerscan está integrado en el buscador de Ofertas (ya no hay botón de importar); el endpoint de importación sigue funcionando."""
    page = PAGE
    ir_a(page, "ofertas")
    assert page.get_by_role("button", name="Buscar ofertas", exact=True).count(), "Ofertas no ofrece la búsqueda integrada"
    assert not page.get_by_role("button", name="Importar de offerscan").count(), "el botón de importar se quitó por redundante"
    _shot("56-offerscan")
    r = api(PANEL, "/api/importar/offerscan", "POST", cuerpo={"ruta": str(DIR_DATOS / "offerscan.sqlite")})
    evidencia("E2E-56", f"{r.status_code} {r.text[:400]}")
    assert r.status_code == 200, r.text
    assert r.json()["ofertas"] >= 1, r.text


def test_e2e_57_elegir_carpeta(recorrido):
    """Mis proyectos: Elegir carpeta del repo bueno."""
    global DIALOG_CARPETA_OK
    page = PAGE
    ir_a(page, "proyectos")
    page.get_by_role("button", name="Elegir carpeta").click()
    try:
        ok = elegir_carpeta(str(DIR_DATOS / "repo-bueno"), intentos=3, timeout=12)
        DIALOG_CARPETA_OK = bool(ok)
        if not ok:
            raise TimeoutError("el diálogo no se cerró")
    except Exception as exc:
        evidencia("E2E-57", str(exc))
        capturar_dialogo(CAPTURAS_1280 / "57-dialogo-carpeta.png")
        DIALOG_CARPETA_OK = False
        pytest.fail(f"FALLO PARCIAL (diálogo no automatizable): {exc}")
    esperar_trabajo(page, 90)
    page.wait_for_timeout(2000)
    ir_a(page, "proyectos")
    texto = texto_visible(page, "proyectos")
    if "repo-bueno" not in texto and "reservas" not in texto.lower():
        DIALOG_CARPETA_OK = False
        _shot("57-proyectos")
        pytest.fail("FALLO PARCIAL (diálogo no automatizable): el diálogo se cerró sin añadir el repo")
    _shot("57-proyectos")


def test_e2e_57b_alternativa_api(recorrido):
    """Si pywinauto no pudo, se añade el repo por /api/repos/agregar."""
    if DIALOG_CARPETA_OK:
        pytest.skip("no fue necesaria: el diálogo de carpeta funcionó")
    cerrar_dialogo_escape()
    r = api(PANEL, "/api/repos/agregar", "POST", cuerpo={"repo": str(DIR_DATOS / "repo-bueno")})
    evidencia("E2E-57b", f"{r.status_code} {r.text[:400]}")
    assert r.status_code == 200, r.text
    try:
        PAGE.reload(wait_until="domcontentloaded")
        PAGE.wait_for_selector("#pie", timeout=15000)
        ir_a(PAGE, "proyectos")
        esperar_trabajo(PAGE, 90)
    except Exception as exc:
        evidencia("E2E-57b", f"aviso al refrescar la UI (el repo ya está por API): {exc}")
    _shot("57b-proyectos-api")


def test_e2e_58_repo_flojo(recorrido):
    """Añadir repo-flojo y revisar los dos."""
    page = PAGE
    ir_a(page, "proyectos")
    page.fill("#repo-nuevo", str(DIR_DATOS / "repo-flojo"))
    page.get_by_role("button", name="Añadir").click()
    esperar_trabajo(page, 90)
    page.wait_for_timeout(2000)
    ir_a(page, "proyectos")
    texto = texto_visible(page, "proyectos")
    assert "repo-flojo" in texto or "flojo" in texto
    assert "repo-bueno" in texto or "reservas" in texto.lower() or page.locator("section#p-proyectos .lista li").count() >= 2
    _shot("58-dos-repos")


def test_e2e_59_entrevista(recorrido):
    """Prepárate la entrevista en repo-flojo con una oferta."""
    page = PAGE
    ir_a(page, "proyectos")
    item = page.locator("section#p-proyectos li").filter(has_text="repo-flojo")
    if not item.count():
        item = page.locator("section#p-proyectos li").nth(1)
    sel = item.locator("select")
    if sel.count():
        opciones = sel.locator("option").all_text_contents()
        if len(opciones) > 1:
            sel.select_option(index=1)
    item.get_by_role("button", name="Prepárate la entrevista").click()
    esperar_trabajo(page, 90)
    page.wait_for_timeout(1500)
    iframe = ""
    try:
        iframe = page.frame_locator("#visor-proyecto iframe.marco").locator("body").inner_text()
    except Exception:
        pass
    conjunto = texto_visible(page, "proyectos") + "\n" + iframe
    assert "test" in conjunto.lower() or "prueba" in conjunto.lower(), conjunto[:1500]
    _shot("59-entrevista")


def test_e2e_60_quitar_flojo(recorrido):
    """Quitar repo-flojo desaparece de la lista y de candidatura.json."""
    page = PAGE
    ir_a(page, "proyectos")
    item = page.locator("section#p-proyectos li").filter(has_text="repo-flojo")
    if item.count():
        item.get_by_role("button", name="Quitar").click()
        page.wait_for_timeout(1500)
    ir_a(page, "proyectos")
    texto = texto_visible(page, "proyectos")
    assert "repo-flojo" not in texto
    cand = json.loads((DIR_EXE / "mi-candidatura" / "candidatura.json").read_text(encoding="utf-8"))
    assert not any("repo-flojo" in str(r) for r in cand.get("repos", []))
    _shot("60-sin-flojo")


def test_e2e_61_linkedin(recorrido):
    """Subir linkedin.zip y ver informe con nota y botones Copiar."""
    page = PAGE
    ir_a(page, "linkedin")
    page.locator("#archivo-linkedin").set_input_files(str(DIR_DATOS / "linkedin.zip"))
    esperar_trabajo(page, 90)
    page.wait_for_timeout(2000)
    ir_a(page, "linkedin")
    texto = texto_visible(page, "linkedin")
    assert page.get_by_role("button", name="Copiar").count() >= 1 or "copiar" in texto.lower()
    _shot("61-linkedin")


def test_e2e_62_privacidad_linkedin(recorrido):
    """En linkedin/ solo CSV permitidos, sin secretos ni el zip."""
    carpeta = DIR_EXE / "mi-candidatura"
    lin = carpeta / "linkedin"
    nombres = [p.name for p in lin.iterdir()] if lin.is_dir() else []
    assert "Connections.csv" not in nombres
    assert "messages.csv" not in nombres
    assert not any(n.endswith(".zip") for n in nombres)
    blob = ""
    for p in carpeta.rglob("*"):
        if p.is_file() and p.stat().st_size < 2_000_000:
            try:
                blob += p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                pass
    assert "SECRETO_CONTACTOS" not in blob
    assert "SECRETO_MENSAJES" not in blob


def test_e2e_63_copiar_linkedin(recorrido):
    """Un botón Copiar deja el texto en el portapapeles."""
    page = PAGE
    ir_a(page, "linkedin")
    boton = page.get_by_role("button", name="Copiar").first
    boton.click()
    page.wait_for_timeout(500)
    texto = page.evaluate("navigator.clipboard.readText()")
    evidencia("E2E-63", texto[:300] if texto else "(vacío)")
    assert texto and texto.strip(), "El portapapeles está vacío"


def test_e2e_64_github_token_falso(recorrido):
    """Guardar octocat con token falso; no aparece en historial/informes/plan ni /api/estado."""
    page = PAGE
    ir_a(page, "github")
    # El usuario de GitHub ya no se pide aquí sino en el Perfil: esta pantalla solo guarda el token.
    page.fill("#gh-token", TOKEN_FALSO)
    page.get_by_role("button", name="Guardar el token").click()
    page.wait_for_timeout(1500)
    cand = DIR_EXE / "mi-candidatura"
    sitios = []
    for carpeta in (cand / "historial", cand / "informes"):
        if carpeta.is_dir():
            sitios += list(carpeta.rglob("*"))
    sitios += [p for p in cand.glob("plan.*")]
    for p in sitios:
        if p.is_file():
            t = p.read_text(encoding="utf-8", errors="ignore")
            assert TOKEN_FALSO not in t, f"El token aparece en {p}"
    est = api(PANEL, "/api/estado")
    assert TOKEN_FALSO not in est.text
    assert est.json()["candidatura"]["tiene_token"] is True, "el token no se guardó"
    _shot("64-github")


def test_e2e_65_github_real(recorrido):
    """Con GITHUB_TOKEN: revisar GitHub. Sin ella, OMITIDA."""
    token = os.environ.get("GITHUB_TOKEN")
    page = PAGE
    ir_a(page, "github")
    if page.locator("#gh-quitar").count():
        page.locator("#gh-quitar").check()
        page.get_by_role("button", name="Guardar").click()
        page.wait_for_timeout(1000)
    if not token:
        pytest.skip("no hay GITHUB_TOKEN")
    ir_a(page, "github")
    page.fill("#gh-usuario", "octocat")
    page.fill("#gh-token", token)
    page.get_by_role("button", name="Revisar mi GitHub").click()
    esperar_trabajo(page, 90)
    ir_a(page, "github")
    texto = texto_visible(page, "github")
    assert any(c.isdigit() for c in texto)
    _shot("65-github-real")


def test_e2e_66_empresas(recorrido):
    """Con token: buscar empresas Valencia/Java. Sin token: mensaje claro y el resto OMITIDA."""
    page = PAGE
    ir_a(page, "empresas")
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        texto = texto_visible(page, "empresas")
        assert "token" in texto.lower()
        _shot("66-empresas-sin-token")
        pytest.skip("no hay GITHUB_TOKEN; se comprobó el aviso")
    page.fill("#em-ciudad", "Valencia")
    page.fill("#em-lenguajes", "java")
    page.get_by_role("button", name="Buscar empresas").click()
    esperar_trabajo(page, 90)
    _shot("66-empresas")
    if page.get_by_role("link", name="Descargar el CSV").count():
        with page.expect_download(timeout=15000) as dl:
            page.get_by_role("link", name="Descargar el CSV").click()
        dl.value.path()
    boton = page.get_by_role("button", name="Añadir a mis candidaturas")
    if boton.count():
        boton.click()
        page.wait_for_timeout(1500)
        n1 = _n_candidaturas()
        ir_a(page, "empresas")
        page.get_by_role("button", name="Añadir a mis candidaturas").click()
        page.wait_for_timeout(1500)
        n2 = _n_candidaturas()
        assert n2 == n1, f"Se duplicaron candidaturas {n1} → {n2}"


def _n_candidaturas() -> int:
    csvp = DIR_EXE / "mi-candidatura" / "candidaturas.csv"
    if not csvp.is_file():
        return 0
    return max(0, csvp.read_text(encoding="utf-8-sig").count("\n") - 1)


def test_e2e_67_anadir_candidatura(recorrido):
    """Añadir candidatura Pistas SL / Junior Java como por enviar."""
    page = PAGE
    ir_a(page, "github")
    if page.locator("#gh-quitar").count():
        page.locator("#gh-quitar").check()
        page.get_by_role("button", name="Guardar").click()
        page.wait_for_timeout(800)
    ir_a(page, "candidaturas")
    page.fill("#ca-empresa", "Pistas SL")
    page.fill("#ca-puesto", "Junior Java")
    page.get_by_role("button", name="Añadir candidatura").click()
    page.wait_for_timeout(1500)
    ir_a(page, "candidaturas")
    texto = texto_visible(page, "candidaturas")
    assert "Pistas SL" in texto
    assert "por enviar" in texto.lower() or "Por enviar" in texto
    _shot("67-candidaturas")


def test_e2e_68_estados(recorrido):
    """Cambiar a enviada y después a entrevista; Esta semana propone agradecer."""
    page = PAGE
    ir_a(page, "candidaturas")
    item = page.locator("section#p-candidaturas li").filter(has_text="Pistas SL")
    sel = item.locator("select").first
    sel.select_option("enviada")
    page.wait_for_timeout(1200)
    ir_a(page, "candidaturas")
    item = page.locator("section#p-candidaturas li").filter(has_text="Pistas SL")
    item.locator("select").first.select_option("entrevista")
    page.wait_for_timeout(1500)
    ir_a(page, "candidaturas")
    texto = texto_visible(page, "candidaturas")
    assert "entrevista" in texto.lower() or "Agradece" in texto or "agradec" in texto.lower()
    _shot("68-entrevista")


def test_e2e_69_copiar_agradecimiento(recorrido):
    """Ver el mensaje y Copiar: portapapeles con agradecimiento y Pistas SL o corchetes."""
    page = PAGE
    ir_a(page, "candidaturas")
    item = page.locator("section#p-candidaturas li").filter(has_text="Pistas SL")
    if item.get_by_role("button", name="Ver el mensaje que toca").count():
        item.get_by_role("button", name="Ver el mensaje que toca").click()
    else:
        page.get_by_role("button", name="Ver el mensaje que toca").first.click()
    page.wait_for_timeout(1000)
    page.get_by_role("button", name="Copiar").first.click()
    page.wait_for_timeout(400)
    texto = page.evaluate("navigator.clipboard.readText()") or ""
    evidencia("E2E-69", texto[:400])
    bajo = texto.lower()
    assert "gracias" in bajo or "agradec" in bajo or "[" in texto
    assert "Pistas SL" in texto or "[" in texto
    _shot("69-mensaje")


def test_e2e_70_csv_bom(recorrido):
    """candidaturas.csv tiene BOM, columnas de tracker.json y actualizado."""
    ruta = DIR_EXE / "mi-candidatura" / "candidaturas.csv"
    crudo = ruta.read_bytes()
    assert crudo.startswith(b"\xef\xbb\xbf")
    with ruta.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
    for c in ("fecha", "empresa", "puesto", "estado", "actualizado"):
        assert c in cols, f"Falta columna {c}: {cols}"


def test_e2e_71_plan(recorrido):
    """Actualizar mi plan: nota, siguiente paso, semanas, candidaturas, coherencia con LinkedIn."""
    page = PAGE
    ir_a(page, "inicio")
    page.get_by_role("button", name="Actualizar mi plan").click()
    esperar_trabajo(page, 90)
    page.wait_for_timeout(1500)
    ir_a(page, "inicio")
    texto = texto_visible(page, "inicio")
    for trozo in ("siguiente paso", "esta semana"):
        assert trozo in texto.lower(), f"No aparece «{trozo}» en el plan: {texto[:800]}"
    assert "coherencia" in texto.lower(), texto[:800]
    plan_html = ""
    ruta_plan = DIR_EXE / "mi-candidatura" / "plan.html"
    if ruta_plan.is_file():
        plan_plan = ruta_plan.read_text(encoding="utf-8")
        plan_html = plan_plan
    if "linkedin" not in texto.lower():
        det = page.locator("details").filter(has_text="plan completo")
        if det.count():
            det.first.locator("summary").click()
            page.wait_for_timeout(1500)
            try:
                iframe = page.frame_locator("iframe.marco").locator("body").inner_text()
                texto += "\n" + iframe
            except Exception:
                pass
    conjunto = (texto + "\n" + plan_html).lower()
    assert "linkedin" in conjunto, "El área LinkedIn no aparece en el plan ni en plan.html"
    _shot("71-plan")


def test_e2e_72_progreso_plan(recorrido):
    """Volver a actualizar el plan muestra nota anterior y actual."""
    page = PAGE
    ir_a(page, "inicio")
    page.get_by_role("button", name="Actualizar mi plan").click()
    esperar_trabajo(page, 90)
    page.wait_for_timeout(1500)
    ir_a(page, "inicio")
    texto = texto_visible(page, "inicio")
    assert "→" in texto or "anterior" in texto.lower() or "desde la última" in texto.lower()
    _shot("72-plan-progreso")


def test_e2e_73_plantillas(recorrido):
    """La pantalla plantillas lista las del paquete."""
    page = PAGE
    ir_a(page, "plantillas")
    texto = texto_visible(page, "plantillas")
    for trozo in ("mensajes.md", "linkedin.md", ".docx", ".pdf"):
        assert trozo.lower() in texto.lower() or trozo in texto, f"Falta {trozo}"
    _shot("73-plantillas")


def _guardar_copia(nombre: str) -> bytes:
    """Pulsa «Guardar copia» de una plantilla y devuelve lo que descarga el navegador."""
    ir_a(PAGE, "plantillas")
    item = PAGE.locator("section#p-plantillas li").filter(has_text=nombre)
    with PAGE.expect_download(timeout=15000) as descarga:
        item.get_by_role("link", name="Guardar copia").click()
    assert descarga.value.suggested_filename == nombre
    return Path(descarga.value.path()).read_bytes()


def test_e2e_74_ver_y_guardar_mensajes(recorrido):
    """Plantillas: «Ver el texto» enseña mensajes.md en el panel y «Guardar copia» descarga el mismo archivo (nada se abre en el ordenador)."""
    page = PAGE
    ir_a(page, "plantillas")
    item = page.locator("section#p-plantillas li").filter(has_text="mensajes.md")
    item.get_by_role("button", name="Ver el texto").click()
    texto = item.locator(".texto-copiable")
    texto.wait_for(state="visible", timeout=10000)
    assert len(texto.inner_text()) > 200, "el texto de mensajes.md sale vacío"
    _shot("74-plantillas")
    assert _guardar_copia("mensajes.md") == (DIR_EXE / "plantillas" / "mensajes.md").read_bytes()


def test_e2e_75_guardar_docx(recorrido):
    """Plantillas: «Guardar copia» del .docx descarga un Word válido e idéntico al del paquete; no hace falta tener Word."""
    datos = _guardar_copia("Nombre-Apellido-CV-FP.docx")
    assert datos == (DIR_EXE / "plantillas" / "Nombre-Apellido-CV-FP.docx").read_bytes()
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        assert "word/document.xml" in z.namelist()
    _shot("75-docx")


def test_e2e_76_consola(recorrido):
    """Sin errores de consola del navegador durante §7."""
    errores = [e for e in PANEL.errores_consola if e.startswith("error")]
    evidencia("E2E-76", "\n".join(errores) or "ninguno")
    assert not errores, "Errores de consola:\n" + "\n".join(errores)


def test_e2e_77_sin_5xx(recorrido):
    """Sin respuestas 5xx de la API durante §7."""
    cincos = [h for h in PANEL.http_malos if h.startswith("5")]
    evidencia("E2E-77", "\n".join(PANEL.http_malos) or "ninguno")
    assert not cincos, "5xx:\n" + "\n".join(cincos)


def test_e2e_78_sin_basura_visible(recorrido):
    """Ningún texto visible contiene Traceback, Exception, undefined, null ni NaN."""
    page = PAGE
    malos = ("Traceback", "Exception", "undefined", "null", "NaN")
    hits = []
    for p in ["inicio", "cv", "ofertas", "proyectos", "linkedin", "github", "empresas", "candidaturas", "plantillas"]:
        ir_a(page, p)
        t = texto_visible(page, p)
        for m in malos:
            if m in t:
                hits.append(f"{p}: {m}")
    evidencia("E2E-78", "\n".join(hits) or "ninguno")
    assert not hits, hits
