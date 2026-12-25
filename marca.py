"""Identidad del canal en YouTube para ALESSANDRO: foto de perfil, banner y marca de agua (HTML + Playwright -> PNG).

python marca.py   -> marca/perfil_800.png, marca/banner_2560x1440.png, marca/marca_agua_150.png
Medidas oficiales de YouTube:
- Perfil: 800x800 px (se recorta en círculo, visible desde 32 px en móviles).
- Banner: 2560x1440 px con zona segura central de 1235x338 px (lo único visible en móviles).
- Marca de agua: 150x150 px con fondo transparente.
"""
import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

import observador

RAIZ = Path(__file__).parent
DIR = RAIZ / "marca"
FUENTES = '<link href="https://fonts.googleapis.com/css2?family=Oswald:wght@500;600;700&family=Inter:wght@500;600;700;800;900&display=swap" rel="stylesheet">'


def _simbolo():
    """Monograma arquitectónico 'A' para ALESSANDRO:
    Estructura de marfil con bisel volumétrico, travesaño horizontal en oro cinematográfico (#F5C400)
    y corona superior de iluminación. Diseñado para máxima legibilidad tanto a 800 px como a 32 px.
    """
    return """<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="marfilA" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="35%" stop-color="#FBF9F3"/>
      <stop offset="70%" stop-color="#E5DFC6"/>
      <stop offset="100%" stop-color="#BDB5A4"/>
    </linearGradient>
    <linearGradient id="marfilSombra" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#DAD3C1"/>
      <stop offset="100%" stop-color="#7A7467"/>
    </linearGradient>
    <linearGradient id="oroA" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFDF00"/>
      <stop offset="50%" stop-color="#F5C400"/>
      <stop offset="100%" stop-color="#D99B00"/>
    </linearGradient>
    <filter id="somA" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="6" stdDeviation="8" flood-color="#000000" flood-opacity="0.75"/>
    </filter>
  </defs>

  <!-- Resplandor ambiental de fondo -->
  <circle cx="100" cy="100" r="82" fill="#141311" stroke="#262420" stroke-width="2.5"/>
  <circle cx="100" cy="100" r="76" fill="none" stroke="#F5C400" stroke-width="1" stroke-opacity="0.25" stroke-dasharray="4 6"/>

  <g filter="url(#somA)">
    <!-- Pata izquierda (facetada en luz) -->
    <polygon points="100,32 100,54 52,160 30,160" fill="url(#marfilA)"/>
    
    <!-- Pata derecha (facetada en sombra de ángulo) -->
    <polygon points="100,32 100,54 148,160 170,160" fill="url(#marfilSombra)"/>

    <!-- Núcleo interior del vértice -->
    <polygon points="100,58 76,122 124,122" fill="#141311"/>

    <!-- Travesaño horizontal dorado (El puente de conocimiento) -->
    <polygon points="40,118 160,118 152,132 48,132" fill="url(#oroA)"/>
    <rect x="44" y="118" width="112" height="2.5" fill="#FFF4A3"/>

    <!-- Vértice áureo superior (Zenith / Faro) -->
    <polygon points="100,24 106,34 100,38 94,34" fill="#FFDF00"/>
  </g>
</svg>"""


SIMBOLO = _simbolo()


def _pose(nombre):
    return "data:image/png;base64," + base64.b64encode(observador.asegurar()[nombre].read_bytes()).decode()


def _reticula_perspectiva(w, h):
    """Líneas de perspectiva arquitectónica que se fugan hacia el horizonte central."""
    lineas = []
    cy = h * 0.52
    cx = w * 0.60
    # Rayos radiales de fuga
    for a in range(-65, 70, 7):
        import math
        rad = math.radians(a)
        x2 = cx + math.sin(rad) * 1600
        y2 = cy + math.cos(rad) * 900
        lineas.append(f'<line x1="{cx:.0f}" y1="{cy:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="#22201C" stroke-width="1.2" opacity="0.45"/>')
    # Planos horizontales de profundidad
    for k in range(1, 14):
        y = cy + (k ** 2) * 2.8
        lineas.append(f'<line x1="0" y1="{y:.0f}" x2="{w}" y2="{y:.0f}" stroke="#2B2822" stroke-width="1.2" opacity="{0.15 + k*0.04:.2f}"/>')
    return "".join(lineas)


