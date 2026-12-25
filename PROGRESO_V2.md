# PROGRESO V2 · ALESSANDRO

Bitácora de relevo de la migración V2. Sin tocar `subir_youtube.py`, sin leer ni imprimir secretos y sin subir videos a YouTube.

## Estado base (Fase 1 · relevo anterior)
- `autopiloto.py`: el Short ya no tiene franja horaria rígida (`"short": (None, None, None)`); la deduplicación depende de `publicado()` contra `historial.txt` (con `ref: main`). El largo conserva límite explícito `(DIAS_LARGO, 0, 17)` para proteger la cita de las 18:00.
- `.github/workflows/vector_cero.yml`: cron `"17 12,14,16,18,20,22 * * *"` y paso *«Señal visible si un disparo programado no produce tareas»* (aviso por cron sin tareas, fallo controlado si lleva ≥ 2 días sin publicar; no afecta a `workflow_dispatch`).

## Bloque 1 · Guiones y largos 10+ min (Relevo A) · COMPLETADO
- **Guiones con cierre real y valor práctico (Shorts y Largos)** en `crear_video.py`:
  - `CAPITULOS` (`:36-59`): 5 capítulos con `clave`, `titulo`, `objetivo` y `min_palabras` para largos; 4 para Shorts. `FASES_GUION` y `VISUALES_OBJETIVO` (`:59-60`) reparten las anclas por capítulos.
  - `CUERPO["largo"]` / `CUERPO["short"]` (`:106-169`) y `P_GUION` / `P_REAJUSTAR` (`:86-103`, `:165-194`): exigen gancho ≤ 12/10 palabras (< 4 s), capítulos completos terminados en punto, consejo o ejemplo accionable y conclusión completa; prohíben frases colgadas o cortadas a mitad.
  - `cierre_incompleto()`, `problemas_estructura()`, `componer(..., especificacion)`, `sincronizar_capitulos()` (`:214-318`): validan puntuación final de todas las frases, cierre ≥ 8 palabras sin conjunción colgante, objetivos y extensión por capítulo, y presencia de valor práctico. `escribir_guion()` reintenta y **no cachea** guiones con problemas; `reajustar()` descarta reescrituras rotas; `sanear()`, `recortar()` y `cambiar_gancho()` mantienen sincronizados los capítulos; `crear()` guarda `capitulos` en los metadatos.
  - `guion_schema` subido a 12 (`:394`) para no reciclar guiones del formato anterior.
- **Largos de mínimo 10 minutos**:
  - `crear_video.CONFIG["largo"]` (`:30-35`): `(600.0, 720.0)` s, tope `780.0` s y `(1320, 1680)` palabras (~2,2 palabras/s), en 5 capítulos con objetivos propios (el quinto, `practico`, convierte el relato en consejo sin inventar datos).
  - `revisar_calidad.MIN_DOCUMENTAL_SECONDS = 600.0` (`:24`) y `check("Duracion", ...)` (`:199-204`) ahora **bloquea** la subida si el largo no llega a 10 min; `cierre_editorial()` (`:45`), `check("Cierre")`, `check("Capitulos")` y `ValorPractico` (`:247-279`) auditan el cierre, los capítulos y el valor accionable.
  - `.github/workflows/vector_cero.yml:40`: `GEMINI_TOPE_VIDEO` de `"4"` a `"8"` para dar margen a los reajustes del guion de 10+ min tras la investigación.
- **Pruebas offline** (`tests/test_pipeline_safety.py`): actualizadas las 3 pruebas de configuración/caché/auditoría corta y añadidas 4 pruebas nuevas de estructura, cierre, capítulos, reajuste descartado y aprobación de largo de 660 s con 5 capítulos. **36/36 OK**.

## Bloque 2 · Animación y voz (Relevo B · Antigravity) · COMPLETADO
- **Compatibilidad multiplataforma y flags de Chromium (`media_tools.py`)**:
  - `chromium_binario()` y `binario()` ahora resuelven rutas locales tanto en Windows como en Linux (`ubuntu-latest`, `~/.cache/ms-playwright`, `PLAYWRIGHT_BROWSERS_PATH` y `/usr/bin`).
  - `chromium_args()` centraliza flags seguros para ambos sistemas: `--disable-gpu-vsync`, `--force-color-profile=srgb`, `--disable-gpu` (opt-in con `ALESSANDRO_CHROMIUM_GPU=1`), ahorro de throttling en segundo plano y `--no-sandbox` / `--disable-setuid-sandbox` / `--disable-dev-shm-usage` solo en Linux.
