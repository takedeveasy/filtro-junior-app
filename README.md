# Filtro Junior · por takedeveasy

Filtro Junior revisa tu CV, tus repositorios, tu perfil de GitHub y tu LinkedIn como lo haría quien te evalúa (el sistema de
selección, la persona de recursos humanos y el tech lead) y te dice **qué arreglar primero** para subir tu nota.
Además te acompaña cada semana: te prepara la entrevista a partir de tu propio proyecto, te cuenta qué piden de verdad las
ofertas que te interesan y lleva el seguimiento de tus candidaturas, con el mensaje que toca enviar en cada momento. Todo
se ejecuta en tu ordenador: tu CV y tu código no salen de él.

Nace de `tde-audit`, la herramienta de auditoría de takedeveasy, y mantiene sus notas.

## Cómo se usa

### Con el zip (sin instalar nada)

Hay un zip por sistema: `FiltroJunior-<versión>-windows.zip`, `FiltroJunior-<versión>-macos.zip` y
`FiltroJunior-<versión>-linux.zip`. Descomprime el de tu ordenador, abre el programa con doble clic (`FiltroJunior.exe` en
Windows, `FiltroJunior` en Mac y Linux) y sigue las pantallas del navegador. No hace falta Python, `git` ni `pdftotext`:
todo va dentro. El `LEEME.txt` del zip explica los tres pasos y el aviso del sistema, porque el programa todavía no está
firmado: en Windows, SmartScreen («Más información → Ejecutar de todas formas»); en Mac, clic derecho → Abrir.
Con argumentos, el ejecutable funciona como la terminal: `FiltroJunior.exe plan`, `FiltroJunior.exe cv mi-cv.pdf`…

### Desde el código

Necesitas Python 3.9 o superior. Desde la carpeta del proyecto:

```bash
pip install -e .          # o, para tenerlo aislado: pipx install .
pip install -e ".[pdf]"   # opcional: leer PDF sin pdftotext (instala pypdf)
filtro                    # portada con los comandos
filtro panel              # abre el panel en el navegador
```

En tiempo de ejecución solo usa la biblioteca estándar de Python; `pypdf` es opcional. Con `git` clona las URL; sin él,
descarga el zip del repositorio desde GitHub (y las comprobaciones del historial salen como «no aplica», con su aviso).

## El panel: `filtro panel`

Las mismas funciones que la terminal, en diez pantallas: **Inicio** (tu plan con «Tu siguiente paso», lo que falta para completar la
nota con botones que llevan a donde se hace, la coherencia entre tu CV y tus repos y lo que toca esta semana en tus candidaturas),
**Perfil** (tus respuestas, con tecnologías y ciudades autocompletadas y tus repos de GitHub para marcar), **Mi CV** (subirlo y ver lo
que lee un ATS), **Ofertas** (buscar ofertas junior en Tecnoempleo, Manfred y Himalayas con el motor de offerscan sin IA, pegar una,
ver su radiografía y tu encaje, marcar «Ya me he presentado», el mapa de demanda e importar de offerscan), **Mis proyectos**
(«Revisar todos» con lo que falla en cada uno y «Prepárate la entrevista»), **LinkedIn** (el PDF del perfil al momento o el zip de
tus datos, tu informe y los textos propuestos), **GitHub** (revisión del perfil y token opcional), **Empresas** (las que contratan
junior según tu búsqueda, más el radar de GitHub), **Candidaturas** (tabla, estados, «Esta semana», el mensaje que toca con botón de
copiar y el embudo) y **Plantillas** (CV en PDF, CV en Word y textos). Con menos de 1200 px de ancho, el menú pasa a un desplegable.

- Arranca un servidor local solo en `127.0.0.1`, en un puerto libre, y abre el navegador. Cierra la ventana de la consola
  para salir. `--sin-navegador` solo te da la dirección; `--carpeta` elige otra candidatura.
- Cada sesión usa un token aleatorio en la dirección: sin él (o desde otra web) el panel responde 403. No sirve ningún
  archivo fuera de sus rutas.
- Las operaciones largas (plan, GitHub, empresas) corren en segundo plano y muestran su progreso; si fallan, ves el mensaje
  claro del módulo, nunca un traceback.
