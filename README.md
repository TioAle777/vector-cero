# ALESSANDRO

Documentales animados cinematográficos (es-LATAM neutro) sobre el mundo, la mente humana, el dinero, la historia, la sociedad y las ideas que transforman la realidad.

---

## Los Cinco Pilares Editoriales

| Pilar | Temática Central | Ejemplos de Documentales |
|---|---|---|
| **1. Dinero, Riqueza y Economía** | Creación de riqueza, psicología del dinero, sistemas financieros, mercados y movilidad social. | *Cómo construir riqueza desde cero*, *La psicología del dinero*, *Burbujas financieras*. |
| **2. Psicología y Conducta Humana** | Hábitos, disciplina, sesgos cognitivos, toma de decisiones y experimentos científicos. | *La psicología de la disciplina*, *El experimento de Milgram*, *Dopamina y cerebro*. |
| **3. Historia y Grandes Hechos** | Civilizaciones, imperios, batallas decisivas y biografías extraordinarias. | *Por qué colapsó Roma*, *Las lecciones de Alejandro Magno*, *Momentos bisagra*. |
| **4. Sociedad, Poder y Modernidad** | Geopolítica, grandes corporaciones, tecnología, influencia política y sistemas de control. | *Quién controla los semiconductores*, *Monopolios modernos*, *El mapa del poder*. |
| **5. Filosofía y Desarrollo Personal** | Estoicismo práctico, sentido de vida, autoconocimiento, criterio y ética. | *Las enseñanzas de Marco Aurelio*, *Séneca y el tiempo*, *Cómo pensar por ti mismo*. |

---

## Arquitectura del Proyecto

| Archivo / Carpeta | Función en el Sistema |
|---|---|
| `investigar.py` | Gemini propone temas según los 5 pilares → Extracción de hechos de Wikipedia (es+en) → Auditoría implacable de fechas y cifras → Registro en `historial.txt` |
| `crear_video.py` | Orquestador de producción: relato en 4 actos (planteamiento → obstáculo → mecanismo → impacto) → Toma única Edge-TTS Álvaro (-14 LUFS) → Plan de cámara y rótulos → Render 60 fps |
| `motor_cinematic.py` + `plantillas/cinematic.html` | Motor visual 2.5D ALESSANDRO CINEMATIC: Chromium vía CDP a 60 fps hacia FFmpeg. Personaje Observador Marfil en SVG articulado con volumen e iluminación rim light |
| `observador.py` | Poses SVG y PNG del Observador Marfil (stand, walk, work, think, point, carry, celebrate, worried) |
| `marca.py` | Generador de identidad de marca: foto de perfil (800x800), banner oficial para YouTube (2560x1440 con zona segura de 1235x338) y marca de agua (150x150) |
| `marca/miniaturas.py` + `plantillas/miniatura_cinematic.html` | Generador de miniaturas cinematográficas de alto impacto (1280x720) personalizadas para cada uno de los 5 pilares |
| `marca/` | Recursos de identidad, guía de marca (`GUIA_DE_MARCA.md`), identidad oficial (`IDENTIDAD_ALESSANDRO.md`) y textos del canal (`DESCRIPCION_CANAL.md`) |
| `voz.py` | Locución documental en español con Edge-TTS (`es-ES-AlvaroNeural`), velocidad calibrada, timing por palabra y normalización acústica |
| `gemini.py` | Cliente de Inteligencia Artificial con cascada de modelos (`gemini-3.5-flash-lite`, `gemini-3.8-flash`, respaldos) y recuperación ante fallos |
| `subir_youtube.py` | Subida y programación en YouTube Data API v3, lista «ALESSANDRO · Documentales», categoría 27 (Educación) |
| `autopiloto.py` + `.github/workflows/vector_cero.yml` | Orquestador horario compatible con GitHub Actions y ejecución manual controlada |

---

## Uso Rápido en Local (Windows PowerShell)

```powershell
# 1. Instalar dependencias
pip install -r requirements.txt
python -m playwright install chromium

# 2. Generar recursos de marca (perfil, banner, marca de agua)
python marca.py

# 3. Generar miniaturas de ejemplo para los 5 pilares
python marca/miniaturas.py

# 4. Probar el motor visual (crea video y miniatura en salida/demo/)
python motor_cinematic.py --demo

# 5. Generar un documental completo de prueba (no publica ni altera historial)
python crear_video.py --modo largo --tema "Trampa de la pobreza" --prueba

# 6. Generar en formato Short vertical
python crear_video.py --modo short --tema "Marco Aurelio" --prueba
```

---

## Configuración (`.env`)

Crea un archivo `.env` en la raíz del proyecto (nunca se sube al repositorio):
```env
GEMINI_API_KEY=tu_clave_de_gemini
TTS_VOZ_SHORT=es-MX-JorgeNeural
TTS_VOZ_LARGO=es-ES-AlvaroNeural
TTS_RATE=+4%
TTS_PITCH=+3Hz
LUFS_OBJETIVO=-14
ZONA_HORARIA=America/Bogota
HORA_PUBLICACION=19:00
HORA_LARGO=18:00
PUBLICAR_YOUTUBE=false
YOUTUBE_LISTA=ALESSANDRO · Documentales
```

---

## Filosofía de Producción: Un Video a la Vez

Alessandro prioriza la calidad cinematográfica sobre la cantidad masiva. Cada video atraviesa tres fases:
1. **Investigación:** Datos verificados mecánicamente contra fuentes documentadas.
2. **Revisión local:** Generación con `--prueba` para auditar audio, ritmo, planos visuales y metadatos.
3. **Aprobación:** Solo cuando el video cumple los estándares de ALESSANDRO CINEMATIC se registra y programa en YouTube.

## Recuperación y revisión local

- Gemini usa reintentos finitos, espera `Retry-After`, backoff con jitter y circuito local por modelo. El estado se guarda en `salida/.gemini_availability.json`, sin almacenar prompts ni claves.
- Investigación, guiones validados y locución se reutilizan desde `salida/.cache/` cuando coinciden tema, hechos, voz y parámetros.
- Los largos se programan martes, jueves y domingo a las 18:00 y los Shorts a las 19:00, hora de `America/Bogota`.
- Un fallo grave de calidad detiene la subida. Los reintentos de producción tienen espera y límite; cada intento conserva una ruta de salida propia.
- Verificaciones offline: `python -m unittest discover -s tests -v`. No contactan Gemini, Edge TTS ni YouTube.
- El render requiere FFmpeg y Chromium instalados localmente. No se ejecuta una publicación de prueba.
