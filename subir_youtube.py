"""Subida y programación en YouTube de ALESSANDRO (Shorts 18:00 y largos 19:00, hora de Bogot?).

python subir_youtube.py --autorizar                         una sola vez: inicia sesión con la cuenta del canal y crea token.json
python subir_youtube.py salida/largo/2026-11-23_titulo.mp4    sube y programa (lee el .json de metadatos de al lado)
Cada video queda en español (es), categoría 27 (Educación) y dentro de la lista 'ALESSANDRO · Documentales'.
"""
import argparse
import datetime as dt
import json
import os
import time
from pathlib import Path
from zoneinfo import ZoneInfo

from autopiloto import DIAS_LARGO
from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

load_dotenv()
RAIZ = Path(__file__).parent
# youtube.upload para subir; youtube para listas de reproducción (playlists/playlistItems)
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"]
SECRETO = RAIZ / os.getenv("YOUTUBE_CLIENT_SECRET", "client_secret.json")
TOKEN = RAIZ / os.getenv("YOUTUBE_TOKEN", "token.json")
ZONA = ZoneInfo(os.getenv("ZONA_HORARIA", "America/Bogota"))
HORAS = {"short": os.getenv("HORA_PUBLICACION", "19:00"), "largo": os.getenv("HORA_LARGO", "18:00")}
LISTA = os.getenv("YOUTUBE_LISTA", "ALESSANDRO · Documentales")
EN_LA_NUBE = bool(os.getenv("GITHUB_ACTIONS"))


def esta_autorizado():
    """Comprueba si las subidas están autorizadas expresamente."""
    return TOKEN.exists() and os.getenv("PUBLICAR_YOUTUBE", "false").lower() == "true"

def credenciales(forzar=False):
    if not TOKEN.exists():
        raise FileNotFoundError(f"No existe el token autorizado: {TOKEN}")

    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)

    if creds.expired:
        if not creds.refresh_token:
            raise RuntimeError("El token expir? y no tiene refresh token. No se iniciar? otra autorizaci?n autom?ticamente.")
        creds.refresh(Request())

    if not creds.valid:
        raise RuntimeError("Las credenciales no son v?lidas. Se cancela la operaci?n.")

    # El token existente es material sensible y permanece intacto. La renovación vive en memoria.
    return creds

def proxima_publicacion(ahora=None, hora=None, zona=ZONA, margen_min=15, tipo="short"):
    """Próximo HH:MM en la zona dada con al menos `margen_min` de margen; se devuelve en UTC."""
    ahora = (ahora or dt.datetime.now(dt.timezone.utc)).astimezone(zona)
    hora = hora or HORAS.get(tipo, HORAS["short"])
    h, m = map(int, hora.split(":"))
    cita = ahora.replace(hour=h, minute=m, second=0, microsecond=0)
    if tipo == "largo":
        while cita.weekday() not in DIAS_LARGO or cita - ahora < dt.timedelta(minutes=margen_min):
            cita += dt.timedelta(days=1)
            cita = cita.replace(hour=h, minute=m, second=0, microsecond=0)
    elif cita - ahora < dt.timedelta(minutes=margen_min):
        # sumar un día en fecha local y reconstruir la hora: correcto también en cambios de horario de verano
        manana = (ahora + dt.timedelta(days=1)).date()
        cita = dt.datetime(manana.year, manana.month, manana.day, h, m, tzinfo=zona)
    return cita.astimezone(dt.timezone.utc)


def _limpio(texto, limite):
    return texto.replace("<", "").replace(">", "")[:limite]


def _etiquetas(tags, limite=480):  # YouTube admite 500 caracteres en total
    out, usados = [], 0
    for t in dict.fromkeys(_limpio(str(t), 100).strip() for t in tags):
        coste = len(t) + 2 + (2 if " " in t else 0)
        if t and usados + coste <= limite:
            out.append(t)
            usados += coste
    return out


CANAL_ID_ESPERADO = "UCTdd9F7WYb1yz8XLJazh-Dw"

def verificar_canal(yt):
    respuesta = yt.channels().list(part="id,snippet", mine=True).execute()
    canales = respuesta.get("items", [])

    if not canales:
        raise RuntimeError("Google no devolvi? ning?n canal autorizado. Operaci?n cancelada.")

    canal = canales[0]
    if canal["id"] != CANAL_ID_ESPERADO:
        raise RuntimeError(
            f"CANAL INCORRECTO: {canal['snippet']['title']} ({canal['id']}). "
            "Se cancela la operaci?n para proteger ALESSANDRO."
        )

    print(f"Canal verificado: {canal['snippet']['title']} ({canal['id']})")
    return canal

def lista_archivo(yt, crear_si_falta=True):
    """Id de la lista de reproducción oficial (por defecto 'ALESSANDRO · Documentales'); la crea si no existe."""
    pagina = None
    while True:
        r = yt.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=pagina).execute()
        for p in r.get("items", []):
            if p["snippet"]["title"] == LISTA:
                return p["id"]
        access_type="offline"
        if not pagina:
            break
    if not crear_si_falta:
        return None
    nueva = yt.playlists().insert(part="snippet,status", body={
        "snippet": {"title": LISTA, "defaultLanguage": "es",
                    "description": "Todos los documentales animados de ALESSANDRO: dinero, psicología, historia, sociedad y filosofía."},
        "status": {"privacyStatus": "public"}}).execute()
    print(f"  Lista creada: {LISTA}")
    return nueva["id"]



