"""Salida en la terminal."""

from __future__ import annotations

import os
import sys
import textwrap
from typing import List, Optional, Tuple

from ..nucleo import datos
from ..nucleo.datos import senales_oferta
from ..nucleo.modelo import Informe
from ..nucleo.puntuacion import nota_potencial
from ..nucleo.textos import plural
from .bloques import MODULOS_CON_BLOQUES, Bloque, acciones_de_semana, bloques_de
from .comun import (
    PIE_TERMINAL,
    TEXTO_REQUISITO,
    agrupar_requisitos,
    causa_del_tope,
    empresas_de,
    en_tus_candidaturas,
    hay_tope,
    horas_texto,
    meta,
    oferta_de,
    plan_de,
    repos_comparados_de,
    repos_de,
    senales_de,
    tarea_siguiente,
    tareas_de,
    texto_celda,
    titulo,
)

ANCHO = 74


class Color:
    """Colores ANSI aproximados a la marca; sin efecto si el terminal no admite color."""

    def __init__(self, activo: bool):
        self.activo = activo

    def _w(self, codigo: str, s: str) -> str:
        return f"\033[{codigo}m{s}\033[0m" if self.activo else s

    def _truecolor(self) -> bool:
        return os.environ.get("COLORTERM", "") in ("truecolor", "24bit")

    def b(self, s): return self._w("1", s)
    def dim(self, s): return self._w("2", s)
    def petroleo(self, s): return self._w("38;2;20;85;107", s) if self._truecolor() else self._w("36", s)
    def cobalto(self, s): return self._w("38;2;46;94;168", s) if self._truecolor() else self._w("34", s)
    def ok(self, s): return self._w("38;2;31;122;77", s) if self._truecolor() else self._w("32", s)
    def error(self, s): return self._w("38;2;180;54;47", s) if self._truecolor() else self._w("31", s)
    def medio(self, s): return self._w("33", s)


_SIN_COLOR_GLOBAL = [False]      # `--sin-color` puesto en cualquier sitio de la orden, también en comandos que no lo declaran


def sin_color_global(valor: Optional[bool] = None) -> bool:
    """Sin argumento, si `--sin-color` está activo para toda la orden; con uno, lo fija y devuelve el valor anterior."""
    anterior = _SIN_COLOR_GLOBAL[0]
    if valor is not None:
        _SIN_COLOR_GLOBAL[0] = valor
    return anterior


def color_activo(forzar_sin_color: bool) -> bool:
    if forzar_sin_color or _SIN_COLOR_GLOBAL[0] or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _color_para(c: Color, pct: int):
    if pct >= 75:
        return c.ok
    if pct >= 50:
        return c.medio
    return c.error


def _barra(pct: int, ancho: int = 20) -> str:
    lleno = round(pct / 100 * ancho)
    return "█" * lleno + "░" * (ancho - lleno)


def _ajustar(texto: str, sangria: str) -> str:
    return textwrap.fill(texto, ANCHO, initial_indent=sangria, subsequent_indent=sangria)


def cabecera(c: Color, detalle: str = "") -> List[str]:
    linea = c.b(c.petroleo(">_ filtro junior"))
    if detalle:
        linea += c.dim("  ·  " + detalle)
    return ["", linea, c.dim("─" * ANCHO)]


def pie(c: Color) -> List[str]:
    return [c.dim("─" * ANCHO), c.dim("  " + PIE_TERMINAL), ""]


def renderizar(informe: Informe, c: Color, rutas: Optional[List[Tuple[str, object]]] = None, top: int = 5) -> str:
    """Informe completo para la terminal. `rutas` son los archivos generados: [(etiqueta, ruta)]."""
    out = cabecera(c, "  ·  ".join([titulo(informe)] + meta(informe)))
    plan = plan_de(informe)
    if plan:
        out += _plan(informe, plan, c, top)
    elif not informe.puntua:
        out += _sin_nota(informe, c, top)
    else:
        out += _con_nota(informe, c, top)
    for aviso in informe.avisos:
        out.append("")
        out.append(c.medio(_ajustar("! " + aviso, "  ")))
    if rutas:
        out.append("")
        for etiqueta, ruta in rutas:
            out.append(f"  {etiqueta}: {c.cobalto(str(ruta))}")
    out += pie(c)
    return "\n".join(out)


