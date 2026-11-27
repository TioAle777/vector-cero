"""Daemon de solo publicación: programa producción aprobada sin generar contenido ni llamar Gemini."""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import sys
import time
import traceback
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
ZONE = ZoneInfo(os.getenv("ZONA_HORARIA", "America/Bogota"))
EXPECTED_TOKEN = ROOT / "token_alessandro.json"

import calendario
import revisar_calidad
import subir_youtube


def seguridad_ok() -> tuple[bool, str]:
    token = subir_youtube.TOKEN.resolve()
    if os.getenv("PUBLICAR_YOUTUBE", "false").lower() != "true":
        return False, "PUBLICAR_YOUTUBE no está habilitado"
    if token != EXPECTED_TOKEN.resolve():
        return False, "El token efectivo no es token_alessandro.json"
    if not token.is_file():
        return False, "No existe el token de Alessandro"
    return True, "publicación habilitada con token_alessandro.json"


def _ruta_produccion(video: Path, tipo: str) -> bool:
    if tipo not in ("short", "largo") or video.suffix.lower() != ".mp4":
        return False
    try:
        return video.resolve().parent == (ROOT / "salida" / tipo).resolve()
    except OSError:
        return False


def _fecha_programada(item: dict, ahora: dt.datetime) -> dt.datetime | None:
    try:
        fecha = dt.datetime.fromisoformat(item["fecha_programada_utc"].replace("Z", "+00:00"))
        local = fecha.astimezone(ZONE)
    except (KeyError, TypeError, ValueError):
        return None
    if item.get("tipo") == "short":
        return fecha if (local.hour, local.minute) == (19, 0) else None
    if item.get("tipo") == "largo":
        return fecha if local.weekday() in subir_youtube.DIAS_LARGO and (local.hour, local.minute) == (18, 0) else None
    return None


def _candidato(item: dict, ahora: dt.datetime) -> tuple[Path, dict, dt.datetime] | None:
    if item.get("estado_subida") != "listo_para_subir":
        return None
    if item.get("estado_produccion") != "producido" or item.get("estado_calidad") != "aprobado":
        return None
    if item.get("youtube_id") or item.get("tipo") not in ("short", "largo"):
        return None
    video = Path(item.get("archivo_mp4", ""))
    if not _ruta_produccion(video, item["tipo"]) or not video.is_file() or video.stat().st_size == 0:
        return None
    if any(marca in video.name.casefold() for marca in ("test", "prueba", "validacion", "validation", "qa")):
        return None
    metadata_path = video.with_suffix(".json")
    if not metadata_path.is_file():
        return None
    try:
        meta = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if meta.get("modo") != item["tipo"] or meta.get("prueba") is True:
        return None
    texto_publicacion = " ".join((str(item.get("id", "")), str(meta.get("titulo", "")))).casefold()
    if any(marca in texto_publicacion for marca in ("test", "prueba", "validacion", "validation", "qa")):
        return None
    fecha = _fecha_programada(item, ahora)
    if fecha is None:
        return None
    informe = revisar_calidad.auditar(video, meta)
    if not informe.get("aprobado", False):
        print(f"[SOLO PUBLICACIONES] Omitido {item.get('id')}: la auditoría actual no aprueba el archivo.")
        return None
    return video, meta, fecha


def ciclo_solo_publicaciones() -> dict:
    """Programa solo archivos terminados, aprobados, no listados aún y en rutas de producción."""
    autorizado, motivo = seguridad_ok()
    if not autorizado:
        print(f"[SOLO PUBLICACIONES] BLOQUEADO: {motivo}")
        return {"candidatos": 0, "programados": 0, "bloqueado": True}

    cal = calendario.cargar_calendario()
    items = cal.get("items", [])
    ahora = dt.datetime.now(dt.timezone.utc)
    listos = [item for item in items if item.get("estado_subida") == "listo_para_subir"]
    programados = 0
    print(f"[SOLO PUBLICACIONES] {len(listos)} elementos listos para revisar; no se ejecuta producción.")
    for item in listos:
        candidato = _candidato(item, ahora)
        if candidato is None:
            continue
        video, meta, fecha = candidato
        if fecha <= ahora + dt.timedelta(minutes=15):
            fecha = subir_youtube.proxima_publicacion(ahora=ahora, tipo=item["tipo"])
        video_id = subir_youtube.subir(video, meta, publicar_en=fecha, crear_lista_si_falta=False)
        if not video_id:
            continue
        cambios = {
            "estado_subida": "programado",
            "youtube_id": video_id,
            "youtube_url": f"https://youtu.be/{video_id}",
            "fecha_programada_utc": fecha.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "fecha_programada_local": fecha.astimezone(ZONE).strftime("%Y-%m-%d %H:%M"),
        }
        calendario.actualizar_item(item["id"], cambios)
        programados += 1
        print(f"[SOLO PUBLICACIONES] Programado {item.get('id')} para {cambios['fecha_programada_local']} ({ZONE}).")
    return {"candidatos": len(listos), "programados": programados, "bloqueado": False}


@contextlib.contextmanager
def bloqueo_unico():
    """Usa el mismo lock OS que la fábrica completa para impedir daemons paralelos."""
    ruta = ROOT / "fabrica.lock"
    f = ruta.open("a+b")
    adquirido = False
    try:
        f.seek(0, os.SEEK_END)
        if f.tell() == 0:
            f.write(b"\0")
            f.flush()
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                adquirido = True
            except OSError:
                pass
        else:
            import fcntl
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                adquirido = True
            except OSError:
                pass
        if not adquirido:
            raise RuntimeError("Ya existe una fábrica o publicador activo; no se inicia otro proceso.")
        yield
    finally:
        if adquirido:
            try:
                f.seek(0)
                if os.name == "nt":
                    import msvcrt
                    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        f.close()


def daemon(intervalo_s: int = 1800) -> None:
    pid_path = ROOT / "fabrica.pid"
    with bloqueo_unico():
        pid_path.write_text(str(os.getpid()), encoding="ascii")
        print(f"[SOLO PUBLICACIONES] Activo; cada {intervalo_s // 60} minutos. Producción nueva pausada.", flush=True)
        try:
            while True:
                try:
                    ciclo_solo_publicaciones()
                except KeyboardInterrupt:
                    raise
                except Exception:
                    log = ROOT / "fabrica_error.log"
                    with log.open("a", encoding="utf-8") as f:
                        f.write(f"\n[{dt.datetime.now(dt.timezone.utc).isoformat()}] Error del publicador seguro:\n")
                        traceback.print_exc(file=f)
                time.sleep(max(60, int(intervalo_s)))
        except KeyboardInterrupt:
            print("[SOLO PUBLICACIONES] Detenido por el usuario.", flush=True)
        finally:
            try:
                if pid_path.read_text(encoding="ascii").strip() == str(os.getpid()):
                    pid_path.unlink()
            except OSError:
                pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Daemon de publicaciones aprobadas; no produce contenido.")
    parser.add_argument("--daemon", action="store_true")
    parser.add_argument("--intervalo", type=int, default=1800)
    parser.add_argument("--una-vez", action="store_true", help="Ejecuta un ciclo; no inicia un bucle.")
    args = parser.parse_args()
    if args.daemon:
        daemon(args.intervalo)
    elif args.una_vez:
        ciclo_solo_publicaciones()
    else:
        parser.error("indica --daemon o --una-vez")


if __name__ == "__main__":
    main()