- El token de GitHub se guarda solo en el `candidatura.json` de tu ordenador: nunca aparece en informes, historial ni JSON. Se guarda en claro (la carpeta es local): `filtro inicio` crea un `.gitignore` con `candidatura.json` y el panel avisa si la carpeta está dentro de un repositorio git.
- Empaquetado, la carpeta `mi-candidatura/` es la que está junto al ejecutable.

## Construir el zip

```bash
pip install -e ".[build]"            # PyInstaller y pypdf
python scripts/construir.py          # dist/FiltroJunior-<versión>-<windows|macos|linux>.zip
```

`construir.py` genera el `.ico` de la marca (en Windows), empaqueta con PyInstaller en modo carpeta, añade el `LEEME.txt` de
esa plataforma, `plantillas/` y una `mi-candidatura/` vacía y comprueba que el ejecutable arranca con un `PATH` sin Python ni
`git`. El zip es el mismo para todo el mundo. El workflow `.github/workflows/release.yml` construye los zips de Windows, macOS y
Linux al crear una etiqueta `v*`.

## El camino principal: `filtro inicio` y `filtro plan`

```bash
filtro inicio --cv Lucia-Ramos-CV.pdf     # siete preguntas y crea la carpeta mi-candidatura
filtro plan                               # tu nota global, tu siguiente paso y qué hacer cada semana
```

- **`filtro inicio`** pregunta (como mucho siete cosas, con valores por defecto): nombre, formación, stack, ciudad, usuario
  de GitHub, repos que enseñas y horas por semana. Crea `mi-candidatura/` con `candidatura.json`, `cv/`, `ofertas/` e
  `historial/`. Si ya existe, te propone tus respuestas y nunca borra tu CV, tus ofertas ni tu historial.
  `--no-interactivo` con `--nombre`, `--formacion`, `--stack`, `--repo`… sirve para scripts.
- **`filtro plan`** ejecuta lo que tiene datos (CV, cada repo, GitHub, LinkedIn y cada oferta de `ofertas/`, con el mapa de demanda si hay 5 o más), guarda cada informe en
  `historial/` y escribe `plan.html` y `plan.md`. Si una parte falla, el plan sigue y dice qué falta y cómo arreglarlo.
  `--sin-red` omite GitHub y los repos por URL; `--historial` muestra cómo ha evolucionado tu nota global.
- Busca la carpeta en este orden: `--carpeta`, `./mi-candidatura` y `~/mi-candidatura`.

### Nota global

| Área | Peso | Sale de |
|---|---|---|
| CV | 25 | La nota de `filtro cv` sin oferta |
| Proyectos | 30 | La media de tus repos (los 3 mejores como mucho) |
| GitHub | 10 | La nota de perfil de `filtro github` |
| LinkedIn | 10 | La nota de `filtro linkedin` (con el export en `mi-candidatura/linkedin/`) |
| Encaje con ofertas | 15 | Media del encaje de cada oferta de `ofertas/`: lo demostrado cuenta entero y lo solo nombrado, la mitad |
| Coherencia | 10 | Porcentaje de lo que dice tu CV que demuestran tus repos |

Un área sin datos no cuenta: la nota se recalcula sobre el resto y el plan dice qué falta. Un secreto expuesto en cualquier
repo limita la nota global a 49.

### Plan semanal

Cada punto a mejorar de todos los informes es una tarea; la misma tarea en varios repos se junta en una, y una tecnología que piden varias ofertas
(«Docker · lo piden 3 de tus 4 ofertas») también. Se ordenan: primero
lo crítico, después por gravedad y, a igualdad, por lo que sube la nota global por hora (rápido 0,5 h, medio 3 h, largo 8 h).
Se reparten en semanas según tus horas (cuatro semanas y el resto en «Más adelante»), con la nota global estimada al
terminar cada una. «Tu siguiente paso» es la primera tarea, explicada del todo. Al volver a ejecutar `filtro plan` ves tu
nota anterior y la actual, las tareas resueltas y las nuevas.

Si llevas el seguimiento de tus candidaturas, arriba del plan, antes de las semanas, va **«Esta semana en tus candidaturas»**: los
seguimientos, agradecimientos y respuestas que tocan (no suman horas ni nota, pero la cabecera cuenta «3 mensajes que enviar»). Si algo
tiene el plazo vencido, aparece justo debajo de «Tu siguiente paso».

## Los comandos de una sola cosa