def _sin_nota(informe: Informe, c: Color, top: int) -> List[str]:
    out = []
    if informe.resumen:
        out.append(_ajustar(informe.resumen, "  "))
    out += _requisitos(informe, c) + _radiografia(informe, c) + _bloques(informe, c, top)
    filas = empresas_de(informe)
    if filas:
        out.append("")
        out.append(c.b(f"  {plural(len(filas), 'empresa', 'empresas')}"))
        for fila in filas[:top]:
            nombre = texto_celda(fila.get("nombre") or next(iter(fila.values()), ""))
            resto = [texto_celda(v) for k, v in fila.items() if k != "nombre" and v not in (None, "", [], 0) and not texto_celda(v).startswith("http")]
            perfiles = fila.get("perfiles")
            cifra = f"{perfiles:>3}" if isinstance(perfiles, int) and perfiles else "  –"
            detalle = " · ".join(x for x in resto if x != texto_celda(perfiles) and x != "Empresa")
            out.append(f"  {c.petroleo(cifra)}  {c.b(nombre)}" + (c.dim("  " + detalle) if detalle else ""))
            enlace = fila.get("web") or fila.get("github")
            if enlace:
                out.append(c.dim(f"       {enlace}"))
        if len(filas) > top:
            out.append(c.dim(f"  … y {len(filas) - top} más en el informe completo y en el CSV."))
    return out


def _repos(informe: Informe, c: Color) -> List[str]:
    repos = repos_de(informe)
    if not repos:
        return []
    out = ["", c.b("  Proyectos" + (" fijados" if informe.extra.get("fijados") else " más recientes"))]
    for r in repos:
        if r["nota"] is None:
            out.append(f"  {c.error(' ✗ ')}    {c.b(r['nombre'])}  " + c.dim(f"no se pudo auditar: {r['error']}"))
            continue
        nota = f"{r['nota']:>3}"
        out.append(f"  {_color_para(c, r['nota'])(nota)} {c.b(r['letra'])}  {c.b(r['nombre'])}")
        primero = r["prioridades"][0][0] if r["prioridades"] else "todo en verde"
        out.append(c.dim(_ajustar(("⚠ secreto expuesto · " if r["critico"] else "") + "primero: " + primero, "         ")))
    return out


def _oferta(informe: Informe, c: Color) -> List[str]:
    oferta = oferta_de(informe)
    if not oferta:
        return []
    demostrados, nombrados = oferta.get("demostrados"), oferta.get("nombrados")
    if demostrados is None:
        demostrados, nombrados = oferta["reconocidos"], []
    encaje = f" Encaje con tu CV: {c.b(str(round(oferta['encaje'])) + ' %')}." if oferta.get("encaje") is not None else ""
    out = ["", c.b("  Comparación con la oferta"),
           f"  La oferta pide {len(oferta['requisitos'])} requisitos que reconozco; tu CV demuestra {c.b(str(len(demostrados)))} y nombra "
           f"{c.b(str(len(nombrados)))}.{encaje}"]
    out.append(c.ok(_ajustar("✓ Demostrados: " + (", ".join(demostrados) or "ninguno"), "    ")))
    out.append(c.medio(_ajustar("~ Solo nombrados: " + (", ".join(nombrados) or "ninguno"), "    ")))
    out.append(c.error(_ajustar("✗ No aparecen: " + (", ".join(oferta["faltan"]) or "ninguno"), "    ")))
    out.append(c.dim(_ajustar("Pon un requisito solo si lo tienes, y donde lo demuestras. Si no lo tienes, no lo pongas: "
                              "se descubre en la primera pregunta técnica.", "  ")))
    return out


def _requisitos(informe: Informe, c: Color) -> List[str]:
    por_clase = agrupar_requisitos(informe)
    if not por_clase:
        return []
    out = ["", c.b("  Qué pide la oferta")]
    colores = {"demostrado": c.ok, "nombrado": c.medio, "falta": c.error, None: c.dim}
    for nombre, filas in por_clase:
        out.append(f"  {c.b(nombre)}")
        for r in filas:
            marca = {"demostrado": "✓", "nombrado": "~", "falta": "✗", None: "·"}[r["estado"]]
            texto = f"{marca} {r['tecnologia']}" + (f"  ({TEXTO_REQUISITO[r['estado']]}" + (f", cubierto por {r['por']}" if r.get("por") else "") + ")" if r["estado"] else "")
            out.append("    " + colores[r["estado"]](texto))
    if not informe.puntua:
        out.append(c.dim(_ajustar("Pasa tu CV con --cv para ver cuáles cubre.", "    ")))
    return out


