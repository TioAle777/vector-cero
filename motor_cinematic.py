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
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright
import audio_ambiente
import media_tools
import sfx
import storyboard_alessandro

RAIZ = Path(__file__).parent
PLANTILLA = RAIZ / "plantillas" / "cinematic_editorial.html"
PLANTILLA_25D = RAIZ / "plantillas" / "cinematic_alessandro.html"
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
CAMARAS = ("general", "primer_plano", "detalle", "contrapicado")  # ángulos que alternan en cada corte (cinematic_editorial.html)
SFX_VOLUMEN = 0.16             # efectos muy por debajo de la locución (-16 dB aprox.)
MAX_CUADROS_PAGINA = max(600, int(os.getenv("ALESSANDRO_CUADROS_POR_PAGINA", "2400")))
JPEG_CALIDAD = max(70, min(95, int(os.getenv("ALESSANDRO_JPEG_CALIDAD", "85"))))
X264_PRESET = os.getenv("ALESSANDRO_X264_PRESET", "veryfast")

# Dibujo de cada plano (ICONOS / FIGURAS_EXTRA en cinematic_editorial.html) -> raíces de los sustantivos que lo piden.
# Raíces de 3 letras o menos solo cuentan como palabra exacta («red» no casa con «reducir»).
MOTIVOS = {
    "prision": "carcel prision celda reja rejas preso presos prisioner recluso guardia guardias penitenc mazmorra encarcel cautiv",
    "cerebro": "cerebr mente mental neuron psicolog pensamient memori cognitiv conscien sesgo",
    "reloj_arena": "arena paciencia",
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
    "grafica_subida": "crecimiento crecio crece aumento aumentos subida subio auge record",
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
    "decision": "decision decisiones elegir eleccion dilema opcion opciones bifurc",
    "telefono": "telefono movil pantalla notificacion",
    "libro": "libro libros leer lectura estudi aprender aprendizaje escuela universidad examen examenes apuntes memoriz",
    "red": "red internet conexion conectad algoritmo",
    "espejo": "identidad espejo personalidad reflejo",
    # escenas minimalistas del estilo oscuro (silueta humana + un acento cálido)
    "silla": "silla sentado sentada sentarse sofa esperar espera esperando descanso comodo comodidad pasivo quieto",
    "puerta": "puerta puertas oportunidad oportunidades entrada cerrada cerradas",
    "carga": "carga cargar cargando peso pesado esfuerzo sacrificio presion estres agotamiento cansancio",
    "escalera": "escalera escalon escalones exito exitos ascenso ascender subir triunfo",
    "montana": "montana montanas cima cumbre meta metas objetivo objetivos",
    "muro": "muro pared obstaculo obstaculos barrera barreras limite",
    "camino": "camino caminos viaje futuro horizonte rumbo progreso avanzar avance",
}
FIGURAS = set(MOTIVOS) | {"calendario", "cifra", "titular"}  # calendario: años · cifra: contador · titular: tipografía
# Las 19 escenas humanas que Gemini elige por el sentido global de la frase -> su dibujo en ESCENAS (cinematic_editorial.html)
ESCENAS_HUMANAS = {
    "silla": ("silla", "esperar, quedarse quieto, comodidad, pasividad"),
    "puerta": ("puerta", "una oportunidad cerrada o por abrir, entrar o quedarse fuera"),
    "caminos": ("decision", "elegir, un dilema, dos opciones, una bifurcación"),
    "peso": ("carga", "esfuerzo, presión, sacrificio, cargar con algo"),
    "reloj": ("reloj", "el tiempo que pasa, plazos, la rutina diaria"),
    "barco": ("barco", "un viaje, el rumbo, riesgo, el mar"),
    "balanza": ("balanza", "justicia, equilibrio, comparar ventajas e inconvenientes"),
    "multitud": ("multitud", "el individuo frente a la masa, destacar, la sociedad"),
    "escalera": ("escalera", "ascender, el éxito, progresar paso a paso"),
    "escritorio": ("libro", "estudiar, trabajar, aprender, preparar algo"),
    "montana": ("montana", "una meta difícil, un objetivo, superarse"),
    "muro": ("muro", "un obstáculo, un límite, una barrera, la desigualdad"),
    "horizonte": ("camino", "el futuro, un camino largo, perseverar"),
    "pensador": ("cerebro", "una idea, darse cuenta, reflexionar, la mente"),
    "espejo": ("espejo", "la identidad, verse a uno mismo, el autoengaño"),
    "movil": ("telefono", "distracción, atención, redes sociales, pantallas"),
    "reloj_arena": ("reloj_arena", "paciencia, el tiempo que se agota"),
    "cadena": ("cadena", "una atadura, control, deuda, dependencia"),
    "monedas": ("dinero", "dinero, riqueza, ahorro, precio"),
}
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


