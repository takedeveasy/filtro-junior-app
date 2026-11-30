# Sexta ronda (G) · tabla de notas antes / después

Una sección por activación. Fuente: `scripts/huella.py` sin opciones (corpus fijo) y, donde el corpus no cubre el caso, medición con repos
sintéticos construidos a partir de `tests/corpus_agentes` (copiados a una carpeta temporal, sin tocar el corpus).

## A-1 · Repo: tests y stack (G4, G3; de G13 solo el reconocimiento de `*.tftest.hcl`)

Rama `feat/g-repo-tests`. **Visto bueno de takedeveasy: integración aprobada el 9-11-2026 (no cambia ninguna nota del corpus).** No se ha regenerado `tests/huella/notas.json`.

### Huella del corpus (`python scripts/huella.py`)

Salida: «La huella de notas no ha cambiado.» El corpus (`tests/corpus`, `tests/corpus_agentes`) no tiene ningún `*.tftest.hcl` ni un proyecto Flutter con
`android/` o `ios/`, así que **ninguna nota del corpus cambia** y `tests/test_huella.py` no falla en esta rama. El efecto solo se ve en repos como
los de la ronda 6 (`infra-pyme-aws`, `tapeo_malaga`), que no están en el corpus.

### Casos medidos (repos sintéticos: corpus + los archivos que faltan)

| Caso | Campo | Antes | Después | Hallazgo | Comentario |
|---|---|---|---|---|---|
| `agente-03__infra` + `tests/red.tftest.hcl` (2 `run`) | `repo.tests` | 0 · «No encuentro tests.» | 0,3 · «1 archivo de test, 2 casos» | G4 | `.tftest.hcl` y `.tftest.json` son ruta de test y cada bloque `run "…" {` es un caso. Con 9 casos en varios archivos (como `infra-pyme-aws`) sube más allá de «casi sin tests». |
| ídem | nota del repo | 46 | 49 | G4 | +3 por 0,3 × 8 puntos de «Tiene tests»; con más casos se acerca a los +8 esperados (72 → ≈ 80). |
| `app-flutter` + `android/` + `ios/` | `repo.stacks` | `['kotlin']` | `[]` | G3 | `android/build.gradle` y su `MainActivity.kt` ya no se toman como un proyecto Kotlin cuando hay `pubspec.yaml` con `flutter`. |
| ídem | tecnologías del perfil (coherencia, entrevista, LinkedIn) | Kotlin, Swift, Dart, Flutter, Gradle | Dart, Flutter, Gradle | G3 | Kotlin y Swift salen de `.kt`/`.swift` de `android/` e `ios/`; ya no. Desaparecen las preguntas de Kotlin, «añade Kotlin y Swift a tu CV» y «API con Kotlin y Swift». |
| ídem | `repo.tests-comando` | 1 | n/a | G3 | **Efecto secundario:** el 1 era un acierto espurio, solo existía porque el stack «kotlin» falso pedía un comando de test de Gradle. Flutter no tiene stack propio en `detectar_stacks`, así que el comprobador no aplica. |
| ídem | nota del repo | 29 | 27 | G3 | −2 por lo anterior (en `tapeo_malaga` real la coherencia sube de 80 a ≈ 90-100 al desaparecer «añade Kotlin y Swift», no medida aquí: falta el repo). |

### Nota de diseño

- Las plataformas generadas están en `datos/coherencia.json` (`flutter_plataformas`: android, ios, macos, linux, windows, web) y se aplican solo si
  hay `pubspec.yaml` con la palabra `flutter` (`plataformas_flutter` en `modulos/repo/repo.py`). Se excluyen de: detección de stack, manifiestos y extensiones
  de las tecnologías del perfil, firmas por código y selección de archivos que se analizan (`codigo/fuentes.py`). Las firmas por archivo (p. ej. `build.gradle` → Gradle)
  no se tocan, por eso «Gradle» sigue saliendo.
- Un proyecto Android nativo (sin `pubspec.yaml`) no cambia.

Rama `feat/g-repo-clase`. No cambia ninguna nota (sin visto bueno necesario).

## A-2 · clase de proyecto (G7)

