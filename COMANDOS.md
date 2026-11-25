# GUÍA DE COMANDOS Y ADMINISTRACIÓN: ALESSANDRO
**Manual Práctico para Windows y PowerShell**

Esta guía contiene únicamente comandos reales, verificados y compatibles con el entorno y las herramientas del proyecto.

---

## 1. NAVEGACIÓN Y APERTURA DEL PROYECTO

Abrir PowerShell y posicionarse en la carpeta raíz del proyecto:

```powershell
cd C:\Users\Alejandro\Desktop\vector-cero
```

Comprobar que estás en el directorio correcto y ver los archivos principales:

```powershell
Get-ChildItem -File
```

---

## 2. COMPROBACIÓN DEL ENTORNO Y HERRAMIENTAS

Verificar que Python y FFmpeg están instalados y reconocidos en el sistema:

```powershell
# Comprobar versión de Python (se requiere 3.11 o superior, recomendado 3.12 o 3.14)
python --version

# Comprobar que FFmpeg está disponible (necesario para compresión y audio)
ffmpeg -version
```

> **Nota:** Si FFmpeg no estuviera instalado en alguna máquina nueva, se instala con una sola línea en Windows:
> ```powershell
> winget install Gyan.FFmpeg
> ```

---

## 3. INSTALACIÓN Y ACTUALIZACIÓN DE DEPENDENCIAS

Instalar todas las librerías del proyecto y el navegador headless de Playwright:

```powershell
# Instalar paquetes de Python desde requirements.txt
pip install -r requirements.txt

# Descargar el navegador Chromium necesario para renderizar los fotogramas
python -m playwright install chromium
```

Para actualizar dependencias de forma segura sin romper compatibilidad:

```powershell
pip install --upgrade -r requirements.txt
```

---

## 4. CONFIGURACIÓN DEL ARCHIVO `.env`

El proyecto requiere una clave gratuita de Google Gemini para redactar guiones e investigar:

