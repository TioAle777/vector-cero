"""Investigación verificada: megaestructuras, ingeniería oculta, geografía y economía.

1. Gemini propone temas concretos (no repetidos según historial.txt) con su artículo de Wikipedia.
2. Fuente: texto completo de Wikipedia en español + inglés (estable y citable). Gemini extrae hechos
   SOLO de ese texto, con la frase literal que los respalda.
3. Segunda pasada estricta: un auditor Gemini revisa cada fecha y cifra contra la cita, y después una
   comprobación mecánica exige que cada número del hecho aparezca literalmente en la fuente.
4. Todo queda guardado en historial.txt.

python investigar.py --modo largo      (prueba: imprime la investigación sin crear video)
"""
import argparse
import datetime as dt
import json
import re
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

from gemini import SinCuota, extraer_json, generar

HISTORIAL = Path(__file__).parent / "historial.txt"
MADRID = ZoneInfo("Europe/Madrid")
UA = {"User-Agent": "VectorCeroDocumental/1.0 (documentales educativos; python urllib)"}
MIN_HECHOS = {"short": 6, "largo": 8}
NICHOS = ("megaestructuras", "ingeniería oculta (infraestructuras invisibles que sostienen el mundo)",
          "geografía extrema", "economía física (cadenas de suministro, puertos, energía, materias primas)")


# ------------------------------------------------------------------ historial
def _lineas():
    return HISTORIAL.read_text(encoding="utf-8").splitlines() if HISTORIAL.exists() else []


def temas_usados():
    return {l.split(" | ")[2].strip().lower() for l in _lineas() if l.count(" | ") >= 3 and not l.startswith(" ")}


def registrar(modo, inv, titulo, video_id=None):
    """Una línea por video (con youtu.be cuando está publicado) + los hechos verificados con su fuente."""
    hoy = dt.datetime.now(MADRID).date()
    estado = f"https://youtu.be/{video_id}" if video_id else "generado sin publicar"
    bloque = [f"{hoy} | {modo} | {inv['tema']} | {titulo} | {estado}"]
    if not video_id or not any(l.startswith(f"{hoy} | {modo} | {inv['tema']} |") for l in _lineas()):
        bloque += [f"    · {h['dato']}  [{h.get('fuente', '')}]" for h in inv.get("hechos", [])]
    with HISTORIAL.open("a", encoding="utf-8") as f:
        f.write("\n".join(bloque) + "\n")


# ------------------------------------------------------------------ Wikipedia
def _get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.load(r)


def wikipedia(titulo, idioma="es"):
    """(título real, url, texto plano) del artículo, siguiendo redirecciones; None si no existe."""
    q = urllib.parse.urlencode({"action": "query", "prop": "extracts|langlinks", "explaintext": 1, "redirects": 1,
                                "titles": titulo, "format": "json", "lllang": "en" if idioma == "es" else "es"})
    pag = next(iter(_get(f"https://{idioma}.wikipedia.org/w/api.php?{q}")["query"]["pages"].values()))
    if "missing" in pag or not pag.get("extract"):
        return None
    t = pag["title"]
    en = (pag.get("langlinks") or [{}])[0].get("*")
    return t, f"https://{idioma}.wikipedia.org/wiki/{urllib.parse.quote(t.replace(' ', '_'))}", pag["extract"], en


def fuentes_de(titulo):
    """Texto de Wikipedia es (+ en si existe), recortado sin secciones de referencias."""
    es = wikipedia(titulo, "es")
    if not es:
        return None
    docs = [{"titulo": f"Wikipedia (es): {es[0]}", "url": es[1], "texto": es[2]}]
    if es[3]:
        en = wikipedia(es[3], "en")
        if en:
            docs.append({"titulo": f"Wikipedia (en): {en[0]}", "url": en[1], "texto": en[2]})
    for d in docs:
        d["texto"] = re.split(r"\n== (Referencias|Véase también|Enlaces externos|References|See also|External links) ==",
                              d["texto"])[0][:30000]
    return docs


# ------------------------------------------------------------------ verificación mecánica
def _digitos(s):
    """Grupos numéricos normalizados: '6.000' '6,000' '6 000' -> '6000'; '2,5' -> '2.5'."""
    s = re.sub(r"(?<=\d)[   .,](?=\d{3}\b)", "", s)
    return {g.replace(",", ".") for g in re.findall(r"\d+(?:[.,]\d+)?", s)}


def _plano(s):
    s = unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s)


def respaldado(hecho, docs):
    """Cada número del hecho debe aparecer en la fuente citada (o en cualquiera de las fuentes)."""
    todo = " ".join(d["texto"] for d in docs)
    disponibles = _digitos(todo)
    return all(n in disponibles for n in _digitos(hecho["dato"]))


# ------------------------------------------------------------------ Gemini
P_TEMAS = """Eres el documentalista jefe del canal de YouTube "Vector Cero" (España, es-ES): mini-documentales sobre {nichos}.
Propón 8 temas CONCRETOS y sorprendentes (una obra, lugar, infraestructura o sistema real), cada uno con un artículo
existente en la Wikipedia en español. Variedad: no más de 2 del mismo nicho. Prohibido repetir estos temas ya publicados:
{usados}
Devuelve SOLO JSON: [{{"tema": "nombre corto", "wikipedia_es": "título exacto del artículo", "angulo": "la pregunta que engancha, SIN cifras"}}]"""

