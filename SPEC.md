# Especificación de Filtro Junior

Producto de **takedeveasy**. Proyecto nuevo, construido desde cero en este repositorio. Reutiliza la lógica ya probada de `tde-audit` 1.3.0 (comprobaciones, lectura de CV, perfil de GitHub, radar y sus tests), que queda congelado como referencia y no se modifica.

## 1. Visión del producto

Filtro Junior es una aplicación local para juniors que buscan su primer empleo de desarrollo en España. Revisa su CV, sus repositorios, su perfil de GitHub y las ofertas que le interesan, y le dice **qué hacer cada semana para pasar el filtro de las empresas**: el ATS, la persona de selección y el tech lead.

Se entrega como un `.zip`: se descomprime, se abre con doble clic y funciona sin instalar nada, sin cuentas y sin IA. Va acompañado de una guía de uso en PDF. Nada de lo que analiza sale del ordenador del usuario.

### Usuarios

- Juniors de FP (DAW/DAM), bootcamp, grado o autodidactas, sin experiencia previa con la terminal.
- Usuarios avanzados que lo usan en su CI para que su repo no baje de nota.

### Principios

1. **Un solo «siguiente paso».** Cada pantalla y cada informe empiezan por la acción que más sube la nota.
2. **Cada hallazgo se explica solo:** qué falla, por qué importa a quien te evalúa y cómo arreglarlo, con un ejemplo. No remite a ningún libro ni capítulo.
3. **Local y privado.** Sin red salvo cuando el usuario lo pide (clonar una URL, `--online`, GitHub). Los informes no cargan recursos externos.
4. **Nada que instalar.** Ni Python, ni `git`, ni `pdftotext` para el usuario final (fases 3 y siguientes).
5. **Determinista y calibrado.** La misma entrada da la misma nota; los cambios de nota se detectan con corpus de calibración.

### Hoja de ruta

| Fase | Contenido | Estado |
|---|---|---|
| **1 · Cimientos** | Modelo único de hallazgo, motor de informes único, marca takedeveasy, sin referencias al ebook, comando `filtro` | **Este documento** |
| 2 · Plan de acción | `filtro plan`, carpeta `mi-candidatura/`, nota global, historial y progreso | Pendiente de spec |
| 3 · Zip | Panel web local (stdlib), ejecutables PyInstaller por sistema, `pypdf` incluido, repos sin `git` | Pendiente de spec |
| 4 · Diferencial | Oferta avanzada (imprescindible/deseable, nombrado/demostrado, radiografía de la oferta), CV ↔ repos, vista ATS | Pendiente de spec |
| 5 · Bucle semanal | LinkedIn (export oficial), entrevista desde tu repo, mapa de demanda, seguimiento y mensajes, importar `offerscan` | Sección 6 |
| — · Guía PDF | Cómo usar la herramienta, con capturas del panel terminado | Tras la fase 3 |

---

## 2. Fase 1 · Cimientos

### Objetivo

Construir la base del producto, preparada para el plan de acción, sin cambiar lo que mide `tde-audit` 1.3.0: los cuatro módulos actuales (repo, CV, perfil de GitHub y empresas) producen el **mismo tipo de resultado**, se pintan con **un solo motor de informes** con la identidad de takedeveasy, y se usan con un comando `filtro` con subcomandos claros.

### Alcance

Incluido:

- Renombrar el producto, el paquete y el comando (sección 2.1).
- Modelo único de hallazgo e informe para todos los módulos (2.2).
- Motor de informes único: terminal, HTML, Markdown y JSON (2.3).
- Identidad visual de takedeveasy en informes y terminal (2.4).
- Quitar toda referencia al ebook y a capítulos (2.5).
- Pasar a ficheros de datos los textos y diccionarios (2.6).
- Reorganizar el código en módulos (2.7).
- Formato del tracker con fuente de verdad propia (2.8).

Fuera de alcance (fases siguientes):

- Panel web, ejecutables, zip y guía PDF.
- `filtro plan`, nota global y carpeta `mi-candidatura/`.
- Comprobaciones nuevas o cambios en los pesos: **las notas no cambian en esta fase**.
- Revisar el contenido de `kit-cv/` y fusionarlo con `carrera-junior`.

### 2.1 Nombre, paquete y comando

| En tde-audit 1.3.0 | En Filtro Junior |
|---|---|
| Proyecto `tde-audit` | **Filtro Junior** (`filtro-junior` en `pyproject.toml`, versión **0.1.0** hasta la primera entrega) |
| Paquete `tde_audit` | `filtro_junior` |
| `tde-audit [ruta]` | `filtro repo [ruta]` |
| `tde-audit perfil <usuario>` | `filtro github <usuario>` |
| `tde-audit cv <archivo>` | `filtro cv <archivo>` |
| `tde-audit radar …` | `filtro empresas …` |
| `--perfil portfolio\|empresa\|libreria` | `--tipo portfolio\|empresa\|libreria` (deja de chocar con el comando de perfil) |

- **`filtro` sin argumentos** muestra la portada: el nombre con el logo en texto, una línea por comando con lo que hace y un ejemplo para empezar. Termina con código 0.
- **`filtro --help`** empieza por la lista de comandos. Cada comando tiene su propia ayuda (`filtro cv --help`) con sus opciones y ejemplos.
- **Opciones comunes** con el mismo nombre y significado en todos los comandos que las admiten: `--html`, `--md`, `--json`, `--sin-informe`, `--abrir`, `--sin-color`, `--online`, `--min`.
- **Requisitos que faltan, antes de fallar.** Si un comando necesita algo que no está (token de GitHub, `pdftotext`/`pypdf`, `git`), el mensaje dice qué falta y cómo conseguirlo en una línea por sistema operativo. Nunca un traceback.
- **Sin compatibilidad con `tde-audit`:** es un producto nuevo; no hay alias ni se aceptan sus opciones antiguas.
- Códigos de salida sin cambios: 0 correcto, 1 nota por debajo de `--min`, 2 error de uso o de entrada.

### 2.2 Modelo único

Todos los módulos devuelven un `Informe` hecho de `Hallazgo`s. Sustituye a `checks.Outcome`/`Result`, `cv.Check` y `profile.ProfileCheck`.

```python
Estado = Literal["ok", "parcial", "falla", "no-aplica"]
Gravedad = Literal["critica", "alta", "media", "baja"]
Esfuerzo = Literal["rapido", "medio", "largo"]   # < 30 min · unas horas · varios días

@dataclass
class Hallazgo:
    id: str                    # con espacio de nombres: "repo.tests", "cv.una-pagina", "github.bio"
    modulo: str                # repo | cv | github | empresas
    categoria: str             # p. ej. "seguridad"; en CV y GitHub, una única categoría
    titulo: str
    peso: float
    fraccion: Optional[float]  # 0..1; None = no aplica
    detalle: str               # lo encontrado en este caso concreto
    por_que: str               # por qué le importa a quien evalúa
    como: str                  # cómo arreglarlo (el caso concreto manda sobre el genérico)
    evidencia: List[str]       # rutas, líneas del CV, commits…
    gravedad: Gravedad
    esfuerzo: Esfuerzo
    critico: bool = False      # activa el tope por secretos

    estado: Estado             # derivado de fraccion: >= 0.999 ok, > 0 parcial, 0 falla
    puntos: float              # derivado: peso * fraccion
    perdidos: float            # derivado: peso - puntos

@dataclass
class Informe:
    modulo: str
    objetivo: str              # ruta, URL, archivo de CV o usuario
    nota: int                  # 0..100
    nota_sin_tope: int
    letra: str                 # A..E
    etiqueta: str              # «Listo para enviar»…
    resumen: str
    categorias: List[Categoria]
    hallazgos: List[Hallazgo]
    avisos: List[str]          # notas de lectura, límites del análisis
    extra: Dict[str, Any]      # datos propios del módulo (encaje con la oferta, repos del perfil…)
    comparacion: Optional[Comparacion]
    version: str
    fecha: str                 # ISO 8601

    prioridades: List[Hallazgo]  # derivado, ver abajo
```

