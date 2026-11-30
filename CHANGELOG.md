# Cambios

## 0.8.0 · sin publicar

Filtro Junior pasa a ser **gratis y de código abierto**. Ninguna nota cambia.

- El buscador de ofertas se presenta como `filtro-junior/<versión>` (ya no como un navegador) y abre las de Himalayas con el enlace que
  piden sus términos.

- **Licencia MIT.** Sustituye a la de uso personal.
- **Fuera la licencia de compra:** desaparecen `licencia.json`, `scripts/empaquetar.py`, el pie «Licencia de…» / «Copia sin licencia», su texto en
  `filtro --version` y la línea «Licencia» de los datos de incidencia. El zip es el mismo para todo el mundo.
- El zip lleva `LICENSE.txt` y una carpeta `licencias/` (Python, pypdf, PyInstaller y las tipografías).

## 0.7.2

### Contacto e incidencias
- **Correo de contacto** (`contacto@takedeveasy.com`, en `datos/contacto.json`) en el pie del panel, la portada de la terminal, el `LEEME.txt` del zip y el README.
  Hasta ahora no había ninguna forma de avisar de un fallo, y el repositorio es privado.
- **«Copiar datos para la incidencia»** en el pie del panel: copia la versión, el sistema, la pantalla y el último error. El enlace del correo abre un mensaje
  con el asunto y esos datos ya puestos. Nada se envía solo. Los datos no llevan el CV, los proyectos, la carpeta, el nombre de la licencia ni el del equipo;
  del error se quitan el usuario de las rutas (`C:\Users\[usuario]\…`), los correos y los tokens de GitHub (`POST /api/incidencia`, con tests).

## 0.7.1

Etiqueta `v0.7.1` sin zips: la release no llegó a construirse (GitHub no arrancó los corredores por la facturación de Actions). Sus cambios salen en 0.7.2.

Arreglos del Bloque 1 de la séptima ronda (`docs/pruebas/RONDA-7.md` §9). **Ninguno cambia una nota**: la huella de notas sigue intacta.
Quedan fuera, a la espera de visto bueno, los que sí las mueven (K99, K114 y todo el Bloque 2).

### Privacidad y seguridad
- **K98 · el prompt de `profundo`**: se quitan «Nacida en 1979», «Born in 1990» y la edad explícita («tengo 25 años», «27 years old»), pero ya no se borran los
  años de experiencia («15 años de experiencia», «20 años en banca»), que antes se cambiaban por `[FECHA DE NACIMIENTO]`.
- **K83 · «Córdoba» ya no se toma por «dob»** y no se come el resto de la línea. **K84 · el alias de `itch.io`** se anonimiza como el de `github.io`.
- **K115 · el panel rechaza como repositorio** las rutas de red (`\\host\recurso`, que con un host ajeno abren una conexión SMB solo por comprobar que existen)
  y las carpetas del sistema (Windows, Archivos de programa, ProgramData).

### Textos y avisos
- **K16/K17 · textos propuestos de LinkedIn**: «autodidacta» en lugar de «con formación en formación por mi cuenta»; «con foco en» en lugar de «especializado/a»;
  «Mi proyecto destacado **es** X» (con verbo); sin «escribo lo que decido»; una herramienta de QA (Cypress, Postman…) ya no vuelve «Analista QA» a quien
  enseña un framework web.
- **K103 · coherencia**: «Tu CV no enlaza X» sale para 3 repos y un resumen del resto (antes, 25 tareas «+0.0» con 25 repos).
- **K105 · plan**: el aviso de los repos que no cuentan explica el criterio (los de mayor nota) y cómo cambiarlo, y no lista 22 nombres.
- **K116 · panel**: contraste del marcador en oscuro (2,90 → 5,78), del texto del botón coral (4,14 → 6,06; con el ratón encima 3,23 → 4,73) y del borde del
  aviso de error en oscuro (2,41 → ≥ 3), con tests que lo miden desde el CSS.
- Menores: «Se ha detectado: hay 8 fragmentos…», el ejemplo de contacto del informe del CV usa huecos y no `lucia@example.com`, «Salario: competitivo.» y
  «Sueldo: a negociar» son «Salario sin banda» (aviso sin peso).

### Comandos
- **K102 · `entrevista --carpeta`** sin repo usa el primero de la candidatura; sin repos da un error claro (antes analizaba en silencio la carpeta actual).
- **K45 · `seguimiento añadir --oferta`**: la empresa ya no sale recortada con «…».
- **K107 · `plan --html RUTA`** guarda una copia de `plan.html` donde se pida. **K106 · `inicio --formacion homologando`** (título extranjero en homologación).
- `oferta --min N` sin `--cv` sale con código 2 (antes, 0 en silencio). El BOM de una oferta guardada con el Bloc de notas ya no entra en el título.

### Tests
- Los tests de «sin token» de `empresas` ya no leen la `mi-candidatura` real del repo (tres fallaban si guardaba un `token_github`).

### Publicación
- La release vuelve a lanzarse al subir una etiqueta `v*` (y sigue pudiéndose lanzar a mano); el CI, solo a mano. Con el disparo solo manual, el test
  del workflow fallaba y habría tumbado los tres jobs de la release.

## 0.7.0

Más listo sin IA (análisis estático del código, texto estadístico y un clasificador entrenado, todo dentro del zip y sin red) y los arreglos de la
sexta ronda con agentes. Las tres activaciones de la inteligencia (1.9 código, 2.6 texto y 3.8 clasificador) están hechas y **sí cambian notas**, con sus tablas en
`docs/1-9-tabla-notas.md`, `docs/2-6-tabla-notas.md` y `docs/3-8-tabla-notas.md`. También cambian notas los arreglos de la sexta ronda marcados como aprobados, con sus tablas antes y
después en `docs/G-tabla-notas.md`: la del CV pesa más el contenido que el formato y la de los repos ya no da por buena una demo sin comprobar.

### Activaciones de la inteligencia

