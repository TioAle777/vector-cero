"""Voz documental configurable: adaptador TTS intercambiable, perfiles naturales y pausas entre capítulos.

Por defecto usa Edge-TTS (p. ej. es-ES-AlvaroNeural en largos y es-MX-JorgeNeural en Shorts) con
cadencia documental natural (sin acelerar ni agudizar en exceso) y respiración entre párrafos o
bloques narrativos para sostener locuciones de 10–12+ minutos sin cortes ni deriva de tiempo.

Pruebas locales de voces y motores alternativos (sin tocar historial ni YouTube):
  1. Ver perfiles y proveedores configurados:
       python voz.py --listar-perfiles
  2. Consultar voces en español disponibles en Edge-TTS (requiere red):
       python voz.py --listar-voces
  3. Probar otro perfil o voz mediante variables de entorno (PowerShell o bash):
       TTS_PERFIL=narrativo TTS_VOZ=<nombre_de_voz_listada> python voz.py --probar "Texto de prueba."
     O ajustar ritmo/tono:
       TTS_RATE="-2%" TTS_PITCH="-1Hz" python voz.py --probar "Texto de prueba."
  4. Usar un motor CLI local compatible (TTS_PROVEEDOR=comando):
       TTS_PROVEEDOR=comando TTS_COMANDO="<binario_local> --out {salida} --text {texto}" python voz.py --probar "Prueba."
"""
from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import unicodedata

import edge_tts
from dotenv import load_dotenv
import cache_local
import media_tools

try:
    load_dotenv()
except OSError:
    # En entornos restringidos, un .env fuera del workspace puede no ser legible.
    pass

VOZ_DEFAULT = os.getenv("TTS_VOZ", "es-ES-AlvaroNeural")
VOZ_SHORT = os.getenv("TTS_VOZ_SHORT", "es-MX-JorgeNeural")
VOZ_LARGO = os.getenv("TTS_VOZ_LARGO", VOZ_DEFAULT)
RATE = os.getenv("TTS_RATE", "+0%")
PITCH = os.getenv("TTS_PITCH", "-1Hz")
PROVEEDOR = os.getenv("TTS_PROVEEDOR", "edge").strip().lower()
PERFIL_DEFAULT = os.getenv("TTS_PERFIL", "documental").strip().lower()
LUFS = float(os.getenv("LUFS_OBJETIVO", "-14"))
COLA = 0.6  # silencio limpio tras la última palabra: el cierre nunca se corta seco
SR_ENSAMBLE = 24000


@dataclass(frozen=True)
class PerfilVoz:
    """Parámetros prosódicos y de respiración para una locución."""

    nombre: str
    voz: str
    rate: str = "+0%"
    pitch: str = "-1Hz"
    pausa_parrafo: float = 0.45
    pausa_capitulo: float = 0.72
    max_chars_bloque: int = 1350


PERFILES_VOZ: dict[str, PerfilVoz] = {
    "documental": PerfilVoz(
        nombre="documental",
        voz=VOZ_LARGO,
        rate="-1%",
        pitch="-1Hz",
        pausa_parrafo=0.45,
        pausa_capitulo=0.72,
        max_chars_bloque=1350,
    ),
    "narrativo": PerfilVoz(
        nombre="narrativo",
        voz=VOZ_LARGO,
        rate="+0%",
        pitch="+0Hz",
        pausa_parrafo=0.42,
        pausa_capitulo=0.68,
        max_chars_bloque=1350,
    ),
    "short": PerfilVoz(
        nombre="short",
        voz=VOZ_SHORT,
        rate="+1%",
        pitch="+0Hz",
        pausa_parrafo=0.28,
        pausa_capitulo=0.42,
        max_chars_bloque=1350,
    ),
    "pausado": PerfilVoz(
        nombre="pausado",
        voz=VOZ_LARGO,
        rate="-4%",
        pitch="-2Hz",
        pausa_parrafo=0.58,
        pausa_capitulo=0.85,
        max_chars_bloque=1200,
    ),
}


