"""Motor de storyboard semántico y dirección cinematográfica para ALESSANDRO 2.5D."""
from __future__ import annotations

import math
import re
import unicodedata

from escenarios_alessandro import ESCENARIOS_25D
from identidad_alessandro import (
    EMOCION_A_EXPRESION,
    paleta_para,
    validar_personaje,
)

STOPWORDS = set(
    "el la los las un una unos unas de del al y o u e a en con por para sin sobre entre "
    "hasta desde hacia contra tras segun durante mediante que quien cual cuyo como cuando "
    "donde mientras aunque porque pues pero sino ni ya aun solo tambien muy mas menos tan "
    "tu te ti su sus mi mis me nos se lo le les este esta estos estas ese esa esos esas "
    "aquel aquella esto eso aquello todo toda todos todas otro otra otros otras mismo misma "
    "ser es son era fue han has hay esta estan estar tener tiene tienes hacer hace haces "
    "poder puede puedes decir dice ver ve dar da ir va vas".split()
)

EMOCION_REGLAS = {
    "ansiedad": "ansiedad estres alarma prisa notificacion pantalla ruido presion agobio tarde atrapado",
    "frustracion": "frustracion desperdiciar repetir mismo error fracaso trampa obstaculo cansado harto",
    "miedo": "miedo temor peligro infierno oscuro sombra crisis colapso perder riesgo abismo",
    "ambicion": "ambicion meta exito riqueza fortuna crecer poder futuro construir cima logro",
    "disciplina": "disciplina habito constancia esfuerzo entrenar madrugar foco orden silencio control",
    "concentracion": "mente cerebro pensar analizar entender atencion estudio libro diario escribir",
    "soledad": "solo soledad vacio nadie silencio lejos espejo reflejo noche",
    "tranquilidad": "calma serenidad paz tranquilo respirar equilibrio sabiduria estoico aceptar",
    "superacion": "superar cambiar despertar romper libre avanzar camino nuevo transformar potencial",
    "satisfaccion": "satisfaccion orgullo sonrisa luz lograr recompensa triunfo paz",
    "asombro": "secreto verdad descubrir revelar sorpresa nunca sabias invisible",
}

ACCIONES_POR_ESCENARIO = {
    "habitacion_despertar": ("apagando_alarma", "mirar_movil"),
    "escritorio_cenital": ("escribiendo", "escribir"),
    "escritorio_pantalla": ("frente_pantalla", "mirar_movil"),
    "espejo_introspeccion": ("frente_espejo", "girar_mirada"),
    "pasillo_puertas": ("de_pie", "respirar"),
    "bifurcacion_caminos": ("bifurcacion", "girar_mirada"),
    "calle_nocturna": ("caminando", "caminar"),
    "multitud_ciudad": ("de_pie", "girar_mirada"),
    "cerebro_metafora": ("pensando", "ondas_voz"),
    "reloj_tiempo": ("mirando_reloj", "mirar_reloj"),
    "gimnasio_esfuerzo": ("cargando_peso", "cargar"),
    "arquitectura_estoica": ("meditando", "meditar"),
    "acantilado_tormenta": ("observando_horizonte", "respirar"),
    "biblioteca_sabiduria": ("escribiendo", "escribir"),
    "boveda_finanzas": ("pensando", "respirar"),
    "balanza_decision": ("de_pie", "respirar"),
    "montana_cima": ("celebrando", "celebrar"),
    "prision_habitos": ("de_pie", "respirar"),
}

ENCUADRES = ("plano_general", "plano_medio", "primer_plano", "detalle", "cenital", "over_shoulder")
CAMARAS_SUAVES = ("push_in", "pull_back", "pan_der", "pan_izq", "tilt_up", "seguimiento")
TRANSICIONES = ("crossfade", "pan_slide", "luz_revelacion", "rack_focus")
PLANOS_APOYO = ("cenital_nota", "diagrama_flujo", "diagrama_curva", "ficha_editorial")


def normalizar(texto: str) -> str:
    n = unicodedata.normalize("NFKD", str(texto or "").lower())
    return re.sub(r"[^a-z0-9\s]", " ", n.encode("ascii", "ignore").decode())


