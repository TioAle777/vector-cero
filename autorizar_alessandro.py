from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]

DESTINO = "UCTdd9F7WYb1yz8XLJazh-Dw"

flow = InstalledAppFlow.from_client_secrets_file(
    "client_secret.json", SCOPES
)

creds = flow.run_local_server(
    port=0,
    access_type="offline",
    prompt="consent"
)

yt = build("youtube", "v3", credentials=creds)
respuesta = yt.channels().list(
    part="snippet",
    mine=True
).execute()

canales = respuesta.get("items", [])

for canal in canales:
    print("Nombre:", canal["snippet"]["title"])
    print("ID:", canal["id"])

if any(c["id"] == DESTINO for c in canales):
    Path("token_alessandro.json").write_text(
        creds.to_json(), encoding="utf-8"
    )
    print("\nAUTORIZACIÓN CORRECTA")
    print("Token guardado: token_alessandro.json")
else:
    print("\nCANAL INCORRECTO. NO SE GUARDÓ EL TOKEN.")