class AdaptadorTTS:
    """Interfaz base intercambiable para motores de síntesis de voz."""

    nombre = "base"

    def sintetizar(self, texto: str, salida_audio: Path, perfil: PerfilVoz) -> list[tuple[float, float, str]]:
        raise NotImplementedError


async def _edge_stream(texto: str, mp3: str | Path, voz_nombre: str, rate: str, pitch: str) -> list[tuple[float, float, str]]:
    com = edge_tts.Communicate(texto, voz_nombre, rate=rate, pitch=pitch, boundary="WordBoundary")
    palabras: list[tuple[float, float, str]] = []
    with open(mp3, "wb") as f:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":  # offset/duración en unidades de 100 ns
                palabras.append((chunk["offset"] / 1e7, (chunk["offset"] + chunk["duration"]) / 1e7, chunk["text"]))
    return palabras


class AdaptadorEdgeTTS(AdaptadorTTS):
    """Adaptador gratuito sobre Edge-TTS con WordBoundary real y reintentos por segmento."""

    nombre = "edge"

    def sintetizar(self, texto: str, salida_audio: Path, perfil: PerfilVoz) -> list[tuple[float, float, str]]:
        for intento in range(4):
            try:
                palabras = asyncio.run(_edge_stream(texto, salida_audio, perfil.voz, perfil.rate, perfil.pitch))
                if not palabras:
                    raise RuntimeError("Edge-TTS no devolvió tiempos de palabra")
                return palabras
            except Exception as e:
                if intento == 3:
                    raise
                print(f"  Edge-TTS falló ({type(e).__name__}), reintento en {5 * (intento + 1)}s")
                time.sleep(5 * (intento + 1))
        return []


def _duracion_audio(ruta: Path) -> float:
    r = subprocess.run(
        [media_tools.binario("ffprobe"), "-v", "quiet", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(ruta)],
        capture_output=True, text=True, encoding="utf-8", errors="ignore",
    )
    try:
        return max(0.2, float(r.stdout.strip()))
    except ValueError:
        return 0.0


def _tiempos_estimados(texto: str, duracion: float) -> list[tuple[float, float, str]]:
    """Respaldo proporcional por peso silábico para motores locales sin WordBoundary nativo."""
    toks = [t for t in str(texto).split() if t.strip()]
    if not toks or duracion <= 0:
        return []
    pesos = [max(1, len(re.sub(r"[^A-Za-z0-9ÁÉÍÓÚÜÑáéíóúüñ]", "", t))) + (2 if re.search(r"[.!?]$", t) else 0)
             for t in toks]
    total = sum(pesos) or len(toks)
    acum = 0.0
    out: list[tuple[float, float, str]] = []
    for tok, peso in zip(toks, pesos):
        dt = duracion * (peso / total)
        out.append((round(acum, 4), round(acum + dt, 4), tok))
        acum += dt
    return out


class AdaptadorComandoTTS(AdaptadorTTS):
    """Adaptador local configurable mediante comando externo (TTS_COMANDO) sin shell=True."""

    nombre = "comando"

    def __init__(self, plantilla_comando: str | None = None):
        self.plantilla_comando = (plantilla_comando or os.getenv("TTS_COMANDO", "")).strip()

    def sintetizar(self, texto: str, salida_audio: Path, perfil: PerfilVoz) -> list[tuple[float, float, str]]:
        if not self.plantilla_comando:
            raise RuntimeError("TTS_COMANDO no configurado para el proveedor 'comando'.")
        salida_audio = Path(salida_audio)
        salida_audio.parent.mkdir(parents=True, exist_ok=True)
        tokens_cmd = shlex.split(self.plantilla_comando, posix=os.name != "nt")
        usa_texto_arg = any("{texto}" in tok for tok in tokens_cmd)
        args = [
            tok.format(salida=str(salida_audio), texto=texto, voz=perfil.voz, rate=perfil.rate, pitch=perfil.pitch)
            for tok in tokens_cmd
        ]
        subprocess.run(
            args,
            input=None if usa_texto_arg else texto,
            text=not usa_texto_arg,
            encoding=None if usa_texto_arg else "utf-8",
            check=True,
        )
        dur = _duracion_audio(salida_audio)
        if dur <= 0:
            raise RuntimeError(f"El motor local '{self.nombre}' no generó audio válido en {salida_audio}.")
        return _tiempos_estimados(texto, dur)


