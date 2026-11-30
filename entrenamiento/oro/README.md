# Conjunto de oro: textos reales para evaluar

El dataset de `datos/` es sintético: sirve para entrenar, pero sus métricas son optimistas porque el generador y la rúbrica son del
mismo autor. **La única cifra que vale es la de estos textos reales**, que nunca se usan para generar plantillas ni para entrenar.

## Protocolo (unos 20 textos por tipo)
1. **Recoge** unos 20 textos reales por tipo (viñetas de CV, titulares, «Acerca de», primer párrafo de README): tuyos, de versiones
   antiguas de tu CV, o de compañeros **con su permiso**. Busca variedad: que haya de todas las etiquetas, no solo buenos.
   Reparto orientativo: 5 por etiqueta (0, 1, 2, 3).
2. **Añádelos** desde un `.txt` (bloques separados por línea en blanco):
   `python entrenamiento/anadir_propio.py vineta mis_vinetas.txt --nombre "Nombre Apellido"`.
   Se anonimizan (correo, teléfono, enlaces personales, nombre) y quedan con `origen: "propio"` y `particion: "evaluacion"`.
   **Revisa a ojo** que no quede ningún dato personal (empresas pequeñas, ciudad y fecha juntas…).
3. **Etiqueta a ciegas** con `RUBRICA.md`, rellenando `etiqueta` en `oro/<tipo>.jsonl`, sin pasar antes el texto por el filtro.
4. **Segunda opinión** (recomendado): otra persona rellena `etiqueta_2` sin ver la tuya. `python entrenamiento/acuerdo.py oro <tipo>`
   da el kappa; por encima de 0,6 la rúbrica es clara; por debajo, se discuten los desacuerdos y se aclara la rúbrica (no las etiquetas
   para que cuadren). Si hay discrepancia, queda como `etiqueta` la que acordéis.
5. **Evalúa**: `python scripts/entrenar.py <tipo> --salida <tmp>` imprime y guarda `metricas.oro` aparte. Con 20 ejemplos el margen es
   grande (±20 puntos de exactitud): úsalo para detectar fallos gordos, no para afinar decimales.

## Dos lotes: `oro` y `prueba`
En cuanto se ajusta el generador mirando los fallos sobre un lote, ese lote deja de ser una medida neutral. Por eso hay dos:
- `oro/<tipo>.jsonl`: se puede mirar para mejorar plantillas y rúbrica.
- `oro/<tipo>_prueba.jsonl` (`anadir_propio.py … --prueba`): **nadie lo mira para ajustar nada**. Sale en `metricas.prueba` y es la
  cifra que vale para una activación. Si algún día se usa para ajustar, pasa a `oro` y hace falta un lote nuevo.

## Privacidad
`oro/*.jsonl` está en `.gitignore`: son textos reales y el repositorio puede ser público. Si quieres compartirlos, decide tú qué subes.
