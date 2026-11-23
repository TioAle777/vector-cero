# PLAN EDITORIAL Y ESTRATEGIA DE CONTENIDO: ALESSANDRO

Este documento define la planificación editorial de ALESSANDRO, la distribución balanceada entre los cinco pilares y el desglose de los primeros diez documentales insignia del canal.

---

## 1. CALENDARIO Y CADENCIA DE PUBLICACIÓN

Para mantener un estándar de calidad artesanal y permitir revisión y aprobación humana:
- **Videos Largos (70–90 s / Documentales Nucleares):** 2 por semana (Martes y Viernes a las 19:00 hora de Madrid).
- **Shorts Verticales (50–65 s / Píldoras de Impacto):** 3 a 5 por semana (18:00 hora de Madrid).
- **Rotación de Pilares:** Cada semana rota obligatoriamente entre diferentes pilares para evitar la fatiga temática y atraer audiencias diversas con intereses complementarios.

```
Semana 1: Pilar 1 (Dinero)        → Pilar 2 (Psicología)
Semana 2: Pilar 3 (Historia)      → Pilar 4 (Sociedad & Poder)
Semana 3: Pilar 5 (Filosofía)     → Pilar 1 (Dinero)
Semana 4: Pilar 2 (Psicología)    → Pilar 3 (Historia)
```

---

## 2. DESGLOSE DE LOS 10 DOCUMENTALES INSIGNIA

A continuación se detalla la ficha técnica y narrativa de los 10 temas maestros de lanzamiento, listos para ser generados mediante el comando `python crear_video.py --modo largo --tema "<Wikipedia>"`:

---

### TEMA 1: CÓMO CONSTRUIR TU RIQUEZA DESDE CERO
- **Pilar:** Pilar 1 · Dinero, Riqueza y Economía.
- **Concepto / Artículo Wikipedia:** `Acumulación de capital` / `Capital (economía)`.
- **Gancho (Hook < 12 palabras):** "El 90 % de quienes buscan riqueza cometen el mismo error de cálculo."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* La paradoja entre trabajar por ingresos lineales frente a acumular activos acumulativos.
  - *Obstáculo:* La inflación del estilo de vida y la trampa del salario fijo que consume todo el excedente.
  - *Mecanismo:* La regla del interés compuesto y la adquisición de activos antes de pasivos.
  - *Impacto:* Cómo el capital acumulado trabaja de manera autónoma sin depender de horas físicas.
- **Lienzo Visual Recomendado:** `rascacielos` (oficinas corporativas, finanzas, crecimiento vertical).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Acumulación de capital" --prueba
  ```

---

### TEMA 2: POR QUÉ ALGUNAS PERSONAS NUNCA SALEN DE LA POBREZA
- **Pilar:** Pilar 1 · Dinero, Riqueza y Economía.
- **Concepto / Artículo Wikipedia:** `Trampa de la pobreza` (Poverty trap).
- **Gancho (Hook < 12 palabras):** "Salir de la pobreza no depende solo de esforzarse más cada día."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* Familias enteras que trabajan jornadas extenuantes pero ven sus recursos estancarse año tras año.
  - *Obstáculo:* La trampa matemática donde cada imprevisto de salud o deuda consume el 100 % del ahorro disponible.
  - *Mecanismo:* Cómo los sistemas de crédito predatorios y la falta de capital semilla perpetúan el ciclo.
  - *Impacto:* Las políticas e inversiones en infraestructura y educación que han roto históricamente esta trampa.
- **Lienzo Visual Recomendado:** `esclusa` (ascenso de nivel bloqueado / superación de barreras).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Trampa de la pobreza" --prueba
  ```

---

### TEMA 3: LA PSICOLOGÍA DE LAS PERSONAS DISCIPLINADAS
- **Pilar:** Pilar 2 · Psicología y Conducta Humana.
- **Concepto / Artículo Wikipedia:** `Fuerza de voluntad` / `Autocontrol` / `Hábito (psicología)`.
- **Gancho (Hook < 12 palabras):** "La gente más disciplinada del mundo casi nunca usa la fuerza de voluntad."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* Creemos que la disciplina es una batalla heroica diaria contra la tentación.
  - *Obstáculo:* La fuerza de voluntad es un recurso cognitivo finito que se agota con cada decisión.
  - *Mecanismo:* El diseño del entorno: las personas extraordinarias eliminan la fricción para lo bueno y la aumentan para lo malo.
  - *Impacto:* Cómo pequeños automatismos sostenidos durante 365 días multiplican el rendimiento personal.
