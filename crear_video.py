"""Orquestador: investigación verificada -> relato continuo -> UNA toma de voz -> plan visual -> render 60 fps -> YouTube.

python crear_video.py --modo largo              genera y registra en historial.txt sin subir (salida/largo/)
python crear_video.py --modo short --subir      genera y programa en YouTube
python crear_video.py --modo short --prueba     prueba local: no sube ni escribe historial.txt (salida/prueba/)
python crear_video.py --modo largo --tema "Presa de las Tres Gargantas"
"""
import argparse
import contextlib
import datetime as dt
import io
import json
import os
import re
import shutil
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import motor_cinematic as motor
import voz
import cache_local
import gemini
from gemini import extraer_json, generar
from investigar import FASES, MESES, castellano, investigar, registrar

RAIZ = Path(__file__).parent
ZONA_PROD = ZoneInfo(os.getenv("ZONA_HORARIA", "America/Bogota"))
MADRID = ZONA_PROD
CONFIG = {  # duración objetivo (s), tope tolerado si el último intento se pasa, y palabras del guion
    # a voz documental (~2,2 palabras/s): (dur - COLA) * 2,2 = palabras
    # Largo V2: mínimo 10 minutos reales (600 s), repartidos en 5 capítulos con objetivos propios.
    "largo": {"dur": (600.0, 720.0), "tope": 780.0, "palabras": (1320, 1680)},
    "short": {"dur": (28.0, 35.0), "tope": 38.0, "palabras": (65, 80)},  # micro-ensayo de una sola tesis
}
CAPITULOS_LARGO = (  # bloques con objetivo propio: el quinto convierte la historia en valor práctico y cierra
    {"clave": "planteamiento", "titulo": "El enigma", "min_palabras": 220,
     "objetivo": "Abrir con el gancho y plantear la pregunta o conflicto central que todo el documental responderá"},
    {"clave": "obstaculo", "titulo": "La trampa", "min_palabras": 220,
     "objetivo": "Explicar la dificultad, el coste o la idea equivocada que mantuvo el conflicto vivo"},
    {"clave": "solucion", "titulo": "El mecanismo", "min_palabras": 240,
     "objetivo": "Mostrar cómo se resolvió o qué mecanismo opera, con hechos verificados en orden cronológico"},
    {"clave": "impacto", "titulo": "Las consecuencias", "min_palabras": 240,
     "objetivo": "Mostrar el efecto real en el mundo, la mente o la historia y responder a la pregunta central"},
    {"clave": "practico", "titulo": "Lo que puedes llevarte", "min_palabras": 180,
     "objetivo": "Ofrecer un consejo o ejemplo accionable sin datos nuevos y cerrar con una conclusión completa"},
)
CAPITULOS_SHORT = (
    {"clave": "planteamiento", "titulo": "La trampa", "min_palabras": 5,
     "objetivo": "Mostrar el error común del espectador de forma simple y visual"},
    {"clave": "obstaculo", "titulo": "Por qué engaña", "min_palabras": 5,
     "objetivo": "Explicar qué parece frente a lo que de verdad pasa, con una imagen mental concreta"},
    {"clave": "solucion", "titulo": "La prueba real", "min_palabras": 5,
     "objetivo": "Contar un solo caso o dato verificado que demuestra la tesis"},
    {"clave": "impacto", "titulo": "Qué puedes hacer", "min_palabras": 8,
     "objetivo": "Cerrar con una conclusión completa y un paso o ejemplo accionable para el espectador"},
)
CAPITULOS = {"largo": CAPITULOS_LARGO, "short": CAPITULOS_SHORT}
FASES_GUION = {m: tuple(c["clave"] for c in cs) for m, cs in CAPITULOS.items()}
VISUALES_OBJETIVO = {"largo": (16, 36), "short": (5, 10)}  # anclas repartidas por capítulos, no por segundo
CAPITULO_ACCIONABLE = {"largo": "practico", "short": "impacto"}
ESCENARIOS = """"rascacielos" (ciudad, finanzas, corporaciones, riqueza, sociedad, poder), "red" (tecnología, sistemas, conexiones, información, control),
  "cable" (geopolítica, comunicaciones globales), "puerto" (comercio, mercados, economía, intercambio), "gravedad" (caída de sistemas, mente, psicología, leyes universales),
  "acueducto" (Roma, civilizaciones de la antigüedad, historia, recursos), "presa" (imperios, contención, energía, poder acumulado), "puente" (estrategia, historia, alianzas, diplomacia),
  "tunel" (disciplina, introspección, superar obstáculos), "tren" (revolución industrial, progreso, tiempo), "esclusa" (movilidad social, ascensos y trampas), "geotermica" (fuerzas de transformación, crisis)"""
R_VISUALES = """VISUALES: crea un storyboard editorial original, no una única ilustración panorámica ni una plantilla de cuatro planos repetida.
Reparte las anclas por TODOS los capítulos (gancho y enigma, obstáculo, mecanismo, consecuencias y cierre práctico)
en el orden en que se dicen, sin dejar ningún capítulo sin imagen. Elige entre {v_min} y {v_max} anclas de la narración
en el orden en que se dicen, separadas por al menos cinco palabras. Cada ancla inicia una composición nueva que ilustra literalmente
la frase: objeto, gesto, contraste, secuencia, lugar o dato específico. La figura minimalista de ALESSANDRO es opcional.
- "clave": copia EXACTA de una palabra o cifra con peso de la narración; nada de adverbios ni palabras vacías.
- "tipo_visual": elige el motivo que corresponda entre "habito", "tiempo", "decision", "dato", "identidad", "atencion",
  "estudio", "sistema" o "simbolo". No uses el mismo motivo en escenas consecutivas salvo que el relato lo requiera.
- "escena": la escena humana minimalista que mejor cuenta el SIGNIFICADO GLOBAL de esa frase (no una palabra suelta),
  escrita EXACTAMENTE como uno de estos nombres: """ + "; ".join(f"{k} ({v[1]})" for k, v in motor.ESCENAS_HUMANAS.items()) + """.
  Solo si ninguna de las 19 encaja de verdad, escribe "ninguna" (entonces se usa un icono de la palabra clave).
- "plano": elige "general", "detalle", "cenital", "perfil" o "macro" y alterna escala y perspectiva.
- "accion" es opcional y solo describe una acción visible del protagonista si aporta a esa frase.
- "color": "amarillo", "verde", "rojo" o "azul" solo si el color refuerza el sentido de la frase.
- Estética: fondo negro, una silueta humana o escena minimalista en blanco con un único acento cálido en el centro
  (una persona sentada, frente a una puerta cerrada, ante dos caminos, cargando peso, un reloj, una balanza...).
- No uses la misma figura caminando/señalando ni la misma metáfora en todo el video. Cada cambio de escena debe añadir
  información narrativa; evita adornos que no se relacionen con la voz.
"""

