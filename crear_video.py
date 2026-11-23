"""Orquestador: investigación verificada -> relato continuo -> UNA toma de voz -> plan visual -> render 60 fps -> YouTube.

python crear_video.py --modo largo              genera y registra en historial.txt sin subir (salida/largo/)
python crear_video.py --modo short --subir      genera y programa en YouTube
python crear_video.py --modo short --prueba     prueba local: no sube ni escribe historial.txt (salida/prueba/)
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
from investigar import FASES, investigar, registrar

RAIZ = Path(__file__).parent
MADRID = ZoneInfo("Europe/Madrid")
CONFIG = {  # duración objetivo (s), tope tolerado si el último intento se pasa, y palabras del guion
    # a voz fija +2 % Álvaro lee ~2,2 palabras/s en un guion real (cifras y comas frenan): (dur - COLA) * 2,2 = palabras
    "largo": {"dur": (70.0, 80.0), "tope": 95.0, "palabras": (150, 175)},
    "short": {"dur": (60.0, 65.0), "tope": 75.0, "palabras": (125, 145)},
}
POSES = list(motor.observador.POSES)
OBJETOS = motor.OBJETOS

R_VISUALES = """VISUALES: después elige entre {v_min} y {v_max} palabras clave de la narración, en el orden en que se dicen,
separadas entre sí por al menos 5 palabras. Cada una cambiará el plano justo cuando el narrador la pronuncie, y ese plano
es una ilustración 2D animada que debe EXPLICAR literalmente lo que dice esa frase (no decorar).
- "clave": copia EXACTA de una palabra (o cifra con su unidad) de la narración: sustantivo o cifra con peso,
  nunca adverbios, verbos auxiliares ni palabras vacías.
- "tipo": elige la composición que mejor muestre la acción o el concepto de la frase; NUNCA el mismo tipo dos veces seguidas:
  "esclusa" (corte transversal: el agua o un barco suben/bajan de nivel; "nodos": 2-3 niveles de abajo arriba),
  "ruta" (trayecto animado de A a B: "nodos": ["origen", "destino"]),
  "escala" (comparar tamaños o cantidades: "datos": 2-4 {{"n": "nombre", "v": número}} y "unidad"),
  "grafico" (evolución en el tiempo: "datos": 3-7 {{"n": "año", "v": número}} en orden y "unidad"),
  "flujo" (energía, datos, agua o mercancías que circulan entre 2-4 "nodos"),
  "mapa" (lugar en un mapa topográfico con marcadores: "nodos": ["lugar"] o ["origen", "destino"]),
  "interaccion" (el Observador Marfil, humanoide sin rostro, actúa sobre el "objeto": lo señala, lo carga, lo opera),
  "figura" (el Observador solo, expresando la emoción o la acción; "figura" e "interaccion" como mucho 1 de cada 3),
  "cifra" (si la clave es número), "esquema" (proceso con 2-4 "nodos" de 1-2 palabras) u "objeto".
  Los "datos" y "nodos" salen SOLO de los hechos verificados: "v" es un número JSON sin separador de miles
  (nunca un año como "v": los años van en "n"); "n" y nodos, 1-2 palabras.
- "escenario": uno de {escenarios}, nunca igual al anterior. "pose": uno de {poses}. "objeto": uno de {objetos}.
- "color": "amarillo" por defecto; "verde" solo crecimiento/éxito, "rojo" solo peligro/pérdida, "azul" solo agua/frío.
- "etiqueta" opcional (2-4 visuales): rótulo técnico breve en mayúsculas, ej. "PANAMÁ · 1914".
"""

P_GUION = """Eres el guionista de "Vector Cero", canal español (es-ES) de mini-documentales animados de estilo cinematográfico.
Escribe la narración de un video {formato} sobre «{tema}» de unas {n} palabras.

HILO CONDUCTOR (obligatorio, en este orden, como UN relato que avanza):
1. Planteamiento: {planteamiento}
2. Obstáculo: {obstaculo}
3. Cómo se resolvió: {solucion}
4. Impacto real: {impacto}
Abre con un gancho que plantee el misterio en la primera frase y cierra con una frase que dé sentido a todo el relato.

Escribe el relato en 4 bloques ("relato" en el JSON), uno por fase, de 2 a 3 frases cada uno, que se leerán seguidos
sin pausa como un único párrafo: la última frase de cada bloque prepara el siguiente. En cada fase usa los hechos marcados
con esa fase. Dentro de cada fase, orden cronológico.

ESTILO: voz de documental real en español de España, como un narrador que cuenta una historia de corrido.
- Frases completas de 12 a 28 palabras, enlazadas con naturalidad: cada frase retoma algo de la anterior.
  Varía los enlaces; no repitas la misma muletilla.