PROVEEDORES_TTS: dict[str, type[AdaptadorTTS] | AdaptadorTTS] = {
    "edge": AdaptadorEdgeTTS,
    "comando": AdaptadorComandoTTS,
}


def registrar_proveedor(nombre: str, adaptador: type[AdaptadorTTS] | AdaptadorTTS) -> None:
    """Registra o reemplaza un proveedor TTS en caliente."""
    PROVEEDORES_TTS[nombre.strip().lower()] = adaptador


def obtener_adaptador(nombre: str | None = None) -> AdaptadorTTS:
    """Resuelve el adaptador activo sin cambiar silenciosamente de proveedor si falta configuración."""
    clave = (nombre or os.getenv("TTS_PROVEEDOR") or PROVEEDOR).strip().lower()
    if clave not in PROVEEDORES_TTS:
        raise RuntimeError(f"Proveedor TTS {clave!r} no configurado. No se cambia automáticamente de servicio.")
    fabrica = PROVEEDORES_TTS[clave]
    return fabrica() if isinstance(fabrica, type) else fabrica


def resolver_perfil(voz_nombre: str | None = None, perfil: str | PerfilVoz | None = None) -> PerfilVoz:
    """Combina perfil base, parámetro explícito y variables de entorno TTS_*."""
    if isinstance(perfil, PerfilVoz):
        base = perfil
    else:
        clave = (perfil or "").strip().lower()
        if not clave:
            if voz_nombre and voz_nombre == VOZ_SHORT:
                clave = "short"
            else:
                clave = (os.getenv("TTS_PERFIL") or PERFIL_DEFAULT).strip().lower()
        base = PERFILES_VOZ.get(clave, PERFILES_VOZ["documental"])

    voz_eff = voz_nombre or (os.getenv("TTS_VOZ") if os.getenv("TTS_VOZ") else base.voz)
    rate_eff = os.getenv("TTS_RATE") or base.rate
    pitch_eff = os.getenv("TTS_PITCH") or base.pitch
    return replace(base, voz=voz_eff, rate=rate_eff, pitch=pitch_eff)


def listar_perfiles() -> dict[str, PerfilVoz]:
    """Devuelve los perfiles prosódicos disponibles."""
    return dict(PERFILES_VOZ)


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


