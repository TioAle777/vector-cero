"""Cliente Gemini con reintentos acotados, circuito por modelo y estado local.

El estado solo conserva códigos de error y ventanas de disponibilidad; nunca prompts,
respuestas ni claves. Si TODOS los modelos Gemini están saturados (429/5xx) y hay claves opcionales
OPENROUTER_API_KEY o GROQ_API_KEY, se prueba un respaldo gratuito (modelos :free de OpenRouter y Groq);
sin esas claves el comportamiento es exactamente el de siempre.
"""
from __future__ import annotations

import json
import inspect
import os
import random
import re
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

RAIZ = Path(__file__).parent
load_dotenv(RAIZ / ".env")
try:
    if (Path.home() / ".env").is_file():
        load_dotenv(Path.home() / ".env")
except Exception:
    pass
load_dotenv()

MODELOS = list(dict.fromkeys([
    os.getenv("GEMINI_MODELO", "gemini-3.8-flash").strip(),
    *[m.strip() for m in os.getenv("GEMINI_RESPALDO", "gemini-3.5-flash").split(",") if m.strip()],
]))
REINTENTABLES = {429, 500, 502, 503, 504}
MAX_INTENTOS = max(1, int(os.getenv("GEMINI_MAX_INTENTOS", "2")))
BACKOFF_BASE = max(0.1, float(os.getenv("GEMINI_BACKOFF_BASE", "1.5")))
BACKOFF_MAX = max(BACKOFF_BASE, float(os.getenv("GEMINI_BACKOFF_MAX", "30")))
ESPERA_INLINE_MAX = max(0.0, float(os.getenv("GEMINI_ESPERA_INLINE_MAX", "8")))
JITTER_MAX = max(0.0, float(os.getenv("GEMINI_JITTER_MAX", "0.8")))
ESTADO_PATH = RAIZ / "salida" / ".gemini_availability.json"
# Tope de llamadas a generar() por video (crear_video pone llamadas = 0 al empezar); 0 = sin tope.
TOPE = max(0, int(os.getenv("GEMINI_TOPE_VIDEO", "4")))
llamadas = 0
# Respaldo gratuito (API compatible con OpenAI, solo urllib): únicamente modelos sin coste.
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODELOS = ("nvidia/nemotron-3.5-lightning:free", "nvidia/nemotron-3-ultra-550b-a55b:free",
                      "google/gemma-4-31b-it:free", "openrouter/free")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODELO = "llama-3.3-70b-versatile"
AVISO_API_KEY = """
========================================================================
[ALESSANDRO] Falta configurar GEMINI_API_KEY en el archivo .env.
========================================================================
"""

_cliente = None
_lock = threading.RLock()


class SinCuota(RuntimeError):
    """No hay un modelo configurado disponible antes del siguiente reintento."""

    def __init__(self, mensaje, retry_at=None):
        super().__init__(mensaje)
        self.retry_at = retry_at


def _get_cliente():
    global _cliente
    if _cliente is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key or key.strip() == "pega_aqui_tu_clave_de_gemini":
            print(AVISO_API_KEY, flush=True)
            raise RuntimeError("Falta GEMINI_API_KEY; no se realizó ninguna solicitud.")
        _cliente = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=1),
                timeout=int(float(os.getenv("GEMINI_TIMEOUT_S", "90")) * 1000),
            ),
        )
    return _cliente


def _leer_estado():
    try:
        data = json.loads(ESTADO_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and isinstance(data.get("modelos"), dict) else {"modelos": {}}
    except (OSError, ValueError, TypeError):
        return {"version": 1, "modelos": {}}


def _guardar_estado(data):
    ESTADO_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=ESTADO_PATH.parent,
                                         prefix=".gemini-state-", suffix=".tmp", delete=False) as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
            tmp = Path(f.name)
        tmp.replace(ESTADO_PATH)
    finally:
        if tmp and tmp.exists():
            tmp.unlink(missing_ok=True)


