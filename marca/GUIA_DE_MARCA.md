# GUÍA DE IDENTIDAD VISUAL: ALESSANDRO CINEMATIC

---

## 1. PRINCIPIOS DE DISEÑO

La identidad visual de **ALESSANDRO** se define por cinco mandamientos:

1. **Claridad sobre adorno:** Cada trazo, línea y sombra debe comunicar un concepto. Si no aporta a la comprensión o a la atmósfera, se elimina.
2. **Claroscuro cinematográfico:** Fondos profundos en escala de carboncillo (`#090909`), figuras esculpidas en marfil (`#FBF9F3`) e iluminación direccional de borde cálido (`#F5C400`).
3. **Perspectiva y profundidad:** Uso de líneas de fuga arquitectónicas, cortes en rayos X (cutaways) y capas ambientales de niebla o grano analógico sutil.
4. **Universalidad del personaje:** El Observador Marfil carece de rasgos faciales para que cualquier espectador proyecte en él la experiencia humana universal frente a sistemas titánicos.
5. **Legibilidad inmediata:** Las miniaturas y banners deben ser comprensibles en menos de 0.5 segundos en la pantalla reducida de un teléfono móvil.

---

## 2. ESPECIFICACIONES TÉCNICAS DE LOS RECURSOS

### A. Foto de Perfil (`perfil_800.png`)
- **Dimensiones:** 800 x 800 px (proporción 1:1).
- **Área visible:** Círculo central de 700 px de diámetro.
- **Elemento central:** Isotipo monograma "A" de Alessandro.
- **Fondo:** Degradado radial de carbón profundo con luz cálida difusa en el punto focal.
- **Prueba de escala:** Debe ser perfectamente nítido y reconocible a 36 x 36 px (tamaño de comentario en YouTube móvil).

### B. Banner de Canal (`banner_2560x1440.png`)
- **Dimensiones totales (Pantalla TV):** 2560 x 1440 px.
- **Área segura para móviles y escritorio:** 1235 x 338 px centrado horizontal y verticalmente.
  - Coordenadas de la zona segura: `X = 662.5 px`, `Y = 551 px`, `Ancho = 1235 px`, `Alto = 338 px`.
- **Contenido dentro de la zona segura:**
  - Isotipo Alessandro a la izquierda.
  - Logotipo tipográfico `ALESSANDRO` en titulares mayúsculos con espaciado equilibrado.
  - Eslogan editorial y mención a los pilares: `DINERO · PSICOLOGÍA · HISTORIA · SOCIEDAD · FILOSOFÍA`.
  - Silueta del Observador Marfil en pose reflexiva a la derecha.
- **Área externa a la zona segura (TV / Desktop ancho):**
  - Atmósfera arquitectónica con retícula de perspectiva, gradiente cinematográfico y suave haz de luz dorada. Cero textos fuera de la zona segura.

### C. Marca de Agua para Videos (`marca_agua_150.png`)
- **Dimensiones:** 150 x 150 px.
- **Fondo:** 100% transparente (canal Alpha).
- **Elemento:** Isotipo limpio en marfil con contorno sutil de contraste para destacar sobre fondos claros y oscuros.
- **Ubicación:** Esquina inferior derecha del reproductor de YouTube.

---

## 3. SISTEMA DE MINIATURAS ("CTR CINEMATOGRÁFICO")

### Reglas de Miniatura
1. **Regla de los 3 elementos:**
   - Elemento 1: Fondo atmosférico con profundidad (oficina, bóveda, laberinto, monumento, tablero).
   - Elemento 2: Sujeto o concepto central en alto contraste (silueta del Observador, objeto 3D o metáfora visual).
   - Elemento 3: Titular de impacto (2 a 4 palabras como máximo) con una palabra resaltada en amarillo `#F5C400`.
2. **Sin saturación ni ruido:** No poner flechas rojas exageradas, caras con expresiones forzadas ni textos largos.
3. **Diferenciación por pilar:**
   - *Pilar 1 (Dinero):* Bóvedas, balanzas, lingotes volumétricos, gráficos de caída o crecimiento en claroscuro.
   - *Pilar 2 (Psicología):* Laberintos de la mente, marionetas de sombra, siluetas partidas, ajedrez.
   - *Pilar 3 (Historia):* Estatuas clásicas agrietadas, coronas o espadas en penumbra, mapas estratégicos.
   - *Pilar 4 (Sociedad y Poder):* Torres corporativas con ventanas iluminadas, marionetistas invisibles, cables y chips.
   - *Pilar 5 (Filosofía):* Relojes de arena, bustos estoicos de piedra marfil, horizontes infinitos frente a un precipicio.

---

## 4. CÓDIGOS DE COLOR Y ASSETS

```css
:root {
  --alessandro-carbon: #090909;
  --alessandro-charcoal-light: #161514;
  --alessandro-marfil: #FBF9F3;
  --alessandro-marfil-sombra: #CFC9BC;
  --alessandro-oro: #F5C400;
  --alessandro-oro-brillo: #FFD54F;
  --alessandro-pizarra: #3A3833;
}
```