| Comando | Qué hace |
|---|---|
| `filtro inicio` | Prepara tu carpeta `mi-candidatura` con unas preguntas |
| `filtro plan` | Tu nota global, tu siguiente paso y el plan por semanas |
| `filtro repo [ruta o URL]` | Nota de 0 a 100 de un repositorio y qué arreglar primero |
| `filtro cv <archivo>` | Revisa tu CV y, si quieres, lo compara con una oferta |
| `filtro github <usuario>` | Revisa tu perfil de GitHub y tus repos destacados |
| `filtro oferta <oferta.txt>` | Lee una oferta: qué es imprescindible, qué señales tiene y cuánto encajas con tu CV |
| `filtro coherencia` | Comprueba que lo que dice tu CV lo demuestran tus repos, y al revés |
| `filtro linkedin <export.zip>` | Revisa tu LinkedIn con el export oficial y te propone los textos |
| `filtro entrevista <repo>` | Prepara la entrevista técnica a partir de tu proyecto, con una chuleta para imprimir |
| `filtro demanda` | Qué piden de verdad tus ofertas guardadas, cuáles te faltan y cómo es el mercado |
| `filtro seguimiento` | Tus candidaturas, lo que toca esta semana y el mensaje de cada momento |
| `filtro importar offerscan <ruta>` | Trae ofertas de offerscan a tu carpeta y a tu seguimiento |
| `filtro empresas --ciudad …` | Busca empresas con equipo técnico en tu ciudad (`--a-seguimiento` las apunta como candidaturas) |

Cada comando tiene su ayuda con ejemplos: `filtro cv --help`.

```bash
filtro repo ../mi-proyecto --abrir                  # revisa una carpeta y abre el informe
filtro repo https://github.com/usuario/repo         # clona, revisa y borra la copia
filtro repo --arreglar                              # crea lo que falta: .gitignore, .env.example, LICENSE, CI…
filtro cv Lucia-Ramos-CV.pdf --oferta oferta.txt    # CV frente a una oferta
filtro github tu-usuario --repos 6                  # perfil y hasta 6 repos
filtro oferta oferta.txt --cv Lucia-Ramos-CV.pdf    # qué piden de verdad, señales y encaje con tu CV
filtro coherencia --cv Lucia-Ramos-CV.pdf --repo ../mi-proyecto   # tu CV frente a tus repos
filtro empresas --ciudad valencia --lenguaje java --lenguaje typescript
filtro linkedin Basic_LinkedInDataExport.zip --cv Lucia-Ramos-CV.pdf
filtro entrevista ../mi-proyecto --oferta oferta.txt --cv Lucia-Ramos-CV.pdf
filtro demanda                                      # con 5 ofertas o más en mi-candidatura/ofertas
filtro seguimiento añadir --empresa Acme --puesto "Desarrolladora junior" --canal LinkedIn
filtro seguimiento estado Acme enviada
filtro seguimiento mensaje Acme                     # el mensaje que toca, ya rellenado
filtro importar offerscan ../offerscan/data/offerscan.sqlite
```

### `filtro oferta` y `filtro coherencia`

- **`filtro oferta`** separa lo imprescindible de lo deseable, entiende que quien demuestra Spring Boot también cubre Java y
  te cuenta las señales de la oferta (consultora, junior que pide experiencia, salario sin banda, contrato por obra y
  servicio, prácticas, teletrabajo, mentoring…), cada una con una pregunta para hacer en la entrevista. Con `--cv`, cada
  requisito queda como demostrado (en un proyecto o una experiencia), nombrado (solo en habilidades) o que falta, y sale tu
  encaje en porcentaje.
- **`filtro coherencia`** compara tu CV con tus repos (los de `mi-candidatura` o los de `--repo`): lo que dices y no demuestras
  (tests, CI, despliegue o una tecnología que ningún repo tiene), lo que demuestras y no dices (con la línea de CV que puedes
  copiar) y los enlaces de GitHub que no cuadran.
- **Lo que ve un ATS.** El informe de `filtro cv` incluye tu texto tal como lo extrae un ATS, con las secciones que detecta y,
  con oferta, los requisitos resaltados. Avisa de texto oculto (en blanco, diminuto o relleno de palabras clave). Por
  privacidad, ese texto no va en `--json` salvo con `--incluir-texto`.

## El bucle semanal

