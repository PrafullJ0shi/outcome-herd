"""Banner: the project name as outlines, so the SVG needs no web font inside GitHub's <img>."""
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

FONT = "/usr/share/fonts/truetype/sand-box/custom/Source Serif Pro/SourceSerifPro-Semibold.ttf"
TEXT, SIZE = "outcome-herd", 96
f = TTFont(FONT)
gs, cmap, hmtx = f.getGlyphSet(), f.getBestCmap(), f["hmtx"]
scale = SIZE / f["head"].unitsPerEm
pen = SVGPathPen(gs)
x = 0
for ch in TEXT:
    g = cmap[ord(ch)]
    gs[g].draw(TransformPen(pen, (scale, 0, 0, -scale, x, 0)))
    x += hmtx[g][0] * scale
d = pen.getCommands()
for mode, paper, ink, accent, rule in (("light", "#F7F4EE", "#1A1712", "#C45C26", "rgba(26,23,18,0.16)"),
                                       ("dark", "#14120F", "#F3EEE4", "#E0845A", "rgba(243,238,228,0.22)")):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="240" viewBox="0 0 1280 240" role="img" aria-label="outcome-herd">
  <title>outcome-herd</title>
  <rect width="1280" height="240" fill="{paper}"/>
  <path transform="translate(64 144)" fill="{ink}" d="{d}"/>
  <rect x="64" y="168" width="64" height="4" fill="{accent}"/>
  <rect x="64" y="207" width="1152" height="1" fill="{rule}"/>
</svg>
'''
    open(f"assets/banner-{mode}.svg", "w").write(svg)
print("width", round(x))