1. Obtén tu clave gratuita en: [Google AI Studio](https://aistudio.google.com/apikey).
2. Crea el archivo `.env` en la raíz de `vector-cero` con este comando:

```powershell
@"
GEMINI_API_KEY=pega_aqui_tu_clave_de_gemini
TTS_VOZ_SHORT=es-MX-JorgeNeural
TTS_VOZ_LARGO=es-ES-AlvaroNeural
TTS_RATE=+4%
TTS_PITCH=+3Hz
LUFS_OBJETIVO=-14
ZONA_HORARIA=America/Bogota
YOUTUBE_LISTA=ALESSANDRO · Documentales
"@ | Out-File -FilePath .env -Encoding utf8
```

> **Seguridad:** El archivo `.env` está en `.gitignore` y nunca se sube a GitHub ni se comparte públicamente.

---

## 5. GENERACIÓN DE RECURSOS DE MARCA Y PERSONAJES

### A. Generar poses del Observador Marfil
Crea las 8 poses en SVG y PNG transparente en `observador/poses/` y la vista previa en `observador/preview.png`:

```powershell
python observador.py
```

### B. Generar identidad del canal (Perfil, Banner y Marca de agua)
Genera `perfil_800.png`, `banner_2560x1440.png` y `marca_agua_150.png` en la carpeta `marca/`:

```powershell
python marca.py
```

### C. Generar miniaturas de ejemplo para los 5 pilares
Genera 5 miniaturas cinematográficas en `marca/ejemplos_miniaturas/`:

```powershell
python marca/miniaturas.py
```

---

## 6. PRUEBAS DEL MOTOR Y CONTROL DE CALIDAD

### A. Comprobación rápida de sintaxis en todos los archivos `.py`
Verifica que no hay ningún error tipográfico ni de indentación antes de arrancar:

```powershell
Get-ChildItem -Filter *.py | ForEach-Object { python -m py_compile $_.FullName }
```

### B. Prueba visual del motor de animación (Demo)
Renderiza una prueba local de animación con voz real, Short vertical y miniatura en `salida/demo/`:

```powershell
python motor_cinematic.py --demo
```

---

## 7. INVESTIGACIÓN Y PROPUESTA DE TEMAS

Para probar cómo el sistema elige, audita y verifica datos en Wikipedia según los 5 pilares:

```powershell
# Dejar que el sistema proponga y audite un tema al azar entre los 5 pilares
python investigar.py --modo largo

# Investigar un tema o pregunta específica propuesta por ti
python investigar.py --modo largo --tema "Trampa de la pobreza"
python investigar.py --modo largo --tema "Experimento de Milgram"
python investigar.py --modo largo --tema "Marco Aurelio"
```

---

## 8. GENERAR UN DOCUMENTAL COMPLETO (MODO REVISIÓN / PRUEBA)

El modo `--prueba` genera el video completo, el audio masterizado, el plan visual y la miniatura **sin publicar en YouTube ni tocar `historial.txt`**, permitiendo que revises y apruebes cada detalle.

### Documental horizontal (YouTube tradicional, 70–80 s):
```powershell
# Tema automático según los pilares
python crear_video.py --modo largo --prueba

# Con un tema específico de tu elección
python crear_video.py --modo largo --tema "Trampa de la pobreza" --prueba
```

### Documental vertical (YouTube Shorts, 35–60 s · Español latino neutro · Gancho <2s):
```powershell
# Short vertical de prueba (español latino neutro, 35-60s)
python crear_video.py --modo short --tema "La psicología de la disciplina" --prueba

# Auditoría automática de calidad del último video generado
python revisar_calidad.py --ultimo
```

---

## 9. CONSULTAR Y ABRIR LOS RESULTADOS

Abrir las carpetas de salida directamente en el Explorador de Windows:

```powershell
# Abrir carpeta de pruebas locales
explorer.exe salida\prueba

# Abrir carpeta de recursos de marca
explorer.exe marca

# Abrir carpeta de poses del personaje
explorer.exe observador

# Abrir carpeta de demostración del motor
explorer.exe salida\demo
```

Para ver la lista de archivos generados recientemente en PowerShell:

```powershell
Get-ChildItem -Path salida\prueba -Recurse | Select-Object Name, Length, LastWriteTime
```

---

## 10. PUBLICACIÓN EN YOUTUBE (SOLO CUANDO ESTÉS CONFORME)

### A. Autorizar el canal de YouTube (una sola vez)
Genera el archivo `token.json` mediante inicio de sesión OAuth2 seguro en tu navegador:

```powershell
python subir_youtube.py --autorizar
```

### B. Generar y programar un video aprobado
Genera el documental definitivo y lo programa en el canal de YouTube:

```powershell
python crear_video.py --modo largo --tema "Trampa de la pobreza" --subir
```

---

## 11. FÁBRICA AUTÓNOMA, LOTES Y AUTOMATIZACIÓN PERMANENTE (FASE 3)

### A. Consultar el calendario y estado de la reserva
Muestra cuántos videos están programados, producidos y listos:

```powershell
.\estado_fabrica.ps1
# o alternativamente:
python calendario.py --resumen
```

### B. Producir videos por lotes bajo demanda
Genera los siguientes N videos pendientes en el calendario asegurando la calidad:

```powershell
# Producir 1 video pendiente (el siguiente en orden cronológico)
python fabrica.py --producir 1

# Producir un lote de 3 videos pendientes
python fabrica.py --lote 3

# Filtrar por tipo (producir solo el siguiente Short pendiente)
python fabrica.py --lote 1 --tipo short
```

### C. Iniciar el servicio permanente en segundo plano
Mantiene el canal produciendo de forma continua incluso si cierras la ventana:

```powershell
# Iniciar servicio autónomo (revisa y produce cada 30 minutos)
.\iniciar_fabrica.ps1

# Detener el servicio cuando desees
.\detener_fabrica.ps1
```

---

## 12. COPIAS DE SEGURIDAD Y RESTAURACIÓN

### A. Crear una copia de seguridad con fecha de hoy
```powershell
$fecha = Get-Date -Format "yyyy-MM-dd"
Copy-Item -Path "C:\Users\Alejandro\Desktop\vector-cero" -Destination "C:\Users\Alejandro\Desktop\alessandro-backup-$fecha" -Recurse -Force
Write-Host "Copia de seguridad completada en alessandro-backup-$fecha" -ForegroundColor Green
```

### B. Restaurar el estado original (si fuera necesario)
Existe un respaldo original intacto en `C:\Users\Alejandro\Desktop\vector-cero-backup-original`:

```powershell
# Restaurar archivos del respaldo original
Copy-Item -Path "C:\Users\Alejandro\Desktop\vector-cero-backup-original\*" -Destination "C:\Users\Alejandro\Desktop\vector-cero" -Recurse -Force
Write-Host "Proyecto restaurado al estado original" -ForegroundColor Yellow
```

---

## 12. SOLUCIÓN DE PROBLEMAS FRECUENTES

| Síntoma / Error | Causa Probable | Solución Comprobada |
|---|---|---|
| `KeyError: 'GEMINI_API_KEY'` | Falta el archivo `.env` o la variable no está definida. | Crea el archivo `.env` siguiendo el punto 4 de esta guía con tu clave de Google AI Studio. |
| `playwright._impl._errors.Error: Executable doesn't exist` | No se ha descargado el binario de Chromium para Playwright. | Ejecuta: `python -m playwright install chromium`. |
| `ffmpeg : El término 'ffmpeg' no se reconoce` | FFmpeg no está en el PATH de Windows. | Ejecuta en PowerShell: `winget install Gyan.FFmpeg`, cierra la terminal y vuelve a abrirla. |
| `SinCuota: Ningún modelo Gemini respondió` | Se excedió el límite de peticiones por minuto de la clave gratuita. | Espera 60 segundos y vuelve a intentar; el script `gemini.py` rota automáticamente entre modelos (`flash-lite`, `3.8-flash`, etc.). |
| `Wikipedia 429: espero 5s` | Wikipedia limita ráfagas de consultas simultáneas. | Comportamiento normal: el script espera automáticamente los segundos de enfriamiento y reintenta. |
| `Guion rechazado: frases fuera de 5-34 palabras` | El modelo devolvió una frase demasiado corta o larga para la cadencia de voz. | El sistema lo descarta y reintenta hasta 3 veces automáticamente antes de dar error. |