Reglas:

- **Estados.** El CV pasa de `ok/aviso/fallo` a `ok/parcial/falla` con `aviso` = fracción 0,5, de modo que su nota no cambia.
- **Prioridades** (las mismas para todos los módulos): hallazgos `parcial` o `falla` ordenados por crítico primero, luego gravedad, luego puntos perdidos y, a igualdad, esfuerzo menor primero.
- **Gravedad y esfuerzo** se asignan por comprobación en los ficheros de datos (2.6). La gravedad respeta el orden actual de prioridades para que la lista de cada informe no cambie de forma visible.
- **Tope por secretos** y recálculo sobre las comprobaciones que aplican: sin cambios.
- `filtro github` sigue auditando cada repo destacado; cada uno es un `Informe` de módulo `repo` dentro de `extra["repos"]`.
- `filtro empresas` no puntúa: devuelve un `Informe` sin nota (`nota = -1`, sin letra) con las empresas en `extra`; el motor de informes sabe pintarlo.

### 2.3 Motor de informes único

Un solo paquete `informes/` con cuatro salidas que aceptan cualquier `Informe`:

- **Terminal:** cabecera de marca, nota y letra, barras por categoría, «Arregla esto primero» con las N prioridades (`--top`, 5 por defecto), rutas de los archivos generados y pie de marca.
- **HTML:** un único archivo autocontenido (2.4). Secciones: cabecera, nota, **siguiente paso** (la primera prioridad, destacada), prioridades, todas las comprobaciones por categoría y pie.
- **Markdown:** misma estructura que el HTML, apto para una issue o un PR.
- **JSON** con esquema versionado y común:

```json
{
  "herramienta": "filtro-junior",
  "esquema": 2,
  "version": "0.1.0",
  "modulo": "repo",
  "objetivo": "…",
  "fecha": "…",
  "nota": 90, "nota_sin_tope": 90, "letra": "A", "etiqueta": "…",
  "categorias": [ { "id": "…", "nombre": "…", "puntos": 0, "max": 0, "porcentaje": 0 } ],
  "hallazgos": [ { "id": "repo.tests", "estado": "ok", "…": "…" } ],
  "prioridades": ["repo.demo", "…"],
  "avisos": [],
  "extra": {}
}
```

- `--comparar` acepta un JSON de esquema 2 generado antes por el mismo módulo; cualquier otro archivo da un error claro y código 2.
- Los módulos no generan texto de presentación: solo devuelven el `Informe`. No existe ningún equivalente a los `report_*.py` de tde-audit.

### 2.4 Identidad visual takedeveasy

Fuente de verdad: la carpeta `takedeveasy-marca` del propietario (guía de marca, `colores/colores.css`, `logos/`). La guía está copiada en `docs/guia-de-marca.md` y los recursos ya están en `src/filtro_junior/marca/` (`colores.css`, `icono.svg`, `fuentes/` y `LEEME.md`). El producto se presenta como **«Filtro Junior · por takedeveasy»**.

**Colores** (tokens de `colores.css`, usados siempre por variable, nunca en hexadecimal suelto):

| Uso en informes | Token |
|---|---|
| Fondo de página | `--tde-crema` |
| Texto, titulares, logo | `--tde-petroleo` |
| Enlaces y botones | `--tde-cobalto` (hover `#254B85`) |
| Paneles, chips, fondo de barras | `--tde-hielo` |
| Cabecera de impacto y bloques de terminal | `--tde-tinta` con texto crema |
| Estado `ok` | `--tde-ok` |
| Estado `falla` y alerta de secretos | `--tde-error` |
| Estado `parcial` | `--tde-petroleo` sobre `--tde-hielo` (sin colores nuevos fuera de la marca) |
| `no-aplica` | petróleo al 60 % de opacidad |

- **El coral es exclusivo:** solo en la sílaba «dev» del wordmark y en **un** elemento por informe, el bloque «Tu siguiente paso». Nunca en texto pequeño. Las alertas no usan coral.
- Se sustituyen los colores propios de 1.3.0 que no son de la marca (`--warn #C98A10`, `--bad #C4453A`, `--ok #2F8F5B` y los fondos derivados).

**Tipografía:** Space Grotesk (titulares y nota), Inter (texto, 16 px, interlineado 1,6), Space Mono (ids, versiones, rutas, cifras).

- Los informes no pueden pedir nada a internet (principio 3), así que **no se usa el `@import` de Google Fonts**. Las tres familias se incluyen en `marca/fuentes/` en `woff2` (licencia OFL, que se copia junto a ellas) y se incrustan en el HTML como `data:` URI, limitadas a los pesos que se usan (Space Grotesk 500/700, Inter 400/500/600, Space Mono 400/700). Con `font-family` de respaldo del sistema si faltan.
- Ya están descargadas en `marca/fuentes/` (Fontsource 5.3.0, subconjunto latino) con sus licencias.

**Logo:**

- Icono `>_` en SVG en `marca/icono.svg` (ya creado; versión clásica: fondo petróleo, chevron coral, guion crema). Los PNG de 1024 px de la marca no se incrustan: pesan demasiado para cada informe.
- Wordmark como texto en Space Grotesk 700: `take`**`dev`**`easy`, con «dev» en coral, según `logos/banners1.png` (fondo crema) y `logos/banners3.png` (fondo petróleo).
- Cabecera del HTML: icono + «Filtro Junior» + «por takedeveasy». Favicon: el icono SVG. Tamaño mínimo del icono 28 px y área de respeto igual a la altura del guion, como pide la guía.

**Terminal:** cabecera `>_ filtro junior` y pie `takedeveasy · tus datos no salen de tu ordenador`. Colores ANSI aproximados a la marca solo si el terminal admite color y no hay `--sin-color` ni `NO_COLOR`.

### 2.5 Sin ebook

- No se porta `ebook.py` ni ninguna línea «📖 Capítulo…», en ningún formato ni en el JSON.
- Los textos que se apoyaban en el capítulo («las reglas del capítulo 12», «la lista de 50 empresas del capítulo 14») se reescriben para que se entiendan solos.
- Cada hallazgo que no esté `ok` muestra siempre **por qué importa** y **cómo arreglarlo**. Donde el «cómo» sea abstracto, se añade un ejemplo concreto (p. ej. una línea de CV reescrita, un nombre de commit).
- Pies y cabeceras: «takedeveasy · El Junior Aumentado» pasa a «Filtro Junior · takedeveasy».
- `README.md` y `CHANGELOG.md` se escriben nuevos y no mencionan el pack, sus niveles ni el libro.

### 2.6 Contenido en ficheros de datos

En `src/filtro_junior/datos/`, en JSON, cargado con `importlib.resources`:

| Fichero | Contenido |
|---|---|
| `comprobaciones.json` | Por cada id: título, peso, categoría, por qué, cómo, ejemplo, gravedad, esfuerzo, crítico |
| `notas.json` | Tramos de letra, etiquetas y resúmenes |
| `tipos_repo.json` | Lo que deja de contar en `portfolio`, `empresa` y `libreria` |
| `tecnologias.json` | El diccionario actual de `terms.py` (nombre visible y expresión regular) |
| `tracker.json` | Columnas del CSV de candidaturas (2.8) |