- **Escala de planificación y renderizado para 600–720 s (`motor_cinematic.py`)**:
  - En `planificar()`, el balanceo de `tipo_visual` usa presupuesto relativo al mínimo de usos + ventana de últimos 3 focos (`recientes[-3:]`), manteniendo diversidad en 250+ focos de documentales de 10–12 min sin colapsar tras las primeras 18 apariciones.
  - En `renderizar()`, `_trozo_25d()` y `_trozo()`: recorte de payload por tramo (`_payload_tramo` con escena predecesora para transiciones), reciclaje de pestaña Chromium cada `MAX_CUADROS_PAGINA = 2400` cuadros (40 s a 60 fps) para mantener la RAM acotada, `JPEG_CALIDAD = 85`, `-preset veryfast` (`ALESSANDRO_X264_PRESET`), `-threads` repartido por worker y paralelismo acotado a `min(3, (cpu_count // 2))` (evita contención de rasterización por software; en el demo 1080p bajó de ~217 ms/cuadro a 94 ms/cuadro efectivos).
- **Variedad visual 2D/editorial, planos de apoyo y subtítulos activos (`storyboard_alessandro.py`, `plantillas/cinematic_alessandro.html`)**:
  - `segmentar_narracion()` ajusta el ritmo a escenas cortas (1.8–5.2 s, mínimo >= 1.25 s) y `construir_subtitulos()` evita huecos entre palabras consecutivas.
  - Nuevo catálogo `PLANOS_APOYO` (`cenital_nota`, `diagrama_flujo`, `diagrama_curva`, `ficha_editorial`) con `apoyo_datos` extraídos de la narración, dibujados por `drawSupportingShot()` en `cinematic_alessandro.html` junto a micro-movimiento sutil en personaje (inclinación de cabeza, deriva de mirada y brazos) y fondos.
  - Subtítulos centrados en banda inferior segura (vertical y horizontal) con resaltado sincronizado de la palabra activa (`.word.speaking` / `.word.active-box`), nodos DOM cacheados y scrim/viñeta pre-renderizados en `init()`.
- **Adaptador de voz intercambiable y respiración para 10+ min (`voz.py`)**:
  - Arquitectura limpia `AdaptadorTTS` con registro `PROVEEDORES_TTS` (`edge` vía `AdaptadorEdgeTTS` y `comando` local vía `AdaptadorComandoTTS` + `registrar_proveedor()` / `obtener_adaptador()`).
  - Perfiles configurables `PERFILES_VOZ` (`documental`, `narrativo`, `short`, `pausado`): el perfil `documental` usa cadencia natural (`rate="-1%"`, `pitch="-1Hz"`) en lugar del ajuste acelerado/agudo anterior (`+4% / +3Hz`).
  - `segmentar_locucion()` y `_unir_segmentos_ffmpeg()` dividen locuciones extensas (10+ min) por párrafos/capítulos u oraciones con pausas de respiración (`pausa_parrafo=0.45s`, `pausa_capitulo=0.72s`) ensambladas en PCM 24 kHz para desplazar `WordBoundary` sin deriva.
  - CLI local documentada en `voz.py` (`--listar-perfiles`, `--listar-voces`, `--probar`).

## Bloque 3 · Miniaturas y control de calidad (Relevo C · Codex)
**Estado: COMPLETADO**
- `plantillas/miniatura_cinematic.html` ahora toma el escenario real recibido por `motor_cinematic.miniatura`, lo asocia con su pilar temático, actualiza distintivo y bajada, destaca de forma segura el texto indicado y ajusta el tamaño del titular. `motor_cinematic.miniatura` usa esta plantilla dedicada.
- Miniaturas y marca usan `display=swap` para Google Fonts y pilas de respaldo explícitas (`Liberation Sans`, `DejaVu Sans` y variantes condensadas) para Linux. El fallback mantiene legibilidad cuando el runner no tiene Oswald/Inter disponibles.
- `revisar_calidad.ABREVIATURAS` expresa el ordinal español con escape Unicode limpio y mantiene sus otras detecciones.
- `calidad_visual._muestrear_frames_stats` usa `signalstats,metadata=print` y analiza tanto las claves `lavfi.signalstats.YAVG/YMAX` emitidas por FFmpeg 9.x como el formato corto antiguo. Se agregó prueba unitaria de la salida FFmpeg 9.x.
- Sin cambios en las condiciones de auditoría: los largos menores de 600 s siguen bloqueados y la comprobación de cierre completo sigue activa.