Cerrar el ciclo de la búsqueda: revisar LinkedIn, preparar la entrevista, saber qué piden las ofertas y llevar tus candidaturas.

- **`filtro linkedin <export.zip | carpeta>`** lee el archivo oficial de tus datos de LinkedIn (Ajustes → Privacidad de datos →
  Obtener una copia de tus datos; basta la descarga rápida). Solo abre siete archivos (`Profile.csv`, `Positions.csv`,
  `Education.csv`, `Skills.csv`, `Projects.csv`, `Certifications.csv` y `Languages.csv`): tus conexiones y tus mensajes no se
  abren nunca. Puntúa nueve comprobaciones (titular, «Acerca de», aptitudes, proyecto, enlaces, ubicación, formación,
  experiencia y coherencia con el CV) y propone el texto con tus datos, por ejemplo un titular con el rol, tu stack y una cifra
  real de tu mejor repo. Lo que el export no trae (foto, banner, Destacados…) va en una lista de comprobación manual. Lo que no
  encuentra queda como «no aplica». Con el panel, del zip solo se guardan esos siete archivos en `mi-candidatura/linkedin/`.
- **`filtro entrevista <repo> [--oferta …] [--cv …]`** prepara la entrevista técnica a partir de lo que has hecho, sin IA: cada
  pregunta sale de una plantilla que se activa con algo que encuentra en tu repo, en la oferta o en tu CV (tu tecnología, tus
  decisiones, tus puntos débiles convertidos en la pregunta incómoda, tus tres archivos más grandes, lo que la oferta pide y no
  demuestras, y las preguntas de siempre), con por qué te la hacen y cómo responder con honestidad. La terminal muestra las 15
  primeras; el HTML las lleva todas y una chuleta para imprimir con tu presentación de 2 minutos y las 5 preguntas más probables.
- **`filtro demanda`** hace el mapa de tus ofertas guardadas (necesita al menos 5): cuántas piden cada tecnología como
  imprescindible o deseable y si tu CV la demuestra, la nombra o le falta; **qué aprender o demostrar primero**, y el mercado de tus
  ofertas (cuántas publican salario y su mediana, cuántas son remotas o de consultoras, ciudades). El plan usa el mismo recuento.
- **`filtro seguimiento`** lleva `mi-candidatura/candidaturas.csv` (UTF-8 con BOM, para Excel; si lo editas ahí se respeta, también
  tus columnas extra). Estados: `por-enviar`, `enviada`, `respuesta`, `entrevista`, `prueba`, `oferta`, `rechazada` y `descartada`.
  «Esta semana» te dice qué hacer: seguimiento tras 7 días sin noticias, agradecer una entrevista, preguntar por la prueba tras 5
  días, pedir feedback tras un rechazo, decidir una oferta y enviar o descartar lo pendiente. `añadir`, `estado` y `mensaje` cambian
  o consultan una candidatura. Con 10 candidaturas enviadas, el embudo muestra qué canal y qué proyecto te responden más.
- **Mensajes.** Once, en `src/filtro_junior/datos/mensajes.json` (la única fuente: `plantillas/mensajes.md` se genera desde él al
  construir el zip). Se rellenan con el contacto, la empresa, tu mejor proyecto y su demo, tu formación y tu ciudad; lo que no se
  sabe queda entre corchetes, resaltado.
- **`filtro importar offerscan <ruta>`** acepta la base de datos `data/offerscan.sqlite` (se abre solo para leer) o el informe
  `.jsonl` o `.csv` de `offerscan report`. De la base guarda las ofertas evaluadas con encaje «top» o «review» como `.txt` en `ofertas/` y
  como filas «por enviar»; el informe solo crea filas. El enlace de la oferta es la clave: repetir no duplica. `--junior` elige
  el perfil y `--max` limita cuántas (30 por defecto). `filtro empresas --a-seguimiento` apunta cada empresa encontrada como
  «por enviar» (tipo Empresa, canal espontánea), sin duplicar.

### Opciones comunes

Significan lo mismo en todos los comandos que las admiten.