**Cambio:** en `datos/clases_proyecto.json` la clase `web-back` declara `gana_a: {datos: [...]}` (Django, Flask o FastAPI en `requirements*.txt`/`pyproject.toml`/`Pipfile`; `laravel/framework` en `composer.json`).
`clase_de` (`modulos/repo/clase.py`) descarta `datos` cuando se cumple esa regla, así que la app pasa a `web-back` (o `web-full` si además hay frontend en Node). Un proyecto de datos sin esos marcos (incluido Streamlit) sigue siendo `datos`; `movil`, `escritorio`, `videojuego` e `infra` no se ven afectadas.

### Notas que cambian en el corpus (`scripts/huella.py`)

`La huella de notas no ha cambiado.` Ningún repo de `tests/corpus_agentes/` mezcla Django/Flask/FastAPI/Laravel con pandas/notebook, así que **no cambia ninguna nota** (repos, CV, ofertas, encaje ni LinkedIn).

| Repo | Antes | Después | Comentario |
|---|---|---|---|
| (ninguno del corpus) | — | — | Sin cambios de nota en la huella. |

### Medición fuera del corpus: `shelf-tracker` (agente 03, ronda 6, hallazgo G7)

Copia local del repo de la ronda (`fj-ronda6/agente-03/repos/shelf-tracker`), comparando `master` con esta rama:

| Repo | Antes | Después | Comentario |
|---|---|---|---|
| shelf-tracker | clase `datos`, nota 89 | clase `web-back`, nota 89 | La clase cambia; la nota del repo no. Las prioridades (`repo.tipado`, `repo.decisiones`, `repo.versiones`, …) y todas las fracciones son idénticas. |

El «70 → a medir» del plan no se reproduce con esa copia (hoy da 89 en `master`): la copia de `fj-ronda6` no es la que se midió en la ronda, o ya incluye arreglos. La nota de repo no depende de la clase aquí porque `repo.demo` pasa en ambas (enlace a una demo). Lo que sí cambia es lo que depende de `repo.clase`: etiqueta de demo («demo online» y no «notebook publicado»), consejos de demo/despliegue, `stack_visible` (HTML/CSS cuentan en web) y, aguas abajo, los textos de la presentación de 2 minutos y de la entrevista. El «+3,5 por notebook» del hallazgo no se ha podido localizar ni reproducir aquí (no aparece en la huella del corpus ni en esta copia de shelf-tracker); queda por confirmar con el repo original de la ronda.

Salida de `scripts/huella.py` (sin opciones) sobre `tests/corpus_agentes/` frente a `tests/huella/notas.json`. La huella **no** se ha regenerado:
`tests/test_huella.py` falla en esta rama a propósito (17 diferencias, todas explicadas aquí).

## A-3 · Repo: demo y capturas sin comprobar (G5)

Qué cambia:
- `example.com/.org/.net` y las URLs con `tu-`/`mi-` (host o ruta) ya no cuentan como demo, ni en `repo.demo` ni en `repo.despliegue` (con o sin `--online`).
- Sin `--online`, cualquier demo enlazada (servidor de demos, release, itch.io, notebook publicado…) vale 0,5 («posible, sin comprobar»); con `--online` se sondea
  (responde 1, lenta 0,6, caída 0,2). Las demos que viven en el propio README (diagrama, GIF) siguen valiendo 1.
- Una imagen del repo que pesa menos de 2 KB o es de un solo color (PNG) no cuenta como captura. Las remotas, los SVG y las rutas que no existen se siguen contando.
- Coherencia y entrevista: `perfil.demo` exige fracción 1, así que con 0,5 ya no afirman «demo desplegada» ni «Hay una build/APK/instalador…» (sin tocar `coherencia.json` ni `entrevista/__init__.py`).

