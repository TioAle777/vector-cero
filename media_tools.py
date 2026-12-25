"""Localizadores seguros de FFmpeg y Chromium para Windows local y Linux (ubuntu-latest)."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def _directorios() -> list[Path]:
    roots: list[Path] = []
    configured = os.getenv("ALESSANDRO_FFMPEG_BIN") or os.getenv("FFMPEG_BIN")
    if configured:
        roots.append(Path(configured).expanduser())
    if os.name == "nt":
        local = Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        winget = local / "Microsoft" / "WinGet" / "Packages" / "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe"
        roots.extend(winget.glob("ffmpeg-*full_build*/bin"))
        roots.extend((Path(r"C:\ffmpeg\bin"), Path(r"C:\Program Files\ffmpeg\bin")))
    else:
        roots.extend((Path("/usr/bin"), Path("/usr/local/bin")))
    return list(dict.fromkeys(p for p in roots if p.is_dir()))


def binario(nombre: str) -> str:
    """Devuelve la ruta absoluta a un ejecutable FFmpeg/FFprobe local y ya instalado."""
    if nombre not in {"ffmpeg", "ffprobe"}:
        raise ValueError(f"Ejecutable de medios no permitido: {nombre}")
    encontrado = shutil.which(nombre) or (shutil.which(nombre + ".exe") if os.name == "nt" else None)
    if encontrado:
        return encontrado
    sufijos = (".exe", "") if os.name == "nt" else ("",)
    for directorio in _directorios():
        for sufijo in sufijos:
            candidato = directorio / (nombre + sufijo)
            if candidato.is_file():
                return str(candidato)
    ext = ".exe" if os.name == "nt" else ""
    raise FileNotFoundError(
        f"No se encontró {nombre}{ext}. Instala FFmpeg desde una fuente confiable o configura "
        "ALESSANDRO_FFMPEG_BIN con la carpeta bin de una instalación existente."
    )


def disponibles() -> dict[str, str]:
    """Devuelve rutas verificadas para ambos componentes."""
    return {nombre: binario(nombre) for nombre in ("ffmpeg", "ffprobe")}


def chromium_binario() -> str | None:
    """Encuentra Chromium de Playwright ya instalado en Windows o Linux, sin descargar uno nuevo."""
    configured = os.getenv("ALESSANDRO_CHROMIUM_BIN") or os.getenv("CHROME_BIN")
    if configured and Path(configured).is_file():
        return configured

    candidates: list[Path] = []
    pw_path = os.getenv("PLAYWRIGHT_BROWSERS_PATH")
    if os.name == "nt":
        local = Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        browsers = Path(pw_path).expanduser() if pw_path and pw_path != "0" else (local / "ms-playwright")
        candidates.extend(browsers.glob("chromium-*/chrome-win64/chrome.exe"))
        candidates.extend(browsers.glob("chromium-*/chrome-win/chrome.exe"))
        candidates.extend(browsers.glob("chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"))
        which_names = ("chrome.exe", "chrome")
    else:
        browsers = Path(pw_path).expanduser() if pw_path and pw_path != "0" else (Path.home() / ".cache" / "ms-playwright")
        candidates.extend(browsers.glob("chromium-*/chrome-linux*/chrome"))
        candidates.extend(browsers.glob("chromium_headless_shell-*/chrome-headless-shell-linux*/chrome-headless-shell"))
        which_names = ("chromium", "chromium-browser", "google-chrome", "chrome")

    for exe in which_names:
        found = shutil.which(exe)
        if found:
            candidates.append(Path(found))

    existing = [p for p in candidates if p.is_file()]
    return str(max(existing, key=lambda p: p.stat().st_mtime)) if existing else None


def chromium_args(extra: list[str] | tuple[str, ...] | None = None, platform: str | None = None) -> list[str]:
    """Devuelve flags seguros para Chromium en Windows local y ubuntu-latest."""
    plat = (platform or sys.platform).lower()
    args = [
        "--disable-gpu-vsync",
        "--force-color-profile=srgb",
        "--disable-background-timer-throttling",
        "--disable-renderer-backgrounding",
        "--disable-backgrounding-occluded-windows",
        "--mute-audio",
    ]
    if os.getenv("ALESSANDRO_CHROMIUM_GPU", "").strip() != "1":
        args.append("--disable-gpu")
    if plat.startswith("linux"):
        args.extend(["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"])
    if extra:
        args.extend(extra)
    return list(dict.fromkeys(args))