def motivo_para(clave, frase, sugerido=None, previo=None, escena=None):
    """El dibujo del plano: la escena humana que Gemini eligió por el sentido de la frase > sustantivo de la clave >
    cifra/año de la clave > motivo sugerido > sustantivo de la frase > tipografía. Nunca un gráfico de relleno."""
    escena = ESCENAS_HUMANAS.get(str(escena or "").strip().lower())
    if escena:
        return escena[0]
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
                       "_frase": _frase_de(toks, k), "_sugerido": v.get("motivo"), "_escena": v.get("escena")}
                      for i, (c, k, v) in enumerate(dentro)],
            "frases": _frases([(toks[m], tt[m] - a, m in claves or bool(re.search(r"\d", toks[m])))
                               for m in range(len(toks)) if a <= tt[m] < b or (n == 3 and tt[m] >= b)]),
        })
    # Cada foco mantiene diversidad de tipo_visual incluso en documentales de 10-12 min (~250+ focos)
    recientes, usos = [], {}
    for escena in salida:
        for foco in escena["focos"]:
            tipo = foco["tipo_visual"]
            min_uso = min((usos.get(t, 0) for t in TIPOS_VISUALES), default=0)
            if tipo in recientes[-3:] or usos.get(tipo, 0) >= min_uso + 2:
                preferidas = list(ALTERNATIVAS_VISUALES.get(tipo, TIPOS_VISUALES))
                opciones = preferidas + [t for t in TIPOS_VISUALES if t not in preferidas]
                candidatos = [x for x in opciones if x not in recientes[-3:]]
                if candidatos:
                    tipo = min(candidatos, key=lambda x: usos.get(x, 0))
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
        f["motivo"] = previo = motivo_para(f["clave"], f.pop("_frase"), f.pop("_sugerido"), previo, f.pop("_escena"))
    previa = None
    for f in (f for e in salida for f in e["focos"]):  # misma clave seguida: la cámara se mueve, el rótulo no se repite
        if norm(f["clave"]) == previa:
            f["clave"] = ""
        else:
            previa = norm(f["clave"])
    micro_planos(salida)
    sb = storyboard_alessandro.construir_storyboard(
        narracion, visuales, palabras, dur, escenario, tiempos_tokens, tema=narracion[:120]
    )
    for e in salida:
        e["estilo"] = "alessandro_25d"
        e["escenas_25d"] = [
            sc for sc in sb["escenas"]
            if e["ini"] <= (sc["ini"] + sc["fin"]) * 0.5 < e["fin"]
            or (e["acto"] == len(salida) and (sc["ini"] + sc["fin"]) * 0.5 >= e["fin"])
        ]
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
    # la escena humana que eligió Gemini por el sentido de la frase manda; "ninguna" o un nombre desconocido -> mapeador
    assert motivo_para("1905", "En 1905 se abolieron los exámenes.", escena="Caminos") == "decision"
    assert motivo_para("1905", "En 1905 se abolieron.", escena="ninguna") == "calendario" and motivo_para("x", "y", escena="robot") == "titular"
    assert len(ESCENAS_HUMANAS) == 19 and all(d in FIGURAS for d, _ in ESCENAS_HUMANAS.values())
    assert motivo_para("oro", "El oro brilla.", sugerido="corona") == "moneda" and motivo_para("x", "nada", sugerido="ojo") == "ojo"
    assert motivo_para("guardias", "Los guardias en la celda.", previo="prision") == "prision"  # sin alternativa: se repite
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
def _lanzar_chromium(pw):
    options = {"args": media_tools.chromium_args()}
    chromium = media_tools.chromium_binario()
    if chromium:
        options["executable_path"] = chromium
    return pw.chromium.launch(**options)


