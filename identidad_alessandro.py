"""Identidad visual oficial de ALESSANDRO: paletas emocionales, hoja de consistencia del protagonista y poses."""
from __future__ import annotations

MARCA = {
    "nombre": "ALESSANDRO",
    "carbon": "#0E1015",
    "carbon_suave": "#181C24",
    "marfil": "#F5F1E8",
    "marfil_calido": "#EAE2D0",
    "amarillo": "#F5C400",
    "amarillo_brillo": "#FFC94D",
    "beige": "#C9B79C",
    "madera": "#7C5638",
    "madera_oscura": "#462E1D",
    "azul_noche": "#122138",
    "azul_acento": "#4A90D9",
    "rojo_tension": "#D9483B",
    "naranja_tension": "#E87A3E",
    "dorado_exito": "#F5C400",
    "esmeralda": "#2D9B78",
}

PALETAS = {
    "introspeccion": {
        "fondo_top": "#09111E",
        "fondo_bot": "#172A45",
        "pared": "#16243A",
        "suelo": "#241D18",
        "acento": "#F5C400",
        "luz": "#FFD972",
        "secundario": "#4A90D9",
        "texto": "#F5F1E8",
    },
    "tension": {
        "fondo_top": "#120B0E",
        "fondo_bot": "#28141A",
        "pared": "#241318",
        "suelo": "#1D1516",
        "acento": "#E87A3E",
        "luz": "#FF914D",
        "secundario": "#D9483B",
        "texto": "#F5F1E8",
    },
    "calidez": {
        "fondo_top": "#1E1510",
        "fondo_bot": "#38261B",
        "pared": "#2D1E15",
        "suelo": "#5A3D28",
        "acento": "#F5C400",
        "luz": "#FFE082",
        "secundario": "#C9B79C",
        "texto": "#FBF8F1",
    },
    "estoicismo": {
        "fondo_top": "#12161D",
        "fondo_bot": "#272E3A",
        "pared": "#232833",
        "suelo": "#343942",
        "acento": "#F5C400",
        "luz": "#FFE28A",
        "secundario": "#8B95A5",
        "texto": "#F5F1E8",
    },
    "procrastinacion": {
        "fondo_top": "#0B101B",
        "fondo_bot": "#192238",
        "pared": "#151D2F",
        "suelo": "#2A201A",
        "acento": "#F5C400",
        "luz": "#5CA8E6",
        "secundario": "#D9483B",
        "texto": "#F5F1E8",
    },
    "dinero": {
        "fondo_top": "#0C1714",
        "fondo_bot": "#172D26",
        "pared": "#152620",
        "suelo": "#3D2A1D",
        "acento": "#F5C400",
        "luz": "#FFD859",
        "secundario": "#2D9B78",
        "texto": "#F5F1E8",
    },
    "revelacion": {
        "fondo_top": "#17130E",
        "fondo_bot": "#362B16",
        "pared": "#241D13",
        "suelo": "#40311F",
        "acento": "#FFC94D",
        "luz": "#FFE799",
        "secundario": "#F5C400",
        "texto": "#FBF8F1",
    },
}

# Hoja de consistencia estricta del protagonista recurrente (bloqueada entre escenas y videos)
PERSONAJE_ALESSANDRO = {
    "id": "alessandro",
    "nombre": "Alessandro",
    "proporciones": {
        "cabeza_radio": 44,
        "cuello_ancho": 22,
        "cuello_alto": 18,
        "hombro_ancho": 116,
        "torso_alto": 146,
        "cintura_ancho": 86,
        "brazo_largo": 74,
        "antebrazo_largo": 68,
        "pierna_largo": 138,
    },
    "rasgos": {
        "piel_luz": "#EDC6A4",
        "piel_base": "#DFB089",
        "piel_sombra": "#BA8660",
        "mejilla": "rgba(218, 114, 96, 0.34)",
        "cabello_base": "#1B1E26",
        "cabello_luz": "#323846",
        "iris": "#543827",
        "ceja": "#1A1D24",
    },
    "vestuario": {
        "abrigo": "#20242E",
        "abrigo_sombra": "#14171F",
        "solapa": "#2C3240",
        "cuello_camisa": "#F2EDE2",
        "pantalon": "#171A21",
        "pin_dorado": "#F5C400",
    },
}

SECUNDARIOS = {
    "multitud": {
        "id": "multitud",
        "piel_base": "#737A87",
        "abrigo": "#2A303C",
        "cabello_base": "#1E222B",
        "sin_rostro_detallado": True,
    },
    "mentor": {
        "id": "mentor",
        "piel_luz": "#E5C1A1",
        "piel_base": "#D2A783",
        "piel_sombra": "#AC7D59",
        "cabello_base": "#D5D2C8",
        "cabello_luz": "#F5F1E8",
        "abrigo": "#3A3129",
        "cuello_camisa": "#E8E0D0",
        "iris": "#4A5568",
        "ceja": "#A6A298",
        "pin_dorado": "#C9B79C",
    },
}