## Cierre de relevo (Bloque 2)
- **Archivos modificados**: `PROGRESO_V2.md`, `media_tools.py`, `motor_cinematic.py`, `plantillas/cinematic_alessandro.html`, `storyboard_alessandro.py`, `tests/test_visual_evolution.py`, `voz.py`. `subir_youtube.py` e `historial.txt` intactos.
- **Comandos exactos de prueba (local, sin publicar)**:
  ```bash
  python -m py_compile media_tools.py voz.py storyboard_alessandro.py motor_cinematic.py tests/test_visual_evolution.py
  python -B -m unittest discover -s tests -v
  python voz.py --listar-perfiles
  python motor_cinematic.py --demo
  ```
  `--demo` genera voz real vía Edge-TTS + `demo_largo.mp4` (1920x1080), `demo_short.mp4` (1080x1920) y `miniatura.jpg` en `salida/demo/` sin subir a YouTube ni escribir `historial.txt`. Para probar voces alternativas en local: `TTS_PERFIL=narrativo TTS_VOZ=<voz_de_listar_voces> python voz.py --probar "Texto de prueba."`.
- **Verificaciones ejecutadas**:
  - `py_compile` OK en los 5 archivos `.py` modificados.
  - `python -B -m unittest discover -s tests -v`: **39/39 tests OK** (incluye 3 nuevas pruebas del Bloque 2 en `tests/test_visual_evolution.py`).
  - `python motor_cinematic.py --demo`: OK (`Voz: 25.83s, -14.2 LUFS`, `[largo 2.5D] 1550 cuadros en 3 procesos -> 146s (94 ms/cuadro efectivos)`, `[short 2.5D] 1550 cuadros en 3 procesos -> 132s (85 ms/cuadro efectivos)`, `miniatura.jpg`).
- **`git status --short`**:
  ```
   M PROGRESO_V2.md
   M media_tools.py
   M motor_cinematic.py
   M plantillas/cinematic_alessandro.html
   M storyboard_alessandro.py
   M tests/test_visual_evolution.py
   M voz.py
  ```

## Cierre final de migración V2 · Bloque 3
- **Archivos del Bloque 3**: `PROGRESO_V2.md`, `calidad_visual.py`, `marca.py`, `motor_cinematic.py`, `plantillas/miniatura_cinematic.html`, `revisar_calidad.py`, `tests/test_visual_evolution.py`. `subir_youtube.py` no fue editado ni abierto; no se leyeron secretos ni se activaron subidas.
- **Prueba en seco**: el CLI de `crear_video.py` no define una opción `--sin-subir`; la opción implementada y documentada para generar sin publicar ni escribir `historial.txt` es `--prueba` (incompatible con `--subir`). Comandos exactos:
  ```bash
  python crear_video.py --modo short --tema "Marco Aurelio" --prueba
  python crear_video.py --modo largo --tema "Trampa de la pobreza" --prueba
  ```
- **Verificaciones ejecutadas**:
  ```bash
  python -B -m unittest discover -s tests -v
  python -B -m py_compile calidad_visual.py marca.py motor_cinematic.py revisar_calidad.py tests/test_visual_evolution.py
  ```
  Resultado: **42/42 pruebas OK** y `py_compile` OK en los cinco `.py` modificados.
- **Riesgos pendientes**: no se ejecutó un render de miniatura en `ubuntu-latest`; la disponibilidad de Google Fonts depende de red y el runner usa los respaldos del sistema si no puede cargarlas. No se validó una captura visual de producción.
- **`git status --short` al cierre**:
  ```text
   M PROGRESO_V2.md
   M calidad_visual.py
   M marca.py
   M motor_cinematic.py
   M plantillas/miniatura_cinematic.html
   M revisar_calidad.py
   M tests/test_visual_evolution.py
  ```