def _partir_en_bloques(texto_limpio: str, max_chars: int) -> list[str]:
    """Divide una narración extensa por fronteras de oración para sostener 10+ min sin saturar el stream."""
    if len(texto_limpio) <= max_chars:
        return [texto_limpio] if texto_limpio else []
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", texto_limpio) if f.strip()]
    bloques: list[str] = []
    actual: list[str] = []
    largo = 0
    for f in frases:
        if actual and largo + len(f) + 1 > max_chars:
            bloques.append(" ".join(actual))
            actual = [f]
            largo = len(f)
        else:
            actual.append(f)
            largo += len(f) + (1 if actual[:-1] else 0)
    if actual:
        if len(bloques) >= 1 and len(" ".join(actual)) < max(180, max_chars // 4):
            bloques[-1] = bloques[-1] + " " + " ".join(actual)
        else:
            bloques.append(" ".join(actual))
    return bloques


def segmentar_locucion(
    texto: str,
    max_chars: int = 1350,
    pausa_parrafo: float = 0.45,
    pausa_capitulo: float = 0.72,
) -> list[tuple[str, float]]:
    """Convierte el texto en [(segmento_limpio, pausa_despues_s)] respetando respiración entre capítulos y párrafos."""
    crudos = [p.strip() for p in re.split(r"(?:\r?\n\s*){2,}", str(texto or "")) if p.strip()]
    if len(crudos) > 1:
        segmentos: list[tuple[str, float]] = []
        for idx_p, parrafo in enumerate(crudos):
            limpio = limpiar(parrafo)
            if not limpio:
                continue
            sub = _partir_en_bloques(limpio, max_chars)
            for idx_s, trozo in enumerate(sub):
                es_ultimo_total = (idx_p == len(crudos) - 1) and (idx_s == len(sub) - 1)
                if es_ultimo_total:
                    pausa = 0.0
                elif idx_s == len(sub) - 1:
                    pausa = pausa_capitulo if len(crudos) >= 3 else pausa_parrafo
                else:
                    pausa = pausa_parrafo
                segmentos.append((trozo, pausa))
        return segmentos

    unico = limpiar(texto)
    if not unico:
        return []
    bloques = _partir_en_bloques(unico, max_chars)
    if len(bloques) == 1:
        return [(bloques[0], 0.0)]
    # En textos largos ya compactados (p. ej. 5 capítulos en 10-12 min), alterna respiración breve y pausa de capítulo.
    out: list[tuple[str, float]] = []
    paso_cap = max(2, round(len(bloques) / 4))
    for i, b in enumerate(bloques):
        if i == len(bloques) - 1:
            pausa = 0.0
        elif (i + 1) % paso_cap == 0:
            pausa = pausa_capitulo
        else:
            pausa = pausa_parrafo
        out.append((b, pausa))
    return out


def _unir_segmentos_ffmpeg(piezas: list[tuple[Path, float, list[tuple[float, float, str]]]], salida_mp3: Path) -> list[tuple[float, float, str]]:
    """Decodifica cada segmento a PCM s16le 24 kHz, inserta silencios exactos y desplaza los WordBoundary sin deriva."""
    ffmpeg = media_tools.binario("ffmpeg")
    pcm_total = bytearray()
    palabras_totales: list[tuple[float, float, str]] = []
    offset_s = 0.0
    bytes_por_seg = SR_ENSAMBLE * 2

    for idx, (ruta_seg, pausa_despues, palabras_seg) in enumerate(piezas):
        dec = subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-i", str(ruta_seg), "-ar", str(SR_ENSAMBLE), "-ac", "1", "-f", "s16le", "pipe:1"],
            capture_output=True, check=True,
        )
        pcm = dec.stdout
        dur_real = len(pcm) / bytes_por_seg
        for a, b, w in palabras_seg:
            palabras_totales.append((round(a + offset_s, 4), round(b + offset_s, 4), w))
        pcm_total.extend(pcm)
        offset_s += dur_real
        if idx < len(piezas) - 1 and pausa_despues > 0:
            muestras_sil = int(round(pausa_despues * SR_ENSAMBLE))
            pcm_total.extend(b"\x00\x00" * muestras_sil)
            offset_s += muestras_sil / SR_ENSAMBLE

    salida_mp3 = Path(salida_mp3)
    salida_mp3.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR_ENSAMBLE), "-ac", "1", "-i", "pipe:0"]
    if salida_mp3.suffix.lower() == ".wav":
        cmd.extend(["-c:a", "pcm_s16le", str(salida_mp3)])
    else:
        cmd.extend(["-c:a", "libmp3lame", "-b:a", "192k", str(salida_mp3)])
    subprocess.run(cmd, input=bytes(pcm_total), check=True)
    return palabras_totales


