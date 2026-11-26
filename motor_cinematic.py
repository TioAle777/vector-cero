"""Motor de animación explicativa de ALESSANDRO (ALESSANDRO CINEMATIC): plantillas/cinematic.html + Playwright/Chromium -> FFmpeg a 60 fps.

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
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright
import media_tools
import sfx

RAIZ = Path(__file__).parent
PLANTILLA = RAIZ / "plantillas" / "cinematic_editorial.html"
FPS = 60
FORMATOS = {"largo": (1920, 1080), "short": (1080, 1920)}
ESCENARIOS = {  # lienzo ilustrado (ESC en cinematic.html) -> raíces temáticas de los 5 pilares de ALESSANDRO
    "rascacielos": "rascacielos edificio torre corporacion empresa dinero banco riqueza finanzas mercado sociedad poder wall street capital",
    "red": "red electric apagon central energia tecnologia comunicacion internet control conexion algoritmo informacion",
    "cable": "cable submarino internet fibra telegraf geopolitica espionaje vigilancia satelite",
    "puerto": "puerto contenedor naviera muelle carguero comercio economia riqueza mercado aduana",
    "gravedad": "gravedad caida newton fisica acantilado mente psicologia cerebro sesgo decision juicio razon pensamiento",
    "acueducto": "acueducto acuifero pozo riego agua roma imperio historia civilizacion marco aurelio antiguedad",
    "presa": "presa embalse hidroelectric represa pantano poder imperio contencion barrera fuerza",
    "puente": "puente colgante golden estrecho alianza historia estrategia guerra diplomacia tratado",
    "tunel": "tunel montana gotardo mina tuneladora excav disciplina habito introspeccion obstaculo esfuerzo",
    "tren": "tren ferrocarril velocidad shinkansen viaducto revolucion progreso tiempo maquina",
    "esclusa": "esclusa canal panama gatun suez movilidad ascenso trampa escala social",
    "geotermica": "geotermi volcan magma islandia vapor energia transformacion crisis colapso",
}
ACCIONES = ["observar", "senalar", "palanca", "nadar", "caminar", "excavar", "sorpresa", "preocupado", "celebrar"]  # = ACC
ACTOS = (0.25, 0.55, 0.80)  # 1 obra intacta / problema · 2 corte en rayos X · 3 mecanismo de cerca · 4 obra completa
VACIAS = set("""cuando porque aunque mientras entonces tambien donde desde hasta sobre entre contra durante
para pero como esto esta este estos estas aquel ellos ellas nosotros tiene tienen puede pueden hacer hace cada todo
toda todos todas otro otra otros otras mismo misma solo siempre nunca ahora antes despues sino segun hoy aqui alli
necesario necesarios necesaria necesarias gran grande grandes muy mas menos mediante traves dicho dicha dichos
aquel aquella aquellos aquellas comenzo avanzo culmino logro lograron hacia tras ante bajo""".split())
MIN_ESC, MAX_ESC = 2.2, 4.0   # la cámara se queda 2,2-4 s en cada zona del lienzo antes de moverse a otra
MIN_RELLENO = 1.8              # tolerancia al partir huecos de 4,0-4,4 s (no caben dos esperas de 2,2)
ANTICIPO = 0.12                # la cámara arranca un instante antes de que suene la palabra clave
MICRO_MAX = 2.2                # ritmo viral: ningún micro-plano dura más de 2,2 s (cada foco se parte en cortes)
MICRO_MIN = 0.9                # ni menos de 0,9 s: un corte más corto se ve como un parpadeo
CAMARAS = ("general", "observador", "detalle", "contrapicado")  # ángulos que alternan en cada corte (cinematic_editorial.html)
SFX_VOLUMEN = 0.16             # efectos muy por debajo de la locución (-16 dB aprox.)

# Dibujo de cada plano (ICONOS / FIGURAS_EXTRA en cinematic_editorial.html) -> raíces de los sustantivos que lo piden.
# Raíces de 3 letras o menos solo cuentan como palabra exacta («red» no casa con «reducir»).
MOTIVOS = {
    "prision": "carcel prision celda reja rejas preso presos prisioner recluso guardia guardias penitenc mazmorra encarcel cautiv",
    "cerebro": "cerebr mente mental neuron psicolog pensamient memori cognitiv conscien sesgo",
    "reloj_arena": "arena paciencia esperar espera",
    "reloj": "reloj hora horas minuto minutos segundo segundos tiempo plazo",
    "moneda": "moneda monedas oro dolar dolares euro euros peso pesos precio precios",
    "dinero": "dinero billete billetes riqueza rico ricos fortuna salario sueldo deuda deudas credito prestamo ahorro inversion capital pago",
    "balanza": "ley leyes justicia juez jueces tribunal juicio derecho legal equilibr igualdad",
    "ojo": "ojo ojos vigil observ mirada mirar espia camara camaras vista",
    "cadena": "cadena cadenas control esclav obedien sumision someti atad tortur",
    "corona": "corona rey reina reyes monarca imperio imperios emperador poder trono dinastia faraon autorid",
    "escudo": "escudo seguridad defensa proteg segur",
    "fabrica": "fabrica industri obrero obreros trabajador trabajadores produccion maquina",
    "planeta": "planeta mundo mundial tierra global globo",
    "mapa": "mapa pais paises territorio frontera fronteras region continente nacion naciones",
    "cohete": "cohete espacio ciencia cientific experiment invento tecnolog luna",
    "banco": "banco bancos bolsa mercado mercados financ economi comercio",
    "rascacielos": "edificio edificios rascaciel ciudad ciudades torre corporacion empresa empresas",
    "grafica_caida": "caida cayo cae caen cayer desplom quiebra crisis perdida perdidas colapso descens hundi",
    "grafica_subida": "crecimiento crecio crece aumento aumentos subida subio auge exito record",
    "megafono": "megafono propaganda discurso anuncio grito protesta mensaje",
    "llave": "llave clave secreto solucion acceso",
    "candado": "candado cerrado bloque prohib censura restric",
    "espada": "guerra guerras batalla soldado soldados ejercito arma armas ataque violencia combate conquista",
    "bandera": "bandera patria revolucion independencia partido",
    "multitud": "personas gente sociedad pueblo multitud poblacion ciudadano ciudadanos estudiante estudiantes grupo voluntario voluntarios participante",
    "fuego": "fuego incendi llama llamas quemar furia",
    "rayo": "energia electric rayo descarga",
    "bombilla": "idea ideas descubr creativ genio",
    "engranaje": "mecanismo sistema sistemas engranaje proceso motor funciona",
    "barco": "barco barcos buque buques navio flota armada naval bote botes lancha lanchas salvavida naufrag trasatlantic titanic mar oceano puerto canal esclusa esclusas",
    "documento": "documento contrato tratado firma carta acuerdo informe",
    "piramide": "piramide egipto jerarquia",
    "columna": "roma romano romanos grecia griego antigu civilizacion templo senado",
    "corazon": "corazon amor emocion emociones sentimiento felicidad",
    "casa": "casa hogar familia vivienda",
    "lapida": "muerte muerto muertos murio morir victima victimas tumba",
    "tren": "tren trenes ferrocarril locomotora",
    "gota": "agua lluvia rio sequia",
    "iceberg": "iceberg icebergs hielo glaciar polar",
    "habito": "habito habitos rutina costumbre",
    "linea_tiempo": "historia historico cronolog evolucion etapa",
    "decision": "decision elegir eleccion dilema opcion",
    "telefono": "telefono movil pantalla notificacion",
    "libro": "libro libros leer lectura estudio aprender escuela universidad",
    "red": "red internet conexion conectad algoritmo",
    "espejo": "identidad espejo personalidad",
}
FIGURAS = set(MOTIVOS) | {"calendario", "cifra", "titular"}  # calendario: años · cifra: contador · titular: tipografía
_RAICES = [(m, r) for m, raices in MOTIVOS.items() for r in raices.split()]

TIPOS_VISUALES = ("habito", "tiempo", "decision", "dato", "identidad", "atencion", "estudio", "sistema", "simbolo")
PLANOS = ("general", "detalle", "cenital", "perfil", "macro")
ALTERNATIVAS_VISUALES = {
    "habito": ("atencion", "identidad", "dato"),
    "tiempo": ("dato", "estudio", "sistema"),
    "decision": ("dato", "identidad", "tiempo"),
    "dato": ("decision", "sistema", "tiempo"),
    "identidad": ("habito", "estudio", "decision"),
    "atencion": ("sistema", "habito", "decision"),
    "estudio": ("identidad", "tiempo", "dato"),
    "sistema": ("dato", "atencion", "decision"),
    "simbolo": ("dato", "decision", "habito"),
}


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


def escenario_para(pedido, texto):
    """El lienzo del video: el que pide Gemini si existe; si no, el que más delatan el tema y la narración."""
    if pedido in ESCENARIOS:
        return pedido
    t = unicodedata.normalize("NFKD", str(texto).lower()).encode("ascii", "ignore").decode()
    return max(ESCENARIOS, key=lambda e: sum(t.count(w) for w in ESCENARIOS[e].split()))


def tipo_visual(clave, indice=0, sugerido=None):
    """Asigna un motivo editorial según el concepto; los anclajes genéricos alternan recursos visuales."""
    if sugerido in TIPOS_VISUALES:
        return sugerido
    t = norm(clave)
    grupos = (
        ("habito", ("habito", "rutina", "disciplina", "repet", "constancia", "costumbre")),
        ("tiempo", ("tiempo", "ano", "mes", "dia", "hora", "siglo", "historia", "antes", "despues")),
        ("decision", ("decision", "elegir", "eleccion", "dilema", "opcion", "camino", "alternativa")),
        ("dato", ("dato", "numero", "porcentaje", "estadistica", "medir", "crecio", "cifra", "mill")),
        ("identidad", ("identidad", "persona", "quien", "caracter", "respeto", "yo", "cuerpo")),
        ("atencion", ("atencion", "telefono", "notificacion", "dopamina", "distraccion", "pantalla", "redes")),
        ("estudio", ("estudio", "libro", "leer", "aprender", "memoria", "cuaderno", "examen")),
        ("sistema", ("red", "sistema", "conexion", "algoritmo", "mecanismo", "proceso", "cerebro")),
    )
    for tipo, palabras in grupos:
        if any(p in t for p in palabras):
            return tipo
    if re.search(r"\d", str(clave)):
        return "dato"
    return TIPOS_VISUALES[indice % len(TIPOS_VISUALES)]


def motivos_de(texto):
    """Dibujos que piden los sustantivos del texto, en el orden en que aparecen."""
    out = []
    for w in str(texto).split():
        n = norm(w)
        hits = [(len(r), m) for m, r in _RAICES if n == r or (len(r) > 3 and n.startswith(r))]
        m = max(hits)[1] if hits else None  # la raíz más larga: «armada» es barco, no «arma»
        if m and m not in out:
            out.append(m)
    return out


def motivo_para(clave, frase, sugerido=None, previo=None):
    """El dibujo literal del plano: sustantivo de la clave > cifra/año de la clave > el que eligió Gemini > sustantivo
    de la frase > tipografía de la propia palabra. Nunca un gráfico genérico de relleno."""
    cand = motivos_de(clave)
    if cand:
        return cand[0]  # el sustantivo de la propia clave manda, aunque repita dibujo
    if re.search(r"\d", str(clave)):
        graf = [m for m in motivos_de(frase) if m.startswith("grafica")]
        cand = graf or (["calendario"] if re.search(r"\b1\d{3}\b|\b20\d{2}\b", str(clave)) else ["cifra"])
    cand += [sugerido] if sugerido in FIGURAS else []
    cand += motivos_de(frase) or ["titular"]
    cand = list(dict.fromkeys(cand))
    return next((m for m in cand if m != previo), cand[0])  # el mismo dibujo dos planos seguidos solo si no hay otro


# ------------------------------------------------------------------ ilustración generativa por escena (svg_escena de Gemini)
SVG_PALETA = ("#F2F0EA", "#F5C400", "#242424", "#38BDF8", "#EF4444")
SVG_ANIM = ("anim-trazar", "anim-flotar", "anim-pulso", "anim-subir")
SVG_FORMAS = {"path", "circle", "rect", "line", "polygon", "polyline", "ellipse"}
SVG_MAX_ELEMENTOS, SVG_MAX_TEXTO, SVG_MIN_VISIBLES = 80, 20000, 4
_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?", re.I)
_PATH_OK = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9eE\s,.+-]{1,4000}")
_NOMBRES = {"white": "#F2F0EA", "black": "#242424", "red": "#EF4444", "yellow": "#F5C400", "gold": "#F5C400",
            "blue": "#38BDF8", "skyblue": "#38BDF8", "gray": "#242424", "grey": "#242424"}


def _color(v):
    """Color -> el más cercano de la paleta ('none' se respeta); None si no es un color reconocible (se ignora)."""
    v = str(v or "").strip().lower()
    v = _NOMBRES.get(v, v).lower()
    if v in ("none", "transparent"):
        return "none"
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", v)
    if not m:
        return None
    h = m[1] if len(m[1]) == 6 else "".join(c * 2 for c in m[1])
    rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return min(SVG_PALETA, key=lambda p: sum((int(p[1 + 2 * i:3 + 2 * i], 16) - rgb[i]) ** 2 for i in range(3)))


def _mult(m, n):  # matriz SVG/canvas [a b c d e f]: aplica n y luego m
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return [a * A + c * B, b * A + d * B, a * C + c * D, b * C + d * D, a * E + c * F + e, b * E + d * F + f]


def _matriz(tr, m):
    for nombre, args in re.findall(r"(matrix|translate|scale|rotate)\s*\(([^)]*)\)", tr or ""):
        a = [float(x) for x in _NUM.findall(args)]
        if nombre == "translate":
            n = [1, 0, 0, 1, a[0] if a else 0, a[1] if len(a) > 1 else 0]
        elif nombre == "scale":
            n = [a[0] if a else 1, 0, 0, a[1] if len(a) > 1 else (a[0] if a else 1), 0, 0]
        elif nombre == "rotate":
            g = math.radians(a[0] if a else 0)
            c, s = math.cos(g), math.sin(g)
            cx, cy = (a[1], a[2]) if len(a) > 2 else (0, 0)
            n = [c, s, -s, c, cx - c * cx + s * cy, cy - s * cx - c * cy]
        else:
            n = a if len(a) == 6 else [1, 0, 0, 1, 0, 0]
        m = _mult(m, n)
    return m


def _f(el, nombre, defecto=0.0):
    try:
        v = float(_NUM.match(str(el.get(nombre, defecto)).strip()).group())
        return v if math.isfinite(v) else defecto
    except (AttributeError, ValueError):
        return defecto


def _trazado(tag, el):
    """Toda forma permitida -> trazado 'd' (el navegador solo recibe trazados, nunca SVG) + centro aproximado."""
    g = lambda v: f"{v:.5g}"
    if tag == "path":
        d = " ".join(str(el.get("d", "")).split())
        if not _PATH_OK.fullmatch(d) or not re.match(r"\s*[Mm]", d):
            return None
        nums = [float(x) for x in _NUM.findall(d)][:200]
        pares = list(zip(nums[::2], nums[1::2])) or [(200, 200)]
        return d, [sum(p[0] for p in pares) / len(pares), sum(p[1] for p in pares) / len(pares)]
    if tag in ("circle", "ellipse"):
        cx, cy = _f(el, "cx"), _f(el, "cy")
        rx = _f(el, "r") if tag == "circle" else _f(el, "rx")
        ry = rx if tag == "circle" else _f(el, "ry")
        if rx <= 0 or ry <= 0:
            return None
        return f"M{g(cx - rx)} {g(cy)}a{g(rx)} {g(ry)} 0 1 0 {g(2 * rx)} 0a{g(rx)} {g(ry)} 0 1 0 {g(-2 * rx)} 0Z", [cx, cy]
    if tag == "rect":
        x, y, w, h = _f(el, "x"), _f(el, "y"), _f(el, "width"), _f(el, "height")
        return (f"M{g(x)} {g(y)}h{g(w)}v{g(h)}h{g(-w)}Z", [x + w / 2, y + h / 2]) if w > 0 and h > 0 else None
    if tag == "line":
        x1, y1, x2, y2 = (_f(el, k) for k in ("x1", "y1", "x2", "y2"))
        return f"M{g(x1)} {g(y1)}L{g(x2)} {g(y2)}", [(x1 + x2) / 2, (y1 + y2) / 2]
    nums = [float(x) for x in _NUM.findall(str(el.get("points", "")))][:400]
    pares = list(zip(nums[::2], nums[1::2]))
    if len(pares) < 2:
        return None
    d = "M" + "L".join(f"{g(x)} {g(y)}" for x, y in pares) + ("Z" if tag == "polygon" else "")
    return d, [sum(p[0] for p in pares) / len(pares), sum(p[1] for p in pares) / len(pares)]


def svg_a_dibujo(svg):
    """Validador estricto de svg_escena: solo <svg viewBox="0 0 400 400"> con path, circle, rect, line, polygon, polyline,
    ellipse, g y text; colores llevados a la paleta; clases de animación conocidas. Devuelve una lista de trazos para el
    lienzo (nada de SVG llega al navegador) o None si no vale -> el plano cae al motivo de iconos o a la tipografía."""
    if not isinstance(svg, str) or not svg.strip() or len(svg) > SVG_MAX_TEXTO:
        return None
    s = re.sub(r"^\s*<\?xml[^>]*\?>", "", svg.strip())
    if re.search(r"<[!?]", s):  # DOCTYPE, entidades, CDATA, comentarios o instrucciones: fuera (sin billion laughs)
        return None
    try:
        raiz = ET.fromstring(s)
    except ET.ParseError:
        return None
    local = lambda el: el.tag.split("}", 1)[-1] if isinstance(el.tag, str) else ""
    if local(raiz) != "svg" or (raiz.tag.startswith("{") and not raiz.tag.startswith("{http://www.w3.org/2000/svg}")):
        return None
    if [float(x) for x in _NUM.findall(raiz.get("viewBox", ""))] != [0, 0, 400, 400]:
        return None
    out = []

    def recorrer(el, hereda):
        for hijo in el:
            tag = local(hijo)
            if len(out) >= SVG_MAX_ELEMENTOS or (tag not in SVG_FORMAS and tag not in ("g", "text")):
                continue  # etiqueta no permitida: se descarta con todo su contenido
            clase = next((c for c in str(hijo.get("class", "")).split() if c in SVG_ANIM), hereda["a"])
            est = {"m": _matriz(hijo.get("transform"), hereda["m"]), "a": clase,
                   "o": hereda["o"] * min(1.0, max(0.0, _f(hijo, "opacity", 1.0)))}
            for k in ("fill", "stroke"):
                c = _color(hijo.get(k))
                est[k] = c if c else hereda[k]
            est["w"] = min(40.0, max(0.5, _f(hijo, "stroke-width", hereda["w"])))
            if tag == "g":
                recorrer(hijo, est)
                continue
            base = {"o": round(est["o"], 3), "a": est["a"]}
            if est["m"] != [1, 0, 0, 1, 0, 0]:
                base["m"] = [round(v, 4) for v in est["m"]]
            if tag == "text":
                txt = " ".join("".join(hijo.itertext()).split())[:32]
                if txt:
                    out.append({**base, "t": txt, "x": _f(hijo, "x"), "y": _f(hijo, "y"),
                                "fs": min(90.0, max(8.0, _f(hijo, "font-size", 24))), "f": est["fill"] or "#242424",
                                "ta": {"middle": "center", "end": "right"}.get(hijo.get("text-anchor"), "left"),
                                "fw": 900 if str(hijo.get("font-weight", "")).strip() in ("bold", "700", "800", "900") else 700,
                                "c": [_f(hijo, "x"), _f(hijo, "y")]})
                continue
            r = _trazado(tag, hijo)
            if r:
                relleno = est["fill"] or ("none" if tag in ("line", "polyline") else "#242424")  # relleno por defecto del SVG
                out.append({**base, "d": r[0], "c": [round(v, 2) for v in r[1]], "f": relleno, "s": est["stroke"] or "none", "w": est["w"]})

    recorrer(raiz, {"m": [1, 0, 0, 1, 0, 0], "a": "", "o": 1.0, "fill": None, "stroke": None, "w": 2.0})
    visibles = [e for e in out if e.get("t") or e["f"] != "none" or e["s"] != "none"]
    return out if len(visibles) >= SVG_MIN_VISIBLES else None  # un cuadrado con una cifra no es una ilustración


def _frase_de(toks, k):
    """La frase (de punto a punto) que contiene el token k."""
    a, b = k, k
    while a > 0 and not re.search(r"[.!?]$", toks[a - 1]):
        a -= 1
    while b < len(toks) - 1 and not re.search(r"[.!?]$", toks[b]):
        b += 1
    return " ".join(toks[a:b + 1])


def _frases(ws):
    """Palabras del acto [(palabra, t, clave?)] -> subtítulos de 3-8 palabras que cortan en la puntuación."""
    out, cur = [], []
    for w, t, k in ws:
        cur.append({"w": w, "t": round(max(0.0, t), 3), "k": k})
        if len(cur) >= 8 or (len(cur) >= 3 and re.search(r"[.,;:!?]$", w)):
            out.append(cur)
            cur = []
    if cur:
        if out and len(cur) < 3 and len(out[-1]) + len(cur) <= 10:
            out[-1] += cur
        else:
            out.append(cur)
    return [{"t": f[0]["t"], "palabras": f} for f in out]


def planificar(narracion, visuales, palabras, dur, escenario="acueducto"):
    """Narración continua (una sola toma de voz) + visuales [{clave, accion, color}] -> 4 actos sobre UN lienzo.

    Cada palabra clave (WordBoundary de la pista única) mueve la cámara a una zona nueva del lienzo, separadas
    MIN_ESC-MAX_ESC s; los huecos largos se parten en una palabra con peso. Los actos empiezan al 25/55/80 % de la
    duración, ajustados al inicio de la frase más cercana. El escenario es uno solo: nunca se repite ni se vuelve a él.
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
                hereda = {"color": cortes[i][2].get("color")}
                cortes.insert(i + 1, (tt[k] - ANTICIPO, kc, {**hereda, "clave": _limpia(toks[kc]).upper(), "_relleno": True}))
                continue
        i += 1
    inicios = [tt[n] for n in range(1, len(toks)) if re.search(r"[.!?]$", toks[n - 1])]
    fronteras = [0.0]
    for f in ACTOS:  # el acto empieza con una frase si hay una cerca; si no, en la palabra más próxima
        meta = dur * f
        cand = [x for x in inicios if abs(x - meta) <= dur * .08] or tt
        x = min(cand, key=lambda x: abs(x - meta)) - ANTICIPO
        fronteras.append(round(x if fronteras[-1] + 2 <= x <= dur - 2 else meta, 3))
    fronteras.append(round(dur, 3))
    claves = {k for _, k, _ in cortes}
    salida = []
    for n in range(4):
        a, b = fronteras[n], fronteras[n + 1]
        dentro = [x for x in cortes if a <= x[0] < b]
        if not dentro or dentro[0][0] - a > 0.05:  # el acto arranca en la zona de la clave que sigue vigente
            prev = [x for x in cortes if x[0] < a] or [(0.0, 0, {})]
            dentro.insert(0, (a, prev[-1][1], prev[-1][2]))
        salida.append({
            "ini": a, "fin": b, "dur": round(b - a, 3), "acto": n + 1, "escenario": escenario, "semilla": 1000,
            "focos": [{"t": round(c - a, 3), "clave": v.get("clave") or _limpia(toks[k]).upper(),
                       "accion": v.get("accion") if v.get("accion") in ACCIONES else "",
                       "color": v.get("color") if v.get("color") in ("amarillo", "verde", "rojo", "azul") else "amarillo",
                       "tipo_visual": tipo_visual(v.get("clave") or _limpia(toks[k]), len(salida) + i,
                                                   v.get("tipo_visual")),
                       "plano": v.get("plano") if v.get("plano") in PLANOS else PLANOS[(len(salida) + i) % len(PLANOS)],
                       "_frase": _frase_de(toks, k), "_sugerido": v.get("motivo"),
                       **({"dibujo": d} if (d := svg_a_dibujo(v.get("svg_escena"))) else {})}
                      for i, (c, k, v) in enumerate(dentro)],
            "frases": _frases([(toks[m], tt[m] - a, m in claves or bool(re.search(r"\d", toks[m])))
                               for m in range(len(toks)) if a <= tt[m] < b or (n == 3 and tt[m] >= b)]),
        })
    # Cada acto cambia de ambiente según su fragmento narrativo; se conserva el anterior
    # solo si el texto no aporta una alternativa temática con señal suficiente.
    recientes, usos = [], {}
    for escena in salida:
        for foco in escena["focos"]:
            tipo = foco["tipo_visual"]
            if tipo in recientes[-3:] or usos.get(tipo, 0) >= 2:
                opciones = ALTERNATIVAS_VISUALES.get(tipo, TIPOS_VISUALES)
                tipo = next((x for x in opciones if x not in recientes[-3:] and usos.get(x, 0) < 2), tipo)
                foco["tipo_visual"] = tipo
            recientes.append(tipo)
            usos[tipo] = usos.get(tipo, 0) + 1

    previo_escenario = None
    for escena in salida:
        texto_acto = " ".join(toks[i] for i, t in enumerate(tt) if escena["ini"] <= t < escena["fin"])
        elegido = escenario_para(None, texto_acto)
        if elegido == previo_escenario:
            normal = unicodedata.normalize("NFKD", texto_acto.lower()).encode("ascii", "ignore").decode()
            puntajes = {e: sum(normal.count(w) for w in ESCENARIOS[e].split())
                        for e in ESCENARIOS if e != previo_escenario}
            alternativa = max(puntajes, key=puntajes.get) if puntajes else elegido
            if puntajes and puntajes[alternativa] > 0:
                elegido = alternativa
        escena["escenario"] = elegido if texto_acto.strip() else escenario
        previo_escenario = escena["escenario"]

    previo = None
    for f in (f for e in salida for f in e["focos"]):  # dibujo literal de lo que narra la frase de cada plano
        f["motivo"] = previo = motivo_para(f["clave"], f.pop("_frase"), f.pop("_sugerido"), previo)
    previa = None
    for f in (f for e in salida for f in e["focos"]):  # misma clave seguida: la cámara se mueve, el rótulo no se repite
        if norm(f["clave"]) == previa:
            f["clave"] = ""
        else:
            previa = norm(f["clave"])
    micro_planos(salida)
    return salida


