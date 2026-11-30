# takedeveasy — Guía de estilo de marca

Herramienta de desarrollo (agentes, flujos y automatización sin código).
Personalidad de marca: **moderna, con energía y un toque retro**; profesional
pero cercana. El nombre juega con *"take it easy"* para developers:
**take · dev · easy**.

---

## 1. Logo

**Símbolo:** prompt de terminal `>_` dentro de un cuadrado redondeado.
**Wordmark:** `takedeveasy` en minúsculas, con la sílaba central **dev** en coral.

Versiones:
- **Principal** — icono + wordmark. Uso general: cabecera web, firmas, presentaciones.
- **Solo texto** — cuando hay poco espacio horizontal.
- **Solo icono** — favicon, avatar en redes, app icon.

Combinación de color del logo (versión clásica): fondo **Petróleo**, chevron **Coral**, guion **Crema**.

Reglas de uso:
- **Área de respeto:** deja alrededor del logo un margen igual a la altura de la barra del guion (`_`).
- **Tamaño mínimo:** el logo con icono no baja de ~28–30 px de alto (por debajo, el prompt se pierde).
- **No hacer:** no deformar ni rotar, no cambiar la tipografía, no teñir todo de coral, no colocarlo sobre fondos sin contraste.

---

## 2. Colores — paleta "Petróleo & Cobalto"

| Nombre | Rol | HEX | RGB |
|---|---|---|---|
| Petróleo | Primario · texto y titulares | `#14556B` | 20, 85, 107 |
| Cobalto | Secundario · botones y acciones | `#2E5EA8` | 46, 94, 168 |
| Coral | Acento · CTA principal | `#E97551` | 233, 117, 81 |
| Hielo | Apoyo · fondos suaves y chips | `#C4DDE6` | 196, 221, 230 |
| Crema | Base · fondo claro | `#FAF3E7` | 250, 243, 231 |

Estados *hover* (oscurecer un punto):
- Cobalto hover: `#254B85` — RGB 37, 75, 133
- Coral hover: `#D65F3C` — RGB 214, 95, 60

### Reglas de color
- **Proporción 60-30-10:** ~60% neutro (Crema / Petróleo), ~30% Cobalto, ~10% acento.
- **El Coral es exclusivo del CTA principal** de cada pantalla. Esa exclusividad es lo que lo hace destacar y convertir. Si aparece en varios sitios, pierde fuerza.
- **Jerarquía de azules:** Petróleo manda (texto, logo, títulos), Cobalto para acciones, Hielo como apoyo. Nunca al mismo nivel.
- **Dos escenarios de fondo:** Crema para piezas con mucho texto (web, docs, artículos); azul profundo (Petróleo) para impacto (hero, portadas de post, modo oscuro). En fondo azul, el texto pasa a Crema/blanco.

### Accesibilidad
- El **Coral** va en botones, badges, formas o titulares grandes; **nunca en texto de lectura pequeño**.
- El **cuerpo de texto** siempre en Petróleo (sobre claro) o Crema/blanco (sobre azul).
- Los botones Cobalto y Petróleo sobre Crema cumplen buen contraste.

---

## 3. Tipografías

Sistema tipográfico (todas gratuitas en Google Fonts):

| Uso | Fuente | Pesos |
|---|---|---|
| Logo y titulares | **Space Grotesk** | 700 (logo), 500–700 (títulos) |
| Cuerpo de texto | **Inter** | 400, 500 |
| Acento técnico (código, versiones, etiquetas, números) | **Space Mono** | 400 / 700, con moderación |

Enlaces:
- Space Grotesk — https://fonts.google.com/specimen/Space+Grotesk
- Inter — https://fonts.google.com/specimen/Inter
- Space Mono — https://fonts.google.com/specimen/Space+Mono

Import web:
```
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500&family=Space+Mono:wght@400;700&display=swap');
```

Jerarquía sugerida (web):
- **H1** — Space Grotesk 700, ~34–40 px
- **H2** — Space Grotesk 500, ~24–28 px
- **Cuerpo** — Inter 400, 16 px, interlineado 1.6
- **Detalle técnico** — Space Mono, 12–14 px

---

## 4. Uso por soporte

- **Web:** fondo Crema (o blanco si hay mucho texto), texto Petróleo, botones primarios Cobalto, Coral solo en el CTA principal, Hielo para paneles y chips.
- **Redes:** alterna piezas de fondo Crema y fondo azul para crear ritmo en el feed. Titulares grandes en Space Grotesk y una forma/bloque de color por pieza como sello.
- **Icono/marca:** el `>_` en su versión clásica como favicon y avatar.

---

## 5. Referencia rápida

```
Petróleo   #14556B   rgb(20, 85, 107)     texto / titulares / logo
Cobalto    #2E5EA8   rgb(46, 94, 168)     botones / acciones
Coral      #E97551   rgb(233, 117, 81)    CTA principal (exclusivo)
Hielo      #C4DDE6   rgb(196, 221, 230)   fondos suaves / chips
Crema      #FAF3E7   rgb(250, 243, 231)   fondo base

Titulares/logo: Space Grotesk 700
Cuerpo:         Inter 400/500
Técnico:        Space Mono
```
