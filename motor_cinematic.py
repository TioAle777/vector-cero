"""Motor 2.5D cinematográfico de Vector Cero: plantillas/cinematic.html + Playwright/Chromium -> FFmpeg a 60 fps.

Cada fotograma es determinista (setT congela cámara, animaciones y grano en el instante t) y se captura por CDP.

python motor_cinematic.py --demo     prueba local: voz real + video horizontal, Short vertical y miniatura en salida/demo/
"""
import argparse
import base64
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
TIPOS = {"figura", "cifra", "mapa", "esquema", "objeto"}
OBJETOS = ["barco", "presa", "cable", "engranaje", "contenedor", "torre", "globo"]  # = OBJ en cinematic.html
CAMARAS = ["dolly", "panl", "grua", "retro", "panr"]
VACIAS = set("""cuando porque aunque mientras entonces tambien donde desde hasta sobre entre contra durante
para pero como esto esta este estos estas aquel ellos ellas nosotros tiene tienen puede pueden hacer hace cada todo
toda todos todas otro otra otros otras mismo misma solo siempre nunca ahora antes despues sino segun hoy aqui alli
necesario necesarios necesaria necesarias gran grande grandes muy mas menos""".split())
MAX_ESC, MIN_ESC, GANCHO, MAX_GANCHO = 3.0, 1.3, 5.0, 2.0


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


def _destacada(tokens):
    """Palabra clave de un trozo sin clave propia: la cifra si la hay; si no, la palabra más larga."""
    limpias = [t.strip(".,;:¡!¿?«»\"()") for t in tokens]
    nums = [t for t in limpias if re.search(r"\d", t)]
    utiles = [t for t in limpias if norm(t) not in VACIAS] or limpias
    return (nums[0] if nums else max(utiles, key=len)).upper()


def planificar(escenas, palabras, dur):
    """escenas del guion [{texto, clave, tipo, ...}] -> escenas con ini/fin/tclave/palabras listas para renderizar."""
    toks = [e["texto"].split() for e in escenas]
    planos = [t for ts in toks for t in ts]
    tt = tiempos_tokens(planos, palabras)
    piezas, k = [], 0  # cada pieza: escena base + lista de (token, tiempo)
    for e, ts in zip(escenas, toks):
        piezas.append({**e, "_t": list(zip(ts, tt[k:k + len(ts)]))})
        k += len(ts)
    piezas = [p for p in piezas if p["_t"]]

    def ini(i):
        return 0.0 if i == 0 else piezas[i]["_t"][0][1]

    def fin(i):
        return dur if i == len(piezas) - 1 else ini(i + 1)

    i = 0
    while i < len(piezas):  # partir escenas largas (más cortas durante el gancho)
        limite = MAX_GANCHO if ini(i) < GANCHO else MAX_ESC
        tk = piezas[i]["_t"]
        minimo = 1.0 if ini(i) < GANCHO else MIN_ESC  # ninguna mitad puede quedar en un parpadeo
        cortes = [c for c in range(1, len(tk)) if tk[c][1] - ini(i) >= minimo and fin(i) - tk[c][1] >= minimo]
        if fin(i) - ini(i) > limite and cortes:
            medio = (ini(i) + fin(i)) / 2 if ini(i) >= GANCHO else ini(i) + min(1.5, (fin(i) - ini(i)) / 2)
            corte = min(cortes, key=lambda c: abs(tk[c][1] - medio))
            a, b = tk[:corte], tk[corte:]
            clave_a = piezas[i].get("clave", "")
            en_a = any(norm(clave_a.split()[0]) in norm(t) for t, _ in a) if clave_a else False
            p1 = {**piezas[i], "_t": a, "clave": clave_a if en_a else _destacada([t for t, _ in a])}
            p2 = {**piezas[i], "_t": b, "_hija": True, "clave": clave_a if (clave_a and not en_a) else _destacada([t for t, _ in b])}
            piezas[i:i + 1] = [p1, p2]
            continue
        i += 1
    i = 0
    while i < len(piezas) - 1:  # unir escenas demasiado cortas con la siguiente si cabe
        if fin(i) - ini(i) < MIN_ESC and fin(i + 1) - ini(i) <= MAX_ESC and ini(i) >= GANCHO:
            piezas[i]["_t"] += piezas.pop(i + 1)["_t"]
            continue
        i += 1
    salida, previo, lado = [], None, 1
    for i, p in enumerate(piezas):
        a, b = ini(i), fin(i)
        tipo = p.get("tipo") if p.get("tipo") in TIPOS else "objeto"
        objeto = p.get("objeto") if p.get("objeto") in OBJETOS else OBJETOS[i % len(OBJETOS)]
        if p.get("_hija"):  # la segunda mitad de una escena partida cambia de plano (nunca a figura: no saturar)
            tipo = "objeto" if tipo != "objeto" else ("cifra" if re.search(r"\d", p.get("clave", "")) else "figura")
            objeto = OBJETOS[(OBJETOS.index(objeto) + 1 + i) % len(OBJETOS)]
        if tipo == "figura" and any(s["tipo"] == "figura" for s in salida[-2:]):  # máx. 1 de cada 3
            tipo = "objeto"
        if tipo == "objeto" and salida and salida[-1]["tipo"] == "objeto" and salida[-1]["objeto"] == objeto:
            objeto = OBJETOS[(OBJETOS.index(objeto) + 1) % len(OBJETOS)]
        esc = p.get("escenario") if p.get("escenario") in ESCENARIOS else ESCENARIOS[i % len(ESCENARIOS)]
        if esc == previo or (tipo == "mapa" and previo == "mapa"):
            esc = ESCENARIOS[(ESCENARIOS.index(esc) + 1 + i) % len(ESCENARIOS)]
            esc = esc if esc != previo else ESCENARIOS[(ESCENARIOS.index(esc) + 1) % len(ESCENARIOS)]
        clave = p.get("clave") or ""
        if not re.search(r"\d", clave) and (norm(clave) in VACIAS or norm(clave).endswith("mente")):
            clave = ""  # clave débil del guionista: mejor la palabra con más peso del fragmento
        clave = clave or _destacada([t for t, _ in p["_t"]])
        primera = norm(clave.split()[0]) if clave.split() else ""
        tclave = next((t for tok, t in p["_t"] if primera and primera in norm(tok)), a) - a
        if tipo in ("figura", "objeto"):
            lado = -lado
        salida.append({
            "ini": round(a, 3), "fin": round(b, 3), "tipo": tipo, "escenario": "mapa" if tipo == "mapa" else esc,
            "pose": p.get("pose") if p.get("pose") in observador.POSES else "stand", "objeto": objeto, "nodos": p.get("nodos") or [],
            "clave": clave, "tclave": round(max(0.0, tclave - 0.05), 3), "color": p.get("color") or "amarillo",
            "acento": bool(p.get("acento")), "etiqueta": p.get("etiqueta", ""), "camara": CAMARAS[i % len(CAMARAS)],
            "semilla": 1000 + i * 37, "lado": lado,
            "palabras": [{"w": tok, "t": round(max(0.0, t - a), 3)} for tok, t in p["_t"]],
        })
        previo = salida[-1]["escenario"]
    return salida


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


