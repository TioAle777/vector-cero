"""Calendario centralizado de producción y publicación para ALESSANDRO.

Gestiona:
- 1 Short diario a las 19:00 (America/Bogota).
- 1 Documental largo cada domingo a las 18:00 (America/Bogota).
- Reserva mínima garantizada: 14 Shorts y 2 Largos.
- Control de estados: producción, renderizado, calidad y subida a YouTube.
- Prevención total de duplicados y reintentos seguros.

Uso:
  python calendario.py --resumen       Muestra el estado actual de la reserva y publicaciones
  python calendario.py --inicializar   Genera o amplía la cola para asegurar 14 Shorts y 2 Largos
  python calendario.py --proximos      Muestra las próximas fechas programadas
"""
import argparse
import datetime as dt
import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()
RAIZ = Path(__file__).parent
CALENDARIO_FILE = RAIZ / "calendario.json"
HISTORIAL_FILE = RAIZ / "historial.txt"
ZONA = ZoneInfo(os.getenv("ZONA_HORARIA", "America/Bogota"))
HORA_SHORT = os.getenv("HORA_PUBLICACION", "19:00")
HORA_LARGO = os.getenv("HORA_LARGO", "18:00")

# Catálogo curado inicial de los 5 pilares para la primera reserva
CATALOGO_INICIAL_SHORTS = [
    {
        "pilar": "psicologia",
        "tema": "El sesgo de confirmación",
        "angulo": "Por qué el cerebro prefiere una mentira cómoda antes que aceptar la evidencia"
    },
    {
        "pilar": "dinero",
        "tema": "La trampa de la pobreza",
        "angulo": "El mecanismo económico silencioso que castiga el esfuerzo individual"
    },
    {
        "pilar": "historia",
        "tema": "La biblioteca de Alejandría",
        "angulo": "El mito del incendio único y la verdadera decadencia del conocimiento antiguo"
    },
    {
        "pilar": "sociedad",
        "tema": "La tragedia de los comunes",
        "angulo": "La trampa lógica por la que el beneficio individual destruye los recursos de todos"
    },
    {
        "pilar": "filosofia",
        "tema": "La dicotomía del control",
        "angulo": "La regla estoica de Epicteto para gobernar las emociones ante el caos"
    },
    {
        "pilar": "psicologia",
        "tema": "El efecto Dunning-Kruger",
        "angulo": "Por qué la ignorancia engendra más confianza que el conocimiento"
    },
    {
        "pilar": "dinero",
        "tema": "La paradoja del ahorro",
        "angulo": "Por qué lo que es prudente para una familia puede colapsar a toda una nación"
    },
    {
        "pilar": "historia",
        "tema": "El colapso de la Edad del Bronce",
        "angulo": "Cómo una civilización globalizada se desvaneció en apenas cincuenta años"
    },
    {
        "pilar": "sociedad",
        "tema": "El panóptico moderno",
        "angulo": "El diseño carcelario de Jeremy Bentham trasladado a la vigilancia del siglo XXI"
    },
    {
        "pilar": "filosofia",
        "tema": "El mito de Sísifo",
        "angulo": "La respuesta de Albert Camus ante el absurdo de la repetición cotidiana"
    },
    {
        "pilar": "psicologia",
        "tema": "El experimento de Asch",
        "angulo": "La facilidad alarmante con la que el ser humano niega lo que ve para encajar"
    },
    {
        "pilar": "dinero",
        "tema": "La ilusión monetaria",
        "angulo": "Cómo la inflación roba tu tiempo sin que tu cerebro perciba el daño"
    },
    {
        "pilar": "historia",
        "tema": "La tulipomanía",
        "angulo": "El nacimiento de la primera burbuja financiera registrada en Ámsterdam"
    },
    {
        "pilar": "sociedad",
        "tema": "La ley de hierro de la oligarquía",
        "angulo": "Por qué toda organización democrática termina en manos de unos pocos"
    }
]

