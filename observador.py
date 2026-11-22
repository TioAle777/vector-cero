"""El Observador Marfil: humanoide sin rostro generado por código (SVG) y exportado a PNG transparente.

Un esqueleto 2D con ángulos absolutos por pose; cada pieza (torso, cabeza, brazos, piernas) lleva su propio
filtro de volumen mate: sombra interior abajo-izquierda + luz de borde cálida a la derecha. Sombra de contacto en el suelo.

python observador.py            -> observador/poses/<pose>.svg + .png y observador/preview.png
"""
import math
from pathlib import Path

RAIZ = Path(__file__).parent
DIR = RAIZ / "observador" / "poses"
W, H = 760, 1000          # lienzo común: todas las poses comparten escala y suelo (y=SUELO)
CADERA_X, SUELO = 340, 930
L = {"torso": 205, "brazo": 118, "antebrazo": 108, "muslo": 168, "pierna": 160, "cuello": 16, "cabeza": 56}
G = {"brazo": 46, "antebrazo": 38, "muslo": 66, "pierna": 52, "mano": 18}

# Ángulos en grados: 0 = hacia abajo, 90 = derecha de la pantalla, -90 = izquierda, 180 = arriba.
# "lejos" = brazo/pierna izquierdos (detrás, más oscuros); "cerca" = derechos (delante).
POSES = {
    "stand":     dict(torso=0,  cabeza=(0, 0), lejos=(-9, -4), cerca=(9, 4), pl=(-4, -2), pc=(4, 2)),
    "walk":      dict(torso=5,  cabeza=(4, 0), lejos=(26, 58), cerca=(-22, -10), pl=(-17, -30), pc=(19, 5)),
    "work":      dict(torso=10, cabeza=(10, 6), lejos=(38, 100), cerca=(30, 92), pl=(-3, -2), pc=(5, 3), prop="consola"),
    "think":     dict(torso=-3, cabeza=(-8, 6), lejos=(14, 92), cerca=(-75, 140), pl=(-5, -2), pc=(6, 3)),
    "point":     dict(torso=-4, cabeza=(8, -4), lejos=(-8, -3), cerca=(102, 98), pl=(-8, -4), pc=(7, 3)),
    "carry":     dict(torso=-5, cabeza=(0, -4), lejos=(26, 102), cerca=(18, 96), pl=(-7, -3), pc=(8, 4), prop="caja"),
    "celebrate": dict(torso=-2, cabeza=(0, -6), lejos=(-152, -168), cerca=(150, 166), pl=(-10, -6), pc=(10, 6)),
    "worried":   dict(torso=7,  cabeza=(8, 10), lejos=(-130, 72), cerca=(125, -80), pl=(-6, 4), pc=(6, 12), encoge=0.55),
}


def _d(a):
    r = math.radians(a)
    return math.sin(r), math.cos(r)


def _mas(p, a, largo):
    dx, dy = _d(a)
    return p[0] + dx * largo, p[1] + dy * largo


def _cap(p, q, ancho, relleno):  # cápsula = línea gruesa de extremos redondos
    return (f'<line x1="{p[0]:.1f}" y1="{p[1]:.1f}" x2="{q[0]:.1f}" y2="{q[1]:.1f}" stroke="{relleno}" '
            f'stroke-width="{ancho}" stroke-linecap="round"/>')


