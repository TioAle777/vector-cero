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

## Bloque 2 · Animación y voz (Relevo B · Antigravity)
**Estado: PENDIENTE**
- Sin tocar en este relevo. Queda para Antigravity: revisar que `motor_cinematic.planificar` (4 actos, `ACTOS`) y `motor_cinematic.renderizar` escalen con solvencia a largos de 600-720 s (más fotogramas y planos que el formato anterior de 7-9 min) dentro del `timeout-minutes: 120` del workflow, y validar voz/ritmo de `voz.py` en esa duración.

## Bloque 3 · Miniaturas y control de calidad (Relevo C)
**Estado: PENDIENTE**
- Sin tocar en este relevo salvo el umbral de duración/capítulos/cierre en `revisar_calidad.py` exigido por el Bloque 1. Queda pendiente: miniatura consciente del escenario (`plantillas/miniatura_cinematic.html` frente a `motor_cinematic.miniatura`), tipografía en Linux (`ubuntu-latest`) y mojibake en `revisar_calidad.py:30`.

## Cierre de relevo (Bloque 1)
- **Archivos modificados**: `PROGRESO_V2.md` (nuevo), `crear_video.py`, `revisar_calidad.py`, `tests/test_pipeline_safety.py`, `.github/workflows/vector_cero.yml` (Fase 1 + `GEMINI_TOPE_VIDEO`). `subir_youtube.py` intacto.
- **Comandos exactos de prueba (local, sin publicar)**:
  ```bash
  python -B -m unittest discover -s tests -v
  python -B autopiloto.py --decidir
  python crear_video.py --modo short --prueba
  python crear_video.py --modo largo --prueba
  ```
  `--prueba` no sube ni escribe `historial.txt`; requiere `GEMINI_API_KEY` local. Sin Gemini: `python motor_cinematic.py --demo`.
- **Verificaciones ejecutadas**: 36 tests offline OK; `py_compile` OK en `crear_video.py`, `revisar_calidad.py`, `tests/test_pipeline_safety.py`, `autopiloto.py`; formateo de `P_GUION`, `CUERPO["largo"]` y `CUERPO["short"]` verificado sin errores.
- **`git status --short`**:
  ```
   M .github/workflows/vector_cero.yml
   M crear_video.py
   M revisar_calidad.py
   M tests/test_pipeline_safety.py
  ?? PROGRESO_V2.md
  ```