P_GUION = """Eres el guionista jefe de "ALESSANDRO", canal de documentales animados cinematográficos en {dialecto} (ALESSANDRO CINEMATIC) sobre el mundo, la mente humana, el dinero, la historia, la sociedad y las ideas que transforman la realidad.
Escribe la narración de un video {formato} sobre «{tema}» de unas {n} palabras.

{cuerpo}

DATOS: usa SOLO estos hechos verificados (no añadas cifras, fechas ni nombres que no estén aquí); no hace falta usarlos todos:
{hechos}
FIDELIDAD: respeta la cronología real de las fechas y NO inventes relaciones de causa-efecto entre hechos que los datos
no relacionen explícitamente. Si dos hechos no están conectados, enlázalos por contraste o por tema, nunca por causa.

ESCENARIO: elige el lienzo que mejor cuente esta historia: """ + ESCENARIOS + """.

""" + R_VISUALES + """
METADATOS: "titulo" (máx. 70 caracteres, intrigante y veraz), "descripcion" (2-3 frases), "etiquetas" (8-12),
"miniatura": {{"texto": "2-4 palabras", "resaltar": "una de ellas"}}.
Devuelve SOLO JSON: {{"titulo": "", "descripcion": "", "etiquetas": [], "miniatura": {{}}, "escenario": "",
"ganchos": ["", "", ""], "relato": {{{json_relato}}},
"visuales": [{{"clave": "", "escena": "", "accion": "", "color": "amarillo", "tipo_visual": "simbolo"}}]}}"""

# Cuerpo del encargo según el formato (se rellena antes de insertarlo en P_GUION).
CUERPO = {"largo": """DOCUMENTAL DE 10 A 12 MINUTOS EN 5 CAPÍTULOS, como UN relato que avanza:
HILO CONDUCTOR (hechos verificados del tema):
1. Planteamiento: {planteamiento}
2. Obstáculo: {obstaculo}
3. Cómo se resolvió / Mecanismo: {solucion}
4. Impacto real: {impacto}
CAPÍTULOS OBLIGATORIOS ("relato" en el JSON, en este orden, con una frase de cierre completa en CADA uno):
{capitulos_txt}
GANCHO: escribe en "ganchos" 3 opciones distintas de primera frase, cada una directa al choque {gancho_txt}: una paradoja,
un peligro, un dilema humano o un hecho sorprendente, sin palabras en inglés ni abreviaturas. PROHIBIDO abrir con contexto,
fechas, definiciones o introducciones académicas. El primer capítulo empieza justo DESPUÉS del gancho (no lo repitas).
Planta una pregunta o conflicto central que mantenga curiosidad; cada capítulo revela una parte de la respuesta y el
último la resuelve con una conclusión completa y un consejo o ejemplo concreto que el espectador pueda aplicar, sin
eslogan ni llamada genérica a suscribirse.

Escribe el relato en {n_capitulos} capítulos ("relato" en el JSON, claves {claves_capitulo}), de unas {palabras_capitulo}
palabras cada uno y varias frases completas encadenadas, que se leerán seguidos sin pausa como un único párrafo:
la última frase de cada capítulo cierra su objetivo y prepara el siguiente. NINGÚN capítulo puede quedar cortado a mitad
de frase ni terminar en una palabra de enlace; todos acaban en punto. Usa en cada capítulo los hechos de su fase y,
en el quinto («practico»), convierte lo ya contado en un consejo o ejemplo accionable SIN inventar datos nuevos.
Dentro de cada capítulo, orden cronológico.

ESTILO: documental cinematográfico, intelectual y absorbente en {dialecto}, NUNCA lectura de enciclopedia ni autoayuda vacía:
el narrador mete al espectador dentro de la escena (qué se ve, qué se siente, qué mecanismos operan, qué estaba en juego).
- Usa situaciones concretas reconocibles para enlazar las ideas abstractas; crea mini-revelaciones y transiciones que preparen
  el bloque siguiente. No prometas "quédate hasta el final" ni repitas el tema en cada bloque.
- Alterna frases explicativas de 14 a 26 palabras con golpes cortos de impacto de 5 a 9 palabras (uno o dos por bloque),
  enlazadas con naturalidad: cada frase retoma algo de la anterior. Varía los enlaces; no repitas la misma muletilla.
  Cada golpe corto remata un dato concreto; nunca dos seguidos ni relleno genérico o eslóganes ("la innovación lidera el cambio").
- NO escribas "una frase = un dato": cada frase cuenta qué pasó, por qué importa o qué significa, y apoya en
  como mucho un dato.
- PROHIBIDO: frases telegráficas de menos de 5 palabras, frases de más de 32 palabras, listas de datos,
  varias cifras seguidas en la misma frase, fragmentos sin verbo, saludos, "en este video", "suscríbete" y despedidas.
- Todos los años y cifras SIEMPRE con dígitos al estilo de España (1952 · 82 km · 2.450 m · 316.907 · 27,4), NUNCA con palabras
  ("mil novecientos cincuenta y dos", "ochenta y dos"), copiados tal cual de los hechos. Sin punto y coma, dos puntos
  ni rayas: solo puntos y comas, para que la voz fluya sin pausas raras.
  Todo en español aunque el hecho venga en inglés: meses, unidades y magnitudes traducidos (15 de octubre de 2010,
  12.200 millones, unos 325 m), nunca "October", "billion", "million" ni abreviaturas como "ca.", "CHF", "USD" o "km²"
  (escribe "aproximadamente", "francos suizos", "dólares", "kilómetros cuadrados").
  Pon los años y fechas al PRINCIPIO de la frase ("En 1992, ..."), nunca cerrando una frase larga: el narrador los parte.""",
          "short": """MICRO-ENSAYO de UNA sola tesis clara, dirigido al espectador en segunda persona («tú»), sobre esta idea: {planteamiento}
Ideas de apoyo (dilas con tus palabras, sin tecnicismos): la trampa: {obstaculo} · lo que de verdad importa: {impacto}
GANCHO: escribe en "ganchos" 3 opciones distintas de primera frase, de 10 palabras como mucho, que interpelen
directamente al espectador (una afirmación o pregunta que le toque a él). Sin fechas ni contexto.
El relato empieza justo DESPUÉS del gancho (no lo repitas).
Después, 4 bloques ("relato" en el JSON) de 1 a 2 frases cada uno, que se leen seguidos como un único párrafo:
- "planteamiento": la trampa o el error común que comete el espectador, explicado de forma simple y visual, en «tú».
- "obstaculo": por qué esa trampa engaña (lo que parece frente a lo que de verdad pasa), con una imagen mental concreta.
- "solucion": el caso o dato real que lo demuestra, tomado de los hechos: UNO solo, contado en una frase sencilla.
- "impacto": el cierre, una reflexión concreta y aplicable con un consejo o ejemplo que el espectador pueda poner en
  práctica («prueba...», «empieza por...», «pregúntate...»), terminada en una conclusión completa de al menos 8 palabras
  que resuelva la tesis (nunca una frase colgada ni un «y...», «pero...» final; sin eslogan ni llamadas a suscribirse).
Todos los bloques terminan en punto y ninguna frase queda cortada a mitad.
Solo "solucion" lleva un dato, un nombre o una fecha; los otros tres bloques hablan al espectador de SU vida, sin datos.
Todo gira alrededor de esa única tesis: PROHIBIDO encadenar hechos sueltos de enciclopedia (quién vivió cuándo, qué libro
se publicó en qué año) o usar títulos de libros.
EJEMPLO de la forma (otro tema, NO copies frases ni datos):
gancho «Ahorras cada mes y sigues sin llegar.» · planteamiento «Crees que el problema es gastar de más, así que recortas
el café y las salidas.» · obstaculo «Pero mientras tú guardas monedas, los precios suben más deprisa que tu hucha.» ·
solucion «En 2022 los precios en España subieron más de un 8 %, más de lo que pagaba casi cualquier cuenta de ahorro.» ·
impacto «Ahorrar te protege, pero solo lo que pones a crecer te hace avanzar.»

ESTILO: voz directa, cercana y segura en {dialecto}, tuteando al espectador. Frases de 6 a 20 palabras, claras y
visuales, enlazadas con naturalidad. Como mucho una cifra en todo el video, con dígitos (1952 · 2.450 · 27,4).
Todo en español, sin palabras en inglés ni abreviaturas; sin punto y coma, dos puntos ni rayas.
PROHIBIDO: listas de fechas, jerga técnica, frases de menos de 5 palabras, saludos, "en este video" y despedidas."""}

