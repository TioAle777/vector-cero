"""Orquestador: investigación verificada -> guion por escenas -> voz -> plan visual -> render 60 fps -> metadatos -> YouTube.

python crear_video.py --modo largo              genera sin subir (salida/largo/)
python crear_video.py --modo short --subir      genera y programa en YouTube
python crear_video.py --modo largo --tema "Presa de las Tres Gargantas"
"""
import argparse
import datetime as dt
import json
import re
import shutil
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import motor_cinematic as motor
import voz
from gemini import extraer_json, generar
from investigar import investigar, registrar

RAIZ = Path(__file__).parent
MADRID = ZoneInfo("Europe/Madrid")
CONFIG = {  # duración final admitida (s) y palabras iniciales (medido: ~1,75 palabras/s con cifras y pausas)
    "largo": {"dur": (60.0, 80.0), "palabras": 135},  # los modelos lite se quedan cortos: pedir de más
    "short": {"dur": (60.0, 65.0), "palabras": 106},
}
POSES = list(motor.observador.POSES)
OBJETOS = motor.OBJETOS

P_GUION = """Eres el guionista de "Vector Cero", canal español (es-ES) de mini-documentales animados estilo cinematográfico minimalista.
Escribe la narración de un video {formato} sobre «{tema}» (ángulo: {angulo}) de unas {n} palabras en total.
ESTILO: voz documental en español de España, frases cortas, tensión y curiosidad. SIN intro ni outro: nada de saludos,
"en este video", "suscríbete" ni despedidas. La primera frase es un gancho que plantea un misterio; la última cierra la idea con fuerza.
DATOS: usa SOLO estos hechos verificados (no añadas cifras, fechas ni nombres que no estén aquí; las cifras en dígitos, tal cual):
{hechos}
ESCENAS: divide la narración en fragmentos consecutivos (cada uno se verá 1,5-3 s en pantalla):
- las 3 primeras escenas de 3-5 palabras; el resto de 5-8 palabras. Entre {e_min} y {e_max} escenas.
- cada "texto" tiene sentido por sí mismo (una frase o cláusula completa): nunca cortes a mitad de sintagma ("Un gran gigante de").
- "clave": UNA palabra (o una cifra con su unidad) que aparezca literalmente en el "texto" de esa escena: un sustantivo o cifra con peso.
  Nunca adverbios, verbos auxiliares ni palabras vacías ("hoy", "siempre", "oficialmente", "necesarios").
- cifras al estilo de España: decimales con coma (27,4) y millares con punto (316.907).
- "tipo": "figura" (el Observador Marfil, humanoide sin rostro, actúa), "cifra" (número gigante), "mapa" (mapa topográfico con ruta),
  "esquema" (2-4 nodos conectados) u "objeto" (objeto vectorial grande). Alterna: "figura" como mucho en 1 de cada 3 escenas y nunca seguidas.
  Usa "cifra" cuando la clave sea un número.
- "escenario": uno de {escenarios}; nunca el mismo dos escenas seguidas.
- "pose" (si figura): uno de {poses}. "objeto" (si objeto): uno de {objetos}. "nodos" (si esquema): 2-4 rótulos de 1-2 palabras.
- "color": "amarillo" por defecto; "verde" solo para crecimiento/éxito, "rojo" solo para peligro/pérdida, "azul" solo para agua/frío.
- "etiqueta" opcional: rótulo técnico breve en mayúsculas (ej. "PANAMÁ · 1914"), solo en 2-4 escenas.
METADATOS: "titulo" (máx. 70 caracteres, intrigante y veraz, sin clickbait falso), "descripcion" (2-3 frases),
"etiquetas" (8-12), "miniatura": {{"texto": "2-4 palabras impactantes", "resaltar": "una de esas palabras",
"escenario": "...", "tipo": "objeto|figura", "objeto": "...", "pose": "..."}}.
Devuelve SOLO JSON: {{"titulo": "", "descripcion": "", "etiquetas": [], "miniatura": {{}},
"escenas": [{{"texto": "", "clave": "", "tipo": "", "escenario": "", "pose": "", "objeto": "", "nodos": [], "color": "amarillo", "etiqueta": ""}}]}}"""

