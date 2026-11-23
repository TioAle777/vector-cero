# INSTRUCCIONES DE DESARROLLO Y PRODUCCIÓN: ALESSANDRO

Bienvenido al repositorio oficial del motor de documentales de **ALESSANDRO**.

## 1. MISIÓN Y CONCEPTO EDITORIAL
ALESSANDRO es un canal de documentales animados cinematográficos enfocado en explicar:
1. **Dinero, Riqueza y Economía:** Creación de riqueza, psicología del dinero, mercados, sistemas financieros.
2. **Psicología y Comportamiento Humano:** Hábitos, disciplina, sesgos cognitivos, toma de decisiones, experimentos.
3. **Historia y Grandes Acontecimientos:** Auge y caída de imperios, biografías extraordinarias, lecciones estratégicas.
4. **Sociedad, Poder y Mundo Moderno:** Geopolítica, grandes corporaciones, tecnología y control social.
5. **Filosofía y Desarrollo Personal:** Estoicismo práctico, propósito, autoconocimiento y pensamiento crítico.

> **Regla de oro editorial:** Prohibido el contenido de autoayuda genérica, resúmenes sin fuentes o megaestructuras/geografía como temática predeterminada. Todo tema debe pertenecer a uno de los cinco pilares.

---

## 2. ARQUITECTURA TÉCNICA DEL MOTOR

```
ALESSANDRO ENGINE
│
├── investigar.py         # Propuestas por pilares -> Wikipedia (es+en) -> Extracción de hechos -> Auditoría estricta
├── crear_video.py        # Guion cinematográfico en 4 fases -> Voz única Álvaro (-14 LUFS) -> Plan visual -> Render 60fps
├── motor_cinematic.py    # Motor 2.5D Playwright + CDP + FFmpeg a 60 fps determinista
├── plantillas/
│   ├── cinematic.html    # Lienzo SVG/Canvas interactivo y escenarios visuales
│   └── miniatura_cinematic.html # Plantilla de miniaturas 1280x720 para los 5 pilares
├── observador.py         # Generador de poses SVG y PNG del Observador Marfil
├── marca.py              # Generación de perfil 800x800, banner 2560x1440 y marca de agua
├── marca/miniaturas.py   # Sistema de generación de miniaturas para YouTube
├── voz.py                # Edge-TTS (es-ES-AlvaroNeural), limpieza de texto y normalización LUFS
├── gemini.py             # Cliente Gemini con cascada de modelos y recuperación ante fallos
├── subir_youtube.py      # Subida a YouTube Data API v3 con lista "ALESSANDRO · Documentales"
└── autopiloto.py         # Orquestador horario con hora de Madrid
```

---

## 3. FLUJO DE TRABAJO: UN VIDEO A LA VEZ

El sistema está diseñado para trabajar con **revisión y aprobación manual**:

1. **Elegir o proponer tema:**
   ```bash
   python investigar.py --modo largo --tema "Trampa de la pobreza"
   ```
2. **Generar prueba local (sin publicar ni alterar historial):**
   ```bash
   python crear_video.py --modo largo --tema "Trampa de la pobreza" --prueba
   ```
3. **Revisar el resultado:**
   - Video generado: `salida/prueba/*_largo_*.mp4`
   - Audio aislado: `salida/prueba/*_voz.m4a`
   - Metadatos y fuentes: `salida/prueba/*_largo_*.json`
   - Miniatura: `salida/prueba/*_miniatura.jpg`
4. **Aprobar y registrar/publicar:**
   - Para generar y registrar en `historial.txt`:
     ```bash
     python crear_video.py --modo largo --tema "Trampa de la pobreza"
     ```
   - Para subir directamente a YouTube:
     ```bash
     python crear_video.py --modo largo --tema "Trampa de la pobreza" --subir
     ```

---

## 4. ESTÁNDARES DE CALIDAD Y REGLAS DE CÓDIGO

- **Verificación rigurosa:** Ningún hecho numérico puede llegar al guion si no aparece literalmente en la fuente enciclopédica citada.
- **Gancho inmediato:** La primera frase debe plantear un choque intelectual o dilema en menos de 12 palabras (máximo 4 segundos).
- **Prohibido inglés o abreviaturas en la narración:** Todo debe traducirse a español fluido para que la voz fluya sin tropiezos.
- **Protección de credenciales:** Nunca subir archivos `.env`, `client_secret*.json`, `token*.json` ni claves API al repositorio.
- **Motor intacto:** No reemplazar Chromium, FFmpeg ni la lógica determinista de captura por CDP.
