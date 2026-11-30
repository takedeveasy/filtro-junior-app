# ADR 0002 · Tope de nota por secretos expuestos

**Estado:** aceptada

**Contexto.** Quien revisa candidatos descarta un repositorio con credenciales expuestas sin mirar nada más, aunque el resto
sea excelente. Una media ponderada lo escondería detrás de otras buenas notas.

**Decisión.** Si falla una comprobación crítica (claves en el código o archivos de secretos versionados), la nota de ese
repositorio se limita a 49 y esa comprobación encabeza las prioridades. El informe muestra también la nota que tendría sin el
tope. La gravedad `critica` de una comprobación y su marca de crítica en `datos/comprobaciones.json` deben coincidir.

**Consecuencias.** La nota refleja el criterio real de quien evalúa. Un falso positivo baja mucho la nota, por eso los patrones
ignoran valores de ejemplo y los secretos se muestran enmascarados.