P_HECHOS = """Eres investigador de "Vector Cero". Del TEXTO FUENTE extrae entre 10 y 14 hechos verificables y sorprendentes
sobre "{tema}" (ángulo: {angulo}): cifras, fechas, dimensiones, costes, récords, consecuencias económicas.
REGLAS ESTRICTAS: usa SOLO información que aparece literalmente en el texto fuente; copia cada cifra y fecha tal cual;
no conviertas unidades, no redondees, no calcules; cada hecho en español de España, una frase corta.
"cita" = la frase literal del texto fuente (en su idioma original) que demuestra el hecho.
Devuelve SOLO JSON: {{"hechos": [{{"dato": "...", "cita": "...", "fuente": "Wikipedia (es) o Wikipedia (en)"}}]}}
TEXTO FUENTE:
{texto}"""

P_AUDITAR = """Eres un verificador implacable. Para cada hecho, compara CADA fecha y CADA cifra con su cita literal.
- "ok": coincide exactamente (mismo número, misma unidad, mismo año, mismo sujeto).
- "corregido": la cita respalda el hecho pero con otra cifra/fecha/unidad: reescribe "dato" con los valores exactos de la cita.
- "descartado": la cita no lo respalda, es ambiguo, es una estimación presentada como hecho o mezcla datos.
Devuelve SOLO JSON: {{"revision": [{{"n": 1, "estado": "ok|corregido|descartado", "dato": "texto final", "motivo": "breve"}}]}}
HECHOS:
{hechos}"""


def _candidatos():
    usados = sorted(temas_usados()) or ["(ninguno)"]
    texto, _, _ = generar(P_TEMAS.format(nichos=", ".join(NICHOS), usados="\n".join(f"- {u}" for u in usados)),
                          json_mode=True, temperatura=0.9)
    usados = temas_usados()
    return [c for c in extraer_json(texto) if c.get("tema", "").lower() not in usados and c.get("wikipedia_es", "").lower() not in usados]


def investigar(modo="largo", tema=None):
    """Devuelve {tema, angulo, hechos:[{dato, fuente, url}], fuentes:[{titulo,url}]} con hechos verificados."""
    candidatos = [{"tema": tema, "wikipedia_es": tema, "angulo": "lo que casi nadie sabe"}] if tema else _candidatos()
    for c in candidatos:
        docs = fuentes_de(c["wikipedia_es"])
        if not docs or len(docs[0]["texto"]) < 4000:
            print(f"  Descarto «{c['tema']}»: artículo inexistente o corto")
            continue
        texto = "\n\n".join(f"### {d['titulo']}\n{d['texto']}" for d in docs)
        r, _, modelo = generar(P_HECHOS.format(tema=c["tema"], angulo=c.get("angulo", ""), texto=texto), json_mode=True, temperatura=0.3)
        hechos = [h for h in extraer_json(r).get("hechos", []) if h.get("dato") and h.get("cita")]
        # 1.ª criba mecánica: la cita debe existir en la fuente
        plano = _plano(texto)
        hechos = [h for h in hechos if _plano(h["cita"])[:80] in plano]
        # 2.ª pasada: auditoría estricta de fechas y cifras
        lista = "\n".join(f"{i + 1}. HECHO: {h['dato']}\n   CITA: {h['cita']}" for i, h in enumerate(hechos))
        rev, _, _ = generar(P_AUDITAR.format(hechos=lista), json_mode=True, temperatura=0.0)
        finales = []
        for v in extraer_json(rev).get("revision", []):
            i = int(v.get("n", 0)) - 1
            if 0 <= i < len(hechos) and v.get("estado") in ("ok", "corregido"):
                h = {**hechos[i], "dato": v.get("dato") or hechos[i]["dato"], "estado": v["estado"]}
                if respaldado(h, docs):  # 3.ª: cada número del hecho final está en la fuente
                    finales.append(h)
        print(f"  «{c['tema']}»: {len(hechos)} hechos con cita -> {len(finales)} verificados ({modelo})")
        if len(finales) >= MIN_HECHOS[modo]:
            url = {d["titulo"].split(":")[0]: d["url"] for d in docs}
            for h in finales:
                h["url"] = url.get(h.get("fuente", "").split(":")[0], docs[0]["url"])
            # el título del artículo (no el apodo creativo) es lo que identifica el tema en historial.txt
            return {"tema": docs[0]["titulo"].split(": ", 1)[1], "angulo": c.get("angulo", ""), "hechos": finales,
                    "fuentes": [{"titulo": d["titulo"], "url": d["url"]} for d in docs]}
    raise RuntimeError("Ningún tema candidato superó la verificación")


def _autotest():
    assert _digitos("costó 6.000 millones y 2,5 km en 1914") == {"6000", "2.5", "1914"}
    docs = [{"texto": "It opened on 15 August 1914 and is 82 km long."}]
    assert respaldado({"dato": "Abrió en 1914 y mide 82 km"}, docs)
    assert not respaldado({"dato": "Mide 80 km"}, docs)


_autotest()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=list(MIN_HECHOS), default="largo")
    ap.add_argument("--tema", help="forzar un artículo de Wikipedia en español")
    a = ap.parse_args()
    try:
        print(json.dumps(investigar(a.modo, a.tema), ensure_ascii=False, indent=1))
    except SinCuota as e:
        raise SystemExit(f"Gemini sin cuota: {e}")