def _nueva_pagina(b, w, h, plantilla=None):
    pg = b.new_page(viewport={"width": w, "height": h})
    pg.goto((plantilla or PLANTILLA).as_uri())
    pg.wait_for_load_state("networkidle")
    pg.evaluate("c => init(c)", {})
    return pg


def _abrir(pw, w, h, plantilla=None):
    b = _lanzar_chromium(pw)
    return b, _nueva_pagina(b, w, h, plantilla=plantilla)


def _cuadros(e):
    return round(e["fin"] * FPS) - round(e["ini"] * FPS)  # por instantes absolutos: sin deriva acumulada


def _ffmpeg_pipe(ruta, threads=1):
    return subprocess.Popen(
        [
            media_tools.binario("ffmpeg"), "-y", "-loglevel", "error", "-f", "image2pipe",
            "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
            "-c:v", "libx264", "-preset", X264_PRESET, "-crf", "18", "-pix_fmt", "yuv420p",
            "-threads", str(max(1, int(threads))), "-r", str(FPS), "-g", str(FPS), str(ruta),
        ],
        stdin=subprocess.PIPE,
    )


def _payload_25d(escenas):
    """Extrae el storyboard global 2.5D y los subtítulos globales desde los actos o dict."""
    if isinstance(escenas, dict) and escenas.get("estilo") == "alessandro_25d":
        todas = list(escenas.get("escenas", []))
    else:
        todas = [sc for e in escenas for sc in (e.get("escenas_25d") or [])]
    subs = []
    for sc in todas:
        ini = float(sc.get("ini", 0.0))
        for f in sc.get("frases", []):
            subs.append({
                "t": round(ini + float(f.get("t", 0.0)), 3),
                "palabras": [
                    {**p, "t": round(ini + float(p["t"]), 3), "fin": round(ini + float(p.get("fin", p["t"] + 0.4)), 3)}
                    for p in f.get("palabras", [])
                ],
            })
    return {"estilo": "alessandro_25d", "escenas": todas, "subtitulos": subs}


def _payload_tramo(payload_global, ini, fin):
    """Recorta escenas y subtítulos al tramo [ini, fin] (+ escena previa) para acotar RAM en videos de 10-12 min."""
    todas = payload_global.get("escenas", [])
    indices = [i for i, sc in enumerate(todas) if float(sc.get("fin", 0.0)) >= ini - 1.5 and float(sc.get("ini", 0.0)) <= fin + 1.5]
    if indices and indices[0] > 0:
        indices.insert(0, indices[0] - 1)
    escenas_local = [todas[i] for i in indices] if indices else list(todas)
    subs_local = [
        c for c in payload_global.get("subtitulos", [])
        if ini - 6.0 <= float(c.get("t", 0.0)) <= fin + 1.5
    ]
    return {"estilo": "alessandro_25d", "escenas": escenas_local, "subtitulos": subs_local}


def _trozo_25d(tramo, modo, ruta, payload_global, ff_threads=1):
    """Renderiza un tramo continuo [ini, fin] del storyboard 2.5D reciclando pestañas para acotar memoria."""
    w, h = FORMATOS[modo]
    ini_tramo = float(tramo[0]["ini"])
    fin_tramo = float(tramo[-1]["fin"])
    payload_local = _payload_tramo(payload_global, ini_tramo, fin_tramo)
    ff = _ffmpeg_pipe(ruta, threads=ff_threads)
    try:
        with sync_playwright() as pw:
            b = _lanzar_chromium(pw)
            pg = None
            cdp = None
            cuadros_pag = 0
            try:
                for pieza in tramo:
                    t0 = round(pieza["ini"] * FPS) / FPS
                    for f in range(_cuadros(pieza)):
                        if pg is None or cuadros_pag >= MAX_CUADROS_PAGINA:
                            if pg is not None:
                                pg.close()
                            pg = _nueva_pagina(b, w, h, plantilla=PLANTILLA_25D)
                            pg.evaluate("p => mostrar(p)", payload_local)
                            cdp = pg.context.new_cdp_session(pg)
                            cuadros_pag = 0
                        pg.evaluate("t => setT(t)", max(0.0, t0 + f / FPS))
                        img = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": JPEG_CALIDAD, "optimizeForSpeed": True})
                        ff.stdin.write(base64.b64decode(img["data"]))
                        cuadros_pag += 1
            finally:
                b.close()
    finally:
        if ff.stdin:
            ff.stdin.close()
        ff.wait()
    if ff.returncode:
        raise RuntimeError(f"FFmpeg falló en {ruta}")
    return ruta


