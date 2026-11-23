"""Generador de miniaturas cinematográficas para ALESSANDRO (1280x720).

python marca/miniaturas.py               -> genera 5 ejemplos representativos (uno por pilar) en marca/ejemplos_miniaturas/
"""
import base64
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from playwright.sync_api import sync_playwright

import observador
PLANTILLA = RAIZ / "plantillas" / "miniatura_cinematic.html"
OUT = RAIZ / "marca" / "ejemplos_miniaturas"


def generar_miniatura(datos, ruta_salida):
    """Genera un archivo JPEG de miniatura de 1280x720 de alto impacto visual.

    datos: dict con:
      - pilar: 'dinero' | 'psicologia' | 'historia' | 'poder' | 'filosofia'
      - badge: texto corto en el pill superior (ej. 'PILAR 1 · RIQUEZA')
      - titular: titular monumental (ej. 'CÓMO SE CONSTRUYE LA RIQUEZA')
      - resaltar: palabra(s) que se colorean en amarillo cálido
      - bajada: frase secundaria de intriga
      - pose: nombre de pose del Observador ('think', 'stand', 'point', 'worried', etc.) o None
    """
    OUT.mkdir(parents=True, exist_ok=True)
    poses = observador.asegurar()

    sujeto_src = None
    if datos.get("pose") and datos["pose"] in poses:
        img_bytes = poses[datos["pose"]].read_bytes()
        sujeto_src = "data:image/png;base64," + base64.b64encode(img_bytes).decode()

    payload = {
        "pilar": datos.get("pilar", "filosofia"),
        "badge": datos.get("badge", "ALESSANDRO DOCUMENTAL"),
        "titular": datos.get("titular", "EL PODER DE LAS IDEAS"),
        "resaltar": datos.get("resaltar", "IDEAS"),
        "bajada": datos.get("bajada", "LO QUE NUNCA TE CONTARON"),
        "sujetoSrc": sujeto_src
    }

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 720})
        pg.goto(PLANTILLA.as_uri())
        pg.evaluate("d => configurar(d)", payload)
        pg.evaluate("document.fonts.ready")
        pg.screenshot(path=str(ruta_salida), type="jpeg", quality=92)
        b.close()

    return Path(ruta_salida)


def ejemplos():
    """Genera 5 miniaturas demostrativas que cubren los cinco pilares editoriales."""
    ejemplos_lista = [
        {
            "pilar": "dinero",
            "badge": "PILAR 1 · DINERO Y RIQUEZA",
            "titular": "CONSTRUIR RIQUEZA DESDE CERO",
            "resaltar": "RIQUEZA",
            "bajada": "LAS TRES LEYES DEL CAPITAL QUE NUNCA TE ENSEÑARON",
            "pose": "work",
            "archivo": "pilar1_dinero_riqueza.jpg"
        },
        {
            "pilar": "psicologia",
            "badge": "PILAR 2 · PSICOLOGÍA HUMANA",
            "titular": "LA MENTE DISCIPLINADA",
            "resaltar": "DISCIPLINADA",
            "bajada": "EL EXPERIMENTO QUE REVELÓ CÓMO DOMINAR TUS HÁBITOS",
            "pose": "think",
            "archivo": "pilar2_psicologia_habitos.jpg"
        },
        {
            "pilar": "historia",
            "badge": "PILAR 3 · HISTORIA & ESTRATEGIA",
            "titular": "CÓMO CAYÓ EL IMPERIO MÁS FUERTE",
            "resaltar": "CAYÓ",
            "bajada": "EL ERROR INVISIBLE QUE DESTRUYÓ SIGLOS DE PODER",
            "pose": "worried",
            "archivo": "pilar3_historia_imperios.jpg"
        },
        {
            "pilar": "poder",
            "badge": "PILAR 4 · SOCIEDAD & PODER",
            "titular": "QUIÉN CONTROLA EL MUNDO REAL",
            "resaltar": "CONTROLA",
            "bajada": "LAS 5 DECISIONES TRAS BAMBALINAS QUE MUEVEN TODO",
            "pose": "point",
            "archivo": "pilar4_sociedad_poder.jpg"
        },
        {
            "pilar": "filosofia",
            "badge": "PILAR 5 · FILOSOFÍA PRÁCTICA",
            "titular": "LAS ENSEÑANZAS DE MARCO AURELIO",
            "resaltar": "MARCO AURELIO",
            "bajada": "CÓMO CONSTRUIR PAZ MENTAL EN MITAD DEL CAOS",
            "pose": "stand",
            "archivo": "pilar5_filosofia_estoicismo.jpg"
        }
    ]

    generadas = []
    for ej in ejemplos_lista:
        salida = OUT / ej["archivo"]
        generar_miniatura(ej, salida)
        generadas.append(salida)
        print(f"  Miniatura generada: {salida.name} ({salida.stat().st_size // 1024} KB)")

    return generadas


if __name__ == "__main__":
    print("Generando miniaturas de ejemplo para los 5 pilares de ALESSANDRO...")
    ejemplos()