- **1.9 · código con peso**: `repo.tests-utiles` (4), `repo.funciones` (3), `repo.duplicado` (2) y `repo.capas` (2). Los pesos del repo suman ahora 111; la nota sigue siendo obtenido/máximo. Las notas del corpus suben de 1 a 5 puntos; `api-biblioteca` pasa de E a D.
- **2.6 · texto con peso**: `cv.pruebas` usa el análisis de la viñeta (un año o una versión ya no son una cifra; se reconocen unidades en inglés) y las afinidades suman al encaje hasta el valor de «nombrado». Las plantillas de CV no bajan.
- **3.8 · clasificador con peso**: `cv.pruebas` y `linkedin.titular` suman el modelo entrenado (mitad y mitad). «Acerca de» sigue con su regla validada y el README no tiene modelo. Cinco líneas de las plantillas inglesa y de grado se reescriben para que mantengan su nota.

### Pruebas manuales (15-11-2026)

- **Panel: Empresas sin el token de `gh` (G25)**: el panel tampoco usa ya la sesión de `gh auth login`; solo el token guardado o `GITHUB_TOKEN`, como la terminal.
- **Repo: las copias clonadas se borran en Windows**: `rmtree(ignore_errors=True)` dejaba en `%TEMP%` los packs de `.git` (git los marca de solo lectura); `borrar_temporal` les quita el atributo y reintenta en `repo <URL>`, `github`, el plan y la entrevista del panel.
- **Plan y panel: una carpeta vacía no recibe nota**: como `filtro repo`, si no hay archivos que analizar sale el aviso «no tiene archivos que analizar» en lugar de un 18/100 inventado.
- **El tope de 49 dice qué lo provoca**: «Lo provoca: malo-con-secreto (Claves y contraseñas fuera del código)» en la terminal, el HTML y el Markdown, del plan y del repo; el plan guarda `tope_por`.
- **Plan: quitar un repo no resuelve sus tareas (H-1)**: las tareas de un repo que ya no está no cuentan como «Resuelto», como ya pasaba con las ofertas.
- **CV: un PDF dañado da un texto claro en la terminal (H-2)**: «El PDF está dañado. Ábrelo y guárdalo de nuevo…», el mismo del panel, en lugar del error técnico de pypdf.
- **Panel: sin textos de terminal (H-3)**: desaparecen «Usa --online…» y «filtro profundo cv … --prompt»; este último pasa a decir qué botón pulsar.
- **Informe del CV (H-4)**: una comprobación crítica que está bien ya no lleva la etiqueta CRÍTICO; «Detecté» cuenta como verbo de acción; el detalle de «pruebas» ya no mezcla el porcentaje con otra cuenta. No cambia ninguna nota.
- **Los puntos cuadran (H-5)**: «+N» de «Tu siguiente paso», de «Después, por este orden» y de la tarjeta del panel son los puntos de nota que ganas con esa tarea, y «subiría a» es la nota más esos puntos; con tope por secretos, no promete más del tope.
- **`inicio` (H-6)**: lee la entrada redirigida en UTF-8 («Lucía», no «LucÃ­a») y `--cv` propone el nombre, la ciudad y las tecnologías del CV.
- **Textos que usan tu perfil (H-7)**: el agradecimiento cierra con «Quedo pendiente» y el ejemplo de bio de GitHub usa tu stack y tu ciudad (o `[tu stack]`).
- **Aspecto (H-8)**: los informes incrustados siguen el tema del panel (claro, oscuro o el del sistema) y el selector de oferta ya no da scroll horizontal en ventanas de unos 500 px.
- **Tests sin basura (H-9)**: los tests borran sus carpetas temporales con `borrar_temporal`.
- **Panel sin «Importar de offerscan» (H-D1)**: se quitan el endpoint, el selector de archivos y sus tests; el buscador de ofertas ya es el motor de offerscan. `filtro importar offerscan` sigue en la terminal.
- **`candidaturas.csv` se abre en columnas en el Excel en español (H-D2)**: probado con Excel 16 (es-ES), que ignoraba la coma y lo metía todo en la columna A. El archivo lleva ahora la línea `sep=,` (o `sep=;` si ya usaba `;`) tras el BOM; la app la lee y la conserva. Otros lectores de CSV verán esa primera línea.

### Sexta ronda con agentes

- **D8 · repo de principiante (en sombra)**: `Informe.extra['principiante']` dice si el repo es una página o ejercicio pequeño, sin manifiesto ni tests, y qué consejos de CI/ADR se le ocultarían. No oculta nada ni cambia notas; umbrales y textos en `datos/principiante.json`.
- **Repo: monorepos (G23)**: al analizar una subcarpeta de un repo mayor se heredan licencia, CI y (si la carpeta no tiene el suyo) README de la raíz de git; la huella no cambia.
- **Seguimiento (G-9)**: en inglés, un día es «yesterday» y no «1 days ago».
- **A-5 y A-9 cerradas (aprobado)**: Room e ISTQB en el diccionario (corpus 10 y 11 actualizados); pesos del CV más hacia el contenido (pruebas 25, proyecto 20, rol 15, adjetivos 10) y un CV incoherente con sus repos no pasa de «Casi listo» (89). Huella regenerada (`docs/G-tabla-notas.md`).
- **Anonimización (G-1)**: un teléfono con separadores dobles (`600  000  001`) ya se sustituye por `[TELÉFONO]` en el prompt de `profundo`.
- **Repo: tests y stack (nota que se mueve, A-1 parcial, aprobado)**: `terraform test` y `*.tftest.hcl` cuentan como tests; las carpetas de plataforma de `flutter create`
  (`android/`, `ios/`…) ya no se toman por Kotlin ni Swift. Quedan androidTest/Compose/Room, fakes y `datos/coherencia.json`.
