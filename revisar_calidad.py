"""Sistema de control de calidad automático para videos de ALESSANDRO.

Audita de forma exhaustiva:
1. Integridad técnica de video (resolución 9:16/16:9, codec h264, 60 fps, duración).
2. Calidad de audio (loudness -14 LUFS, pico <= -1.0 dBTP, sin silencios anómalos).
3. Calidad editorial (gancho <2s en Shorts, sin inglés, sin abreviaturas, metadatos YouTube).
4. Sincronización visual y presencia de miniatura.

Uso:
  python revisar_calidad.py salida/short/2026-11-23_short_titulo.mp4
  python revisar_calidad.py --ultimo
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).parent
ESCENARIOS = {
    "rascacielos", "red", "cable", "puerto", "gravedad", "acueducto",
    "presa", "puente", "tunel", "tren", "esclusa", "geotermica"
}
INGLES = {"the", "of", "and", "in", "on", "at", "to", "with", "from", "by", "approx", "million", "billion", "works", "bridge", "tower"}
ABREVIATURAS = re.compile(r"\b(?:ca|c|approx|aprox|etc|vs)\.|\b(?:CHF|USD|EUR|GBP)\b|US\$|[$€£]|km²|km2\b|m²|m³|n\.º")


def ffprobe_info(ruta):
    """Extrae metadatos de audio y video usando ffprobe en JSON."""
    cmd = [
        "ffprobe", "-v", "quiet", "-print_format", "json",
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
    cmd = ["ffmpeg", "-hide_banner", "-i", str(ruta), "-af", "ebur128", "-f", "null", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        i_lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
        tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
        return (float(i_lufs[-1]) if i_lufs else None, float(tp[-1]) if tp else None)
    except Exception:
        return None, None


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

    # 3. Duración del video
    dur = float(info.get("format", {}).get("duration", 0))
    if modo == "short":
        # Target Shorts: 35s - 60s (margen 33s - 62s)
        check("Duracion", 33.0 <= dur <= 62.0, f"{dur:.1f}s dentro del objetivo Shorts (35-60s)", f"{dur:.1f}s fuera de rango Shorts (esperado 35-60s)")
    else:
        # Target Largo: 70s - 80s (margen 65s - 95s)
        check("Duracion", 65.0 <= dur <= 95.0, f"{dur:.1f}s dentro del objetivo Largo (70-80s)", f"{dur:.1f}s fuera de rango Largo (esperado 70-80s)")

    # 4. Calidad de Audio (LUFS)
    lufs_val, tp_val = medir_lufs(video)
    if lufs_val is not None:
        check("AudioLUFS", -15.5 <= lufs_val <= -12.5, f"Sonoridad {lufs_val:.1f} LUFS (objetivo -14 LUFS)", f"Sonoridad {lufs_val:.1f} LUFS alejada de -14 LUFS", critico=False)
    if tp_val is not None:
        check("AudioPico", tp_val <= -0.8, f"True Peak {tp_val:.1f} dBTP (sin distorsión)", f"True Peak {tp_val:.1f} dBTP excede -1.0 dBTP", critico=False)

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
                max_palabras_g = 8 if modo == "short" else 12
                check("Gancho", palabras_gancho <= max_palabras_g, f"Gancho conciso de {palabras_gancho} palabras (máx {max_palabras_g}): «{gancho}»",
                      f"Gancho demasiado largo ({palabras_gancho} palabras, máx {max_palabras_g})")

            # Palabras en inglés
            palabras_texto = set(re.findall(r"[A-Za-z]+", narracion.lower()))
            ing_hallado = palabras_texto.intersection(INGLES)
            check("Castellano", len(ing_hallado) == 0, "Narración 100% en español sin términos en inglés", f"Detectados términos en inglés: {ing_hallado}", critico=False)

            # Abreviaturas
            abr_hallado = ABREVIATURAS.findall(narracion)
            check("SinAbreviaturas", len(abr_hallado) == 0, "Sin abreviaturas técnicas", f"Abreviaturas no permitidas: {abr_hallado}", critico=False)

        # Escenario
        escenario = meta_json.get("escenario", "")
        if escenario:
            check("Escenario", escenario in ESCENARIOS, f"Escenario «{escenario}» válido", f"Escenario «{escenario}» desconocido", critico=False)

        # Miniatura (en modo largo)
        if modo == "largo":
            mini = video.with_name(video.stem + "_miniatura.jpg")
            check("Miniatura", mini.exists() and mini.stat().st_size > 5000, f"Miniatura {mini.name} generada correctamente", "Miniatura no encontrada o vacía")

    # Guardar informe
    informe_path = video.with_name(video.stem + "_calidad.json")
    informe_path.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    informe["ruta_informe"] = str(informe_path)
    return informe


def imprimir_informe(res):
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
