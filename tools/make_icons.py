"""Makes the logo, the icons and the share picture from the brand (Marvin's logo of 5 dec 2026): a leaf that is also a
price tag (the hole), lime to green, and the name "GoedkoopsteApotheek" in Plus Jakarta Sans, "Goedkoopste" extra bold and
"Apotheek" regular. No cross and no pill: the site is a price comparer, not a pharmacy, and must not look like one.
The name is turned into outlines here, so the logo looks the same everywhere without loading a font.

python tools/make_icons.py      (needs rsvg-convert, fonttools and uharfbuzz; the font comes from static/fonts)

Writes static/logo.svg (leaf + name in green, for light grounds), static/logo-white.svg (for the green header and footer),
static/logo-mark.svg (the leaf), public/favicon.svg, the PNG icons, favicon.ico and public/share.png.

The leaf is the one of Marvin's picture: a square whose two opposite corners are big curves (radius 62 of 100) and the other
two small ones (radius 11), with a midrib from the hole to the far corner. One side of the midrib is a shade darker. The
colours are fitted on his picture. In the logo the hole is top right (next to the name), in the icon top left, as in his picture.
"""
import io
import math
import re
import subprocess
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PUB, STATIC = ROOT / "public", ROOT / "static"
FONT = STATIC / "fonts" / "plusjakartasans-latin.woff2"
GREEN = "#0B5D45"   # the name, and the colour of the header
INK2 = "#3E5A50"

# colour stops (offset along the gradient, colour) for both sides of the midrib
ICON_LIGHT = [(.04, "#D5F156"), (.22, "#C7EB5D"), (.41, "#B0E064"), (.59, "#8FD168"), (.78, "#69BF69"), (.96, "#3CAC68")]
ICON_SHADE = [(.04, "#D5F055"), (.22, "#C2E95E"), (.41, "#9DD763"), (.59, "#70C063"), (.78, "#43A760"), (.96, "#18905A")]
LOGO_LIGHT = [(.11, "#CAEA5F"), (.27, "#C7E960"), (.44, "#C0E661"), (.61, "#B7E462"), (.78, "#ADE162"), (.94, "#A1DE60")]
LOGO_SHADE = [(.22, "#B7E262"), (.38, "#ADDE64"), (.55, "#90CF65"), (.72, "#6DBC63"), (.88, "#45A55F"), (1, "#2F985D")]


def _n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def leaf_d(mirror):
    """The leaf in a 100 x 100 box, with the hole cut out (fill-rule evenodd). mirror=False: hole top left (the icon)."""
    r, R, hx, hy, hr = 11, 62, 17.8, 17.7, 6.6
    pts = [("M", r, 0), ("L", 100 - R, 0), ("A", R, 100, R), ("L", 100, 100 - r), ("A", r, 100 - r, 100), ("L", R, 100),
           ("A", R, 0, 100 - R), ("L", 0, r), ("A", r, r, 0)]
    out = []
    for p in pts:
        if p[0] == "A":
            rad, x, y = p[1], p[2], p[3]
            x = 100 - x if mirror else x
            out.append(f"A{_n(rad)} {_n(rad)} 0 0 {0 if mirror else 1} {_n(x)} {_n(y)}")
        else:
            x, y = p[1], p[2]
            out.append(f"{p[0]}{_n(100 - x if mirror else x)} {_n(y)}")
    hx = 100 - hx if mirror else hx
    hole = f"M{_n(hx + hr)} {_n(hy)}A{_n(hr)} {_n(hr)} 0 1 0 {_n(hx - hr)} {_n(hy)}A{_n(hr)} {_n(hr)} 0 1 0 {_n(hx + hr)} {_n(hy)}Z"
    return "".join(out) + "Z" + hole


def _grad(gid, stops, x2, y2):
    s = "".join(f'<stop offset="{_n(o)}" stop-color="{c}"/>' for o, c in stops)
    return f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="{_n(x2)}" y2="{_n(y2)}">{s}</linearGradient>'


def leaf(x, y, size, kind, gid):
    """The leaf at (x, y), size px wide. kind 'icon': hole top left, the gradient runs corner to corner and the lower left
    half is the shade side; kind 'logo': hole top right, the gradient runs (almost) top to bottom and the lower right half
    is the shade side."""
    mirror = kind == "logo"
    if mirror:
        a = math.radians(80)
        g = _grad(f"{gid}l", LOGO_LIGHT, 100 * math.cos(a), 100 * math.sin(a)) + _grad(f"{gid}s", LOGO_SHADE, 100 * math.cos(a), 100 * math.sin(a))
        half = "M101 -1L101 101L-1 101Z"
    else:
        g = _grad(f"{gid}l", ICON_LIGHT, 100, 100) + _grad(f"{gid}s", ICON_SHADE, 100, 100)
        half = "M-1 -1L101 101L-1 101Z"
    d = leaf_d(mirror)
    return (f'<defs>{g}<clipPath id="{gid}c"><path clip-rule="evenodd" d="{d}"/></clipPath></defs>'
            f'<g transform="translate({_n(x)} {_n(y)}) scale({size / 100:.4f})">'
            f'<path fill="url(#{gid}l)" fill-rule="evenodd" d="{d}"/>'
            f'<path fill="url(#{gid}s)" clip-path="url(#{gid}c)" d="{half}"/></g>')


_fonts = {}