def micro_planos(actos):
    """Cortes de MICRO_MIN-MICRO_MAX s alternando el ángulo de cámara (nunca dos iguales seguidos): en cada foco, salvo
    los que caen a menos de MICRO_MIN de otro corte o del final del acto (parpadeo), y partiendo los huecos largos.
    golpe: gancho (inicio del video), giro (acto 2) y cifras -> sacudida de cámara; impacto subgrave solo en gancho y giro."""
    n = 0
    for e in actos:
        focos = {f["t"]: f for f in e["focos"]}
        puntos = [0.0]
        for t in sorted(focos)[1:]:
            if t - puntos[-1] >= MICRO_MIN and e["dur"] - t >= MICRO_MIN:
                puntos.append(t)
        e["cortes"] = []
        for a, b in zip(puntos, puntos[1:] + [e["dur"]]):
            partes = max(1, math.ceil((b - a) / MICRO_MAX - 1e-9))  # huecos de 0,9-6,6 s -> piezas de 0,9-2,2 s
            for j in range(partes):
                t = round(a + (b - a) * j / partes, 3)
                giro = e["acto"] in (1, 2) and t == 0  # gancho (acto 1) y giro (acto 2)
                cifra = j == 0 and a in focos and bool(re.search(r"\d", focos[a]["clave"]))
                e["cortes"].append({"t": t, "camara": CAMARAS[n % len(CAMARAS)], "impacto": giro, "golpe": giro or cifra})
                n += 1
    return actos