- La lógica de cada comprobación sigue en Python; los textos y los pesos, no.
- Un test comprueba que cada comprobación registrada tiene su entrada de datos y al revés, y que cada expresión regular compila.

### 2.7 Organización del código

```
src/filtro_junior/
  __init__.py, __main__.py
  cli.py                 # parser de `filtro` y despacho a subcomandos
  nucleo/
    modelo.py            # Hallazgo, Informe, Categoria, Comparacion
    puntuacion.py        # nota, tope, prioridades, comparación (antes scoring.py)
    datos.py             # carga de datos/*.json
  modulos/
    repo/                # lectura (repo.py), comprobaciones partidas por categoría, arreglos (fixer.py)
    cv/                  # lectura de documentos, reglas, encaje con la oferta
    github/              # perfil y repos destacados
    empresas/            # radar
  informes/              # terminal.py, html.py, markdown.py, json.py, plantilla HTML y CSS
  red.py                 # antes net.py
  marca/                 # colores.css, icono.svg, fuentes/
  datos/                 # 2.6
```

- `checks.py` (1.009 líneas) se divide por categoría: `primera_impresion.py`, `calidad.py`, `ci.py`, `seguridad.py`, `historial.py`, `documentacion.py`.
- Sigue sin dependencias externas en tiempo de ejecución ([ADR 0001](docs/adr/0001-sin-dependencias.md)).

### 2.8 Formato del tracker

En tde-audit, `test_csv_tiene_el_formato_del_tracker` leía `../carrera-junior/seguimiento/candidaturas.csv` y fallaba porque las columnas no coinciden. Filtro Junior pasa a ser la **fuente de verdad** del formato del tracker (lo usará en la fase 5): las columnas se definen en `datos/tracker.json`, `filtro empresas` las usa y el test compara contra ese fichero, no contra otro repositorio. Alinear `carrera-junior` es tarea aparte.

### Restricciones

- Python 3.9+ y la biblioteca estándar en tiempo de ejecución; `git` del sistema para repos (hasta la fase 3).
- Windows, macOS y Linux, también con la salida redirigida.
- Todo lo publicado va con la identidad **takedeveasy** (autor del paquete, commits y repositorio).

### Criterios de aceptación

1. **Las notas no cambian respecto a tde-audit 1.3.0.** Se portan `scripts/calibrar.py` y `scripts/calibracion.json` y no muestran diferencias; los tests de tde-audit de repo, CV, perfil y radar se portan adaptados solo en nombres, sin tocar las notas esperadas.
2. **Modelo único.** Los cuatro módulos devuelven `Informe`; no existe ningún otro tipo de resultado.
3. **JSON común.** Todo `--json` tiene `herramienta = "filtro-junior"` y `esquema = 2`, y la misma forma en todos los módulos.
4. **`--comparar`** funciona con un JSON de esquema 2 del mismo módulo y rechaza cualquier otro con código 2.
5. **Sin ebook.** `grep -riE "cap[ií]tulo|junior aumentado|ebook" src tests README.md` no devuelve nada.
6. **Comandos.** `filtro` sin argumentos y `filtro --help` muestran la lista de comandos; `filtro repo|cv|github|empresas --help` muestran su ayuda. Con un requisito ausente (sin token en `empresas`, sin lector de PDF en `cv`), el mensaje dice qué falta y cómo conseguirlo, y sale con código 2.
7. **Sin restos de tde-audit.** `grep -riE "tde-audit|tde_audit" src tests` no devuelve nada; el README solo lo menciona como origen.
8. **HTML autocontenido.** El informe abre sin conexión con las fuentes y el logo de la marca; no contiene ninguna URL de recursos externos (`<link>`, `@import`, `src="http`), solo los enlaces que vienen del propio análisis.
9. **Marca.** Los colores del HTML salen solo de los tokens de `colores.css`; el coral aparece únicamente en el «dev» del wordmark y en el bloque «Tu siguiente paso».
10. **Datos.** Cada comprobación tiene su entrada en `datos/comprobaciones.json` con gravedad y esfuerzo, y el test de coherencia pasa.
11. `python -m unittest discover -s tests` y `ruff check .` pasan en Python 3.9 y 3.12, sin depender de otros repositorios de la máquina.

### Decisiones abiertas

- **Repositorio en GitHub:** crear `takedeveasy-pro/filtro-junior` (privado). Lo hace el propietario cuando quiera publicarlo.
- **ADR 0001** se reformula en la fase 3 («nada que el usuario tenga que instalar»), cuando entren `pypdf` y PyInstaller.

---

## 3. Fase 2 · Plan de acción

### Objetivo

Que el usuario no tenga que decidir qué comando ejecutar ni qué arreglar: configura una vez su candidatura, ejecuta `filtro plan` y recibe **su nota global, su siguiente paso y un plan por semanas** que junta lo que encuentran todos los módulos. Al volver, ve qué ha mejorado.

### Alcance

Incluido: `filtro inicio`, la carpeta `mi-candidatura/`, `filtro plan`, nota global, plan semanal, historial y progreso, y gravedades reales por comprobación.

Fuera de alcance: panel web y zip (fase 3), comprobaciones nuevas (fase 4), seguimiento de candidaturas (fase 5).

### 3.1 Carpeta `mi-candidatura/`

```
mi-candidatura/
  candidatura.json      # perfil del usuario (ver abajo)
  cv/                   # su CV (el más reciente por fecha de modificación es el que cuenta)
  ofertas/              # ofertas que le interesan, una por .txt
  historial/            # un JSON de esquema 2 por ejecución y módulo: AAAA-MM-DD-HHMM-<modulo>[-<objetivo>].json
  plan.html, plan.md    # último plan generado
```

`candidatura.json`:

```json
{
  "esquema": 1,
  "nombre": "Lucía Ramos",
  "formacion": "fp | bootcamp | grado | autodidacta",
  "stack": ["Java", "Spring Boot"],
  "ciudad": "Valencia",
  "github": "lucia-ramos",
  "repos": ["C:/proyectos/pistalibre", "https://github.com/lucia-ramos/turnos"],
  "horas_semana": 10
}
```

- Se busca en este orden: `--carpeta RUTA`, `./mi-candidatura`, `~/mi-candidatura`. Si no existe, `filtro plan` propone ejecutar `filtro inicio` y sale con código 2.
- Los nombres de valores de `formacion` y de `stack` se validan contra `datos/` (el stack, contra `tecnologias.json`), con un mensaje claro si no se reconocen.

### 3.2 `filtro inicio`

Asistente en la terminal de **como máximo 7 preguntas** (nombre, formación, stack, ciudad, usuario de GitHub, repos que enseña, horas por semana) con valores por defecto y validación en cada respuesta. Al terminar:

- crea `mi-candidatura/` con su estructura y `candidatura.json`;
- si se le pasa `--cv RUTA`, copia el CV a `cv/`;
- dice en tres líneas qué hacer ahora (meter el CV y ofertas, ejecutar `filtro plan`).

Si la carpeta ya existe, ofrece editar las respuestas actuales; nunca borra `cv/`, `ofertas/` ni `historial/`. `--no-interactivo` con opciones (`--nombre`, `--formacion`…) para tests y para el panel de la fase 3.

### 3.3 `filtro plan`

1. Lee `candidatura.json` y ejecuta los módulos que tengan datos: `repo` para cada repo, `cv` con el CV (y con cada oferta de `ofertas/` como encaje), `github` si hay usuario. `--sin-red` omite lo que necesita red (`github` y repos por URL) y lo dice.
2. Guarda cada `Informe` en `historial/`.
3. Calcula la nota global y el plan.
4. Muestra el resultado en la terminal y escribe `plan.html` y `plan.md` en la carpeta (y `--json` si se pide, `modulo = "plan"`).