def _limpiar_token(tok: str) -> str:
    return tok.strip(".,;:¡!¿?«»\"'()—-")


def _es_palabra_clave(tok: str) -> bool:
    limpio = _limpiar_token(tok)
    if not limpio:
        return False
    if re.search(r"\d", limpio):
        return True
    n = normalizar(limpio).strip()
    return len(n) >= 4 and n not in STOPWORDS


def detectar_emocion(texto: str, progreso: float, hint_color: str = "") -> str:
    """Identifica la emoción principal del fragmento según léxico y arco narrativo."""
    n = normalizar(texto)
    toks = set(n.split())
    puntajes = {}
    for emo, raices in EMOCION_REGLAS.items():
        puntajes[emo] = sum(1 for r in raices.split() if r in n or r in toks)
    mejor = max(puntajes, key=puntajes.get)
    if puntajes[mejor] > 0:
        return mejor
    if hint_color == "rojo":
        return "frustracion"
    if hint_color == "azul":
        return "concentracion"
    if hint_color == "verde":
        return "superacion"
    if progreso < 0.25:
        return "asombro"
    if progreso < 0.58:
        return "frustracion"
    if progreso < 0.82:
        return "concentracion"
    return "superacion"


def detectar_objetos(texto: str, escenario: str) -> list[str]:
    """Extrae objetos metafóricos y concretos presentes en la narración."""
    n = normalizar(texto)
    mapa = [
        ("alarma", ("alarma", "despert", "manana", "suena")),
        ("telefono", ("telefono", "movil", "pantalla", "notificacion", "redes", "scroll")),
        ("reloj", ("reloj", "hora", "horas", "minuto", "tiempo", "tarde", "anos", "dias")),
        ("diario", ("diario", "escrib", "cuaderno", "papel", "nota", "promet")),
        ("espejo", ("espejo", "reflejo", "mismo", "identidad", "rostro")),
        ("puerta_luz", ("puerta", "umbral", "salir", "entrar", "oportunidad", "cambio")),
        ("dos_caminos", ("camino", "caminos", "elegir", "eleccion", "recompensa", "inmediata", "esfuerzo", "futuro")),
        ("libros", ("libro", "aprender", "estudi", "saber", "lectura", "mente")),
        ("monedas", ("dinero", "precio", "costo", "riqueza", "ahorr", "pobre", "valor")),
        ("grafica", ("crec", "caida", "subir", "bajar", "resultado", "porcentaje", "datos")),
        ("balanza", ("equilib", "pesar", "balanza", "justicia", "comparar", "consecuencia")),
        ("cadenas", ("cadena", "atado", "preso", "prision", "trampa", "comodo", "habito")),
        ("ondas_voz", ("voz", "oy", "ruido", "eco", "dijo", "pensamiento", "cabeza")),
        ("llamas", ("fuego", "llama", "infierno", "peligro", "ard", "urgencia")),
        ("rayos_luz", ("luz", "amanecer", "sol", "verdad", "despertar", "claridad", "potencial")),
    ]
    encontrados = []
    for obj, claves in mapa:
        if any(c in n for c in claves):
            encontrados.append(obj)
    if not encontrados:
        encontrados = list(ESCENARIOS_25D[escenario]["objetos"][:2])
    return encontrados[:3]


def _extraer_tarjeta(texto: str) -> dict | None:
    """Detecta una cifra, hora o año relevante para mostrar una tarjeta editorial sutil."""
    m_hora = re.search(r"\b(\d{1,2}:\d{2})\b", texto)
    if m_hora:
        return {"titulo": m_hora.group(1), "subtitulo": "Cada día"}
    m_pct = re.search(r"\b(\d+(?:[.,]\d+)?\s*%)", texto)
    if m_pct:
        return {"titulo": m_pct.group(1), "subtitulo": "Dato verificado"}
    m_num = re.search(r"\b(\d{4}|\d{1,3}(?:\.\d{3})+|\d+\s+(?:años|días|horas|minutos|segundos|millones|veces))\b", texto, re.I)
    if m_num:
        return {"titulo": m_num.group(1).upper(), "subtitulo": ""}
    return None