def _clave(modelo, buscar):
    return f"{modelo}|search={int(bool(buscar))}"


def _disponible(modelo, buscar, ahora=None):
    ahora = ahora or time.time()
    with _lock:
        registro = _leer_estado()["modelos"].get(_clave(modelo, buscar), {})
    hasta = registro.get("no_antes_de")
    try:
        return not hasta or datetime.fromisoformat(hasta).timestamp() <= ahora
    except (TypeError, ValueError, OverflowError):
        return True


def _marcar(modelo, buscar, codigo, motivo, espera=0, permanente=False):
    clave = _clave(modelo, buscar)
    ahora = datetime.now(timezone.utc)
    with _lock:
        data = _leer_estado()
        if permanente:
            hasta = "9999-12-31T23:59:59+00:00"
        elif espera > 0:
            hasta = (ahora + timedelta(seconds=espera)).isoformat()
        else:
            hasta = None
        data["version"] = 1
        data["actualizado_en"] = ahora.isoformat()
        data["modelos"][clave] = {
            "codigo": codigo,
            "motivo": str(motivo)[:240],
            "ocurrido_en": ahora.isoformat(),
            "no_antes_de": hasta,
        }
        _guardar_estado(data)


def _limpiar(modelo, buscar):
    with _lock:
        data = _leer_estado()
        data["modelos"].pop(_clave(modelo, buscar), None)
        data["actualizado_en"] = datetime.now(timezone.utc).isoformat()
        _guardar_estado(data)


def _status(error):
    for valor in (getattr(error, "code", None), getattr(error, "status", None), getattr(error, "status_code", None),
                  getattr(getattr(error, "response", None), "status_code", None)):
        try:
            if valor is not None:
                return int(valor)
        except (TypeError, ValueError):
            return {"RESOURCE_EXHAUSTED": 429, "UNAVAILABLE": 503, "INTERNAL": 500,
                    "INVALID_ARGUMENT": 400, "UNAUTHENTICATED": 401, "PERMISSION_DENIED": 403,
                    "NOT_FOUND": 404}.get(str(valor).upper())
    return None


def _retry_after(error):
    headers = getattr(getattr(error, "response", None), "headers", None) or getattr(error, "headers", None)
    if headers:
        try:
            raw = headers.get("Retry-After") or headers.get("retry-after")
            if raw:
                try:
                    return max(0.0, float(raw))
                except ValueError:
                    when = parsedate_to_datetime(raw)
                    if when.tzinfo is None:
                        when = when.replace(tzinfo=timezone.utc)
                    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())
        except (TypeError, ValueError, OverflowError):
            pass
    body = str(error)
    match = re.search(r"(?:retry(?:\s+after|\s+in|Delay)|Please retry in)[^\d]{0,30}(\d+(?:\.\d+)?)\s*(s|sec|seconds)?", body, re.I)
    if match:
        return max(0.0, float(match.group(1)))
    return None


def _espera(error, intento, modelo, buscar):
    provista = _retry_after(error)
    base = min(BACKOFF_MAX, BACKOFF_BASE * (2 ** intento))
    # Retry-After es un mínimo. El jitter solo se suma para dispersar reintentos concurrentes.
    pausa = (provista if provista is not None else base) + random.uniform(0, JITTER_MAX)
    _marcar(modelo, buscar, _status(error), "fallo temporal", pausa)
    return pausa


def _fuentes(resp):
    meta = resp.candidates[0].grounding_metadata if resp.candidates else None
    return [{"titulo": c.web.title, "url": c.web.uri} for c in (meta.grounding_chunks or []) if c.web] if meta else []


