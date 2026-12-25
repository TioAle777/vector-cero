"""Piloto de producción para America/Bogota: Short diario y largo los domingos.
La carga programa Shorts a las 19:00 y largos (DIAS_LARGO) a las 18:00, hora local.
La publicación del día se consulta en el historial para evitar repetirla, sin depender
de la hora a la que GitHub Actions logre ejecutar un cron retrasado.
"""
import argparse
import datetime as dt
import os
import sys
import traceback
from pathlib import Path
from zoneinfo import ZoneInfo

ZONA = ZoneInfo(os.getenv("ZONA_HORARIA", "America/Bogota"))
HISTORIAL = Path(__file__).parent / "historial.txt"
DIAS_LARGO = {6}  # domingo (0=lunes); subir_youtube programa la publicación con estos días
TAREAS = {  # modo: (días ZONA con 0=lunes, o None = todos; hora mínima inclusiva o None; hora límite exclusiva o None)
    # El short NO tiene franja horaria: GitHub retrasa o pierde los cron hasta varias horas y un render
    # tardío sigue pudiendo programar el Short del día a las 19:00. La deduplicación la hace publicado()
    # contra historial.txt (checkout de main), así que varios disparos del mismo día no repiten la subida.
    "short": (None, None, None),
    # Límite explícito SOLO para el largo: protege la cita de las 18:00 del domingo (un render de ~20 min
    # iniciado después de las 17:00 se programaría para el domingo siguiente). Nunca se aplica al short.
    "largo": (DIAS_LARGO, 0, 17),
}


def publicado(modo, fecha):
    lineas = HISTORIAL.read_text(encoding="utf-8").splitlines() if HISTORIAL.exists() else []
    return any(l.startswith(f"{fecha} | {modo} |") and "youtu.be/" in l for l in lineas)


def pendientes(ahora=None):
    ahora = (ahora or dt.datetime.now(dt.timezone.utc)).astimezone(ZONA)
    return [modo for modo, (dias, desde, hasta) in TAREAS.items()
            if (dias is None or ahora.weekday() in dias)
            and (desde is None or ahora.hour >= desde)
            and (hasta is None or ahora.hour < hasta)
            and not publicado(modo, ahora.date())]


def main():
    ap = argparse.ArgumentParser(description="Piloto automático de producción de ALESSANDRO")
    ap.add_argument("--decidir", action="store_true", help="evalúa tareas pendientes según franja horaria")
    ap.add_argument("--ejecutar", nargs="+", choices=list(TAREAS), help="ejecuta producción de los modos indicados")
    ap.add_argument("--sin-subir", action="store_true", help="ensayo: genera pero no publica en YouTube")
    ap.add_argument("--forzar", action="store_true", help="fuerza la ejecución inmediata ignorando franja horaria")
    ap.add_argument("--prueba", action="store_true", help="modo prueba: no escribe en historial ni sube a YouTube")
    ap.add_argument("--tema", help="tema específico opcional a investigar y producir")
    a = ap.parse_args()
    if a.decidir:
        modos = pendientes()
        print(f"Bogotá: {dt.datetime.now(ZONA):%A %Y-%m-%d %H:%M}. Pendiente: {' '.join(modos) or 'nada'}")
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write(f"modos={' '.join(modos)}\n")
        return 0
    if not a.ejecutar:
        ap.error("usa --decidir o --ejecutar")
    from crear_video import crear  # importación tardía: --decidir solo necesita la biblioteca estándar
    fallos = []
    for modo in a.ejecutar:  # si uno falla, el otro se intenta igual
        try:
            print(f"\n[AUTOPILOTO] Iniciando modo: {modo.upper()}")
            crear(modo, subir=(not a.sin_subir and not a.prueba), tema=a.tema, prueba=a.prueba)
        except Exception:
            traceback.print_exc()
            fallos.append(modo)
    if fallos:
        print(f"FALLÓ: {fallos}. La siguiente ejecución horaria lo reintentará si sigue dentro de su franja.")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