def _radiografia(informe: Informe, c: Color) -> List[str]:
    senales = senales_de(informe)
    if not senales:
        return []
    tipos = senales_oferta()["tipos"]
    out = ["", c.b("  Radiografía de la oferta")]
    pinta = {"alerta": c.error, "info": c.cobalto, "positiva": c.ok}
    marca = {"alerta": "!", "info": "i", "positiva": "+"}
    for x in senales:
        out.append(f"  {pinta[x['tipo']](marca[x['tipo']])} {c.b(x['titulo'])}  {c.dim('(' + tipos[x['tipo']] + ')')}")
        out.append(_ajustar(x["explicacion"], "      "))
        out.append(c.petroleo(_ajustar("Pregunta: «" + x["pregunta"] + "»", "      ")))
    return out


def _repos_comparados(informe: Informe, c: Color) -> List[str]:
    repos = repos_comparados_de(informe)
    if not repos:
        return []
    out = ["", c.b("  Lo que demuestran tus repos")]
    for r in repos:
        out.append(_ajustar(f"{r['nombre']}: " + (", ".join(r["demuestra"]) or "nada que el CV pueda citar"), "  "))
    return out


def _recorte(texto: str, n: int) -> str:
    return texto if len(texto) <= n else texto[: n - 1].rstrip() + "…"


def _bloque_terminal(b: Bloque, c: Color) -> List[str]:
    if b.tipo == "h2":
        return ["", c.b("  " + b.texto)]
    if b.tipo == "p":
        return [(c.dim if b.suave else (lambda x: x))(_ajustar(b.texto, "  "))]
    if b.tipo == "lista":
        salida = ([c.b("  " + b.titulo)] if b.titulo else [])
        for n, x in enumerate(b.items, 1):
            salida.append(textwrap.fill(x, ANCHO, initial_indent="  " + (f"{n}. " if b.clase == "numerada" else "· "), subsequent_indent="     "))
        return salida
    if b.tipo == "tabla":
        anchos = [min(30, max(len(h), *(len(f[i]) for f in b.filas))) if b.filas else len(h) for i, h in enumerate(b.cabeceras)]
        salida = ["  " + c.b("  ".join(h.ljust(anchos[i]) for i, h in enumerate(b.cabeceras)))]
        salida += ["  " + "  ".join(_recorte(x, anchos[i]).ljust(anchos[i]) for i, x in enumerate(f)).rstrip() for f in b.filas]
        return salida
    if b.tipo == "chips":
        return ([c.b("  " + b.titulo)] if b.titulo else []) + [_ajustar(", ".join(b.items) or "ninguno", "    ")]
    if b.tipo == "tarjeta":
        salida = ["", c.b(textwrap.fill(b.titulo, ANCHO, initial_indent="  ", subsequent_indent="     "))]
        if b.etiqueta:
            salida.append(c.dim("     " + b.etiqueta))
        for nombre, texto in b.lineas:
            salida.append(c.dim(_ajustar(f"{nombre}: {texto}", "     ")))
        return salida
    if b.tipo == "codigo":
        return ["", c.b("  " + b.titulo)] + [c.petroleo(_ajustar(b.texto, "    "))] if b.titulo else [c.petroleo(_ajustar(b.texto, "    "))]
    if b.tipo == "chuleta":
        salida = ["", c.b("  Tu presentación de 2 minutos"), _ajustar(b.texto, "    "), "", c.b("  Las 5 preguntas más probables")]
        salida += [_ajustar(f"{n}. {t}", "    ") for n, (t, _) in enumerate(b.lineas, 1)]
        return salida
    return []


def _bloques(informe: Informe, c: Color, top: int) -> List[str]:
    if informe.modulo not in MODULOS_CON_BLOQUES:
        return []
    salida: List[str] = []
    for b in bloques_de(informe, hasta=max(1, top)):
        salida += _bloque_terminal(b, c)
    return salida