# Única reescritura que queda en Gemini: reajustar la duración mientras quede presupuesto (gemini.TOPE).
P_REAJUSTAR = """Reajusta esta narración de ALESSANDRO a unas {n} palabras (ahora tiene {actual}) sin perder calidad narrativa.
El gancho que la abre se queda EXACTAMENTE igual y no lo repitas: «{gancho}».
Devuelve el resto como el mismo relato continuo con TODOS los capítulos COMPLETOS, en orden y con contenido:
{capitulos_txt}
Ningún capítulo puede quedar a mitad de frase: todos terminan en punto y cerrando su objetivo. El último incluye un
consejo o ejemplo accionable y cierra con una conclusión completa de al menos 10 palabras.
{tono} y estas palabras clave EXACTAS en este mismo orden: {claves}.
Para alargar: AÑADE frases nuevas completas con otros hechos de la lista (no estires las frases existentes).
Para acortar: condensa y quita relleno repartiendo el recorte entre los capítulos; nunca elimines un capítulo ni la conclusión.
- Todos los años y cifras SIEMPRE con dígitos al estilo de España (1952 · 82 km · 2.450 m · 316.907 · 27,4), NUNCA con palabras
  ("mil novecientos cincuenta y dos", "ochenta y dos"), copiados tal cual de los hechos. Sin punto y coma, dos puntos
  ni rayas: solo puntos y comas, para que la voz fluya sin pausas raras.
  Todo en español aunque el hecho venga en inglés: meses, unidades y magnitudes traducidos (15 de octubre de 2010,
  12.200 millones, unos 325 m), nunca "October", "billion", "million" ni abreviaturas como "ca.", "CHF", "USD" o "km²"
  (escribe "aproximadamente", "francos suizos", "dólares", "kilómetros cuadrados").
  Pon los años y fechas al PRINCIPIO de la frase ("En 1992, ..."), nunca cerrando una frase larga: el narrador los parte.
Respeta la cronología y no inventes relaciones de causa-efecto. No inventes datos; solo estos hechos verificados:
{hechos}
NARRACIÓN (sin el gancho):
{narracion}
Devuelve SOLO JSON: {{"relato": {{{json_relato}}}}}"""


def palabras(g):
    return len(g["narracion"].split())


def _hechos(inv):
    return "\n".join(f"- [{h.get('fase', '')}] {h['dato']}" for h in inv["hechos"])


def frases_malas(texto, minimo=5, maximo=34):
    """Frases telegráficas (voz entrecortada) o interminables (voz sin aire): ambas suenan artificiales."""
    return [f for f in re.split(r"(?<=[.!?])\s+", texto.strip()) if f and not minimo <= len(f.split()) <= maximo]


def frases(texto):
    return [f for f in re.split(r"(?<=[.!?])\s+", texto.strip()) if f]


TERMINAL = re.compile(r"[.!?]$")
COLGANTE = {"y", "o", "u", "pero", "porque", "cuando", "si", "que", "de", "del", "en", "con", "para",
            "sin", "a", "al", "por", "como", "mientras", "aunque", "hasta", "tras", "antes", "entonces", "asi", "ni"}
