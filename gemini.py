"""Cliente Gemini con respaldo automático entre modelos y esperas ante saturación (429/503).

python gemini.py  -> verifica qué modelos tiene activos tu GEMINI_API_KEY (texto y Google Search)
"""
import json
import os
import re
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()
# Cascada: primero el lite (barato y rápido); si está saturado o sin cuota, los siguientes.
MODELOS = list(dict.fromkeys([os.getenv("GEMINI_MODELO", "gemini-3.5-flash-lite"), os.getenv("GEMINI_MODELO_LITE", "gemini-3.8-flash"),
                              *filter(None, os.getenv("GEMINI_RESPALDO", "gemini-3.7-flash,gemini-3.1-flash-lite").split(","))]))
ESPERAS = (10, 30, 60)  # segundos entre reintentos del mismo modelo antes de pasar al siguiente
REINTENTABLES = {429, 500, 502, 503, 504}

# Reintentos los gestionamos nosotros: el SDK por defecto se queda minutos colgado en cada 429.
_cliente = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                        http_options=types.HttpOptions(retry_options=types.HttpRetryOptions(attempts=1), timeout=120_000))
_caidos = set()  # (modelo, buscar) que fallaron todos sus reintentos en esta ejecución


class SinCuota(RuntimeError):
    """Todos los modelos rechazaron la petición (cuota agotada o servicio caído)."""


def _fuentes(resp):
    meta = resp.candidates[0].grounding_metadata if resp.candidates else None
    return [{"titulo": c.web.title, "url": c.web.uri} for c in (meta.grounding_chunks or []) if c.web] if meta else []


def generar(prompt, buscar=False, json_mode=False, temperatura=0.6, modelos=None, esperas=ESPERAS):
    """Devuelve (texto, fuentes, modelo). buscar=True activa Google Search Grounding."""
    config = types.GenerateContentConfig(
        temperature=temperatura,
        tools=[types.Tool(google_search=types.GoogleSearch())] if buscar else None,
        response_mime_type="application/json" if json_mode and not buscar else None,
    )
    ultimo = None
    candidatos = modelos or MODELOS
    # cortocircuito: un modelo que ya agotó sus reintentos en esta ejecución se salta (salvo que sea el único)
    vivos = [m for m in candidatos if (m, buscar) not in _caidos] or candidatos
    for modelo in vivos:
        _caidos.add((modelo, buscar))  # se retira si responde
        for espera in (*esperas, None):
            try:
                r = _cliente.models.generate_content(model=modelo, contents=prompt, config=config)
                if not r.text:
                    raise RuntimeError("respuesta vacía")
                _caidos.discard((modelo, buscar))
                return r.text, _fuentes(r), modelo
            except errors.APIError as e:
                ultimo = e
                if e.code not in REINTENTABLES or espera is None:
                    print(f"  [{modelo}] error {e.code}: paso al siguiente modelo")
                    break
                print(f"  [{modelo}] {e.code} saturado/cuota, espero {espera}s...")
                time.sleep(espera)
            except Exception as e:  # red caída, timeout, respuesta vacía
                ultimo = e
                if espera is None:
                    break
                print(f"  [{modelo}] {type(e).__name__}: {e}; reintento en {espera}s")
                time.sleep(espera)
    raise SinCuota(f"Ningún modelo Gemini respondió ({'con' if buscar else 'sin'} búsqueda): {ultimo}")


def extraer_json(texto):
    """Saca el primer valor JSON (objeto o lista) de una respuesta, con o sin ```json``` y texto alrededor."""
    texto = re.sub(r"```(?:json)?", "", texto)
    ini = min((i for i in (texto.find("{"), texto.find("[")) if i >= 0), default=-1)
    if ini < 0:
        raise ValueError(f"La respuesta no contiene JSON: {texto[:300]}")
    return json.JSONDecoder().raw_decode(texto[ini:])[0]


def verificar():
    disponibles = {m.name.removeprefix("models/") for m in _cliente.models.list()}
    for modelo in MODELOS:
        print(f"\n{modelo}: {'listado en tu cuenta' if modelo in disponibles else 'NO aparece en tu cuenta'}")
        for buscar in (False, True):
            try:
                texto, fuentes, _ = generar("Reply only: OK" if not buscar else "What is today's date? One short sentence.",
                                            buscar=buscar, modelos=[modelo])
                print(f"  {'Google Search' if buscar else 'texto'}: OK ({texto.strip()[:60]!r}, {len(fuentes)} fuentes)")
            except SinCuota as e:
                print(f"  {'Google Search' if buscar else 'texto'}: FALLA -> {str(e)[:160]}")


if __name__ == "__main__":
    verificar()