| Opción | Efecto |
|---|---|
| `--html RUTA`, `--sin-informe` | Dónde guardar el informe HTML (un solo archivo, sin conexión) o no generarlo |
| `--md RUTA` | Guarda también el informe en Markdown, útil para una issue o un PR |
| `--json RUTA` | Guarda el resultado en JSON (`-` lo imprime) |
| `--abrir` | Abre el informe en el navegador |
| `--sin-color` | Salida sin colores (también respeta `NO_COLOR`) |
| `--online` | Usa la red para comprobar la demo (`repo`) o los enlaces (`cv`) |
| `--min NOTA` | Termina con código 1 si la nota es menor: sirve en CI |
| `--comparar JSON` | Compara con un resultado anterior del mismo comando |

Códigos de salida: `0` correcto, `1` nota por debajo de `--min`, `2` error de uso o de entrada.

## Qué comprueba cada comando

- **repo**: primera impresión (README, demo, capturas), calidad del código (tests, linter, tipado, lockfile), CI y
  despliegue, seguridad (secretos en el código y en el historial), historial de git (mensajes, constancia) y documentación
  técnica (decisiones, especificación). `--tipo portfolio|empresa|libreria` ajusta lo que cuenta.
- **cv**: que un ATS lo lea (texto plano, una columna), una página, rol y stack bajo tu nombre, proyecto antes que
  experiencia y con enlace, cada línea con una prueba, sin barras de nivel, sin datos que sobran, contacto, inglés y nombre
  del archivo. Con `--oferta`, qué tecnologías de la oferta nombra tu CV y cuáles no. Lee `.pdf`, `.docx`, `.txt` y `.md`.
  Un PDF se lee con `pdftotext` (poppler) si está y, si no, con `pypdf` (incluido en el zip; con pip, `pip install -e ".[pdf]"`),
  que también detecta las columnas. Si faltan los dos, el mensaje te dice cómo conseguirlo.
- **github**: README de perfil, nombre, bio y contacto, repos fijados, descripciones y proyectos propios frente a los de
  tutorial. Audita además cada repo destacado con `filtro repo`.
- **empresas**: empresas donde dicen trabajar los desarrolladores de tu ciudad que usan tu lenguaje y organizaciones de
  GitHub con sede allí. No pone nota: es una lista de pistas para investigar, también en CSV listo para tu seguimiento.
- **linkedin**: nueve comprobaciones sobre el export oficial (ver «El bucle semanal»). **entrevista**, **demanda** y
  **seguimiento** no ponen nota: te preparan, te cuentan el mercado y te dicen qué hacer esta semana.

## Cómo se puntúa

Cada comprobación tiene un peso. Se suma lo conseguido sobre lo que aplica a tu caso y sale una nota de 0 a 100:

| Nota | Letra | Significado |
|---|---|---|
| 90 – 100 | A | Listo para enviar |
| 75 – 89 | B | Casi listo |
| 60 – 74 | C | Mejorable |
| 40 – 59 | D | Todavía no |
| 0 – 39 | E | No lo enseñes aún |

- En un repositorio, **un secreto expuesto limita la nota a 49**: quien revisa descarta un repo así sin mirar más.
- En `github`, la nota mezcla los proyectos (75 %) y el perfil (25 %).
- Cada informe empieza por **«Tu siguiente paso»**, la acción que más sube la nota, y sigue con las demás por orden de
  importancia. Cada punto a mejorar explica qué falla, por qué le importa a quien te evalúa y cómo arreglarlo, con un ejemplo.
- La misma entrada da siempre la misma nota.

## Cómo es de listo sin IA

Todo se calcula en tu ordenador, sin red y sin modelos de lenguaje; la misma entrada da siempre el mismo resultado.

- **Lo que vería un tech lead en tu código**: funciones largas o complejas, tests que no comprueban nada, código duplicado o comentado,
  números mágicos y capas saltadas, con la ruta de cada cosa.
- **Tus líneas, una a una**: cada línea del CV y de LinkedIn se mira por verbo, tecnología, cifra con sentido y enlace o decisión, y un
  pequeño modelo entrenado (un JSON de pesos en `datos/`) elige las más flojas.
- **Frases que restan**: las frases hechas de tu titular y tu «Acerca de» que un reclutador se salta.
- **Qué línea responde a cada requisito** de una oferta (BM25) y **lo que cuenta a medias** («no tienes React, pero tu Vue se parece»).

En esta versión nada de esto cambia la nota: son secciones informativas. Si quieres una opinión de un modelo de lenguaje, `filtro profundo`
arma un texto sin tus datos personales para que lo pegues tú en el chat que uses.

## Privacidad