ACCIONABLE = re.compile(r"\b(tu|tuya|tuyo|tuyas|puedes|prueba|pruebalo|empieza|haz|mira|piensa|elige|anota|revisa|"
                        r"preguntate|observa|busca|compara|aplica|recuerda|por ejemplo|imagina|como cuando|date cuenta)\b")


def _ascii(t):
    return unicodedata.normalize("NFKD", str(t).lower()).encode("ascii", "ignore").decode()


def cierre_incompleto(texto, minimo=8):
    """Detecta cortes a mitad de frase o cierres truncados/colgados: la voz nunca debe rematar un fragmento."""
    fs = frases(texto)
    if not fs:
        return "sin narración"
    for i, f in enumerate(fs):
        s = f.strip()
        if not TERMINAL.search(s) or s.endswith(("...", "…")):
            return f"frase {i + 1} cortada a mitad (sin punto final)"
    ultima = _ascii(fs[-1]).rstrip(".!?").split()
    if len(ultima) < minimo:
        return "la conclusión es demasiado breve para cerrar el relato"
    if ultima[-1] in COLGANTE:
        return "la conclusión queda colgada en una palabra de enlace"
    return None


def problemas_estructura(g, modo):
    """Bloque 1: gancho breve y completo, capítulos con objetivo, cierre concluido y valor práctico."""
    texto = g.get("narracion", "")
    fs = frases(texto)
    if not fs:
        return ["sin narración"]
    p = []
    max_gancho = 10 if modo == "short" else 12
    if len(fs[0].split()) > max_gancho or not TERMINAL.search(fs[0].strip()):
        p.append(f"el gancho supera {max_gancho} palabras o no es una frase completa")
    corte = cierre_incompleto(texto)
    if corte:
        p.append(corte)
    cap = [c for c in (g.get("capitulos") or []) if isinstance(c, dict)]
    esperados = list(FASES_GUION[modo])
    if [c.get("clave") for c in cap] != esperados:
        p.append(f"faltan capítulos con objetivo ({'/'.join(esperados)})")
    else:
        for c in cap:
            t = str(c.get("texto", "")).strip()
            if not TERMINAL.search(t) or t.endswith(("...", "…")):
                p.append(f"capítulo «{c['clave']}» cortado a mitad de frase")
            if modo == "largo" and not c.get("objetivo"):
                p.append(f"capítulo «{c['clave']}» sin objetivo")
            if modo == "largo" and len(t.split()) < c.get("min_palabras", 0):
                p.append(f"capítulo «{c['clave']}» demasiado breve ({len(t.split())} palabras)")
    practico = next((str(c.get("texto", "")) for c in cap if c.get("clave") == CAPITULO_ACCIONABLE[modo]), "")
    if not ACCIONABLE.search(_ascii(practico or fs[-1])):
        p.append("falta un consejo o ejemplo accionable en el cierre")
    return p


MINUSCULA = set("el la los las un una unos unas este esta estos estas ese esa aquel aquella su sus se lo le y pero "
                "cuando durante tras con sin por para ya aquí allí nadie todo todos".split())


def adelantar_fecha(f, minimo=10):
    """'El canal se inauguró en 1914.' -> 'En 1914, el canal se inauguró.': Álvaro parte los años que cierran una frase larga."""
    m = re.match(r"(.+?),?\s+(en|desde|hasta|hacia)\s+(\d{4})([.!?])$", f)
    if not m or len(f.split()) < minimo:
        return f
    resto = m[1][0].lower() + m[1][1:] if m[1].split()[0].lower() in MINUSCULA else m[1]  # nombres propios intactos
    return f"{m[2].capitalize()} {m[3]}, {resto}{m[4]}"


def _tiene_clave(f, claves):
    return any(c and c in f for c in claves)


def componer(g, gancho, bloques, especificacion=None):
    """Gancho + capítulos en un único texto (una sola toma de voz); guarda capítulos y cuántas frases forman la conclusión."""
    if gancho and bloques and bloques[0].lower().startswith(gancho.lower()):  # Gemini a veces repite el gancho al reajustar
        bloques = [bloques[0][len(gancho):].strip(), *bloques[1:]]
    g["narracion"] = " ".join(b for b in [gancho, *bloques] if b)
    g["n_cierre"] = max(1, len(frases(castellano(bloques[-1]))))
    if especificacion:
        g["capitulos"] = [{**c, "texto": b, "palabras": len(b.split())}
                          for c, b in zip(especificacion, bloques)]
    return g


def sincronizar_capitulos(g):
    """Tras sanear o recortar frases enteras, realinea el texto de los capítulos sin truncar ninguna frase."""
    cap = g.get("capitulos")
    if not cap:
        return g
    fs = frases(g["narracion"])
    pesos = [max(1, len(frases(str(c.get("texto", ""))))) for c in cap]
    total = sum(pesos)
    ini = 0
    for i, (c, p) in enumerate(zip(cap, pesos)):
        fin = len(fs) if i == len(cap) - 1 else min(len(fs), ini + max(1, round(p * len(fs) / total)))
        c["texto"] = " ".join(fs[ini:fin])
        c["palabras"] = len(c["texto"].split())
        ini = fin
    g["n_cierre"] = max(1, len(frases(castellano(cap[-1]["texto"]))))
    return g


def _intocable(i, n, g):
    """Ni el gancho (frase 0) ni la conclusión (fase de impacto completa) se cortan nunca en Python."""
    return i == 0 or i >= n - g.get("n_cierre", 1)


CORTA = {"largo": 9, "short": 6}  # «golpe corto»: el micro-ensayo del Short usa frases de 6-20 palabras a propósito