def _plan(informe: Informe, plan: dict, c: Color, top: int) -> List[str]:
    out = []
    if informe.puntua:
        col = _color_para(c, informe.nota)
        out.append(f"  {c.b('NOTA GLOBAL')}  {c.b(col(f'{informe.nota}/100'))}   {c.b(informe.letra)} · {informe.etiqueta}")
    out.append(_ajustar(informe.resumen, "  "))
    if hay_tope(informe):
        out.append("")
        out.append(c.error(c.b("  ⚠ Problema de seguridad grave.")) + f" La nota se limita a {datos.tope_secretos()} hasta que lo resuelvas"
                    + (f"; sin ella sería {informe.nota_sin_tope}." if informe.nota_sin_tope > informe.nota else "."))
        out.append(_ajustar(causa_del_tope(informe), "  "))
    p = plan.get("progreso")
    if p:
        d = p["delta"]
        signo = "" if d is None else " (" + (c.ok(f"+{d}") if d > 0 else c.error(str(d)) if d < 0 else c.dim("±0")) + ")"
        out += ["", c.b("  Tu progreso"), f"  Antes ({p['fecha_anterior']}): {p['nota_anterior']} → ahora {p['nota_actual']}{signo}"]
        out.append(c.ok(_ajustar("✓ Tareas resueltas: " + (", ".join(p["resueltas"]) or "ninguna todavía"), "    ")))
        if p["nuevas"]:
            out.append(c.error(_ajustar("+ Tareas nuevas: " + ", ".join(p["nuevas"]), "    ")))
    out += ["", c.b("  Tus áreas")]
    ancho = max([20] + [len(a["nombre"]) + 2 for a in plan["areas"]])      # un nombre largo («Coherencia CV y repos») no se pega a la barra
    for a in plan["areas"]:
        if a["con_datos"]:
            out.append(f"  {a['nombre']:<{ancho}}{_color_para(c, a['nota'])(_barra(a['nota']))} {a['nota']:>3}   " + c.dim(f"({a['peso']} %)"))
        else:
            out.append(f"  {a['nombre']:<{ancho}}" + c.dim("sin datos"))
    if plan["falta"]:
        out += ["", c.b("  Qué falta para completar tu nota")]
        for f in plan["falta"]:
            out.append(_ajustar(f"· {f['nombre']}: {f['motivo']}", "  "))
            out.append(c.petroleo(_ajustar("→ " + f["arreglo"], "      ")))
    t = tarea_siguiente(plan)
    out.append("")
    if t:
        crit = c.error(c.b("CRÍTICO ")) if t["critico"] else ""
        out.append(c.b("  TU SIGUIENTE PASO") + c.dim(f"   +{t['impacto']:.1f} a tu nota · unas {horas_texto(t['horas'])}"))
        out.append(f"  {crit}{c.b(t['titulo'])}")
        for ln in t["detalle"].splitlines():
            out.append(_ajustar(ln, "     "))
        out.append(c.dim(_ajustar("Por qué: " + t["por_que"], "     ")))
        out.append(c.petroleo(_ajustar("→ " + t["como"], "     ")))
        if t["ejemplo"]:
            out.append(c.dim("     Ejemplo:"))
            for ln in t["ejemplo"].splitlines():
                out.append(c.dim(_ajustar(ln, "       ")) if ln.strip() else "")
    else:
        out.append(c.ok("  Todo en verde. Es el momento de enviar tu candidatura."))
    cand = plan.get("candidaturas")
    if cand:
        v = cand.get("vencida")
        if v:
            out += ["", c.medio(_ajustar(f"Además, no lo dejes pasar: {v['accion']} · {v['empresa']}. {v['explicacion']}", "  "))]
        out += ["", c.b("  Esta semana en tus candidaturas")]
        if cand["esta_semana"]:
            for b in acciones_de_semana(cand["esta_semana"]):
                out += _bloque_terminal(b, c)
            out.append(c.dim("  (No suman horas ni nota.)"))
        else:
            out.append(_ajustar(f"Esta semana no te toca nada {en_tus_candidaturas(cand['total'])}.", "  "))
    if plan["tareas"]:
        out += ["", c.b(f"  Plan semanal ({plan['horas_semana']} h por semana)")]
        for s in plan["semanas"]:
            out.append(f"  {c.b('Semana ' + str(s['numero']))}  {c.dim(horas_texto(s['horas']) + ' · nota global estimada ')}{c.b(str(s['nota_estimada']))}")
            for t in tareas_de(plan, s["tareas"]):
                out.append(_ajustar(f"{t['orden']}. {t['titulo']} (+{t['impacto']:.1f} · {horas_texto(t['horas'])})", "    "))
        resto = tareas_de(plan, plan["mas_adelante"])
        if resto:
            out.append(f"  {c.b('Más adelante')}  " + c.dim(f"{plural(len(resto), 'tarea', 'tareas')} más en el informe completo"))
        out += ["", f"  Si haces todo el plan, tu nota global estimada es {c.b(c.ok(str(plan['nota_final_estimada'])))}."]
    return out