def _trozo(escenas, modo, ruta, ff_threads=1):
    """Un proceso: su propio Chromium + FFmpeg para un tramo contiguo de escenas (solo video)."""
    w, h = FORMATOS[modo]
    ff = _ffmpeg_pipe(ruta, threads=ff_threads)
    try:
        with sync_playwright() as pw:
            b = _lanzar_chromium(pw)
            pg = None
            cdp = None
            cuadros_pag = 0
            try:
                for e in escenas:  # pieza de un acto: e["off"] = segundos del acto ya renderizados por otra pieza
                    if pg is None or cuadros_pag >= MAX_CUADROS_PAGINA:
                        if pg is not None:
                            pg.close()
                        pg = _nueva_pagina(b, w, h)
                        cdp = pg.context.new_cdp_session(pg)
                        cuadros_pag = 0
                    pg.evaluate("e => mostrar(e)", e)
                    t0 = round(e["ini"] * FPS) / FPS - (e["ini"] - e.get("off", 0))
                    for f in range(_cuadros(e)):
                        pg.evaluate("t => setT(t)", max(0.0, t0 + f / FPS))
                        img = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": JPEG_CALIDAD, "optimizeForSpeed": True})
                        ff.stdin.write(base64.b64decode(img["data"]))
                        cuadros_pag += 1
            finally:
                b.close()
    finally:
        if ff.stdin:
            ff.stdin.close()
        ff.wait()
    if ff.returncode:
        raise RuntimeError(f"FFmpeg falló en {ruta}")
    return ruta