def sanear(g, modo):
    """Limpieza en Python (antes, reescrituras con Gemini): inglés y abreviaturas traducidos, fechas al principio,
    y se quitan las frases del cuerpo que siguen con inglés o los golpes cortos de relleno (sin cifra ni palabra clave)."""
    claves = [v["clave"] for v in g["visuales"]]
    fs = [adelantar_fecha(f) for f in frases(castellano(g["narracion"]))]
    cuerpo, corta_previa = [], False
    for i, f in enumerate(fs):
        esencial = _intocable(i, len(fs), g) or _tiene_clave(f, claves) or re.search(r"\d", f)
        corta = len(f.split()) < CORTA[modo]
        if i and not esencial and (_ingles(f) or len(f.split()) < 5 or (corta and corta_previa)):
            print(f"  Frase quitada en Python: «{f}»")
            continue
        cuerpo.append(f)
        corta_previa = corta and i > 0
    g["narracion"] = " ".join(cuerpo)
    g["visuales"] = [v for v in g["visuales"] if v["clave"] in g["narracion"]]
    sincronizar_capitulos(g)
    p = problemas(g["narracion"], modo)
    if p:
        print(f"  Aviso (sin gastar Gemini en reescribir): {'; '.join(p)}")
    return g


def recortar(g, sobran, modo=None):
    """Último respaldo (tope de Gemini agotado) para una locución larga: se quitan frases enteras del cuerpo, primero las
    que no llevan palabra clave ni cifra y las más largas; nunca el gancho ni la conclusión."""
    claves = [v["clave"] for v in g["visuales"]]
    fs = frases(g["narracion"])
    orden = sorted((i for i in range(len(fs)) if not _intocable(i, len(fs), g)), key=lambda i: (_tiene_clave(fs[i], claves), bool(re.search(r"\d", fs[i])), -len(fs[i].split())))
    fuera = set()
    for i in orden:
        if sobran <= 0:
            break
        fuera.add(i)
        sobran -= len(fs[i].split())
    g["narracion"] = " ".join(f for i, f in enumerate(fs) if i not in fuera)
    g["visuales"] = [v for v in g["visuales"] if v["clave"] in g["narracion"]]
    sincronizar_capitulos(g)
    print(f"  Recortadas {len(fuera)} frases en Python: {palabras(g)} palabras")
    return bool(fuera)


def cambiar_gancho(g):
    """Gancho que tarda en decirse: se cambia por la opción más corta que vino en la misma respuesta de Gemini."""
    actual = frases(g["narracion"])[0]
    otros = sorted((x for x in g.get("ganchos", []) if len(x.split()) < len(actual.split())), key=lambda x: len(x.split()))
    if otros:
        g["narracion"] = otros[0] + g["narracion"][len(actual):]
        sincronizar_capitulos(g)
    return bool(otros)


def _capitulos_txt(modo):
    return "\n".join(f"- \"{c['clave']}\" ({c['titulo']}): {c['objetivo']}" for c in CAPITULOS[modo])


def _json_relato(modo):
    return ", ".join(f'"{f}": ""' for f in FASES_GUION[modo])


def escribir_guion(inv, modo):
    """UNA llamada: guion + ganchos + escenario + visuales + metadatos; lo demás se arregla en Python (sanear)."""
    n = CONFIG[modo]["palabras"][1]  # se pide el máximo: Gemini (sobre todo flash-lite) suele quedarse corto
    max_gancho = 10 if modo == "short" else 12
    # Versión 12: largos de 10+ min en 5 capítulos con cierre completo y valor práctico; no recicla guiones viejos.
    cache_key = {"modo": modo, "investigacion": inv, "guion_schema": 12}
    # el respaldo gratuito (Nemotron) entrega ~200 palabras para un largo: el reajuste no lo estira, así que ni se acepta ni se reutiliza
    minimo = int(CONFIG[modo]["palabras"][0] * 0.6)
    cacheado = cache_local.leer("guiones", cache_key)
    if cacheado and palabras(cacheado) >= minimo and not problemas_estructura(cacheado, modo):
        print(f"  Guion validado recuperado de caché: {cacheado.get('titulo', inv['tema'])}")
        return cacheado
    arco = inv.get("arco") or {}
    dialecto = "español latino neutro" if modo == "short" else "español neutro/castellano documental"
    formato_txt = ("vertical (YouTube Short de 28 a 35 s)" if modo == "short"
                   else "documental horizontal de 10 a 12 minutos en 5 capítulos")
    # el Short defiende UNA tesis: la idea que pidió el usuario (ángulo) antes que el arco enciclopédico del artículo
    tesis = (inv.get("angulo") or arco.get("planteamiento", "")) if modo == "short" else arco.get("planteamiento", inv.get("angulo", ""))
    palabras_cap = round((CONFIG[modo]["dur"][0] - voz.COLA) * 2.2 / len(CAPITULOS[modo]))
    cuerpo = CUERPO[modo].format(
        dialecto=dialecto, gancho_txt="en 12 palabras como mucho (menos de 4 segundos)", planteamiento=tesis,
        obstaculo=arco.get("obstaculo", "-"), solucion=arco.get("solucion", "-"), impacto=arco.get("impacto", "-"),
        capitulos_txt=_capitulos_txt(modo), claves_capitulo=", ".join(FASES_GUION[modo]),
        n_capitulos=len(CAPITULOS[modo]), palabras_capitulo=palabras_cap)
    v_min, v_max = VISUALES_OBJETIVO[modo]
    for intento in range(2):  # el 2.º intento solo si el JSON llega roto o la estructura falla y aún queda presupuesto
        r, _, modelo = generar(P_GUION.format(formato=formato_txt, tema=inv["tema"], n=n, dialecto=dialecto, cuerpo=cuerpo,
                                              hechos=_hechos(inv), v_min=v_min, v_max=v_max,
                                              json_relato=_json_relato(modo)),
                               json_mode=True, temperatura=0.7)
        try:
            g = extraer_json(r)
        except ValueError as e:
            print(f"  Guion rechazado (intento {intento + 1}): {e}")
            continue
        g = g if isinstance(g, dict) else {}
        relato = g.get("relato") if isinstance(g.get("relato"), dict) else {}
        fases = FASES_GUION[modo]
        bloques = [" ".join(str(relato.get(f, "")).split()) for f in fases]
        if not all(bloques) or not g.get("titulo"):
            print(f"  Guion rechazado (intento {intento + 1}): falta título o capítulos {[f for f, b in zip(fases, bloques) if not b]}")
            continue
        ganchos = [castellano(" ".join(str(x).split())) for x in g.get("ganchos") or [] if str(x).strip()]
        g["ganchos"] = [x if re.search(r"[.!?]$", x) else x + "." for x in ganchos]
        validos = [x for x in g["ganchos"] if len(x.split()) <= max_gancho and not _ingles(x)]
        gancho = (validos or sorted(g["ganchos"], key=lambda x: len(x.split())) or [""])[0]
        componer(g, gancho, bloques, CAPITULOS[modo])
        g["visuales"] = [v for v in g.get("visuales", []) if isinstance(v, dict) and v.get("clave")]
        g["escenario"] = motor.escenario_para(g.get("escenario"), inv["tema"] + " " + g["narracion"])
        g = sanear(g, modo)
        estructura = problemas_estructura(g, modo)
        if estructura and intento == 0:
            print(f"  Guion rechazado (intento 1): {'; '.join(estructura)}")
            continue
        print(f"  Guion: {palabras(g)} palabras, {len(g['capitulos'])} capítulos, {len(g['visuales'])} visuales, "
              f"gancho «{frases(g['narracion'])[0]}» ({modelo})")
        if estructura:
            print(f"  Aviso de estructura (no se cachea): {'; '.join(estructura)}")
        if palabras(g) < minimo:  # se usa igual, pero no se cachea: cuando Gemini vuelva escribirá uno completo
            print(f"  Aviso: guion corto ({palabras(g)} de {minimo} palabras); el video saldrá más breve de lo normal.")
            return g
        if not estructura:
            try:
                cache_local.guardar("guiones", cache_key, g)
            except OSError as e:
                print(f"  Aviso: no se pudo guardar caché del guion ({type(e).__name__}).")
        return g
    raise RuntimeError("Gemini no devolvió un relato continuo válido")