Un módulo que falla (CV ilegible, repo inexistente, sin red) no tumba el plan: su área queda como «sin datos» con el motivo y el arreglo, y el resto sigue.

### 3.4 Nota global

| Área | Peso | De dónde sale |
|---|---|---|
| CV | 35 | Nota de `filtro cv` sin oferta |
| Proyectos | 35 | Media de las notas de `filtro repo` de sus repos (como mucho los 3 mejores) |
| GitHub | 20 | Nota de perfil de `filtro github` |
| Encaje con ofertas | 10 | Media del porcentaje de requisitos de cada oferta que nombra el CV |

- Un área sin datos no cuenta: la nota se recalcula sobre las que tienen datos, y el informe dice qué falta para completarla.
- Tope por secretos: si algún repo tiene un hallazgo crítico, la nota global se limita a 49, igual que en un repo.
- Letras y etiquetas: los mismos tramos de `notas.json`, con textos propios del plan.

### 3.5 Plan semanal

- **Tareas.** Cada hallazgo `parcial` o `falla` de todos los informes es una tarea. El mismo id en varios repos se agrupa en una tarea («Añade tests · en pistalibre y turnos»).
- **Impacto.** Puntos que recupera la tarea en la **nota global** (los puntos perdidos en su informe × peso del área ÷ 100, sumados si está agrupada).
- **Orden.** Críticas primero; después gravedad; después impacto ÷ horas de esfuerzo, de mayor a menor.
- **Horas por esfuerzo:** rápido 0,5 h, medio 3 h, largo 8 h (en `datos/`).
- **Semanas.** Se rellenan en orden hasta `horas_semana`; una tarea más larga que la semana ocupa una semana entera. Se muestran 4 semanas y el resto en «Más adelante».
- **Tu siguiente paso:** la primera tarea, con el porqué, el cómo y el ejemplo completos. Es el único elemento en coral del plan.
- Cada semana indica la nota global estimada al terminarla.

### 3.6 Gravedades reales

Se revisa `gravedad` en `comprobaciones.json` para todas las comprobaciones (hoy todo es `media` salvo las críticas):

- `critica`: secretos expuestos.
- `alta`: lo que hace que te descarten en la primera criba (CV que no pasa el texto plano, de más de una página o sin proyecto; repo sin README útil, sin forma de arrancarlo, sin demo o sin tests; GitHub sin repos fijados).
- `media`: lo que resta en la revisión técnica.
- `baja`: detalles (nombre del archivo del CV, licencia, capturas…).

Las **notas no cambian**; el **orden de prioridades de cada informe sí puede cambiar**, y los tests que fijaban el orden de 1.3.0 se actualizan a propósito.

### 3.7 Progreso

Al ejecutar `filtro plan` con historial previo, el plan muestra arriba: nota global anterior y actual, tareas resueltas desde la última vez y tareas nuevas. Con `filtro plan --historial` se lista la evolución de la nota global por fecha.

### Criterios de aceptación

1. `filtro inicio --no-interactivo …` crea la carpeta y un `candidatura.json` válido; repetirlo no borra nada de `cv/`, `ofertas/` ni `historial/`.
2. `filtro plan` con CV, dos repos y una oferta (sin red) genera la nota global, las 4 semanas y «Tu siguiente paso», y guarda cada informe en `historial/`.
3. Con un área sin datos, la nota se recalcula sobre el resto y el plan dice qué falta. Un módulo que falla no detiene el plan.
4. Un secreto en cualquier repo limita la nota global a 49 y su tarea va la primera.
5. La misma tarea en dos repos aparece una vez, agrupada, con el impacto sumado.
6. Ninguna semana supera `horas_semana`, salvo una tarea sola más larga que la semana.
7. Tras arreglar algo y volver a ejecutar, el plan muestra la nota anterior, la actual y la tarea resuelta.
8. Las notas de `repo`, `cv` y `github` no cambian (tests y `calibrar.py`); los cambios de orden por las nuevas gravedades están cubiertos por tests actualizados.
9. `plan.html` cumple las reglas de la fase 1: autocontenido, marca takedeveasy y coral solo en el wordmark y en «Tu siguiente paso».
10. Tests y `ruff` pasan; ningún test depende de la red ni de otros repositorios.

---

## 4. Fase 3 · El zip

### Objetivo

Que un junior sin conocimientos de terminal descomprima un `.zip` en Windows, macOS o Linux, haga doble clic y use Filtro Junior desde el navegador, sin instalar Python, `git` ni `pdftotext`.

### Decisiones

- **Windows** (10 y 11, x64), **macOS** (`macos-latest`) y **Linux** (x64). Cada sistema tiene su zip; se construyen en la CI al crear una etiqueta `v*`.
- **Sin firma de código.** El `LEEME.txt` explica el aviso de SmartScreen en Windows («Más información → Ejecutar de todas formas») y el aviso del Mac («clic derecho → Abrir»).
- **Un solo ejecutable** por zip: `FiltroJunior.exe` en Windows, `FiltroJunior` en macOS y Linux. Sin argumentos abre el panel; con argumentos funciona como la CLI (`FiltroJunior.exe plan` / `FiltroJunior plan`).
- **Construcción local** con PyInstaller en modo carpeta (`--onedir`): arranca más rápido y da menos falsos positivos de antivirus que `--onefile`.

### 4.1 Contenido del zip

```
FiltroJunior/
  FiltroJunior.exe          ← doble clic (en macOS y Linux: FiltroJunior)
  LEEME.txt                 ← 3 pasos y el aviso del sistema, con lenguaje no técnico
  plantillas/               ← plantillas de CV (docx, pdf, tex), linkedin.md, mensajes.md
  mi-candidatura/           ← vacía; aquí se guardan sus datos
  _internal/                ← archivos del programa (el LEEME dice que no se toquen)
```

- Cuando se ejecuta empaquetado, la carpeta `mi-candidatura/` que se usa por defecto es la que está junto al ejecutable (se añade al principio del orden de búsqueda de 3.1).
- Las plantillas salen de `tde-audit/kit-cv/` (solo lectura). Se quitan de sus textos todas las referencias al libro, a capítulos y al pack. No se copia `fuentes/generar.py`.

### 4.2 Panel web local

- **`filtro panel`** (y el doble clic sin argumentos) arranca un servidor con `http.server` de la biblioteca estándar, **solo en `127.0.0.1`**, en un puerto libre, y abre el navegador.
- **Seguridad:** un token aleatorio por sesión en la URL y en cada petición que cambia algo (POST); sin él, 403. Así ninguna web abierta en el navegador puede usar el panel. No se sirven archivos fuera de las rutas del panel.
- **La ventana de consola** dice «Filtro Junior está abierto en tu navegador. Cierra esta ventana para salir» y muestra la URL por si el navegador no se abre.
- **HTML, CSS y JS propios**, sin frameworks ni CDN, con la marca de la fase 1 (fuentes y logo incrustados, tokens `--tde-*`, coral solo en el wordmark y en la acción principal de cada pantalla). Usable con una ventana estrecha (mínimo 360 px).

Pantallas:

1. **Bienvenida / Inicio.** Sin `candidatura.json`: el asistente de `filtro inicio` como formulario de una sola página. Con él: el último plan (nota global, «Tu siguiente paso», semanas, progreso) y el botón **Actualizar mi plan** (acción principal).
2. **Mi CV.** Subir el CV (arrastrar o elegir archivo; se copia a `cv/`), ver su informe y **pegar una oferta** (se guarda en `ofertas/` con un nombre a partir de su primera línea) para ver el encaje.
3. **Mis proyectos.** Añadir repos por **«Elegir carpeta»** (abre el selector de carpetas del sistema desde el servidor con `tkinter`) o por URL; quitarlos; ver el informe de cada uno.
4. **GitHub.** Usuario y token opcional (se guarda solo en `candidatura.json` de su máquina, nunca en informes ni historial); ver su informe.
5. **Empresas.** Ciudad y lenguajes; necesita token; muestra la lista y descarga el CSV.
6. **Plantillas.** Lista de `plantillas/` con un botón para abrir cada una.