def _unir_y_mezclar(rutas, salida, audio=None, pista_sfx=None, limiter=0.72):
    """Concatena los tramos MP4 sin recodificar y mezcla audio + pista SFX si aplica."""
    salida = Path(salida)
    lista = salida.with_name(salida.stem + "_lista.txt")
    lista.write_text("".join(f"file '{r.name}'\n" for r in rutas), encoding="utf-8")
    mudo = salida.with_name(salida.stem + "_mudo.mp4")
    subprocess.run(
        [media_tools.binario("ffmpeg"), "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(lista), "-c", "copy", "-movflags", "+faststart", str(mudo)],
        check=True,
    )
    for r in rutas + [lista]:
        r.unlink()
    if audio and pista_sfx:
        subprocess.run(
            [
                media_tools.binario("ffmpeg"), "-y", "-loglevel", "error",
                "-i", str(mudo), "-i", str(audio), "-i", str(pista_sfx),
                "-filter_complex",
                f"[2:a]volume={SFX_VOLUMEN}[s];[1:a][s]amix=inputs=2:duration=first:normalize=0,"
                f"alimiter=limit={limiter}:level=false[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-shortest", "-movflags", "+faststart", str(salida),
            ],
            check=True,
        )
        mudo.unlink()
        Path(pista_sfx).unlink()
    else:
        mudo.replace(salida)
    return Path(salida)


def renderizar(escenas, modo, salida, audio=None, procesos=None):
    """Renderiza las escenas planificadas a MP4 H.264 60 fps en paralelo por tramos (con el audio si se da)."""
    procesos = procesos or int(os.getenv("ALESSANDRO_RENDER_PROCESOS") or 0) or max(1, min(3, (os.cpu_count() or 2) // 2))
    es_25d = (isinstance(escenas, dict) and escenas.get("estilo") == "alessandro_25d") or (
        isinstance(escenas, list) and any("escenas_25d" in e for e in escenas)
    )
    if es_25d and PLANTILLA_25D.exists():
        payload_global = _payload_25d(escenas)
        todas_25d = payload_global["escenas"]
        dur_total = float(todas_25d[-1]["fin"]) if todas_25d else sum(e["fin"] - e["ini"] for e in escenas)
        cuts = [round(dur_total * j / procesos, 3) for j in range(procesos + 1)]
        tramos = [[{"ini": a, "fin": b}] for a, b in zip(cuts, cuts[1:]) if round(b * FPS) > round(a * FPS)]
        total = sum(_cuadros(t[0]) for t in tramos)
        salida = Path(salida)
        rutas = [salida.with_name(f"{salida.stem}_t{i:02d}.mp4") for i in range(len(tramos))]
        ff_threads = max(1, (os.cpu_count() or 2) // max(1, len(tramos)))
        t0 = time.time()
        print(f"  [{modo} 2.5D] {total} cuadros en {len(tramos)} procesos (preset={X264_PRESET}, q={JPEG_CALIDAD})...")
        with ProcessPoolExecutor(len(tramos)) as ex:
            list(ex.map(_trozo_25d, tramos, [modo] * len(tramos), rutas, [payload_global] * len(tramos), [ff_threads] * len(tramos)))
        print(f"  [{modo} 2.5D] render {time.time() - t0:.0f}s ({(time.time() - t0) / max(1, total) * 1000:.0f} ms/cuadro efectivos)")
        pista = audio_ambiente.generar_pista_cinematic(todas_25d, dur_total, salida.with_name(salida.stem + "_sfx.wav")) if audio else None
        return _unir_y_mezclar(rutas, salida, audio=audio, pista_sfx=pista, limiter=0.72)

    # Respaldo para planes anteriores sin escenas_25d
    if not all("cortes" in e for e in escenas):
        micro_planos(escenas)
    eventos = eventos_sfx(escenas)
    largo = sum(e["fin"] - e["ini"] for e in escenas) / procesos
    piezas = []
    for e in escenas:
        n = max(1, round((e["fin"] - e["ini"]) / largo))
        cuts = [round(e["ini"] + (e["fin"] - e["ini"]) * j / n, 3) for j in range(n + 1)]
        piezas += [{**e, "ini": a, "fin": b, "off": round(a - e["ini"], 3)} for a, b in zip(cuts, cuts[1:])]
    escenas = piezas
    total = sum(_cuadros(e) for e in escenas)
    tramos, actual, acum = [], [], 0
    for e in escenas:
        actual.append(e)
        acum += _cuadros(e)
        if acum >= total * (len(tramos) + 1) / procesos and len(tramos) < procesos - 1:
            tramos.append(actual)
            actual = []
    tramos = [t for t in tramos + [actual] if t]
    salida = Path(salida)
    rutas = [salida.with_name(f"{salida.stem}_t{i:02d}.mp4") for i in range(len(tramos))]
    ff_threads = max(1, (os.cpu_count() or 2) // max(1, len(tramos)))
    t0 = time.time()
    print(f"  [{modo}] {total} cuadros en {len(tramos)} procesos...")
    with ProcessPoolExecutor(len(tramos)) as ex:
        list(ex.map(_trozo, tramos, [modo] * len(tramos), rutas, [ff_threads] * len(tramos)))
    print(f"  [{modo}] render {time.time() - t0:.0f}s ({(time.time() - t0) / max(1, total) * 1000:.0f} ms/cuadro efectivos)")
    pista = sfx.pista(eventos, sum(e["fin"] - e["ini"] for e in escenas), salida.with_name(salida.stem + "_sfx.wav")) if audio else None
    return _unir_y_mezclar(rutas, salida, audio=audio, pista_sfx=pista, limiter=0.75)


def miniatura(datos, salida):
    """Miniatura temática 1280x720, con tipografía local y JPEG < 2 MB."""
    plantilla = RAIZ / "plantillas" / "miniatura_cinematic.html"
    with sync_playwright() as pw:
        b, pg = _abrir(pw, 1280, 720, plantilla=plantilla)
        pg.evaluate("d => miniatura(d)", datos)
        pg.evaluate("document.fonts.ready")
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
