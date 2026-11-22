"""Voz documental: Edge-TTS (es-ES-AlvaroNeural) con tiempos por palabra, recorte final y normalización a -14 LUFS.

UNA sola toma continua: el guion completo entra de una vez en Edge-TTS (nunca un audio por escena ni pausas
añadidas), así la entonación fluye como en un documental real. Las escenas se sincronizan después con los
WordBoundary de esa única pista. Sin intro ni outro: el audio termina como máximo COLA s tras la última palabra.
"""
import asyncio
import json
import os
import re
import subprocess
import time

import edge_tts
from dotenv import load_dotenv

load_dotenv()
VOZ = os.getenv("TTS_VOZ", "es-ES-AlvaroNeural")
RATE = os.getenv("TTS_RATE", "+5%")
LUFS = float(os.getenv("LUFS_OBJETIVO", "-14"))
COLA = 0.35  # < 0,4 s exigidos tras la última palabra


async def _tts(texto, mp3):
    com = edge_tts.Communicate(texto, VOZ, rate=RATE, boundary="WordBoundary")
    palabras = []
    with open(mp3, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":  # offset/duración en unidades de 100 ns
                palabras.append((chunk["offset"] / 1e7, (chunk["offset"] + chunk["duration"]) / 1e7, chunk["text"]))
    return palabras


def narrar(texto, mp3):
    """Narra el guion COMPLETO en una sola toma y devuelve [(inicio_s, fin_s, palabra)] de esa pista."""
    texto = " ".join(texto.split())  # un único párrafo: sin saltos de línea que Edge convierta en pausas largas
    for intento in range(4):  # el servicio de Edge corta a veces (NoAudioReceived / red): reintentar
        try:
            palabras = asyncio.run(_tts(texto, mp3))
            if not palabras:
                raise RuntimeError("Edge-TTS no devolvió tiempos de palabra")
            return palabras
        except Exception as e:
            if intento == 3:
                raise
            print(f"  Edge-TTS falló ({type(e).__name__}), reintento en {5 * (intento + 1)}s")
            time.sleep(5 * (intento + 1))


def duracion(ruta):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ruta)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def cambiar_tempo(mp3, factor, salida):
    """Acelera/frena la voz sin cambiar el tono (para encajar la duración objetivo)."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-filter:a", f"atempo={factor:.4f}", str(salida)], check=True)


def masterizar(mp3, fin_ultima, salida):
    """Recorta a fin_ultima + COLA, normaliza en dos pasadas a -14 LUFS (pico real -1.5 dBTP). Devuelve la duración."""
    dur = round(min(duracion(mp3), fin_ultima + COLA), 3)
    base = f"atrim=0:{dur},afade=t=out:st={max(0, dur - 0.12):.3f}:d=0.12,aresample=48000"
    medir = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(mp3), "-af",
                            base + f",loudnorm=I={LUFS}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="ignore")
    m = json.loads(re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", medir.stderr)[-1])
    final = (f",loudnorm=I={LUFS}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
             f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
             "aresample=48000")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af", base + final,
                    "-c:a", "aac", "-b:a", "192k", str(salida)], check=True)
    return dur


def lufs(ruta):
    """Sonoridad integrada medida (para comprobar el resultado)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(ruta), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])
