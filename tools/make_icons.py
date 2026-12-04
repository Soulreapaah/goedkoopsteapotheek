"""Makes the icons and the share picture in public/ from SVG (needs rsvg-convert and the font Plus Jakarta Sans).

python tools/make_icons.py
"""
import io
import subprocess
from pathlib import Path

from PIL import Image

PUB = Path(__file__).resolve().parent.parent / "public"
TEAL, MINT, ORANGE = "#0E4D45", "#BFE8D8", "#C2410C"
TAG = ('<path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z" fill="{tag}"/>'
       '<circle cx="6.6" cy="6.6" r="1.7" fill="{hole}"/>'
       '<path d="M12.6 9.4v7M9.7 13.7l2.9 2.9 2.9-2.9" fill="none" stroke="{arrow}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>')
ICON = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="{TEAL}"/>'
        f'<g transform="translate(8.5 8.5) scale(2.05)">{TAG.format(tag=MINT, hole=TEAL, arrow=ORANGE)}</g></svg>')
SHARE = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#136058"/><stop offset="1" stop-color="#0a3832"/></linearGradient></defs><rect width="1200" height="630" fill="url(#g)"/><rect x="0" y="566" width="1200" height="64" fill="#cdeee0"/>
<g transform="translate(64 152) scale(7.2)">{TAG.format(tag=MINT, hole="#0f5149", arrow=ORANGE)}</g>
<text x="262" y="262" font-family="Plus Jakarta Sans" font-weight="800" font-size="76" letter-spacing="-2"><tspan fill="#ffffff">Goedkoopste</tspan><tspan fill="{MINT}">Apotheek</tspan></text>
<text x="266" y="334" font-family="Plus Jakarta Sans" font-weight="600" font-size="38" fill="#d5ebe6">Prijsvergelijker, geen apotheek</text>
<text x="266" y="390" font-family="Plus Jakarta Sans" font-weight="500" font-size="30" fill="#d5ebe6">Huidverzorging, vitamines, baby- en mondverzorging</text>
<text x="600" y="608" text-anchor="middle" font-family="Plus Jakarta Sans" font-weight="700" font-size="26" fill="#0a3832">goedkoopsteapotheek.be · goedkoopsteapotheek.nl</text></svg>'''


def render(svg, w, h):
    return subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-f", "png"], input=svg.encode(), capture_output=True, check=True).stdout


def main():
    PUB.mkdir(exist_ok=True)
    (PUB / "favicon.svg").write_text(ICON, encoding="utf-8")
    for name, size in (("icon-512.png", 512), ("icon-192.png", 192), ("apple-touch-icon.png", 180)):
        (PUB / name).write_bytes(render(ICON, size, size))
    big = Image.open(io.BytesIO(render(ICON, 256, 256))).convert("RGBA")
    big.save(PUB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    (PUB / "share.png").write_bytes(render(SHARE, 1200, 630))
    print("icons written to", PUB)


if __name__ == "__main__":
    main()