- **Repo: clase del proyecto (A-2 parcial, G7)**: la clase `web-*` gana a `datos` si hay Django, Flask, FastAPI o Laravel; sin cambios en la huella (`docs/G-tabla-notas.md`).
- **Repo: demo y capturas sin comprobar (nota que se mueve, A-3, aprobado)**: `example.com/.org/.net` y las URLs con `tu-`/`mi-` ya no son una demo;
  sin `--online` una demo enlazada vale 0,5 («posible») y no 1; un PNG de menos de 2 KB o de un solo color no es una captura. La coherencia y la entrevista dejan de
  afirmar una demo no comprobada. Tabla antes/después en `docs/G-tabla-notas.md`; la huella se regenera.
- **Secretos (nota que se mueve, aprobado)**: una clave vacía en un `.env` (`APP_KEY=`) ya no hace que la línea siguiente (`APP_DEBUG=true`) se lea como un
  secreto; el `.env` sigue avisándose, pero como «sin credenciales». Los dos repos Laravel del corpus pasan de 28 a 30 y de 32 a 34; la huella se regenera.
- **Bloque 1 de la ronda 6 (G-2 a G-15, sin mover ninguna nota)**: LinkedIn propone el rol correcto para QA y deja la frase de IA como hueco (G-2); la entrevista
  no hace preguntas con premisas falsas (G-3); `repo --arreglar` usa el nombre de `candidatura.json`, las claves del `.env` y el Java del proyecto (G-5); avisos de oferta
  sin peso: sueldo a negociar, tono y academias (G-6); el plan cuenta solo tareas resueltas de verdad y avisa si no caben las horas (G-7); código en sombra: sumas de
  `.value`, esperas fijas, aserciones auxiliares, records (G-8); seguimiento saca empresa y puesto del título y dice «ayer» (G-9); comparar reconoce al mismo
  objetivo aunque cambie el nombre del archivo (G-10); un timeout dice «GitHub no responde» (G-11); errores de uso con código 2 y mensajes claros (G-12); panel sin
  scroll horizontal a 360 px, nombres de oferta en palabra entera, solo URL de GitHub y puerto ocupado = error claro (G-13); «No reconozco» ignora relleno y países
  (G-14); con `pdftotext` < 22 se prefiere `pypdf` o se avisa de la versión (G-15). G-4 pasa al Bloque 2 (cambia el orden de la huella).
- **Activaciones de la ronda 6 (A-1 a A-8, aprobadas por takedeveasy el 10-11-2026; tablas en `docs/G-tabla-notas.md`)**: G-4 un `.env` sin credenciales ya no es prioridad crítica;
  A-7 el nombre del CV acepta `-v2`, `-final`, `_2026` y un `.md`/`.txt` no pide `.pdf`; A-6 «Acerca de» reconoce QA/tester y verbos de uso, «me interesa» es aprender e idiomas
  de `Languages.csv` cuentan (el lote ciego de R.5 deja de serlo); A-8 `filtro linkedin --carpeta` guarda los CSV y el plan los usa; A-4 coherencia por `DB_CONNECTION`, Room,
  `@Query` y Django, y «Demo» en un nombre propio ya no es una demo; A-1 `src/androidTest` cuenta y `TestCase.php`/fakes no son tests; A-2 `readme-stack`/`arrancar`, `decisiones.md`,
  linter PHP/.NET, lockfile n/a, `.env` en `.gitignore` solo si se usa y aviso de subcarpeta (huella regenerada: 13 repos suben 0 a 3); A-5 (parcial) herramientas de QA, ASP.NET Core, EF Core,
  xUnit, TanStack Query, Zustand y Compose, y «inglés fluido» con B1 es solo nombrado.
- **Decisiones G1 y G25**: `candidatura.json` (con el token en claro) queda en un `.gitignore` de la carpeta y el panel avisa si está dentro de un repo git; `filtro empresas` ya no usa el
  token de `gh` salvo con `--usar-gh` (acepta `GITHUB_TOKEN` o el guardado en la candidatura).
- **Pruebas manuales**: `docs/pruebas/PRUEBAS-MANUALES.md` y `scripts/kit_pruebas.py`, que prepara una carpeta con CVs, ofertas, repos, export de LinkedIn y offerscan inventados.

### Inteligencia sin IA (modo sombra, sin peso)

- **Red de seguridad**: huella de las notas de todo el corpus, presupuesto de tiempo y de tamaño, y interruptores en `datos/inteligencia.json` para que lo nuevo empiece en modo sombra.
- **Análisis estático de los repos (modo sombra, sin peso)**: funciones largas y complejas, tests sin aserción, código duplicado, números mágicos, código comentado, catch vacíos y capas saltadas
  (`modulos/codigo/`). Salen en el informe como «Lo que vería un tech lead en tu código» y alimentan preguntas de entrevista. Las notas no cambian.

- **Texto estadístico (modo sombra, sin peso)**: léxico de verbos de acción y unidades de cifra (`datos/lexico.json`); cada línea del CV y de LinkedIn se puntúa por verbo, tecnología,
  cifra con sentido y enlace o decisión («Tus líneas, una a una», con las tres más flojas y qué añadirles); BM25 enseña qué línea de tu CV responde a cada requisito de una oferta;
  y las afinidades (`datos/afinidades.json`) dicen «no tienes React, pero tu Vue cuenta a medias». Ni la nota del CV ni el encaje de la oferta cambian.

- **Clasificador entrenado (modo sombra, sin peso)**: modelos de viñeta, titular y «Acerca de» (`datos/modelo_*.json`, solo biblioteca estándar) entrenados con datos sintéticos y
  evaluados con textos reales que no se usan para ajustar. Eligen las líneas flojas de «Tus líneas, una a una» y señalan las «Frases que restan» del titular y el «Acerca de»
  (`datos/frases_que_restan.json`). Las notas no cambian.

- **Análisis profundo con tu IA**: `filtro profundo cv|linkedin|repo` y un botón en Mi CV, LinkedIn y Mis proyectos arman un texto sin tus datos personales (correo, teléfono, DNI, dirección, fecha de nacimiento, nombre y usuario de LinkedIn)
  para que lo pegues en el chat que uses; la respuesta se valida, se recorta y se enseña aparte como «Opinión de tu IA». No se envía nada a ninguna parte y la respuesta nunca cambia la nota.

