"""§8.2 Vista estrecha."""
from __future__ import annotations

import conftest
import pytest
from conftest import CAPTURAS_360, evidencia
from util_panel import captura, ir_a

PANTALLAS = ["inicio", "perfil", "cv", "ofertas", "proyectos", "linkedin", "github", "empresas", "candidaturas", "plantillas"]


def _page():
    page = conftest.PAGINA_RECORRIDO
    if page is None:
        pytest.skip("el recorrido del panel no llegó a arrancar")
    return page


def test_e2e_84_sin_scroll_horizontal():
    """A 360×740 ninguna pantalla tiene scrollWidth > 360."""
    page = _page()
    page.set_viewport_size({"width": 360, "height": 740})
    fallos = []
    for p in PANTALLAS:
        ir_a(page, p)
        page.wait_for_timeout(300)
        sw = page.evaluate("document.documentElement.scrollWidth")
        evidencia("E2E-84", f"{p}: scrollWidth={sw}")
        captura(page, f"{PANTALLAS.index(p)+1:02d}-{p}", CAPTURAS_360, 360, 740)
        if sw > 360:
            fallos.append(f"{p}: scrollWidth={sw}")
    page.set_viewport_size({"width": 1280, "height": 800})
    assert not fallos, fallos


def test_e2e_85_menu_movil():
    """A 360 px el menú normal está oculto, #menu-movil visible, y Candidaturas lleva a esa pantalla."""
    page = _page()
    page.set_viewport_size({"width": 360, "height": 740})
    ir_a(page, "inicio")
    vis_enlaces = page.evaluate("getComputedStyle(document.querySelector('.menu .enlaces')).display")
    vis_movil = page.evaluate("getComputedStyle(document.querySelector('#menu-movil')).display")
    evidencia("E2E-85", f"enlaces={vis_enlaces} movil={vis_movil}")
    assert vis_enlaces == "none"
    assert vis_movil != "none"
    page.select_option("#menu-movil", "candidaturas")
    page.wait_for_selector("section#p-candidaturas.activa", timeout=5000)
    page.set_viewport_size({"width": 1280, "height": 800})


def test_e2e_86_corte_1199_1201():
    """A 1199 px se ve el desplegable; a 1201, el menú normal."""
    page = _page()
    page.set_viewport_size({"width": 1199, "height": 800})
    ir_a(page, "inicio")
    page.wait_for_timeout(200)
    movil_1199 = page.evaluate("getComputedStyle(document.querySelector('#menu-movil')).display")
    enlaces_1199 = page.evaluate("getComputedStyle(document.querySelector('.menu .enlaces')).display")
    page.set_viewport_size({"width": 1201, "height": 800})
    page.wait_for_timeout(200)
    movil_1201 = page.evaluate("getComputedStyle(document.querySelector('#menu-movil')).display")
    enlaces_1201 = page.evaluate("getComputedStyle(document.querySelector('.menu .enlaces')).display")
    evidencia("E2E-86", f"1199 movil={movil_1199} enlaces={enlaces_1199}; 1201 movil={movil_1201} enlaces={enlaces_1201}")
    page.set_viewport_size({"width": 1280, "height": 800})
    assert movil_1199 != "none", "A 1199 px no se ve el desplegable"
    assert enlaces_1199 == "none"
    assert movil_1201 == "none", "A 1201 px sigue el desplegable"
    assert enlaces_1201 != "none"


def test_e2e_87_botones_dedo():
    """A 360 px los botones principales son visibles y miden al menos 40 px de alto."""
    page = _page()
    page.set_viewport_size({"width": 360, "height": 740})
    fallos = []
    for p in PANTALLAS:
        ir_a(page, p)
        page.wait_for_timeout(200)
        datos = page.evaluate("""() => [...document.querySelectorAll('section.pantalla.activa .btn.principal')].map(b => {
          const r = b.getBoundingClientRect();
          const st = getComputedStyle(b);
          return {texto: b.textContent, h: r.height, vis: st.display !== 'none' && st.visibility !== 'hidden' && r.height > 0};
        })""")
        evidencia("E2E-87", f"{p}: {datos}")
        for b in datos:
            if not b["vis"]:
                fallos.append(f"{p}: «{b['texto']}» no visible")
            elif b["h"] < 40:
                fallos.append(f"{p}: «{b['texto']}» alto {b['h']}")
    page.set_viewport_size({"width": 1280, "height": 800})
    assert not fallos, fallos