def autorizar():
    """Inicia OAuth nuevo y guarda el token solo si coincide el canal esperado."""
    if not SECRETO.exists():
        raise FileNotFoundError(f"No se encuentra el cliente OAuth: {SECRETO}")

    print(f"Iniciando autorización para el token: {TOKEN.name}")

    flow = InstalledAppFlow.from_client_secrets_file(
        str(SECRETO),
        SCOPES
    )

    creds = flow.run_local_server(
        port=0,
        prompt="consent",
       access_type="offline"
    )

    yt = build("youtube", "v3", credentials=creds)
    respuesta = yt.channels().list(
        part="snippet",
        mine=True
    ).execute()

    canales = respuesta.get("items", [])
    if not canales:
        raise RuntimeError("Google no devolvió ningún canal de YouTube.")

    canal = canales[0]
    canal_id = canal["id"]
    canal_nombre = canal["snippet"]["title"]

    esperado = "UCTdd9F7WYb1yz8XLJazh-Dw"

    if canal_id != esperado:
        raise RuntimeError(
            f"Canal incorrecto: {canal_nombre} ({canal_id}). "
            "No se guardó el token."
        )

    # Guardar únicamente después de verificar la identidad del canal.
    TOKEN.write_text(creds.to_json(), encoding="utf-8")

    print(f"Autorización correcta: {canal_nombre}")
    print(f"ID verificado: {canal_id}")
    print(f"Token guardado en: {TOKEN}")


def subir(video, meta=None, publicar_en=None, crear_lista_si_falta=True):
    if os.getenv("PUBLICAR_YOUTUBE", "false").lower() != "true":
        print("  [BLOQUEO DE SEGURIDAD] Publicación en YouTube desactivada.")
        return None
    video = Path(video)
    meta_path = video.with_suffix(".json")
    meta = meta or json.loads(meta_path.read_text(encoding="utf-8"))
    cuando = publicar_en or proxima_publicacion(tipo=meta.get("modo", "short"))
    if not esta_autorizado():
        print(f"  [AVISO YOUTUBE] Sin credenciales configuradas (falta {TOKEN.name} o {SECRETO.name}).")
        print(f"  El video {video.name} queda preparado localmente con fecha programada {cuando.astimezone(ZONA):%Y-%m-%d %H:%M} ({ZONA}).")
        meta["programado_local"] = cuando.strftime("%Y-%m-%dT%H:%M:%SZ")
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        return None
    yt = build("youtube", "v3", credentials=credenciales())
    verificar_canal(yt)
    body = {
        "snippet": {"title": _limpio(meta["titulo"], 100), "description": _limpio(meta["descripcion"], 5000),
                    "tags": _etiquetas(meta.get("etiquetas", [])), "categoryId": os.getenv("YOUTUBE_CATEGORIA", "27"),
                    "defaultLanguage": "es", "defaultAudioLanguage": "es"},
        "status": {"privacyStatus": "private", "publishAt": cuando.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "selfDeclaredMadeForKids": False, "embeddable": True},
    }
    peticion = yt.videos().insert(part="snippet,status", body=body,
                                  media_body=MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True))
    respuesta, fallos = None, 0
    while respuesta is None:
        try:
            estado, respuesta = peticion.next_chunk()
            if estado:
                print(f"  subiendo... {estado.progress() * 100:.0f}%")
        except HttpError as e:
            if e.resp.status not in (500, 502, 503, 504) or fallos >= 5:
                raise
            fallos += 1
            print(f"  error {e.resp.status}, reintento {fallos}/5")
            time.sleep(2 ** fallos)
    vid = respuesta["id"]
    print(f"  Subido: https://youtu.be/{vid}  (público el {cuando.astimezone(ZONA):%Y-%m-%d %H:%M} hora de Bogot?)")
    # a partir de aquí el video ya existe: lo que falle se avisa pero no se repite la subida
    from investigar import registrar  # importación tardía: --autorizar no necesita Gemini
    registrar(meta.get("modo", "short"), {"tema": meta.get("tema", meta["titulo"]), "hechos": meta.get("hechos", [])},
              meta["titulo"], vid)
    if meta.get("miniatura"):
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(meta["miniatura"])).execute()
            print("  Miniatura personalizada aplicada")
        except Exception as e:  # 403/400 si el canal no está verificado por teléfono: el video se publica igual
            codigo = getattr(getattr(e, "resp", None), "status", type(e).__name__)
            print(f"  AVISO: YouTube rechazó la miniatura ({codigo}); el video sigue programado con la miniatura automática. "
                  "Verifica el canal por teléfono en youtube.com/verify para activar miniaturas propias.")
    try:
        playlist_id = lista_archivo(yt, crear_si_falta=crear_lista_si_falta)
        if playlist_id:
            yt.playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
        print("  Playlist updated." if playlist_id else "  No existing playlist; left unchanged.")
    except HttpError as e:
        print(f"  AVISO: no se pudo añadir a la lista ({e.resp.status})")
    meta.update({"youtube_id": vid, "publicacion_utc": body["status"]["publishAt"]})
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return vid


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?")
    ap.add_argument("--autorizar", action="store_true", help="inicia sesión con la cuenta del canal y guarda token.json")
    a = ap.parse_args()
    if a.autorizar:
        autorizar()
    elif a.video:
        subir(a.video)
    else:
        ap.error("indica un video o --autorizar")