P_REESCALAR = """Ajusta la narración de cada escena de este guion de Vector Cero al número EXACTO de palabras indicado.
Para alargar: explica qué significa el dato o añade otro hecho de la lista. Para acortar: quita relleno.
No inventes datos; usa solo estos hechos verificados:
{hechos}
Conserva cada "clave" dentro de su texto. Escenas:
{escenas}
Devuelve SOLO JSON: {{"textos": ["texto escena 1", "texto escena 2", ...]}} con exactamente {n} textos."""


def palabras(guion):
    return sum(len(e["texto"].split()) for e in guion["escenas"])


def _hechos(inv):
    return "\n".join(f"- {h['dato']}" for h in inv["hechos"])


def escribir_guion(inv, modo):
    n = CONFIG[modo]["palabras"]
    for intento in range(3):
        r, _, modelo = generar(P_GUION.format(
            formato="horizontal de 60-80 s" if modo == "largo" else "vertical (Short) de 60-65 s", tema=inv["tema"],
            angulo=inv.get("angulo", ""), n=n, hechos=_hechos(inv), e_min=n // 7, e_max=n // 5,
            escenarios=", ".join(motor.ESCENARIOS), poses=", ".join(POSES), objetos=", ".join(OBJETOS)),
            json_mode=True, temperatura=0.75)
        g = extraer_json(r)
        g["escenas"] = [e for e in g.get("escenas", []) if str(e.get("texto", "")).strip()]
        if g.get("titulo") and len(g["escenas"]) >= 12:
            print(f"  Guion: {len(g['escenas'])} escenas, {palabras(g)} palabras ({modelo})")
            return g
        print(f"  Guion incompleto (intento {intento + 1}), repito")
    raise RuntimeError("Gemini no devolvió un guion válido")


def reescalar(g, inv, n):
    """Lleva la narración a ~n palabras con objetivos por escena (los modelos lite ignoran un total global)."""
    actual = palabras(g)
    metas = [max(3, round(len(e["texto"].split()) * n / actual)) for e in g["escenas"]]
    lista = "\n".join(f"Escena {i + 1}: ahora {len(e['texto'].split())} palabras, DEBE tener {m} "
                      f"(clave «{e.get('clave', '')}»). Texto: {e['texto']}" for i, (m, e) in enumerate(zip(metas, g["escenas"])))
    r, _, _ = generar(P_REESCALAR.format(hechos=_hechos(inv), escenas=lista, n=len(metas)), json_mode=True, temperatura=0.4)
    nuevos = extraer_json(r)
    nuevos = nuevos.get("textos", []) if isinstance(nuevos, dict) else nuevos
    if len(nuevos) == len(g["escenas"]):
        for e, t in zip(g["escenas"], nuevos):
            if str(t).strip():
                e["texto"] = str(t).strip()
    print(f"  Reescalado: {actual} -> {palabras(g)} palabras (objetivo {n})")
    return g


def cifras_juntas(g):
    """'463 000' -> '463.000': un solo token para la voz, el cronometraje y la palabra clave (no se parte entre escenas)."""
    junta = lambda t: re.sub(r"(?<=\d)\.(?=\d{1,2}\b)", ",",  # decimal ingl\u00e9s 0.36 -> 0,36
                             re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d{3}\b)", ".", str(t)))
    for e in g["escenas"]:
        e["texto"], e["clave"] = junta(e["texto"]), junta(e.get("clave", ""))
    return g