def perfil():
    """Foto de perfil 800x800 para ALESSANDRO."""
    return f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  {FUENTES}
  <style>
    body {{
      margin: 0;
      width: 800px;
      height: 800px;
      overflow: hidden;
      background: radial-gradient(circle at 50% 45%, #22201C 0%, #100F0E 55%, #050505 100%);
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .simbolo-wrap {{
      width: 580px;
      height: 580px;
      filter: drop-shadow(0 15px 35px rgba(0,0,0,0.9));
    }}
  </style>
</head>
<body>
  <div class="simbolo-wrap">{SIMBOLO}</div>
</body>
</html>"""


def banner():
    """Banner 2560x1440 para YouTube con zona segura central de 1235x338 px."""
    w, h = 2560, 1440
    seg_w, seg_h = 1235, 338
    seg_x = (w - seg_w) / 2
    seg_y = (h - seg_h) / 2

    return f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  {FUENTES}
  <style>
    body {{
      margin: 0;
      width: {w}px;
      height: {h}px;
      overflow: hidden;
      background: #090909;
      font-family: 'Oswald', 'Liberation Sans Narrow', 'DejaVu Sans Condensed', sans-serif;
    }}
    .segura {{
      position: absolute;
      left: {seg_x}px;
      top: {seg_y}px;
      width: {seg_w}px;
      height: {seg_h}px;
      box-sizing: border-box;
    }}
  </style>
</head>
<body>
  <!-- Fondo cinematográfico general (Visible en TV / Monitores gigantes) -->
  <svg width="{w}" height="{h}" style="position:absolute;inset:0">
    <defs>
      <linearGradient id="bgCielo" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#070707"/>
        <stop offset="50%" stop-color="#121110"/>
        <stop offset="100%" stop-color="#050505"/>
      </linearGradient>
      <radialGradient id="focoOro" cx="0.55" cy="0.48" r="0.45">
        <stop offset="0%" stop-color="#F5C400" stop-opacity="0.22"/>
        <stop offset="60%" stop-color="#F5C400" stop-opacity="0.04"/>
        <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
      </radialGradient>
      <radialGradient id="focoProtagonista" cx="0.84" cy="0.52" r="0.28">
        <stop offset="0%" stop-color="#F5C400" stop-opacity="0.30"/>
        <stop offset="100%" stop-color="#F5C400" stop-opacity="0"/>
      </radialGradient>
    </defs>
    <rect width="{w}" height="{h}" fill="url(#bgCielo)"/>
    {_reticula_perspectiva(w, h)}
    <rect width="{w}" height="{h}" fill="url(#focoOro)"/>
    <circle cx="{seg_x + seg_w - 90}" cy="{seg_y + 160}" r="220" fill="url(#focoProtagonista)"/>
  </svg>

  <!-- Viñeta cinematográfica para sellar bordes -->
  <div style="position:absolute;inset:0;background:radial-gradient(ellipse 75% 70% at 50% 50%, transparent 40%, rgba(0,0,0,0.85) 100%)"></div>

  <!-- ZONA SEGURA CENTRAL (1235 x 338 px): visible en teléfonos móviles y todas las plataformas -->
  <div class="segura">
    <!-- Emblema de marca a la izquierda -->
    <div style="position:absolute;left:20px;top:44px;width:250px;height:250px">
      {SIMBOLO}
    </div>

    <!-- Bloque tipográfico central -->
    <div style="position:absolute;left:300px;top:40px;color:#FBF9F3">
      <!-- Nombre de Marca -->
      <div style="font-weight:700;font-size:130px;line-height:0.88;letter-spacing:0.04em;text-shadow:0 6px 24px rgba(0,0,0,0.95);white-space:nowrap">
        ALESSANDRO
      </div>

      <!-- Declaración editorial -->
      <div style="margin-top:16px;font-family:'Inter','Liberation Sans','DejaVu Sans',sans-serif;font-weight:700;font-size:18px;letter-spacing:0.18em;color:#EDE8DC;text-shadow:0 2px 10px #000;white-space:nowrap">
        DOCUMENTALES ANIMADOS <span style="color:#F5C400;margin:0 8px">·</span> EL MUNDO, LA MENTE Y EL PODER
      </div>

      <!-- Cinco pilares editoriales -->
      <div style="margin-top:14px;font-family:'Inter','Liberation Sans','DejaVu Sans',sans-serif;font-weight:700;font-size:14px;letter-spacing:0.18em;color:#F5C400;text-shadow:0 2px 8px rgba(0,0,0,0.9);white-space:nowrap">
        DINERO <span style="opacity:0.6;color:#FFF">·</span> PSICOLOGÍA <span style="opacity:0.6;color:#FFF">·</span> HISTORIA <span style="opacity:0.6;color:#FFF">·</span> SOCIEDAD <span style="opacity:0.6;color:#FFF">·</span> FILOSOFÍA
      </div>
    </div>

    <!-- Personaje Observador Marfil en pose reflexiva -->
    <img src="{_pose('think')}" style="position:absolute;right:30px;top:-40px;height:420px;filter:drop-shadow(0 15px 30px rgba(0,0,0,0.9));pointer-events:none">
  </div>
</body>
</html>"""


def marca_agua():
    """Marca de agua 150x150 transparente para la esquina de los videos."""
    return f"""<!doctype html>
<html>
<body style="margin:0;width:150px;height:150px;background:transparent;display:flex;align-items:center;justify-content:center">
  <div style="width:130px;height:130px;filter:drop-shadow(0 2px 6px rgba(0,0,0,0.85))">
    {SIMBOLO}
  </div>
</body>
</html>"""


def generar():
    DIR.mkdir(exist_ok=True)
    piezas = {
        "perfil_800.png": (perfil(), 800, 800, False),
        "banner_2560x1440.png": (banner(), 2560, 1440, False),
        "marca_agua_150.png": (marca_agua(), 150, 150, True)
    }
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for nombre, (html, w, h, transparente) in piezas.items():
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.set_content(html, wait_until="networkidle")
            pg.evaluate("document.fonts.ready")
            pg.screenshot(path=str(DIR / nombre), omit_background=transparente)
            pg.close()
        b.close()

    # Comprobación de límites de peso de YouTube
    for nombre in piezas:
        tam = (DIR / nombre).stat().st_size
        max_bytes = 1_000_000 * {"perfil_800.png": 4, "banner_2560x1440.png": 6, "marca_agua_150.png": 1}[nombre]
        assert tam < max_bytes, f"{nombre} supera el tamaño permitido por YouTube ({tam} > {max_bytes})"
    return [DIR / n for n in piezas]


if __name__ == "__main__":
    print("\n".join(str(p) for p in generar()))