- **Lienzo Visual Recomendado:** `tunel` (enfoque sostenido, apertura de camino a través de la montaña).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Autocontrol" --prueba
  ```

---

### TEMA 4: CÓMO FUNCIONA REALMENTE EL DINERO
- **Pilar:** Pilar 1 · Dinero, Riqueza y Economía.
- **Concepto / Artículo Wikipedia:** `Dinero fiduciario` / `Historia del dinero`.
- **Gancho (Hook < 12 palabras):** "El dinero en tu cuenta bancaria no existe donde tú crees."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* Aceptamos trozos de papel y números en pantallas a cambio de nuestro tiempo vital.
  - *Obstáculo:* La ruptura del patrón oro en 1971 y la expansión ilimitada de la deuda global.
  - *Mecanismo:* El dinero moderno es un contrato social basado exclusivamente en la confianza mutua y la recaudación fiscal.
  - *Impacto:* Por qué quienes entienden la devaluación monetaria acumulan activos duros mientras los ahorradores pierden.
- **Lienzo Visual Recomendado:** `puerto` (intercambio masivo de mercancías, valor y comercio).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Dinero fiduciario" --prueba
  ```

---

### TEMA 5: EL EXPERIMENTO QUE DEMOSTRÓ LA OBEDIENCIA HUMANA
- **Pilar:** Pilar 2 · Psicología y Conducta Humana.
- **Concepto / Artículo Wikipedia:** `Experimento de Milgram`.
- **Gancho (Hook < 12 palabras):** "Un psicólogo demostró que dos de cada tres personas acatarían órdenes letales."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* En 1961, Stanley Milgram diseñó un experimento para entender cómo ciudadanos comunes cometieron atrocidades.
  - *Obstáculo:* La tensión extrema entre la conciencia moral individual y la voz autoritaria de un científico con bata blanca.
  - *Mecanismo:* El estado agéntico: cuando transferimos la responsabilidad de nuestros actos a una figura de autoridad.
  - *Impacto:* Una revelación sobre la fragilidad del juicio crítico frente a jerarquías organizacionales.
- **Lienzo Visual Recomendado:** `red` (circuitos de control, botones, impulsos y cables).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Experimento de Milgram" --prueba
  ```

---

### TEMA 6: POR QUÉ TRABAJAR MÁS NO SIGNIFICA GANAR MÁS
- **Pilar:** Pilar 1 · Dinero, Riqueza y Economía.
- **Concepto / Artículo Wikipedia:** `Ley de rendimientos decrecientes` / `Productividad marginal`.
- **Gancho (Hook < 12 palabras):** "Doblar tus horas de trabajo rara vez dobla tus ingresos reales."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* La falacia del esfuerzo lineal: creer que el mercado recompensa el cansancio en vez del valor aportado.
  - *Obstáculo:* La ley de rendimientos decrecientes y los límites biológicos del tiempo humano.
  - *Mecanismo:* El concepto de apalancamiento: código, capital, equipos y medios que escalan sin costes marginales.
  - *Impacto:* La transición mental de cobrar por hora a cobrar por sistemas de impacto.
- **Lienzo Visual Recomendado:** `gravedad` (fuerzas de escala, balanzas y puntos de apoyo).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Ley de rendimientos decrecientes" --prueba
  ```

---

### TEMA 7: CÓMO LOS IMPERIOS MÁS PODEROSOS TERMINARON DESTRUYÉNDOSE
- **Pilar:** Pilar 3 · Historia y Grandes Acontecimientos.
- **Concepto / Artículo Wikipedia:** `Caída del Imperio romano de Occidente` / `Colapso social`.
- **Gancho (Hook < 12 palabras):** "Ningún gran imperio cayó por invasiones externas antes de pudrirse por dentro."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* El poder militar absoluto de Roma parecía garantizar siglos de dominio perpetuo.
  - *Obstáculo:* La devaluación monetaria del denario, la corrupción burocrática y la fractura social interna.
  - *Mecanismo:* Cuando el coste de mantener el imperio superó los beneficios de su expansión, la estructura se quebró.
  - *Impacto:* El patrón histórico universal que comparten las superpotencias antes de su declive.
