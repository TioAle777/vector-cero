"""Identidad del canal en YouTube: foto de perfil, banner y marca de agua (HTML + Playwright -> PNG).

python marca.py   -> marca/perfil_800.png, marca/banner_2560x1440.png, marca/marca_agua_150.png
Medidas de YouTube: perfil >= 98 px (se recorta en círculo); banner 2560x1440 con zona segura central 1235x338
(lo único visible en móvil); marca de agua 150x150 transparente.
"""
import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

import observador

RAIZ = Path(__file__).parent
DIR = RAIZ / "marca"
FUENTES = '<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;700&family=Inter:wght@600&display=block" rel="stylesheet">'

def _simbolo(origen=(48, 158), punta=(164, 34), largo_punta=48, ancho_punta=56, grosor=16, contorno=7):
    """Un cero marfil atravesado por un vector amarillo. La punta se calcula sobre el eje exacto del trazo,
    y el contorno negro rodea trazo + punta como una sola pieza (nada asoma por los lados)."""
    import math
    (x0, y0), (xt, yt) = origen, punta
    largo = math.hypot(xt - x0, yt - y0)
    ux, uy = (xt - x0) / largo, (yt - y0) / largo          # dirección del vector
    nx, ny = -uy, ux                                       # perpendicular
    bx, by = xt - ux * largo_punta, yt - uy * largo_punta  # centro de la base de la punta
    h = ancho_punta / 2
    tri = f"{xt:.2f},{yt:.2f} {bx + nx * h:.2f},{by + ny * h:.2f} {bx - nx * h:.2f},{by - ny * h:.2f}"
    fin = f'x2="{bx + ux * 2:.2f}" y2="{by + uy * 2:.2f}"'  # el trazo muere dentro de la base: sin escalón
    return f"""<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
 <defs><linearGradient id="m" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FBF9F3"/><stop offset="1" stop-color="#CFC9BC"/></linearGradient></defs>
 <ellipse cx="100" cy="100" rx="52" ry="68" fill="none" stroke="url(#m)" stroke-width="22"/>
 <g stroke="#090909" stroke-width="{contorno * 2}" stroke-linejoin="round" stroke-linecap="round">
  <line x1="{x0}" y1="{y0}" {fin} stroke-width="{grosor + contorno * 2}"/><polygon points="{tri}" fill="#090909"/></g>
 <line x1="{x0}" y1="{y0}" {fin} stroke="#F5C400" stroke-width="{grosor}" stroke-linecap="round"/>
 <polygon points="{tri}" fill="#F5C400" stroke="#F5C400" stroke-width="2" stroke-linejoin="round"/>
</svg>"""


SIMBOLO = _simbolo()


def _pose(nombre):
    return "data:image/png;base64," + base64.b64encode(observador.asegurar()[nombre].read_bytes()).decode()


def _contornos(w, h, n=26):
    """Curvas de nivel suaves de fondo (mapa topográfico)."""
    import math
    out = []
    for i in range(n):
        r = 60 + i * 46
        pts = " ".join(f"{w * .62 + r * 1.6 * math.cos(t / 40 * 6.283) * (1 + .12 * math.sin(3 * t / 40 * 6.283 + i * .3)):.0f},"
                       f"{h * .5 + r * math.sin(t / 40 * 6.283) * (1 + .1 * math.cos(2 * t / 40 * 6.283 + i * .2)):.0f}" for t in range(41))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{"#3a3833" if i % 5 else "#55524a"}" stroke-width="{1.4 if i % 5 else 2.4}"/>')
    return "".join(out)


def perfil():
    return f"""<html><head>{FUENTES}</head><body style="margin:0;width:800px;height:800px;background:
      radial-gradient(circle at 50% 42%,#242424 0,#090909 70%)">
      <div style="position:absolute;left:150px;top:150px;width:500px;height:500px">{SIMBOLO}</div></body></html>"""


def banner():
    w, h = 2560, 1440
    return f"""<html><head>{FUENTES}<style>
      body{{margin:0;width:{w}px;height:{h}px;overflow:hidden;background:#090909;font-family:Oswald}}
      .seg{{position:absolute;left:{(w - 1235) / 2}px;top:{(h - 338) / 2}px;width:1235px;height:338px}}
    </style></head><body>
      <svg width="{w}" height="{h}" style="position:absolute;inset:0">
        <defs><radialGradient id="luz" cx=".7" cy=".55" r=".5"><stop offset="0" stop-color="#F5C400" stop-opacity=".28"/>
          <stop offset="1" stop-color="#F5C400" stop-opacity="0"/></radialGradient>
          <linearGradient id="cielo" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#090909"/><stop offset="1" stop-color="#1d1a15"/></linearGradient></defs>
        <rect width="{w}" height="{h}" fill="url(#cielo)"/>{_contornos(w, h)}
        <rect width="{w}" height="{h}" fill="url(#luz)"/>
        <polygon points="0,{h} 0,1010 380,900 760,980 1180,880 1600,960 2050,870 2560,950 2560,{h}" fill="#141312"/>
        <polyline points="0,1010 380,900 760,980 1180,880 1600,960 2050,870 2560,950" fill="none" stroke="#F5C400" stroke-width="3" opacity=".55"/>
      </svg>
      <div style="position:absolute;inset:0;background:radial-gradient(ellipse 70% 70% at 50% 50%,transparent 40%,rgba(0,0,0,.75) 100%)"></div>
      <div class="seg">
        <div style="position:absolute;left:0;top:34px;width:270px;height:270px">{SIMBOLO}</div>
        <div style="position:absolute;left:300px;top:44px;font-weight:700;font-size:156px;line-height:.9;letter-spacing:.01em;color:#F2F0EA;white-space:nowrap">
          VECTOR <span style="color:#F5C400">CERO</span></div>
        <div style="position:absolute;left:306px;top:206px;font:600 23px Inter;letter-spacing:.08em;color:#F2F0EA;opacity:.85;white-space:nowrap">
          MEGAESTRUCTURAS · INGENIERÍA OCULTA · GEOGRAFÍA · ECONOMÍA</div>
        <div style="position:absolute;left:306px;top:250px;font:600 21px Inter;letter-spacing:.08em;color:#F5C400;white-space:nowrap">
          MINI-DOCUMENTALES CON DATOS VERIFICADOS</div>
      </div>
      <img src="{_pose('point')}" style="position:absolute;left:{(w + 1235) / 2 + 40}px;top:{(h - 338) / 2 - 90}px;height:470px">
    </body></html>"""


def marca_agua():
    return f'<html><body style="margin:0;width:150px;height:150px;background:transparent">{SIMBOLO}</body></html>'


def generar():
    DIR.mkdir(exist_ok=True)
    piezas = {"perfil_800.png": (perfil(), 800, 800, False), "banner_2560x1440.png": (banner(), 2560, 1440, False),
              "marca_agua_150.png": (marca_agua(), 150, 150, True)}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for nombre, (html, w, h, transparente) in piezas.items():
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.set_content(html, wait_until="networkidle")
            pg.evaluate("document.fonts.ready")
            pg.screenshot(path=str(DIR / nombre), omit_background=transparente)
            pg.close()
        b.close()
    for nombre in piezas:  # límites de YouTube: perfil 4 MB, banner 6 MB, marca de agua 1 MB
        assert (DIR / nombre).stat().st_size < 1_000_000 * {"perfil_800.png": 4, "banner_2560x1440.png": 6, "marca_agua_150.png": 1}[nombre]
    return [DIR / n for n in piezas]


if __name__ == "__main__":
    print("\n".join(str(p) for p in generar()))