def eventos_sfx(actos):
    """[(instante absoluto, 'impacto'|'whoosh')]: impacto en gancho y giro, soplido en el resto de cortes."""
    return [(e["ini"] + c["t"], "impacto" if c["impacto"] else "whoosh") for e in actos for c in e.get("cortes", [])
            if c["impacto"] or e["ini"] + c["t"] > 0.3]


def _autotest():
    texto = ("El canal abrió en 1914 y cambió el comercio mundial para siempre. Sus esclusas elevan cada barco 26 metros "
             "hasta el lago Gatún en la selva. Cada travesía gasta millones de litros de agua dulce del lago. "
             "Por eso la sequía preocupa a todo el comercio mundial y a sus barcos.")
    pal = [(i * 0.5, i * 0.5 + 0.4, w) for i, w in enumerate(texto.split())]
    dur = len(pal) * 0.5
    vis = [{"clave": "canal", "accion": "senalar"}, {"clave": "1914"}, {"clave": "esclusas", "accion": "palanca"},
           {"clave": "26"}, {"clave": "agua", "color": "azul"}, {"clave": "sequía", "accion": "inventada"}]
    actos = planificar(texto, vis, pal, dur, "esclusa")
    assert [e["acto"] for e in actos] == [1, 2, 3, 4] and actos[0]["ini"] == 0 and abs(actos[-1]["fin"] - dur) < 1e-6
    assert all(x["fin"] == y["ini"] for x, y in zip(actos, actos[1:]))  # contiguos: ni huecos ni solapes
    assert all(e["escenario"] in ESCENARIOS for e in actos)
    assert all(abs(e["ini"] - dur * f) <= dur * .1 for e, f in zip(actos[1:], ACTOS)), [e["ini"] for e in actos]
    ts = [e["ini"] + f["t"] for e in actos for f in e["focos"]] + [dur]
    assert all(e["focos"][0]["t"] == 0 for e in actos) and all(b - a <= MAX_ESC + 1e-6 for a, b in zip(ts, ts[1:])), ts
    assert [p["w"] for e in actos for f in e["frases"] for p in f["palabras"]] == texto.split()  # cada palabra una vez
    cl = [f["clave"] for e in actos for f in e["focos"] if f["clave"]]
    assert all(x != y for x, y in zip(cl, cl[1:])), cl
    f0 = actos[0]["focos"][0]
    assert (f0["clave"], f0["accion"]) == ("canal", "senalar") and all(f["accion"] in ACCIONES + [""] for e in actos for f in e["focos"])
    assert escenario_para("xx", "El túnel de San Gotardo atraviesa la montaña") == "tunel" and escenario_para("puerto", "") == "puerto"
    assert _frases([("Hola", 0, False), ("mundo", .1, False), ("feliz.", .2, False), ("Sí", .3, False)])[0]["palabras"][-1]["w"] == "Sí"
    motivos = {f["clave"]: f["motivo"] for e in actos for f in e["focos"]}
    assert all(m in FIGURAS for m in motivos.values()) and (motivos["canal"], motivos["agua"], motivos["sequía"]) == ("barco", "gota", "gota"), motivos
    assert motivo_para("1914", "El canal abrió en 1914.") == "calendario" and motivo_para("26", "Sube 26 metros.") == "cifra"
    assert motivo_para("guardias", "Los guardias vigilaban la celda.") == "prision"
    assert motivo_para("sádicas", "Un tercio de los guardias mostró tendencias sádicas.") == "prision"  # sustantivo de la frase
    assert motivo_para("caída", "La caída de la bolsa.") == "grafica_caida" and motivo_para("40 %", "Las ventas cayeron un 40 %.") == "grafica_caida"
    assert motivo_para("horror", "Vieron el horror sin objetar.") == "titular" and motivo_para("red", "red") == "red"
    assert motivo_para("reducir", "Quiso reducir costes.") == "titular"  # «red» solo como palabra exacta
    assert motivo_para("Armada", "Lo financió la Armada.") == "barco" and motivo_para("armas", "Compró armas.") == "espada"
    assert motivo_para("oro", "El oro brilla.", sugerido="corona") == "moneda" and motivo_para("x", "nada", sugerido="ojo") == "ojo"
    assert motivo_para("guardias", "Los guardias en la celda.", previo="prision") == "prision"  # sin alternativa: se repite
    svg = ("<?xml version='1.0'?><svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 400'><rect width='400' height='400' fill='#fff'/>"
           "<g class='anim-flotar' transform='translate(10 20)' fill='#123456'><circle cx='200' cy='200' r='50'/>"
           "<path d='M40 300 L360 300' stroke='red' stroke-width='6' class='anim-trazar'/></g>"
           "<script>alert(1)</script><foreignObject><div>x</div></foreignObject><image href='http://x'/>"
           "<polygon points='10,10 50,10 30,40' onclick='alert(1)' style='fill:url(javascript:1)'/><text x='200' y='380' text-anchor='middle'>Titanic</text></svg>")
    dib = svg_a_dibujo(svg)
    assert [e.get("t") or e["d"][:1] for e in dib] == ["M", "M", "M", "M", "Titanic"], dib  # rect, circle, path, polygon, text
    assert dib[0]["f"] == "#F2F0EA" and dib[1]["f"] == "#242424" and dib[2]["s"] == "#EF4444" and dib[2]["a"] == "anim-trazar"
    assert dib[1]["a"] == "anim-flotar" and dib[1]["m"] == [1, 0, 0, 1, 10, 20] and dib[4]["ta"] == "center"
    assert all(set(e) <= {"d", "c", "f", "s", "w", "o", "a", "m", "t", "x", "y", "fs", "ta", "fw"} for e in dib)  # sin atributos ajenos
    for malo in ("", None, "<svg viewBox='0 0 100 100'><circle r='5'/><circle r='9'/></svg>", "<html><circle r='5'/></html>",
                 "<!DOCTYPE x [<!ENTITY a 'b'>]><svg viewBox='0 0 400 400'><text>&a;</text></svg>", "<svg viewBox='0 0 400 400'>",
                 "<svg viewBox='0 0 400 400'><path d='M0 0 L1 1 url(javascript:1)'/><circle r='5'/></svg>"):
        assert svg_a_dibujo(malo) is None, malo
    cortes = [e["ini"] + c["t"] for e in actos for c in e["cortes"]] + [dur]
    assert all(MICRO_MIN - 1e-6 <= b - a <= MICRO_MAX + 1e-6 for a, b in zip(cortes, cortes[1:])), cortes  # planos de 0,9-2,2 s
    corto = micro_planos([{"acto": 3, "dur": 5.0, "focos": [{"t": 0.0, "clave": "a"}, {"t": 0.37, "clave": "b"}, {"t": 4.6, "clave": "c"}]}])
    assert [c["t"] for c in corto[0]["cortes"]] == [0.0, 1.667, 3.333], corto  # los focos pegados a otro corte no parpadean
    camaras = [c["camara"] for e in actos for c in e["cortes"]]
    assert all(x != y for x, y in zip(camaras, camaras[1:])) and set(camaras) == set(CAMARAS)
    ev = eventos_sfx(actos)
    assert [x for x in ev if x[1] == "impacto"] == [(0.0, "impacto"), (actos[1]["ini"], "impacto")] and len(ev) == len(cortes) - 1


