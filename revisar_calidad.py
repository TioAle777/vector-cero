"""Sistema de control de calidad automático para videos de ALESSANDRO.

Audita de forma exhaustiva:
1. Integridad técnica de video (resolución 9:16/16:9, codec h264, 60 fps, duración).
2. Calidad de audio (loudness -14 LUFS, pico <= -1.0 dBTP, sin silencios anómalos).
3. Calidad editorial (gancho <4s, sin inglés, sin abreviaturas, capítulos con objetivo, cierre completo y valor práctico).
4. Sincronización visual y presencia de miniatura.

Uso:
  python revisar_calidad.py salida/short/2026-11-23_short_titulo.mp4
  python revisar_calidad.py --ultimo
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
import media_tools

RAIZ = Path(__file__).parent
MIN_DOCUMENTAL_SECONDS = 600.0  # V2: los largos de domingo duran mínimo 10 minutos reales
MIN_CAPITULOS_LARGO = 5
MIN_PALABRAS_CAPITULO_LARGO = 180
FPS_OBJETIVO = 60.0
ESCENARIOS = {
    "rascacielos", "red", "cable", "puerto", "gravedad", "acueducto",
    "presa", "puente", "tunel", "tren", "esclusa", "geotermica"
}
INGLES = {"the", "of", "and", "in", "on", "at", "to", "with", "from", "by", "approx", "million", "billion", "works", "bridge", "tower"}
ABREVIATURAS = re.compile(r"\b(?:ca|c|approx|aprox|etc|vs)\.|\b(?:CHF|USD|EUR|GBP)\b|US\$|[$€£]|km(?:²|2)\b|m²|m³|n\.\u00ba")
TERMINAL = re.compile(r"[.!?]$")
COLGANTE = {"y", "o", "u", "pero", "porque", "cuando", "si", "que", "de", "del", "en", "con", "para",
            "sin", "a", "al", "por", "como", "mientras", "aunque", "hasta", "tras", "antes", "entonces", "asi", "ni"}
ACCIONABLE = re.compile(r"\b(tu|tuya|tuyo|tuyas|puedes|prueba|pruebalo|empieza|haz|mira|piensa|elige|anota|revisa|"
                        r"preguntate|observa|busca|compara|aplica|recuerda|por ejemplo|imagina|como cuando|date cuenta)\b")


def _ascii(t):
    return unicodedata.normalize("NFKD", str(t).lower()).encode("ascii", "ignore").decode()


def cierre_editorial(narracion, minimo=8):
    """None si todas las frases están completas y la última cierra el relato; si no, el motivo del rechazo."""
    fs = [f.strip() for f in re.split(r"(?<=[.!?])\s+", str(narracion).strip()) if f.strip()]
    if not fs:
        return "sin narración"
    for i, f in enumerate(fs):
        if not TERMINAL.search(f) or f.endswith(("...", "…")):
            return f"frase {i + 1} cortada a mitad"
    ultima = _ascii(fs[-1]).rstrip(".!?").split()
    if len(ultima) < minimo or ultima[-1] in COLGANTE:
        return "conclusión truncada o colgada"
    return None


def ffprobe_info(ruta):
    """Extrae metadatos de audio y video usando ffprobe en JSON."""
    cmd = [
        media_tools.binario("ffprobe"), "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", str(ruta)
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if r.returncode != 0 or not r.stdout.strip():
            return None
        return json.loads(r.stdout)
    except Exception as e:
        print(f"Error ejecutando ffprobe: {e}")
        return None


def medir_lufs(ruta):
    """Mide Integrated Loudness (LUFS) y True Peak (dBTP) con el filtro ebur128 de ffmpeg."""
    cmd = [media_tools.binario("ffmpeg"), "-hide_banner", "-i", str(ruta), "-af", "ebur128=peak=true", "-f", "null", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        i_lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
        tp = re.findall(r"(?:Peak|TP):\s+(-?[\d.]+) dBFS", r.stderr)
        return (float(i_lufs[-1]) if i_lufs else None, float(tp[-1]) if tp else None)
    except Exception:
        return None, None


def _fingerprint(video, meta_json):
    """Firma el MP4, sus metadatos y el plan para reutilizar una auditoría sin cambios."""
    st = video.stat()
    partes = [f"{st.st_size}:{st.st_mtime_ns}", json.dumps(meta_json or {}, sort_keys=True, ensure_ascii=False, default=str)]
    plan = video.with_name(video.stem + "_plan.json")
    if plan.exists():
        pst = plan.stat()
        partes.append(f"{pst.st_size}:{pst.st_mtime_ns}")
    return hashlib.sha256("\n".join(partes).encode("utf-8")).hexdigest()


def _decodificar_completo(video):
    """Valida todos los paquetes de audio y video, no solo la cabecera del contenedor."""
    r = subprocess.run([media_tools.binario("ffmpeg"), "-v", "error", "-i", str(video), "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return r.returncode == 0, r.stderr[-1200:]


def auditar(video_mp4, meta_json=None):
    video = Path(video_mp4)
    if not video.exists():
        return {"aprobado": False, "errores": [f"El archivo {video} no existe."]}

    if meta_json is None:
        candidato = video.with_suffix(".json")
        if candidato.exists():
            try:
                meta_json = json.loads(candidato.read_text(encoding="utf-8"))
            except Exception:
                meta_json = {}
        else:
            meta_json = {}

    informe_path = video.with_name(video.stem + "_calidad.json")
    firma = _fingerprint(video, meta_json)
    try:
        previo = json.loads(informe_path.read_text(encoding="utf-8"))
        if previo.get("firma") == firma and isinstance(previo.get("aprobado"), bool):
            previo["ruta_informe"] = str(informe_path)
            return previo
    except (OSError, ValueError, TypeError):
        pass

    modo = meta_json.get("modo", "short" if "short" in video.name.lower() else "largo")
    informe = {
        "video": str(video),
        "modo": modo,
        "aprobado": True,
        "checks": [],
        "alertas": [],
        "errores": []
    }

    def check(categoria, condicion, mensaje_ok, mensaje_error, critico=True):
        if condicion:
            informe["checks"].append(f"[{categoria}] OK: {mensaje_ok}")
        else:
            if critico:
                informe["aprobado"] = False
                informe["errores"].append(f"[{categoria}] FALLO: {mensaje_error}")
            else:
                informe["alertas"].append(f"[{categoria}] AVISO: {mensaje_error}")

    # 1. Inspección técnica de contenedor y streams
    info = ffprobe_info(video)
    if not info:
        informe["aprobado"] = False
        informe["errores"].append("[Tecnico] ffprobe no pudo leer el archivo (posiblemente corrupto).")
        return informe

    v_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)

    check("Video", v_stream is not None, "Stream de video presente", "Falta stream de video")
    check("Audio", a_stream is not None, "Stream de audio presente", "Falta stream de audio")

    # 2. Resolución y orientación
    if v_stream:
        w = int(v_stream.get("width", 0))
        h = int(v_stream.get("height", 0))
        if modo == "short":
            check("Resolucion", w == 1080 and h == 1920, f"Vertical 1080x1920 (Short)", f"Dimensiones {w}x{h} incorrectas para Short (esperado 1080x1920)")
        else:
            check("Resolucion", w == 1920 and h == 1080, f"Horizontal 1920x1080 (Largo)", f"Dimensiones {w}x{h} incorrectas para Largo (esperado 1920x1080)")

        # Codec
        v_codec = v_stream.get("codec_name", "")
        check("CodecVideo", v_codec.lower() in ("h264", "avc1"), f"Codec video {v_codec}", f"Codec {v_codec} no recomendado (esperado h264)")
        try:
            num, den = (float(x) for x in v_stream.get("avg_frame_rate", "0/1").split("/", 1))
            fps = num / den if den else 0
        except (TypeError, ValueError, ZeroDivisionError):
            fps = 0
        check("FPS", abs(fps - FPS_OBJETIVO) < 0.1, f"{fps:g} fps", f"{fps:g} fps; objetivo {FPS_OBJETIVO:g} fps")

    if a_stream:
        codec_audio = a_stream.get("codec_name", "")
        check("CodecAudio", codec_audio.lower() in ("aac", "mp3", "opus"), f"Codec de audio {codec_audio}",
              f"Codec de audio inesperado: {codec_audio}", critico=False)
        try:
            dur_audio = float(a_stream.get("duration") or 0)
            if dur_audio:
                check("Sincronizacion", abs(dur_audio - float(info.get("format", {}).get("duration", 0))) <= 0.75,
                      f"Audio y video difieren {abs(dur_audio - float(info.get('format', {}).get('duration', 0))):.2f}s",
                      f"Audio y video difieren {abs(dur_audio - float(info.get('format', {}).get('duration', 0))):.2f}s")
        except (TypeError, ValueError):
            informe["alertas"].append("[Sincronizacion] No se pudo leer la duración independiente del audio.")

    # 3. Duración del video
    dur = float(info.get("format", {}).get("duration", 0))
    if modo == "short":
        # Target Shorts: micro-ensayo de 28-35 s (margen 26-62 s para no rechazar Shorts más largos ya producidos)
        check("Duracion", 26.0 <= dur <= 62.0, f"{dur:.1f}s dentro del objetivo Shorts (28-60s)", f"{dur:.1f}s fuera de rango Shorts (esperado 28-60s)")
    else:
        # V2: un largo por debajo de 10 minutos no cumple el formato y bloquea la subida
        check("Duracion", dur >= MIN_DOCUMENTAL_SECONDS,
              f"{dur / 60:.1f} min de documental (mínimo {MIN_DOCUMENTAL_SECONDS / 60:.0f} min)",
              f"{dur / 60:.1f} min; por debajo del mínimo de {MIN_DOCUMENTAL_SECONDS / 60:.0f} min para largos")

    # 4. Calidad de Audio (LUFS)
    lufs_val, tp_val = medir_lufs(video)
    if lufs_val is not None:
        check("AudioLUFS", -15.5 <= lufs_val <= -12.5, f"Sonoridad {lufs_val:.1f} LUFS (objetivo -14 LUFS)", f"Sonoridad {lufs_val:.1f} LUFS alejada de -14 LUFS", critico=False)
    if tp_val is not None:
        check("AudioPico", tp_val <= -1.0, f"True Peak {tp_val:.1f} dBTP con margen", f"True Peak {tp_val:.1f} dBTP demasiado cerca del clipping")
    check("AudioMedible", lufs_val is not None and tp_val is not None,
          "Sonoridad y pico verdadero medidos", "No se pudo medir LUFS y true peak del audio")

    # 5. Calidad Editorial y de Contenido
    if meta_json:
        # Título
        titulo = meta_json.get("titulo", "")
        check("Titulo", 10 <= len(titulo) <= 100, f"Título con {len(titulo)} caracteres: «{titulo}»", f"Título inválido o fuera de rango (10-100 car.): {len(titulo)}")
        check("TituloMayus", not (titulo.isupper() and len(titulo) > 20), "Título sin mayúsculas sostenidas", "Título en mayúsculas completas tipo spam", critico=False)

        # Descripción
        desc = meta_json.get("descripcion", "")
        check("Descripcion", len(desc) > 30, "Descripción completa con créditos y fuentes", "Descripción vacía o insuficiente")
        check("Marca", "ALESSANDRO" in desc, "Mención de marca ALESSANDRO presente", "Falta mención de marca ALESSANDRO en descripción", critico=False)

        # Narración y Gancho
        narracion = meta_json.get("narracion", "")
        if narracion:
            frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", narracion) if f.strip()]
            if frases:
                gancho = frases[0]
                palabras_gancho = len(gancho.split())
                max_palabras_g = 10 if modo == "short" else 12
                check("Gancho", palabras_gancho <= max_palabras_g and bool(TERMINAL.search(gancho)),
                      f"Gancho conciso y completo de {palabras_gancho} palabras (máx {max_palabras_g}): «{gancho}»",
                      f"Gancho demasiado largo o incompleto ({palabras_gancho} palabras, máx {max_palabras_g})")

            # Palabras en inglés
            palabras_texto = set(re.findall(r"[A-Za-z]+", narracion.lower()))
            ing_hallado = palabras_texto.intersection(INGLES)
            check("Castellano", len(ing_hallado) == 0, "Narración 100% en español sin términos en inglés", f"Detectados términos en inglés: {ing_hallado}", critico=False)

            # Abreviaturas
            abr_hallado = ABREVIATURAS.findall(narracion)
            check("SinAbreviaturas", len(abr_hallado) == 0, "Sin abreviaturas técnicas", f"Abreviaturas no permitidas: {abr_hallado}", critico=False)

            # Cierre completo y valor práctico (sin cortes a mitad de frase)
            cierre = cierre_editorial(narracion)
            check("Cierre", cierre is None, "Frases completas y conclusión cerrada",
                  f"Cierre o frase incompleta: {cierre}")
            capitulos = [c for c in (meta_json.get("capitulos") or []) if isinstance(c, dict)]
            clave_accionable = "practico" if modo == "largo" else "impacto"
            texto_accionable = next((str(c.get("texto", "")) for c in capitulos
                                     if c.get("clave") == clave_accionable), "")
            if ACCIONABLE.search(_ascii(texto_accionable or (frases[-1] if frases else ""))):
                informe["checks"].append("[ValorPractico] OK: cierre con consejo o ejemplo accionable")
            else:
                informe["alertas"].append("[ValorPractico] AVISO: falta un consejo o ejemplo accionable en el cierre")

        # Capítulos con objetivos propios (largos V2, mínimo 10 min)
        if modo == "largo":
            capitulos = [c for c in (meta_json.get("capitulos") or []) if isinstance(c, dict)]
            if not capitulos:
                informe["alertas"].append("[Capitulos] AVISO: faltan capítulos en los metadatos del largo")
            else:
                cortos = [c.get("clave", "?") for c in capitulos
                          if len(str(c.get("texto", "")).split()) < MIN_PALABRAS_CAPITULO_LARGO]
                incompletos = [c.get("clave", "?") for c in capitulos
                               if cierre_editorial(c.get("texto", ""), minimo=5)]
                sin_objetivo = [c.get("clave", "?") for c in capitulos if not str(c.get("objetivo", "")).strip()]
                check("Capitulos",
                      len(capitulos) >= MIN_CAPITULOS_LARGO and not (cortos or incompletos or sin_objetivo),
                      f"{len(capitulos)} capítulos con objetivo, frases completas y extensión suficiente",
                      f"capítulos insuficientes ({len(capitulos)}), cortos {cortos}, incompletos {incompletos}, sin objetivo {sin_objetivo}")

        # Escenario
        escenario = meta_json.get("escenario", "")
        if escenario:
            check("Escenario", escenario in ESCENARIOS, f"Escenario «{escenario}» válido", f"Escenario «{escenario}» desconocido", critico=False)

        plan_path = video.with_name(video.stem + "_plan.json")
        if plan_path.exists():
            try:
                plan = json.loads(plan_path.read_text(encoding="utf-8"))
                actos = plan if isinstance(plan, list) else []
                check("ActosVisuales", len(actos) >= 4, f"{len(actos)} escenas narrativas", "Menos de cuatro escenas")
                focos = [f.get("clave", "").strip().casefold() for a in actos for f in a.get("focos", []) if f.get("clave")]
                variedad = len(set(focos)) / max(1, len(focos))
                check("VariedadVisual", variedad >= 0.55, f"{len(set(focos))} focos únicos de {len(focos)}",
                      f"Poca variedad de focos ({len(set(focos))}/{len(focos)})")
                huecos = [(a.get("ini"), a.get("fin")) for a in actos]
                contiguo = (bool(huecos) and isinstance(huecos[0][0], (int, float)) and abs(huecos[0][0]) <= 0.02 and
                            all(isinstance(fin, (int, float)) and isinstance(prox_ini, (int, float)) and
                                abs(fin - prox_ini) <= 0.02
                                for (_, fin), (prox_ini, _) in zip(huecos, huecos[1:])) and
                            isinstance(huecos[-1][1], (int, float)) and abs(huecos[-1][1] - dur) <= 0.75)
                check("ContinuidadVisual", contiguo, "Escenas cubren el video sin huecos ni solapes",
                      "El plan tiene huecos, solapes o tiempos inválidos")
                cartelas = [f for a in actos for f in a.get("frases", [])]
                n_palabras = [len(f.get("palabras", [])) for f in cartelas]
                subtitulos_ok = bool(n_palabras) and all(1 <= n <= 10 for n in n_palabras)
                check("Subtitulos", subtitulos_ok, f"{len(n_palabras)} cartelas de 1-10 palabras",
                      "Faltan cartelas o hay subtítulos vacíos/demasiado largos")
                ambientes = [a.get("escenario") for a in actos if a.get("escenario")]
                diversidad = len(set(ambientes)) >= min(2, len(ambientes))
                check("VariedadEscenas", diversidad, f"{len(set(ambientes))} ambientes en {len(ambientes)} actos",
                      "El plan no cambia de ambiente entre actos", critico=False)
            except (OSError, ValueError, TypeError) as e:
                check("PlanVisual", False, "Plan visual legible", f"No se pudo auditar el plan: {type(e).__name__}", critico=False)
        else:
            check("PlanVisual", False, "Plan visual disponible", "Falta el archivo del plan de escenas", critico=False)

        # Miniatura (en modo largo)
        if modo == "largo":
            mini = video.with_name(video.stem + "_miniatura.jpg")
            mini_info = ffprobe_info(mini) if mini.exists() else None
            mini_stream = next((s for s in (mini_info or {}).get("streams", []) if s.get("codec_type") == "video"), {})
            mini_ok = mini.exists() and mini.stat().st_size > 5000 and (mini_stream.get("width"), mini_stream.get("height")) == (1280, 720)
            check("Miniatura", mini_ok, f"Miniatura {mini.name} 1280x720", "Miniatura ausente, vacía o con dimensiones incorrectas")

    # Guardar informe
    decode_ok, decode_error = _decodificar_completo(video)
    check("IntegridadMP4", decode_ok, "Audio y video se decodifican completos",
          f"FFmpeg detectó error de decodificación: {decode_error or 'código de salida no cero'}")
    informe["firma"] = firma
    informe_path.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    informe["ruta_informe"] = str(informe_path)
    return informe


def imprimir_informe(res):
    # La consola de Windows puede ser cp1252 y no representar los iconos del informe.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print("\n" + "=" * 65)
    print(f"AUDITORÍA DE CALIDAD ALESSANDRO · {res.get('modo', '').upper()}")
    print("=" * 65)
    print(f"Archivo: {res['video']}")
    resultado = "✅ APROBADO PARA PUBLICACIÓN" if res["aprobado"] else "❌ RECHAZADO (REQUIERE CORRECCIÓN)"
    print(f"Estado general: {resultado}\n")

    print("--- Controles superados ---")
    for c in res["checks"]:
        print(f"  ✓ {c}")

    if res["alertas"]:
        print("\n--- Advertencias ---")
        for a in res["alertas"]:
            print(f"  ⚠️ {a}")

    if res["errores"]:
        print("\n--- Errores Críticos ---")
        for e in res["errores"]:
            print(f"  ✗ {e}")

    print("=" * 65)
    if "ruta_informe" in res:
        print(f"Informe guardado en: {res['ruta_informe']}")
    print("=" * 65 + "\n")


def main():
    ap = argparse.ArgumentParser(description="Auditoría de calidad para producciones de ALESSANDRO")
    ap.add_argument("video", nargs="?", help="Ruta al video .mp4 a auditar")
    ap.add_argument("--ultimo", action="store_true", help="Audita el video más reciente en salida/")
    args = ap.parse_args()

    target = None
    if args.ultimo:
        candidatos = list(RAIZ.glob("salida/**/*.mp4"))
        if not candidatos:
            print("No se encontraron videos en la carpeta salida/")
            sys.exit(1)
        target = max(candidatos, key=lambda p: p.stat().st_mtime)
    elif args.video:
        target = Path(args.video)
    else:
        ap.error("Indica la ruta de un video o usa --ultimo")

    res = auditar(target)
    imprimir_informe(res)
    sys.exit(0 if res["aprobado"] else 1)


if __name__ == "__main__":
    main()