INGLES = set("""the of and in on at to with from by about approximately approx million millions billion billions thousand
which was were is are has have its""".split()) | set(MESES)
OBRAS_EN = set("works bridge tower dam tunnel port project railway station building center centre lock canal".split())
# meses, magnitudes y sustantivos ingleses de nombres de obras ("Delta Works" -> "Plan Delta") cuentan aunque vayan con mayúscula
ABREVIATURAS = re.compile(r"\b(?:ca|c|approx|aprox|etc|vs)\.|\b(?:CHF|USD|EUR|GBP)\b|US\$|[$€£]|km²|km2\b|m²|m³|n\.º")


def _ingles(texto):
    return sorted({w for w in re.findall(r"[A-Za-z]+", texto) if (w.lower() in INGLES and (w.islower() or w.lower() in MESES
                                                                                          or w.lower().startswith(("mill", "bill")))) or (w.lower() in OBRAS_EN - {"canal"} and not w.islower())})


def problemas(texto, modo="largo"):
    """Lo que delata una lectura de enciclopedia: palabras en inglés, abreviaturas técnicas o un gancho largo."""
    ing = _ingles(texto)
    abr = sorted(set(ABREVIATURAS.findall(texto)))
    gancho = len(re.split(r"(?<=[.!?])\s+", texto.strip())[0].split())
    max_gancho = 10 if modo == "short" else 12
    cortas = [len(f.split()) < CORTA[modo] for f in re.split(r"(?<=[.!?])\s+", texto.strip())[1:]]  # el gancho va aparte
    seguidas = any(a and b for a, b in zip(cortas, cortas[1:])) or sum(cortas) > 4
    return ([f"palabras en inglés: {', '.join(ing)}"] if ing else []) + ([f"abreviaturas: {', '.join(abr)}"] if abr else []) + \
        ([f"el gancho tiene {gancho} palabras (máximo {max_gancho})"] if gancho > max_gancho else []) + \
        (["golpes cortos seguidos o demasiados: suena entrecortado; únelos a la frase de al lado"] if seguidas else [])


def duracion_gancho(texto, pal):
    """Segundos hasta que termina de sonar la primera frase (WordBoundary de la toma)."""
    toks = texto.split()
    n1 = len(re.split(r"(?<=[.!?])\s+", texto.strip())[0].split())
    ini = motor.tiempos_tokens(toks, pal)[n1 - 1]
    return next((b for a, b, _ in pal if abs(a - ini) < 1e-6), ini + .5)


TONO = {"largo": "Tono documental cinematográfico, no de enciclopedia, con frases de 12 a 28 palabras y algún golpe corto de 5 a 9,",
        "short": "Micro-ensayo directo en segunda persona («tú») con UNA sola tesis, frases claras de 6 a 20 palabras,"}


def queda_presupuesto():
    return not gemini.TOPE or gemini.llamadas < gemini.TOPE


