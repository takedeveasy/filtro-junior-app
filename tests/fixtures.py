"""Crea repositorios de ejemplo para las pruebas."""
import io
import os
import subprocess
import textwrap
import zipfile
from pathlib import Path


def git(root, *a, env=None):
    subprocess.run(["git", "-C", str(root), *a], check=True, capture_output=True, env=env)

def commit(root, msg, date):
    env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date,
               GIT_AUTHOR_NAME="Ana", GIT_AUTHOR_EMAIL="a@x.es", GIT_COMMITTER_NAME="Ana", GIT_COMMITTER_EMAIL="a@x.es")
    git(root, "add", "-A", env=env)
    git(root, "commit", "-q", "--allow-empty", "-m", msg, env=env)

def w(root, rel, text):
    p = Path(root, rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(text))

def png(ancho, alto, pixel):
    """Un PNG RGB válido de ancho x alto; `pixel(x, y)` devuelve (r, g, b)."""
    import struct
    import zlib

    def trozo(tipo, datos):
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)
    filas = b"".join(b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(ancho)) for y in range(alto))
    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0))
            + trozo(b"IDAT", zlib.compress(filas)) + trozo(b"IEND", b""))


def captura_real(ancho=96, alto=64):
    """Una captura con contenido (ruido determinista): pesa bastante más de 2 KB y tiene muchos colores."""
    return png(ancho, alto, lambda x, y: ((x * 37 + y * 11) % 256, (x * y + 7) % 256, (x ^ y) * 5 % 256))


