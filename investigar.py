"""Investigación verificada para ALESSANDRO: dinero, psicología, historia, sociedad y filosofía.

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
import os
import re
import unicodedata
import urllib.parse
import time
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

from gemini import SinCuota, extraer_json, generar
import cache_local

HISTORIAL = Path(__file__).parent / "historial.txt"
MADRID = ZoneInfo(os.getenv("ZONA_HORARIA", "America/Bogota"))
UA = {"User-Agent": "DocumentalEducativo/1.0 (python-urllib)"}
MIN_HECHOS = {"short": 6, "largo": 8}
FASES = ("planteamiento", "obstaculo", "solucion", "impacto")  # hilo conductor del relato

# Los Cinco Pilares Editoriales de ALESSANDRO
PILARES = {
    "dinero": "dinero, riqueza y economía (creación de riqueza, psicología del dinero, sistemas financieros, mercados, desigualdad, movilidad social)",
    "psicologia": "psicología y comportamiento humano (hábitos, disciplina, sesgos cognitivos, toma de decisiones, experimentos psicológicos, mente)",
    "historia": "historia y grandes acontecimientos (civilizaciones, imperios, biografías extraordinarias, batallas y descubrimientos cruciales)",
    "sociedad": "sociedad, poder y mundo moderno (geopolítica, corporaciones, control social, tecnología y sociedad, sistemas de gobierno)",
    "filosofia": "filosofía y desarrollo personal (estoicismo, sentido de vida, pensadores importantes, autoconocimiento, disciplina y juicio moral)"
}
NICHOS = tuple(PILARES.values())


# ------------------------------------------------------------------ historial
def _lineas():
    try:
        return HISTORIAL.read_text(encoding="utf-8").splitlines() if HISTORIAL.exists() else []
    except Exception:
        return []


def temas_usados():
    return {l.split(" | ")[2].strip().lower() for l in _lineas() if l.count(" | ") >= 3 and not l.startswith(" ")}


def registrar(modo, inv, titulo, video_id=None):
    """Una línea por video (con youtu.be cuando está publicado) + los hechos verificados con su fuente."""
    hoy = dt.datetime.now(MADRID).date()
    estado = f"https://youtu.be/{video_id}" if video_id else "generado sin publicar"
    bloque = [f"{hoy} | {modo} | {inv['tema']} | {titulo} | {estado}"]
    prefijo = f" | {modo} | {inv['tema']} | {titulo} |"
    if any(line.startswith(line.split(" | ", 1)[0] + prefijo) for line in _lineas() if line.count(" | ") >= 3):
        return  # reanudación idempotente: no duplica una producción ya registrada
    if not video_id or not any(l.startswith(f"{hoy} | {modo} | {inv['tema']} |") for l in _lineas()):
        bloque += [f"    · {h['dato']}  [{h.get('fuente', '')}]" for h in inv.get("hechos", [])]
    try:
        with HISTORIAL.open("a", encoding="utf-8") as f:
            f.write("\n".join(bloque) + "\n")
    except Exception as e:
        print(f"  [Aviso] No se pudo escribir en historial.txt: {e}")


# ------------------------------------------------------------------ Wikipedia
def _get(url):
    for intento in range(4):  # Wikipedia limita ráfagas con 429/503: esperar y reintentar
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or intento == 3:
                raise
            espera = int(e.headers.get("Retry-After") or 0) or 5 * (intento + 1)
            print(f"  Wikipedia {e.code}: espero {espera}s")
            time.sleep(min(espera, 60))


def wikipedia(titulo, idioma="es", buscar=False):
    """(título real, url, texto plano, título en el otro idioma); None si no existe.

    buscar=True resuelve el mejor artículo con el buscador de Wikipedia (Gemini a veces propone títulos aproximados)."""
    base = {"action": "query", "prop": "extracts|langlinks", "explaintext": 1, "redirects": 1, "format": "json",
            "lllang": "en" if idioma == "es" else "es"}
    base.update({"generator": "search", "gsrsearch": titulo, "gsrlimit": 1} if buscar else {"titles": titulo})
    paginas = (_get(f"https://{idioma}.wikipedia.org/w/api.php?{urllib.parse.urlencode(base)}").get("query") or {}).get("pages")
    pag = next(iter(paginas.values())) if paginas else {}
    if "missing" in pag or not pag.get("extract"):
        return None
    t = pag["title"]
    significativas = lambda s: {w for w in re.findall(r"[a-z0-9]{4,}", _plano(s))} - {"para", "sobre", "entre", "desde", "como"}
    if buscar and not significativas(t) & significativas(titulo):
        print(f"  Búsqueda «{titulo}» -> «{t}»: no coincide, descartado")
        return None  # el buscador devuelve cualquier cosa ante una frase creativa (p. ej. «Mario Kart»)
    en = (pag.get("langlinks") or [{}])[0].get("*")
    return t, f"https://{idioma}.wikipedia.org/wiki/{urllib.parse.quote(t.replace(' ', '_'))}", pag["extract"], en


def fuentes_de(titulo, titulo_en=None):
    """Texto de Wikipedia es (+ en si existe), recortado sin secciones de referencias."""
    es = wikipedia(titulo, "es")
    if not es and titulo_en:  # título español aproximado: llegar al artículo español por el enlace del inglés
        en = wikipedia(titulo_en, "en")
        es = en and en[3] and wikipedia(en[3], "es")
    es = es or wikipedia(titulo, "es", buscar=True)
    if not es:
        return None
    docs = [{"titulo": f"Wikipedia (es): {es[0]}", "url": es[1], "texto": es[2]}]
    if es[3]:
        try:
            en = wikipedia(es[3], "en")
        except urllib.error.URLError as e:  # la versión inglesa es un extra: seguir solo con la española
            print(f"  Wikipedia (en) no disponible ({e}); sigo con la española")
            en = None
        if en:
            docs.append({"titulo": f"Wikipedia (en): {en[0]}", "url": en[1], "texto": en[2]})
    for d in docs:
        d["texto"] = re.split(r"\n== (Referencias|Véase también|Enlaces externos|References|See also|External links) ==",
                              d["texto"])[0][:30000]
    return docs


# ------------------------------------------------------------------ español limpio para la voz
MESES = dict(zip("january february march april may june july august september october november december".split(),
                 "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()))
_MES = "(" + "|".join(MESES) + ")"
MONEDAS = {"CHF": "francos suizos", "USD": "dólares", "US$": "dólares", "EUR": "euros", "GBP": "libras", "$": "dólares",
           "€": "euros", "£": "libras"}
_MONEDA = r"(CHF|USD|US\$|EUR|GBP|\$|€|£)"


def castellano(t):
    """Restos en inglés y abreviaturas enciclopédicas de Wikipedia -> español que Álvaro lee de corrido.
    'CHF 12,2 billion' -> '12,2 mil millones de francos suizos'; 'ca. 325 m' -> 'aproximadamente 325 m'."""
    t = re.sub(_MONEDA + r"\s*(\d[\d.,]*(?:\s*(?:billions?|millions?|thousands?|mil millones|millones))?)", r"\2 \1", str(t))
    t = re.sub(r"\bbillions?\b", "mil millones", t, flags=re.I)
    t = re.sub(r"\bmillions?\b", "millones", t, flags=re.I)
    t = re.sub(r"\bthousands?\b", "mil", t, flags=re.I)
    t = re.sub(r"(?<![\w$€£])(CHF|USD|EUR|GBP)\b|US\$|[$€£]", lambda m: MONEDAS[m.group(0)], t)
    t = re.sub(r"(\d (?:mil )?(?:millones|millón))\s+(?!(?:de|del|y|o|en|que|para|por|con|a|al|sin|hasta|desde)\b)(?=[a-záéíóúñ])",
               r"\1 de ", t)  # '2,3 millones pasajeros' -> '2,3 millones de pasajeros'
    t = re.sub(r"\b(\d{1,2})\s+" + _MES + r",?\s+(\d{4})", lambda m: f"{m[1]} de {MESES[m[2].lower()]} de {m[3]}", t, flags=re.I)
    t = re.sub(_MES + r"\s+(\d{1,2}),?\s+(\d{4})", lambda m: f"{m[2]} de {MESES[m[1].lower()]} de {m[3]}", t, flags=re.I)
    t = re.sub(_MES + r"\s+(?:of\s+)?(\d{4})", lambda m: f"{MESES[m[1].lower()]} de {m[2]}", t, flags=re.I)
    t = re.sub(r"\b" + _MES + r"\b", lambda m: MESES[m[1].lower()], t, flags=re.I)
    t = re.sub(r"\b(?:ca\.?|c\.|approx\.?|aprox\.|approximately|circa)\s*(?=\d)", "aproximadamente ", t, flags=re.I)
    t = re.sub(r"\babout\s+(?=\d)", "unos ", t, flags=re.I)
    t = re.sub(r"\s*(?:km²|km2\b)", " kilómetros cuadrados", t)
    t = re.sub(r"\s*m²", " metros cuadrados", t)
    t = re.sub(r"\s*m³", " metros cúbicos", t)
    t = re.sub(r"\betc\.", "etcétera", t)
    t = re.sub(r"\bn\.º\s*", "número ", t)
    return " ".join(t.split())


assert castellano("costó CHF 12,2 billion y midió ca. 325 m") == "costó 12,2 mil millones de francos suizos y midió aproximadamente 325 m"
assert castellano("el 15 October 2010 y el 1 June 2016, con 2,3 million pasajeros") == \
    "el 15 de octubre de 2010 y el 1 de junio de 2016, con 2,3 millones de pasajeros"
assert castellano("USD 5 million en 425 km² hacia c. 1900") == "5 millones de dólares en 425 kilómetros cuadrados hacia aproximadamente 1900"
assert castellano("El Canal de Panamá abrió en 1914.") == "El Canal de Panamá abrió en 1914."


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
P_TEMAS = """Eres el documentalista jefe del canal de YouTube "ALESSANDRO" (España, es-ES): documentales animados sobre {nichos}.
Propón 8 temas CONCRETOS, profundos y sorprendentes (un concepto económico, fenómeno psicológico, experimento científico, hito histórico, estructura de poder o idea filosófica real), cada uno con un artículo existente en la Wikipedia en español.
Variedad: distribuidos de manera equilibrada entre los cinco pilares editoriales. Prohibido repetir estos temas ya publicados:
{usados}
"wikipedia_es" es el NOMBRE PROPIO real del artículo (ej. "Trampa de la pobreza", "Experimento de Milgram", "Marco Aurelio", "Burbuja de los mares del Sur", "Tragedia de los bienes comunes", "Caída del Imperio romano de Occidente"),
nunca una frase creativa ni una descripción.
Devuelve SOLO JSON: [{{"tema": "nombre corto", "wikipedia_es": "título exacto del artículo", "pilar": "dinero|psicologia|historia|sociedad|filosofia", "angulo": "la pregunta que engancha, SIN cifras"}}]"""

P_IDEA = """Eres el documentalista jefe del canal de YouTube "ALESSANDRO" (España, es-ES). Un guionista propone esta idea o pregunta:
"{idea}"
Elige los 3 artículos REALES de Wikipedia que mejor la cubren con datos, rigor y profundidad (conceptos económicos, experimentos psicológicos, figuras o acontecimientos históricos, estructuras de poder o ideas filosóficas), del más al menos pertinente.
"wikipedia_es" y "wikipedia_en" son los títulos EXACTOS de los artículos existentes (ej. "Trampa de la pobreza" / "Poverty trap", "Experimento de Milgram" / "Milgram experiment", "Marco Aurelio" / "Marcus Aurelius"), nunca una frase creativa ni una descripción.
"angulo" = la pregunta del guionista reformulada como gancho para ese artículo, SIN cifras, conservando su intención profunda.
Devuelve SOLO JSON: [{{"tema": "nombre corto", "wikipedia_es": "...", "wikipedia_en": "...", "angulo": "..."}}]"""

P_HECHOS = """Eres investigador principal de "ALESSANDRO". Del TEXTO FUENTE extrae entre 10 y 14 hechos verificables y rigurosos sobre "{tema}" (ángulo: {angulo}): fechas exactas, cifras, costes, datos empíricos, leyes demostradas, causas y consecuencias reales.
REGLAS ESTRICTAS: usa SOLO información que aparece literalmente en el texto fuente; copia cada cifra y fecha tal cual;
no conviertas unidades, no redondees, no calcules; cada hecho en español de España, una frase corta.
"cita" = la frase literal del texto fuente (en su idioma original) que demuestra el hecho.
Además, identifica el HILO NARRATIVO real de la historia según la fuente (sin cifras, una frase por fase):
planteamiento (qué enigma, concepto o ambición plantea el tema), obstáculo (la dificultad económica, psicológica, histórica o social),
solución (cómo se resolvió o qué mecanismo/decisión opera), impacto (qué transformó en el mundo real, la mente humana o la historia). Asigna cada hecho a la fase que mejor sirve.
Devuelve SOLO JSON: {{"arco": {{"planteamiento": "...", "obstaculo": "...", "solucion": "...", "impacto": "..."}},
"hechos": [{{"dato": "...", "cita": "...", "fuente": "Wikipedia (es) o Wikipedia (en)", "fase": "planteamiento|obstaculo|solucion|impacto"}}]}}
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


