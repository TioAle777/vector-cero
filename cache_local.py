"""Caché local de etapas válidas; archivos excluidos del repositorio dentro de salida/."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).parent
CACHE = RAIZ / "salida" / ".cache"
VERSION = 1


def clave(namespace: str, datos) -> str:
    payload = json.dumps(datos, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(f"{VERSION}:{namespace}:{payload}".encode("utf-8")).hexdigest()


def leer(namespace: str, datos, ttl_dias: int = 90):
    path = CACHE / namespace / f"{clave(namespace, datos)}.json"
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
        edad = time.time() - float(entry["guardado_epoch"])
        if entry.get("version") != VERSION or edad < 0 or edad > ttl_dias * 86400:
            return None
        return entry["valor"]
    except (OSError, ValueError, TypeError, KeyError):
        return None


def guardar(namespace: str, datos, valor):
    folder = CACHE / namespace
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{clave(namespace, datos)}.json"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=folder,
                                         prefix=".cache-", suffix=".tmp", delete=False) as f:
            json.dump({"version": VERSION, "guardado_epoch": time.time(), "valor": valor},
                      f, ensure_ascii=False, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
            tmp = Path(f.name)
        tmp.replace(path)
    finally:
        if tmp and tmp.exists():
            tmp.unlink(missing_ok=True)
    return path
