"""Lanzamiento como software libre: licencia MIT y licencias de terceros dentro del zip."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "src"))

import construir  # noqa: E402

from filtro_junior import __version__  # noqa: E402
from filtro_junior.modulos.buscador import portales  # noqa: E402


class TestLicencias(unittest.TestCase):
    def test_el_proyecto_es_mit(self):
        texto = (RAIZ / "LICENSE").read_text(encoding="utf-8")
        self.assertTrue(texto.startswith("MIT License"))
        self.assertIn("Permission is hereby granted, free of charge", texto)

    def test_el_zip_lleva_la_licencia_y_las_de_terceros(self):
        with tempfile.TemporaryDirectory() as d:
            carpeta = Path(d)
            falsa = carpeta / "de-un-paquete.txt"
            falsa.write_text("licencia", encoding="utf-8")
            # pypdf y PyInstaller solo están instalados en el entorno de construcción.
            with mock.patch.object(construir, "_licencia_de", return_value=falsa), \
                    mock.patch.object(construir, "_licencia_de_python", return_value=falsa):
                construir.copiar_licencias(carpeta)
            self.assertEqual((carpeta / "LICENSE.txt").read_bytes(), (RAIZ / "LICENSE").read_bytes())
            nombres = sorted(p.name for p in (carpeta / "licencias").iterdir())
        self.assertEqual(nombres, ["OFL-Inter.txt", "OFL-SpaceGrotesk.txt", "OFL-SpaceMono.txt",
                                   "PyInstaller.txt", "Python.txt", "pypdf.txt"])


class TestPortales(unittest.TestCase):
    def test_el_programa_se_presenta_con_su_nombre(self):
        self.assertEqual(portales.CABECERAS["User-Agent"], f"filtro-junior/{__version__}")

    def test_himalayas_abre_con_su_enlace_de_aplicar_sin_cambiar_el_identificador(self):
        guid = "https://himalayas.app/companies/epsilon/jobs/junior-backend"
        crudo = json.dumps({"jobs": [{"guid": guid, "applicationLink": guid + "?utm_source=api", "title": "Junior"}]})
        oferta = portales.leer_himalayas(crudo)[0]
        self.assertEqual((oferta["url"], oferta["id"]), (guid + "?utm_source=api", "junior-backend"))


if __name__ == "__main__":
    unittest.main()