def wb(root, rel, datos):
    p = Path(root, rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(datos)


def good_repo(root):
    git(root, "init", "-q")
    w(root, "README.md", """
    # Reservas API

    API para gestionar reservas de pistas deportivas con disponibilidad en tiempo real, pensada para clubes pequeños que hoy lo llevan en papel.

    **Demo:** https://reservas-api.onrender.com

    ![Captura del panel](docs/panel.png)

    ## Tecnologías

    TypeScript, Node 22, Fastify, PostgreSQL, Vitest, Docker, Render.

    ## Cómo ejecutarlo

    ```bash
    pnpm install
    cp .env.example .env
    pnpm dev
    ```

    ## Tests

    ```bash
    pnpm test
    ```

    ## Arquitectura

    Ver docs/adr para las decisiones principales. El proyecto sigue una arquitectura por capas con dominio aislado del framework y validación en los bordes.
    """)
    w(root, "package.json", '{"name":"reservas-api","scripts":{"test":"vitest run","lint":"biome check ."},"license":"MIT"}')
    w(root, "pnpm-lock.yaml", "lockfileVersion: '9.0'\n")
    w(root, "tsconfig.json", '{"compilerOptions":{"strict": true}}')
    w(root, "biome.json", "{}")
    w(root, ".gitignore", "node_modules\ndist\n.env\n")
    w(root, ".env.example", "DATABASE_URL=postgres://user:changeme@localhost/db\n")
    w(root, "LICENSE", "MIT License\n")
    w(root, "Dockerfile", "FROM node:22\n")
    w(root, ".github/workflows/ci.yml", "jobs:\n  test:\n    steps:\n      - run: pnpm lint\n      - run: pnpm test\n")
    w(root, "docs/adr/0001-fastify.md", "# ADR 1\n")
    w(root, "docs/adr/0002-postgres.md", "# ADR 2\n")
    wb(root, "docs/panel.png", captura_real())
    w(root, "specs/001-reservas/spec.md", "# Spec\n")
    w(root, "src/index.ts", "const url: string = process.env.DATABASE_URL ?? '';\nexport default url;\n")
    for i in range(6):
        w(root, f"src/modulo{i}.test.ts", "test('ok',()=>{expect(1+1).toBe(2)})\n")
    msgs = ["feat: crea estructura inicial del proyecto", "feat(reservas): añade creación de reservas",
            "test(reservas): cubre solapamientos de horario", "fix(reservas): evita doble reserva en la misma pista",
            "docs: explica cómo ejecutar el proyecto", "ci: añade workflow con lint y tests",
            "feat(auth): añade login con enlace mágico", "refactor: separa dominio del framework",
            "build: añade Dockerfile para Render", "docs(adr): documenta elección de PostgreSQL"]
    for i in range(30):
        w(root, f"src/f{i}.ts", f"export const v{i}: number = {i};\n")
        commit(root, msgs[i % len(msgs)] + f" ({i})", f"2026-0{1 + i // 10}-{10 + i % 10}T10:00:00+02:00")

def bad_repo(root):
    git(root, "init", "-q")
    w(root, "README.md", "# proyecto\n")
    w(root, "package.json", '{"name":"x","scripts":{"test":"echo \\"Error: no test specified\\" && exit 1"}}')
    fake = "sk-" + "proj-" + "Tq3vX9mL2pR8sK4wZ7nB5cH1jF6gD0yAeU2iO7r"
    w(root, "index.js", f"const key = '{fake}';\nconsole.log(process.env.API_URL)\n")
    w(root, ".env", "PORT=3000\nSECRET=supersecreto\n")
    w(root, "node_modules/leftpad/index.js", "module.exports=1\n")
    commit(root, "first commit", "2026-03-01T10:00:00+02:00")
    w(root, "a.js", "1\n")
    commit(root, "update", "2026-03-01T11:00:00+02:00")
    w(root, "b.js", "2\n")
    commit(root, "fix", "2026-03-01T12:00:00+02:00")


def zip_de_repo(carpeta, prefijo="ana-pistalibre-abc1234"):
    """Los bytes de un zip como el que devuelve la API de GitHub: todo dentro de «usuario-repo-sha/» y sin .git."""
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w") as z:
        for ruta in sorted(Path(carpeta).rglob("*")):
            rel = ruta.relative_to(carpeta)
            if ".git" in rel.parts or not ruta.is_file():
                continue
            z.write(ruta, f"{prefijo}/{rel.as_posix()}")
    return salida.getvalue()


# ---------------------------------------------------------------------------
# Fase 5: export de LinkedIn y base de datos de offerscan, escritos para los tests (nunca datos reales)
LINKEDIN_BUENO = {
    "Profile.csv": (
        "Notes:\n\"Datos inventados para las pruebas\"\n\n"
        "First Name,Last Name,Maiden Name,Address,Birth Date,Headline,Summary,Industry,Zip Code,Geo Location,Twitter Handles,Websites,Instant Messengers\n"
        "Ana,Pérez,,,,Desarrolladora backend junior · Java y Spring Boot · PistaLibre con 24 tests y demo online,"
        "\"Desarrolladora recién titulada en DAW. Trabajo con Java y Spring Boot, con tests y reviso cada cambio que propone la IA antes de integrarlo. Mi proyecto destacado, PistaLibre, "
        "gestiona reservas de pistas sin solapes con 24 tests en CI y una demo online que puedes abrir desde Destacados. Antes de programar trabajé de cara al público "
        "durante tres años, y de ahí me llevo la costumbre de entender el problema de quien usa el producto. Busco mi primer puesto en un equipo de producto en "
        "Valencia o en remoto, donde aprender a llevar software a producción con revisión de código.\","
        "Software,46001,\"Valencia, Comunidad Valenciana, España\",,\"[PORTFOLIO:https://ana.github.io,OTHER:https://github.com/ana-perez]\",\n"),
    "Positions.csv": (
        "Company Name,Title,Description,Location,Started On,Finished On\n"
        "Taller Norte,Desarrolladora en prácticas,Corregí 6 incidencias en una aplicación interna en Java y añadí tests a los módulos que tocaba.,Valencia,Mar 2026,Jun 2026\n"),
    "Education.csv": (
        "School Name,Start Date,End Date,Notes,Degree Name,Activities\n"
        "IES Ejemplo,2024,2026,,Técnico Superior en Desarrollo de Aplicaciones Web,\n"),
    "Skills.csv": "Name\nJava\nSpring Boot\nPostgreSQL\nDocker\nGit\n",
    "Projects.csv": (
        "Title,Description,Url,Started On,Finished On\n"
        "PistaLibre,API de reservas con Spring Boot y 24 tests,https://github.com/ana-perez/pistalibre,2026-01,2026-03\n"),
    "Certifications.csv": "Name,Url,Authority,Started On,Finished On,License Number\nCurso de Git,,Academia Ejemplo,Jan 2026,,\n",
    "Languages.csv": "Name,Proficiency\nInglés,Professional working\n",
}
# Archivos del export que NO se pueden abrir: si algún test los lee, falla.
LINKEDIN_PROHIBIDOS = {"Connections.csv": "First Name,Last Name,Company\nSECRETO,Persona,Acme\n", "messages.csv": "FROM,TO,CONTENT\nSECRETO,otra,hola\n",
                       "Invitations.csv": "From,To\nSECRETO,otra\n"}


def escribir_export_linkedin(carpeta, extra=None, sin=(), sustituye=None):
    """Una carpeta con el export de LinkedIn de la prueba. `sin` quita archivos; `sustituye` cambia el contenido de alguno."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    contenidos = dict(LINKEDIN_BUENO, **LINKEDIN_PROHIBIDOS, **(sustituye or {}))
    for nombre, texto in contenidos.items():
        if nombre not in sin:
            (carpeta / nombre).write_bytes(b"\xef\xbb\xbf" + texto.encode("utf-8"))
    for nombre, texto in (extra or {}).items():
        (carpeta / nombre).write_bytes(texto.encode("utf-8"))
    return carpeta


def zip_de_export_linkedin(destino, miembros=None, **kw):
    """Un zip con el export de LinkedIn. `miembros` añade o cambia entradas (nombre de miembro -> texto), p. ej. rutas con `../`."""
    destino = Path(destino)
    contenidos = {n: t for n, t in dict(LINKEDIN_BUENO, **LINKEDIN_PROHIBIDOS, **(kw.get("sustituye") or {})).items() if n not in kw.get("sin", ())}
    contenidos.update(miembros or {})
    with zipfile.ZipFile(destino, "w") as z:
        for nombre, texto in contenidos.items():
            z.writestr(nombre, b"\xef\xbb\xbf" + texto.encode("utf-8"))
    return destino


def base_offerscan(ruta, ofertas=None, perfiles=("lucia",), estado="evaluated"):
    """Una SQLite con las tablas `offers` y `matches` de offerscan, con ofertas inventadas. Devuelve la ruta."""
    import json as _json
    import sqlite3
    ofertas = ofertas if ofertas is not None else [
        {"id": "o1", "title": "Desarrolladora Java junior", "company": "Acme Software", "location": "Valencia", "work_mode": "hybrid", "salary_min": 24000,
         "salary_max": 28000, "salary_currency": "EUR", "url": "https://empleo.example/o1",
         "description_md": "Requisitos: Java, Spring Boot y PostgreSQL. Se valorará Docker.", "final_score": 82.5, "bucket": "top"},
        {"id": "o2", "title": "Backend Python", "company": "Beta Labs", "location": "Madrid", "work_mode": "remote", "url": "https://empleo.example/o2",
         "description_md": "Requisitos: Python, Django y Git.", "final_score": 64.0, "bucket": "review"},
        {"id": "o3", "title": "Soporte técnico", "company": "Gamma", "location": "Sevilla", "url": "https://empleo.example/o3",
         "description_md": "Atención a clientes.", "final_score": 20.0, "bucket": "discard"},
    ]
    con = sqlite3.connect(str(ruta))
    con.execute("CREATE TABLE offers (id TEXT PRIMARY KEY, source TEXT, status TEXT, discard_reason TEXT, dedupe_group TEXT, data TEXT)")
    con.execute("CREATE TABLE matches (offer_id TEXT, junior_slug TEXT, data TEXT)")
    for o in ofertas:
        datos_oferta = {k: v for k, v in o.items() if k not in ("final_score", "bucket")}
        datos_oferta.update({"source": "ejemplo", "external_id": o["id"], "skills": [], "raw": {}})
        con.execute("INSERT INTO offers VALUES (?,?,?,?,?,?)", (o["id"], "ejemplo", o.get("status", estado), None, None, _json.dumps(datos_oferta)))
        for perfil in perfiles:
            con.execute("INSERT INTO matches VALUES (?,?,?)", (o["id"], perfil, _json.dumps(
                {"offer_id": o["id"], "junior_slug": perfil, "fit_score": 70, "stack_match": 0.5, "final_score": o["final_score"], "bucket": o["bucket"], "reasons": []})))
    con.commit()
    con.close()
    return Path(ruta)


def informe_offerscan(ruta, formato="jsonl"):
    """El informe de `offerscan report` con filas inventadas, en .jsonl o .csv (utf-8-sig)."""
    import csv as _csv
    import json as _json
    filas = [
        {"rank": 1, "title": "Desarrolladora Java junior", "company": "Acme Software", "location": "Valencia", "work_mode": "hybrid", "salary": "24000-28000 EUR",
         "source": "ejemplo", "url": "https://empleo.example/o1", "published": "2026-10-01", "offer_score": 80, "fit_score": 70, "final_score": 82.5, "bucket": "top",
         "mentoring": True, "reasons": ["Java", "Spring Boot"]},
        {"rank": 2, "title": "Backend Python", "company": "Beta Labs", "location": "Madrid", "work_mode": "remote", "salary": "", "source": "ejemplo",
         "url": "https://empleo.example/o2", "published": "2026-10-02", "offer_score": 60, "fit_score": 60, "final_score": 64.0, "bucket": "review",
         "mentoring": False, "reasons": ["Python"]},
        {"rank": 3, "title": "Soporte técnico", "company": "Gamma", "location": "Sevilla", "work_mode": "", "salary": "", "source": "ejemplo",
         "url": "https://empleo.example/o3", "published": "2026-10-03", "offer_score": 20, "fit_score": 10, "final_score": 20.0, "bucket": "discard",
         "mentoring": False, "reasons": []},
    ]
    ruta = Path(ruta)
    if formato == "jsonl":
        ruta.write_text("\n".join(_json.dumps(f, ensure_ascii=False) for f in filas) + "\n", encoding="utf-8")
    else:
        with ruta.open("w", encoding="utf-8-sig", newline="") as f:
            escritor = _csv.DictWriter(f, fieldnames=list(filas[0]))
            escritor.writeheader()
            for fila in filas:
                escritor.writerow({**fila, "reasons": " | ".join(fila["reasons"])})
    return ruta