def reajustar(g, inv, n, modo):
    """Duración fuera de rango: Gemini reescribe el relato a ~n palabras con el MISMO gancho y todos los capítulos completos
    (una llamada). Devuelve True si se aplicó; si no mejora o rompe el cierre, se queda la versión anterior."""
    actual, fs = palabras(g), frases(g["narracion"])
    gancho = fs[0]
    fases = FASES_GUION[modo]
    r, _, _ = generar(P_REAJUSTAR.format(n=n - len(gancho.split()), actual=actual - len(gancho.split()), gancho=gancho,
                                         capitulos_txt=_capitulos_txt(modo), json_relato=_json_relato(modo),
                                         claves=", ".join(f"«{v['clave']}»" for v in g["visuales"]),
                                         hechos=_hechos(inv), narracion=" ".join(fs[1:]), tono=TONO[modo]),
                      json_mode=True, temperatura=0.4)
    try:
        j = extraer_json(r)
    except ValueError:
        j = {}
    relato = j.get("relato") if isinstance(j, dict) and isinstance(j.get("relato"), dict) else {}
    bloques = [" ".join(str(relato.get(f, "")).split()) for f in fases]
    nuevo = componer(dict(g), gancho, bloques, CAPITULOS[modo])
    estructura = problemas_estructura(nuevo, modo) if all(bloques) else ["capítulos vacíos"]
    # cerca de verdad del objetivo (±20 %): en la prueba Gemini acortó 141 -> 78 con objetivo 109 y el Short se quedó en 35 s
    if all(bloques) and len(frases_malas(nuevo["narracion"])) <= 1 and abs(palabras(nuevo) - n) <= n * 0.2 and not estructura:
        g.update(sanear(nuevo, modo))
        print(f"  Reajustado con Gemini: {actual} -> {palabras(g)} palabras (objetivo {n}), "
              f"{len(fases)} capítulos completos")
        return True
    print(f"  Reajuste descartado ({palabras(nuevo)} palabras para objetivo {n}, capítulos vacíos {[f for f, b in zip(fases, bloques) if not b]}, "
          f"frases rotas {len(frases_malas(nuevo['narracion']))}, estructura {estructura}): sigue la versión anterior")
    return False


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
    voz_nombre = voz.VOZ_SHORT if modo == "short" else voz.VOZ_LARGO
    tope_gancho = 4.5 if modo == "short" else 4.0  # gancho del Short: 10 palabras
    mp3 = tmp / "voz.mp3"
    ultima = 4  # 5 tomas (edge-tts no gasta Gemini): da margen para medir tras cada reajuste y tras el respaldo en Python
    for intento in range(ultima + 1):
        g["narracion"] = voz.limpiar(g["narracion"])  # un párrafo, sin ; : ni rayas, cifras en dígitos: voz sin cortes
        cifras_juntas(g)
        pal = voz.narrar(g["narracion"], mp3, voz_nombre=voz_nombre)
        total = pal[-1][1] + voz.COLA
        cortes, gancho = voz.cortes_en_cifras(mp3, pal), duracion_gancho(g["narracion"], pal)
        print(f"  Locución [{voz_nombre}] (toma {intento + 1}): {total:.1f}s, {len(pal) / pal[-1][1]:.2f} palabras/s "
              f"(objetivo {dmin:.0f}-{dmax:.0f}s), gancho {gancho:.1f}s"
              + (f", cifras partidas por una pausa: {cortes}" if cortes else ", sin pausas dentro de las cifras"))
        if dmin <= total <= dmax and not cortes and gancho <= tope_gancho:
            break
        por_segundo = len(pal) / pal[-1][1]
        cambio = False
        if not dmin <= total <= dmax:
            objetivo = round(((dmin + dmax) / 2 - voz.COLA) * por_segundo)
            for _ in range(2):  # Gemini reajusta mientras quede presupuesto (2 como mucho por toma, también sin tope)
                if cambio or not queda_presupuesto():
                    break
                cambio = reajustar(g, inv, objetivo, modo)
            # último respaldo: tope agotado o Gemini falló en esta toma (si no, una locución de 61,6 s abortaba el video
            # aunque quedaba presupuesto: dos reajustes descartados seguidos y ningún recorte)
            if not cambio and total > dmax:
                cambio = recortar(g, palabras(g) - objetivo, modo)
        if gancho > tope_gancho:
            cambio = cambiar_gancho(g) or cambio
        if cortes:  # la frase que cierra con esa cifra pasa a empezar por ella
            antes = g["narracion"]
            g["narracion"] = " ".join(adelantar_fecha(f, 0) if any(c in f for c, _ in cortes) else f for f in frases(antes))
            cambio = cambio or g["narracion"] != antes
        if not cambio or intento == ultima:
            # sin más arreglos posibles: el video sale con la duración que tenga, no se aborta
            print(f"  Toma aceptada con avisos: {total:.1f}s (objetivo {dmin:.0f}-{dmax:.0f}s).")
            break
    dur = voz.masterizar(mp3, pal[-1][1], tmp / "voz.m4a")
    return g, pal, dur, tmp / "voz.m4a"


def slug(texto):
    t = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60]


def descripcion(g, inv, modo):
    fuentes = "\n".join(f"- {f['titulo']}: {f['url']}" for f in inv["fuentes"])
    tags = " ".join("#" + re.sub(r"\W", "", t.title()) for t in g.get("etiquetas", [])[:3])
    return (f"{g.get('descripcion', '').strip()}\n\nDatos verificados con:\n{fuentes}\n\n"
            f"ALESSANDRO · Documentales animados sobre el mundo, la mente humana, el dinero, la historia y el poder.\n{tags}"
            + (" #Shorts" if modo == "short" else ""))


