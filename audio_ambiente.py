"""Diseño sonoro cinematográfico en Python puro: atmósfera ambiental, transiciones y efectos puntuales."""
from __future__ import annotations

import math
import random
import wave
from array import array
from pathlib import Path

SR = 24000


def _pad_ambiental(dur: float, escenas: list[dict]) -> array:
    """Cama sonora cálida y sobria (acordes menores filosóficos) que respira sin competir con la voz."""
    n = int(dur * SR) + 1
    out = array("f", [0.0]) * n
    # Progresión suave Dm9 -> Bbmaj7 -> Gm7 -> A7sus4
    acordes = [
        (73.42, 146.83, 220.00, 261.63),
        (58.27, 116.54, 174.61, 220.00),
        (49.00, 146.83, 196.00, 233.08),
        (55.00, 110.00, 164.81, 220.00),
    ]
    tramo = max(6.0, dur / 4.0)
    for i in range(n):
        t = i / SR
        idx = min(3, int(t / tramo))
        pos = (t % tramo) / tramo
        env_acorde = math.sin(math.pi * clamp01(pos)) ** 0.35
        freqs = acordes[idx]
        # Oscilación suave + envolvente de entrada/salida global
        fade_in = min(1.0, t / 1.5)
        fade_out = min(1.0, max(0.0, (dur - t) / 1.8))
        respira = 0.72 + 0.28 * math.sin(2 * math.pi * t * 0.14)
        muestra = sum(math.sin(2 * math.pi * f * t) * (0.45 if k == 0 else 0.22) for k, f in enumerate(freqs))
        out[i] = muestra * env_acorde * fade_in * fade_out * respira * 0.28
    return out


def clamp01(v: float) -> float:
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


def _whoosh_suave(dur: float = 0.42, semilla: int = 1) -> list[float]:
    r, n, y, out = random.Random(semilla), int(SR * dur), 0.0, []
    for i in range(n):
        p = i / n
        corte = 0.015 + 0.16 * math.sin(math.pi * p)
        y += corte * (r.uniform(-1.0, 1.0) - y)
        out.append(y * (math.sin(math.pi * p) ** 1.7) * 1.4)
    return out


def _impacto_profundo(dur: float = 1.0) -> list[float]:
    out, fase = [], 0.0
    for i in range(int(SR * dur)):
        t = i / SR
        fase += 2 * math.pi * (34.0 + 24.0 * math.exp(-t * 8.5)) / SR
        sub = math.sin(fase) * math.exp(-t * 3.8)
        ataque = 0.25 * math.exp(-t * 75.0) if t < 0.04 else 0.0
        out.append(sub + ataque)
    return out


def _tic_tac() -> list[float]:
    out = []
    for offset in (0.0, 0.52):
        n_tick = int(SR * 0.08)
        start = int(offset * SR)
        while len(out) < start:
            out.append(0.0)
        for i in range(n_tick):
            t = i / SR
            val = math.sin(2 * math.pi * 980 * t) * math.exp(-t * 95.0) * 0.45
            out.append(val)
    return out


def _tecla_papel(dur: float = 0.35, semilla: int = 7) -> list[float]:
    r, n, y, out = random.Random(semilla), int(SR * dur), 0.0, []
    for i in range(n):
        t = i / SR
        env = math.sin(math.pi * (i / n)) ** 1.4
        y += 0.25 * (r.uniform(-1.0, 1.0) - y)
        out.append((r.uniform(-1.0, 1.0) - y) * env * 0.32)
    return out


def _campana_dorada(dur: float = 1.3) -> list[float]:
    out = []
    for i in range(int(SR * dur)):
        t = i / SR
        env = min(1.0, t / 0.015) * math.exp(-t * 2.8)
        s = (
            0.55 * math.sin(2 * math.pi * 523.25 * t)
            + 0.28 * math.sin(2 * math.pi * 783.99 * t)
            + 0.14 * math.sin(2 * math.pi * 1046.5 * t)
        )
        out.append(s * env * 0.5)
    return out


def _mezclar_muestra(datos: array, inicio_s: float, muestra: list[float], ganancia: float = 1.0) -> None:
    ini = max(0, int(inicio_s * SR))
    limite = len(datos) - ini
    for i, v in enumerate(muestra[:limite]):
        datos[ini + i] += v * ganancia


def generar_pista_cinematic(escenas: list[dict], dur: float, ruta_wav: Path, nivel: float = 0.5) -> Path:
    """Genera un WAV mono 16 bits con música ambiental + SFX narrativos sincronizados."""
    datos = _pad_ambiental(dur, escenas)
    cache_imp = _impacto_profundo()
    cache_camp = _campana_dorada()
    cache_tic = _tic_tac()

    for idx, sc in enumerate(escenas):
        t = float(sc.get("ini", 0.0))
        tipo = sc.get("sfx", "whoosh_suave")
        if tipo == "impacto_profundo":
            _mezclar_muestra(datos, t, cache_imp, 0.75)
        elif tipo == "campana_dorada":
            _mezclar_muestra(datos, t + 0.15, cache_camp, 0.55)
        elif tipo == "tic_tac":
            _mezclar_muestra(datos, t + 0.2, cache_tic, 0.45)
        elif tipo == "tecla_papel":
            _mezclar_muestra(datos, t + 0.25, _tecla_papel(semilla=idx + 3), 0.45)
        elif idx > 0:
            _mezclar_muestra(datos, max(0.0, t - 0.16), _whoosh_suave(semilla=idx + 11), 0.48)

    pico = max(map(abs, datos), default=0.0) or 1.0
    pcm = array("h", (int(max(-1.0, min(1.0, v / pico * nivel)) * 32767) for v in datos))
    ruta_wav = Path(ruta_wav)
    ruta_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(ruta_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return ruta_wav
