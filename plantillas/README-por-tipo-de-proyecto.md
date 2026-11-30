# README según el tipo de proyecto

Quien abre tu repositorio tarda 30 segundos en decidir si sigue leyendo. Lo que le convence cambia con el tipo de
proyecto: una web se enseña con un enlace, una app móvil con un APK y un vídeo, un análisis de datos con un cuaderno de Jupyter
publicado. Elige tu tipo, copia el esqueleto y cambia lo que va entre corchetes.

Todos empiezan igual: **qué es** en una frase, **para quién** y **qué prueba hay** (una cifra, un enlace, una captura).

---

## Web (frontend o backend)

La prueba es una demo desplegada que se pueda abrir sin cuenta.

```markdown
# [Nombre]

[Qué hace y para quién, en una frase.]

**Demo:** https://[tu-proyecto].onrender.com  ·  ![Captura](docs/captura.png)

## Tecnologías
[3 a 6 tecnologías, las que usas de verdad.]

## Cómo ejecutarlo
[comando de instalar]
[comando de arrancar]

## Tests
[comando de tests] · [N] tests, CI en cada pull request.
```

## App móvil (Android, iOS, Flutter, React Native)

Una app no se «despliega» como una web. La prueba es un APK (o una prueba en TestFlight) y un vídeo corto.

```markdown
# [Nombre]

[Qué hace la app y para quién.]

**Descarga:** [APK v1.0](https://github.com/[usuario]/[repo]/releases)  ·  [Vídeo de 30 s](https://youtu.be/[id])

| Lista | Detalle |
|---|---|
| ![](docs/lista.png) | ![](docs/detalle.png) |

## Tecnologías
Kotlin, Jetpack Compose, Room…

## Cómo ejecutarlo
Abre la carpeta en Android Studio, elige un emulador y pulsa Run.
Mínimo: Android [versión]. Sin claves de API: [o explica cómo conseguirlas].
```

## Datos y machine learning

La prueba es un análisis que se puede leer y repetir: el cuaderno de Jupyter publicado, los datos y las conclusiones.

```markdown
# [Nombre]

**Pregunta:** [la pregunta de negocio o de investigación que respondes.]
**Resultado:** [la conclusión con una cifra, por ejemplo «el modelo acierta el 87 % con F1 de 0,81».]

**Cuaderno:** https://nbviewer.org/github/[usuario]/[repo]/blob/main/analisis/analisis.ipynb

## Datos
[De dónde salen, cuántas filas, qué limpiaste y qué decidiste con los nulos.]

## Método
[Qué modelo, qué métrica y contra qué lo comparaste (un modelo trivial).]

## Cómo reproducirlo
pip install -r requirements.txt
jupyter lab analisis/analisis.ipynb
```

## Infraestructura y DevOps

La prueba es un diagrama y la salida del plan: se entiende qué montas y que funciona.

```markdown
# [Nombre]

[Qué infraestructura crea y para qué servicio.]

![Diagrama de la arquitectura](docs/arquitectura.png)

## Qué crea
[Lista corta: red, base de datos, servidor, balanceador…]

## Cómo aplicarlo
terraform init
terraform plan      # revisa antes de aplicar
terraform apply

Salida esperada: `Plan: [N] to add, 0 to change, 0 to destroy.`

## Coste y limpieza
[Cuánto cuesta al mes] · `terraform destroy` lo borra todo.
```

## Escritorio (WPF, WinForms, JavaFX, Electron)

La prueba es un instalador o un ejecutable y un vídeo.

```markdown
# [Nombre]

[Qué hace la aplicación y para quién.]

**Descarga:** [Nombre v1.0 (.exe)](https://github.com/[usuario]/[repo]/releases)  ·  [Vídeo de 30 s](https://youtu.be/[id])

![Ventana principal](docs/ventana.png)

## Tecnologías
C#, WPF, patrón MVVM…

## Cómo ejecutarlo desde el código
dotnet run
```

## Videojuego

La prueba es poder jugarlo: una build en el navegador o un ejecutable, y un vídeo.

```markdown
# [Nombre]

[Género, idea central y cuánto dura una partida.]

**Juega:** https://[usuario].itch.io/[juego]  ·  [Vídeo de 30 s](https://youtu.be/[id])

## Controles
[Teclas o mando.]

## Qué he hecho yo
[Lo que programaste: movimiento, enemigos, guardado… y qué assets son de terceros, con su licencia.]

## Cómo abrirlo
Abre la carpeta con Unity Hub ([versión exacta]) y pulsa Play en la escena Main.
```

---

## Antes de subirlo

- ¿El enlace de la prueba se abre sin iniciar sesión?
- ¿Los comandos del README funcionan en una carpeta limpia?
- ¿Hay al menos una cifra que se pueda comprobar?
- ¿Dices qué parte es tuya y qué es de terceros?
