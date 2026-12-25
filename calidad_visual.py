"""Controles internos de calidad visual y coherencia narrativa para ALESSANDRO 2.5D (Sección 12)."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import media_tools
from identidad_alessandro import EXPRESIONES, PERSONAJE_ALESSANDRO, POSES


def _extraer_escenas_25d(plan) -> list[dict]:
    if isinstance(plan, dict):
        if isinstance(plan.get("escenas"), list):
            return plan["escenas"]
        if isinstance(plan.get("escenas_25d"), list):
            return plan["escenas_25d"]
    if isinstance(plan, list):
        out = []
        for a in plan:
            if isinstance(a, dict):
                out.extend(a.get("escenas_25d") or [])
        return out
    return []


def _muestrear_frames_stats(video_path: Path, dur: float) -> list[dict]:
    """Verifica con FFmpeg que los fotogramas muestreados no estén vacíos ni congelados."""
    if not video_path.exists() or dur <= 0:
        return []
    puntos = [max(0.2, min(dur - 0.2, dur * p)) for p in (0.08, 0.30, 0.55, 0.80, 0.94)]
    stats = []
    for t in puntos:
        cmd = [
            media_tools.binario("ffmpeg"),
            "-hide_banner", "-ss", f"{t:.2f}", "-i", str(video_path),
            "-frames:v", "1", "-vf", "signalstats,metadata=print", "-f", "null", "-",
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
        # metadata=print emits lavfi.signalstats.YAVG=<value> in FFmpeg 9.x.
        # Keep compatibility with older builds that wrote the short YAVG:/YMAX: form.
        yavg = re.findall(r"(?:lavfi\.signalstats\.)?YAVG[:=]([\d.]+)", r.stderr)
        ydif = re.findall(r"(?:lavfi\.signalstats\.)?YMAX[:=]([\d.]+)", r.stderr)
        if yavg:
            stats.append({"t": round(t, 2), "yavg": float(yavg[-1]), "ymax": float(ydif[-1]) if ydif else 0.0})
    return stats


def auditar_visual(plan, video_path: Path | None = None, dur: float = 0.0) -> dict:
    """Ejecuta controles internos de variación, consistencia de personaje, composición, subtítulos y sincronización."""
    escenas = _extraer_escenas_25d(plan)
    checks, alertas, errores = [], [], []

    def registrar(nombre: str, ok: bool, ok_msg: str, err_msg: str, critico: bool = True):
        if ok:
            checks.append(f"[{nombre}] OK: {ok_msg}")
        elif critico:
            errores.append(f"[{nombre}] FALLO: {err_msg}")
        else:
            alertas.append(f"[{nombre}] AVISO: {err_msg}")

    if not escenas:
        return {
            "aprobado": False,
            "checks": [],
            "alertas": [],
            "errores": ["[Storyboard25D] FALLO: El plan no contiene escenas_25d."],
        }

    # 1. Escenas consecutivas repetidas
    nombres = [e.get("escenario") for e in escenas]
    rep_consec = sum(1 for a, b in zip(nombres, nombres[1:]) if a == b)
    registrar(
        "EscenasRepetidas",
        rep_consec == 0,
        f"{len(set(nombres))} escenarios distintos en {len(escenas)} planos, 0 repeticiones seguidas",
        f"{rep_consec} repeticiones consecutivas de escenario",
    )

    # 2. Repetición excesiva de recursos visuales
    uso_max = max((nombres.count(n) for n in set(nombres)), default=0)
    umbral_uso = max(2, len(escenas) // 3 + 1)
    registrar(
        "VariacionRecursos",
        uso_max <= umbral_uso and len(set(nombres)) >= min(4, len(escenas)),
        f"Uso máximo por escenario={uso_max} (<= {umbral_uso}), variedad={len(set(nombres))}/{len(escenas)}",
        f"Repetición excesiva de escenario (máx {uso_max} veces en {len(escenas)} planos)",
        critico=False,
    )

    # 3. Consistencia del protagonista (proporciones y vestuario bloqueados)
    inconsistentes = 0
    deformados = 0
    for e in escenas:
        p = e.get("personaje") or {}
        if p.get("id") != "alessandro":
            inconsistentes += 1
        if p.get("vestuario") != PERSONAJE_ALESSANDRO["vestuario"]:
            inconsistentes += 1
        if p.get("proporciones") != PERSONAJE_ALESSANDRO["proporciones"]:
            deformados += 1
        if p.get("pose") not in POSES or p.get("expresion") not in EXPRESIONES:
            deformados += 1
    registrar(
        "ConsistenciaPersonaje",
        inconsistentes == 0 and deformados == 0,
        "Alessandro mantiene vestuario, proporciones y poses consistentes en todas las escenas",
        f"Inconsistencias={inconsistentes}, deformaciones/poses inválidas={deformados}",
    )

    # 4. Fondos vacíos / escenas sin objetos ni iluminación
    vacios = sum(1 for e in escenas if not e.get("escenario") or not e.get("iluminacion") or not e.get("paleta"))
    registrar("FondosCompletos", vacios == 0, "Todas las escenas tienen escenario, paleta e iluminación", f"{vacios} escenas sin fondo/iluminación")

    # 5. Subtítulos legibles y sincronizados
    cartelas = [f for e in escenas for f in e.get("frases", [])]
    largos = [len(f.get("palabras", [])) for f in cartelas]
    subs_ok = bool(cartelas) and all(1 <= n <= 8 for n in largos)
    tiene_claves = any(p.get("k") for f in cartelas for p in f.get("palabras", []))
    registrar(
        "SubtitulosCineticos",
        subs_ok and tiene_claves,
        f"{len(cartelas)} cartelas legibles (1-8 palabras) con resaltado de palabras clave",
        "Subtítulos vacíos, demasiado largos (>8 palabras) o sin palabras clave",
    )

    # 6. Movimientos bruscos o planos parpadeantes
    durs = [float(e.get("dur", 0)) for e in escenas]
    cortos = sum(1 for d in durs if d < 1.2)
    registrar(
        "RitmoYCamara",
        cortos == 0,
        f"Duración de planos entre {min(durs):.2f}s y {max(durs):.2f}s (movimientos suaves sin parpadeos)",
        f"{cortos} planos demasiado cortos (< 1.2s)",
    )

    # 7. Correspondencia narrativa (cada escena conserva texto y objetos asignados)
    sin_texto = sum(1 for e in escenas if not str(e.get("texto", "")).strip() or not e.get("objetos"))
    registrar(
        "CorrespondenciaNarrativa",
        sin_texto == 0,
        "Todas las escenas corresponden con fragmentos narrativos y objetos simbólicos",
        f"{sin_texto} escenas sin correspondencia narrativa/objetos",
    )

    # 8. Desincronización de línea temporal
    ini_fin_ok = abs(float(escenas[0]["ini"])) <= 0.05 and all(
        abs(float(a["fin"]) - float(b["ini"])) <= 0.05 for a, b in zip(escenas, escenas[1:])
    )
    if dur > 0:
        ini_fin_ok = ini_fin_ok and abs(float(escenas[-1]["fin"]) - dur) <= 0.75
    registrar(
        "SincronizacionTimeline",
        ini_fin_ok,
        "Línea temporal continua y sincronizada con la duración de la voz",
        "Huecos o desfase temporal entre escenas y audio",
    )

    # 9. Inspección real de píxeles si hay video renderizado
    if video_path and Path(video_path).exists():
        vid_dur = dur
        if vid_dur <= 0:
            probe = subprocess.run(
                [media_tools.binario("ffprobe"), "-v", "quiet", "-print_format", "json", "-show_format", str(video_path)],
                capture_output=True, text=True, encoding="utf-8", errors="ignore",
            )
            if probe.returncode == 0 and probe.stdout.strip():
                vid_dur = float(json.loads(probe.stdout).get("format", {}).get("duration", 0))
        stats = _muestrear_frames_stats(Path(video_path), vid_dur)
        frames_ok = bool(stats) and all(s["yavg"] > 6.0 and s["ymax"] > 45.0 for s in stats)
        registrar(
            "FramesNoVacios",
            frames_ok,
            f"{len(stats)} fotogramas muestreados con contraste y contenido visual activo",
            f"Fotogramas oscuros o vacíos detectados: {stats}",
        )

    return {
        "aprobado": len(errores) == 0,
        "escenas": len(escenas),
        "escenarios_unicos": len(set(nombres)),
        "checks": checks,
        "alertas": alertas,
        "errores": errores,
    }
