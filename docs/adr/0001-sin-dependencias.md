# ADR 0001 · Nada que el usuario tenga que instalar

**Estado:** aceptada (reformulada en la fase 3)

**Contexto.** Quien usa Filtro Junior es un junior con un entorno propio y poco margen para pelearse con instalaciones.
Cada cosa que haya que instalar es un posible fallo, y cada dependencia es una puerta más por la que algo del ordenador del
usuario podría salir. Desde la fase 3 el producto se entrega como un zip que se descomprime y se abre con doble clic.

**Decisión.** El usuario final no instala nada: ni Python, ni `git`, ni `pdftotext`. Para eso:

- El código usa solo la biblioteca estándar de Python (el panel, `http.server`; el selector de carpetas, `tkinter`).
- `pypdf` es la única dependencia externa. Va dentro del ejecutable y es opcional fuera de él (`pip install filtro-junior[pdf]`);
  se importa en el momento de usarlo y nunca es obligatoria. Se usa si no hay `pdftotext`.
- `git` es opcional: con él se clonan las URL y se lee el historial; sin él se descarga el zip del repositorio con la API de
  GitHub y las comprobaciones del historial salen como «no aplica», con un aviso que explica cómo instalarlo.
- Las herramientas de desarrollo (`ruff`) y de construcción (`pyinstaller`, extra `build`) no forman parte del paquete ni del
  ejecutable.

**Consecuencias.** La instalación con pip tarda segundos y el zip funciona sin nada previo en el ordenador. A cambio, la
salida de terminal, el informe HTML, el Markdown y el panel se construyen a mano, las fuentes de la marca se incrustan en
cada página en lugar de pedirse a internet y el ejecutable pesa lo que pesa un intérprete de Python.
