# Vector Cero

Mini-documentales animados 2.5D (es-ES) sobre megaestructuras, ingeniería oculta, geografía y economía. 100 % autónomo.

| Pieza | Qué hace |
|---|---|
| `investigar.py` | Gemini elige tema → Wikipedia (es+en) como fuente → hechos con cita literal → auditoría estricta de fechas/cifras → comprobación mecánica de cada número → `historial.txt` |
| `crear_video.py` | Relato continuo en 4 fases (planteamiento → obstáculo → solución → impacto) → UNA toma de voz Edge-TTS a velocidad fija (Álvaro +4 %, +3 Hz, −14 LUFS, 0,6 s limpios tras la última palabra) → plan visual → render → metadatos → subida |
| `motor_cinematic.py` + `plantillas/cinematic.html` | Corta los planos (1,8–3 s) donde la voz pronuncia cada palabra clave (WordBoundary de la pista única); historia visual continua en 4 actos sobre UN lienzo ilustrado por video (12 escenarios: esclusa, túnel, cable submarino, presa, puente colgante, puerto, red eléctrica, acueducto, geotérmica, rascacielos, tren de alta velocidad, gravedad): obra intacta → corte en rayos X con la obra paso a paso → mecanismo de cerca → obra completa operando; cada palabra clave mueve la cámara a una zona nueva con su rótulo; Observador Marfil articulado en SVG (9 acciones); subtítulo arriba palabra a palabra; 60 fps en paralelo |
| `observador.py` | Poses PNG del Observador Marfil para la identidad del canal (`marca.py`: logo y banner) |
| `subir_youtube.py` | Español, categoría 27, lista «Vector Cero · Archivo», programado a hora de Madrid |
| `autopiloto.py` + `.github/workflows/vector_cero.yml` | Short diario (estreno 18:00) y largo martes/viernes (19:00), con reintentos horarios |

## Uso local

```bash
pip install -r requirements.txt && python -m playwright install chromium
python observador.py                     # poses + observador/preview.png
python motor_cinematic.py --demo         # prueba visual (salida/demo/)
python crear_video.py --modo short --prueba   # video completo: no sube ni escribe historial.txt
python subir_youtube.py --autorizar      # una vez, con la cuenta del canal -> token.json
```

`.env`: `GEMINI_API_KEY` (obligatoria), `TTS_VOZ`, `TTS_RATE`, `LUFS_OBJETIVO`, `ZONA_HORARIA`.

## GitHub Actions (secretos)

`GEMINI_API_KEY`, `CLIENT_SECRETS_JSON` (contenido de `client_secret.json`), `TOKEN_JSON` (contenido de `token.json`).
