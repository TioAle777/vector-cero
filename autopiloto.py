"""Piloto automático para GitHub Actions: decide con la hora de Madrid qué toca generar y publicar ahora.

Los crons de GitHub van en UTC y se disparan cada hora entre las 11 y las 15 UTC. Esa franja cubre de 13:00 a 16:59
en Madrid tanto en invierno (UTC+1) como en verano (UTC+2), así que no hay que tocar nada al cambiar la hora:
- Short diario: se genera desde las 13:00 y se programa para las 18:00 (Madrid); si falla, reintenta cada hora hasta las 15:59.
- Largo martes y viernes: se genera desde las 14:00 y se programa para las 19:00, con reintentos hasta las 16:59.
Lo ya publicado hoy (línea con youtu.be en historial.txt, fecha de Madrid) no se repite.

python autopiloto.py --decidir                 imprime lo pendiente y lo escribe en $GITHUB_OUTPUT
python autopiloto.py --ejecutar short largo    genera y programa (añade --sin-subir para un ensayo)
"""
import argparse
import datetime as dt
import os
import sys
import traceback
from pathlib import Path
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("Europe/Madrid")
HISTORIAL = Path(__file__).parent / "historial.txt"
TAREAS = {  # modo: (días ZONA con 0=lunes, o None = todos; primera hora de generación; hora límite exclusiva)
    "short": (None, 13, 16),
    "largo": ({1, 4}, 14, 17),  # martes y viernes
}


def publicado(modo, fecha):
    lineas = HISTORIAL.read_text(encoding="utf-8").splitlines() if HISTORIAL.exists() else []
    return any(l.startswith(f"{fecha} | {modo} |") and "youtu.be/" in l for l in lineas)


def pendientes(ahora=None):
    ahora = (ahora or dt.datetime.now(dt.timezone.utc)).astimezone(ZONA)
    return [modo for modo, (dias, desde, hasta) in TAREAS.items()
            if (dias is None or ahora.weekday() in dias) and desde <= ahora.hour < hasta and not publicado(modo, ahora.date())]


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
        print(f"Madrid: {dt.datetime.now(ZONA):%A %Y-%m-%d %H:%M}. Pendiente: {' '.join(modos) or 'nada'}")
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
            print(f"\n[AUTOPILOTO] Iniciando producción autónoma de modo: {modo.upper()}")
            crear(modo, subir=(not a.sin_subir and not a.prueba), tema=a.tema, prueba=a.prueba)
        except Exception:
            traceback.print_exc()
            fallos.append(modo)
    if fallos:
        print(f"FALLÓ: {fallos}. La siguiente ejecución horaria lo reintentará si sigue dentro de su franja.")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
