"""Fábrica de producción autónoma y continua para ALESSANDRO.

Orquesta:
1. Inspección del calendario y reposición automática de la reserva (14 Shorts, 2 Largos).
2. Producción por lotes: investigación -> guion -> locución neutra -> render 60fps -> metadatos.
3. Control de calidad automático integrado (_calidad.json).
4. Publicación / programación oficial en YouTube Data API (status.publishAt con UTC).
5. Mantenimiento del historial permanente y calendario centralizado.

Uso:
  python fabrica.py --estado             Ver el estado de la reserva y cola de producción
  python fabrica.py --reponer            Asegura la reserva de 14 Shorts y 2 Largos en el calendario
  python fabrica.py --producir 1         Produce el siguiente video pendiente en la cola
  python fabrica.py --lote 3             Produce un lote de 3 videos pendientes
  python fabrica.py --ciclo              Ejecuta un ciclo completo de mantenimiento y producción
  python fabrica.py --daemon             Modo continuo en segundo plano (cada 30 min)
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import traceback
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()
RAIZ = Path(__file__).parent
ZONA = ZoneInfo(os.getenv("ZONA_HORARIA", "America/Bogota"))

import calendario
import crear_video
import revisar_calidad
import subir_youtube


def producir_item(item):
    """Ejecuta el ciclo de producción completo para una posición del calendario."""
    item_id = item["id"]
    tipo = item["tipo"]
    tema = item["tema"]
    fecha_prog_str = item["fecha_programada_local"]
    fecha_utc_str = item["fecha_programada_utc"]

    print("\n" + "=" * 70)
    print(f"[FÁBRICA ALESSANDRO] Produciendo {tipo.upper()} · {fecha_prog_str}")
    print(f"Tema: «{tema}» | Pilar: {item.get('pilar', 'general')}")
    print("=" * 70)

    calendario.actualizar_item(item_id, {"estado_produccion": "en_proceso"})

    try:
        # 1. Producción y renderizado
        video_path = crear_video.crear(modo=tipo, subir=False, tema=tema, prueba=False)
        video_path = Path(video_path)

        meta_path = video_path.with_suffix(".json")
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

        # 2. Control de calidad
        informe_q = revisar_calidad.auditar(video_path, meta)
        revisar_calidad.imprimir_informe(informe_q)

        calidad_estado = "aprobado" if informe_q["aprobado"] else ("con_alertas" if not informe_q["errores"] else "rechazado")

        cambios = {
            "estado_produccion": "producido",
            "estado_render": "renderizado",
            "estado_calidad": calidad_estado,
            "archivo_mp4": str(video_path),
            "titulo_final": meta.get("titulo", tema),
            "duracion": meta.get("duracion"),
            "fuentes": meta.get("fuentes", [])
        }

        if tipo == "largo" and meta.get("miniatura"):
            cambios["archivo_miniatura"] = meta["miniatura"]

        # 3. Publicación o preparación para YouTube
        fecha_utc_dt = dt.datetime.fromisoformat(fecha_utc_str.replace("Z", "+00:00"))

        if subir_youtube.esta_autorizado():
            print(f"  Programando en YouTube para: {fecha_prog_str} ({ZONA})...")
            try:
                vid = subir_youtube.subir(video_path, meta, publicar_en=fecha_utc_dt)
                if vid:
                    cambios.update({
                        "estado_subida": "programado",
                        "youtube_id": vid,
                        "youtube_url": f"https://youtu.be/{vid}"
                    })
                else:
                    cambios["estado_subida"] = "listo_para_subir"
            except Exception as e:
                print(f"  Aviso: error subiendo a YouTube: {e}")
                cambios.update({"estado_subida": "fallo", "error": str(e)})
        else:
            cambios["estado_subida"] = "listo_para_subir"
            print("  Video listo localmente. Falta autorizar YouTube para programar la subida.")

        calendario.actualizar_item(item_id, cambios)
        print(f"[FÁBRICA ALESSANDRO] ✅ {tipo.upper()} completado con éxito: {video_path.name}\n")
        return True

    except Exception as e:
        error_msg = f"{type(e).__name__}: {e}"
        print(f"[FÁBRICA ALESSANDRO] ❌ Error en producción de {tema}: {error_msg}")
        traceback.print_exc()
        calendario.actualizar_item(item_id, {
            "estado_produccion": "error",
            "error": error_msg
        })
        return False


def subir_listos():
    """Sube y programa en YouTube los videos que ya están renderizados y pendientes de subida."""
    if not subir_youtube.esta_autorizado():
        return 0

    cal = calendario.cargar_calendario()
    listos = [it for it in cal.get("items", []) if it.get("estado_subida") == "listo_para_subir" and it.get("archivo_mp4")]
    if not listos:
        return 0

    print(f"\n[FÁBRICA YOUTUBE] Hay {len(listos)} videos listos para subir y programar.")
    subidos = 0
    for it in listos:
        v_path = Path(it["archivo_mp4"])
        if not v_path.exists():
            continue
        try:
            fecha_utc_dt = dt.datetime.fromisoformat(it["fecha_programada_utc"].replace("Z", "+00:00"))
            vid = subir_youtube.subir(v_path, publicar_en=fecha_utc_dt)
            if vid:
                calendario.actualizar_item(it["id"], {
                    "estado_subida": "programado",
                    "youtube_id": vid,
                    "youtube_url": f"https://youtu.be/{vid}"
                })
                subidos += 1
        except Exception as e:
            print(f"  Error al subir {it['tema']}: {e}")
            calendario.actualizar_item(it["id"], {"error": str(e)})

    return subidos


def producir_lote(cantidad=1, tipo=None):
    """Produce hasta N videos pendientes en el calendario."""
    calendario.inicializar_reserva()
    pendientes = calendario.obtener_pendientes(tipo=tipo)

    if not pendientes:
        print("\nNo hay tareas pendientes en el calendario. Toda la reserva está producida.")
        return 0

    a_producir = pendientes[:cantidad]
    print(f"\nIniciando lote de producción: {len(a_producir)} videos a generar...")
    exitos = 0
    for it in a_producir:
        if producir_item(it):
            exitos += 1

    subir_listos()
    return exitos


def ciclo_completo():
    """Ejecuta una pasada completa: repone reserva, sube si hay autorización, y produce el siguiente pendiente."""
    print(f"\n--- [CICLO FÁBRICA] {dt.datetime.now(ZONA):%Y-%m-%d %H:%M:%S} ---")
    calendario.inicializar_reserva()
    subir_listos()

    pendientes = calendario.obtener_pendientes()
    if pendientes:
        sig = pendientes[0]
        print(f"Siguiente tarea en cola: {sig['tipo'].upper()} «{sig['tema']}» (para {sig['fecha_programada_local']})")
        producir_item(sig)
    else:
        print("Reserva completa (14 Shorts y 2 Largos al día). Nada pendiente.")


def modo_daemon(intervalo_s=1800):
    """Ejecución periódica continua en segundo plano."""
    print(f"[FÁBRICA ALESSANDRO] Iniciando modo daemon (ciclo cada {intervalo_s // 60} minutos)...")
    print("Pulsa Ctrl+C para detener.\n")
    pid_file = RAIZ / "fabrica.pid"
    pid_file.write_text(str(os.getpid()), encoding="utf-8")

    try:
        while True:
            ciclo_completo()
            print(f"[FÁBRICA] Próxima revisión en {intervalo_s // 60} minutos...")
            time.sleep(intervalo_s)
    except KeyboardInterrupt:
        print("\n[FÁBRICA ALESSANDRO] Daemon detenido por el usuario.")
    finally:
        if pid_file.exists():
            pid_file.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description="Fábrica de producción autónoma de ALESSANDRO")
    ap.add_argument("--estado", action="store_true", help="Muestra el calendario y estado de producción")
    ap.add_argument("--reponer", action="store_true", help="Garantiza 14 Shorts y 2 Largos en reserva")
    ap.add_argument("--producir", type=int, default=0, help="Produce N videos pendientes")
    ap.add_argument("--lote", type=int, default=0, help="Produce un lote de N videos pendientes")
    ap.add_argument("--tipo", choices=["short", "largo"], help="Filtra por tipo de video")
    ap.add_argument("--ciclo", action="store_true", help="Ejecuta un ciclo completo de mantenimiento")
    ap.add_argument("--daemon", action="store_true", help="Ejecuta de forma permanente en bucle")
    ap.add_argument("--intervalo", type=int, default=1800, help="Segundos entre ciclos en modo daemon")
    args = ap.parse_args()

    if args.reponer:
        calendario.inicializar_reserva()
        calendario.imprimir_resumen()
    elif args.producir > 0 or args.lote > 0:
        n = max(args.producir, args.lote)
        producir_lote(cantidad=n, tipo=args.tipo)
        calendario.imprimir_resumen()
    elif args.ciclo:
        ciclo_completo()
        calendario.imprimir_resumen()
    elif args.daemon:
        modo_daemon(args.intervalo)
    else:
        calendario.imprimir_resumen()


if __name__ == "__main__":
    main()
