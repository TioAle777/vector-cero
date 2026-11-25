"""Preflight local, de solo lectura; no contacta Gemini ni YouTube."""
import json
import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

ROOT = Path(__file__).resolve().parent
BACKUP = ROOT / "_backup_alessandro20_pre_final_20261125_v2" / "calendario.json"


def _ids(path: Path) -> dict[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(item.get("id")): str(item.get("youtube_id"))
            for item in data.get("items", []) if item.get("youtube_id")}


def main() -> int:
    load_dotenv(ROOT / ".env")
    env = dotenv_values(ROOT / ".env")
    expected = {
        "YOUTUBE_TOKEN": "token_alessandro.json",
        "ZONA_HORARIA": "America/Bogota",
        "HORA_PUBLICACION": "19:00",
        "HORA_LARGO": "18:00",
    }
    bad = [key for key, value in expected.items() if env.get(key) != value]
    if str(env.get("PUBLICAR_YOUTUBE", "")).lower() != "true":
        bad.append("PUBLICAR_YOUTUBE")
    effective_token = os.getenv("YOUTUBE_TOKEN", "token.json")
    if effective_token != expected["YOUTUBE_TOKEN"]:
        bad.append("token efectivo no es token_alessandro.json")
    token = ROOT / effective_token
    if not token.is_file():
        bad.append("token_alessandro.json (ausente)")
    if not BACKUP.is_file():
        bad.append("respaldo verificado de calendario (ausente)")
    elif (ROOT / "calendario.json").is_file() and _ids(BACKUP) != _ids(ROOT / "calendario.json"):
        bad.append("IDs de YouTube cambiaron respecto al respaldo")
    if bad:
        print("PREFLIGHT FAIL: " + ", ".join(bad))
        return 1
    print("PREFLIGHT OK: canal/token seleccionado, horarios y IDs protegidos verificados.")
    print("No se consultó facturación Gemini; el modo solo-publicaciones no invoca Gemini.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