- Los informes se muestran con el HTML del motor de la fase 1.
- Las operaciones largas (plan, GitHub, empresas) muestran progreso y no bloquean el panel; si fallan, se ve el mensaje claro del módulo, nunca un traceback.

### 4.3 Sin requisitos del sistema

- **PDF:** `pypdf` se incluye en el ejecutable (dependencia opcional `filtro-junior[pdf]` para quien instale con pip). Se usa su modo *layout* para detectar columnas cuando no hay `pdftotext`. Las notas de las plantillas de `kit-cv` deben coincidir con las obtenidas con `pdftotext`; si alguna difiere, se documenta.
- **Repos sin `git`:** con una URL de GitHub y sin `git`, se descarga el código con la API (zip del repositorio) y las comprobaciones de historial quedan como «no aplica» con un aviso que explica cómo instalar `git` para tenerlas. Con una carpeta local y sin `git`, igual que en la fase 1.
- **ADR 0001** se reformula: «nada que el usuario tenga que instalar»; `pypdf` es la única dependencia y es opcional fuera del ejecutable.

### 4.4 Construcción

- `scripts/construir.py`: genera `dist/FiltroJunior/` con PyInstaller (icono `.ico` en Windows, generado a partir de `marca/icono.svg`), copia el `LEEME.txt` de esa plataforma y `plantillas/`, crea `mi-candidatura/` vacía y comprime `FiltroJunior-<versión>-<windows|macos|linux>.zip`.
- PyInstaller y `pypdf` van como dependencias de desarrollo (`[project.optional-dependencies] build`).
- `.github/workflows/release.yml`: al crear una etiqueta `v*` construye y publica los tres zips (`windows-latest`, `macos-latest`, `ubuntu-latest`).

### 4.5 Licencia

Filtro Junior es gratis y de código abierto (licencia MIT, `docs/PLAN-LANZAMIENTO.md`). No hay zip por comprador ni `licencia.json`.
El sistema de licencias de compra se retiró el 26-11-2026.

### Criterios de aceptación