- **Lienzo Visual Recomendado:** `acueducto` (arquitectura imperial de piedra, canales y desgaste temporal).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Caída del Imperio romano de Occidente" --prueba
  ```

---

### TEMA 8: LAS ENSEÑANZAS DE MARCO AURELIO
- **Pilar:** Pilar 5 · Filosofía y Desarrollo Personal.
- **Concepto / Artículo Wikipedia:** `Marco Aurelio` / `Meditaciones`.
- **Gancho (Hook < 12 palabras):** "El hombre más poderoso del mundo dormía con un cuaderno de autocrítica."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* Gobernando Roma entre plagas, guerras y traiciones, Marco Aurelio no buscó consuelo, sino disciplina interior.
  - *Obstáculo:* El asedio constante del ego, la adulación cortesana y el resentimiento ante la ingratitud humana.
  - *Mecanismo:* La dicotomía del control estoica: distinguir con frialdad matemática lo que depende de nosotros y lo que no.
  - *Impacto:* Un manual atemporal de serenidad para mantener el equilibrio moral en mitad del caos moderno.
- **Lienzo Visual Recomendado:** `acueducto` (solidez clásica, templos y horizonte sereno).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Marco Aurelio" --prueba
  ```

---

### TEMA 9: CÓMO LAS REDES SOCIALES ESTÁN CAMBIANDO TU CEREBRO
- **Pilar:** Pilar 4 · Sociedad, Poder y Mundo Moderno.
- **Concepto / Artículo Wikipedia:** `Economía de la atención` / `Dopamina`.
- **Gancho (Hook < 12 palabras):** "Las mentes más brillantes de Silicon Valley compiten por secuestrar tu tiempo."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* Abrir una aplicación parece un acto inocente de ocio individual.
  - *Obstáculo:* El diseño de refuerzo intermitente, idéntico al de las máquinas tragaperras, reconfigura los circuitos de recompensa.
  - *Mecanismo:* Cuando el producto es gratuito, tu atención es la mercancía monetizada por subastas publicitarias en milisegundos.
  - *Impacto:* La fragmentación del foco profundo y la pérdida de la capacidad de pensamiento reflexivo prolongado.
- **Lienzo Visual Recomendado:** `red` (algoritmos, conexiones neuronales artificiales, flujo de datos).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Economía de la atención" --prueba
  ```

---

### TEMA 10: QUÉ DIFERENCIA A UNA PERSONA PROMEDIO DE UNA EXTRAORDINARIA
- **Pilar:** Pilar 2 · Psicología y Conducta Humana.
- **Concepto / Artículo Wikipedia:** `Práctica deliberada` (Deliberate practice).
- **Gancho (Hook < 12 palabras):** "Repetir diez mil horas lo mismo no te hace un maestro en nada."
- **Arco Narrativo en 4 Fases:**
  - *Planteamiento:* El mito popular del talento innato como justificación del rendimiento excepcional.
  - *Obstáculo:* La zona de confort: la mayoría de profesionales se estanca en cuanto automatiza una habilidad.
  - *Mecanismo:* La práctica deliberada: fragmentar el rendimiento, identificar debilidades críticas y buscar retroalimentación inmediata.
  - *Impacto:* Cómo la obsesión por corregir el error milimétrico separa a los excepcionales de los competentes.
- **Lienzo Visual Recomendado:** `presa` (acumulación masiva de energía enfocada en un punto de salida).
- **Comando de producción:**
  ```powershell
  python crear_video.py --modo largo --tema "Práctica deliberada" --prueba
  ```

---

## 3. LISTA DE CONTROL PREVIA AL ESTRENO (QUALITY CHECKLIST)

Antes de publicar cualquier documental de Alessandro, verificar obligatoriamente:
- [ ] **Fuentes:** Cada número o fecha del guion tiene su correspondiente línea en Wikipedia (verificable mecánicamente).
- [ ] **Gancho:** La primera frase dura menos de 4 segundos y genera intriga inmediata.
- [ ] **Audio:** Locución limpia sin saltos, velocidad balanceada y normalizada a -14 LUFS.
- [ ] **Visual:** Planos deterministas a 60 fps, cámara sincronizada con palabras clave, presencia justificada del Observador Marfil.
- [ ] **Miniatura:** Alto contraste, 2-4 palabras monumentales, acento dorado, legibilidad perfecta en pantalla de 5 pulgadas.
- [ ] **Metadatos:** Título sobrio (máximo 70 caracteres), descripción completa con fuentes acreditadas y etiquetas del pilar.