def esqueleto(pose):
    t = math.radians(pose["torso"])
    arriba, lado = (math.sin(t), -math.cos(t)), (math.cos(t), math.sin(t))
    cad = (0.0, 0.0)
    cuello = (arriba[0] * L["torso"], arriba[1] * L["torso"])
    enc = pose.get("encoge", 0)  # hombros encogidos: suben hacia la cabeza
    hombro = lambda s: (cuello[0] + lado[0] * 56 * s - arriba[0] * (14 - 22 * enc), cuello[1] + lado[1] * 56 * s - arriba[1] * (14 - 22 * enc))
    inc, desp = pose["cabeza"]
    centro = (cuello[0] + arriba[0] * (L["cuello"] + L["cabeza"]) + desp * 0.6, cuello[1] + arriba[1] * (L["cuello"] + L["cabeza"]) + abs(inc) * 0.3)
    j = {"cad": cad, "cuello": cuello, "cabeza": centro, "lado": lado, "arriba": arriba}
    for nombre, s, (a1, a2) in (("lejos", -1, pose["lejos"]), ("cerca", 1, pose["cerca"])):
        h = hombro(s)
        codo = _mas(h, a1, L["brazo"])
        j[nombre] = (h, codo, _mas(codo, a2, L["antebrazo"]))
    for nombre, s, (a1, a2) in (("pl", -1, pose["pl"]), ("pc", 1, pose["pc"])):
        c = (cad[0] + lado[0] * 30 * s, cad[1] + lado[1] * 30 * s)
        rod = _mas(c, a1, L["muslo"])
        j[nombre] = (c, rod, _mas(rod, a2, L["pierna"]))
    return j


DEFS = """<defs>
 <linearGradient id="piel" gradientUnits="userSpaceOnUse" x1="120" y1="80" x2="640" y2="980">
  <stop offset="0" stop-color="#FBF9F3"/><stop offset=".55" stop-color="#ECE8DE"/><stop offset="1" stop-color="#CFC9BC"/></linearGradient>
 <linearGradient id="fondo" gradientUnits="userSpaceOnUse" x1="120" y1="80" x2="640" y2="980">
  <stop offset="0" stop-color="#DAD5CA"/><stop offset="1" stop-color="#A9A398"/></linearGradient>
 <radialGradient id="esfera" cx=".42" cy=".36" r=".72"><stop offset="0" stop-color="#FFFEFA"/>
  <stop offset=".6" stop-color="#ECE8DE"/><stop offset="1" stop-color="#C9C3B5"/></radialGradient>
 <filter id="vol" x="-25%" y="-25%" width="150%" height="150%" color-interpolation-filters="sRGB">
  <feOffset in="SourceAlpha" dx="-4" dy="2" result="a"/>
  <feComposite in="SourceAlpha" in2="a" operator="out" result="borde"/>
  <feGaussianBlur in="borde" stdDeviation="1.2" result="bordeB"/>
  <feFlood flood-color="#FFC94D" flood-opacity=".7"/><feComposite in2="bordeB" operator="in" result="rim"/>
  <feOffset in="SourceAlpha" dx="11" dy="-15" result="b"/>
  <feComposite in="SourceAlpha" in2="b" operator="out" result="oc"/>
  <feGaussianBlur in="oc" stdDeviation="9" result="ocB"/>
  <feFlood flood-color="#3E3A33" flood-opacity=".55"/><feComposite in2="ocB" operator="in" result="sombra0"/>
  <feComposite in="sombra0" in2="SourceAlpha" operator="in" result="sombra"/>
  <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="sombra"/><feMergeNode in="rim"/></feMerge>
 </filter>
 <filter id="difuso" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="10"/></filter>
 <filter id="difuso2" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="3"/></filter>
 <radialGradient id="brillo" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#F5C400" stop-opacity=".55"/>
  <stop offset="1" stop-color="#F5C400" stop-opacity="0"/></radialGradient>
</defs>"""


def _brazo(h, codo, mano, relleno, dedo=False):
    s = _cap(h, codo, G["brazo"], relleno) + _cap(codo, mano, G["antebrazo"], relleno)
    s += f'<circle cx="{mano[0]:.1f}" cy="{mano[1]:.1f}" r="{G["mano"] + 2}" fill="{relleno}"/>'
    if dedo:  # índice extendido en la dirección del antebrazo
        dx, dy = mano[0] - codo[0], mano[1] - codo[1]
        n = math.hypot(dx, dy)
        s += _cap(mano, (mano[0] + dx / n * 30, mano[1] + dy / n * 30), 11, relleno)
    return f'<g filter="url(#vol)">{s}</g>'