EXPRESIONES = {
    "sereno": {"ceja_y": 0.0, "ceja_ang": 0.05, "apertura_ojo": 0.92, "boca": "serena", "lagrimas": False},
    "ansioso": {"ceja_y": -3.5, "ceja_ang": -0.28, "apertura_ojo": 1.05, "boca": "tensa", "lagrimas": False},
    "frustrado": {"ceja_y": 2.5, "ceja_ang": 0.32, "apertura_ojo": 0.78, "boca": "fruncida", "lagrimas": False},
    "ambicioso": {"ceja_y": -1.5, "ceja_ang": 0.16, "apertura_ojo": 0.95, "boca": "decidida", "lagrimas": False},
    "miedo": {"ceja_y": -5.0, "ceja_ang": -0.30, "apertura_ojo": 1.15, "boca": "abierta_asombro", "lagrimas": False},
    "concentrado": {"ceja_y": 1.8, "ceja_ang": 0.22, "apertura_ojo": 0.85, "boca": "neutra", "lagrimas": False},
    "triste": {"ceja_y": -2.5, "ceja_ang": -0.32, "apertura_ojo": 0.74, "boca": "triste", "lagrimas": True},
    "pensativo": {"ceja_y": -1.0, "ceja_ang": -0.10, "apertura_ojo": 0.82, "boca": "neutra", "lagrimas": False},
    "sorprendido": {"ceja_y": -5.0, "ceja_ang": -0.10, "apertura_ojo": 1.14, "boca": "abierta_asombro", "lagrimas": False},
    "superacion": {"ceja_y": -1.5, "ceja_ang": 0.08, "apertura_ojo": 0.96, "boca": "sonrisa_suave", "lagrimas": False},
}

POSES = {
    "de_pie",
    "despertando",
    "apagando_alarma",
    "frente_pantalla",
    "escribiendo",
    "pensando",
    "frente_espejo",
    "caminando",
    "bifurcacion",
    "cargando_peso",
    "subiendo_escalera",
    "meditando",
    "mirando_reloj",
    "observando_horizonte",
    "celebrando",
}

EMOCION_A_PALETA = {
    "ansiedad": "procrastinacion",
    "frustracion": "tension",
    "ambicion": "dinero",
    "miedo": "tension",
    "tranquilidad": "calidez",
    "concentracion": "introspeccion",
    "disciplina": "estoicismo",
    "soledad": "introspeccion",
    "satisfaccion": "revelacion",
    "superacion": "revelacion",
    "asombro": "introspeccion",
}

EMOCION_A_EXPRESION = {
    "ansiedad": "ansioso",
    "frustracion": "frustrado",
    "ambicion": "ambicioso",
    "miedo": "miedo",
    "tranquilidad": "sereno",
    "concentracion": "concentrado",
    "disciplina": "concentrado",
    "soledad": "triste",
    "satisfaccion": "superacion",
    "superacion": "superacion",
    "asombro": "sorprendido",
}


def paleta_para(emocion: str, tema_o_pilar: str = "") -> dict:
    """Devuelve la paleta cromática coherente para la emoción y temática de la escena."""
    t = tema_o_pilar.lower()
    if any(k in t for k in ("dinero", "riqueza", "ahorro", "banco", "precio", "boveda", "finanza")):
        clave = "dinero" if emocion not in ("miedo", "frustracion") else "tension"
    elif any(k in t for k in ("estoic", "marco aurelio", "seneca", "columna", "tormenta", "acantilado")):
        clave = "estoicismo" if emocion not in ("satisfaccion", "superacion") else "revelacion"
    elif any(k in t for k in ("procrastin", "pantalla", "movil", "alarma", "despertar")):
        clave = "procrastinacion"
    else:
        clave = EMOCION_A_PALETA.get(emocion, "introspeccion")
    return {"nombre": clave, **PALETAS[clave]}


def validar_personaje(spec: dict) -> dict:
    """Garantiza proporciones, vestuario y rasgos consistentes para Alessandro."""
    pose = spec.get("pose", "de_pie")
    if pose not in POSES:
        pose = "de_pie"
    exp = spec.get("expresion", "sereno")
    if exp not in EXPRESIONES:
        exp = "sereno"
    return {
        "id": PERSONAJE_ALESSANDRO["id"],
        "visible": bool(spec.get("visible", True)),
        "pose": pose,
        "expresion": exp,
        "mirada": spec.get("mirada", "frente"),
        "escala_plano": spec.get("escala_plano", "plano_medio"),
        "vestuario": dict(PERSONAJE_ALESSANDRO["vestuario"]),
        "proporciones": dict(PERSONAJE_ALESSANDRO["proporciones"]),
        "rasgos": dict(PERSONAJE_ALESSANDRO["rasgos"]),
        "secundario": spec.get("secundario") if spec.get("secundario") in SECUNDARIOS else None,
    }