def elegir_escenario(
    texto: str,
    escenario_macro: str,
    progreso: float,
    recientes: list[str],
    usos: dict[str, int],
    tema: str = "",
) -> str:
    """Selecciona el escenario 2.5D que mejor narra el fragmento, garantizando variación visual."""
    n = normalizar(texto)
    n_tema = normalizar(tema)
    puntajes = {}
    for nombre, info in ESCENARIOS_25D.items():
        score = 0.0
        for r in info["raices"].split():
            if r in n:
                score += 2.5
            elif r in n_tema:
                score += 0.4
        # Penalización fuerte por repetición inmediata o sobreuso
        if recientes and nombre == recientes[-1]:
            score -= 8.0
        elif nombre in recientes[-2:]:
            score -= 4.0
        score -= usos.get(nombre, 0) * 1.8
        # Ajuste por arco narrativo cuando no hay señal literal fuerte
        if progreso < 0.25 and nombre in ("habitacion_despertar", "espejo_introspeccion", "escritorio_pantalla", "calle_nocturna"):
            score += 0.7
        elif 0.25 <= progreso < 0.6 and nombre in ("reloj_tiempo", "prision_habitos", "multitud_ciudad", "escritorio_pantalla", "cerebro_metafora"):
            score += 0.7
        elif 0.6 <= progreso < 0.85 and nombre in ("bifurcacion_caminos", "balanza_decision", "gimnasio_esfuerzo", "arquitectura_estoica", "escritorio_cenital"):
            score += 0.7
        elif progreso >= 0.85 and nombre in ("pasillo_puertas", "montana_cima", "acantilado_tormenta", "biblioteca_sabiduria"):
            score += 0.9
        # Afinidad suave con el macro-escenario heredado
        if escenario_macro in ("rascacielos", "puerto") and nombre == "boveda_finanzas":
            score += 0.6
        elif escenario_macro in ("acueducto", "presa", "puente") and nombre == "arquitectura_estoica":
            score += 0.6
        elif escenario_macro == "tunel" and nombre in ("pasillo_puertas", "prision_habitos"):
            score += 0.6
        elif escenario_macro == "gravedad" and nombre in ("cerebro_metafora", "acantilado_tormenta"):
            score += 0.6
        puntajes[nombre] = score
    return max(puntajes, key=puntajes.get)


def _elegir_encuadre(escenario: str, emocion: str, objetos: list[str], previo_enc: str | None, idx: int) -> str:
    """Alterna planos generales, medios, primeros planos y cenitales con propósito narrativo."""
    if escenario == "escritorio_cenital":
        cand = "cenital"
    elif emocion in ("miedo", "soledad", "ansiedad", "asombro") and idx % 2 == 1:
        cand = "primer_plano"
    elif "reloj" in objetos or "diario" in objetos or "balanza" in objetos:
        cand = "detalle" if previo_enc != "detalle" else "plano_medio"
    else:
        cand = ESCENARIOS_25D[escenario]["encuadre_default"]

    if cand == previo_enc:
        alternativas = [e for e in ENCUADRES if e != previo_enc and (e != "cenital" or escenario == "escritorio_cenital")]
        cand = alternativas[idx % len(alternativas)]
    return cand


def _elegir_camara(encuadre: str, emocion: str, idx: int, previo_cam: str | None) -> str:
    if encuadre == "primer_plano" or emocion in ("miedo", "ansiedad", "concentracion"):
        cam = "push_in"
    elif encuadre == "plano_general" and emocion in ("superacion", "satisfaccion", "tranquilidad"):
        cam = "pull_back"
    elif encuadre == "cenital":
        cam = "pull_back" if idx % 2 == 0 else "push_in"
    else:
        cam = CAMARAS_SUAVES[idx % len(CAMARAS_SUAVES)]
    if cam == previo_cam:
        opciones = [c for c in CAMARAS_SUAVES if c != previo_cam]
        cam = opciones[idx % len(opciones)]
    return cam


def _elegir_sfx(emocion: str, escenario: str, objetos: list[str], idx: int, es_giro: bool) -> str:
    if idx == 0 or es_giro:
        return "impacto_profundo"
    if "reloj" in objetos or escenario == "reloj_tiempo":
        return "tic_tac"
    if "diario" in objetos or escenario == "escritorio_cenital":
        return "tecla_papel"
    if escenario in ("calle_nocturna", "acantilado_tormenta"):
        return "ambiente_lluvia"
    if emocion in ("superacion", "satisfaccion", "tranquilidad"):
        return "campana_dorada"
    return "whoosh_suave"