- NO escribas "una frase = un dato": cada frase cuenta qué pasó, por qué importa o qué significa, y apoya en
  como mucho un dato.
- PROHIBIDO: frases telegráficas o sueltas de menos de 8 palabras, frases de más de 32 palabras, listas de datos,
  varias cifras seguidas en la misma frase, fragmentos sin verbo, saludos, "en este video", "suscríbete" y despedidas.
- Cifras en dígitos al estilo de España (27,4 · 316.907), copiadas tal cual de los hechos.

DATOS: usa SOLO estos hechos verificados (no añadas cifras, fechas ni nombres que no estén aquí); no hace falta usarlos todos:
{hechos}
FIDELIDAD: respeta la cronología real de las fechas y NO inventes relaciones de causa-efecto entre hechos que los datos
no relacionen explícitamente. Si dos hechos no están conectados, enlázalos por contraste o por tema, nunca por causa.

""" + R_VISUALES + """
METADATOS: "titulo" (máx. 70 caracteres, intrigante y veraz), "descripcion" (2-3 frases), "etiquetas" (8-12),
"miniatura": {{"texto": "2-4 palabras", "resaltar": "una de ellas", "escenario": "...", "tipo": "objeto|figura", "objeto": "...", "pose": "..."}}.
Devuelve SOLO JSON: {{"titulo": "", "descripcion": "", "etiquetas": [], "miniatura": {{}},
"relato": {{"planteamiento": "", "obstaculo": "", "solucion": "", "impacto": ""}},
"visuales": [{{"clave": "", "tipo": "", "escenario": "", "pose": "", "objeto": "", "nodos": [], "datos": [], "unidad": "", "color": "amarillo", "etiqueta": ""}}]}}"""

P_VISUALES = """Narración definitiva de un video de Vector Cero (no la cambies):
{narracion}

Hechos verificados:
{hechos}

