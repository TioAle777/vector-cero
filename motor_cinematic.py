"""Motor 2.5D cinematográfico de Vector Cero: plantillas/cinematic.html + Playwright/Chromium -> FFmpeg a 60 fps.

Cada fotograma es determinista (setT congela cámara, animaciones y grano en el instante t) y se captura por CDP.

python motor_cinematic.py --demo     prueba local: voz real + video horizontal, Short vertical y miniatura en salida/demo/
"""
import argparse
import base64
import math
import os
import re
import subprocess
import time
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

import observador

RAIZ = Path(__file__).parent
PLANTILLA = RAIZ / "plantillas" / "cinematic.html"
FPS = 60
FORMATOS = {"largo": (1920, 1080), "short": (1080, 1920)}
ESCENARIOS = ["oficina", "fabrica", "paisaje", "mapa", "oceano", "archivo"]
TIPOS = {"figura", "cifra", "mapa", "esquema", "objeto", "interaccion", "esclusa", "ruta", "escala", "grafico", "flujo"}
DIAGRAMAS = {"esclusa", "ruta", "escala", "grafico", "flujo"}  # ilustraciones 2D sobre plano técnico (DIAG en cinematic.html)
OBSERVADOR = {"figura", "interaccion"}  # el Observador sale como mucho en 1 de cada 3 planos
COMODINES = ["objeto", "interaccion", "figura", "mapa"]  # siempre dibujables: garantizan no repetir composición
OBJETOS = ["barco", "presa", "cable", "engranaje", "contenedor", "torre", "globo"]  # = OBJ en cinematic.html
CAMARAS = ["dolly", "panl", "grua", "retro", "panr"]
VACIAS = set("""cuando porque aunque mientras entonces tambien donde desde hasta sobre entre contra durante
para pero como esto esta este estos estas aquel ellos ellas nosotros tiene tienen puede pueden hacer hace cada todo
toda todos todas otro otra otros otras mismo misma solo siempre nunca ahora antes despues sino segun hoy aqui alli
necesario necesarios necesaria necesarias gran grande grandes muy mas menos mediante traves dicho dicha dichos
aquel aquella aquellos aquellas comenzo avanzo culmino logro lograron hacia tras ante bajo""".split())
MIN_ESC, MAX_ESC = 1.8, 3.0   # cada plano dura 1,8-3 s
MIN_RELLENO = 1.5              # tolerancia al partir huecos de 3,0-3,6 s (no caben dos planos de 1,8)
ANTICIPO = 0.12                # el plano entra un instante antes de que suene su palabra clave


# ------------------------------------------------------------------ cronometraje
def norm(p):
    p = unicodedata.normalize("NFKD", p.lower())
    return re.sub(r"[^a-z0-9]", "", p.encode("ascii", "ignore").decode())


def tiempos_tokens(tokens, palabras):
    """Instante de inicio de cada token del guion según los WordBoundary de Edge-TTS (tolera uniones/separaciones)."""
    dichas = [norm(w) for _, _, w in palabras]
    out, j = [], 0
    for tok in tokens:
        n = norm(tok)
        cand = [k for k in range(j, min(j + 5, len(dichas))) if n and (dichas[k] == n or dichas[k].startswith(n[:4]))]
        if cand:
            j = cand[0]
        out.append(palabras[min(j, len(palabras) - 1)][0])
        if cand or not n:
            j += 1 if n else 0
    return out


def _limpia(t):
    return t.strip(".,;:¡!¿?«»\"()")


def _debil(clave):
    n = norm(clave)
    return not re.search(r"\d", clave) and (not n or n in VACIAS or n.endswith("mente") or len(n) < 3)


def _fuerte(token):
    """Palabra que aguanta un plano: cifra, o palabra de 5+ letras que no sea vacía."""
    return bool(re.search(r"\d", token)) or (len(norm(token)) >= 5 and not _debil(_limpia(token)))


def _coincide(token, clave):
    o, n = norm(clave.split()[0]) if clave.split() else "", norm(token)
    return bool(o) and (n == o or (len(o) >= 4 and n.startswith(o)))


