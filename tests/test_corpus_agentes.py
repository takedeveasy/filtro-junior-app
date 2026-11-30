"""Pasa por toda la app los repos reales que crearon los agentes de prueba (tests/corpus_agentes) y exige lo que un usuario espera ver.

Cada fallo que aparecía en una ronda de pruebas con agentes debe quedar aquí como una regla que cualquier repo cumpla."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from filtro_junior.informes import comun
from filtro_junior.modulos import entrevista as modulo_entrevista
from filtro_junior.modulos import repo as modulo_repo
from filtro_junior.modulos.coherencia.perfil import perfil_de
from filtro_junior.modulos.repo.repo import borrar_temporal, cargar

CORPUS = Path(__file__).resolve().parent / "corpus_agentes"
OTRO_MUNDO = re.compile(r"Vercel|Netlify|\bnpm\b|pnpm|ESLint|package-lock|FROM node|process\.env", re.I)
DE_OTRO_PROYECTO = re.compile(r"PistaLibre|reservas-api|Reservas API|misma pista|doble reserva", re.I)
LENGUAJES = {"Java", "Kotlin", "JavaScript", "TypeScript", "Python", "C#", "PHP", "Go", "Rust", "Swift", "Dart"}
WEB = ("web-front", "web-back", "web-full", "")


def entorno_git():
    return {**os.environ, "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@a", "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@a"}


class TestCorpusDeAgentes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.casos = {}
        for carpeta in sorted(CORPUS.iterdir()):
            destino = cls.tmp / carpeta.name
            shutil.copytree(carpeta, destino)
            for argumentos in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "init"]):
                subprocess.run(["git", *argumentos], cwd=destino, env=entorno_git(), capture_output=True)
            repo = cargar(str(destino))
            informe = modulo_repo.auditar(repo)
            perfil = perfil_de(repo, informe, str(destino))
            entrevista = modulo_entrevista.analizar(repo, informe, perfil)
            cls.casos[carpeta.name] = (repo, informe, perfil, entrevista)

    @classmethod
    def tearDownClass(cls):
        borrar_temporal(Path(cls.tmp))

    def test_hay_repos(self):
        self.assertGreaterEqual(len(self.casos), 30)

    def test_la_cabecera_nombra_el_lenguaje_y_nunca_dice_no_detectado(self):
        for nombre, (repo, informe, perfil, _) in self.casos.items():
            with self.subTest(nombre):
                cabecera = comun.meta(informe)[0]
                self.assertNotIn("no detectado", cabecera)
                propios = LENGUAJES & set(perfil.tecnologias)
                if propios:
                    self.assertTrue(any(lenguaje in cabecera for lenguaje in propios), cabecera)

    def test_el_pitch_nombra_el_lenguaje(self):
        for nombre, (_, _, perfil, entrevista) in self.casos.items():
            propios = LENGUAJES & set(perfil.tecnologias)
            if not propios:
                continue
            with self.subTest(nombre):
                pitch = json.dumps(entrevista.extra["pitch"], ensure_ascii=False)
                self.assertTrue(any(lenguaje in pitch for lenguaje in propios), pitch[:300])

    def test_nada_de_otro_proyecto_en_ningun_texto(self):
        for nombre, (repo, informe, _, entrevista) in self.casos.items():
            with self.subTest(nombre):
                textos = " ".join(f"{h.por_que} {h.como} {h.ejemplo}" for h in informe.hallazgos if h.fraccion is not None and h.fraccion < 1)
                textos += json.dumps(entrevista.extra["preguntas"], ensure_ascii=False)
                textos = textos.replace(repo.nombre, "")      # el nombre del propio repo puede llamarse «reservas-api»
                self.assertIsNone(DE_OTRO_PROYECTO.search(textos), DE_OTRO_PROYECTO.search(textos))

    def test_sin_consejos_de_node_fuera_de_node(self):
        for nombre, (repo, informe, _, entrevista) in self.casos.items():
            if repo.ecosistema == "npm" or repo.clase in WEB:      # los de web pueden hablar de plataformas; los npm, de npm
                if repo.ecosistema == "npm" or repo.clase == "web-back":
                    continue
            with self.subTest(nombre):
                textos = " ".join(f"{h.por_que} {h.como} {h.ejemplo}" for h in informe.hallazgos if h.fraccion is not None and h.fraccion < 1)
                textos += json.dumps(entrevista.extra["preguntas"], ensure_ascii=False)
                self.assertIsNone(OTRO_MUNDO.search(textos), OTRO_MUNDO.search(textos))

    def test_un_proyecto_que_no_es_web_no_presume_de_estar_desplegado(self):
        for nombre, (repo, _, _, entrevista) in self.casos.items():
            if repo.clase in WEB:
                continue
            with self.subTest(nombre):
                pitch = json.dumps(entrevista.extra["pitch"], ensure_ascii=False)
                self.assertNotRegex(pitch, r"(?i)desplegado y se puede probar|demo online")

    def test_la_base_de_datos_del_docker_compose_no_es_una_decision(self):
        for nombre, (_, _, perfil, entrevista) in self.casos.items():
            for q in entrevista.extra["preguntas"]:
                if q.get("clave") == "base-de-datos":
                    with self.subTest(nombre):
                        self.assertIn(q["tecnologia"], perfil.fuera_de_compose or perfil.tecnologias)

    def test_sin_aspnet_en_juegos_ni_apps_de_escritorio(self):
        for nombre, (repo, _, _, entrevista) in self.casos.items():
            if repo.clase in WEB:
                continue
            with self.subTest(nombre):
                self.assertNotRegex(" ".join(q["texto"] for q in entrevista.extra["preguntas"]), r"ASP\.NET|Entity Framework")


if __name__ == "__main__":
    unittest.main()