def crear(modo, subir=False, tema=None, prueba=False, production_id=None, intento=1):
    hoy = dt.datetime.now(MADRID).date()
    print(f"== ALESSANDRO · {modo} · {hoy}{' · PRUEBA' if prueba else ''}")
    gemini.llamadas = 0  # el tope GEMINI_TOPE_VIDEO cuenta por video
    inv = investigar(modo, tema)
    g = escribir_guion(inv, modo)
    out = RAIZ / "salida" / ("prueba" if prueba else modo)
    tmp = out / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    g, pal, dur, audio = locucion(g, inv, modo, tmp)
    print(f"  Voz final: {dur:.2f}s, {voz.lufs(audio):.1f} LUFS · llamadas a Gemini en este video: {gemini.llamadas}")
    plan = motor.planificar(g["narracion"], g["visuales"], pal, dur, g["escenario"])
    print(f"  Plan: escenario «{g['escenario']}» en {len(plan)} actos de "
          + " / ".join(f"{e['fin'] - e['ini']:.1f}s ({len(e['focos'])} zonas)" for e in plan))
    marca_produccion = f"_{slug(str(production_id))[:24]}" if production_id else ""
    intento = max(1, int(intento))
    base = out / f"{hoy}_{modo}_{slug(g['titulo'])}{marca_produccion}_r{intento:02d}"
    # Nunca se sobreescribe un render previo: cada recuperación obtiene una ruta distinta.
    def existe_salida(ruta_base):
        return any(p.exists() for p in (
            ruta_base.with_suffix(".mp4"), ruta_base.with_suffix(".json"),
            ruta_base.with_name(ruta_base.name + "_plan.json"),
            ruta_base.with_name(ruta_base.name + "_voz.m4a"),
            ruta_base.with_name(ruta_base.name + "_miniatura.jpg"),
        ))

    while existe_salida(base):
        intento += 1
        base = out / f"{hoy}_{modo}_{slug(g['titulo'])}{marca_produccion}_r{intento:02d}"
    video = motor.renderizar(plan, modo, base.with_suffix(".mp4"), audio=audio)
    meta = {"modo": modo, "tema": inv["tema"], "titulo": g["titulo"][:100], "descripcion": descripcion(g, inv, modo),
            "etiquetas": g.get("etiquetas", []), "fuentes": inv["fuentes"], "hechos": inv["hechos"], "duracion": dur,
            "narracion": g["narracion"], "capitulos": g.get("capitulos", []),
            "arco": inv.get("arco", {}), "escenario": g["escenario"]}
    if modo == "largo":
        m = {"texto": g["titulo"], **{k: v for k, v in (g.get("miniatura") or {}).items() if v}, "escenario": g["escenario"]}
        meta["miniatura"] = str(motor.miniatura(m, base.with_name(base.name + "_miniatura.jpg")))
    base.with_suffix(".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(tmp / "voz.m4a", base.with_name(base.name + "_voz.m4a"))  # para escuchar la toma sola
    base.with_name(base.name + "_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  Video: {video}")

    # Control de calidad automático
    informe_q = {"aprobado": False, "errores": ["No se completó la auditoría."]}
    try:
        import revisar_calidad
        informe_q = revisar_calidad.auditar(video, meta)
        revisar_calidad.imprimir_informe(informe_q)
    except Exception as e:
        print(f"  Aviso: no se pudo completar la auditoría de calidad: {e}")

    if subir and not informe_q.get("aprobado", False):
        raise RuntimeError("La auditoría de calidad no aprobó el video; se cancela la subida.")

    if prueba:
        pass  # ni YouTube ni historial.txt: el tema sigue disponible
    elif subir:
        from subir_youtube import subir as subir_yt
        subir_yt(video)  # registra en historial.txt con el enlace
    else:
        registrar(modo, inv, meta["titulo"])
    shutil.rmtree(tmp, ignore_errors=True)
    return video


assert cifras_juntas({"narracion": "Pesa 463 000 t, 22 500 MW y 0.36 m", "visuales": [{"clave": "463 000"}]}) == \
    {"narracion": "Pesa 463.000 t, 22.500 MW y 0,36 m", "visuales": [{"clave": "463.000"}]}
assert frases_malas("Un gran gigante. Sube lento hacia la cima. Y así, durante cien años, el canal movió el comercio. "
                    + "Y " * 35 + "fin.") == ["Un gran gigante.", ("Y " * 35 + "fin.")]
assert problemas("Un barco sube una montaña sin salir del agua. Costó 5 billion CHF ca. 1900 en October.") == \
    ["palabras en inglés: October, billion", "abreviaturas: CHF, ca.",
     "golpes cortos seguidos o demasiados: suena entrecortado; únelos a la frase de al lado"]  # "ca." parte la frase
assert problemas("Una sola frase de gancho que se alarga muchísimo más de la cuenta sin llegar nunca al choque.") == \
    ["el gancho tiene 18 palabras (máximo 12)"]
assert problemas("El Golden Gate resistió. Lo vieron 2 millones de personas en 1937.") == []
assert problemas("La marea golpea el puerto. El plan Delta Works cerró el mar en aquella década.") == ["palabras en inglés: Works"]
assert problemas("Róterdam domina el comercio. La innovación lidera el cambio. La industria se transforma.") == \
    ["golpes cortos seguidos o demasiados: suena entrecortado; únelos a la frase de al lado"]
assert adelantar_fecha("El canal unió los dos océanos tras décadas de obras y se inauguró en 1914.") == \
    "En 1914, el canal unió los dos océanos tras décadas de obras y se inauguró."
assert adelantar_fecha("Róterdam levantó la barrera más grande del mundo hasta que terminó en 1997.") == \
    "En 1997, Róterdam levantó la barrera más grande del mundo hasta que terminó."
_silencio = contextlib.redirect_stdout(io.StringIO())  # las autopruebas no ensucian el log del robot
_silencio.__enter__()
_g = sanear({"narracion": "¿Cómo se frena el mar? Los ingenieros sellaron el estuario con compuertas gigantes que pesan 15.000 toneladas. "
                          "La innovación lidera el cambio. Todo cambia. El plan Delta Works blindó la costa holandesa para siempre jamás. "
                          "El país entero respiró tranquilo durante décadas, sabiendo que el mar ya no ganaría.",
             "visuales": [{"clave": "compuertas"}, {"clave": "nada"}]}, "largo")
assert "Todo cambia" not in _g["narracion"] and "Works" not in _g["narracion"] and "15.000" in _g["narracion"], _g
assert _g["visuales"] == [{"clave": "compuertas"}]
_g = {"narracion": "Gancho larguísimo que tarda una eternidad en decirse entero. Cuerpo uno con datos. Final.",
      "ganchos": ["Gancho corto aquí.", "Otro gancho más largo de la cuenta."], "visuales": []}
assert cambiar_gancho(_g) and _g["narracion"].startswith("Gancho corto aquí. Cuerpo uno")
_g = {"narracion": "Gancho. " + "Frase de relleno sin clave alguna aquí. " * 3 + "La compuerta cerró. Fin del relato.",
      "visuales": [{"clave": "compuerta"}]}
assert recortar(_g, 10) and "La compuerta cerró." in _g["narracion"] and palabras(_g) == 14, _g  # 28 - 2 frases de 7
_g = componer({"visuales": []}, "Gancho del choque.", ["Planteo largo sin clave ninguna aquí dentro.", "Giro de relleno sin clave alguna.",
                                                       "Mecanismo de relleno sin clave.", "Conclusión uno sin clave. Remate final memorable."])
assert _g["n_cierre"] == 2 and recortar(_g, 100)
assert _g["narracion"] == "Gancho del choque. Conclusión uno sin clave. Remate final memorable.", _g  # gancho y cierre intactos
assert componer({}, "¿Y si no bastara?", ["¿Y si no bastara? Crees que sí.", "B.", "C.", "D."])["narracion"] == \
    "¿Y si no bastara? Crees que sí. B. C. D."  # el gancho repetido por Gemini no se oye dos veces
_silencio.__exit__(None, None, None)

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