def _desde_idea(idea):
    """Idea o pregunta libre -> 3 artículos reales de Wikipedia con el ángulo del usuario (los hechos se verifican igual)."""
    texto, _, _ = generar(P_IDEA.format(idea=idea), json_mode=True, temperatura=0.2)
    lista = extraer_json(texto)
    candidatos = [c for c in (lista if isinstance(lista, list) else []) if isinstance(c, dict) and c.get("wikipedia_es")][:3]
    for c in candidatos:
        c["angulo"] = f"{idea} — {c['angulo']}" if c.get("angulo") else idea
        print(f"  Idea «{idea}» -> «{c['wikipedia_es']}» / «{c.get('wikipedia_en', '')}»")
    # el texto literal va al final: si ya era un título exacto, sigue funcionando aunque Gemini falle
    literal = [] if any(c["wikipedia_es"].lower() == idea.lower() for c in candidatos) else [{"tema": idea, "wikipedia_es": idea, "angulo": idea}]
    return candidatos + literal


def investigar(modo="largo", tema=None):
    """Devuelve {tema, angulo, arco, hechos:[{dato, fuente, url, fase}], fuentes:[{titulo,url}]} con hechos verificados."""
    cache_key = {"modo": modo, "tema": tema.strip() if tema else None, "fuente_schema": 1}
    if tema:
        hit = cache_local.leer("investigacion", cache_key)
        if hit:
            print(f"  Investigación recuperada de caché: {hit.get('tema', tema)}")
            return hit
    candidatos = _desde_idea(tema) if tema else _candidatos()
    for c in candidatos:
        docs = fuentes_de(c["wikipedia_es"], c.get("wikipedia_en"))
        if not docs or len(docs[0]["texto"]) < 4000:
            print(f"  Descarto «{c['tema']}»: artículo inexistente o corto")
            continue
        texto = "\n\n".join(f"### {d['titulo']}\n{d['texto']}" for d in docs)
        r, _, modelo = generar(P_HECHOS.format(tema=c["tema"], angulo=c.get("angulo", ""), texto=texto), json_mode=True, temperatura=0.3)
        bruto = extraer_json(r)
        arco = {k: str(v) for k, v in (bruto.get("arco") or {}).items() if k in FASES}
        hechos = [h for h in bruto.get("hechos", []) if h.get("dato") and h.get("cita")]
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
                    finales.append({**h, "dato": castellano(h["dato"])})  # sin inglés ni abreviaturas para la voz
        print(f"  «{c['tema']}»: {len(hechos)} hechos con cita -> {len(finales)} verificados ({modelo})")
        if len(finales) >= MIN_HECHOS[modo]:
            url = {d["titulo"].split(":")[0]: d["url"] for d in docs}
            for h in finales:
                h["url"] = url.get(h.get("fuente", "").split(":")[0], docs[0]["url"])
            # el título del artículo (no el apodo creativo) es lo que identifica el tema en historial.txt
            orden = {f: i for i, f in enumerate(FASES)}  # hechos ordenados por fase del relato
            finales.sort(key=lambda h: orden.get(h.get("fase"), len(FASES)))
            resultado = {"tema": docs[0]["titulo"].split(": ", 1)[1], "angulo": c.get("angulo", ""), "arco": arco, "hechos": finales,
                         "fuentes": [{"titulo": d["titulo"], "url": d["url"]} for d in docs]}
            if tema:
                try:
                    cache_local.guardar("investigacion", cache_key, resultado)
                except OSError as e:
                    print(f"  Aviso: no se pudo guardar caché de investigación ({type(e).__name__}).")
            return resultado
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
    ap.add_argument("--tema", help="idea o pregunta libre (Gemini la traduce a artículos reales de Wikipedia)")
    a = ap.parse_args()
    try:
        print(json.dumps(investigar(a.modo, a.tema), ensure_ascii=False, indent=1))
    except SinCuota as e:
        raise SystemExit(f"Gemini sin cuota: {e}")
