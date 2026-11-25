"""Voz documental: Edge-TTS (es-ES-AlvaroNeural) con tiempos por palabra, recorte final y normalización a -14 LUFS.

UNA sola toma continua: el guion completo entra de una vez en Edge-TTS (nunca un audio por escena ni pausas
añadidas), así la entonación fluye como en un documental real y respeta las pausas de puntos y comas. Velocidad fija
(sin acelerar ni frenar la pista): la duración se ajusta solo con la longitud del guion. Las escenas se sincronizan
después con los WordBoundary de esa única pista. Sin intro ni outro: el audio termina COLA s tras la última palabra.
"""
import asyncio
import json
import os
import re
import shutil
import subprocess
import time
import unicodedata

import edge_tts
from dotenv import load_dotenv
import cache_local
import media_tools

load_dotenv()
VOZ_DEFAULT = os.getenv("TTS_VOZ", "es-ES-AlvaroNeural")
VOZ_SHORT = os.getenv("TTS_VOZ_SHORT", "es-MX-JorgeNeural")  # Español latino neutro documental
VOZ_LARGO = os.getenv("TTS_VOZ_LARGO", "es-ES-AlvaroNeural")
RATE = os.getenv("TTS_RATE", "+4%")  # con PITCH: narrador documental con más fuerza y dinamismo
PITCH = os.getenv("TTS_PITCH", "+3Hz")
PROVEEDOR = os.getenv("TTS_PROVEEDOR", "edge").strip().lower()
LUFS = float(os.getenv("LUFS_OBJETIVO", "-14"))
COLA = 0.6  # silencio limpio tras la última palabra: el cierre nunca se corta seco


async def _tts(texto, mp3, voz_nombre=None):
    com = edge_tts.Communicate(texto, voz_nombre or VOZ_DEFAULT, rate=RATE, pitch=PITCH, boundary="WordBoundary")
    palabras = []
    with open(mp3, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":  # offset/duración en unidades de 100 ns
                palabras.append((chunk["offset"] / 1e7, (chunk["offset"] + chunk["duration"]) / 1e7, chunk["text"]))
    return palabras


PROVEEDORES_TTS = {"edge": _tts}


_NUM = {"un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
        "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16,
        "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21, "veintiuna": 21,
        "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26, "veintisiete": 27,
        "veintiocho": 28, "veintinueve": 29, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70,
        "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100, "mil": 1000,
        **{c + g: (i + 2) * 100 for i, c in enumerate(["doscient", "trescient", "cuatrocient", "quinient", "seiscient",
                                                        "setecient", "ochocient", "novecient"]) for g in ("os", "as")}}
_CIERRE = ".,;:!?»\")"


def _base(tok):
    return unicodedata.normalize("NFKD", tok.rstrip(_CIERRE).lower()).encode("ascii", "ignore").decode()


def _formato(v):  # años sin separador (1914); el resto al estilo de España (2.450 · 316.907)
    return str(v) if v < 10000 and not 2100 < v < 10000 else f"{v:,}".replace(",", ".")


def numeros_a_digitos(texto):
    """'mil novecientos catorce' -> '1914', 'ochenta y dos' -> '82': Edge-TTS lee las cifras de corrido, sin cortes.
    Los números sueltos de 1 a 10 ('dos océanos', 'uno de los') se quedan en palabras."""
    toks, out, i = texto.split(), [], 0
    while i < len(toks):
        j, total, cur, n = i, 0, 0, 0
        while j < len(toks):
            b = _base(toks[j])
            if (b == "y" and n and toks[j] == "y" and cur % 100 >= 30 and cur % 10 == 0 and j + 1 < len(toks)
                    and 1 <= _NUM.get(_base(toks[j + 1]), 0) <= 9):
                j += 1
                continue
            if b not in _NUM:
                break
            total, cur = (total + (cur or 1) * 1000, 0) if _NUM[b] == 1000 else (total, cur + _NUM[b])
            n, j = n + 1, j + 1
            if toks[j - 1] != toks[j - 1].rstrip(_CIERRE):  # la puntuación cierra la cifra
                break
        if n and (n >= 2 or total + cur > 10):
            out.append(_formato(total + cur) + toks[j - 1][len(toks[j - 1].rstrip(_CIERRE)):])
            i = j
        else:
            out.append(toks[i])
            i += 1
    return " ".join(out)


def limpiar(texto):
    """Un único párrafo continuo para la toma: sin saltos de línea, punto y coma, dos puntos internos ni rayas
    (Edge mete en ellos pausas raras a mitad de frase) y con las cifras escritas con letras pasadas a dígitos."""
    t = re.sub(r"[\r\n]+", " ", str(texto))
    t = re.sub(r"\s*[;—–]\s*|\s+-\s+", ", ", t)
    t = re.sub(r"(?<!\d):(?!\d)", ",", t)  # dos puntos internos, pero no 12:30
    t = re.sub(r"\s+([,.!?])", r"\1", t)
    t = re.sub(r",(\s*,)+", ",", t)
    t = re.sub(r",\s*([.!?])", r"\1", t)
    t = re.sub(r"([.!?])\s*,\s*", r"\1 ", t)
    return numeros_a_digitos(" ".join(t.split())).strip(" ,")


assert limpiar("En mil novecientos catorce; el canal\nabrió: unía dos océanos — y costó trescientos setenta y cinco "
               "millones.") == "En 1914, el canal abrió, unía dos océanos, y costó 375 millones."
assert limpiar("El veinticinco de septiembre de mil quinientos trece vio ochenta y dos km y dos mil cuatrocientos "
               "cincuenta metros.") == "El 25 de septiembre de 1513 vio 82 km y 2.450 metros."
assert limpiar("Una y otra vez, uno de los dos.") == "Una y otra vez, uno de los dos."
assert limpiar(limpiar("Mil ochocientos ochenta y uno: obras.")) == "1881, obras."


def narrar(texto, mp3, voz_nombre=None):
    """Narra el guion COMPLETO en una sola toma y devuelve [(inicio_s, fin_s, palabra)] de esa pista."""
    texto = limpiar(texto)  # mismo texto que ya limpió crear_video: así coinciden voz, subtítulos y cronometraje
    if PROVEEDOR not in PROVEEDORES_TTS:
        raise RuntimeError(f"Proveedor TTS {PROVEEDOR!r} no configurado. No se cambia automáticamente de servicio.")
    clave_cache = {"proveedor": PROVEEDOR, "voz": voz_nombre or VOZ_DEFAULT, "rate": RATE,
                   "pitch": PITCH, "texto": texto, "formato": 1}
    hash_cache = cache_local.clave("voz", clave_cache)
    cache_audio = cache_local.CACHE / "voz" / f"{hash_cache}.mp3"
    cache_tiempos = cache_local.leer("voz", clave_cache)
    if cache_audio.is_file() and isinstance(cache_tiempos, list) and cache_tiempos:
        from pathlib import Path
        Path(mp3).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cache_audio, mp3)
        print("  Locución recuperada de caché local (misma voz y guion).")
        return [tuple(x) for x in cache_tiempos]
    for intento in range(4):  # el servicio de Edge corta a veces (NoAudioReceived / red): reintentar
        try:
            palabras = asyncio.run(PROVEEDORES_TTS[PROVEEDOR](texto, mp3, voz_nombre=voz_nombre))
            if not palabras:
                raise RuntimeError("Edge-TTS no devolvió tiempos de palabra")
            try:
                cache_audio.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(mp3, cache_audio)
                cache_local.guardar("voz", clave_cache, palabras)
            except OSError as e:
                print(f"  Aviso: no se pudo guardar caché de voz ({type(e).__name__}).")
            return palabras
        except Exception as e:
            if intento == 3:
                raise
            print(f"  Edge-TTS falló ({type(e).__name__}), reintento en {5 * (intento + 1)}s")
            time.sleep(5 * (intento + 1))


