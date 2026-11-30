# 3.8 · activación del clasificador · antes / después

Aprobada por takedeveasy. `cv.pruebas` y `linkedin.titular` suman a su regla el modelo entrenado (mitad y mitad). Quedan fuera: «Acerca de» (lo juzga la regla validada, A.6 de PLAN-ACERCA) y el README (sin modelo, F1 real 0,71). El modelo no juzga los títulos de proyecto («Nombre · qué es · enlace»). Para que las plantillas de CV mantuvieran su nota se reescribieron 5 líneas de las plantillas inglesa y de grado (no se tocó el analizador). Sin esa mejora las plantillas bajaban 10 puntos.

| Campo | Antes | Después |
|---|---|---|
| cv/First-Last-CV-english.docx/05-remoto-python/encaje | 50.0 | 66.7 |
| cv/First-Last-CV-english.docx/05-remoto-python/nota | 97 | 98 |
| cv/First-Last-CV-english.docx/08-english-backend/encaje | 48.2 | 66.4 |
| cv/First-Last-CV-english.docx/08-english-backend/nota | 97 | 98 |
| cv/First-Last-CV-english.docx/13-datos-sql/encaje | 30.0 | 50.0 |
| cv/First-Last-CV-english.docx/13-datos-sql/nota | 96 | 97 |