- Lo que analizas se queda en tu ordenador. Los informes HTML son un único archivo con las fuentes y el logo incrustados:
  no cargan nada de internet.
- Solo hay red cuando la pides: clonar o descargar una URL, `--online`, `filtro github`, `filtro empresas` y los botones «Buscar ofertas» y «Guardar y analizar» del panel (a los portales solo les llegan las tecnologías y la ciudad de la búsqueda), y la lista de tus repos públicos en Perfil (a GitHub le llega tu usuario).
- El panel solo escucha en tu ordenador (`127.0.0.1`) y exige un token distinto en cada sesión.
- `filtro empresas` guarda solo empresas y recuentos, nunca nombres ni usuarios de personas.
- Del export de LinkedIn solo se abren siete archivos; el resto (conexiones, mensajes, invitaciones…) no se lee nunca. En el panel,
  del zip se extraen solo esos siete (por nombre, nunca con la ruta del zip) y el zip no se guarda; puedes borrarlos cuando quieras.
- `filtro importar offerscan` abre la base de datos en solo lectura y no toca nada en offerscan.
- Los tokens se leen de `GITHUB_TOKEN` o `GH_TOKEN` (o de `gh auth login`). El que pegas en el panel se guarda solo en tu
  `candidatura.json`; ninguno aparece en informes, historial ni JSON.

## Preguntas frecuentes

**¿Necesito una cuenta o una IA?** No. Funciona sin cuentas y sin IA.

**¿`filtro github` necesita un token?** No, pero con `GITHUB_TOKEN` lee tus repos fijados; sin él revisa los más recientes
y con más estrellas. `filtro empresas` sí lo necesita: un token sin permisos basta (se crea en
<https://github.com/settings/personal-access-tokens>), o inicia sesión con `gh auth login`.

**Mi CV es un PDF y dice que falta un lector.** Con el zip no te pasa: lleva `pypdf`. Desde el código, instala `pdftotext` (Windows: `winget install --id oschwartz10612.Poppler`
o `scoop install poppler`; macOS: `brew install poppler`; Linux: `sudo apt install poppler-utils`) o ejecuta
`pip install pypdf`. También puedes guardar el CV como `.docx` o `.txt`.

**¿Puedo usarlo en CI?** Sí: `filtro repo --min 75 --sin-informe` falla con código 1 si la nota baja de 75.

**¿Cómo veo si he mejorado?** Con `filtro plan`: te enseña tu nota anterior y la actual y qué tareas has resuelto. Para un solo comando, guarda el resultado (`--json antes.json`), arregla cosas y ejecuta de nuevo con
`--comparar antes.json`.

**¿Por qué no hay nota en `filtro empresas`, `entrevista`, `demanda` ni `seguimiento`?** Porque no evalúan nada tuyo: te dan empresas que
investigar, preguntas que preparar, un mapa de lo que piden las ofertas y lo que te toca hacer esta semana.

**¿Dónde pido el archivo de LinkedIn?** En LinkedIn: Ajustes → Privacidad de datos → Obtener una copia de tus datos. Marca la descarga
rápida (el archivo más pequeño); te lo envían por correo en unos minutos. Dáselo a Filtro Junior tal cual, sin descomprimir.

## Contacto e incidencias

¿Algo falla o no se entiende? Escríbenos a **contacto@takedeveasy.com**. En el pie del panel, el enlace del correo abre un mensaje ya
rellenado, y **«Copiar datos para la incidencia»** copia la versión, el sistema, la pantalla y el último error para que lo pegues tú.
Esos datos no llevan tu CV, tus proyectos, tus tokens; del error se quitan las rutas con tu usuario y los
correos. Nada se envía solo: el correo lo mandas tú. En la terminal, el contacto sale en la portada (`filtro` sin argumentos).

## Desarrollo

```bash
pip install -e ".[build]" ruff
python -m unittest discover -s tests
ruff check .
```

Las decisiones del proyecto están en [`docs/adr/`](docs/adr/) y la identidad visual en
[`docs/guia-de-marca.md`](docs/guia-de-marca.md).

## Licencia

Filtro Junior es gratis y de código abierto, con licencia [MIT](LICENSE). Las tipografías incluidas
(`src/filtro_junior/marca/fuentes/`) tienen su propia licencia SIL OFL 1.1. La nota es una orientación: no sustituye una revisión de
código ni una auditoría de seguridad.