def cortes_en_cifras(mp3, palabras, minimo=0.25):
    """Cifras que la voz parte con un silencio por dentro (Álvaro lo hace con los años que cierran una frase larga:
    'mil novecientos | noventa y dos'). Devuelve [(cifra, segundo del silencio)]."""
    r = subprocess.run([media_tools.binario("ffmpeg"), "-hide_banner", "-i", str(mp3), "-af", f"silencedetect=n=-35dB:d={minimo}", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore").stderr
    silencios = [(float(a), float(a) + float(d)) for a, d in zip(re.findall(r"silence_start: ([\d.]+)", r),
                                                                  re.findall(r"silence_duration: ([\d.]+)", r))]
    return [(w, round(s, 2)) for a, b, w in palabras if re.search(r"\d", w) for s, e in silencios if a + .05 < s and e < b - .05]


def masterizar(mp3, fin_ultima, salida):
    """Recorta (o rellena con silencio) a fin_ultima + COLA, normaliza en dos pasadas a -14 LUFS (pico real -1.5 dBTP). Devuelve la duración."""
    dur = round(fin_ultima + COLA, 3)
    base = f"apad=pad_dur={COLA},atrim=0:{dur},afade=t=out:st={max(0, dur - 0.12):.3f}:d=0.12,aresample=48000"
    medir = subprocess.run([media_tools.binario("ffmpeg"), "-hide_banner", "-i", str(mp3), "-af",
                            base + f",loudnorm=I={LUFS}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="ignore")
    m = json.loads(re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", medir.stderr)[-1])
    final = (f",loudnorm=I={LUFS}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
             f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
             "aresample=48000")
    subprocess.run([media_tools.binario("ffmpeg"), "-y", "-loglevel", "error", "-i", str(mp3), "-af", base + final,
                    "-c:a", "aac", "-b:a", "192k", str(salida)], check=True)
    return dur


def lufs(ruta):
    """Sonoridad integrada medida (para comprobar el resultado)."""
    r = subprocess.run([media_tools.binario("ffmpeg"), "-hide_banner", "-i", str(ruta), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])
