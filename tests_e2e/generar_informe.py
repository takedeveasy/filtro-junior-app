"""Lee junit.xml y resultados.json y escribe tests_e2e/salida/INFORME.md."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

HARNESS = Path(__file__).resolve().parent
SALIDA = HARNESS / "salida"

TITULOS = {
    "E2E-01": "Tamaño del zip windows < 40 MB",
    "E2E-02": "Contenido de FiltroJunior/",
    "E2E-04": "Carpeta plantillas completa y 12 mensajes",
    "E2E-05": "Sin capítulo / Junior Aumentado / ebook",
    "E2E-06": "Sin los nombres internos de palabras-prohibidas.txt (salvo excepciones)",
    "E2E-07": "LEEME.txt: 3 pasos y SmartScreen",
    "E2E-08": "Microsoft Defender sin amenazas",
    "E2E-10": "--version",
    "E2E-11": "--help lista 14 comandos",
    "E2E-12": "ayuda de cada comando con ejemplo",
    "E2E-13": "repo bueno --sin-informe",
    "E2E-14": "repo --json esquema 2",
    "E2E-15": "cv PDF --sin-informe",
    "E2E-16": "cv DOCX --json sin texto_ats",
    "E2E-17": "cv --incluir-texto con texto_ats",
    "E2E-18": "oferta junior-con-experiencia",
    "E2E-19": "oferta + CV con encaje",
    "E2E-20": "coherencia --sin-red",
    "E2E-21": "linkedin zip --sin-informe",
    "E2E-22": "entrevista repo flojo (pregunta de tests)",
    "E2E-23": "demanda con 6 ofertas",
    "E2E-24": "demanda con 4 ofertas → código 2",
    "E2E-25": "cv de archivo inexistente → código 2",
    "E2E-26": "repo --min 101 → código 1",
    "E2E-27": "comando xyz → código 2",
    "E2E-28": "exe sin argumentos abre el panel",
    "E2E-29": "inicio --no-interactivo",
    "E2E-30": "repetir inicio no borra cv/",
    "E2E-31": "plan --sin-red genera HTML/MD/historial",
    "E2E-32": "seguimiento añadir/estado/mensaje + BOM",
    "E2E-33": "importar sqlite dos veces no duplica",
    "E2E-34": "importar jsonl avisa que solo crea filas",
    "E2E-35": "importar un docx → código 2",
    "E2E-40": "el panel solo escucha en 127.0.0.1",
    "E2E-41": "GET /api/estado sin token → 403",
    "E2E-42": "POST /api/inicio sin token → 403",
    "E2E-43": "POST /api/inicio token incorrecto → 403",
    "E2E-44": "POST con Origin evil → 403",
    "E2E-45": "GET con Host evil → 403",
    "E2E-46": "recorrido de rutas no sale del árbol",
    "E2E-47": "zip de LinkedIn no escribe fuera de linkedin/",
    "E2E-48": "PUT y DELETE en / → 405",
    "E2E-49": "cuerpo > 50 MB → 413 y el proceso sigue",
    "E2E-50": "bienvenida y pie con la versión",
    "E2E-51": "formulario de inicio crea candidatura.json",
    "E2E-52": "subir CV PDF",
    "E2E-53": "informe del CV incluye «Lo que ve un ATS»",
    "E2E-54": "analizar oferta pegada",
    "E2E-55": "5 ofertas → mapa de demanda",
    "E2E-56": "offerscan integrado en Ofertas; el endpoint de importación sigue",
    "E2E-57": "elegir carpeta del repo (diálogo)",
    "E2E-57b": "alternativa API si el diálogo no se automatiza",
    "E2E-58": "añadir repo flojo y ver informes",
    "E2E-59": "entrevista de repo-flojo habla de tests",
    "E2E-60": "quitar repo-flojo",
    "E2E-61": "subir export de LinkedIn",
    "E2E-62": "privacidad del export (sin secretos ni Connections.csv)",
    "E2E-63": "Copiar al portapapeles un texto propuesto",
    "E2E-64": "guardar usuario GitHub; el token falso no se filtra",
    "E2E-65": "revisar GitHub con token real",
    "E2E-66": "buscar empresas / mensaje si falta token",
    "E2E-67": "añadir candidatura Pistas SL",
    "E2E-68": "cambiar a enviada y entrevista; Esta semana agradece",
    "E2E-69": "copiar mensaje de agradecimiento",
    "E2E-70": "candidaturas.csv con BOM y columnas",
    "E2E-71": "actualizar el plan",
    "E2E-72": "segundo plan muestra progreso",
    "E2E-73": "lista de plantillas",
    "E2E-74": "ver y guardar mensajes.md",
    "E2E-75": "guardar CV-FP.docx",
    "E2E-76": "sin errores de consola",
    "E2E-77": "sin respuestas 5xx",
    "E2E-78": "sin Traceback/Exception/undefined/null/NaN visibles",
    "E2E-79": "cerrar el panel deja el puerto libre",
    "E2E-80": "coral solo en la acción principal de cada pantalla",
    "E2E-81": "coral en informes: dev y «Tu siguiente paso»",
    "E2E-82": "sin recursos HTTP externos",
    "E2E-83": "informes offline con fuente Inter",
    "E2E-84": "360 px sin scroll horizontal",
    "E2E-85": "menú móvil a 360 px",
    "E2E-86": "corte de menú a 1199 / 1201 px",
    "E2E-87": "botones principales ≥ 40 px de alto",
    "E2E-88": "aviso de SmartScreen",
    "E2E-89": "consola y pestaña del navegador tras el doble clic",
    "E2E-90": "CV con tildes en el nombre",
}


def _de_junit(ruta: Path) -> dict:
    out = {}
    try:
        tree = ET.parse(ruta)
    except Exception:
        return out
    for caso in tree.iter("testcase"):
        nombre = caso.get("name") or ""
        m = re.search(r"e2e_(\d+[a-z]?)", nombre, re.I)
        if not m:
            continue
        eid = "E2E-" + m.group(1)
        skip = caso.find("skipped")
        fail = caso.find("failure")
        err = caso.find("error")
        if skip is not None:
            out[eid] = {"resultado": "OMITIDA", "motivo": (skip.get("message") or skip.text or "")[:400]}
        elif fail is not None:
            msg = (fail.get("message") or fail.text or "")
            tipo = "FALLO PARCIAL" if "FALLO PARCIAL" in msg else "FALLO"
            out[eid] = {"resultado": tipo, "motivo": msg[:400]}
        elif err is not None:
            out[eid] = {"resultado": "FALLO", "motivo": ((err.get("message") or err.text or "")[:400])}
        else:
            out[eid] = {"resultado": "OK", "motivo": ""}
    return out


def escribir_informe(junit: Path | None = None) -> Path:
    try:
        from conftest import MAQUINA, RESULTADOS, TEXTOS_DISTINTOS
    except Exception:
        RESULTADOS, MAQUINA, TEXTOS_DISTINTOS = {}, {}, []
    junit_datos = _de_junit(junit) if junit and Path(junit).is_file() else {}
    if (SALIDA / "resultados.json").is_file():
        try:
            RESULTADOS.update(json.loads((SALIDA / "resultados.json").read_text(encoding="utf-8")))
        except Exception:
            pass
    combinado = {}
    for eid, titulo in TITULOS.items():
        r = RESULTADOS.get(eid) or junit_datos.get(eid)
        if r:
            combinado[eid] = {
                "titulo": r.get("titulo") or titulo,
                "resultado": r.get("resultado") or "OK",
                "motivo": r.get("motivo") or "",
            }
        else:
            combinado[eid] = {"titulo": titulo, "resultado": "OMITIDA", "motivo": "no se ejecutó"}

    def n(tipo):
        return sum(1 for v in combinado.values() if v["resultado"] == tipo)

    maquina = MAQUINA or {}
    if (SALIDA / "maquina.json").is_file():
        try:
            maquina = json.loads((SALIDA / "maquina.json").read_text(encoding="utf-8"))
        except Exception:
            pass

    lineas = ["# Informe E2E · Filtro Junior 0.8.0", ""]
    lineas += [
        "## 1. Resumen",
        "",
        f"- **OK:** {n('OK')}",
        f"- **FALLO:** {n('FALLO')}",
        f"- **FALLO PARCIAL:** {n('FALLO PARCIAL')}",
        f"- **OMITIDA:** {n('OMITIDA')}",
        f"- **Total:** {len(combinado)}",
        "",
        f"- **Windows:** {maquina.get('windows', '—')}",
        f"- **Idioma:** {maquina.get('idioma', '—')}",
        f"- **Antivirus:** {maquina.get('antivirus', '—')}",
        f"- **Navegador predeterminado:** {maquina.get('navegador', '—')}",
        "",
        "## 2. Tabla de pruebas",
        "",
        "| ID | Título | Resultado | Motivo |",
        "|---|---|---|---|",
    ]
    for eid, titulo in TITULOS.items():
        v = combinado[eid]
        motivo = (v["motivo"] or "").replace("\n", " ").replace("|", "/")
        if len(motivo) > 180:
            motivo = motivo[:177] + "…"
        lineas.append(f"| {eid} | {v['titulo'] or titulo} | {v['resultado']} | {motivo} |")

    fallos = {k: v for k, v in combinado.items() if v["resultado"] in ("FALLO", "FALLO PARCIAL")}
    lineas += ["", "## 3. Fallos", ""]
    if not fallos:
        lineas.append("Ninguno.")
    else:
        for eid, v in fallos.items():
            lineas += [f"### {eid} · {v['titulo']}", ""]
            lineas.append(f"**Resultado:** {v['resultado']}")
            lineas.append("")
            lineas.append("**Qué se esperaba y qué pasó:**")
            lineas.append("")
            lineas.append(v["motivo"] or "(sin detalle)")
            lineas.append("")
            evs = []
            try:
                from conftest import EVIDENCIAS as EV
                evs = EV.get(eid, [])
            except Exception:
                evs = []
            extra = SALIDA / "registros" / f"{eid}.txt"
            if extra.is_file():
                evs = evs + [extra.read_text(encoding="utf-8", errors="replace")[:3000]]
            if evs:
                lineas.append("**Evidencia:**")
                lineas.append("")
                lineas.append("```")
                lineas.append("\n".join(evs)[:4000])
                lineas.append("```")
                lineas.append("")
            lineas.append("**Cómo reproducirlo a mano:**")
            lineas.append("")
            lineas.append(f"Repite el paso descrito para {eid} en `docs/pruebas/PLAN-PRUEBAS-E2E.md` sobre el zip del comprador, con PATH sin python ni git.")
            lineas.append("")

    lineas += ["## 4. Textos distintos al del plan", ""]
    if TEXTOS_DISTINTOS:
        for t in TEXTOS_DISTINTOS:
            lineas.append(f"- {t}")
    else:
        lineas.append("Ninguno registrado.")
    lineas += ["", "## 5. Capturas para la guía PDF", ""]
    caps = sorted((SALIDA / "capturas").rglob("*.png")) if (SALIDA / "capturas").exists() else []
    if not caps:
        lineas.append("No hay capturas.")
    else:
        lineas.append("| Archivo | Qué muestra |")
        lineas.append("|---|---|")
        for c in caps:
            rel = c.relative_to(SALIDA).as_posix()
            lineas.append(f"| `{rel}` | {c.stem.replace('-', ' ')} |")
    lineas.append("")
    destino = SALIDA / "INFORME.md"
    destino.write_text("\n".join(lineas), encoding="utf-8")
    return destino


if __name__ == "__main__":
    escribir_informe(SALIDA / "junit.xml")
