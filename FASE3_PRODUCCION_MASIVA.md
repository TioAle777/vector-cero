# ALESSANDRO · FASE 3: PRODUCCIÓN MASIVA Y CALENDARIO AUTOMÁTICO

Este documento describe la arquitectura, el funcionamiento continuo y los comandos de control de la **fábrica audiovisual de producción por lotes** para el canal **ALESSANDRO**.

---

## 1. CALENDARIO OFICIAL DE PUBLICACIÓN

Configurado según los requerimientos de la Fase 3:

| Formato | Frecuencia | Día / Hora | Zona Horaria | Resolución | Duración |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **YouTube Shorts** | **1 diario** | Lunes a Domingo · **7:00 p. m.** (19:00) | `America/Bogota` (UTC-5) | 1080 × 1920 (9:16) | **35 a 60 segundos** |
| **Documental Largo** | **1 semanal** | Domingo · **6:00 p. m.** (18:00) | `America/Bogota` (UTC-5) | 1920 × 1080 (16:9) | **5 a 10 minutos** |

---

## 2. RESERVA PERMANENTE (BUFFER DE 14 DÍAS Y 2 SEMANAS)

El sistema opera bajo una regla de **reserva garantizada**:
- Mantiene siempre al menos **14 Shorts** y **2 Documentales largos** programados en la cola centralizada (`calendario.json`).
- Cuando un video se publica, el sistema genera automáticamente el siguiente para reponer la reserva, garantizando que el canal nunca se quede sin contenido.
- La distribución se reparte equitativamente entre los 5 pilares editoriales:
  1. **Dinero, riqueza y economía**
  2. **Psicología y comportamiento humano**
  3. **Historia y grandes acontecimientos**
  4. **Sociedad, poder y mundo moderno**
  5. **Filosofía y desarrollo personal**

---

## 3. COMPONENTES DEL SISTEMA

### A. Calendario Centralizado (`calendario.py` / `calendario.json`)
Registra cada posición con su ciclo de vida completo:
- `id` y `tema`: Identificador único y temática investigada.
- `fecha_programada_local`: Fecha y hora oficial en Bogotá.
- `fecha_programada_utc`: Marca de tiempo ISO UTC requerida por YouTube.
- `estado_produccion`: `pendiente` → `en_proceso` → `producido` → `error`.
- `estado_render`: `pendiente` → `renderizado`.
- `estado_calidad`: `pendiente` → `aprobado` → `con_alertas` → `rechazado`.
- `estado_subida`: `pendiente` → `listo_para_subir` → `programado`.
- `youtube_id` y `youtube_url`: Enlace final en YouTube una vez programado.

### B. Motor de Fábrica (`fabrica.py`)
Orquestador autónomo que ejecuta:
1. Inspección de la cola de pendientes.
2. Investigación y auditoría de datos en Wikipedia con Gemini.
3. Redacción del guion en 4 actos con gancho menor a 2 segundos en Shorts.
4. Locución en español latino neutro (`es-MX-JorgeNeural`) normalizada a -14 LUFS.
5. Planificación y renderizado 60 fps con el Observador Marfil.
6. Auditoría de calidad automática con reporte `_calidad.json`.
7. Programación oficial vía YouTube API (con `status.privacyStatus = "private"` y `status.publishAt`).

### C. Control del Servicio Permanente (`.ps1`)
Scripts de administración para Windows:
- `.\iniciar_fabrica.ps1` : Inicia el proceso daemon en segundo plano (revisa y produce cada 30 min).
- `.\detener_fabrica.ps1` : Detiene el proceso de forma segura.
- `.\estado_fabrica.ps1`   : Muestra el estado del daemon, conexión de YouTube y la tabla del calendario.

---

## 4. ESTADO DE CONEXIÓN CON YOUTUBE

El sistema implementa **modo tolerante a autorización**:
- **Si `token.json` o `client_secret.json` aún no están configurados:** Los videos se generan, renderizan, auditan y quedan archivados localmente como `listo_para_subir` con su fecha programada asignada en el calendario.
- **En cuanto autorices YouTube:** Ejecuta `python subir_youtube.py --autorizar` (una sola vez en el navegador). A partir de ese momento, la fábrica subirá y programará automáticamente todos los videos en cola.

---

## 5. REQUERIMIENTOS DEL COMPUTADOR

- **¿Debe permanecer encendido el computador?**
  - Para la generación, renderizado y subida de videos locales, el computador debe estar encendido y con conexión a Internet mientras se procesa la cola.
  - Una vez que los videos están subidos y programados con `status.publishAt` en YouTube, **YouTube se encarga de publicarlos automáticamente en la fecha y hora indicadas**, incluso si tu computador está apagado.
