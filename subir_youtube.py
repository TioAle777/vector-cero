"""Subida y programación en YouTube de ALESSANDRO (Shorts 18:00 y largos 19:00, hora de Madrid).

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
    """Comprueba si existen credenciales de YouTube disponibles para subir videos."""
    return TOKEN.exists() or SECRETO.exists()


def credenciales(forzar=False):
    if not esta_autorizado():
        raise FileNotFoundError(f"Falta archivo de credenciales de YouTube: ni {TOKEN.name} ni {SECRETO.name} existen.")
    creds = None if forzar or not TOKEN.exists() else Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    elif not creds or not creds.valid:
        if EN_LA_NUBE:  # en GitHub Actions nadie puede iniciar sesión: fallar claro en vez de colgarse
            raise RuntimeError("token.json no válido en la nube: ejecuta en local 'python subir_youtube.py --autorizar' "
                               "y actualiza el secreto TOKEN_JSON")
        # access_type=offline + prompt=consent garantizan un refresh_token permanente
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRETO), SCOPES).run_local_server(
            port=0, access_type="offline", prompt="consent")
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return creds


def proxima_publicacion(ahora=None, hora=HORAS["short"], zona=ZONA, margen_min=15):
    """Próximo HH:MM en la zona dada con al menos `margen_min` de margen; se devuelve en UTC."""
    ahora = (ahora or dt.datetime.now(dt.timezone.utc)).astimezone(zona)
    h, m = map(int, hora.split(":"))
    cita = ahora.replace(hour=h, minute=m, second=0, microsecond=0)
    if cita - ahora < dt.timedelta(minutes=margen_min):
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


def lista_archivo(yt):
    """Id de la lista de reproducción oficial (por defecto 'ALESSANDRO · Documentales'); la crea si no existe."""
    pagina = None
    while True:
        r = yt.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=pagina).execute()
        for p in r.get("items", []):
            if p["snippet"]["title"] == LISTA:
                return p["id"]
        pagina = r.get("nextPageToken")
        if not pagina:
            break
    nueva = yt.playlists().insert(part="snippet,status", body={
        "snippet": {"title": LISTA, "defaultLanguage": "es",
                    "description": "Todos los documentales animados de ALESSANDRO: dinero, psicología, historia, sociedad y filosofía."},
        "status": {"privacyStatus": "public"}}).execute()
    print(f"  Lista creada: {LISTA}")
    return nueva["id"]


def autorizar():
    yt = build("youtube", "v3", credentials=credenciales(forzar=True))
    canal = yt.channels().list(part="snippet", mine=True).execute()["items"][0]["snippet"]["title"]
    print(f"Autorizado en el canal: {canal}\nLista: {LISTA} ({lista_archivo(yt)})\ntoken.json guardado en {TOKEN}")


def subir(video, meta=None, publicar_en=None):
    video = Path(video)
    meta_path = video.with_suffix(".json")
    meta = meta or json.loads(meta_path.read_text(encoding="utf-8"))
    cuando = publicar_en or proxima_publicacion(hora=HORAS.get(meta.get("modo"), HORAS["short"]))
    if not esta_autorizado():
        print(f"  [AVISO YOUTUBE] Sin credenciales configuradas (falta {TOKEN.name} o {SECRETO.name}).")
        print(f"  El video {video.name} queda preparado localmente con fecha programada {cuando.astimezone(ZONA):%Y-%m-%d %H:%M} ({ZONA}).")
        meta["programado_local"] = cuando.strftime("%Y-%m-%dT%H:%M:%SZ")
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        return None
    yt = build("youtube", "v3", credentials=credenciales())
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
    print(f"  Subido: https://youtu.be/{vid}  (público el {cuando.astimezone(ZONA):%Y-%m-%d %H:%M} hora de Madrid)")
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
        yt.playlistItems().insert(part="snippet", body={"snippet": {
            "playlistId": lista_archivo(yt), "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
        print(f"  Añadido a '{LISTA}'")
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
