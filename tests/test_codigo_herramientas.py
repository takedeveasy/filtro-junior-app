"""Las carpetas de herramientas (`.claude/`, `.cursor/`…) no son código del candidato: el análisis de código no las lee."""

from __future__ import annotations

import unittest

from filtro_junior.modulos.codigo.fuentes import EXCLUIR


class CarpetasDeHerramientas(unittest.TestCase):
    def test_se_excluyen_las_de_asistentes_y_editores(self):
        for ruta in (".claude/skills/design/scripts/icon/generate.py", ".cursor/rules/x.py", "app/.vscode/tareas.js", ".idea/a.py"):
            self.assertTrue(EXCLUIR.search(ruta), ruta)

    def test_el_codigo_propio_sigue_dentro(self):
        for ruta in ("src/panel/parser.py", "claude/cliente.py", "app/claude_api.py", "src/cursor.py"):
            self.assertFalse(EXCLUIR.search(ruta), ruta)


if __name__ == "__main__":
    unittest.main()