def _con_nota(informe: Informe, c: Color, top: int) -> List[str]:
    out = []
    col = _color_para(c, informe.nota)
    out.append(f"  {c.b('NOTA')}  {c.b(col(f'{informe.nota}/100'))}   {c.b(informe.letra)} · {informe.etiqueta}")
    out.append(_ajustar(informe.resumen, "  "))
    cmp = informe.comparacion
    if cmp:
        d = cmp.delta(informe.nota)
        signo = c.ok(f"+{d}") if d > 0 else c.error(str(d)) if d < 0 else c.dim("±0")
        fecha = f" del {cmp.fecha_anterior}" if cmp.fecha_anterior else ""
        out.append(f"  Antes{fecha}: {cmp.nota_anterior} → ahora {informe.nota} ({signo})")
        if cmp.mejorados:
            out.append(c.ok(_ajustar("✓ Arreglado: " + ", ".join(cmp.mejorados), "    ")))
        if cmp.empeorados:
            out.append(c.error(_ajustar("✗ Empeora: " + ", ".join(cmp.empeorados), "    ")))
        if not cmp.mismo_objetivo:
            out.append(c.dim("    (el informe anterior era de otro objetivo)"))
    if hay_tope(informe):
        out.append("")
        out.append(c.error(c.b("  ⚠ Problema de seguridad grave.")) + f" La nota se limita a {datos.tope_secretos()} hasta que lo resuelvas.")
        out.append(_ajustar(causa_del_tope(informe), "  "))
    if informe.categorias:
        out.append("")
        out.append(c.b("  Por categorías"))
        ancho = max(24, *(len(cat.nombre) + 2 for cat in informe.categorias))      # un nombre largo («Requisitos imprescindibles») no se pega a la barra
        for cat in informe.categorias:
            colf = _color_para(c, cat.porcentaje)
            out.append(f"  {cat.nombre:<{ancho}}{colf(_barra(cat.porcentaje))} {cat.porcentaje:>3} %")
    out += _repos(informe, c)
    out.append("")
    prioridades = informe.prioridades
    if prioridades:
        out.append(c.b("  Arregla esto primero") + c.dim("  (puntos que recuperas)"))
        for i, h in enumerate(prioridades[:top], 1):
            etiqueta = c.error(c.b("CRÍTICO ")) if h.urgente else ""
            out.append(f"  {c.b(str(i) + '.')} {etiqueta}{c.b(h.titulo)}  {c.ok(f'+{h.perdidos:g}')}")
            out.append(_ajustar(h.detalle, "     "))
            for ev in h.evidencia[:3]:
                out.append(c.dim(_ajustar("· " + ev, "       ")))
            out.append(c.dim(_ajustar("Por qué: " + h.por_que, "     ")))
            out.append(c.petroleo(_ajustar("→ " + h.como, "     ")))
            if h.ejemplo:
                out.append(c.dim("     Ejemplo:"))
                for ln in h.ejemplo.splitlines():
                    out.append(c.dim(_ajustar(ln, "       ")) if ln.strip() else "")
        if len(prioridades) > top:
            out.append(c.dim(f"  … y {plural(len(prioridades) - top, 'mejora', 'mejoras')} más en el informe completo."))
        pot = nota_potencial(informe, top)
        if pot > informe.nota:
            out.append("")
            n = min(top, len(prioridades))
            cuales = "esta" if n == 1 else f"estas {n}"
            out.append(f"  Si arreglas {cuales}, tu nota sube a {c.b(c.ok(str(pot)))}.")
    elif hay_tope(informe) or any(a.startswith("Pide experiencia") for a in informe.avisos):
        out.append(c.dim("  Nada que arreglar por tu parte, pero la nota está limitada: no es un «todo en verde»."))
    else:
        out.append(c.ok("  Todo en verde. Enhorabuena: listo para enseñarlo."))
    out += _oferta(informe, c) + _requisitos(informe, c) + _radiografia(informe, c) + _repos_comparados(informe, c)
    return out + _bloques(informe, c, 99)