CATALOGO_INICIAL_LARGOS = [
    {
        "pilar": "psicologia",
        "tema": "La psicología del dinero",
        "angulo": "Cómo las trampas evolutivas del cerebro destruyen el patrimonio personal"
    },
    {
        "pilar": "historia",
        "tema": "El colapso de los imperios",
        "angulo": "El ciclo recurrente de deuda, burocracia y fragmentación que derrumba civilizaciones"
    }
]


def normalizar(texto):
    t = unicodedata.normalize("NFKD", str(texto).lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def cargar_calendario():
    if not CALENDARIO_FILE.exists():
        return {"version": 1, "zona": str(ZONA), "items": []}
    try:
        return json.loads(CALENDARIO_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        # No tratar un calendario corrupto como vacío: eso permitiría reemplazarlo y perder datos.
        raise RuntimeError(f"No se pudo leer {CALENDARIO_FILE}; se conserva intacto: {e}") from e


def guardar_calendario(data):
    CALENDARIO_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporal = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=CALENDARIO_FILE.parent,
                                         prefix=".calendario-", suffix=".tmp", delete=False) as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
            temporal = Path(f.name)
        temporal.replace(CALENDARIO_FILE)
    finally:
        if temporal and temporal.exists():
            temporal.unlink(missing_ok=True)


def temas_utilizados(cal_data=None):
    utilizados = set()
    if HISTORIAL_FILE.exists():
        try:
            for l in HISTORIAL_FILE.read_text(encoding="utf-8").splitlines():
                if l.count(" | ") >= 3 and not l.startswith(" "):
                    utilizados.add(normalizar(l.split(" | ")[2]))
        except Exception:
            pass
    if cal_data:
        for item in cal_data.get("items", []):
            if item.get("tema"):
                utilizados.add(normalizar(item["tema"]))
    return utilizados


def calcular_proximas_fechas_shorts(fecha_inicio, n, cal_items):
    fechas_ocupadas = {it["fecha_programada_local"][:10] for it in cal_items if it["tipo"] == "short"}
    resultado = []
    cursor = fecha_inicio
    h, m = map(int, HORA_SHORT.split(":"))

    while len(resultado) < n:
        dia_str = cursor.strftime("%Y-%m-%d")
        # Si hoy ya pasó la hora límite (+15m margen), pasar a mañana
        hora_local = cursor.replace(hour=h, minute=m, second=0, microsecond=0)
        ahora = dt.datetime.now(ZONA)
        if dia_str not in fechas_ocupadas and hora_local > ahora + dt.timedelta(minutes=15):
            resultado.append(hora_local)
        cursor += dt.timedelta(days=1)

    return resultado


def calcular_proximas_fechas_largos(fecha_inicio, n, cal_items):
    fechas_ocupadas = {it["fecha_programada_local"][:10] for it in cal_items if it["tipo"] == "largo"}
    resultado = []
    cursor = fecha_inicio
    h, m = map(int, HORA_LARGO.split(":"))

    # Buscar el próximo domingo (weekday 6)
    while cursor.weekday() != 6:
        cursor += dt.timedelta(days=1)

    while len(resultado) < n:
        dia_str = cursor.strftime("%Y-%m-%d")
        hora_local = cursor.replace(hour=h, minute=m, second=0, microsecond=0)
        ahora = dt.datetime.now(ZONA)
        if dia_str not in fechas_ocupadas and hora_local > ahora + dt.timedelta(minutes=15):
            resultado.append(hora_local)
        cursor += dt.timedelta(days=7)

    return resultado


def inicializar_reserva(meta_shorts=14, meta_largos=2):
    """Asegura que haya al menos `meta_shorts` y `meta_largos` programados en el calendario."""
    cal = cargar_calendario()
    items = cal.get("items", [])
    usados = temas_utilizados(cal)

    ahora_local = dt.datetime.now(ZONA)

    # 1. Evaluar Shorts
    shorts_activos = [it for it in items if it["tipo"] == "short" and it["estado_subida"] != "publicado"]
    faltan_shorts = max(0, meta_shorts - len(shorts_activos))

    if faltan_shorts > 0:
        fechas_shorts = calcular_proximas_fechas_shorts(ahora_local, faltan_shorts, items)
        # Tomar temas del catálogo que no estén usados
        candidatos = [c for c in CATALOGO_INICIAL_SHORTS if normalizar(c["tema"]) not in usados]
        idx = 0
        for f in fechas_shorts:
            if idx < len(candidatos):
                tema_info = candidatos[idx]
            else:
                tema_info = {
                    "pilar": "dinero",
                    "tema": f"Estrategia de riqueza #{idx + 1}",
                    "angulo": "El patrón económico detrás de los grandes patrimonios"
                }
            nuevo_item = {
                "id": f"short_{f.strftime('%Y%m%d')}_{re.sub(r'[^a-z0-9]+', '-', normalizar(tema_info['tema']))[:30]}",
                "tipo": "short",
                "pilar": tema_info["pilar"],
                "tema": tema_info["tema"],
                "angulo": tema_info["angulo"],
                "fecha_programada_local": f.strftime("%Y-%m-%d %H:%M"),
                "fecha_programada_utc": f.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "archivo_mp4": None,
                "archivo_miniatura": None,
                "estado_produccion": "pendiente",
                "estado_render": "pendiente",
                "estado_calidad": "pendiente",
                "estado_subida": "pendiente",
                "youtube_id": None,
                "youtube_url": None,
                "error": None,
                "creado_en": ahora_local.isoformat()
            }
            items.append(nuevo_item)
            usados.add(normalizar(tema_info["tema"]))
            idx += 1

    # 2. Evaluar Largos
    largos_activos = [it for it in items if it["tipo"] == "largo" and it["estado_subida"] != "publicado"]
    faltan_largos = max(0, meta_largos - len(largos_activos))

    if faltan_largos > 0:
        fechas_largos = calcular_proximas_fechas_largos(ahora_local, faltan_largos, items)
        candidatos_l = [c for c in CATALOGO_INICIAL_LARGOS if normalizar(c["tema"]) not in usados]
        idx = 0
        for f in fechas_largos:
            if idx < len(candidatos_l):
                tema_info = candidatos_l[idx]
            else:
                tema_info = {
                    "pilar": "filosofia",
                    "tema": f"Grandes ideas que cambiaron el mundo #{idx + 1}",
                    "angulo": "El impacto trascendental del pensamiento en la historia"
                }
            nuevo_item = {
                "id": f"largo_{f.strftime('%Y%m%d')}_{re.sub(r'[^a-z0-9]+', '-', normalizar(tema_info['tema']))[:30]}",
                "tipo": "largo",
                "pilar": tema_info["pilar"],
                "tema": tema_info["tema"],
                "angulo": tema_info["angulo"],
                "fecha_programada_local": f.strftime("%Y-%m-%d %H:%M"),
                "fecha_programada_utc": f.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "archivo_mp4": None,
                "archivo_miniatura": None,
                "estado_produccion": "pendiente",
                "estado_render": "pendiente",
                "estado_calidad": "pendiente",
                "estado_subida": "pendiente",
                "youtube_id": None,
                "youtube_url": None,
                "error": None,
                "creado_en": ahora_local.isoformat()
            }
            items.append(nuevo_item)
            usados.add(normalizar(tema_info["tema"]))
            idx += 1

    # Ordenar por fecha programada
    items.sort(key=lambda x: x["fecha_programada_local"])
    cal["items"] = items
    cal["ultima_actualizacion"] = ahora_local.isoformat()
    guardar_calendario(cal)
    return cal


def actualizar_item(item_id, cambios):
    cal = cargar_calendario()
    for item in cal.get("items", []):
        if item["id"] == item_id:
            item.update(cambios)
            item["actualizado_en"] = dt.datetime.now(ZONA).isoformat()
            guardar_calendario(cal)
            return item
    return None


def obtener_pendientes(tipo=None):
    cal = cargar_calendario()
    ahora = dt.datetime.now(dt.timezone.utc)
    vencido_proceso = ahora - dt.timedelta(minutes=max(30, int(os.getenv("FABRICA_PROCESO_EXPIRADO_MIN", "120"))))
    pendientes = []
    for it in cal.get("items", []):
        if tipo is not None and it.get("tipo") != tipo:
            continue
        if it.get("youtube_id") or it.get("estado_subida") in ("programado", "publicado"):
            continue
        estado = it.get("estado_produccion", "pendiente")
        if estado in ("pendiente", "investigado", "guion_aprobado"):
            pendientes.append(it)
        elif estado in ("error", "error_reintentable"):
            reintentar = it.get("reintentar_en")
            if not reintentar:
                pendientes.append(it)  # compatibilidad con errores previos al contador
            else:
                try:
                    if dt.datetime.fromisoformat(reintentar.replace("Z", "+00:00")) <= ahora:
                        pendientes.append(it)
                except (ValueError, TypeError):
                    pendientes.append(it)
        elif estado == "en_proceso":
            desde = it.get("en_proceso_desde")
            try:
                iniciado = dt.datetime.fromisoformat(desde.replace("Z", "+00:00")) if desde else None
                if iniciado is None or iniciado <= vencido_proceso:
                    pendientes.append(it)
            except (ValueError, TypeError):
                pendientes.append(it)
        # error_permanente, producido y revisión manual nunca vuelven a la cola solos.
    return sorted(pendientes, key=lambda it: it.get("fecha_programada_local", ""))


def imprimir_resumen():
    cal = cargar_calendario()
    items = cal.get("items", [])
    if not items:
        print("\nEl calendario está vacío. Ejecuta: python calendario.py --inicializar\n")
        return

    shorts = [i for i in items if i["tipo"] == "short"]
    largos = [i for i in items if i["tipo"] == "largo"]

    shorts_prod = sum(1 for i in shorts if i["estado_produccion"] == "producido")
    largos_prod = sum(1 for i in largos if i["estado_produccion"] == "producido")
    prog_yt = sum(1 for i in items if i.get("youtube_id"))

    print("\n" + "=" * 80)
    print("CALENDARIO DE PRODUCCIÓN Y PUBLICACIÓN · ALESSANDRO")
    print(f"Zona horaria: {ZONA} | Hora actual: {dt.datetime.now(ZONA):%Y-%m-%d %H:%M}")
    print("=" * 80)
    print(f"Reserva Shorts : {len(shorts)} en calendario ({shorts_prod} producidos, {len(shorts) - shorts_prod} pendientes)")
    print(f"Reserva Largos : {len(largos)} en calendario ({largos_prod} producidos, {len(largos) - largos_prod} pendientes)")
    print(f"Programados YT : {prog_yt} videos con fecha oficial en YouTube")
    print("-" * 80)
    print(f"{'TIPO':<6} | {'FECHA PROGRAMADA':<16} | {'ESTADO':<10} | {'PILAR':<10} | {'TEMA'}")
    print("-" * 80)

    for it in items:
        estado = it["estado_produccion"]
        if it.get("youtube_id"):
            estado = "YOUTUBE"
        elif it["estado_produccion"] == "producido":
            estado = "LISTO"
        print(f"{it['tipo'].upper():<6} | {it['fecha_programada_local']:<16} | {estado:<10} | {it['pilar'][:10]:<10} | {it['tema'][:32]}")

    print("=" * 80 + "\n")


def main():
    ap = argparse.ArgumentParser(description="Calendario de producción y publicación para ALESSANDRO")
    ap.add_argument("--resumen", action="store_true", help="Muestra el resumen general del calendario")
    ap.add_argument("--inicializar", action="store_true", help="Garantiza la reserva de 14 Shorts y 2 Largos")
    args = ap.parse_args()

    if args.inicializar:
        cal = inicializar_reserva()
        print(f"Calendario inicializado con {len(cal['items'])} posiciones programadas.")
        imprimir_resumen()
    else:
        imprimir_resumen()


if __name__ == "__main__":
    main()
