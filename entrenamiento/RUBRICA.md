# Rúbrica de etiquetas (0 a 3)

Una etiqueta mide **cuánta prueba da el texto de lo que su autor sabe hacer**, no lo bien escrito que esté. Para el clasificador, `etiqueta >= 2` es «buena».
La pregunta de fondo es la de quien recluta: *¿podría preguntarle por esto en una entrevista y que me lo demuestre?*

Formato de `datos/<tipo>.jsonl` y `oro/<tipo>.jsonl`:

```json
{"id": "vineta-00042", "texto": "…", "etiqueta": 0, "idioma": "es|en", "origen": "sintetico|propio", "plantilla": "vineta-2-3", "particion": "entreno|evaluacion"}
```

- `plantilla` agrupa las frases que salen del mismo molde: **la división se hace por plantilla, no por frase**, para que la evaluación mida
  si el modelo generaliza a moldes que no ha visto y no si se ha aprendido el molde.
- `origen: "propio"` (textos reales, ver `oro/README.md`) va **siempre** a evaluación y nunca se entrena con él.
- Sin datos reales de terceros. Los textos propios se anonimizan antes de guardarse.

## Reglas comunes
- **Tecnología concreta** = lenguaje, framework, base de datos o herramienta con nombre («Spring Boot», «PostgreSQL», «GitHub Actions»), o
  método comprobable («tests de integración», «caché», «paginación»). «Programación», «nuevas tecnologías» o «desarrollo web» no cuentan.
- **Resultado** = cifra plausible (tiempo, usuarios, tests, porcentaje), enlace o demo, o una decisión con su porqué. Un año, una versión
  o una fecha **no** son resultado («Java 21», «en 2023»). Una cifra imposible (300 % de cobertura) no cuenta como resultado, ni
  un porcentaje que nadie puede comprobar ni explica cómo se midió («+30 % de mantenibilidad», «+52 % de satisfacción»): un
  reclutador lo lee como relleno. Sí cuentan los conteos verificables (usuarios, tests, tiempos con su antes y después).
- Sin tecnología concreta no hay 2, aunque haya cifra: «Mejoré la satisfacción un 52 %» es 1.
- **Relleno de tecnologías** (lista larga sin decir qué se hizo con ellas) es **1**, por largo que sea: no prueba nada.
- **Frases hechas mezcladas con algo concreto**: se puntúa lo concreto; la frase hecha ni suma ni resta.
- **Fuera de alcance**: experiencia no técnica sin relación con el puesto se ignora; no sube ni baja la etiqueta.
- En la duda entre dos etiquetas, la **más baja**: el filtro prefiere pedir una prueba de más a dar por buena una que no está.

## vineta (línea de proyecto o experiencia del CV)
- **0** Vacía o adjetivos: «Responsable de tareas varias», «Persona proactiva», «Conocimientos de programación».
- **1** Dice qué, pero sin cómo ni prueba, o solo lista tecnologías: «Participé en el desarrollo de una aplicación web», «Tecnologías: Java, React, Docker, AWS».
- **2** Verbo de acción + qué + tecnología concreta, sin resultado: «Desarrollé una API REST de reservas con Spring Boot y PostgreSQL».
- **3** Lo anterior + resultado medible, enlace o decisión con porqué (fórmula XYZ: *logré X, medido por Y, haciendo Z*):
  «Bajé la respuesta del listado de 800 ms a 90 ms con un índice en PostgreSQL». Nombrar una herramienta (migraciones de Entity Framework, un ORM) sin decir por qué no es una decisión: sigue en **2**.

## titular (LinkedIn)
- **0** Genérico o vacío: «Estudiante en busca de nuevos retos», «Open to work».
- **1** Un rol sin stack, un stack sin rol, o rol + lugar: «Desarrollador», «Java, Spring, Docker», «Programadora en Madrid».
  **Un título, un curso o «estudiante» no es un rol**: «Técnico Superior en DAW | Java y Spring Boot» o «Estudiante de 2º de DAM | Angular» son un stack sin rol, es decir, **1**.
- **2** Rol + stack: «Desarrolladora backend junior · Java y Spring Boot».
- **3** Rol + stack + una prueba o foco concreto: «Backend junior · Java, Spring Boot · API de reservas con 24 tests y CI».
  Una cifra vaga («procesa registros en segundos», «en mi proyecto principal») no es prueba: se queda en **2**.

## acerca (párrafos de «Acerca de»)
- **0** Solo frases hechas («apasionado por la tecnología, con ganas de aprender»).
- **1** Cuenta quién es o de dónde viene, sin proyectos ni tecnologías concretas.
- **2** Cuenta qué busca y con qué tecnologías ha trabajado (o un proyecto sin resultado).
- **3** Además cuenta un proyecto concreto con un resultado, un enlace o una decisión.

Aclaraciones (R.1 de docs/PLAN-ACERCA.md, aprobadas el 7-11-2026):
- Para el 2, «qué busca» **no** es obligatorio: basta con decir con qué tecnologías con nombre trabaja o ha trabajado, ligadas a un rol o un uso.
- **Una sola** tecnología con nombre y un rol o foco claro es 2: «Desarrolladora backend con Java». Un rol genérico sin tecnología («Full Stack», «backend») es 1.
- **Relleno**: una lista de tecnologías sin rol, uso ni proyecto es 1, tenga las que tenga.
- La seniority, el país o no ser junior **no** son motivo para quitar un texto: se etiqueta por la prueba que da. **«quitar»** solo si no es un
  «Acerca de»: anuncio, comunidad, plantilla o placeholder, texto truncado o descripción de una aplicación.

## readme (primer párrafo de un README)
- **0** Vacío o plantilla («# proyecto», «# tfg ⏎ Proyecto de clase» con nombre genérico, el texto por defecto de Create React App o Laravel, «## Instalación» con un comando suelto).
- **1** Un nombre y poco más («App de tareas», «Mi proyecto final del ciclo»).
- **2** Qué es y para quién, con la tecnología principal. **Hace falta el «para quién»** (un club, una academia, un equipo): «Una app para reservar aulas» dice para qué sirve, no para quién, y «X is a … app built as my final project, developed with Angular» tampoco; ambos son **1**.
- **3** Qué es, para quién, cómo se ejecuta o se prueba, y una decisión o resultado.

## Revisión
`python entrenamiento/revisar.py <tipo>` saca 50 ejemplos al azar (semilla fija) **a ciegas**: se ve el texto, no la etiqueta, para no
anclar al revisor. Se etiqueta cada uno y `python entrenamiento/acuerdo.py revision <tipo>` compara con la etiqueta del generador
(kappa ponderado y acuerdo en bueno/malo). Si el kappa binario baja de 0,6 o se discrepa en más de 10 de 50, la rúbrica o las plantillas
están mal: se arreglan y se rehace la tanda. `--con-etiqueta` muestra la etiqueta, solo para depurar plantillas.
