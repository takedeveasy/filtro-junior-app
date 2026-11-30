# E5 · A2 + D5 · tabla de notas antes/después (3-11-2026)

Rama `feat/a2-tecnologias` (sale de `feat/inteligencia`). **Aprobado por takedeveasy el 3-11-2026.** Tras la aprobación: esperados del corpus (E5.4), huella regenerada en su propio commit (E5.5) y los avisos de D5 (E5.6).

## Qué se hizo

| Commit | Cambio |
|---|---|
| E5.1 | Las URLs no nombran tecnologías en el CV, las ofertas y la coherencia (`github.com/ana/pistalibre` ya no cuenta como Git). `datos.sin_enlaces` conserva las posiciones |
| E5.2 | Nuevas: Shopify, Rails, Vite, Stripe, OAuth/JWT, Excel, NLP, C++, Firebase, Sass, Airflow, Celery, UIKit y R. `JUnit5` se reconoce. Go con contexto (`golang`, `go.mod`, «Python, Go, Rust», «- Go», «con Go», «Go y Rust»; ya no «let's go, team»). `Spring` separado de `Spring Boot` (Spring Boot implica Spring y Java) |
| E5.3 | Corrección mía de E5.2: `spring-boot-starter` (con guion) se estaba perdiendo y los repos Spring Boot dejaban de detectarlo; ya no |

Stripe, Excel y Rails solo se reconocen con mayúscula inicial (son palabras comunes en inglés: *excel*, *stripe*, *rails*).
«R» solo con contexto («lenguaje R», `tidyverse`, `ggplot`, `RStudio`).

## Notas que cambian (`scripts/huella.py` sin opciones: 13 cambios)

Todos en dos ofertas del corpus de ofertas, por tecnologías que antes no se leían. **Ninguna nota de CV, repos, GitHub, LinkedIn, coherencia ni plan cambia.**

| Caso | Antes | Después | Por qué |
|---|---|---|---|
| `11-android-kotlin` con 4 CV (encaje) | 28,6 | 25,0 | Ahora la oferta pide también **Firebase** (deseable) y ningún CV de prueba lo tiene |
| `11-android-kotlin` · `oferta_vs_cv_fp` (nota) | 29 | 25 | Lo mismo |
| `13-datos-sql` con 3 CV (encaje) | 37,5 | 30,0 | Ahora la oferta pide **Excel** (imprescindible) y esos CV no lo tienen |
| `13-datos-sql` · `Nombre-Apellido-CV-grado` (encaje) | 75,0 | 60,0 | Lo mismo |
| `13-datos-sql` · `Nombre-Apellido-CV-grado` (nota) | 98 | 97 | Lo mismo |
| `13-datos-sql` · `oferta_vs_cv_fp` (nota) | 38 | 30 | Lo mismo |

¿Es el cambio que se buscaba? Sí: ambas ofertas mencionan esas tecnologías y antes se ignoraban, así que el encaje estaba inflado. Bajan unos puntos, nunca suben.

## Tests existentes que cambian de valor esperado (no se han tocado: regla 4)

| Test | Qué pasa | Qué habría que actualizar si se aprueba |
|---|---|---|
| `test_huella.test_las_notas_no_han_cambiado` | Los 13 cambios de arriba | Regenerar `tests/huella/notas.json` con `scripts/huella.py --actualizar`, en su propio commit |
| `test_oferta.TestCorpus` · `11-android-kotlin.json` | Aparece Firebase como deseable | Añadir `"Firebase"` a `deseables` |
| `test_oferta.TestCorpus` · `13-datos-sql.json` | Aparece Excel como imprescindible | Añadir `"Excel"` a `imprescindibles` |
| `test_demanda.test_las_tecnologias_salen_como_dicen_los_json_esperados` | Salen Firebase y Excel en la demanda del corpus | Nada más: sus esperados salen de los mismos dos JSON de las ofertas 11 y 13 |
| `test_vinetas.test_cada_caso` · «Integré la API de pagos de Stripe en el checkout» | Stripe ya es una tecnología: el caso esperaba «sin tecnología» | Cambiar el caso a «con tecnología» en `CASOS` de `tests/test_vinetas.py` |

Los JSON de las ofertas 11 y 13 están en `tests/corpus/` (se puede añadir, no modificar) y el caso de Stripe es un valor esperado de un test existente: hace falta tu visto bueno para tocarlos.

## D5, hecho tras la aprobación (E5.6)

- **Experiencia pedida:** si la oferta pide años de experiencia y ninguna señal lo cubre (por ejemplo «2 años» sin la palabra «junior»), sale un aviso con la frase. No cambia el encaje.
- **Menciones sin reconocer:** `extra["menciones_sin_reconocer"]` y un aviso («En la oferta aparecen y no reconozco: …»). En el corpus solo sale `Room` (Android Room), un acierto real. Textos y lista de palabras a ignorar en `datos/oferta.json`.
- Las notas no se mueven por estos avisos (la huella no cambia con ellos).
- Sin entrada en `esfuerzo_largo` ni preguntas propias de entrevista para las tecnologías nuevas: se tratan como las demás.