def _elegir_plano_apoyo(
    texto: str,
    escenario: str,
    tarjeta: dict | None,
    idx: int,
    ultimo_apoyo_idx: int,
    ultimo_apoyo_tipo: str | None,
) -> tuple[str | None, dict | None]:
    """Inserta planos de apoyo editoriales (cenitales, notas, diagramas) con ritmo limpio sin repetirse."""
    if escenario == "escritorio_cenital" and idx - ultimo_apoyo_idx >= 2:
        tipo = "cenital_nota"
    elif idx < 1 or idx - ultimo_apoyo_idx < 3:
        return None, None
    else:
        n = normalizar(texto)
        if any(k in n for k in ("diario", "nota", "cuaderno", "escrib", "anotar", "plan", "paso", "regla")):
            tipo = "cenital_nota"
        elif tarjeta or any(k in n for k in ("crec", "caida", "porcentaje", "cifra", "resultado", "escala", "nivel", "datos")):
            tipo = "diagrama_curva"
        elif any(k in n for k in ("porque", "entonces", "causa", "efecto", "sistema", "habito", "circuito", "decision", "elegir")):
            tipo = "diagrama_flujo"
        elif idx - ultimo_apoyo_idx >= 4:
            tipo = "ficha_editorial"
        else:
            return None, None

    if tipo == ultimo_apoyo_tipo:
        alternos = [p for p in PLANOS_APOYO if p != ultimo_apoyo_tipo]
        tipo = alternos[idx % len(alternos)]

    claves_seg = [
        _limpiar_token(t).upper()
        for t in texto.split()
        if _es_palabra_clave(t)
    ]
    claves_unicas = list(dict.fromkeys(claves_seg))
    titulo = (tarjeta or {}).get("titulo") or (claves_unicas[0] if claves_unicas else "IDEA CLAVE")
    etiquetas = claves_unicas[:3] if len(claves_unicas) >= 2 else (claves_unicas + ["ENFOQUE", "ACCIÓN"])[:3]
    tendencia = "baja" if any(k in normalizar(texto) for k in ("caida", "pierd", "desperdici", "menos", "error")) else "sube"
    return tipo, {"titulo": titulo[:24], "etiquetas": [e[:14] for e in etiquetas], "tendencia": tendencia}


def segmentar_narracion(toks: list[str], tt: list[float], palabras: list[tuple[float, float, str]], dur: float) -> list[dict]:
    """Divide el guion continuo en fragmentos narrativos cortos y dinámicos (1.8s - 5.2s aprox)."""
    if not toks:
        return [{"ini": 0.0, "fin": round(dur, 3), "texto": "", "i0": 0, "i1": 0}]

    # Fronteras naturales en puntos y comas
    cortes_naturales = [0]
    for i in range(1, len(toks)):
        prev = toks[i - 1]
        dt_bloque = tt[i] - tt[cortes_naturales[-1]]
        es_punto = bool(re.search(r"[.!?]$", prev))
        es_coma = bool(re.search(r"[,;:]$", prev))
        if es_punto and dt_bloque >= 2.0:
            cortes_naturales.append(i)
        elif es_coma and dt_bloque >= 2.7:
            cortes_naturales.append(i)
        elif dt_bloque >= 4.4 and _es_palabra_clave(toks[i]):
            cortes_naturales.append(i)

    # Fusionar último fragmento si quedó demasiado corto (< 1.6s)
    if len(cortes_naturales) >= 2 and dur - tt[cortes_naturales[-1]] < 1.6:
        cortes_naturales.pop()

    # Si un bloque quedó > 5.2s sin coma, partirlo por la mitad en una palabra clave
    expandidos = []
    for idx, i0 in enumerate(cortes_naturales):
        i1 = cortes_naturales[idx + 1] if idx + 1 < len(cortes_naturales) else len(toks)
        t0 = 0.0 if idx == 0 else max(0.0, tt[i0] - 0.12)
        t1 = dur if idx + 1 == len(cortes_naturales) else max(t0 + 0.5, tt[i1] - 0.12)
        if t1 - t0 > 5.2 and i1 - i0 >= 8:
            mid = (i0 + i1) // 2
            cands = [k for k in range(max(i0 + 3, mid - 3), min(i1 - 3, mid + 4)) if _es_palabra_clave(toks[k])]
            split_k = cands[0] if cands else mid
            expandidos.append((i0, split_k))
            expandidos.append((split_k, i1))
        else:
            expandidos.append((i0, i1))

    segmentos = []
    for idx, (i0, i1) in enumerate(expandidos):
        ini = 0.0 if idx == 0 else round(max(0.0, tt[i0] - 0.12), 3)
        fin = round(dur, 3) if idx + 1 == len(expandidos) else round(max(ini + 1.25, tt[i1] - 0.12), 3)
        if segmentos and fin - ini < 1.25:
            prev_seg = segmentos[-1]
            prev_seg["fin"] = fin
            prev_seg["i1"] = i1
            prev_seg["texto"] = " ".join(toks[prev_seg["i0"]:i1])
            continue
        segmentos.append({
            "ini": ini,
            "fin": fin,
            "i0": i0,
            "i1": i1,
            "texto": " ".join(toks[i0:i1]),
        })
    return segmentos


