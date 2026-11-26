"""Efectos de sonido sintetizados en Python puro (sin archivos .wav ni paquetes): whoosh en los cortes rápidos e
impacto subgrave en el gancho y el giro. pista() devuelve un WAV mono con todos los eventos colocados a su instante,
listo para mezclarlo bajo la locución (motor_cinematic.renderizar)."""
import math
import random
import wave
from array import array
from pathlib import Path

SR = 24000  # de sobra para un soplido y un subgrave; la mezcla final la remuestrea FFmpeg


def whoosh(dur=0.34, semilla=1):
    """Ruido filtrado con un paso bajo que se abre y se cierra (barrido) y envolvente seno: soplido suave."""
    r, n, y, out = random.Random(semilla), int(SR * dur), 0.0, []
    for i in range(n):
        p = i / n
        corte = 0.02 + 0.22 * math.sin(math.pi * p)  # coeficiente del paso bajo: abre en el centro
        y += corte * (r.uniform(-1, 1) - y)
        out.append(y * math.sin(math.pi * p) ** 1.5 * 2.2)
    return out


def impacto(dur=0.9):
    """Golpe subgrave: seno de 58 -> 38 Hz con caída exponencial y un clic grave de ataque."""
    out, fase = [], 0.0
    for i in range(int(SR * dur)):
        t = i / SR
        fase += 2 * math.pi * (38 + 20 * math.exp(-t * 9)) / SR
        out.append(math.sin(fase) * math.exp(-t * 4.2) + (0.35 * math.exp(-t * 90) if t < 0.03 else 0))
    return out


def pista(eventos, dur, ruta, nivel=0.5):
    """eventos [(instante_s, 'whoosh'|'impacto')] -> WAV mono 16 bits de `dur` s (pico <= nivel)."""
    datos = array("f", bytes(4 * (int(dur * SR) + 1)))
    sonidos = {"impacto": impacto()}
    for n, (t, tipo) in enumerate(eventos):
        s = sonidos["impacto"] if tipo == "impacto" else whoosh(semilla=n)  # cada soplido es distinto
        ini = max(0, int(t * SR) - (len(s) // 2 if tipo == "whoosh" else 0))  # el soplido culmina justo en el corte
        for i, v in enumerate(s[: len(datos) - ini]):
            datos[ini + i] += v
    pico = max(map(abs, datos), default=0) or 1
    pcm = array("h", (int(v / pico * nivel * 32767) for v in datos))
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return Path(ruta)


def _autotest():
    w, im = whoosh(), impacto()
    assert len(w) == int(SR * 0.34) and max(map(abs, w)) < 1.5 and abs(w[0]) < 1e-3 and abs(w[-1]) < 0.05
    assert max(map(abs, im[: SR // 10])) > 0.5 > max(map(abs, im[-SR // 10:]))  # pega fuerte y se apaga


_autotest()