def _num(v):
    """Número de un dato de Gemini: 82, "82", "316.907" (miles es-ES) o "0,36"."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    t = re.sub(r"[^\d.,-]", "", str(v))
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        return float(t.replace(",", "."))
    except ValueError:
        return None


def _datos(v):
    pares = [(d, _num(d.get("v"))) for d in v.get("datos") or [] if isinstance(d, dict)]
    return [{"n": str(d.get("n", ""))[:16], "v": x} for d, x in pares if x is not None][:7]


def _nodos(v):
    return [str(n)[:18] for n in v.get("nodos") or [] if str(n).strip()][:4]


def _dibujable(tipo, v):
    n, d = len(_nodos(v)), _datos(v)
    anos = all(x["v"] == int(x["v"]) and 1500 <= x["v"] <= 2100 for x in d)  # comparar años como cantidades no explica nada
    return {"cifra": bool(re.search(r"\d", str(v.get("clave", "")))), "esquema": n >= 2, "flujo": n >= 2, "ruta": n >= 2,
            "escala": len(d) >= 2 and not anos, "grafico": len(d) >= 3}.get(tipo, tipo in TIPOS)


def _tipo(v, previos):
    """Composición: la pedida si se puede dibujar, no repite la anterior y no satura de Observador; si no, un comodín."""
    pedido = v.get("tipo") or ("cifra" if re.search(r"\d", str(v.get("clave", ""))) else "objeto")
    for t in [pedido, "cifra"] + COMODINES:
        if _dibujable(t, v) and t != (previos or [None])[-1] and not (t in OBSERVADOR and OBSERVADOR & set(previos[-2:])):
            return t


def planificar(narracion, visuales, palabras, dur):
    """Narración continua (una sola toma de voz) + visuales en orden [{clave, tipo, ...}] -> escenas.

    Los cortes caen donde la voz pronuncia cada palabra clave (WordBoundary de la pista única), separados
    MIN_ESC-MAX_ESC s. Las claves demasiado juntas se omiten; los huecos largos se parten en una palabra con peso.
    La voz nunca se toca: solo cambia la imagen.
    """
    toks = narracion.split()
    tt = tiempos_tokens(toks, palabras)

    def peso(k):  # el día de una fecha («15 de octubre de 2010») no aguanta un plano: mejor el año
        dia = re.fullmatch(r"\d{1,2}", _limpia(toks[k])) and k + 1 < len(toks) and norm(toks[k + 1]) == "de"
        return _fuerte(toks[k]) and not dia
    anclas, j = [], 0  # (índice de token, visual): las claves van en el orden en que se dicen
    for v in visuales:
        clave = str(v.get("clave", ""))
        if _debil(clave):
            continue
        k = next((k for k in range(j, len(toks)) if _coincide(toks[k], clave)), None)
        if k is not None:
            anclas.append((k, v))
            j = k + 1
    cortes = []  # (instante, índice de token de la clave, visual)
    for k, v in anclas:
        c = 0.0 if not cortes else max(0.0, tt[k] - ANTICIPO)
        if not cortes or (c - cortes[-1][0] >= MIN_ESC and dur - c >= MIN_ESC):
            cortes.append((c, k, v))
    if not cortes:
        cortes = [(0.0, 0, {})]
    i = 0
    while i < len(cortes):  # rellenar huecos > MAX_ESC cortando en la entrada de una palabra con peso
        a, b = cortes[i][0], cortes[i + 1][0] if i + 1 < len(cortes) else dur
        if b - a > MAX_ESC:
            # huecos >= 3,6 s: dos piezas de >= 1,8 s; huecos de 3,0-3,6 s solo admiten piezas de >= 1,5 s
            lim = MIN_ESC if b - a >= 2 * MIN_ESC else MIN_RELLENO
            ventana = [k for k in range(len(toks)) if a + lim <= tt[k] - ANTICIPO <= b - lim]
            fuertes = [k for k in ventana if peso(k)] or ventana
            if fuertes:
                meta = a + (b - a) / (2 if b - a < 2 * MAX_ESC else round((b - a) / 2.4))
                # preferir cifras y palabras largas, sin alejarse del punto ideal
                k = min(fuertes, key=lambda k: abs(tt[k] - meta) - (0.4 if re.search(r"\d", toks[k]) else 0)
                        - 0.05 * min(len(norm(toks[k])), 10))
                fin_pieza = cortes[i + 1][0] if i + 1 < len(cortes) else dur
                # la clave es la palabra con más peso del nuevo plano (normalmente la del propio corte)
                pieza = [n for n in range(k, len(toks)) if tt[n] < fin_pieza and peso(n)] or [k]
                kc = pieza[0] if peso(k) else max(pieza, key=lambda n: (bool(re.search(r"\d", toks[n])), len(norm(toks[n]))))
                hereda = {c: cortes[i][2].get(c) for c in ("objeto", "pose", "color", "nodos")}  # sigue el mismo asunto
                cortes.insert(i + 1, (tt[k] - ANTICIPO, kc, {**hereda, "clave": _limpia(toks[kc]).upper(), "_relleno": True}))
                continue
        i += 1
    salida, previo, lado = [], None, 1
    for i, (a, k, v) in enumerate(cortes):
        b = cortes[i + 1][0] if i + 1 < len(cortes) else dur
        tipo = _tipo(v, [s["tipo"] for s in salida])
        objeto = v.get("objeto") if v.get("objeto") in OBJETOS else OBJETOS[i % len(OBJETOS)]
        esc = v.get("escenario") if v.get("escenario") in ESCENARIOS else ESCENARIOS[(i * 5) % len(ESCENARIOS)]
        if esc == previo:
            esc = ESCENARIOS[(ESCENARIOS.index(esc) + 1 + i) % len(ESCENARIOS)]
            esc = esc if esc != previo else ESCENARIOS[(ESCENARIOS.index(esc) + 1) % len(ESCENARIOS)]
        if tipo in ("figura", "objeto", "interaccion"):
            lado = -lado
        dichas = [(toks[n], tt[n]) for n in range(len(toks)) if a <= tt[n] < b or (i == 0 and tt[n] < b)]
        salida.append({
            "ini": round(a, 3), "fin": round(b, 3), "tipo": tipo, "escenario": "mapa" if tipo == "mapa" else "plano" if tipo in DIAGRAMAS else esc,
            "pose": v.get("pose") if v.get("pose") in observador.POSES else "stand", "objeto": objeto,
            "nodos": _nodos(v), "datos": _datos(v), "unidad": str(v.get("unidad") or "")[:12], "clave": v.get("clave") or _limpia(toks[k]).upper(),
            "tclave": round(max(0.0, tt[k] - a - 0.05), 3), "color": v.get("color") or "amarillo",
            "acento": bool(v.get("acento")), "etiqueta": v.get("etiqueta", ""), "camara": CAMARAS[i % len(CAMARAS)],
            "semilla": 1000 + i * 37, "lado": lado,
            "palabras": [{"w": w, "t": round(max(0.0, t - a), 3)} for w, t in dichas],
        })
        previo = salida[-1]["escenario"]
    return salida


def _autotest():
    texto = "El canal abrió en 1914 y cambió el comercio mundial para siempre gracias a sus esclusas gigantes"
    pal = [(i * 0.5, i * 0.5 + 0.4, w) for i, w in enumerate(texto.split())]
    vis = [{"clave": "canal", "tipo": "mapa"}, {"clave": "1914", "tipo": "cifra"}, {"clave": "comercio"}, {"clave": "esclusas"}]
    plan = planificar(texto, vis, pal, len(pal) * 0.5)
    durs = [e["fin"] - e["ini"] for e in plan]
    assert plan[0]["ini"] == 0 and abs(plan[-1]["fin"] - len(pal) * 0.5) < 1e-6, plan
    assert all(MIN_RELLENO - 1e-6 <= d <= MAX_ESC + 1e-6 for d in durs), durs
    assert [e["clave"] for e in plan][:3] == ["canal", "1914", "comercio"], [e["clave"] for e in plan]
    assert sum(len(e["palabras"]) for e in plan) == len(pal)  # cada palabra aparece una vez en pantalla
    seguidos = [{"clave": w, "tipo": "escala" if j % 3 == 0 else "objeto"} for j, w in enumerate(texto.split()[::2])]
    tipos = [e["tipo"] for e in planificar(texto, seguidos, pal, len(pal) * 0.5)]
    assert all(a != b for a, b in zip(tipos, tipos[1:])) and "escala" not in tipos, tipos  # escala sin datos: no se dibuja
    assert _num("316.907") == 316907 and _num("0,36") == 0.36 and _num(82) == 82 and _num("n/d") is None
    assert _tipo({"tipo": "escala", "datos": [{"n": "A", "v": "1"}, {"n": "B", "v": 2}]}, ["objeto"]) == "escala"
    assert _tipo({"tipo": "figura"}, ["interaccion", "cifra"]) == "objeto"
    assert _tipo({"tipo": "escala", "clave": "1855", "datos": [{"n": "a", "v": 1850}, {"n": "b", "v": 1855}]}, []) == "cifra"


_autotest()


# ------------------------------------------------------------------ render
def _abrir(pw, w, h):
    b = pw.chromium.launch(args=["--disable-gpu-vsync", "--force-color-profile=srgb"])
    pg = b.new_page(viewport={"width": w, "height": h})
    pg.goto(PLANTILLA.as_uri())
    pg.wait_for_load_state("networkidle")  # fuentes de Google
    pg.evaluate("c => init(c)", {"poses": {n: r.as_uri() for n, r in observador.asegurar().items()}})
    return b, pg


def _cuadros(e):
    return round(e["fin"] * FPS) - round(e["ini"] * FPS)  # por instantes absolutos: sin deriva acumulada


def _trozo(escenas, modo, ruta):
    """Un proceso: su propio Chromium + FFmpeg para un tramo contiguo de escenas (solo video)."""
    w, h = FORMATOS[modo]
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                           "-r", str(FPS), "-g", str(FPS), str(ruta)], stdin=subprocess.PIPE)
    try:
        with sync_playwright() as pw:
            b, pg = _abrir(pw, w, h)
            cdp = pg.context.new_cdp_session(pg)
            for e in escenas:
                pg.evaluate("e => mostrar(e)", e)
                for f in range(_cuadros(e)):
                    pg.evaluate("t => setT(t)", f / FPS)
                    img = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 92, "optimizeForSpeed": True})
                    ff.stdin.write(base64.b64decode(img["data"]))
            b.close()
    finally:
        ff.stdin.close()
        ff.wait()
    if ff.returncode:
        raise RuntimeError(f"FFmpeg falló en {ruta}")
    return ruta


def renderizar(escenas, modo, salida, audio=None, procesos=None):
    """Renderiza las escenas planificadas a MP4 H.264 60 fps en paralelo por tramos (con el audio si se da)."""
    # el pintado por software de Chromium es el cuello de botella (~110 ms/cuadro): un proceso por cada 2 núcleos
    procesos = procesos or max(1, min(8, (os.cpu_count() or 2) // 2))
    total = sum(_cuadros(e) for e in escenas)
    tramos, actual, acum = [], [], 0
    for e in escenas:  # tramos contiguos de ~igual número de cuadros
        actual.append(e)
        acum += _cuadros(e)
        if acum >= total * (len(tramos) + 1) / procesos and len(tramos) < procesos - 1:
            tramos.append(actual)
            actual = []
    tramos = [t for t in tramos + [actual] if t]
    salida = Path(salida)
    rutas = [salida.with_name(f"{salida.stem}_t{i:02d}.mp4") for i in range(len(tramos))]
    t0 = time.time()
    print(f"  [{modo}] {total} cuadros en {len(tramos)} procesos...")
    with ProcessPoolExecutor(len(tramos)) as ex:
        list(ex.map(_trozo, tramos, [modo] * len(tramos), rutas))
    print(f"  [{modo}] render {time.time() - t0:.0f}s ({(time.time() - t0) / total * 1000:.0f} ms/cuadro efectivos)")
    lista = salida.with_name(salida.stem + "_lista.txt")
    lista.write_text("".join(f"file '{r.name}'\n" for r in rutas), encoding="utf-8")
    mudo = salida.with_name(salida.stem + "_mudo.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
                    "-movflags", "+faststart", str(mudo)], check=True)
    for r in rutas + [lista]:
        r.unlink()
    if audio:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mudo), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(salida)], check=True)
        mudo.unlink()
    else:
        mudo.replace(salida)
    return Path(salida)


def miniatura(datos, salida):
    """Miniatura 1280x720 de alto contraste: {texto, resaltar, escenario, tipo, pose|objeto, color}. JPEG < 2 MB."""
    with sync_playwright() as pw:
        b, pg = _abrir(pw, 1280, 720)
        pg.evaluate("d => miniatura(d)", datos)
        pg.screenshot(path=str(salida), type="jpeg", quality=92)
        b.close()
    assert Path(salida).stat().st_size < 2_000_000, "YouTube rechaza miniaturas de más de 2 MB"
    return Path(salida)


DEMO_NARRACION = ("Un barco de 300 metros tiene que subir una montaña sin salir del agua. Así funciona el Canal de Panamá, "
                  "inaugurado en 1914: sus esclusas elevan cada buque 26 metros hasta el lago Gatún, en mitad de la selva. "
                  "Pero ese ascensor tiene un precio, porque cada travesía gasta casi 200 millones de litros de agua dulce, "
                  "y por eso, cuando no llueve, el comercio mundial entero se preocupa.")
DEMO = [
    {"clave": "300 metros", "tipo": "objeto", "objeto": "barco", "escenario": "oceano"},
    {"clave": "montaña", "tipo": "figura", "pose": "point", "escenario": "paisaje"},
    {"clave": "agua", "tipo": "objeto", "objeto": "presa", "escenario": "fabrica"},
    {"clave": "1914", "tipo": "cifra", "escenario": "archivo"},
    {"clave": "26 metros", "tipo": "esquema", "nodos": ["Océano", "Esclusas", "Lago Gatún"], "escenario": "oficina"},
    {"clave": "Gatún", "tipo": "mapa", "etiqueta": "PANAMÁ · 9°N"},
    {"clave": "ascensor", "tipo": "objeto", "objeto": "engranaje", "escenario": "fabrica"},
    {"clave": "200 millones", "tipo": "cifra", "color": "azul", "escenario": "oceano"},
    {"clave": "llueve", "tipo": "figura", "pose": "worried", "escenario": "paisaje"},
    {"clave": "comercio", "tipo": "objeto", "objeto": "globo", "escenario": "archivo"},
]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", required=True)
    ap.add_argument("--formatos", nargs="+", default=["largo", "short"], choices=list(FORMATOS))
    a = ap.parse_args()
    import json
    import voz
    out = RAIZ / "salida" / "demo"
    out.mkdir(parents=True, exist_ok=True)
    palabras = voz.narrar(DEMO_NARRACION, out / "voz.mp3")  # una sola toma continua
    dur = voz.masterizar(out / "voz.mp3", palabras[-1][1], out / "voz.m4a")
    print(f"Voz: {dur:.2f}s, {voz.lufs(out / 'voz.m4a'):.1f} LUFS, última palabra termina en {palabras[-1][1]:.2f}s")
    plan = planificar(DEMO_NARRACION, DEMO, palabras, dur)
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Escenas:", " | ".join(f"{e['fin'] - e['ini']:.2f}s {e['clave']}" for e in plan))
    for modo in a.formatos:
        print(renderizar(plan, modo, out / f"demo_{modo}.mp4", audio=out / "voz.m4a"))
    print(miniatura({"texto": "El ascensor que mueve el planeta", "resaltar": "planeta", "escenario": "oceano",
                     "tipo": "objeto", "objeto": "barco"}, out / "miniatura.jpg"))