def construir_subtitulos(toks: list[str], tt: list[float], palabras: list[tuple[float, float, str]], ini: float, fin: float, es_ultimo: bool) -> list[dict]:
    """Construye cartelas cinéticas sincronizadas por palabra (1-7 palabras, corte natural en puntuación)."""
    indices = [m for m in range(len(toks)) if ini <= tt[m] < fin or (es_ultimo and tt[m] >= fin)]
    if not indices:
        return []
    # Mapear fin de cada palabra sin huecos bruscos para resaltar la palabra activa de forma fluida
    fines = {}
    for m in indices:
        t_ini = tt[m]
        t_sig = tt[m + 1] if m + 1 < len(tt) else fin
        fines[m] = round(max(t_ini + 0.14, min(t_sig, t_ini + 0.85)), 3)

    cartelas, cur = [], []
    for m in indices:
        w = toks[m]
        cur.append({"w": w, "t": round(max(0.0, tt[m] - ini), 3), "fin": round(max(0.0, fines[m] - ini), 3), "m": m})
        pausa_despues = (m + 1 < len(toks)) and (tt[m + 1] - tt[m] > 0.55)
        if len(cur) >= 6 or (len(cur) >= 2 and re.search(r"[.,;:!?]$", w)) or (len(cur) >= 3 and pausa_despues):
            cartelas.append(cur)
            cur = []
    if cur:
        if cartelas and len(cur) < 2 and len(cartelas[-1]) + len(cur) <= 7:
            cartelas[-1].extend(cur)
        else:
            cartelas.append(cur)

    # Elegir 1-2 palabras clave por cartela para resaltado cálido + caja editorial
    salida = []
    for grupo in cartelas:
        fuertes = [p for p in grupo if _es_palabra_clave(p["w"])]
        # Preferir cifras o las palabras más largas/significativas
        elegidas = sorted(
            fuertes,
            key=lambda p: (bool(re.search(r"\d", p["w"])), len(_limpiar_token(p["w"]))),
            reverse=True,
        )[:2]
        claves_m = {p["m"] for p in elegidas}
        salida.append({
            "t": grupo[0]["t"],
            "palabras": [
                {"w": p["w"], "t": p["t"], "fin": p["fin"], "k": p["m"] in claves_m}
                for p in grupo
            ],
        })
    return salida