def _pierna(c, rod, tob, relleno, sentido):
    pie = (tob[0] + 30 * sentido, tob[1] + 6)
    return f'<g filter="url(#vol)">{_cap(c, rod, G["muslo"], relleno)}{_cap(rod, tob, G["pierna"], relleno)}{_cap(tob, pie, 30, relleno)}</g>'


def _prop_detras(prop, j):
    if prop == "consola":  # pantalla encendida frente a la figura: su luz amarilla baña el cuerpo
        x, y = j["cerca"][2]
        return (f'<ellipse cx="{x + 30}" cy="{y - 50}" rx="190" ry="160" fill="url(#brillo)"/>'
                f'<polygon points="{x + 4},{y - 128} {x + 118},{y - 138} {x + 124},{y + 2} {x + 12},{y + 6}" fill="#2A2A2A"/>'
                f'<polygon points="{x + 12},{y - 120} {x + 110},{y - 129} {x + 115},{y - 6} {x + 19},{y - 2}" fill="#F5C400" opacity=".9"/>'
                f'<polygon points="{x + 12},{y - 120} {x + 110},{y - 129} {x + 111},{y - 100} {x + 14},{y - 92}" fill="#FFE27A" opacity=".75"/>')
    return ""


def _prop_delante(prop, j):
    if prop == "consola":
        x, y = j["cerca"][2]
        alto = j["suelo"] - y - 34
        return (f'<rect x="{x - 110}" y="{y + 8}" width="270" height="26" rx="4" fill="#2E2E2E"/>'
                f'<rect x="{x - 110}" y="{y + 8}" width="270" height="5" rx="2" fill="#F5C400" opacity=".7"/>'
                f'<rect x="{x - 80}" y="{y + 34}" width="22" height="{alto:.0f}" fill="#242424"/>'
                f'<rect x="{x + 118}" y="{y + 34}" width="22" height="{alto:.0f}" fill="#1C1C1C"/>')
    if prop == "caja":  # entre los dos brazos
        (a, b) = j["lejos"][2], j["cerca"][2]
        cx, cy = (a[0] + b[0]) / 2 + 10, (a[1] + b[1]) / 2 - 10
        return (f'<g filter="url(#vol)"><rect x="{cx - 92}" y="{cy - 70}" width="184" height="140" rx="10" fill="#2B2B2B"/></g>'
                f'<rect x="{cx - 92}" y="{cy - 12}" width="184" height="24" fill="#F5C400"/>'
                f'<rect x="{cx - 92}" y="{cy - 70}" width="184" height="10" rx="5" fill="#3A3A3A"/>')
    return ""


