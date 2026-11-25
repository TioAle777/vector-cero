"""Localizadores seguros de FFmpeg para instalaciones ya presentes en Windows."""
from __future__ import annotations

import os
import shutil
from pathlib import Path


def _directorios() -> list[Path]:
    roots: list[Path] = []
    configured = os.getenv("ALESSANDRO_FFMPEG_BIN") or os.getenv("FFMPEG_BIN")
    if configured:
        roots.append(Path(configured).expanduser())
    local = Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    winget = local / "Microsoft" / "WinGet" / "Packages" / "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe"
    roots.extend(winget.glob("ffmpeg-*full_build*/bin"))
    roots.extend((Path(r"C:\ffmpeg\bin"), Path(r"C:\Program Files\ffmpeg\bin")))
    return list(dict.fromkeys(p for p in roots if p.is_dir()))


def binario(nombre: str) -> str:
    """Devuelve la ruta absoluta a un ejecutable FFmpeg/FFprobe local y ya instalado."""
    if nombre not in {"ffmpeg", "ffprobe"}:
        raise ValueError(f"Ejecutable de medios no permitido: {nombre}")
    encontrado = shutil.which(nombre) or shutil.which(nombre + ".exe")
    if encontrado:
        return encontrado
    for directorio in _directorios():
        for sufijo in (".exe", ""):
            candidato = directorio / (nombre + sufijo)
            if candidato.is_file():
                return str(candidato)
    raise FileNotFoundError(
        f"No se encontró {nombre}.exe. Instala FFmpeg desde una fuente confiable o configura "
        "ALESSANDRO_FFMPEG_BIN con la carpeta bin de una instalación existente."
    )


def disponibles() -> dict[str, str]:
    """Devuelve rutas verificadas para ambos componentes."""
    return {nombre: binario(nombre) for nombre in ("ffmpeg", "ffprobe")}


def chromium_binario() -> str | None:
    """Encuentra Chromium de Playwright ya instalado, sin descargar un navegador nuevo."""
    configured = os.getenv("ALESSANDRO_CHROMIUM_BIN") or os.getenv("CHROME_BIN")
    if configured and Path(configured).is_file():
        return configured
    local = Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    browsers = local / "ms-playwright"
    candidates = list(browsers.glob("chromium-*/chrome-win64/chrome.exe"))
    candidates.extend(browsers.glob("chromium-*/chrome-win/chrome.exe"))
    found = shutil.which("chrome.exe") or shutil.which("chrome")
    if found:
        candidates.append(Path(found))
    existing = [p for p in candidates if p.is_file()]
    return str(max(existing, key=lambda p: p.stat().st_mtime)) if existing else None
