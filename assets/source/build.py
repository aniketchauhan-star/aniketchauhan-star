"""Builds the profile header (light + dark) and the project thumbnails.

    pip install fonttools brotli pillow
    python assets/source/build.py

Edit HEADER or PROJECTS below, then run it again. Everything else in the
profile is plain markdown in the main README.md.
"""
import base64
import html
import io
import os

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.dirname(HERE)
ART = os.path.join(HERE, "art")
FONT_DIR = os.path.join(HERE, "fonts")

HEADER = dict(
    eyebrow="UI/UX DESIGNER & DEVELOPER",
    name="Aniket Chauhan",
    lines=["I design learning games and 3D storybooks,",
           "then build them in HTML, CSS and JavaScript."],
    meta="AI Content Designer at ConveGenius.AI  ·  Delhi, India",
    shots=["crown-quest", "uttarakhand-riders", "power-up-bots", "fish-rescue"],  # stems in art/
)

# Matches GitHub's own light and dark text colours, plus one warm accent.
THEMES = {
    "light": dict(ink="#1F2328", muted="#59636E", subtle="#818B98", accent="#C2410C", edge="#1F2328"),
    "dark": dict(ink="#F0F6FC", muted="#9198A1", subtle="#7D8590", accent="#F0883E", edge="#F0F6FC"),
}

# Thumbnails for the README's "Selected work" grid -> assets/work/<stem>.webp
PROJECTS = ["crown-quest", "cannon-quest", "uttarakhand-riders", "the-best-deal",
            "distance-formula", "power-up-bots", "fish-rescue", "byte-saves-the-day"]

# ------------------------------------------------------------------ fonts
WEIGHTS = {400: "inter-400.ttf", 500: "inter-500.ttf", 600: "inter-600.ttf"}
FAMILY = "Inter Profile"
FALLBACK = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def font_face(weight, chars):
    font = TTFont(os.path.join(FONT_DIR, WEIGHTS[weight]), recalcTimestamp=False)
    cmap = font.getBestCmap()
    missing = sorted(c for c in chars if ord(c) not in cmap)
    if missing:
        raise SystemExit(f"Inter {weight} has no glyph for {missing!r}")
    opts = subset.Options()
    opts.layout_features = ["kern", "liga", "calt"]
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(sorted(chars)))
    sub.subset(font)
    font.flavor = "woff2"
    buf = io.BytesIO()
    font.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return (f"@font-face{{font-family:'{FAMILY}';font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")


def text_width(weight, text, size, tracking=0.0):
    font = TTFont(os.path.join(FONT_DIR, WEIGHTS[weight]))
    cmap, hmtx, upm = font.getBestCmap(), font["hmtx"], font["head"].unitsPerEm
    return sum(hmtx[cmap[ord(c)]][0] for c in text) * size / upm + tracking * (len(text) - 1)


# ----------------------------------------------------------------- images
def webp_b64(stem, size):
    im = Image.open(os.path.join(ART, f"{stem}-banner.webp")).convert("RGB")
    im = im.resize(size, Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=82, method=6)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def rounded_thumb(stem, radius=18):
    im = Image.open(os.path.join(ART, f"{stem}-banner.webp")).convert("RGBA")
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius, fill=255)
    im.putalpha(mask)
    out = os.path.join(ASSETS, "work", f"{stem}.webp")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    im.save(out, "WEBP", quality=86, method=6)
    return out


# ----------------------------------------------------------------- header
WD, HT = 1200, 320
STYLE = {  # class -> (weight, size, letter-spacing, colour key)
    "e": (500, 16, 1.8, "accent"),
    "n": (600, 70, -1.8, "ink"),
    "l": (400, 26, 0, "muted"),
    "m": (400, 19, 0, "subtle"),
}


def header(theme):
    c = THEMES[theme]
    h = HEADER
    x = 4
    runs = [("e", 60, h["eyebrow"]), ("n", 136, h["name"]),
            ("l", 188, h["lines"][0]), ("l", 224, h["lines"][1]), ("m", 274, h["meta"])]

    # the collage: a 2x2 grid of real project screens on the right
    gap, gx1 = 12, WD
    cw = 238
    ch = cw // 2
    gx0 = gx1 - (2 * cw + gap)
    gy0 = (HT - (2 * ch + gap)) // 2

    widest = max(text_width(STYLE[k][0], t, STYLE[k][1], STYLE[k][2]) for k, _, t in runs)
    if x + widest > gx0 - 40:
        raise SystemExit(f"header text is {widest:.0f}px wide and runs into the collage")

    chars = {}
    for k, _, t in runs:
        chars.setdefault(STYLE[k][0], set()).update(t)
    css = "".join(font_face(w, ch_) for w, ch_ in sorted(chars.items()))
    css += f"text{{font-family:'{FAMILY}',{FALLBACK}}}"
    for k, (w, sz, ls, col) in STYLE.items():
        css += f".{k}{{font-weight:{w};font-size:{sz}px;letter-spacing:{ls}px;fill:{c[col]}}}"

    texts = "".join(f'<text class="{k}" x="{x}" y="{y}">{html.escape(t)}</text>' for k, y, t in runs)

    defs, imgs = [], []
    for i, stem in enumerate(h["shots"]):
        ix = gx0 + (i % 2) * (cw + gap)
        iy = gy0 + (i // 2) * (ch + gap)
        defs.append(f'<clipPath id="c{i}"><rect x="{ix}" y="{iy}" width="{cw}" height="{ch}" rx="12"/></clipPath>')
        imgs.append(f'<image href="data:image/webp;base64,{webp_b64(stem, (cw * 2, ch * 2))}" x="{ix}" y="{iy}" '
                    f'width="{cw}" height="{ch}" preserveAspectRatio="xMidYMid slice" clip-path="url(#c{i})"/>'
                    f'<rect x="{ix + .5}" y="{iy + .5}" width="{cw - 1}" height="{ch - 1}" rx="11.5" '
                    f'stroke="{c["edge"]}" stroke-opacity=".12"/>')

    desc = f'{h["name"]}, {h["eyebrow"].title()}. {" ".join(h["lines"])} {h["meta"]}.'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WD}" height="{HT}" viewBox="0 0 {WD} {HT}" '
            f'fill="none" role="img" aria-labelledby="t d">\n'
            f'<title id="t">{html.escape(h["name"])}</title><desc id="d">{html.escape(desc)}</desc>\n'
            f'<!-- Typeface: Inter, Copyright 2020 The Inter Project Authors (https://github.com/rsms/inter), '
            f'embedded as a subset under the SIL Open Font License 1.1. -->\n'
            f'<style>{css}</style>\n<defs>{"".join(defs)}</defs>\n{texts}\n{"".join(imgs)}\n</svg>\n')


def main():
    for theme in THEMES:
        path = os.path.join(ASSETS, f"header-{theme}.svg")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(header(theme))
        print(f"{os.path.getsize(path) / 1024:6.1f} KB  {os.path.relpath(path, ASSETS)}")
    for stem in PROJECTS:
        path = rounded_thumb(stem)
        print(f"{os.path.getsize(path) / 1024:6.1f} KB  {os.path.relpath(path, ASSETS)}")


if __name__ == "__main__":
    main()