def narrar(texto, mp3, voz_nombre=None, perfil=None, proveedor=None, pausas=True):
    """Narra el guion completo mediante el adaptador TTS configurado y devuelve [(inicio_s, fin_s, palabra)]."""
    adaptador = obtener_adaptador(proveedor)
    perfil_eff = resolver_perfil(voz_nombre=voz_nombre, perfil=perfil)
    max_chars = perfil_eff.max_chars_bloque if pausas else max(len(str(texto)), 100_000)
    segmentos = segmentar_locucion(
        texto,
        max_chars=max_chars,
        pausa_parrafo=perfil_eff.pausa_parrafo if pausas else 0.0,
        pausa_capitulo=perfil_eff.pausa_capitulo if pausas else 0.0,
    )
    texto_canonico = " ".join(s for s, _ in segmentos)
    if not texto_canonico:
        raise ValueError("El texto a narrar está vacío.")

    clave_cache = {
        "proveedor": adaptador.nombre,
        "perfil": perfil_eff.nombre,
        "voz": perfil_eff.voz,
        "rate": perfil_eff.rate,
        "pitch": perfil_eff.pitch,
        "pausas": [(len(s), round(p, 3)) for s, p in segmentos],
        "texto": texto_canonico,
        "formato": 2,
    }
    hash_cache = cache_local.clave("voz", clave_cache)
    cache_audio = cache_local.CACHE / "voz" / f"{hash_cache}.mp3"
    cache_tiempos = cache_local.leer("voz", clave_cache)
    mp3_path = Path(mp3)
    if cache_audio.is_file() and isinstance(cache_tiempos, list) and cache_tiempos:
        mp3_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cache_audio, mp3_path)
        print("  Locución recuperada de caché local (misma voz, perfil y guion).")
        return [tuple(x) for x in cache_tiempos]

    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    if len(segmentos) == 1:
        palabras = adaptador.sintetizar(segmentos[0][0], mp3_path, perfil_eff)
    else:
        with tempfile.TemporaryDirectory(dir=mp3_path.parent) as tmp_dir:
            tmp_path = Path(tmp_dir)
            piezas: list[tuple[Path, float, list[tuple[float, float, str]]]] = []
            for idx, (seg_txt, pausa_s) in enumerate(segmentos):
                seg_mp3 = tmp_path / f"seg_{idx:03d}.mp3"
                pal_seg = adaptador.sintetizar(seg_txt, seg_mp3, perfil_eff)
                piezas.append((seg_mp3, pausa_s, pal_seg))
            palabras = _unir_segmentos_ffmpeg(piezas, mp3_path)

    if not palabras:
        raise RuntimeError(f"El proveedor {adaptador.nombre!r} no devolvió tiempos de palabra.")
    try:
        cache_audio.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mp3_path, cache_audio)
        cache_local.guardar("voz", clave_cache, palabras)
    except OSError as e:
        print(f"  Aviso: no se pudo guardar caché de voz ({type(e).__name__}).")
    return palabras


def cortes_en_cifras(mp3, palabras, minimo=0.25):
    """Cifras que la voz parte con un silencio por dentro ('mil novecientos | noventa y dos'). Devuelve [(cifra, segundo)]."""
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


def main() -> None:
    ap = argparse.ArgumentParser(description="Prueba local del adaptador de voz de ALESSANDRO")
    ap.add_argument("--listar-perfiles", action="store_true", help="Muestra perfiles y proveedores configurados")
    ap.add_argument("--listar-voces", action="store_true", help="Consulta voces en español disponibles en Edge-TTS")
    ap.add_argument("--probar", help="Texto de prueba para sintetizar localmente en salida/demo/prueba_voz.mp3")
    ap.add_argument("--perfil", help="Perfil a probar (documental, narrativo, short, pausado)")
    ap.add_argument("--voz", help="Nombre de voz del proveedor activo")
    ap.add_argument("--salida", default=str(Path(__file__).parent / "salida" / "demo" / "prueba_voz.mp3"))
    args = ap.parse_args()

    if args.listar_perfiles:
        print("Proveedores:", ", ".join(sorted(PROVEEDORES_TTS)))
        for k, p in listar_perfiles().items():
            print(f"  {k}: voz={p.voz}, rate={p.rate}, pitch={p.pitch}, pausa_parrafo={p.pausa_parrafo}s, pausa_capitulo={p.pausa_capitulo}s")
    if args.listar_voces:
        voces = asyncio.run(edge_tts.list_voices())
        for v in voces:
            if str(v.get("Locale", "")).startswith("es-"):
                print(f"  {v['ShortName']} ({v.get('Gender', '?')}, {v.get('Locale')})")
    if args.probar:
        ruta = Path(args.salida)
        palabras = narrar(args.probar, ruta, voz_nombre=args.voz, perfil=args.perfil)
        dur = masterizar(ruta, palabras[-1][1], ruta.with_suffix(".m4a"))
        print(f"Muestra generada: {ruta.with_suffix('.m4a')} ({dur:.2f}s, {len(palabras)} palabras, {lufs(ruta.with_suffix('.m4a')):.1f} LUFS)")
    if not (args.listar_perfiles or args.listar_voces or args.probar):
        ap.print_help()


if __name__ == "__main__":
    main()