- **Pulido tras la prueba con agentes**: el análisis de código ya no se confunde con código comentado que parece prosa, nombres de una letra legítimos (kwargs, `TypeVar`, constantes),
  getters y constructores de entidades, el mismo par de bloques duplicados contado dos veces, tests de JS con flecha sin llaves o `it.each`/`it.skip`/`it.only`, ni tests Java con `@Test` en la
  misma línea; el limpiador entiende los comentarios anidados de Kotlin, Swift y Rust, las cadenas crudas de Swift, los lifetimes de Rust y los heredocs de PHP; los binarios no se cuelan como
  código. El titular en inglés sale con las tildes y el orden del stack en el idioma que toca. `filtro repo` avisa con una carpeta vacía o un archivo suelto en vez de dar 17/100; el panel rechaza al
  subirlo un PDF o un Word dañado sin pisar el CV anterior; la anonimización quita también el número de la Seguridad Social, el pasaporte y el código postal, avisa si no ha detectado tu nombre y
  ya no toma «45000 usuarios» por una dirección. Las notas no cambian.

- **Cuarta ronda con agentes**: el prompt del análisis profundo quita el nombre de la candidatura y el del CV a la vez; los tests de Swift (XCTest), Dart/Flutter y Rust y el linter de Flutter y Swift se reconocen (única nota que se mueve, aprobada: dos repos Flutter pasan de 22 a 25); `--sin-color` vale en cualquier comando y el CV vacío ya no culpa a un PDF; «demo» dentro de un correo o de un usuario de GitHub no cuenta como afirmar una demo y las vistas Blade, Twig o ERB cuentan como HTML; la entrevista no pone en tu boca lo que no has hecho, da consejos del stack de tu repo (no de otro), no ve un N+1 donde la consulta queda fuera del bucle, cita la línea real de cada test y no dice que validas la entrada con un simple `throw`; `filtro plan` enseña el encaje con tus repos y el de solo tu CV cuando difieren; `filtro repo` avisa de `.DS_Store` y de copias de archivos, y el ejemplo del encaje nombra lo que falta en esa oferta.

- **Tecnologías reconocidas (notas que se mueven, aprobado)**: las URLs ya no cuentan como tecnologías (`github.com/…` no es Git); se reconocen Shopify, Rails, Vite, Stripe, OAuth/JWT, Excel, NLP, C++, Firebase, Sass, Airflow, Celery, UIKit y R, además de `JUnit5` y Go con contexto, y `Spring` ya no se lee como `Spring Boot`. Dos ofertas del corpus puntúan unos puntos menos (Firebase y Excel) y la huella se regenera. La oferta avisa de la experiencia que pide aunque no diga «junior» y de las menciones que no reconoce.
- **Pendientes de la ronda (sin mover notas)**: `filtro repo <subcarpeta>` analiza solo esa carpeta y su historial (antes subía a la raíz del monorepo); la oferta avisa si es demasiado corta o parece un reclamo; el repo avisa de imágenes sin `alt`, páginas sin etiquetas semánticas y de sumar el `.value` de dos campos; el clasificador de viñetas deja de penalizar el inglés y de premiar el relleno de palabras clave (F1 de prueba de 0,815 a 0,857), sigue en sombra.

- **Quinta ronda con agentes (sin mover notas)**: «Tus líneas, una a una» ya no pone 0/10 a una frase de presentación («Desarrolladora backend junior.»); sin candidatura,
  los textos propuestos de LinkedIn leen tu formación del export o del CV (antes decían «ciclo de FP» a quien tiene Grado), nombran las tecnologías del CV y tratan unas
  «Prácticas» como un puesto de desarrollo (sin «cuadrar caja»); los consejos del repo siguen al tipo de proyecto (tests de infraestructura con `terraform test`, Android con
  `./gradlew installDebug`, Laravel sin «despliega la API»); `oferta`, `cv`, `entrevista` y `seguimiento` rechazan una oferta vacía; «1 palabra», «1 archivo», «1 commit».
- **Quinta ronda: notas que se mueven (aprobado)**: un repo sin CI ya no pierde puntos dos veces («CI configurado» y «CI ejecuta tests»): 34 repos del corpus
  suben 1 o 2 puntos y la huella se regenera (`docs/F-tabla-notas.md`). El «Acerca de» de LinkedIn cuenta cifras con «personas», «ms», «peticiones»… y «Construí X con
  Django» como proyecto; una oferta que dice «Kotlin (no Java)» o «no buscamos perfiles PHP» ya no pide Java ni PHP; Elixir, Phoenix y tRPC salen entre las menciones
  sin reconocer; el JSON del repo da los mismos casos de test que el texto; y un CV con foto lleva un aviso (sin peso). El encaje de `filtro plan` es ya el
  mismo que el de `filtro oferta --cv` (el de tu CV); lo que tus repos demuestran y el CV no nombra sale aparte, «con tus repos: N %», sin puntuar.
- **«Acerca de» y panel (aprobado)**: se reconocen Three.js, WooCommerce, Inertia (no la palabra «inertia» suelta) y MCP; ninguna nota del corpus se mueve. La regla
  de «Acerca de» (en sombra) ya no cuenta «metodologías ágiles» ni un «testing» suelto como tecnologías. El panel encuentra un proyecto de tu lista aunque su ruta
  llegue relativa, con «..» o con el nombre corto de Windows (`C:\Users\ANAPER~1\…`); antes respondía «Ese proyecto no está en tu lista».

## 0.6.0

Lo que pedía el uso real del panel, revisado con 37 repositorios de prueba y seis rondas de personas inventadas.

- **Primer uso más claro**: Inicio enseña «Tus primeros pasos» con marca en los hechos; el perfil habla de «destacar» tecnologías y de «proyectos que quieres que
  revise»; Ofertas explica qué hace cada botón y qué es el número («72/100»); Candidaturas muestra el estado de cada una; las notas y los «+N puntos» van «sobre 100»;
  Mi CV explica «Tu nota subiría a…»; el selector de archivos no se vacía hasta terminar de subir.
