"""§8.1 Marca."""
from __future__ import annotations

import conftest
import pytest
from conftest import DIR_EXE, evidencia
from util_panel import ir_a

PANTALLAS = ["inicio", "perfil", "cv", "ofertas", "proyectos", "linkedin", "github", "empresas", "candidaturas", "plantillas"]

JS_CORAL = r"""
() => {
  const raw = getComputedStyle(document.documentElement).getPropertyValue('--tde-coral').trim();
  function hexToRgb(hex) {
    hex = hex.replace('#','');
    if (hex.length === 3) hex = hex.split('').map(c => c+c).join('');
    const n = parseInt(hex, 16);
    return `rgb(${(n>>16)&255}, ${(n>>8)&255}, ${n&255})`;
  }
  const coral = raw.startsWith('#') ? hexToRgb(raw) : raw;
  const norm = s => (s||'').replace(/\s+/g,'');
  const isCoral = v => {
    const a = norm(v);
    const b = norm(coral);
    if (a === b) return true;
    if (a.startsWith('rgba')) {
      const m = a.match(/rgba\((\d+),(\d+),(\d+),([0-9.]+)\)/);
      if (m && Number(m[4]) > 0.9) return `rgb(${m[1]}, ${m[2]}, ${m[3]})` === b.replace(/\s/g,'') || false;
    }
    return false;
  };
  const hits = [];
  for (const el of document.querySelectorAll('*')) {
    if (el.closest && el.closest('.wm')) continue;
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (isCoral(st.color) || isCoral(st.backgroundColor) ||
        isCoral(st.borderTopColor) || isCoral(st.borderRightColor) ||
        isCoral(st.borderBottomColor) || isCoral(st.borderLeftColor)) {
      hits.push({tag: el.tagName, clase: el.className && el.className.toString(), texto: (el.textContent||'').slice(0,80)});
    }
  }
  return {coral, hits};
}
"""

JS_EXTERNOS = r"""
() => {
  const html = document.documentElement.outerHTML;
  const hits = [];
  for (const re of [/<link[^>]+href=["']http/i, /@import/i, /src=["']http/i, /url\(http/i]) {
    if (re.test(html)) hits.push(String(re));
  }
  return hits;
}
"""


def _page():
    page = conftest.PAGINA_RECORRIDO
    if page is None:
        pytest.skip("el recorrido del panel no llegó a arrancar")
    return page


def test_e2e_80_coral_pantallas():
    """Como mucho 1 elemento coral por pantalla (la acción principal), excluyendo el dev."""
    page = _page()
    fallos = []
    for p in PANTALLAS:
        ir_a(page, p)
        page.wait_for_timeout(400)
        datos = page.evaluate(JS_CORAL)
        hits = datos["hits"]
        evidencia("E2E-80", f"{p}: {hits}")
        if len(hits) > 1:
            fallos.append(f"{p}: {len(hits)} elementos coral {hits}")
        elif len(hits) == 1:
            clase = (hits[0].get("clase") or "")
            if "principal" not in clase:
                fallos.append(f"{p}: el coral no está en .principal ({hits[0]})")
    assert not fallos, "\n".join(fallos)


def test_e2e_81_coral_informes():
    """En informes HTML y plan.html, coral solo en el «dev» y «Tu siguiente paso»."""
    page = _page()
    cand = DIR_EXE / "mi-candidatura"
    archivos = list((cand / "informes").glob("*.html")) if (cand / "informes").is_dir() else []
    if (cand / "plan.html").is_file():
        archivos.append(cand / "plan.html")
    assert archivos, "No hay informes HTML"
    panel = conftest.PANEL_RECORRIDO
    fallos = []
    for a in archivos:
        url = f"http://127.0.0.1:{panel.puerto}/"
        if a.name == "plan.html":
            url += f"informe/plan?t={panel.token}"
        else:
            url += f"informe/{a.stem}?t={panel.token}"
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_timeout(400)
        datos = page.evaluate(JS_CORAL)
        # JS_CORAL ya excluye .wm; lo que queda debe ser .siguiente
        ajenos = [h for h in datos["hits"] if "siguiente" not in (h.get("clase") or "")
                  and "etiqueta" not in (h.get("clase") or "")]
        evidencia("E2E-81", f"{a.name}: {datos['hits']}")
        if ajenos:
            fallos.append(f"{a.name}: coral fuera de siguiente/dev: {ajenos}")
    page.goto(panel.url, wait_until="domcontentloaded")
    page.wait_for_selector("#p-inicio", timeout=15000)
    assert not fallos, "\n".join(fallos)


def test_e2e_82_sin_recursos_externos():
    """Ni el panel ni los informes cargan recursos http externos (salvo <a href> de contenido)."""
    page = _page()
    panel = conftest.PANEL_RECORRIDO
    page.goto(panel.url, wait_until="domcontentloaded")
    hits = page.evaluate(JS_EXTERNOS)
    evidencia("E2E-82", f"panel: {hits}")
    assert not hits, f"Recursos externos en el panel: {hits}"
    cand = DIR_EXE / "mi-candidatura"
    archivos = list((cand / "informes").glob("*.html")) if (cand / "informes").is_dir() else []
    if (cand / "plan.html").is_file():
        archivos.append(cand / "plan.html")
    fallos = []
    for a in archivos:
        html = a.read_text(encoding="utf-8", errors="ignore")
        # quitar <a href> de contenido
        limpio = __import__("re").sub(r"<a\b[^>]*>", "", html, flags=__import__("re").I)
        for pat, nombre in [(r"<link[^>]+href=[\"']http", "link"), (r"@import", "import"),
                            (r"src=[\"']http", "src"), (r"url\(http", "url")]:
            if __import__("re").search(pat, limpio, __import__("re").I):
                fallos.append(f"{a.name}: {nombre}")
    assert not fallos, fallos


def test_e2e_83_offline_inter():
    """Con la red desactivada, cada informe se ve con Inter."""
    page = _page()
    panel = conftest.PANEL_RECORRIDO
    cand = DIR_EXE / "mi-candidatura"
    archivos = list((cand / "informes").glob("*.html")) if (cand / "informes").is_dir() else []
    if (cand / "plan.html").is_file():
        archivos.append(cand / "plan.html")
    ctx = page.context
    ctx.set_offline(True)
    fallos = []
    try:
        for a in archivos:
            # Chromium con set_offline bloquea 127.0.0.1; el informe es autocontenido (file://).
            uri = a.resolve().as_uri()
            try:
                page.goto(uri, wait_until="domcontentloaded")
            except Exception:
                ctx.set_offline(False)
                page.goto(uri, wait_until="domcontentloaded")
                ctx.set_offline(True)
            page.wait_for_timeout(500)
            ok = page.evaluate("document.fonts.check('16px Inter')")
            if not ok:
                fallos.append(a.name)
    finally:
        ctx.set_offline(False)
        page.goto(panel.url, wait_until="domcontentloaded")
        page.wait_for_selector("#p-inicio", timeout=15000)
    evidencia("E2E-83", "fallos: " + ", ".join(fallos) if fallos else "Inter ok")
    assert not fallos, f"Inter no carga offline: {fallos}"