def svg(nombre):
    pose = POSES[nombre]
    j = esqueleto(pose)
    piezas = [j["pl"], j["pc"], j["lejos"], j["cerca"]]
    pies_y = max(p[2][1] for p in piezas[:2]) + 6
    j["suelo"] = pies_y + 22
    ox, oy = CADERA_X, SUELO - pies_y - 22  # todos los pies quedan sobre el mismo suelo
    pts = [p for trio in piezas for p in trio]
    xs = [p[0] for p in pts if p[1] > -10]
    sx0, sx1 = min(xs + [-40]) - 50, max(xs + [40]) + 50
    sentido = 1 if pose["torso"] >= 0 else -1
    cuello, cad, lado, arriba = j["cuello"], j["cad"], j["lado"], j["arriba"]
    p = lambda v, k: (v[0] + lado[0] * k, v[1] + lado[1] * k)
    a_lo = lambda d: (cad[0] + arriba[0] * d, cad[1] + arriba[1] * d)  # punto del eje del torso a d px sobre la cadera
    perfil = ((L["torso"] - 22, 50), (L["torso"] - 70, 56), (78, 38), (20, 50))  # (altura, media anchura): pecho > cintura < cadera
    lados = [p(a_lo(d), s * w) for s in (1, -1) for d, w in (perfil if s == 1 else perfil[::-1])]
    torso = " ".join(f"{x:.1f},{y:.1f}" for x, y in lados)
    cab = j["cabeza"]
    cuerpo = [
        _prop_detras(pose.get("prop"), j),
        _brazo(*j["lejos"], "url(#fondo)"),
        _pierna(*j["pl"], "url(#fondo)", sentido),
        f'<g filter="url(#vol)"><polygon points="{torso}" fill="url(#piel)" stroke="url(#piel)" stroke-width="34" stroke-linejoin="round"/>'
        f'{_cap(cuello, (cuello[0] + arriba[0] * 30, cuello[1] + arriba[1] * 30), 34, "url(#piel)")}</g>',
        _pierna(*j["pc"], "url(#piel)", sentido),
        f'<g filter="url(#vol)"><circle cx="{cab[0]:.1f}" cy="{cab[1]:.1f}" r="{L["cabeza"]}" fill="url(#esfera)"/></g>',
        _prop_delante(pose.get("prop"), j) if pose.get("prop") == "caja" else "",
        _brazo(*j["cerca"], "url(#piel)", dedo=nombre == "point"),
        _prop_delante(pose.get("prop"), j) if pose.get("prop") == "consola" else "",
    ]
    sombra = (f'<ellipse cx="{ox + (sx0 + sx1) / 2 + 20:.0f}" cy="{SUELO - 4}" rx="{(sx1 - sx0) / 2 + 30:.0f}" ry="20" fill="#000" opacity=".5" filter="url(#difuso)"/>'
              + "".join(f'<ellipse cx="{ox + t[0] + 14 * sentido:.0f}" cy="{SUELO - 8}" rx="40" ry="8" fill="#000" opacity=".55" filter="url(#difuso2)"/>'
                        for t in (j["pl"][2], j["pc"][2])))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">{DEFS}{sombra}'
            f'<g transform="translate({ox:.1f},{oy:.1f})">{"".join(cuerpo)}</g></svg>')


def generar(escala=1.5):
    """Escribe SVG + PNG transparente de cada pose y una hoja de vista previa."""
    from playwright.sync_api import sync_playwright
    DIR.mkdir(parents=True, exist_ok=True)
    rutas = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=escala)
        for nombre in POSES:
            s = svg(nombre)
            (DIR / f"{nombre}.svg").write_text(s, encoding="utf-8")
            pg.set_content(f'<html><body style="margin:0;background:transparent">{s}</body></html>')
            rutas[nombre] = DIR / f"{nombre}.png"
            pg.screenshot(path=str(rutas[nombre]), omit_background=True)
        import base64  # about:blank no puede leer file://: incrustar las imágenes
        celdas = "".join(f'<div><img src="data:image/png;base64,{base64.b64encode(r.read_bytes()).decode()}"><p>{n}</p></div>'
                         for n, r in rutas.items())
        pg.set_viewport_size({"width": 1600, "height": 1100})
        pg.set_content('<html><body style="margin:0;background:radial-gradient(circle at 50% 30%,#2a2a2a,#090909);'
                       'display:grid;grid-template-columns:repeat(4,1fr);font:600 22px sans-serif;color:#F2F0EA;text-align:center">'
                       f'<style>img{{width:100%}}p{{margin:-30px 0 10px}}</style>{celdas}</body></html>')
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(RAIZ / "observador" / "preview.png"))
        b.close()
    return rutas


def asegurar():
    """Rutas PNG de todas las poses; las genera si falta alguna."""
    rutas = {n: DIR / f"{n}.png" for n in POSES}
    return rutas if all(r.exists() for r in rutas.values()) else generar()


if __name__ == "__main__":
    print("\n".join(str(r) for r in generar().values()))