_autotest()


# ------------------------------------------------------------------ render
def _abrir(pw, w, h):
    options = {"args": ["--disable-gpu-vsync", "--force-color-profile=srgb"]}
    chromium = media_tools.chromium_binario()
    if chromium:
        options["executable_path"] = chromium
    b = pw.chromium.launch(**options)
    pg = b.new_page(viewport={"width": w, "height": h})
    pg.goto(PLANTILLA.as_uri())
    pg.wait_for_load_state("networkidle")  # fuentes de Google
    pg.evaluate("c => init(c)", {})
    return b, pg


def _cuadros(e):
    return round(e["fin"] * FPS) - round(e["ini"] * FPS)  # por instantes absolutos: sin deriva acumulada


def _trozo(escenas, modo, ruta):
    """Un proceso: su propio Chromium + FFmpeg para un tramo contiguo de escenas (solo video)."""
    w, h = FORMATOS[modo]
    ff = subprocess.Popen([media_tools.binario("ffmpeg"), "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                           "-r", str(FPS), "-g", str(FPS), str(ruta)], stdin=subprocess.PIPE)
    try:
        with sync_playwright() as pw:
            b, pg = _abrir(pw, w, h)
            cdp = pg.context.new_cdp_session(pg)
            for e in escenas:  # pieza de un acto: e["off"] = segundos del acto ya renderizados por otra pieza
                pg.evaluate("e => mostrar(e)", e)
                t0 = round(e["ini"] * FPS) / FPS - (e["ini"] - e.get("off", 0))
                for f in range(_cuadros(e)):
                    pg.evaluate("t => setT(t)", max(0.0, t0 + f / FPS))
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
    if not all("cortes" in e for e in escenas):  # planes antiguos (_plan.json previos) sin micro-planos
        micro_planos(escenas)
    eventos = eventos_sfx(escenas)  # antes de partir los actos en piezas
    largo = sum(e["fin"] - e["ini"] for e in escenas) / procesos
    piezas = []  # los actos duran 10-20 s: se parten en piezas para repartirlos entre procesos
    for e in escenas:
        n = max(1, round((e["fin"] - e["ini"]) / largo))
        cuts = [round(e["ini"] + (e["fin"] - e["ini"]) * j / n, 3) for j in range(n + 1)]
        piezas += [{**e, "ini": a, "fin": b, "off": round(a - e["ini"], 3)} for a, b in zip(cuts, cuts[1:])]
    escenas = piezas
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
    subprocess.run([media_tools.binario("ffmpeg"), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
                    "-movflags", "+faststart", str(mudo)], check=True)
    for r in rutas + [lista]:
        r.unlink()
    if audio:
        # SFX sintetizados bajo la locución; el limitador deja el pico por debajo de -1 dBTP (revisar_calidad)
        pista = sfx.pista(eventos, sum(e["fin"] - e["ini"] for e in escenas), salida.with_name(salida.stem + "_sfx.wav"))
        subprocess.run([media_tools.binario("ffmpeg"), "-y", "-loglevel", "error", "-i", str(mudo), "-i", str(audio), "-i", str(pista),
                        "-filter_complex", f"[2:a]volume={SFX_VOLUMEN}[s];[1:a][s]amix=inputs=2:duration=first:normalize=0,"
                                           "alimiter=limit=0.75:level=false[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-shortest", "-movflags", "+faststart", str(salida)], check=True)
        mudo.unlink()
        pista.unlink()
    else:
        mudo.replace(salida)
    return Path(salida)


def miniatura(datos, salida):
    """Miniatura 1280x720: plano general de la obra completa {escenario} + {texto, resaltar} gigantes. JPEG < 2 MB."""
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
    {"clave": "300 metros", "accion": "senalar"}, {"clave": "montaña", "accion": "preocupado"},
    {"clave": "1914", "accion": "observar"}, {"clave": "26 metros", "accion": "palanca", "color": "azul"},
    {"clave": "selva"}, {"clave": "ascensor", "accion": "palanca"}, {"clave": "200 millones", "color": "azul"},
    {"clave": "llueve", "accion": "preocupado"}, {"clave": "comercio", "accion": "celebrar"},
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
    plan = planificar(DEMO_NARRACION, DEMO, palabras, dur, "esclusa")
    (out / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Actos:", " | ".join(f"{e['dur']:.2f}s {len(e['focos'])} zonas" for e in plan))
    for modo in a.formatos:
        print(renderizar(plan, modo, out / f"demo_{modo}.mp4", audio=out / "voz.m4a"))
    print(miniatura({"texto": "El ascensor que mueve el planeta", "resaltar": "planeta", "escenario": "esclusa"}, out / "miniatura.jpg"))