def locucion(g, inv, modo, tmp):
    """Narra y encaja la duración final en el rango del formato. Devuelve (guion, palabras_tts, duración, audio_m4a)."""
    dmin, dmax = CONFIG[modo]["dur"]
    mp3 = tmp / "voz.mp3"
    for intento in range(4):
        cifras_juntas(g)
        pal = voz.narrar(" ".join(e["texto"] for e in g["escenas"]), mp3)
        total = pal[-1][1] + voz.COLA
        print(f"  Locución: {total:.1f}s (objetivo {dmin:.0f}-{dmax:.0f}s)")
        if dmin <= total <= dmax:
            break
        destino = min(max(total, dmin + 1), dmax - 1)
        factor = total / destino
        if 0.92 <= factor <= 1.08:  # cerca: acelerar/frenar la voz sin cambiar el tono
            voz.cambiar_tempo(mp3, factor, tmp / "voz_tempo.mp3")
            shutil.move(tmp / "voz_tempo.mp3", mp3)
            pal = [(a / factor, b / factor, w) for a, b, w in pal]
            print(f"  Tempo x{factor:.3f} -> {pal[-1][1] + voz.COLA:.1f}s")
            break
        if intento == 3:
            raise RuntimeError(f"La locución dura {total:.1f}s y no encaja en {dmin}-{dmax}s")
        g = reescalar(g, inv, round(palabras(g) * ((dmin + dmax) / 2 - voz.COLA) / pal[-1][1]))
    dur = voz.masterizar(mp3, pal[-1][1], tmp / "voz.m4a")
    return g, pal, dur, tmp / "voz.m4a"


def slug(texto):
    t = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60]


def descripcion(g, inv, modo):
    fuentes = "\n".join(f"- {f['titulo']}: {f['url']}" for f in inv["fuentes"])
    tags = " ".join("#" + re.sub(r"\W", "", t.title()) for t in g.get("etiquetas", [])[:3])
    return (f"{g.get('descripcion', '').strip()}\n\nDatos verificados con:\n{fuentes}\n\n"
            f"Vector Cero · ingeniería, geografía y economía que mueven el mundo.\n{tags}"
            + (" #Shorts" if modo == "short" else ""))


def crear(modo, subir=False, tema=None):
    hoy = dt.datetime.now(MADRID).date()
    print(f"== Vector Cero · {modo} · {hoy}")
    inv = investigar(modo, tema)
    g = escribir_guion(inv, modo)
    out = RAIZ / "salida" / modo
    tmp = out / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    g, pal, dur, audio = locucion(g, inv, modo, tmp)
    print(f"  Voz final: {dur:.2f}s, {voz.lufs(audio):.1f} LUFS")
    plan = motor.planificar(g["escenas"], pal, dur)
    base = out / f"{hoy}_{slug(g['titulo'])}"
    (tmp / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    video = motor.renderizar(plan, modo, base.with_suffix(".mp4"), audio=audio)
    meta = {"modo": modo, "tema": inv["tema"], "titulo": g["titulo"][:100], "descripcion": descripcion(g, inv, modo),
            "etiquetas": g.get("etiquetas", []), "fuentes": inv["fuentes"], "hechos": inv["hechos"], "duracion": dur}
    if modo == "largo":
        m = {"texto": g["titulo"], "escenario": "paisaje", "tipo": "objeto", "objeto": "engranaje", **(g.get("miniatura") or {})}
        meta["miniatura"] = str(motor.miniatura(m, base.with_name(base.name + "_miniatura.jpg")))
    base.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  Video: {video}")
    if subir:
        from subir_youtube import subir as subir_yt
        subir_yt(video)  # registra en historial.txt con el enlace
    else:
        registrar(modo, inv, meta["titulo"])
    shutil.rmtree(tmp, ignore_errors=True)
    return video


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=list(CONFIG), default="largo")
    ap.add_argument("--subir", action="store_true")
    ap.add_argument("--tema")
    a = ap.parse_args()
    crear(a.modo, a.subir, a.tema)


assert cifras_juntas({"escenas": [{"texto": "Pesa 463 000 t, 22 500 MW y 0.36 m", "clave": "463 000"}]})["escenas"][0] == \
    {"texto": "Pesa 463.000 t, 22.500 MW y 0,36 m", "clave": "463.000"}
