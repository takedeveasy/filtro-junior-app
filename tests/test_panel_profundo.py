"""Panel: «Análisis profundo con tu IA». Rutas POST con token, prompt anonimizado y respuesta validada y escapada; la nota no cambia."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cv import BUENO
from test_panel import Base

RAIZ = Path(__file__).resolve().parents[1]
RESPUESTA = {"esquema": 1, "tipo": "cv", "puntos_fuertes": ["<script>alert(1)</script> Proyecto arriba."],
             "mejoras": [{"donde": "Experiencia", "problema": "Sin resultado.", "propuesta": "Añade cifras reales."}],
             "reescrituras": [{"original": "Hice una API", "nueva": "Construí una API con [tecnología]."}]}
CV = BUENO + "\nDNI 12345678Z · Fecha de nacimiento: 01/02/2003 · +34 612 345 678\n"


class TestPanelProfundo(Base):
    def subir_cv(self):
        codigo, _, _ = self.pedir("POST", "/api/cv/subir?nombre=Ana-Perez-CV.txt", CV.encode("utf-8"))
        self.assertEqual(200, codigo)

    def test_sin_token_es_403_y_no_se_guarda_nada(self):
        for ruta in ("/api/profundo/prompt", "/api/profundo/respuesta"):
            codigo, _, _ = self.pedir("POST", ruta, {"tipo": "cv", "texto": json.dumps(RESPUESTA)}, token=False)
            self.assertEqual(403, codigo, ruta)
        self.assertFalse(self.carpeta.exists())

    def test_sin_candidatura_pide_empezar(self):
        codigo, r = self.api("/api/profundo/prompt", {"tipo": "cv"})
        self.assertGreaterEqual(codigo, 400)
        self.assertIn("Inicio", r["error"])

    def test_prompt_del_cv_sin_datos_personales(self):
        self.iniciar()
        self.subir_cv()
        codigo, r = self.api("/api/profundo/prompt", {"tipo": "cv"})
        self.assertEqual(200, codigo, r)
        self.assertIn("SOLO con un bloque JSON", r["prompt"])
        for s in ("12345678Z", "01/02/2003", "612 345 678", "lucia@example.com", "Ana Pérez"):
            self.assertNotIn(s, r["prompt"], s)
        self.assertIn("DNI o NIE", r["quitados"])
        self.assertFalse(r["recortado"])

    def test_prompt_sin_cv_o_sin_linkedin_o_con_proyecto_inexistente_da_error_claro(self):
        self.iniciar()
        for cuerpo in ({"tipo": "cv"}, {"tipo": "linkedin"}, {"tipo": "repo", "repo": "no-esta"}, {"tipo": "otro"}):
            codigo, r = self.api("/api/profundo/prompt", cuerpo)
            self.assertGreaterEqual(codigo, 400, cuerpo)
            self.assertNotIn("Traceback", json.dumps(r))

    def test_prompt_de_un_proyecto_local(self):
        self.iniciar()
        ruta = self.repo_local()
        self.api("/api/repos/agregar", {"repo": str(ruta)})
        codigo, r = self.api("/api/profundo/prompt", {"tipo": "repo", "repo": str(ruta)})
        self.assertEqual(200, codigo, r)
        self.assertIn("README", r["prompt"])

    def test_respuesta_valida_se_guarda_en_el_historial_y_no_cambia_la_nota(self):
        self.iniciar()
        self.subir_cv()
        _, antes = self.api("/api/estado")
        codigo, r = self.api("/api/profundo/respuesta", {"tipo": "cv", "texto": "Aquí va:\n```json\n" + json.dumps(RESPUESTA) + "\n```"})
        self.assertEqual(200, codigo, r)
        self.assertEqual("Opinión de tu IA", r["titulo"])
        self.assertIn("no cambia tu nota", r["aviso"].lower())
        self.assertEqual(1, len(list((self.carpeta / "historial").glob("*-profundo-cv.json"))))
        _, despues = self.api("/api/estado")
        self.assertEqual(antes["cv"].get("nota"), despues["cv"].get("nota"))

    def test_respuesta_rota_o_vacia_da_un_error_claro(self):
        self.iniciar()
        for texto, trozo in (('{"puntos_fuertes": [', "pega solo el bloque JSON"), ("   ", "No has pegado")):
            codigo, r = self.api("/api/profundo/respuesta", {"tipo": "cv", "texto": texto})
            self.assertGreaterEqual(codigo, 400)
            self.assertIn(trozo, r["error"])
            self.assertNotIn("Traceback", json.dumps(r))

    def test_el_html_de_la_respuesta_llega_como_texto_y_el_panel_lo_pone_con_textcontent(self):
        self.iniciar()
        _, r = self.api("/api/profundo/respuesta", {"tipo": "cv", "texto": json.dumps(RESPUESTA)})
        self.assertIn("<script>", r["opinion"]["puntos_fuertes"][0])         # datos, no HTML
        js = (RAIZ / "src/filtro_junior/panel/panel.js").read_text(encoding="utf-8")
        trozo = js[js.index("function bloqueProfundo"):js.index("// ---------------------------------------------------------------- Candidaturas")]
        self.assertNotIn("innerHTML", trozo)
        self.assertNotIn("insertAdjacentHTML", trozo)
        self.assertNotIn("eval(", trozo)


if __name__ == "__main__":
    unittest.main()