DEMO = [
    {"texto": "Un barco de 300 metros", "clave": "300 metros", "tipo": "objeto", "objeto": "barco", "escenario": "oceano"},
    {"texto": "tiene que subir una montaña.", "clave": "MONTAÑA", "tipo": "figura", "pose": "point", "escenario": "paisaje"},
    {"texto": "Sin salir del agua.", "clave": "AGUA", "tipo": "objeto", "objeto": "presa", "escenario": "fabrica"},
    {"texto": "Es el Canal de Panamá, inaugurado en 1914.", "clave": "1914", "tipo": "cifra", "escenario": "archivo"},
    {"texto": "Sus esclusas elevan cada buque 26 metros", "clave": "26 metros", "tipo": "esquema",
     "nodos": ["Océano", "Esclusas", "Lago Gatún"], "escenario": "oficina"},
    {"texto": "hasta el lago Gatún, en mitad de la selva.", "clave": "GATÚN", "tipo": "mapa", "etiqueta": "PANAMÁ · 9°N"},
    {"texto": "Y cada travesía gasta casi 200 millones de litros de agua dulce.", "clave": "200 millones", "tipo": "cifra",
     "color": "azul", "escenario": "oceano"},
    {"texto": "Por eso, cuando no llueve, el comercio mundial se preocupa.", "clave": "COMERCIO", "tipo": "figura",
     "pose": "worried", "escenario": "oficina"},
    {"texto": "Un ascensor de agua que mueve el planeta.", "clave": "PLANETA", "tipo": "objeto", "objeto": "globo", "escenario": "archivo"},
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
    palabras = voz.narrar(" ".join(e["texto"] for e in DEMO), out / "voz.mp3")
    dur = voz.masterizar(out / "voz.mp3", palabras[-1][1], out / "voz.m4a")
    print(f"Voz: {dur:.2f}s, {voz.lufs(out / 'voz.m4a'):.1f} LUFS, última palabra termina en {palabras[-1][1]:.2f}s")
    plan = planificar(DEMO, palabras, dur)
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Escenas:", " | ".join(f"{e['fin'] - e['ini']:.2f}s {e['clave']}" for e in plan))
    for modo in a.formatos:
        print(renderizar(plan, modo, out / f"demo_{modo}.mp4", audio=out / "voz.m4a"))
    print(miniatura({"texto": "El ascensor que mueve el planeta", "resaltar": "planeta", "escenario": "oceano",
                     "tipo": "objeto", "objeto": "barco"}, out / "miniatura.jpg"))