def _respaldo_gratis(prompt, temperatura, origen):
    """(texto, [], 'proveedor:modelo') del primer respaldo gratuito que responda; None si no hay claves o todos fallan."""
    rutas = []
    if os.getenv("OPENROUTER_API_KEY", "").strip():
        rutas += [("openrouter", OPENROUTER_URL, os.environ["OPENROUTER_API_KEY"].strip(), m) for m in OPENROUTER_MODELOS]
    if os.getenv("GROQ_API_KEY", "").strip():
        rutas.append(("groq", GROQ_URL, os.environ["GROQ_API_KEY"].strip(), GROQ_MODELO))
    for proveedor, url, clave, modelo in rutas:
        cuerpo = json.dumps({"model": modelo, "temperature": temperatura,
                             "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")
        peticion = urllib.request.Request(url, data=cuerpo, method="POST", headers={
            "Authorization": f"Bearer {clave}", "Content-Type": "application/json",
            "User-Agent": "python-client/1.0"})  # el UA por defecto de urllib lo bloquea Cloudflare (Groq)
        try:
            with urllib.request.urlopen(peticion, timeout=float(os.getenv("GEMINI_TIMEOUT_S", "90"))) as r:
                texto = json.load(r)["choices"][0]["message"]["content"] or ""
        except urllib.error.HTTPError as e:
            print(f"  [{origen}][{proveedor}:{modelo}] HTTP {e.code}; pruebo el siguiente respaldo gratuito.", flush=True)
            continue
        except (OSError, ValueError, KeyError, IndexError, TypeError) as e:  # red, timeout o JSON inesperado
            print(f"  [{origen}][{proveedor}:{modelo}] {type(e).__name__}; pruebo el siguiente respaldo gratuito.", flush=True)
            continue
        texto = re.sub(r"<think>.*?</think>", "", texto, flags=re.S).strip()  # modelos razonadores
        if texto:
            print(f"  [{origen}] Gemini saturado: responde el respaldo gratuito {proveedor}:{modelo}.", flush=True)
            return texto, [], f"{proveedor}:{modelo}"
    return None


def generar(prompt, buscar=False, json_mode=False, temperatura=0.6, modelos=None, pausas=None):
    """Devuelve (texto, fuentes, modelo); los reintentos son acotados y observables."""
    global llamadas
    origen = inspect.currentframe().f_back.f_globals.get("__name__", "desconocido")
    if TOPE and llamadas >= TOPE:  # freno duro: ningún bucle de reescritura puede quemar la cuota
        raise SinCuota(f"Módulo={origen}; tope de {TOPE} llamadas a Gemini por video alcanzado (GEMINI_TOPE_VIDEO).")
    llamadas += 1
    cliente = _get_cliente()
    config = types.GenerateContentConfig(
        temperature=temperatura,
        tools=[types.Tool(google_search=types.GoogleSearch())] if buscar else None,
        response_mime_type="application/json" if json_mode and not buscar else None,
    )
    candidatos = list(dict.fromkeys(m for m in (modelos or MODELOS) if m))
    if not candidatos:
        raise SinCuota("No hay modelos Gemini configurados.")
    ahora = time.time()
    vivos = [m for m in candidatos if _disponible(m, buscar, ahora)]
    bloqueados = [m for m in candidatos if m not in vivos]
    ultimo = None
    saturado = False  # algún modelo respondió 429/5xx en esta llamada
    reintentar_en = []
    for modelo in vivos:
        for intento in range(MAX_INTENTOS):
            try:
                resp = cliente.models.generate_content(model=modelo, contents=prompt, config=config)
                if not resp.text:
                    raise RuntimeError("Gemini devolvió una respuesta vacía")
                _limpiar(modelo, buscar)
                return resp.text, _fuentes(resp), modelo
            except errors.APIError as e:
                ultimo = e
                codigo = _status(e)
                if codigo in REINTENTABLES:
                    saturado = True
                    pausa = _espera(e, intento, modelo, buscar)
                    reintentar_en.append(time.time() + pausa)
                    if intento + 1 < MAX_INTENTOS and pausa <= ESPERA_INLINE_MAX:
                        time.sleep(pausa)
                        continue
                    print(f"  [{origen}][{modelo}] HTTP {codigo}: circuito abierto; reintento diferido.", flush=True)
                    break
                # No se repite en esta llamada; autenticación/modelos se vuelven a comprobar tras 15 min.
                _marcar(modelo, buscar, codigo, "error no reintentable",
                        espera=900 if codigo in (401, 403, 404) else 0)
                print(f"  [{origen}][{modelo}] HTTP {codigo or '?'}: error no reintentable; no se repite.", flush=True)
                break
            except (TimeoutError, ConnectionError, OSError) as e:
                ultimo = e
                pausa = _espera(e, intento, modelo, buscar)
                reintentar_en.append(time.time() + pausa)
                if intento + 1 < MAX_INTENTOS and pausa <= ESPERA_INLINE_MAX:
                    time.sleep(pausa)
                    continue
                print(f"  [{origen}][{modelo}] {type(e).__name__}: fallo de red; reintento diferido.", flush=True)
                break
            except Exception as e:
                # No ocultar errores de programación ni volver a gastar cuota en ellos.
                raise
    # Todos saturados (429/5xx ahora, o en circuito abierto por uno anterior): respaldo gratuito si hay claves.
    # Sin búsqueda: los respaldos no tienen grounding de Google.
    if not buscar and (saturado or not vivos):
        respaldo = _respaldo_gratis(prompt, temperatura, origen)
        if respaldo:
            return respaldo
    for modelo in bloqueados:
        with _lock:
            record = _leer_estado()["modelos"].get(_clave(modelo, buscar), {})
        hasta = record.get("no_antes_de")
        if hasta and not hasta.startswith("9999-"):
            try:
                reintentar_en.append(datetime.fromisoformat(hasta).timestamp())
            except ValueError:
                pass
    proximo = min(reintentar_en) if reintentar_en else None
    reintento_texto = datetime.fromtimestamp(proximo, timezone.utc).isoformat() if proximo else "no determinado"
    codigo = _status(ultimo) if ultimo is not None else None
    raise SinCuota(
        f"Módulo={origen}; ningún modelo configurado respondió ({'con' if buscar else 'sin'} búsqueda); "
        f"último código={codigo or type(ultimo).__name__ if ultimo else 'modelos en circuito abierto'}; "
        f"reintento estimado UTC={reintento_texto}.",
        retry_at=reintento_texto if proximo else None,
    )


def extraer_json(texto):
    """Extrae el primer objeto o lista JSON, incluso dentro de un bloque Markdown."""
    texto = re.sub(r"```(?:json)?", "", texto, flags=re.I)
    ini = min((i for i in (texto.find("{"), texto.find("[")) if i >= 0), default=-1)
    if ini < 0:
        raise ValueError(f"La respuesta no contiene JSON: {texto[:300]}")
    return json.JSONDecoder().raw_decode(texto[ini:])[0]


def estado_modelos():
    """Devuelve disponibilidad local sin realizar llamadas de prueba."""
    data = _leer_estado()
    ahora = datetime.now(timezone.utc)
    salida = []
    for modelo in MODELOS:
        for buscar in (False, True):
            clave = _clave(modelo, buscar)
            registro = data["modelos"].get(clave, {})
            hasta = registro.get("no_antes_de")
            bloqueado = bool(hasta and (hasta.startswith("9999-") or
                               (datetime.fromisoformat(hasta).astimezone(timezone.utc) > ahora)))
            salida.append({"modelo": modelo, "buscar": buscar, "disponible_local": not bloqueado,
                           "codigo": registro.get("codigo"), "no_antes_de": hasta})
    return salida


def verificar():
    """Inspecciona disponibilidad almacenada; no hace llamadas Gemini de prueba."""
    for r in estado_modelos():
        detalle = f"; reintento desde {r['no_antes_de']}" if r["no_antes_de"] else ""
        print(f"{r['modelo']} ({'Search' if r['buscar'] else 'texto'}): "
              f"{'disponibilidad no bloqueada localmente' if r['disponible_local'] else 'en circuito abierto'}{detalle}")


if __name__ == "__main__":
    verificar()