| Repo del corpus | Antes | Después | Motivo |
|---|---|---|---|
| `e2e2__agente-07__gestor-taller` | 32 | 29 | La release `…/releases/tag/v1.0` era «Instalador o vídeo» (1/1); sin `--online` pasa a 0,5. −2,5 puntos de peso, −3 de nota. `repo.demo` entra en prioridades. |
| `e2e__agente-03__lista-compra-android` | 46 | 41 | Release de APK 1 → 0,5 (−2,5) y las 2 «imágenes» del README son diminutas o de un color: capturas 1 → 0 (−2). |
| `e2e__agente-05__infra-s3-ec2` | 56 | 54 | La imagen del README no es una captura (< 2 KB o color liso): capturas 1 → 0 (−2). |
| `e2e__agente-06__inventario-wpf` | 48 | 45 | Release del instalador 1 → 0,5 (−2,5). |
| `e2e__agente-09__plataformas-unity` | 37 | 32 | itch.io sin comprobar 1 → 0,5 (−2,5) y la imagen del README no es una captura 1 → 0 (−2). |
| `e2e__agente-10__booking-app` | 53 | 50 | `booking-app-demo.vercel.app` sin comprobar 1 → 0,5 (−2,5). `repo.despliegue` no cambia (0,6). |

Los demás repos del corpus no cambian. Los casos de la sexta ronda (`tienda-e2e` 89, `shelf-tracker` 89, `gestor` y `rutas-bilbo` 97) no están en el corpus: aquí solo
se pueden dar como estimación del plan (−5 de demo y −2 de capturas falsas en el peor caso; con 0,5 la caída por demo es de −2,5, no de −5, salvo que el enlace
sea de ejemplo/plantilla, que da −5).

Prioridades: `repo.demo` sube a las 5 primeras en gestor-taller, lista-compra-android, inventario-wpf, plataformas-unity y booking-app.

### Tests existentes cuyo valor esperado se ha cambiado (autorizado por takedeveasy para A-3; solo los que dependen de «demo sin `--online` = 0,5»)

| Test | Antes → después | Por qué |
|---|---|---|
| `test_clases_proyecto.DemoPorClaseTest` (APK, notebook, release de escritorio) | `fraccion` 1 → 0,5 | Una release/notebook enlazado sin `--online` es «posible». |
| `test_comprobaciones.test_online_demo_probe` | estado `ok` → `parcial` sin `--online` | Idem (con `--online` el resto del test no cambia). |
| `test_github.test_la_nota_mezcla_proyectos_75_y_perfil_25` | (89, 96, 67) → (87, 94, 67) | El repo de ejemplo enlaza `…onrender.com`: −2,5 de peso en proyectos. |
| `test_github.test_perfil_con_token_usa_los_fijados` | (93, 83) → (91, 83) | Idem. |
| `test_github.test_con_token_pero_sin_fijados_lo_dice` | (85, 53) → (84, 53) | Idem. |

Sin cambiar ningún valor esperado, solo la preparación: `test_consejos_por_clase.test_escritorio_con_release_…` y
`test_linkedin.test_titular_con_el_rol_…` ponen `repo.online = True` con `red.probe` simulado en `ok` (necesitan una demo comprobada).
`tests/fixtures.py` y `test_calibracion.py` escriben ahora un PNG real en `docs/panel.png` (antes los 3 bytes de «png»), para que su captura siga contando.

## G-4 · `.env` sin credenciales: ya no es «urgente» (G11 a)

Rama `feat/g-bloque2`. **Visto bueno: instrucción de takedeveasy del 10-11-2026 («dale caña hasta cerrar todo»).** `scripts/huella.py` sin opciones, antes de regenerar:

| Repo del corpus | Nota | Prioridades (5 primeras) antes | Prioridades después |
|---|---|---|---|
| `e2e2__agente-10__tiendalaravel` | sin cambio | `env-versionado`, `demo`, `readme-arrancar`, `readme`, `tests` | `demo`, `readme-arrancar`, `readme`, `tests`, `readme-que-es` |
| `e2e3__agente-10__tienda-laravel` | sin cambio | `env-versionado`, `tests`, `demo`, `readme-arrancar`, `readme` | `tests`, `demo`, `readme-arrancar`, `readme`, `readme-que-es` |

Solo cambia el orden de prioridades de esos dos repos (un `.env` versionado sin credenciales baja de «crítica» a «media»); ninguna nota cambia. Huella regenerada con `--actualizar`.

## A-7 · CV: nombre de archivo (G19)

`scripts/huella.py` sin opciones: «La huella de notas no ha cambiado» (ningún CV del corpus lleva sufijo de versión ni es `.md`). Efecto medido con `tests/test_cv_archivo.py`:

| Nombre | `cv.archivo` antes | Después | Nota del CV |
|---|---|---|---|
| `Lucia-Ramos-CV-v2.pdf`, `-final.pdf`, `_2026.pdf`, `-2026-v3.docx` | aviso (0,5 de 2) | ok | +1 |
| `Lucia-Ramos-CV.md` / `-v2.txt` | aviso | ok | +1 |
| `cv final2.pdf`, `CV.pdf`, `documento.pdf`, `Lucia-Ramos-CVs.pdf` | aviso | aviso | sin cambio |

## A-6 · LinkedIn (G16, G20)

`scripts/huella.py` sin opciones: «La huella de notas no ha cambiado» (el corpus no incluye exports de LinkedIn). Efecto medido con `tests/test_a6_linkedin.py`:

| Caso | Antes | Después |
|---|---|---|
| «Configuro GitHub Actions… uso Git. Soy QA junior» (`pasa-actions-git`) | no pasa (apartado 0/20) | pasa (20/20) |
| «Analista de sistemas junior. Automatizo pruebas con Selenium.» / «Tester junior con Postman y Jira.» | no pasa | pasa |
| «Me interesa JavaScript y todo lo que se pueda hacer con él.» (`c03-aprendo-js`) | pasa | no pasa (es una frase de aprender) |
| `texto_linkedin()` con `Languages.csv` | sin idiomas | con idiomas: «Inglés» del perfil ya cuenta en la coherencia con el CV |

Los cambios son de `datos/inteligencia.json` (`acerca_regla.vigente`: `aprende`, `rol`, `uso`; se añade `revisada` y se conserva `congelada` como registro) y de
`modulos/linkedin/__init__.py::texto_linkedin`. **El lote ciego de R.5 deja de ser ciego**: si se vuelve a medir la regla, hay que rehacerlo.
Preparación de un test (sin cambiar ningún valor esperado): el CV de ejemplo de `test_linkedin.py` (`CV_ANA`) añade «Idiomas · Inglés B2», porque el export de ejemplo
ya declara inglés y ahora la coherencia lo compara.

## A-8 · Plan por CLI (G22)

`filtro linkedin <export> --carpeta X` guarda ahora en `X/linkedin/` los siete CSV permitidos (zip o carpeta; el zip no se guarda, Connections/Messages nunca), sustituye
los de un export anterior y avisa en stderr; sin `--carpeta` no guarda nada. `ejecucion._linkedin` ya leía esa carpeta, así que `filtro plan` por CLI incluye
LinkedIn igual que el panel. `scripts/huella.py`: sin cambios (la huella no mide el plan). Pruebas: `tests/test_a8_linkedin_cli.py`.

## A-4 · Coherencia (G8)

`scripts/huella.py` sin opciones: «La huella de notas no ha cambiado» (el corpus de la huella no incluye CV ni mide la coherencia). Casos medidos con `tests/test_a4_coherencia.py`:

| Caso | Antes | Después |
|---|---|---|
| Laravel con `DB_CONNECTION=mysql` en `.env`/`.env.example` o `env('DB_CONNECTION','mysql')` en `config/database.php` | «Dices MySQL y ningún repo lo usa» | MySQL (y SQL) demostrados |
| Laravel con `DB_CONNECTION=sqlite` | no MySQL | no MySQL (sin cambio) |
| Android con `androidx.room` o `@Query`/`@Dao` | «Dices SQL…» sin respaldo | SQL demostrado |
| Django con `DATABASES = {…}` (`django.db.backends`) | «Dices SQL…» sin respaldo | SQL demostrado (`…backends.mysql` también da MySQL) |
| «Restaurante Demo», «Taberna Demo S.L.», «Cliente: Demo Estudio» en el CV | «demo desplegada» sin enlazar | no es una demo (Demo con mayúscula solo cuenta con «Demo:») |
| «Demo: https://…», «demo desplegada», «Mira la demo.», «desplegada en Vercel» | cuenta | cuenta (sin cambio) |

Efecto esperado en la ronda 6 (repos que no están en el corpus): `reservas-sala` (05) coherencia 71 → ≈ 100, `rutas-bilbo` (06) 88 → 100 y `infra-pyme-aws` (08) pierde «demo desplegada».

