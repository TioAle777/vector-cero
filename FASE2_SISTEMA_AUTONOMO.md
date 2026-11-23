# ALESSANDRO · FASE 2: SISTEMA AUTÓNOMO DE PRODUCCIÓN Y PUBLICACIÓN

Este documento detalla la arquitectura, el funcionamiento y los comandos del **Sistema Autónomo de Producción y Publicación** para el canal de documentales animados **ALESSANDRO**.

---

## 1. FLUJO DE TRABAJO EN 10 ETAPAS

El sistema opera como una fábrica de contenido audiovisual completamente integrada:

```
[1. INVESTIGACIÓN] -> [2. SELECCIÓN DE TEMA] -> [3. GUION DOCUMENTAL]
        |
        v
[4. LOCUCIÓN NEUTRA] -> [5. PLAN VISUAL DETERMINISTA] -> [6. RENDER 60 FPS]
        |
        v
[7. METADATOS Y MINIATURA] -> [8. CONTROL DE CALIDAD] -> [9. PUBLICACIÓN API]
        |
        v
[10. HISTORIAL Y REGISTRO]
```

### Detalle de cada etapa:

1. **Investigación verificada (`investigar.py`)**:
   - Rastrea y extrae hechos comprobados en Wikipedia (español e inglés) basados en los 5 pilares editoriales de ALESSANDRO (Dinero, Psicología, Historia, Sociedad, Filosofía).
   - Auditoría mecánica: ningún número o fecha se inventa; cada dato debe figurar textualmente en la fuente.

2. **Selección y descarte inteligente**:
   - Revisa `historial.txt` para nunca repetir temas ya tratados.
   - Evalúa el ángulo de intriga o paradoja para maximizar la retención.

3. **Guion cinematográfico (`crear_video.py`)**:
   - Estructura en 4 actos: **Planteamiento → Obstáculo → Solución/Mecanismo → Impacto**.
   - Gancho potente en los primeros 2 segundos (máximo 6 a 8 palabras directas al choque).
   - Sin lenguaje enciclopédico, sin autoayuda barata, sin saludos ni llamadas a la acción que rompan el ritmo.

4. **Locución y masterización (`voz.py`)**:
   - **YouTube Shorts:** Narración en **español latino neutro** (`es-MX-JorgeNeural` o configurable vía `TTS_VOZ_SHORT`), dinámica y envolvente.
   - **Documentales largos:** Voz documental profunda (`es-ES-AlvaroNeural` o configurable vía `TTS_VOZ_LARGO`).
   - Normalización broadcast en dos pasadas a **-14 LUFS** (True Peak <= -1.0 dBTP).
   - Sincronización de tiempos por palabra (`WordBoundary`) en una única toma continua.

5. **Plan visual cinematográfico (`motor_cinematic.py` + `observador.py`)**:
   - Mapeo automático de palabras clave hacia movimientos de cámara sobre el escenario ilustrado.
   - Acciones del **Observador Marfil** (humanoide 3D minimalista sin rostro) que complementan lo que se está diciendo.

6. **Renderizado determinista a 60 fps (`plantillas/cinematic.html`)**:
   - Captura cuadro a cuadro mediante Playwright CDP y ensamblado con FFmpeg.
   - Cero pérdida de sincronización entre audio, subtítulos y animación.

7. **Metadatos y Miniaturas (`marca/miniaturas.py`)**:
   - Título verídico y de alto impacto (máx. 70 caracteres).
   - Descripción con fuentes citadas y créditos de marca.
   - Miniatura de alto contraste en 1280x720 (para videos largos) o preview vertical.

8. **Control de calidad automático (`revisar_calidad.py`)**:
   - Audita duración exacta (35–60 s en Shorts), resolución (1080x1920 vertical), niveles LUFS, ausencia de términos en inglés o abreviaturas rotas.
   - Genera un reporte `_calidad.json` al lado de cada video producido.

9. **Publicación y programación (`subir_youtube.py`)**:
   - Conexión oficial mediante la API de YouTube v3 (OAuth2).
   - Programación inteligente según zona horaria oficial.

10. **Registro e historial permanente (`historial.txt`)**:
    - Registra fecha, modo, tema, enlace generado y hechos verificados.

---

## 2. ESPECIFICACIONES DE YOUTUBE SHORTS

| Parámetro | Configuración ALESSANDRO |
| :--- | :--- |
| **Orientación** | Vertical 9:16 |
| **Resolución** | 1080 × 1920 píxeles |
| **Tasa de fotogramas** | 60 fps |
| **Duración objetivo** | **35 a 60 segundos** |
| **Palabras del guion** | 80 a 125 palabras (~2.2 palabras/segundo) |
| **Gancho inicial** | **Primeros 2 segundos** (6–8 palabras) |
| **Voz** | Español latino neutro (`es-MX-JorgeNeural`) |
| **Estilo sonoro** | Documental serio, absorbente, sin estridencias |
| **Audio Loudness** | -14 LUFS integrada (estándar YouTube) |

---

## 3. COMANDOS DE EJECUCIÓN AUTÓNOMA

### Modo Prueba (genera y audita sin publicar)
Ideal para verificar calidad antes de programar:

```powershell
# Short vertical de prueba (tema automático de los 5 pilares)
python crear_video.py --modo short --prueba

# Short con tema específico
python crear_video.py --modo short --tema "La psicología del hábito" --prueba

# Documental largo de prueba (70-80 s, 1080p horizontal)
python crear_video.py --modo largo --tema "Trampa de la pobreza" --prueba
```

### Control de calidad bajo demanda
Audita el último video generado en la carpeta `salida/`:

```powershell
python revisar_calidad.py --ultimo
```

### Producción autónoma programada (`autopiloto.py`)

```powershell
# Consultar si hay tareas pendientes en la franja actual de Madrid
python autopiloto.py --decidir

# Forzar la producción inmediata de un Short (ensayo sin subir)
python autopiloto.py --ejecutar short --sin-subir

# Producción y publicación automática (cuando YouTube esté autorizado)
python autopiloto.py --ejecutar short
```

---

## 4. GITHUB ACTIONS (PRODUCCIÓN DESATENDIDA EN LA NUBE)

El repositorio incluye el flujo `.github/workflows/vector_cero.yml` (Alessandro · producción):
- Se ejecuta cada hora en la franja de publicación.
- Genera el Short diario y los documentales largos (martes y viernes).
- Registra el avance en `historial.txt` y hace commit automático.