""" + R_VISUALES + """
Devuelve SOLO JSON: {{"visuales": [{{"clave": "", "tipo": "", "escenario": "", "pose": "", "objeto": "", "nodos": [], "datos": [], "unidad": "", "color": "amarillo", "etiqueta": ""}}]}}"""

P_REESCALAR = """Reescribe esta narración de Vector Cero para que tenga {n} palabras (ahora tiene {actual}).
Mantén el mismo relato continuo (planteamiento -> obstáculo -> solución -> impacto), el tono documental
y estas palabras clave EXACTAS en este mismo orden: {claves}.
Cada frase debe tener entre 12 y 28 palabras. Para alargar: AÑADE frases nuevas completas con otros hechos de la lista
(no estires las frases existentes). Para acortar: elimina relleno o la frase menos importante.
Respeta la cronología y no inventes relaciones de causa-efecto. No inventes datos; solo estos hechos verificados:
{hechos}
NARRACIÓN:
{narracion}
Devuelve SOLO JSON: {{"narracion": "..."}}"""


def palabras(g):
    return len(g["narracion"].split())


def _hechos(inv):
    return "\n".join(f"- [{h.get('fase', '')}] {h['dato']}" for h in inv["hechos"])


def frases_malas(texto, minimo=6, maximo=34):
    """Frases telegráficas (voz entrecortada) o interminables (voz sin aire): ambas suenan artificiales."""
    return [f for f in re.split(r"(?<=[.!?])\s+", texto.strip()) if f and not minimo <= len(f.split()) <= maximo]


def escribir_guion(inv, modo):
    n = sum(CONFIG[modo]["palabras"]) // 2
    arco = inv.get("arco") or {}
    for intento in range(3):
        r, _, modelo = generar(P_GUION.format(
            formato="horizontal de 70-80 s" if modo == "largo" else "vertical (Short) de 60-65 s", tema=inv["tema"], n=n,
            planteamiento=arco.get("planteamiento", inv.get("angulo", "")), obstaculo=arco.get("obstaculo", "-"),
            solucion=arco.get("solucion", "-"), impacto=arco.get("impacto", "-"), hechos=_hechos(inv),
            v_min=n // 7, v_max=n // 5, escenarios=", ".join(motor.ESCENARIOS), poses=", ".join(POSES),
            objetos=", ".join(OBJETOS)), json_mode=True, temperatura=0.7)
        g = extraer_json(r)
        relato = g.get("relato") if isinstance(g.get("relato"), dict) else {}
        bloques = [" ".join(str(relato.get(f, "")).split()) for f in FASES]
        g["narracion"] = " ".join(b for b in bloques if b)  # un único texto continuo para una única toma de voz
        if not all(bloques):
            print(f"  Guion rechazado (intento {intento + 1}): faltan fases {[f for f, b in zip(FASES, bloques) if not b]}")
            continue
        g["visuales"] = [v for v in g.get("visuales", []) if isinstance(v, dict) and v.get("clave")]
        malas = frases_malas(g["narracion"])
        if g.get("titulo") and palabras(g) >= n * 0.6 and len(g["visuales"]) >= 8 and len(malas) <= 1:  # faltan: mas_visuales
            print(f"  Guion: {palabras(g)} palabras, {len(g['visuales'])} visuales ({modelo})")
            return g
        print(f"  Guion rechazado (intento {intento + 1}): {palabras(g)} palabras, {len(g['visuales'])} visuales, "
              f"frases fuera de 6-34 palabras: {[len(f.split()) for f in malas]}")
    raise RuntimeError("Gemini no devolvió un relato continuo válido")


def datos_verificados(g, inv):
    """Un gráfico solo muestra cifras que están en los hechos verificados: Gemini a veces inventa la base de una escala."""
    cifras = {motor._num(c) for h in inv["hechos"] for c in re.findall(r"\d[\d.,]*\d|\d", str(h.get("dato", "")))}
    for v in g["visuales"]:
        if isinstance(v.get("datos"), list):  # sin datos suficientes, el planificador elige otra composición
            v["datos"] = [d for d in v["datos"] if isinstance(d, dict) and motor._num(d.get("v")) in cifras]
    return g


def mas_visuales(g, inv):
    """Si hay pocos visuales, cada hueco sería un plano de relleno genérico: se piden aparte sobre la narración definitiva."""
    n = palabras(g)
    if len(g["visuales"]) >= n // 7:
        return g
    r, _, _ = generar(P_VISUALES.format(narracion=g["narracion"], hechos=_hechos(inv), v_min=n // 7, v_max=n // 5,
                                        escenarios=", ".join(motor.ESCENARIOS), poses=", ".join(POSES),
                                        objetos=", ".join(OBJETOS)), json_mode=True, temperatura=0.4)
    nuevos = [v for v in extraer_json(r).get("visuales", []) if isinstance(v, dict) and v.get("clave")]
    print(f"  Visuales: {len(g['visuales'])} -> {len(nuevos)} pedidos aparte")
    if len(nuevos) > len(g["visuales"]):
        g["visuales"] = nuevos
        cifras_juntas(g)  # las claves nuevas también como un solo token ("463.000")
    return g


def reescalar(g, inv, n):
    """Ajusta la longitud de la narración entera conservando el relato y las claves (en orden)."""
    actual, mejor = palabras(g), None
    lejos = lambda t: abs(len(t.split()) - n)
    for _ in range(2):  # Gemini cuenta mal las palabras: si se aleja más de un 10 %, otro intento y se queda el más cercano
        r, _, _ = generar(P_REESCALAR.format(n=n, actual=actual, claves=", ".join(f"«{v['clave']}»" for v in g["visuales"]),
                                             hechos=_hechos(inv), narracion=g["narracion"]), json_mode=True, temperatura=0.4)
        nueva = " ".join(str(extraer_json(r).get("narracion", "")).split())
        malas = frases_malas(nueva)
        if len(nueva.split()) >= n * 0.5 and len(malas) <= 1 and (mejor is None or lejos(nueva) < lejos(mejor)):
            mejor = nueva
        elif len(malas) > 1:
            print(f"  Reescritura descartada: frases de {[len(f.split()) for f in malas]} palabras")
        if mejor and lejos(mejor) <= n * 0.1:
            break
    if mejor:  # si no, se queda la versión anterior: mejor reintentar que aceptar frases rotas
        g["narracion"] = mejor
    print(f"  Reescalado: {actual} -> {palabras(g)} palabras (objetivo {n})")
    return g


def cifras_juntas(g):
    """'463 000' -> '463.000' y '0.36' -> '0,36': un solo token para la voz, el cronometraje y la palabra clave."""
    junta = lambda t: re.sub(r"(?<=\d)\.(?=\d{1,2}\b)", ",",  # decimal inglés 0.36 -> 0,36
                             re.sub(r"(?<=\d)[   ](?=\d{3}\b)", ".", str(t)))
    g["narracion"] = junta(g["narracion"])
    for v in g["visuales"]:
        v["clave"] = junta(v["clave"])
    return g


def locucion(g, inv, modo, tmp):
    """UNA toma continua a velocidad fija: la duración se encaja solo reescribiendo el guion (nunca acelerando la voz)."""
    (dmin, dmax), (pmin, pmax), tope = CONFIG[modo]["dur"], CONFIG[modo]["palabras"], CONFIG[modo]["tope"]
    mp3 = tmp / "voz.mp3"
    if not pmin <= palabras(g) <= pmax:  # ajustar la longitud antes de gastar una toma de voz
        g = reescalar(g, inv, (pmin + pmax) // 2)
    for intento in range(4):
        cifras_juntas(g)
        pal = voz.narrar(g["narracion"], mp3)
        total = pal[-1][1] + voz.COLA
        print(f"  Locución (toma única): {total:.1f}s, {len(pal) / pal[-1][1]:.2f} palabras/s (objetivo {dmin:.0f}-{dmax:.0f}s)")
        # último intento: se tolera hasta el tope por arriba y un 10 % por abajo (abortar por 1 s no compensa)
        if dmin <= total <= dmax or (intento == 3 and dmin * 0.9 <= total <= tope):
            break
        if intento == 3:
            raise RuntimeError(f"La locución dura {total:.1f}s y no encaja en {dmin}-{dmax}s (tolerado {dmin * 0.9:.0f}-{tope:.0f}s)")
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


def crear(modo, subir=False, tema=None, prueba=False):
    hoy = dt.datetime.now(MADRID).date()
    print(f"== Vector Cero · {modo} · {hoy}{' · PRUEBA' if prueba else ''}")
    inv = investigar(modo, tema)
    g = escribir_guion(inv, modo)
    out = RAIZ / "salida" / ("prueba" if prueba else modo)
    tmp = out / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    g, pal, dur, audio = locucion(g, inv, modo, tmp)
    print(f"  Voz final: {dur:.2f}s, {voz.lufs(audio):.1f} LUFS")
    g = datos_verificados(mas_visuales(g, inv), inv)
    plan = motor.planificar(g["narracion"], g["visuales"], pal, dur)
    durs = [e["fin"] - e["ini"] for e in plan]
    print(f"  Plan: {len(plan)} planos de {min(durs):.2f}-{max(durs):.2f}s sobre la voz continua")
    base = out / f"{hoy}_{modo}_{slug(g['titulo'])}"
    video = motor.renderizar(plan, modo, base.with_suffix(".mp4"), audio=audio)
    meta = {"modo": modo, "tema": inv["tema"], "titulo": g["titulo"][:100], "descripcion": descripcion(g, inv, modo),
            "etiquetas": g.get("etiquetas", []), "fuentes": inv["fuentes"], "hechos": inv["hechos"], "duracion": dur,
            "narracion": g["narracion"], "arco": inv.get("arco", {})}
    if modo == "largo":
        m = {"texto": g["titulo"], "escenario": "paisaje", "tipo": "objeto", "objeto": "engranaje",
             **{k: v for k, v in (g.get("miniatura") or {}).items() if v}}
        meta["miniatura"] = str(motor.miniatura(m, base.with_name(base.name + "_miniatura.jpg")))
    base.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(tmp / "voz.m4a", base.with_name(base.name + "_voz.m4a"))  # para escuchar la toma sola
    base.with_name(base.name + "_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  Video: {video}")
    if prueba:
        pass  # ni YouTube ni historial.txt: el tema sigue disponible
    elif subir:
        from subir_youtube import subir as subir_yt
        subir_yt(video)  # registra en historial.txt con el enlace
    else:
        registrar(modo, inv, meta["titulo"])
    shutil.rmtree(tmp, ignore_errors=True)
    return video


assert datos_verificados({"visuales": [{"datos": [{"n": "a", "v": 1}, {"n": "b", "v": 8000}, {"n": "c", "v": "316.907"}]}]},
                         {"hechos": [{"dato": "A 8000 m de profundidad; peaje de 316.907 dólares."}]}
                         )["visuales"][0]["datos"] == [{"n": "b", "v": 8000}, {"n": "c", "v": "316.907"}]
assert cifras_juntas({"narracion": "Pesa 463 000 t, 22 500 MW y 0.36 m", "visuales": [{"clave": "463 000"}]}) == \
    {"narracion": "Pesa 463.000 t, 22.500 MW y 0,36 m", "visuales": [{"clave": "463.000"}]}
assert frases_malas("Un gran gigante. Sube lento hacia la cima. Y así, durante cien años, el canal movió el comercio. "
                    + "Y " * 35 + "fin.") == ["Un gran gigante.", "Sube lento hacia la cima.", ("Y " * 35 + "fin.")]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", choices=list(CONFIG), default="largo")
    ap.add_argument("--subir", action="store_true")
    ap.add_argument("--prueba", action="store_true", help="no sube ni escribe historial.txt")
    ap.add_argument("--tema")
    a = ap.parse_args()
    if a.prueba and a.subir:
        ap.error("--prueba y --subir son incompatibles")
    crear(a.modo, a.subir, a.tema, a.prueba)