1. En Windows, el zip descomprimido en una ruta con espacios y tildes (`C:\Users\…\Descargas\Filtro Júnior\`) abre el panel con doble clic, **con Python y `git` fuera del `PATH`**.
2. Desde el panel se completa el recorrido entero: asistente → subir CV (PDF) → pegar oferta → elegir una carpeta de repo → actualizar plan → ver el siguiente paso.
3. El servidor solo escucha en `127.0.0.1`; una petición POST sin token recibe 403; no se puede leer ningún archivo fuera de las rutas del panel (prueba con `../`).
4. `FiltroJunior.exe plan`, `FiltroJunior.exe cv …` y el resto funcionan como la CLI.
5. Un CV en PDF se analiza sin `pdftotext`; las notas de las plantillas coinciden con las de `pdftotext` o la diferencia queda documentada.
6. Una URL de GitHub se audita sin `git` y el historial sale como «no aplica» con su aviso.
7. El token de GitHub nunca aparece en informes, historial ni `--json`.
8. *(Retirado: no hay zip por comprador.)*
9. El zip pesa menos de 40 MB.
10. Tests (servidor sin navegador: rutas, token, subida de archivos, travesía de rutas; descarga sin `git` con red simulada) y `ruff` pasan; las notas no cambian (`calibrar.py`).
11. Al crear una etiqueta `v*`, la CI construye `FiltroJunior-<versión>-windows.zip`, `FiltroJunior-<versión>-macos.zip` y `FiltroJunior-<versión>-linux.zip` y los adjunta a la versión.

---

## 5. Fase 4 · Lo que no hace nadie más

### Objetivo

Que Filtro Junior aporte lo que no da un revisor de CV genérico: **leer la oferta como la leería alguien con experiencia en el mercado español**, comprobar que **lo que dice el CV lo demuestran sus repos**, y enseñar **lo que ve un ATS**.

### Alcance

Incluido: módulo `oferta`, módulo `coherencia` (CV ↔ repos), vista ATS y texto oculto en el CV, su integración en el plan y en el panel, y un corpus de ofertas de prueba.

Fuera de alcance: LinkedIn, entrevista, mapa de demanda y seguimiento (fase 5).

### 5.1 `filtro oferta <oferta.txt> [--cv CV]`

**Requisitos imprescindibles y deseables.**

- La oferta se divide en bloques por sus encabezados y marcadores. Imprescindible: «requisitos», «imprescindible», «mínimos», «obligatorio», «must have». Deseable: «se valorará», «valorable», «deseable», «plus», «nice to have». Los marcadores van en `datos/oferta.json`.
- Cada tecnología de `tecnologias.json` que aparece se clasifica como **imprescindible**, **deseable** o **sin clasificar** (fuera de un bloque reconocible; cuenta como deseable).

**Implicaciones.** Hay reglas en `datos/implicaciones.json` (Spring Boot → Java; Next.js → React → JavaScript; NestJS → Node.js y TypeScript; Angular → TypeScript; Django y FastAPI → Python; Laravel y Symfony → PHP; JUnit → Java y Testing; Jest y Vitest → JavaScript y Testing…). Si el CV demuestra la tecnología de la izquierda, cubre las de la derecha.

**Nombrado o demostrado.** Con `--cv`, cada requisito queda como:
- **demostrado** (1), si aparece en una línea de proyecto o experiencia;
- **nombrado** (0,5), si aparece solo en habilidades, perfil o en otra parte;
- **falta** (0).

El **encaje** es la media ponderada: imprescindibles ×2, deseables ×1, en porcentaje.

**Radiografía de la oferta.** Las señales van en `datos/senales_oferta.json`. Cada una tiene tipo (`alerta`, `info` o `positiva`), una explicación de dos líneas como máximo y **una pregunta para hacer en la entrevista**:

| Señal | Tipo | Cuándo |
|---|---|---|
| Consultora u outsourcing | info | «proyecto en cliente», «cliente final», «incorporación a proyecto», «banquillo»… |
| Junior que pide experiencia | alerta | La oferta dice junior y pide 2 años o más |
| Salario sin banda | alerta | «salario competitivo», «según valía», «a convenir» sin ninguna cifra en € |
| Contrato por obra y servicio | alerta | Esa modalidad se eliminó con la reforma laboral de 2022: oferta antigua o poco cuidada |
| Prácticas o beca | info | Recuerda comprobar el convenio con el centro y la ayuda económica |
| Disponibilidad para viajar | info | «disponibilidad para viajar», «desplazamientos» |
| Banda salarial publicada | positiva | Cifras en € con rango |
| Teletrabajo o híbrido | positiva | «teletrabajo», «remoto», «híbrido» |
| Formación o mentoring | positiva | «mentor», «formación a cargo de la empresa», «plan de carrera» |
| Jornada intensiva | positiva | «jornada intensiva» |

**Resultado.** Un `Informe` de módulo `oferta`:
- nota = encaje con `--cv`, y −1 sin CV;
- en `extra`: los requisitos con su clasificación y estado, las señales, y las tecnologías que faltan, ordenadas por importancia.

Los hallazgos son tareas: «Demuestra Docker en tu proyecto» si falta un imprescindible, o «Nómbralo en la línea del proyecto» si solo está nombrado. En el `cv` con `--oferta`, la comprobación `cv.oferta` pasa a usar este encaje: **las notas de CV con oferta cambian a propósito; las de CV sin oferta, no**.

### 5.2 `filtro coherencia` (CV ↔ repos)

A partir del CV y de los repos de `candidatura.json` (o `--cv` y `--repo`, repetible):

- **Lo que dices y no demuestras** (gravedad alta): el CV afirma tests, CI, despliegue o demo, Docker, TypeScript o una tecnología del stack, y ninguno de los repos lo tiene, según sus comprobaciones y el stack detectado.
- **Lo que demuestras y no dices** (gravedad media, esfuerzo rápido): un repo tiene tests, CI, Docker, demo desplegada o una tecnología, y el CV no la nombra. El arreglo propone la línea exacta: «PistaLibre: API en Spring Boot con 24 tests y CI en GitHub Actions».
- **Enlaces:** los repos de GitHub enlazados en el CV que no están en la candidatura se proponen para añadir. Los repos de la candidatura que el CV no enlaza se señalan.

Resultado: un `Informe` de módulo `coherencia` con nota (porcentaje de afirmaciones respaldadas).

### 5.3 Vista ATS y texto oculto

- **Vista ATS.** El informe de CV (HTML y panel) incluye el texto tal como lo extrae un ATS, en su orden de lectura. Las secciones detectadas van marcadas y, con oferta, los requisitos encontrados van resaltados. Va en `extra["texto_ats"]`; no se incluye en `--json` salvo con `--incluir-texto` (privacidad).
- **Texto oculto** (`cv.texto-oculto`, gravedad crítica):
  - en DOCX: texto en blanco, oculto (`w:vanish`) o de menos de 4 pt;
  - en cualquier formato: relleno de palabras clave (un bloque de más de 25 términos seguidos separados por comas, o una tecnología repetida más de 8 veces).
  
  Para no cambiar las notas de los CV limpios, si no se encuentra nada la comprobación queda **«no aplica»**. Si se encuentra, cuenta como fallo con su peso.

### 5.4 Plan y panel

**Nueva nota global:**

| Área | Peso |
|---|---|
| CV | 30 |
| Proyectos | 30 |
| GitHub | 15 |
| Encaje con ofertas | 15 |
| Coherencia | 10 |

El encaje es la media del encaje de cada oferta de `ofertas/` (5.1). Las notas globales cambian a propósito; las de cada módulo, no (salvo `cv` con oferta).

**Plan.** Las tareas de `oferta` se agrupan por tecnología entre ofertas («Docker · lo piden 3 de tus 4 ofertas»), con el impacto sumado. Las de `coherencia` entran con su gravedad.

**Panel:**
- nueva pantalla **Ofertas**: la lista, y para cada oferta la radiografía (señales con su pregunta para la entrevista) y el encaje con requisitos demostrados, nombrados y que faltan;
- la pantalla **Mi CV** añade la vista ATS;
- el **Inicio** muestra la coherencia en el resumen.

### 5.5 Corpus de ofertas

`tests/corpus/ofertas/`: al menos 12 ofertas **escritas para los tests** (no copiadas de portales). Cubren producto, consultora, startup, prácticas, remoto, banda publicada, sin banda, junior con experiencia, obra y servicio, en español y alguna en inglés. Cada una tiene un `.json` con lo esperado (requisitos por clase y señales).

### Criterios de aceptación

1. En el corpus, la clasificación imprescindible/deseable y las señales coinciden con lo esperado en todas las ofertas.
2. Las implicaciones funcionan: un CV con Spring Boot demostrado cubre «Java» en la oferta.
3. Un requisito solo nombrado vale la mitad que uno demostrado y genera la tarea «nómbralo en la línea del proyecto».
4. `coherencia` detecta en fixtures las dos direcciones y propone la línea de CV concreta.
5. Un DOCX con texto en blanco y un CV con relleno de palabras clave fallan `cv.texto-oculto`. Las plantillas de `plantillas/` y los CV de los tests sin oferta mantienen su nota exacta.
6. Las notas de `repo` y `github` no cambian (`calibrar.py`).
7. El plan usa los nuevos pesos y agrupa las tecnologías que faltan entre ofertas.
8. El panel muestra Ofertas, la vista ATS y la coherencia, con las reglas de marca (coral solo en la acción principal).
9. `--json` de `cv` no incluye el texto del CV salvo con `--incluir-texto`.
10. El exe reconstruido con `scripts/construir.py` funciona con los nuevos comandos sin Python ni git en el `PATH`.
11. Tests y `ruff` pasan; ningún test depende de la red.

---

## 6. Fase 5 · El bucle semanal

### Objetivo

Cerrar el ciclo de la búsqueda de empleo. Además de preparar la candidatura, Filtro Junior acompaña al usuario cada semana: revisa su **LinkedIn**, le prepara la **entrevista a partir de su propio repo**, le dice **qué piden de verdad las ofertas que le interesan** y lleva el **seguimiento de sus candidaturas**, con el mensaje que toca enviar en cada momento.

### Alcance

Incluido: los módulos `linkedin`, `entrevista` y `demanda`, el `seguimiento` de candidaturas con mensajes, la importación desde `offerscan` y desde `filtro empresas`, y su integración en el plan y en el panel.

Fuera de alcance: la guía PDF, las versiones para macOS y Linux, enviar mensajes o leer ofertas de internet por el usuario y cualquier uso de IA.

### 6.1 `filtro linkedin <export.zip | carpeta>`

**Entrada: el export oficial.** Es el archivo que LinkedIn envía desde *Ajustes → Privacidad de datos → Obtener una copia de tus datos*. Basta con la descarga rápida («el archivo más pequeño»).

- **Privacidad.** Solo se leen `Profile.csv`, `Positions.csv`, `Education.csv`, `Skills.csv`, `Projects.csv`, `Certifications.csv` y `Languages.csv`. El resto (`Connections.csv`, `messages.csv`, `Invitations.csv`…) **no se abre nunca**; un test lo comprueba. Desde el panel, del zip solo se extraen esos siete CSV a `mi-candidatura/linkedin/`, y el zip no se guarda.
- **Lectura tolerante.** Columnas por nombre y no por posición; mayúsculas, BOM y líneas de nota antes de la cabecera se ignoran; un CSV que falta deja sus comprobaciones como «no aplica». Las fechas aceptan los formatos del export («Mar 2024», «2024-03»…).
- Las fixtures de los tests se escriben para los tests; no se usan exports reales.

**Comprobaciones** (en `comprobaciones.json`, categoría única `linkedin`):

| Id | Qué mira | Gravedad |
|---|---|---|
| `linkedin.titular` | Sigue la fórmula **rol · stack · una prueba**: nombra un rol y al menos una tecnología del stack, tiene 120 caracteres como máximo y no usa frases vacías («en busca de nuevos retos», «apasionado», «open to work» como única frase). Lista en `datos/linkedin.json`. | alta |
| `linkedin.acerca-de` | Tiene «Acerca de», con entre 300 y 2.000 caracteres, nombra un proyecto y una cifra comprobable (tests, usuarios, demo…). | alta |
| `linkedin.aptitudes` | Al menos 5 aptitudes, y las del stack de `candidatura.json` están entre ellas. | media |
| `linkedin.proyecto` | Hay al menos un proyecto (`Projects.csv`) con enlace a un repo o a una demo. | media |
| `linkedin.enlaces` | En «Sitios web» está el GitHub o un portfolio. | media |
| `linkedin.ubicacion` | Tiene ubicación (los reclutadores filtran por ciudad). | media |
| `linkedin.formacion` | Hay formación, y su título y sus fechas coinciden con las del CV (si hay CV). | media |
| `linkedin.experiencia` | Cada puesto tiene descripción con al menos una acción concreta. Si no hay puestos: «no aplica». | baja |
| `linkedin.coherencia-cv` | El stack y los proyectos del CV aparecen en LinkedIn, y al revés. Las diferencias se listan. | media |

- Cada hallazgo propone el texto concreto con los datos del usuario, siguiendo las fórmulas de `plantillas/linkedin.md`. Por ejemplo: «Desarrolladora backend junior · Java y Spring Boot · PistaLibre con 24 tests y demo online», con los datos de su repo mejor puntuado.
- Lo que el export no trae (foto, banner, Destacados, «Open to work») va en el informe como **lista de comprobación manual**, sin puntuar.
- Resultado: un `Informe` de módulo `linkedin` con nota.

### 6.2 `filtro entrevista <repo> [--oferta OFERTA] [--cv CV]`

Prepara la entrevista técnica a partir de **lo que el usuario ha hecho**. Es determinista y no usa IA: cada pregunta sale de una plantilla de `datos/entrevista.json` que se activa con algo encontrado en el repo, la oferta o el CV.

**Fuentes de preguntas:**
1. **Stack del repo.** Por cada tecnología detectada, de 1 a 3 preguntas típicas de entrevista junior en España. Por ejemplo, Spring Boot: «¿Qué hace `@Transactional` y dónde lo has usado en PistaLibre?».
2. **Decisiones del repo.** Base de datos, estructura de carpetas, autenticación, despliegue y CI: «¿Por qué PostgreSQL y no MongoDB en PistaLibre?».
3. **Puntos débiles del informe del repo.** Cada hallazgo `falla` o `parcial` de gravedad alta o media se convierte en la pregunta incómoda que le harán («No veo tests en el módulo de reservas: ¿cómo sabes que no hay solapes?») y en cómo contestarla con honestidad: reconocerlo, decir qué haría y, mejor aún, arreglarlo antes, enlazando con la tarea del plan.
4. **Código concreto.** Se señalan los 3 archivos de código más grandes del repo con su ruta: «Te pueden pedir que expliques `ReservaService.java` línea a línea».
5. **La oferta**, si se pasa. Por cada imprescindible que falta o que solo está nombrado: la pregunta y una forma honesta de responder («No lo he usado en un proyecto; he hecho X para acercarme»). Se añaden también las preguntas para hacer tú que salen de la radiografía de la fase 4.
6. **Preguntas de siempre** para junior: «Háblame de tu proyecto en 2 minutos», «¿Cómo usas la IA al programar?», «¿Qué harías con más tiempo?»… Cada una lleva una guía de respuesta en formato **situación, qué hice y resultado**, rellenada con los datos del repo.

**Resultado:**
- Un `Informe` de módulo `entrevista` **sin nota** (−1), con las preguntas en `extra["preguntas"]`. Cada pregunta tiene `texto`, `por_que_te_la_hacen`, `como_responder`, `fuente` y `evidencia` (archivo o hallazgo).
- Se muestran como mucho 15 preguntas, ordenadas por fuente (3, 5, 2, 1, 4, 6), y el resto en el informe completo.
- El HTML incluye una **chuleta imprimible**: el *pitch* de 2 minutos del proyecto rellenado, junto con las 5 preguntas más probables.

### 6.3 `filtro demanda [--carpeta …]`

**Mapa de demanda** de las ofertas que el usuario ha guardado en `ofertas/`, propias o importadas.

- **Necesita al menos 5 ofertas.** Con menos, el comando lo dice y explica cómo conseguir más (pegarlas o importarlas de `offerscan`). Termina con código 2.
- **Tecnologías:** en cuántas ofertas aparece cada una (imprescindible / deseable) y su estado en el usuario según el encaje de la fase 4: demostrado, nombrado o falta. Las implicaciones se aplican.
- **«Qué aprender o demostrar primero»:** las tecnologías que faltan o solo están nombradas, ordenadas por ofertas que las piden como imprescindible × 2 + como deseable. Se muestran las 5 primeras con una acción concreta («Añade Docker a PistaLibre: lo piden 6 de tus 9 ofertas»).
- **El mercado de tus ofertas:**
  - porcentaje con banda salarial publicada y, si hay al menos 3, la mediana de la banda;
  - porcentaje en remoto o híbrido, de consultoras y de ofertas junior que piden experiencia;
  - las ciudades.
- Resultado: un `Informe` de módulo `demanda` sin nota.

En el plan, las tareas de `oferta` agrupadas por tecnología (fase 4) usan este mismo cálculo; no hay dos formas de contar.

### 6.4 Seguimiento de candidaturas

**Fichero.** `mi-candidatura/candidaturas.csv`, en UTF-8 con BOM para que Excel lo abra bien, con las columnas de `datos/tracker.json`. Se añade la columna `actualizado` (fecha del último cambio de estado) y se actualiza el test de 2.8. Si el usuario edita el CSV en Excel, se respeta: las columnas desconocidas se conservan y las filas mal formadas se señalan sin perderlas.

**Estados** (en `datos/seguimiento.json`): `por-enviar`, `enviada`, `respuesta`, `entrevista`, `prueba`, `oferta`, `rechazada`, `descartada`.

**Comandos:**
- `filtro seguimiento`: la tabla de candidaturas, el embudo y **«Esta semana»**, con las acciones que tocan.
- `filtro seguimiento añadir --empresa … [--puesto …] [--oferta ARCHIVO] [--canal …] [--contacto …] [--enlace …]`. Con `--oferta`, el puesto y el enlace salen de la oferta si se pueden leer, y la oferta se copia a `ofertas/` si no está.
- `filtro seguimiento estado <n|empresa> <estado> [--nota …]`: cambia el estado y la fecha `actualizado`.
- `filtro seguimiento mensaje <n|empresa>`: el mensaje que toca, ya rellenado.

**Reglas de «Esta semana»** (los plazos van en `datos/seguimiento.json`):

| Situación | Acción | Mensaje |
|---|---|---|
| `enviada` hace 7 días o más sin cambio | Haz un seguimiento | Seguimiento de candidatura (nuevo) |
| `entrevista` actualizada hace 1 día o menos | Agradece la entrevista | Mensaje 6 |
| `prueba` hace 5 días o más | Pregunta por la prueba | Mensaje 5 |
| `rechazada` actualizada hace 3 días o menos | Pide feedback | Mensaje 7 |
| `oferta` | Decide o pide plazo | Mensajes 9 y 10, y la radiografía de la oferta si está en `ofertas/` |
| `por-enviar` hace 3 días o más | Envíala o descártala | — |

**Mensajes.**
- Los diez de `plantillas/mensajes.md` pasan a `datos/mensajes.json`, junto con uno nuevo de seguimiento de candidatura. `mensajes.md` se genera desde ese fichero en `construir.py`, así que hay una sola fuente.
- Los corchetes se rellenan con lo que se sepa: `[nombre]` con el contacto, `[empresa]`, `[proyecto]` con el repo mejor puntuado, `[enlace]` con su demo o su repo, y `[ciclo]` con la formación. Lo que no se sepa queda entre corchetes, resaltado.

**Embudo.**
- A partir de 10 candidaturas, el informe muestra:
  - la tasa de respuesta global y por canal;
  - la tasa de respuesta por `proyecto_destacado`, si se ha rellenado.
- Por debajo de 10, solo los recuentos y la frase «Con 10 candidaturas ya podrás ver qué canal te responde más».
- Resultado: un `Informe` de módulo `seguimiento` sin nota.

### 6.5 Importar

- **`filtro empresas … --a-seguimiento`** y el botón del panel añaden cada empresa a `candidaturas.csv` como `por-enviar` con `tipo = Empresa` y `canal = espontánea`. No duplican: se compara con el nombre normalizado.
- **`filtro importar offerscan <ruta>`** acepta:
  - **la base de datos** `data/offerscan.sqlite`, que se abre **en solo lectura** con `sqlite3` de la biblioteca estándar. De cada oferta en estado `evaluated` con un `match` en `top` o `review` (opción `--junior SLUG` si hay varios perfiles, y lista de perfiles si no se indica y hay más de uno) se guarda:
    - un `.txt` en `ofertas/`, con título, empresa, ubicación, salario, enlace y descripción;
    - una fila `por-enviar` en el seguimiento.
  - **el informe** `.jsonl` o `.csv` de `offerscan report`. No trae descripción, así que solo se crean filas de seguimiento, y se avisa.
  - Sin duplicados: el enlace de la oferta es la clave. Si el esquema de `offerscan` no se reconoce, se da un error claro con código 2, nunca un traceback. Con `--max N` (30 por defecto) se limita el número, por orden de `final_score`.
  - Los tests usan una base SQLite y un informe creados en el propio test, nunca el repo `offerscan`.

### 6.6 Plan y panel

**Nota global** (cambia a propósito; las de cada módulo, no):

| Área | Peso |
|---|---|
| CV | 25 |
| Proyectos | 30 |
| GitHub | 10 |
| LinkedIn | 10 |
| Encaje con ofertas | 15 |
| Coherencia | 10 |

**Plan:**
- `filtro plan` ejecuta `linkedin` si hay CSV en `linkedin/`, y `demanda` si hay al menos 5 ofertas.
- Las tareas de LinkedIn entran con su gravedad y su esfuerzo.
- Arriba del plan, antes de las semanas, va **«Esta semana en tus candidaturas»** con las acciones del seguimiento. No suman horas ni nota, pero se cuentan en la cabecera («3 mensajes que enviar»).
- «Tu siguiente paso» sigue siendo la tarea de más impacto. Si hay una acción de seguimiento con plazo vencido, aparece justo debajo, sin coral.
- `candidatura.json` no cambia de esquema.

**Panel:**
- Pantallas nuevas: **LinkedIn**, para subir el zip del export y ver su informe y los textos propuestos con botón de copiar, y **Candidaturas**, con la tabla, el alta, el cambio de estado, «Esta semana», el mensaje con botón de copiar y el embudo.
- En **Mis proyectos**, cada repo tiene **«Prepárate la entrevista»**, con un selector opcional de oferta, que abre el informe de `entrevista`.
- En **Ofertas**: el mapa de demanda arriba, si hay 5 o más ofertas. El botón «Importar de offerscan» se quitó (decidido el 5-11-2026): el buscador de Ofertas («Buscar ofertas junior») ya lleva dentro el motor de offerscan, así que importar aparte era redundante. `filtro importar offerscan` sigue en la CLI.
- En **Empresas**: «Añadir a mis candidaturas».
- Con 9 pantallas, la navegación con menos de 600 px de ancho pasa a un menú desplegable. Se siguen las reglas de marca y de seguridad (token en cada POST) de la fase 3. Copiar al portapapeles no usa ninguna librería.

### Criterios de aceptación

1. **LinkedIn y privacidad.** `filtro linkedin` con un export de prueba (zip y carpeta) puntúa las 9 comprobaciones. Un test demuestra que `Connections.csv` y `messages.csv` no se abren y que el panel no los extrae.
2. **CSV incompletos.** Un CSV que falta o con columnas en otro orden no rompe nada: las comprobaciones afectadas quedan como «no aplica».
3. **Titular propuesto.** Usa el rol, el stack y una cifra real del mejor repo del usuario.
4. **Preguntas de entrevista.**
   - Con un repo de fixtures sin tests, `filtro entrevista` incluye la pregunta incómoda sobre los tests.
   - Con una oferta que pide Docker y un repo sin Docker, incluye la pregunta de Docker con su respuesta honesta.
   - Cada pregunta cita su evidencia.
5. **Demanda.** Con las ofertas del corpus de la fase 4, `filtro demanda` ordena las tecnologías como dice su `.json` esperado. Con 4 ofertas, sale con código 2 y un mensaje claro.
6. **Seguimiento.**
   - `añadir`, `estado` y `mensaje` funcionan, con fechas inyectables en los tests.
   - «Esta semana» aplica las 6 reglas.
   - El CSV editado a mano con una columna extra conserva esa columna.
7. **Mensajes.** Salen rellenados con los datos conocidos, y los desconocidos se quedan entre corchetes. `plantillas/mensajes.md` generado coincide con `datos/mensajes.json`.
8. **Importar offerscan.**
   - Con una SQLite de prueba crea los `.txt` y las filas.
   - Repetirlo no duplica nada.
   - El `.jsonl` crea solo filas, y avisa.
   - Un esquema desconocido da código 2.
9. **Empresas a seguimiento.** `filtro empresas --a-seguimiento` (con red simulada) añade empresas sin duplicar.
10. **Plan.**
    - Usa los pesos nuevos e incluye LinkedIn.
    - Muestra «Esta semana en tus candidaturas».
    - Un área sin datos no cuenta.
11. **Notas sin cambios.** Las de `repo`, `cv`, `github`, `oferta` y `coherencia` no cambian (`calibrar.py` y los tests existentes).
12. **Panel.**
    - Tiene LinkedIn, Candidaturas, «Prepárate la entrevista», demanda e importación.
    - Funciona a 360 px con el menú desplegable.
    - El coral aparece solo en la acción principal.
    - Una subida de zip con rutas `../` no escribe fuera de `linkedin/`.
13. **Exe.** El exe reconstruido (versión **0.5.0**) funciona con los comandos nuevos sin Python ni git en el `PATH`. El zip pesa menos de 40 MB.
14. **Tests, red y ebook.**
    - Los tests y `ruff` pasan, y ningún test depende de la red ni de otros repositorios.
    - `grep -riE "cap[ií]tulo|junior aumentado|ebook" src tests README.md` no devuelve nada.

---

## 7. Inteligencia sin IA (0.7.0)

Plan detallado en `docs/PLAN-INTELIGENCIA.md`. Todo con biblioteca estándar, datos y modelos en `datos/*.json`, sin red.

| Fase | Qué hace | Estado |
|---|---|---|
| 0 · Red de seguridad | Huella de notas del corpus, presupuesto de tiempo y tamaño, interruptores `sombra`/`puntua` en `datos/inteligencia.json` | Hecho |
| 1 · Análisis estático | Funciones largas y complejas, tests sin aserción, duplicado, números mágicos, código comentado, capas saltadas (`modulos/codigo/`) | En sombra; activación 1.9 pendiente |
| 2 · Texto estadístico | Léxico, puntuación de líneas, BM25 requisito ↔ línea del CV, afinidades entre tecnologías | En sombra; activación 2.6 pendiente |
| 3 · Clasificador entrenado | Regresión logística sobre datos sintéticos (viñeta, titular, «Acerca de»), evaluada con tres lotes de textos reales que no se usan para entrenar; frases que restan | En sombra; activación 3.8 pendiente (solo viñetas: es lo único que mejora a la regla actual en textos reales) |
| 4 · Análisis profundo con tu IA | `filtro profundo`: texto sin datos personales para pegar en un chat; la respuesta nunca cambia la nota | Hecho |

### Criterios de aceptación

1. Las notas de todo el corpus son las de 0.6.0 (huella de notas).
2. Tests y `ruff` en verde; presupuesto de tiempo y tamaño en verde; Python 3.9 y sin dependencias nuevas.
3. El exe reconstruido (versión **0.7.0**) funciona sin Python ni git en el `PATH` y el zip pesa menos de 40 MB.