def construir_storyboard(
    narracion: str,
    visuales: list[dict],
    palabras: list[tuple[float, float, str]],
    dur: float,
    escenario_macro: str,
    tiempos_fn,
    tema: str = "",
) -> dict:
    """Genera el storyboard cinematográfico completo 2.5D sincronizado con la locución."""
    toks = narracion.split()
    tt = tiempos_fn(toks, palabras) if toks else []
    segmentos = segmentar_narracion(toks, tt, palabras, dur)

    recientes: list[str] = []
    usos: dict[str, int] = {}
    previo_enc = None
    previo_cam = None
    ultimo_apoyo_idx = -3
    ultimo_apoyo_tipo = None
    escenas = []

    for idx, seg in enumerate(segmentos):
        progreso = (seg["ini"] + seg["fin"]) * 0.5 / max(1.0, dur)
        seg_norm = normalizar(seg["texto"])
        # Buscar hint de Gemini por palabra completa dentro del segmento
        hint = next(
            (v for v in (visuales or [])
             if (cl := normalizar(str(v.get("clave", ""))).strip())
             and re.search(rf"\b{re.escape(cl)}\b", seg_norm)),
            {},
        )
        emocion = detectar_emocion(seg["texto"], progreso, hint.get("color", ""))
        escenario = elegir_escenario(seg["texto"], escenario_macro, progreso, recientes, usos, tema=tema or narracion[:120])
        recientes.append(escenario)
        usos[escenario] = usos.get(escenario, 0) + 1

        objetos = detectar_objetos(seg["texto"], escenario)
        tarjeta = _extraer_tarjeta(seg["texto"])
        plano_apoyo, apoyo_datos = _elegir_plano_apoyo(
            seg["texto"], escenario, tarjeta, idx, ultimo_apoyo_idx, ultimo_apoyo_tipo
        )
        if plano_apoyo:
            ultimo_apoyo_idx = idx
            ultimo_apoyo_tipo = plano_apoyo

        encuadre = "cenital" if plano_apoyo == "cenital_nota" else _elegir_encuadre(escenario, emocion, objetos, previo_enc, idx)
        camara = _elegir_camara(encuadre, emocion, idx, previo_cam)
        previo_enc, previo_cam = encuadre, camara

        es_giro = idx > 0 and abs(progreso - 0.55) < 0.14
        transicion = "luz_revelacion" if emocion in ("superacion", "satisfaccion") else TRANSICIONES[idx % len(TRANSICIONES)]
        paleta = paleta_para(emocion, seg["texto"] + " " + escenario)

        pose_default, accion_default = ACCIONES_POR_ESCENARIO[escenario]
        visible = not (encuadre == "detalle" and escenario in ("reloj_tiempo", "balanza_decision") and idx % 2 == 1)
        if encuadre == "primer_plano":
            visible = True
        secundario = "multitud" if escenario == "multitud_ciudad" else ("mentor" if escenario == "arquitectura_estoica" and idx % 2 == 1 else None)

        personaje = validar_personaje({
            "visible": visible,
            "pose": pose_default,
            "expresion": EMOCION_A_EXPRESION.get(emocion, "sereno"),
            "mirada": "derecha" if camara == "pan_der" else ("izquierda" if camara == "pan_izq" else "frente"),
            "escala_plano": encuadre,
            "secundario": secundario,
        })
        personaje["accion"] = accion_default

        pal_seg = [w for w in (_limpiar_token(t) for t in seg["texto"].split()) if _es_palabra_clave(w)]
        clave = str(hint.get("clave") or (pal_seg[0] if pal_seg else f"escena {idx + 1}")).upper()

        escenas.append({
            "id": idx + 1,
            "ini": seg["ini"],
            "fin": seg["fin"],
            "dur": round(seg["fin"] - seg["ini"], 3),
            "texto": seg["texto"],
            "clave": clave,
            "emocion": emocion,
            "escenario": escenario,
            "paleta": paleta,
            "iluminacion": ESCENARIOS_25D[escenario]["iluminacion"],
            "particulas": ESCENARIOS_25D[escenario]["particulas"],
            "objetos": objetos,
            "encuadre": encuadre,
            "camara": camara,
            "plano_apoyo": plano_apoyo,
            "apoyo_datos": apoyo_datos,
            "transicion": transicion,
            "transicion_dur": 0.42 if idx > 0 else 0.0,
            "personaje": personaje,
            "tarjeta": tarjeta,
            "sfx": _elegir_sfx(emocion, escenario, objetos, idx, es_giro),
            "frases": construir_subtitulos(toks, tt, palabras, seg["ini"], seg["fin"], idx + 1 == len(segmentos)),
        })

    return {
        "estilo": "alessandro_25d",
        "version": 2,
        "dur": round(dur, 3),
        "escenas": escenas,
    }