- **Cada tipo de proyecto, con sus consejos**: la clase del proyecto (móvil, juego, escritorio, datos, infraestructura, programa sin web…) decide los consejos, la demo
  («build jugable», «APK», «instalador», «notebook», «diagrama»), las preguntas de la entrevista y el pitch; nada de Vercel, npm o ESLint donde no toca, ni de ejemplos
  de otro proyecto. La cabecera y el pitch nombran siempre el lenguaje (Kotlin, C#, Python, PHP) y no HTML en un proyecto que no es web.
- **Tecnologías detectadas de verdad**: se reconocen por rutas, dependencias y código (Gradle, Maven, Compose, Tailwind, Next.js, Flutter, Laravel, Unity, Godot,
  Terraform, Ansible, SQL, MySQL, Node.js…), así que coherencia no dice «dices X y ningún repo lo usa» cuando sí lo usa. Una base de datos que solo está en el
  docker-compose no es «tu decisión».
- **Ofertas más justas**: las que no son de programación (QA manual, preventa, comercial, soporte) se descartan también al pegarlas; pedir 3 años o más de
  experiencia limita el encaje y la nota a 60; «ganas de aprender X» es deseable; «menos de 2 años» no es una exigencia; «Docker, Terraform o Ansible, Linux, Git» ya no es
  una sola alternativa; en una oferta remota no se pregunta por los días de oficina; la misma oferta pegada dos veces no se duplica; una oferta que no encaja nada no
  llena el plan si hay otras que sí.
- **Candidaturas**: una candidatura por enviar sale en «Esta semana» desde el primer día; «Esta semana» enseña 5 acciones y pliega el resto; «Ver el mensaje que toca»
  coincide con la tarjeta (y avisa si aún no toca); los mensajes no afirman lo que no sabemos («acabo de terminar», «con tests y demo online») y cuando el seguimiento es
  del primer día dicen «unos días»; el mensaje cita el proyecto que encaja con la oferta; en inglés no quedan trozos en español.
- **CV**: un CV corto en texto plano no es «ilegible»; uno que no se puede leer deja el aviso «No puedo leer tu CV» fijo en Mi CV y en Inicio, y no genera consejos;
  `filtro plan` deja los informes que enseña el panel y funciona desde dentro de `mi-candidatura`; Mi CV se revisa solo al abrirlo.
- **Seguridad y tests**: una contraseña real con «#» en un `.env` se detecta; el SQL concatenado en PHP con comillas mixtas se detecta y sube en la entrevista;
  `test.each`, `parametrize`, `@CsvSource`, `@dataProvider` y `[TestCase]` cuentan sus casos; si el CV dice «40 tests» y los repos tienen la mitad, coherencia lo marca;
  «Lo que ya tienes bien» no presume de seguridad con un crítico pendiente.
- **LinkedIn y entrevista**: el rol lo marca lo que dices que enseñas (un repo suelto de datos no te convierte en analista), con titular también en inglés para todos los
  roles; la entrevista no repite README ni git, no enseña claves internas y explica la fórmula situación-qué hice-resultado.
- **Red de seguridad**: los repositorios de las pruebas con agentes (`tests/corpus_agentes`) pasan por toda la app en cada ejecución de tests.
- **Arreglos de la prueba con usuarios**: Inicio avisa cuando has cambiado algo después del último plan y solo pide lo que
  falta de verdad; la hora de las búsquedas es la tuya, no UTC; el panel ya no enseña comandos de terminal, sino la pantalla
  o el botón donde se hace; las ofertas guardadas salen con su título; una candidatura «por enviar» a una oferta tiene su
  mensaje (el 12, la nota que acompaña la candidatura) en lugar de un error; «Lo primero que arreglaría» cuenta lo que
  enseña; los mensajes tratan siempre de tú; `--sin-navegador` ya no dice que el navegador está abierto.
- **Entrevista sin contradicciones**: no pregunta «no veo tests» ni por la CI si el proyecto sí los tiene, la guía de la IA
  no dice que escribes tests si no los hay, quita preguntas casi iguales, no repite «Mejor aún» y el resumen cuenta todas
  las preguntas.
- **Lectura de ofertas**: «Java, Kotlin o Python» cuenta como un solo requisito y se cumple con cualquiera de ellas (el informe
  dice con cuál); los años de la empresa («somos una empresa con 20 años de experiencia en el sector») ya no se leen como
  experiencia exigida, ni descartan una oferta junior; se descartan también QA manual, preventa, formación y perfiles comerciales.
  El encaje del buscador usa esa misma lectura (una alternativa cuenta una vez y lo valorable pesa la mitad); una tecnología
  que solo está en tus repos cuenta como demostrada y el informe te dice que la añadas al CV; dos señales nuevas avisan del
  nivel de inglés y de la titulación que pide la oferta; y si salen pocas ofertas de tu provincia, el resumen lo dice.
- **Proyectos que no son una web con Node**: `filtro repo` detecta la clase del proyecto (móvil, datos, infraestructura,
  escritorio, videojuego, web back, front o full stack) y su ecosistema (Maven, Gradle, .NET, pip, Cargo, Go, Flutter,
  Terraform, Unity…). Los consejos de CI, linter, tests, lockfile, .gitignore y Dependabot llevan los comandos de su
  ecosistema, y cuentan como demo y despliegue lo que toca: un APK o un vídeo, un notebook publicado, un diagrama y el
  `terraform plan`, un instalador. Más tecnologías reconocidas (pandas, scikit-learn, Terraform, Ansible, WPF, Unity…) con
  sus preguntas de entrevista; el titular de LinkedIn dice «de datos», «de infraestructura», «de escritorio» o «de
  videojuegos»; en Perfil eliges cómo te nombra (Desarrollador, Desarrolladora o «Perfil de desarrollo»); y hay una plantilla
  de README para cada tipo.
- **Seguridad y CV más justos**: los secretos se buscan también en `.properties`, `.yml`, `appsettings.json` y `.config`
  (contraseñas sin comillas, cadenas de conexión, secretos y tokens JWT); las credenciales de desarrollo evidentes
  (`postgres/postgres`, `root/root`, `localhost` en un `docker-compose`) ya no cuentan como secreto, ni lo que viene del
  entorno (`${DB_PASSWORD}`). La revisión del código detecta también SQL concatenado en C# (`$"SELECT … {id}"`), PHP,
  `String.format` de Java y cadenas partidas en varias líneas. Un CV sin texto (imagen, escaneo, Canva) ya no recibe una
  nota inventada: dice «No puedo leer tu CV» y cómo exportarlo con texto, y no entra en el plan. La coherencia entre CV y
  repos tampoco da un 100 regalado cuando el CV no afirma nada que comprobar.
- **Candidaturas**: cada acción de «Esta semana» tiene su botón («Ya lo he enviado», «Ya la he enviado», «Pasarla a descartada»; en
  la terminal, `filtro seguimiento hecho Acme`) y desaparece hasta que toque la siguiente. El seguimiento ya no es uno solo: el
  primero sale a los 7 días, el último una semana después de marcar el primero (con otro mensaje, el 13) y, si tampoco responden,
  te propone darla por cerrada. Las candidaturas pueden ser «en inglés» (las que vienen de Himalayas lo son): sus mensajes salen en
  inglés (14 a 19). Y con 10 candidaturas enviadas, «¿Por qué no me responden?» lee tu embudo: sin respuestas (y, si hay ofertas
  guardadas, su encaje medio para separar «te presentas a lo que no demuestras» de «falla el CV»), respuestas sin entrevistas y
  qué canal te funciona mejor.
- **Panel más accesible**: modo oscuro (sigue al sistema y se puede forzar con «Tema», en el pie; el coral no cambia y los
  contrastes se comprueban en las pruebas); el foco ya no se pierde al principio de la página: tras una acción va al aviso,
  al cambiar de pantalla va a su título, y hay un enlace «Saltar al contenido»; los avisos tienen botón de cerrar, los errores
  no se van solos ni al cambiar de pantalla y los «ok» tardan 12 s; el panel tiene su título principal (`h1`) y los informes ya
  no saltan de `h1` a `h3` en «Tu siguiente paso»; los campos sin etiqueta tienen nombre y los enlaces que abren otra pestaña lo
  dicen; y en Plantillas desaparece «Abrir» (abría el archivo en el ordenador): queda «Guardar copia» y, en los textos, «Ver el texto».
- **Modo «Estoy empezando»**: una casilla en Perfil (o `filtro inicio --novato`) que cambia el tono. El panel explica las palabras
  técnicas (CI, lockfile, linter, endpoint, README, demo…; hay 34 en `datos/glosario.json`) la primera vez que salen en cada
  pantalla, con un botón que despliega la definición, y los informes que sirve el panel las llevan subrayadas con su explicación.
  Inicio empieza por «Lo que ya tienes bien» (lo que ya cumples y más pesa) y propone una meta pequeña («Esta semana: 2 tareas de
  1 h») antes de lo que falta. Y la entrevista tiene la opción «Solo las 5 más probables», con la chuleta (en la terminal,
  `filtro entrevista --corta`), que en este modo viene marcada.

- **Perfil**: pantalla nueva para cambiar tus respuestas cuando quieras. Tecnologías y ciudades con selector múltiple y
  autocompletado (puedes añadir tecnologías que no están en la lista); tu usuario de GitHub carga tus repos públicos para
  marcarlos o desmarcarlos, y puedes añadir carpetas o repos de otra cuenta. El usuario de GitHub se cambia solo aquí; al
  cambiarlo se borra el informe del anterior.
- **Ofertas**: buscador de ofertas junior con el motor de offerscan sin IA ni navegador (Tecnoempleo, Manfred y Himalayas):
  descarta lo senior, lo viejo y lo que no es programación, quita repetidas, puntúa y lee la oferta completa de las mejores.
  «Guardar y analizar» la pasa a tus ofertas con su radiografía; «Ya me he presentado» la apunta sola en Candidaturas.
- **Empresas**: las empresas que contratan junior según tu búsqueda, con sus ofertas y las mismas acciones de candidatura. El
  radar de GitHub sigue como opción avanzada.
- **Mis proyectos**: «Revisar todos» con el estado de cada proyecto mientras se analiza y, en cada tarjeta, su nota y lo primero
  que arreglaría en ese proyecto.
- **LinkedIn**: además del export, el PDF del perfil («Más → Guardar en PDF») para revisarlo al momento mientras llega el
  archivo de LinkedIn.
- **Inicio**: lo que falta para completar la nota lleva botones a la pantalla (y a la web) donde se hace.
- **Mi CV**: los PDF se leen igual de bien con pdftotext que solo con pypdf (sin avisos de precisión), y el texto oculto se
  busca dentro del PDF (texto en blanco, invisible o de menos de 4 pt). «Sin texto oculto» sale como superado, con cómo
  comprobarlo tú, sin cambiar la nota.
- **Plantillas**: CV más completos (perfil, dos proyectos con cifras, habilidades agrupadas, experiencia, formación,
  certificaciones e idiomas) generados con `scripts/plantillas.py` en Word, PDF y LaTeX desde una sola fuente, y carta de
  presentación nueva. La pantalla las agrupa en CV en PDF, CV en Word y Textos.
- **Cabecera**: el menú va a la derecha de «Filtro Junior», con «takedeveasy» debajo; por debajo de 1200 px pasa a un desplegable.
- **Ofertas**: los resultados de la búsqueda se ven al terminar (antes solo salía el resumen) y desaparece «Importar de
  offerscan»: la búsqueda ya está dentro.
- **Entrevista**: las preguntas salen de leer tu código (`modulos/entrevista/codigo.py` y `datos/entrevista_codigo.json`):
  endpoints, validación, transacciones, excepciones tragadas, SQL concatenado, consultas en bucle, `useEffect` sin limpieza,
  tokens en localStorage, funciones largas, TODO, tus tests por su nombre, unas 40 librerías y tus commits de arreglo. Cada
  una cita el archivo y la línea, trae la repregunta que llega si respondes bien y su nivel. El banco por tecnología pasa de
  1–3 a 2–8 preguntas, y cada preparación del panel saca otra tanda.
- **LinkedIn**: los textos salen de la ficha de cada repo (`modulos/repo/ficha.py`: qué es según el README, tests, endpoints,
  prácticas y arreglos) y de lo que piden tus ofertas. Hay tabla «Lo que buscan los reclutadores» (cuántas ofertas piden cada
  tecnología y si está en tu LinkedIn, tu CV y tus repos), tres titulares (el de siempre, con lo más pedido y en inglés),
  aptitudes ordenadas por demanda, un proyecto por repo, plantilla para los puestos que no cuentan nada e ideas de
  publicación con borrador sobre lo que has hecho.
- **Repos**: el informe trae «Lo que te marcaría quien revise tu código», con archivo, línea y cómo arreglarlo, y la tarjeta de
  cada proyecto enseña las tres primeras. No cambia la nota.

## 0.5.0

Fase 5: el bucle semanal.

- **`filtro linkedin <export.zip | carpeta>`**: revisa tu LinkedIn con el export oficial («Obtener una copia de tus datos»). Solo abre
  siete archivos (`Profile`, `Positions`, `Education`, `Skills`, `Projects`, `Certifications` y `Languages`): las conexiones y los
  mensajes no se abren nunca. Lectura tolerante (BOM, líneas «Notes:», columnas por nombre, CSV que faltan = «no aplica»). Nueve
  comprobaciones (titular, «Acerca de», aptitudes, proyecto, enlaces, ubicación, formación, experiencia y coherencia con el CV)
  con el texto propuesto con tus datos y una lista de comprobación manual de lo que el export no trae.
- **`filtro entrevista <repo> [--oferta] [--cv]`**: preguntas de entrevista deterministas (sin IA) a partir de la tecnología, las
  decisiones, los puntos débiles y los tres archivos más grandes de tu repo, de lo que la oferta pide y no demuestras y de las
  preguntas de siempre, cada una con por qué te la hacen, cómo responder con honestidad y su evidencia. Chuleta imprimible con
  tu presentación de 2 minutos.
- **`filtro demanda`**: mapa de demanda de las ofertas guardadas (mínimo 5): tecnologías por imprescindible y deseable, tu estado
  (demostrado, nombrado o falta), qué aprender o demostrar primero y el mercado (salario y su mediana, remoto, consultoras,
  ciudades). El plan agrupa las tareas de las ofertas con este mismo recuento.
- **`filtro seguimiento`** (`añadir`, `estado`, `mensaje`): `candidaturas.csv` (UTF-8 con BOM; se respetan las ediciones en Excel y
  las columnas extra, y la nueva columna `actualizado`), «Esta semana» con sus seis reglas, el embudo (desde 10 candidaturas
  enviadas) y los **mensajes** en `datos/mensajes.json` (once, con el nuevo de seguimiento): `plantillas/mensajes.md` se genera
  desde él al construir.
- **Importar**: `filtro importar offerscan <ruta>` (base de datos en solo lectura o informe `.jsonl`/`.csv`) y
  `filtro empresas --a-seguimiento`, sin duplicados.
- **Plan**: nuevos pesos (CV 25, proyectos 30, GitHub 10, LinkedIn 10, encaje 15, coherencia 10), LinkedIn y mapa de demanda dentro
  del plan y «Esta semana en tus candidaturas» arriba, con lo vencido justo debajo de «Tu siguiente paso». Las notas de `repo`,
  `cv`, `github`, `oferta` y `coherencia` no cambian.
- **Panel**: pantallas LinkedIn y Candidaturas (nueve en total, con menú desplegable por debajo de 600 px), «Prepárate la
  entrevista» en cada proyecto, mapa de demanda e importación de offerscan en Ofertas y «Añadir a mis candidaturas» en Empresas. La
  subida del zip de LinkedIn solo extrae los siete CSV permitidos, por nombre.
- **Zips de macOS y Linux**: el workflow de release los construye al crear una etiqueta `v*` (junto al de Windows). El
  `LEEME.txt` de cada zip explica el aviso de SmartScreen, el aviso del Mac o los permisos de ejecución en Linux.

## 0.4.0

Fase 4: lo que no hace nadie más.

- **`filtro oferta <oferta.txt> [--cv CV]`**: divide la oferta en imprescindible y deseable (marcadores en
  `datos/oferta.json`), aplica implicaciones (Spring Boot cubre Java, Next.js cubre React y JavaScript…) y, con CV, marca cada
  requisito como demostrado (1), nombrado (0,5) o que falta. El encaje pondera imprescindibles ×2 y deseables ×1. La
  radiografía detecta diez señales (consultora, junior que pide experiencia, salario sin banda, obra y servicio, prácticas,
  viajar, banda publicada, teletrabajo, mentoring y jornada intensiva), cada una con una pregunta para la entrevista.
- **`filtro coherencia [--cv CV] [--repo RUTA]`**: lo que dices y no demuestras (gravedad alta), lo que demuestras y no dices
  (con la línea de CV propuesta) y los enlaces de GitHub entre el CV y la candidatura. La nota es el porcentaje de
  afirmaciones respaldadas.
- **Vista ATS y texto oculto**: el informe de CV (HTML y panel) enseña el texto como lo lee un ATS, con las secciones
  detectadas y los requisitos resaltados. `cv.texto-oculto` (crítica) detecta en DOCX texto en blanco, oculto o de menos de
  4 pt, y en cualquier formato relleno de palabras clave; si no hay nada, queda «no aplica» y las notas de los CV limpios no
  cambian. El texto no va en `--json` salvo con `--incluir-texto`.
- **Plan y panel**: nuevos pesos (CV 30, proyectos 30, GitHub 15, encaje 15, coherencia 10); las tecnologías que faltan se
  agrupan entre ofertas («lo piden 3 de tus 4 ofertas»). Pantalla **Ofertas** nueva, vista ATS en **Mi CV** y coherencia en el
  resumen del **Inicio**.
- `filtro cv --oferta` usa el encaje de `filtro oferta`: las notas de CV con oferta cambian a propósito; las de CV sin oferta,
  no. Las notas de `repo` y `github` tampoco cambian.
- Corpus de ofertas de prueba en `tests/corpus/ofertas/` (escritas para los tests).

## 0.3.0

Fase 3: el zip.

- **Panel web local** (`filtro panel`, y doble clic en `FiltroJunior.exe`): servidor de la biblioteca estándar solo en
  `127.0.0.1`, en un puerto libre, con un token por sesión (403 sin él), sin servir nada fuera de sus rutas y con HTML, CSS y
  JS propios con la marca de takedeveasy. Seis pantallas: Inicio, Mi CV, Mis proyectos, GitHub, Empresas y Plantillas. Las
  operaciones largas corren en segundo plano con progreso; los errores salen como mensajes claros. «Elegir carpeta» usa el
  selector de Windows (`tkinter`).
- **Zip para Windows**: `scripts/construir.py` (PyInstaller en modo carpeta, icono generado desde la marca, `LEEME.txt` con el
  aviso de SmartScreen, `plantillas/` y `mi-candidatura/` vacía) y `.github/workflows/release.yml` (Windows al crear una
  etiqueta `v*`; macOS y Linux preparados y desactivados). Empaquetado, `mi-candidatura/` es la de junto al ejecutable.
- **Sin requisitos del sistema**: `pypdf` va dentro del ejecutable (extra opcional `pdf`, y `build` para construir) y lee PDF
  en modo *layout*, con detección de columnas, cuando no hay `pdftotext`. Una URL de GitHub se audita sin `git` descargando el
  zip por la API: el historial queda «no aplica» con un aviso que explica cómo instalar `git`. `filtro github` tampoco exige
  `git`.
- **Licencia del comprador**: `scripts/empaquetar.py --nombre --email` crea el zip con `licencia.json`; el pie del panel y
  `filtro --version` la muestran («Copia sin licencia» si no hay). No bloquea nada.
- Plantillas de CV (Word, PDF y LaTeX), `linkedin.md` y `mensajes.md` en `plantillas/`, sin referencias al libro.
- El token de GitHub del panel se guarda solo en `candidatura.json` y se usa también en `filtro plan`.
- ADR 0001 reformulada: nada que el usuario tenga que instalar.
- Las notas no cambian.

## 0.2.0

Fase 2: plan de acción.

- `filtro inicio`: asistente de siete preguntas (o `--no-interactivo` con opciones) que crea la carpeta `mi-candidatura/` con
  `candidatura.json`, `cv/`, `ofertas/` e `historial/`; `--cv` copia tu CV. Nunca borra lo que ya hay.
- `filtro plan`: ejecuta los módulos con datos (CV, repos, GitHub y ofertas), guarda cada informe en `historial/` y escribe
  `plan.html` y `plan.md` (y `--json`, con `modulo = "plan"`). Un módulo que falla no detiene el plan. `--sin-red` omite lo que
  necesita red.
- Nota global (CV 35, proyectos 35, GitHub 20, encaje con ofertas 10), recalculada sobre las áreas con datos y limitada a 49
  si hay un secreto expuesto.
- Plan semanal: tareas agrupadas entre repos, ordenadas por criticidad, gravedad y nota que suben por hora; semanas según tus
  horas, nota global estimada por semana y «Tu siguiente paso» explicado del todo.
- Progreso: nota anterior y actual, tareas resueltas y nuevas; `filtro plan --historial` lista la evolución.
- La portada y `filtro --help` empiezan por `inicio` y `plan`.
- Gravedades reales por comprobación en `datos/comprobaciones.json` (alta, media, baja o crítica). Las notas no cambian; sí
  puede cambiar el orden de las prioridades de cada informe.
- Nuevo `datos/plan.json` (horas por esfuerzo, pesos de las áreas, formaciones) y resúmenes del plan en `datos/notas.json`.

## 0.1.0

Primera versión de Filtro Junior, de takedeveasy.

- Comando único `filtro` con cuatro subcomandos: `repo`, `cv`, `github` y `empresas`, cada uno con su ayuda y ejemplos.
  `filtro` sin argumentos muestra la portada con los comandos.
- Opciones comunes con el mismo significado en todos: `--html`, `--md`, `--json`, `--sin-informe`, `--abrir`, `--sin-color`,
  `--online` y `--min`. Códigos de salida: 0 correcto, 1 nota por debajo de `--min`, 2 error de uso o de entrada.
- Modelo único: todos los módulos devuelven un `Informe` hecho de `Hallazgo`s, cada uno con gravedad y esfuerzo.
- Motor de informes único (terminal, HTML, Markdown y JSON de esquema 2) con la identidad de takedeveasy. El HTML es un solo
  archivo con fuentes y logo incrustados, sin recursos externos.
- Cada informe empieza por «Tu siguiente paso». Cada punto a mejorar explica qué falla, por qué importa y cómo arreglarlo.
- `filtro cv`: lee `.pdf` (con `pdftotext` o `pypdf`), `.docx`, `.txt` y `.md`; `--oferta` muestra qué tecnologías de la oferta
  nombra el CV y cuáles faltan; `--online` comprueba los enlaces.
- `filtro github`: perfil y repos destacados (fijados con `GITHUB_TOKEN`, o los más recientes), con la nota de cada repo.
- `filtro empresas`: empresas con equipo técnico en una ciudad, sin nota, con CSV de seguimiento (columnas en
  `datos/tracker.json`).
- Si falta un requisito (token de GitHub, lector de PDF, `git`), el mensaje dice qué falta y cómo conseguirlo en cada sistema.
- Textos, pesos, notas y diccionario de tecnologías en `src/filtro_junior/datos/*.json`.
- Las notas de repo, CV y perfil coinciden con las de `tde-audit` 1.3.0.
- `--tipo` sustituye a `--perfil` en `filtro repo`.