## A-1 (resto) · Repo: androidTest, Compose/Room y ayudas de test (G4, G13)

`scripts/huella.py` sin opciones: «La huella de notas no ha cambiado» (el corpus no tiene `src/androidTest`, `TestCase.php` ni fakes sin casos). Casos medidos con `tests/test_repo_tests_stack.py`:

| Caso | `repo.tests` antes | Después |
|---|---|---|
| `app/src/androidTest/…/ListaTest.kt` con 3 `@Test` (Compose, Room, instrumentados) | 0 · «No encuentro tests.» | 0,3 · «1 archivo de test, 3 casos» |
| Laravel: `tests/TestCase.php`, `tests/CreatesApplication.php` + 1 test | 0,6 · «3 archivos de test, 1 caso» | 0,3 · «1 archivo de test, 1 caso» |
| `src/test/…/FakeRepositorio.kt`, `MockApi.kt` (sin casos) + 1 test | 0,6 · «3 archivos de test, 1 caso» | 0,3 · «1 archivo de test, 1 caso» |
| `FakeRepositorioTest.kt` con un `@Test` | cuenta | cuenta (sin cambio) |

`src/androidTest` también es código de test para el análisis de código (`ES_TEST`): no entra en duplicados ni olores de producción.
Las firmas de Room y `@Query` para la coherencia están en A-4.

## A-2 (resto) · Repo: heurísticas (G14, G11 b, G23)

Rama `feat/g-bloque2`. **Visto bueno: instrucción de takedeveasy del 10-11-2026 («dale caña hasta cerrar todo»).** Cambios: `readme-stack` acepta una línea con ≥ 3 tecnologías bajo
cualquier título (sin títulos ni enlaces, para no premiar el README de la plantilla de Vite); `readme-arrancar` acepta «lanzar», «correr», «levantar» y «Run:» con comando;
`docs/decisiones.md` cuenta como documento de decisiones; linter con `pint.json`, `laravel/pint` y `dotnet format` en el CI; lockfile n/a en Go y JS sin dependencias;
`.gitignore` pide `.env` como línea completa (no `.env.backup`) y solo si el proyecto lo usa; sin «JavaScript sin tipos» por los `*.js` de Laravel; aviso al analizar una
subcarpeta de un repo mayor (G23) y la subcarpeta hereda licencia, CI y README de la raíz de git (`Repo.heredados`); la huella no cambia: el corpus no contiene subcarpetas de monorepos.

Huella del corpus (`scripts/huella.py`, antes de regenerar): 13 repos suben, ninguno baja; efecto por comprobación:

| Comprobación | Repos (corpus_agentes) | Antes → después | Nota del repo |
|---|---|---|---|
| `repo.readme-stack` | tareas-android, infra, repo-analisis, gestor-taller (×2), repo-api, repo-android, reservas-api, api-biblioteca | 0 → 1 | +2 a +3 |
| `repo.gitignore` | unity-runner, todolista, lista-compra-android, plataformas-unity, booking-app (no usan `.env`) | 0,65 → 1 | 0 a +1 |

Notas (antes → después): tareas-android 29→32, infra 46→49, repo-analisis 37→39, gestor-taller 29→32 y 35→37, repo-api 27→30, repo-android 32→34, todolista 41→42,
reservas-api 47→49, lista-compra-android 41→42, api-biblioteca 35→38, plataformas-unity 32→33, booking-app 50→51. Los demás repos del corpus no cambian.
Pruebas: `tests/test_a2_heuristicas.py` (18 casos); la suite completa solo falla `test_huella`, que se regenera con esta activación.

## A-5 · Diccionario de tecnologías y encaje (G9, G10, G17) · **parcial**

Rama `feat/g-bloque2`. **Visto bueno: instrucción de takedeveasy del 10-11-2026.** `scripts/huella.py` sin opciones: «La huella de notas no ha cambiado» (ni el CV ni las ofertas del corpus de la huella
usan las tecnologías nuevas). Suite completa en verde. Efecto medido con `tests/test_a5_diccionario.py`:

| Cambio | Antes | Después |
|---|---|---|
| Se reconocen ASP.NET Core, Entity Framework Core, xUnit, Katalon, TestRail, Zephyr, Xray, Postman, Gherkin/Cucumber, Appium, TanStack Query, Zustand y «Compose» a secas (no «Docker Compose») | no cuentan en el encaje ni en «No reconozco» | cuentan; con implicaciones (EF Core → .NET, C#, SQL; Katalon/TestRail/Zephyr/Xray/Gherkin/Appium → Testing…) y afinidades (TestRail↔Zephyr↔Xray 0,7; Katalon↔Selenium 0,6…) |
| Oferta QA con Katalon, TestRail, Xray, Postman, Gherkin y Appium frente a un CV de Java | encaje alto (solo veía Java) | < 60 |
| «Inglés fluido»/«avanzado»/C1 pedido y CV con «Inglés B1» | demostrado (1) | nombrado (0,5); sin nivel pedido o sin nivel en el CV, sin cambio |
| «Técnico de sistemas» | la oferta se descartaba como «no es de programación» y el CV no contaba el rol | la oferta se compara; `sistemas`, `analista`, `tester` y «técnico de sistemas» cuentan como rol en las primeras líneas |
| `menciones.py` con «X o Y» | sin cambio necesario: las dos mencionadas se leen una vez conocidas Katalon y similares | — |

**No hecho (bloqueado por una regla del proyecto):** añadir **Room** e **ISTQB**. Aparecen en `tests/corpus/ofertas/10-qa-testing.txt` y `11-android-kotlin.txt`, cuyos `.json`
esperados no se pueden modificar (regla 5: `tests/corpus/` solo se puede ampliar). Hacen falta permiso explícito para actualizar esos dos `.json` (ISTQB sería un deseable más
de la 10; Room un imprescindible más de la 11). **Tampoco** se ha tocado «Jira y Scrum pasan a nombrado»: `test_oferta.test_idiomas_y_metodologias_basta_con_nombrarlos`
fija `Scrum` en Habilidades como «demostrado».

## A-5 (cierre) · Room, ISTQB y Jira/Scrum «nombrado»

**Visto bueno de takedeveasy (10-11-2026, «permiso con todo»)** para actualizar `tests/corpus/ofertas/10-qa-testing.json` (+ISTQB deseable) y `11-android-kotlin.json` (+Room imprescindible)
y `test_idiomas_y_metodologias_basta_con_nombrarlos` (Scrum solo en Habilidades: demostrado → nombrado). Jira y Scrum/Agile salen de `basta_nombrar`; Inglés y Git se quedan.

Huella (antes de regenerar), solo ofertas 10 y 11 contra los CV del corpus, todas a la baja y pequeñas:

| Caso | Encaje antes → después | Nota |
|---|---|---|
| `10-qa-testing` con CV FP / english / grado | 30,0 → 27,3 | 96 → 95 (CV english, FP, grado) |
| `10-qa-testing` con CV bootcamp | 60,0 → 54,5 | sin cambio |
| `11-android-kotlin` con los cuatro CV | 25,0 → 20,0 | sin cambio |
| `oferta_vs_cv_fp` 10 / 11 | 30 → 27 / 25 → 20 | 30 → 27 / 25 → 20 |

## A-9 · Rúbrica de CV (G2)

**Visto bueno de takedeveasy (10-11-2026, «permiso con todo»)**, incluido cambiar `test_pesos_de_cv_y_perfil_son_los_de_siempre`. Pesos del CV: `cv.pruebas` 20→25, `cv.proyecto` 15→20,
`cv.rol` 10→15, `cv.adjetivos` 5→10 (contenido: 70 de 150 puntos; antes 50 de 130). Además, `ejecucion.aplicar_tope_de_coherencia`: un CV con «dices sin demostrar» no pasa de 89 («Casi listo»),
conservando `nota_sin_tope`. La cifra de tests del CV frente a los repos ya la comprobaba la coherencia (`_hallazgo_cifra_de_tests`).

Huella del corpus: los 38 CV/oferta del corpus ya cumplen casi toda la rúbrica de contenido, así que **suben +1** (94-98 → 95-99); no hay bajadas. El efecto buscado (CV 100 → 80-90) se ve en CV con contenido flojo, que el corpus no tiene.
LinkedIn no se toca (sus pesos ya reparten 55 de 100 en contenido: titular 20, acerca 20, coherencia 10, proyecto 10…).
