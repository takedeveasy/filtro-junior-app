# F · quinta ronda: tabla de notas antes/después (5-11-2026)

**Aprobado por takedeveasy el 5-11-2026** (F1 y el resto de F6). Código en `f93b0ca` (F1) y `7919f61` (F6); la huella se regenera en su propio commit.

## Qué se hizo

| Punto | Cambio | ¿Mueve la huella? |
|---|---|---|
| F1 | El «Acerca de» de LinkedIn cuenta cifras con personas, ms, peticiones, horas…, y «Construí X con Y» como proyecto si Y es una tecnología | No (el export de prueba ya cumplía) |
| F6 · CI | Sin CI, `repo.ci-tests` no aplica: la falta ya la cobra `repo.ci`. Conserva el consejo de su stack | **Sí** |
| F6 · contadores | `extra.codigo.tests.casos` es la cifra del texto («N archivos de test, M casos»); la del análisis estático pasa a `funciones_de_test` | No (informativo) |
| F6 · «(no Java)» | En una oferta, «(no X)», «no buscamos X», «sin X», «excepto X» descartan la tecnología; «no solo X» no | No (ninguna oferta del corpus lo dice) |
| F6 · Elixir/tRPC | Menciones sin reconocer: nombres tras «con/en/de/usando» y nombres como `tRPC`; se ignoran «Stack», «APIs», «Clientes»… | No (aviso sin peso) |
| F6 · foto | Un CV con foto (imagen con forma y tamaño de foto, no un icono) lleva un aviso. Sin peso | No |
| F6 · chuleta | El hueco «[Explica por qué y qué alternativa descartaste.]» **se mantiene**: es como el resto de huecos de las guías y prepara la pregunta «¿por qué esa base de datos?» | — |

## Notas que cambian (`scripts/huella.py`: 68 cambios, 34 repos)

Todas por el CI contado dos veces. Ninguna nota de CV, ofertas, encaje ni LinkedIn cambia. Ninguna baja.

| Sube | Repos |
|---|---|
| +1 | kotlin-utils, tareas-android, unity-run, vite-tareas, tienda-spring, gestor-taller (e2e2), gastos-cli, tienda-flask (×2), repo-api, tiendalaravel, api-notas, pedidos-java-prueba, prediccion-ventas, lab-compose, seguridad-prueba, api-biblioteca, calculadora, plataformas-godot, plataformas-unity |
| +2 | godot-run, next-tienda, repo-analisis, appflutter, repo-android, godot-plat, unity-runner, gestor-taller (e2e3), app-flutter, todolista, lista-compra-android, inventario-wpf, booking-app |

En `inventario-wpf` y `booking-app` la quinta prioridad pasa de «El CI ejecuta tests o lint» a «Linter»: sin CI, lo primero sigue siendo crearlo (`repo.ci`, tercera prioridad).

## Pendiente

## F4 (opción A, aprobada el 5-11-2026)

El encaje del `plan` es el del CV, igual que `filtro oferta --cv` y `filtro cv --oferta`: quien recluta lee el CV. Lo que demuestran los repos y el CV no nombra
se enseña aparte («oferta1 25 % (con tus repos: 50 %)») y no puntúa. **Mueve la nota del plan** (área «encaje») en candidaturas cuyos repos demuestran
tecnologías que el CV no nombra: baja hasta la cifra de `oferta --cv`. La huella no cubre el plan, así que no cambia. Los tests de E1 en `tests/test_plan.py`
se reescriben con el comportamiento nuevo (aprobado).