def _font(wght):
    if wght not in _fonts:
        f = TTFont(FONT)
        f.flavor = None
        f = instancer.instantiateVariableFont(f, {"wght": wght})
        buf = io.BytesIO()
        f.save(buf)
        _fonts[wght] = (TTFont(io.BytesIO(buf.getvalue())), buf.getvalue())
    return _fonts[wght]


def outline(segments, size):
    """Path data for a line of text, baseline at y=0, pen starting at x=0: (paths per segment, width, cap height, ink left)."""
    x, groups, cap, ink_left = 0.0, [], None, None
    for text, wght in segments:
        font, blob = _font(wght)
        s = size / font["head"].unitsPerEm
        cap = cap or font["OS/2"].sCapHeight * s
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(hb.Font(hb.Face(blob)), buf, {"kern": True, "liga": True})
        glyphs, order = font.getGlyphSet(), font.getGlyphOrder()
        paths = []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = order[info.codepoint]
            if ink_left is None:
                bp = BoundsPen(glyphs)
                glyphs[name].draw(bp)
                ink_left = (bp.bounds[0] if bp.bounds else 0) * s
            pen = SVGPathPen(glyphs)
            glyphs[name].draw(TransformPen(pen, (s, 0, 0, -s, x + pos.x_offset * s, -pos.y_offset * s)))
            d = re.sub(r"-?\d+\.\d+", lambda m: f"{float(m.group()):.1f}".rstrip("0").rstrip("."), pen.getCommands())
            if d:
                paths.append(d)
            x += pos.x_advance * s
        groups.append(paths)
    return groups, x, cap, ink_left


def name_paths(cap_px):
    font, _ = _font(800)
    size = cap_px / (font["OS/2"].sCapHeight / font["head"].unitsPerEm)
    return outline([("Goedkoopste", 800), ("Apotheek", 400)], size)


def lockup(cap, color, gid):
    """Leaf + name, proportions from Marvin's picture: the leaf is 3 cap heights, the name starts 0.68 cap after it and
    its baseline is 1.93 cap under the top of the leaf. Returns (svg body, width, height)."""
    (p1, p2), width, _, ink_left = name_paths(cap)
    lw = 3 * cap
    x0 = lw + 0.68 * cap - ink_left
    base = 1.93 * cap
    body = "".join(f'<path d="{d}"/>' for d in p1 + p2)
    w = x0 + width
    return leaf(0, 0, lw, "logo", gid) + f'<g fill="{color}" transform="translate({_n(x0)} {_n(base)})">{body}</g>', w, lw


def logo_svg(color):
    body, w, h = lockup(40, color, "lf")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_n(w + 1)} {_n(h)}" role="img" aria-label="GoedkoopsteApotheek">'
            f'<title>GoedkoopsteApotheek</title>{body}</svg>')


def mark_svg(bg=None, pad=0.16):
    """The leaf alone in a square; with bg a filled square (app icons), without it transparent (favicon)."""
    size = 100 / (1 - 2 * pad)
    o = (size - 100) / 2
    ground = f'<rect width="{_n(size)}" height="{_n(size)}" rx="{_n(size * .22)}" fill="{bg}"/>' if bg else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_n(size)} {_n(size)}">{ground}{leaf(o, o, 100, "icon", "m")}</svg>'


def share_svg():
    body, w, h = lockup(64, GREEN, "sl")
    sub, sw, _, _ = outline([("Prijsvergelijker, geen apotheek", 700)], 44)
    sub2, s2w, _, _ = outline([("Huidverzorging, zonnebrand, vitamines, baby- en mondverzorging", 500)], 29)
    dom, dw, _, _ = outline([("goedkoopsteapotheek.be · goedkoopsteapotheek.nl", 700)], 27)
    scale = min(1, 1000 / w)
    x = (1200 - w * scale) / 2
    g = lambda ps, fill, px, py: f'<g fill="{fill}" transform="translate({_n(px)} {_n(py)})">' + "".join(f'<path d="{d}"/>' for d in ps[0]) + "</g>"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630"><rect width="1200" height="630" fill="#FFFFFF"/>'
            f'<rect y="560" width="1200" height="70" fill="#F4F6F5"/>'
            f'<g transform="translate({_n(x)} 150) scale({scale:.4f})">{body}</g>'
            f'{g(sub, GREEN, 600 - sw / 2, 380)}'
            f'{g(sub2, INK2, 600 - s2w / 2, 432)}'
            f'{g(dom, GREEN, 600 - dw / 2, 605)}</svg>')


def render(svg, w, h):
    return subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-f", "png"], input=svg.encode(), capture_output=True,
                          check=True).stdout


def main():
    PUB.mkdir(exist_ok=True)
    (STATIC / "logo.svg").write_text(logo_svg(GREEN), encoding="utf-8")
    (STATIC / "logo-white.svg").write_text(logo_svg("#FFFFFF"), encoding="utf-8")
    (STATIC / "logo-mark.svg").write_text(mark_svg(), encoding="utf-8")
    (PUB / "favicon.svg").write_text(mark_svg(pad=0.04), encoding="utf-8")
    app = mark_svg(bg="#FFFFFF", pad=0.17)
    for name, size in (("icon-512.png", 512), ("icon-192.png", 192), ("apple-touch-icon.png", 180)):
        (PUB / name).write_bytes(render(app, size, size))
    big = Image.open(io.BytesIO(render(mark_svg(pad=0.04), 256, 256))).convert("RGBA")
    big.save(PUB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    (PUB / "share.png").write_bytes(render(share_svg(), 1200, 630))
    print("logo and icons written")


if __name__ == "__main__":
    main()
