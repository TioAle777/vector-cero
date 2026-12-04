"""Prueba visual local aislada (sin publicar ni alterar historial/calendario).

Tema: «Estás desperdiciando tu potencial y ni siquiera te estás dando cuenta».
Genera versión horizontal (1920x1080) y vertical (1080x1920) a 60 FPS en salida/pruebas_upgrade_visual/.
"""
import argparse
import json
from pathlib import Path

import calidad_visual
import motor_cinematic as motor
import revisar_calidad
import voz

RAIZ = Path(__file__).parent
OUT = RAIZ / "salida" / "pruebas_upgrade_visual"

TEMA = "Estás desperdiciando tu potencial y ni siquiera te estás dando cuenta"

NARRACION = (
    "Estás desperdiciando tu potencial sin darte cuenta. "
    "Lo haces cada mañana y ni siquiera te estás dando cuenta. "
    "A las 06:00 prometes que hoy será diferente, pero apagas la alarma, "
    "tomas el teléfono y regalas tu primera hora a una pantalla fría mientras el reloj avanza. "
    "Tu cerebro prefiere la recompensa inmediata antes que el esfuerzo silencioso que transforma tu futuro. "
    "En el espejo no ves falta de talento, ves días repetidos sin una decisión firme. "
    "Ante la bifurcación entre la comodidad y la disciplina, cada pequeño hábito inclina la balanza. "
    "Abre tu diario, elige el camino difícil bajo la tormenta y da el primer paso hacia la cima."
)

VISUALES_HINT = [
    {"clave": "potencial", "color": "amarillo"},
    {"clave": "06:00", "color": "rojo"},
    {"clave": "pantalla", "color": "azul"},
    {"clave": "cerebro", "color": "amarillo"},
    {"clave": "espejo", "color": "azul"},
    {"clave": "balanza", "color": "amarillo"},
    {"clave": "diario", "color": "verde"},
    {"clave": "cima", "color": "amarillo"},
]


def generar_voz():
    OUT.mkdir(parents=True, exist_ok=True)
    mp3 = OUT / "voz_prueba.mp3"
    m4a = OUT / "voz_prueba.m4a"
    pal_json = OUT / "voz_palabras.json"
    texto_limpio = voz.limpiar(NARRACION)
    palabras = voz.narrar(texto_limpio, mp3, voz_nombre=voz.VOZ_LARGO)
    dur = voz.masterizar(mp3, palabras[-1][1], m4a)
    pal_json.write_text(json.dumps({"texto": texto_limpio, "dur": dur, "palabras": palabras}, ensure_ascii=False), encoding="utf-8")
    print(f"Voz masterizada: {dur:.2f}s | {voz.lufs(m4a):.1f} LUFS")
    return texto_limpio, dur, palabras, m4a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-voz", action="store_true")
    ap.add_argument("--solo-render", action="store_true")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    pal_json = OUT / "voz_palabras.json"
    m4a = OUT / "voz_prueba.m4a"

    if args.solo_voz:
        generar_voz()
        return

    if args.solo_render and pal_json.exists() and m4a.exists():
        data = json.loads(pal_json.read_text(encoding="utf-8"))
        texto_limpio, dur, palabras = data["texto"], float(data["dur"]), [tuple(x) for x in data["palabras"]]
    else:
        texto_limpio, dur, palabras, m4a = generar_voz()

    plan = motor.planificar(texto_limpio, VISUALES_HINT, palabras, dur, "tunel")
    (OUT / "plan_upgrade_visual.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")

    escenas_25d = [s for a in plan for s in a.get("escenas_25d", [])]
    print(f"Escenas 2.5D generadas: {len(escenas_25d)} | Escenarios: {[s['escenario'] for s in escenas_25d]}")

    # Miniatura 1280x720
    mini = motor.miniatura({"texto": "TU POTENCIAL OCULTO", "resaltar": "POTENCIAL"}, OUT / "alessandro_potencial_miniatura.jpg")
    print(f"Miniatura: {mini}")

    # Render Horizontal 1920x1080 @ 60fps
    h_mp4 = OUT / "alessandro_potencial_horizontal_16x9.mp4"
    motor.renderizar(plan, "largo", h_mp4, audio=m4a)
    h_meta = {
        "modo": "largo",
        "tema": TEMA,
        "titulo": "Estás desperdiciando tu potencial sin darte cuenta",
        "descripcion": "ALESSANDRO · Prueba visual local 2.5D sin publicación.",
        "narracion": texto_limpio,
        "escenario": "tunel",
        "duracion": dur,
    }
    h_mp4.with_suffix(".json").write_text(json.dumps(h_meta, ensure_ascii=False, indent=1), encoding="utf-8")
    h_mp4.with_name(h_mp4.stem + "_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    h_mp4.with_name(h_mp4.stem + "_miniatura.jpg").write_bytes(mini.read_bytes())

    qa_h = revisar_calidad.auditar(h_mp4, h_meta)
    revisar_calidad.imprimir_informe(qa_h)
    vis_h = calidad_visual.auditar_visual(plan, video_path=h_mp4, dur=dur)
    print("QA Visual Horizontal:", json.dumps(vis_h, ensure_ascii=False, indent=2))

    # Render Vertical 1080x1920 @ 60fps
    v_mp4 = OUT / "alessandro_potencial_vertical_9x16.mp4"
    motor.renderizar(plan, "short", v_mp4, audio=m4a)
    v_meta = {
        "modo": "short",
        "tema": TEMA,
        "titulo": "Estás desperdiciando tu potencial",
        "descripcion": "ALESSANDRO · Prueba visual vertical local 2.5D sin publicación.",
        "narracion": texto_limpio,
        "escenario": "tunel",
        "duracion": dur,
    }
    v_mp4.with_suffix(".json").write_text(json.dumps(v_meta, ensure_ascii=False, indent=1), encoding="utf-8")
    v_mp4.with_name(v_mp4.stem + "_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")

    qa_v = revisar_calidad.auditar(v_mp4, v_meta)
    revisar_calidad.imprimir_informe(qa_v)
    vis_v = calidad_visual.auditar_visual(plan, video_path=v_mp4, dur=dur)
    print("QA Visual Vertical:", json.dumps(vis_v, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
