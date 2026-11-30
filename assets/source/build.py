"""Builds every image in the profile, each in a light and a dark version.

    pip install fonttools brotli pillow
    python assets/source/build.py

The README shows the version that matches the viewer's GitHub theme. Edit the
text in the data blocks below (HERO, PROJECTS, EXPERIENCE, SKILLS, ...) and
run it again. The build stops if a line of text is too long for its box.
"""
import base64
import html
import io
import os
import re
from functools import lru_cache

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.dirname(HERE)
ART = os.path.join(HERE, "art")
FONT_DIR = os.path.join(HERE, "fonts")

# =================================================================== theme
# Each accent is (soft tile colour, strong text/line colour).
THEMES = {
    "light": dict(
        ink="#17181C", muted="#575C66", faint="#868B95",
        tile="#FBFAF7", line="#E6E1D8", chip="#F0ECE5", live="#1E9E5A",
        acc=dict(orange=("#FFEADB", "#D4521A"), blue=("#E3EEFF", "#1E66CC"),
                 green=("#E0F4E7", "#1C8048"), violet=("#EDE7FF", "#6643CC"),
                 pink=("#FFE5EE", "#C2325F")),
    ),
    "dark": dict(
        ink="#F2F4F7", muted="#A7AFBC", faint="#737C8A",
        tile="#151A21", line="#272E38", chip="#1F2630", live="#3FD17F",
        acc=dict(orange=("#2A1C14", "#FF9A5C"), blue=("#132036", "#74B1FF"),
                 green=("#11281C", "#5ED69B"), violet=("#1F1A36", "#B196FF"),
                 pink=("#2C1520", "#FF86AF")),
    ),
}

# =================================================================== fonts
FONTS = {  # class -> (file, family, weight, style, fallback)
    "r": ("inter-400.ttf", "Inter P400", 400, "normal", "sans"),
    "m": ("inter-500.ttf", "Inter P500", 500, "normal", "sans"),
    "b": ("inter-600.ttf", "Inter P600", 600, "normal", "sans"),
    "s": ("instrument-serif-italic.ttf", "Instrument Serif P", 400, "italic", "serif"),
}
FALLBACK = {"sans": "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif",
            "serif": "Georgia,'Times New Roman',serif"}
LICENSE = ("<!-- Typefaces embedded as subsets under the SIL Open Font License 1.1: "
           "Inter, Copyright 2020 The Inter Project Authors (https://github.com/rsms/inter); "
           "Instrument Serif, Copyright 2022 The Instrument Serif Project Authors "
           "(https://github.com/Instrument/instrument-serif). -->")


@lru_cache(None)
def _metrics(key):
    f = TTFont(os.path.join(FONT_DIR, FONTS[key][0]))
    return f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm


def W(key, text, size, ls=0.0):
    cmap, hmtx, upm = _metrics(key)
    missing = sorted({c for c in text if ord(c) not in cmap})
    if missing:
        raise SystemExit(f"font {FONTS[key][0]} has no glyph for {missing!r} in {text!r}")
    return sum(hmtx[cmap[ord(c)]][0] for c in text) * size / upm + ls * max(0, len(text) - 1)


def fits(key, text, size, maxw, ls=0.0, where=""):
    w = W(key, text, size, ls)
    if w > maxw:
        raise SystemExit(f"too long ({w:.0f}px > {maxw:.0f}px) {where}: {text!r}")
    return w


def wrap(key, text, size, maxw, max_lines, where=""):
    lines, cur = [], ""
    for word in text.split():
        t = f"{cur} {word}".strip()
        if W(key, t, size) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    if len(lines) > max_lines:
        raise SystemExit(f"needs {len(lines)} lines, room for {max_lines} {where}: {text!r}")
    return lines


@lru_cache(None)
def _face(key, chars):
    file, fam, wt, style, _ = FONTS[key]
    font = TTFont(os.path.join(FONT_DIR, file), recalcTimestamp=False)
    opts = subset.Options()
    opts.layout_features = ["kern", "liga", "calt"]
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    sub = subset.Subsetter(opts)
    sub.populate(text=chars)
    sub.subset(font)
    font.flavor = "woff2"
    buf = io.BytesIO()
    font.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return (f"@font-face{{font-family:'{fam}';font-weight:{wt};font-style:{style};"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")


def f1(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def T(x, y, text, key, size, fill, ls=0, anchor=None, extra=""):
    W(key, text, size)  # fails the build on a missing glyph
    a = f' text-anchor="{anchor}"' if anchor else ""
    s = f' letter-spacing="{ls}"' if ls else ""
    return (f'<text x="{f1(x)}" y="{f1(y)}" class="{key}" font-size="{size}" fill="{fill}"{s}{a}{extra}>'
            f"{html.escape(text, quote=False)}</text>")


CSS_PULSE = (".pulse{transform-box:fill-box;transform-origin:center;animation:pulse 2.2s ease-out infinite}"
             "@keyframes pulse{0%{transform:scale(1);opacity:.55}80%,100%{transform:scale(2.8);opacity:0}}")
CSS_STILL = "@media (prefers-reduced-motion:reduce){*{animation:none!important}%s}"


def doc(w, h, title, desc, body, defs="", css_extra="", still=""):
    used = {}
    for m in re.finditer(r'<text\b[^>]*class="(\w)"[^>]*>(.*?)</text>', body, re.S):
        used.setdefault(m.group(1), set()).update(html.unescape(m.group(2)))
    css = "".join(_face(k, "".join(sorted(ch | {" "}))) for k, ch in sorted(used.items()))
    for k in sorted(used):
        _, fam, wt, style, fb = FONTS[k]
        css += f".{k}{{font-family:'{fam}',{FALLBACK[fb]};font-weight:{wt};font-style:{style}}}"
    if "pulse" in body:
        css += CSS_PULSE
    css += css_extra
    if "animation" in css:
        css += CSS_STILL % still
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'fill="none" role="img" aria-labelledby="t d">\n'
            f'<title id="t">{html.escape(title)}</title><desc id="d">{html.escape(desc)}</desc>\n'
            f"{LICENSE}\n<style>{css}</style>\n<defs>{defs}</defs>\n{body}\n</svg>\n")


# ============================================================== primitives
def tile(x, y, w, h, fill, stroke=None, r=22):
    s = f' stroke="{stroke}"' if stroke else ""
    return f'<rect x="{f1(x + .5)}" y="{f1(y + .5)}" width="{f1(w - 1)}" height="{f1(h - 1)}" rx="{r}" fill="{fill}"{s}/>'


def chip(x, y, text, bg, fg, size=16, h=36, padx=16, dot=None, key="m"):
    w = W(key, text, size) + 2 * padx + (16 if dot else 0)
    out = [f'<rect x="{f1(x)}" y="{f1(y)}" width="{f1(w)}" height="{h}" rx="{h / 2}" fill="{bg}"/>']
    tx = x + padx
    if dot:
        out.append(f'<circle cx="{f1(tx + 4)}" cy="{f1(y + h / 2)}" r="4" fill="{dot}"/>')
        tx += 16
    out.append(T(tx, y + h / 2 + size * 0.36, text, key, size, fg))
    return "".join(out), w


@lru_cache(None)
def img_b64(stem, w, h, focus=0.5):
    """Project art cropped to w:h (cover, `focus` 0=top..1=bottom) and stored at up to 1.5x for sharpness."""
    im = Image.open(os.path.join(ART, f"{stem}-banner.webp")).convert("RGB")
    r = w / h
    if im.width / im.height > r:
        nw = round(im.height * r)
        im = im.crop(((im.width - nw) // 2, 0, (im.width - nw) // 2 + nw, im.height))
    else:
        nh = round(im.width / r)
        top = round((im.height - nh) * focus)
        im = im.crop((0, top, im.width, top + nh))
    scale = min(1.5, im.width / w)
    im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=80, method=6)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def picture(x, y, w, h, r, stem, cid, edge):
    clip = f'<clipPath id="{cid}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath>'
    body = (f'<image href="data:image/webp;base64,{img_b64(stem, w, h)}" x="{x}" y="{y}" width="{w}" height="{h}" '
            f'preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>'
            f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{r - .5}" stroke="{edge}" stroke-opacity=".14"/>')
    return clip, body


def pulse_dot(cx, cy, r, color):
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}" class="pulse"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{color}"/>')


# small line icons, drawn around (0,0) in a ~24px box
def icon(kind, color, sw=2):
    st = f'stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"'
    return {
        "pin": f'<path d="M0,9 C-5,3 -7,0 -7,-3 A7,7 0 0 1 7,-3 C7,0 5,3 0,9 Z" {st}/><circle cx="0" cy="-3" r="2.4" {st}/>',
        "cap": f'<path d="M-10,-3 L0,-8 L10,-3 L0,2 Z" {st}/><path d="M-6,-1 V4 C-3,7 3,7 6,4 V-1" {st}/>',
        "pen": f'<path d="M0,-11 L8,1 L0,11 L-8,1 Z" {st}/><circle cx="0" cy="2" r="2.2" fill="{color}"/><path d="M0,-11 V-1" {st}/>',
        "code": f'<path d="M-5,-8 L-11,0 L-5,8 M5,-8 L11,0 L5,8 M2,-10 L-2,10" {st}/>',
        "spark": f'<path d="M0,-11 Q1.6,-1.6 11,0 Q1.6,1.6 0,11 Q-1.6,1.6 -11,0 Q-1.6,-1.6 0,-11 Z" {st}/>',
        "grid": f'<rect x="-10" y="-10" width="8" height="8" rx="2" {st}/><rect x="2" y="-10" width="8" height="8" rx="2" {st}/>'
                f'<rect x="-10" y="2" width="8" height="8" rx="2" {st}/><rect x="2" y="2" width="8" height="8" rx="2" {st}/>',
        "globe": f'<circle cx="0" cy="0" r="9" {st}/><path d="M-9,0 H9 M0,-9 C-5,-4 -5,4 0,9 M0,-9 C5,-4 5,4 0,9" {st}/>',
        "person": f'<circle cx="0" cy="-4" r="4" {st}/><path d="M-8,9 C-7,3 7,3 8,9" {st}/>',
        "mail": f'<rect x="-10" y="-7" width="20" height="14" rx="3" {st}/><path d="M-9,-5 L0,2 L9,-5" {st}/>',
        "pad": f'<rect x="-12" y="-7" width="24" height="14" rx="7" {st}/><path d="M-7,0 H-2 M-4.5,-2.5 V2.5" {st}/>'
               f'<circle cx="4" cy="-1" r="1.3" fill="{color}"/><circle cx="7" cy="2" r="1.3" fill="{color}"/>',
        "flower": "".join(f'<circle cx="{5 * dx:.1f}" cy="{5 * dy:.1f}" r="3.6" {st}/>' for dx, dy in
                          ((0, -1), (.95, -.31), (.59, .81), (-.59, .81), (-.95, -.31))) + f'<circle r="1.8" fill="{color}"/>',
        "flag": f'<path d="M-8,11 V-10" {st}/><path d="M-8,-9 C-3,-12 2,-6 9,-9 V1 C2,4 -3,-2 -8,1" {st}/>',
        "castle": f'<path d="M-10,10 V-5 H-6 V-9 H-2 V-5 H2 V-9 H6 V-5 H10 V10 Z" {st}/><path d="M-3,10 V5 A3,3 0 0 1 3,5 V10" {st}/>',
        "book": f'<path d="M0,-6 C-4,-9 -8,-9 -11,-8 V8 C-8,7 -4,7 0,10 C4,7 8,7 11,8 V-8 C8,-9 4,-9 0,-6 Z M0,-6 V10" {st}/>',
        "crown": f'<path d="M-10,7 L-11,-6 L-5,0 L0,-9 L5,0 L11,-6 L10,7 Z" {st}/>',
        "scale": f'<path d="M0,-10 V9 M-6,9 H6 M-10,-6 H10 M-10,-6 L-13,2 M-10,-6 L-7,2 M10,-6 L7,2 M10,-6 L13,2" {st}/>'
                 f'<path d="M-14,2 C-13,5 -7,5 -6,2 Z M6,2 C7,5 13,5 14,2 Z" {st}/>',
        "kettle": f'<path d="M-9,10 L-7,-2 H7 L9,10 Z" {st}/><path d="M-4,-2 C-4,-9 4,-9 4,-2" {st}/>',
        "plane": f'<path d="M-11,-1 L11,-9 L4,10 L0,2 Z M0,2 L11,-9" {st}/>',
        "mask": f'<path d="M-9,-8 H9 V0 C9,6 4,10 0,10 C-4,10 -9,6 -9,0 Z" {st}/><path d="M-5,-3 H-2 M2,-3 H5 M-4,4 C-2,6 2,6 4,4" {st}/>',
    }[kind]


def at(x, y, svg):
    return f'<g transform="translate({f1(x)} {f1(y)})">{svg}</g>'


# ===================================================================== hero
HERO = dict(
    status="Currently at ConveGenius.AI",
    name="Aniket Chauhan",
    role="UI/UX designer & developer",
    intro="I design learning games and 3D storybooks for school classrooms, "
          "then build them myself in HTML, CSS and JavaScript.",
    meta=[("pin", "Delhi, India"), ("cap", "BA English, Delhi University")],
    featured=[("crown-quest", "Zippy's Crown Quest", .5), ("uttarakhand-riders", "Uttarakhand Riders", 0),
              ("power-up-bots", "Power Up, Bots!", .5), ("fish-rescue", "The Great Fish Rescue", .05)],  # (art, title, crop focus)
    stats=[("17", "live builds", "games and 3D storybooks", "orange"),
           ("2+", "years in design", "from graphics to UI/UX", "blue")],
    toolkit=["HTML", "CSS", "JavaScript", "Three.js", "GSAP", "Canvas", "SVG", "CSS 3D", "Web Audio", "PWA"],
    motif="Pen tool → code",
)


def hero(c):
    WD, HT, g = 1200, 584, 16
    col = (WD - 3 * g) / 4
    X = [i * (col + g) for i in range(4)]
    out, defs, h = [], [], HERO
    A = c["acc"]

    # intro tile
    iw, p = 2 * col + g, 40
    out.append(tile(0, 0, iw, 416, c["tile"], c["line"]))
    pw = W("m", h["status"], 16) + 60
    out.append(f'<rect x="{p}" y="{p}" width="{f1(pw)}" height="36" rx="18" fill="{c["chip"]}"/>')
    out.append(pulse_dot(p + 21, p + 18, 5, c["live"]))
    out.append(T(p + 36, p + 24, h["status"], "m", 16, c["muted"]))
    fits("b", h["name"], 66, iw - 2 * p, -1.8, "hero name")
    out.append(T(p - 3, 160, h["name"], "b", 66, c["ink"], ls=-1.8))
    fits("s", h["role"], 48, iw - 2 * p, 0, "hero role")
    out.append(T(p, 214, h["role"], "s", 48, A["orange"][1]))
    for k, ln in enumerate(wrap("r", h["intro"], 21, iw - 2 * p, 3, "hero intro")):
        out.append(T(p, 264 + k * 31, ln, "r", 21, c["muted"]))
    mx = p
    for kind, text in h["meta"]:
        out.append(at(mx + 9, 370, icon(kind, c["faint"], 1.8)))
        out.append(T(mx + 26, 376, text, "m", 16, c["faint"]))
        mx += 26 + W("m", text, 16) + 30

    # featured projects: a slow crossfade through real title screens
    fw, n, slot = 2 * col + g, len(h["featured"]), 4
    defs.append(f'<clipPath id="feat"><rect x="{f1(X[2])}" y="0" width="{f1(fw)}" height="200" rx="22"/></clipPath>')
    show = 100 / n
    css = (f".sl{{animation:sl {n * slot}s ease-in-out infinite}}"
           f"@keyframes sl{{0%,{show - 1:.1f}%{{opacity:1}}{show + 2:.1f}%,97%{{opacity:0}}100%{{opacity:1}}}}")
    still = ".sl{opacity:0}.s0{opacity:1}"
    slides, marks = [], []
    for i, (stem, title, focus) in enumerate(h["featured"]):
        delay = 0 if i == 0 else -(n - i) * slot
        label = f"Featured \u00b7 {title}"
        lw = W("m", label, 15) + 32
        slides.append(
            f'<g class="sl s{i}" style="animation-delay:{delay}s">'
            f'<image href="data:image/webp;base64,{img_b64(stem, round(fw), 200, focus)}" x="{f1(X[2])}" y="0" width="{f1(fw)}" '
            f'height="200" preserveAspectRatio="xMidYMid slice" clip-path="url(#feat)"/>'
            f'<rect x="{f1(X[2] + 16)}" y="150" width="{f1(lw)}" height="34" rx="17" fill="#FFFFFF" fill-opacity=".94"/>'
            + T(X[2] + 32, 172, label, "m", 15, "#17181C") + "</g>")
        dx = X[2] + fw - 24 - (n - 1 - i) * 16
        marks.append(f'<circle cx="{f1(dx)}" cy="167" r="4" fill="#FFFFFF" fill-opacity=".45"/>'
                     f'<circle cx="{f1(dx)}" cy="167" r="4" fill="#FFFFFF" class="sl s{i}" style="animation-delay:{delay}s"/>')
    out.extend(reversed(slides))  # first slide on top when motion is off
    out.extend(marks)
    out.append(f'<rect x="{f1(X[2] + .5)}" y=".5" width="{f1(fw - 1)}" height="199" rx="21.5" stroke="{c["ink"]}" stroke-opacity=".14"/>')

    # stat tiles
    for i, (big, label, sub, acc) in enumerate(h["stats"]):
        x, y = X[2 + i], 216
        soft, strong = A[acc]
        out.append(tile(x, y, col, 200, soft, None))
        out.append(f'<circle cx="{f1(x + col - 46)}" cy="{y + 46}" r="24" fill="{c["tile"]}" fill-opacity=".7"/>')
        out.append(at(x + col - 46, y + 46, icon(("pad", "pen")[i], strong, 2)))
        out.append(T(x + 30, y + 98, big, "b", 76, strong, ls=-2))
        out.append(T(x + 32, y + 142, label, "b", 22, c["ink"]))
        fits("r", sub, 17, col - 60, 0, "stat tile")
        out.append(T(x + 32, y + 170, sub, "r", 17, c["muted"]))

    # toolkit tile
    y0, tw = 432, 3 * col + 2 * g
    out.append(tile(0, y0, tw, 152, c["tile"], c["line"]))
    out.append(T(32, y0 + 70, "Toolkit", "b", 22, c["ink"]))
    out.append(T(32, y0 + 96, "what I build with", "r", 16, c["muted"]))
    dots = [A[k][1] for k in ("orange", "blue", "green", "violet", "pink")]
    cx, cy, x_min, x_max = 196, y0 + 32, 196, tw - 28
    for j, t in enumerate(h["toolkit"]):
        w = W("m", t, 16) + 48
        if cx + w > x_max:
            cx, cy = x_min, cy + 50
        s, w = chip(cx, cy, t, c["chip"], c["ink"], 16, 38, 16, dots[j % len(dots)])
        out.append(s)
        cx += w + 10
    if cy + 38 > y0 + 152 - 20:
        raise SystemExit("toolkit chips need a third row")

    # design-to-code motif: a bezier curve with its handles
    x, y = X[3], 432
    soft, strong = A["violet"]
    out.append(tile(x, y, col, 152, soft, None))
    out.append(T(x + 26, y + 40, h["motif"], "b", 17, strong))
    a0, c0, c1, a1 = (x + 38, y + 116), (x + 92, y + 60), (x + 172, y + 130), (x + 250, y + 76)
    out.append(f'<g class="hd"><path d="M{f1(a0[0])},{a0[1]} L{f1(c0[0])},{c0[1]} M{f1(a1[0])},{a1[1]} L{f1(c1[0])},{c1[1]}" '
               f'stroke="{strong}" stroke-opacity=".45" stroke-width="1.5"/>'
               + "".join(f'<circle cx="{f1(px)}" cy="{py}" r="4.5" fill="{soft}" stroke="{strong}" stroke-width="1.5"/>' for px, py in (c0, c1))
               + "</g>")
    out.append(f'<path d="M{f1(a0[0])},{a0[1]} C{f1(c0[0])},{c0[1]} {f1(c1[0])},{c1[1]} {f1(a1[0])},{a1[1]}" pathLength="1" '
               f'class="draw" stroke="{strong}" stroke-width="3" stroke-linecap="round"/>')
    css += (".draw{stroke-dasharray:1 2;stroke-dashoffset:0;animation:draw 8s ease-in-out infinite}"
            "@keyframes draw{0%,45%{stroke-dashoffset:0;opacity:1}52%{stroke-dashoffset:0;opacity:0}"
            "53%,58%{stroke-dashoffset:1;opacity:1}90%,100%{stroke-dashoffset:0;opacity:1}}"
            ".hd{animation:hd 8s ease-in-out infinite}"
            "@keyframes hd{0%,45%{opacity:1}52%,88%{opacity:0}97%,100%{opacity:1}}")
    still += ".draw{stroke-dashoffset:0}"  # fully drawn when motion is off
    for px, py in (a0, a1):
        out.append(f'<rect x="{px - 6}" y="{py - 6}" width="12" height="12" rx="2" fill="{c["tile"]}" stroke="{strong}" stroke-width="2"/>')

    desc = (f'{h["name"]}, {h["role"]}. {h["status"]}. {h["intro"]} '
            f'{" · ".join(t for _, t in h["meta"])}. '
            + " ".join(f"{b_} {l_}." for b_, l_, _, _ in h["stats"])
            + f' Toolkit: {", ".join(h["toolkit"])}.')
    return doc(WD, HT, h["name"], desc, "\n".join(out), "".join(defs), css, still)


# ================================================================ sections
SECTIONS = [  # slug, number, title, subtitle, accent
    ("work", "01", "Selected work", "Games and storybooks I designed and built", "orange"),
    ("more", "02", "More projects", "Storybooks, flipbooks and mini games", "blue"),
    ("experience", "03", "Experience", "Where I've worked and studied", "green"),
    ("skills", "04", "Skills", "What I bring to a project", "violet"),
    ("contact", "05", "Contact", "", "pink"),
]


def section(c, num, title, sub, acc):
    WD, HT = 1200, 96
    strong = c["acc"][acc][1]
    out = [T(0, 58, num, "s", 44, strong)]
    nx = W("s", num, 44) + 16
    out.append(T(nx, 58, title, "b", 38, c["ink"], ls=-0.8))
    end = nx + W("b", title, 38, -0.8)
    if sub:
        fits("r", sub, 19, WD - end - 48, 0, "section subtitle")
        out.append(T(WD, 58, sub, "r", 19, c["muted"], anchor="end"))
    out.append(f'<path d="M0,86 H{WD}" stroke="{c["line"]}" stroke-width="2"/>')
    out.append(f'<path d="M0,86 H72" stroke="{strong}" stroke-width="3" stroke-linecap="round"/>')
    return doc(WD, HT, f"{num} · {title}", sub or title, "\n".join(out))


# ================================================================== cards
PROJECTS = [
    dict(slug="crown-quest", title="Zippy's Crown Quest", kind="Maths adventure", acc="orange",
         url="https://crown-quest-ten.vercel.app", repo="crown-quest",
         desc="Class 8 linear equations as a 25-minute voiced adventure. Balance the crowns and don't wake Grumble.",
         tags=["JavaScript", "Web Audio", "PWA"]),
    dict(slug="cannon-quest", title="Cannon Quest", kind="Algebra game", acc="blue",
         url="https://cannon-quest.vercel.app", repo="cannon-quest",
         desc="Load operation orbs into the cannon and fire to free x from its cage, with a guided tutorial.",
         tags=["JavaScript", "GSAP", "i18n"]),
    dict(slug="uttarakhand-riders", title="Uttarakhand Riders", kind="3D racing game", acc="green",
         url="https://bike-game-gamma.vercel.app", repo="bike-game",
         desc="A 3D superbike race from Ramnagar past Corbett and the Kosi river, up to Ranikhet.",
         tags=["Three.js", "JavaScript", "PWA"]),
    dict(slug="the-best-deal", title="The Best Deal", kind="Story game", acc="pink",
         url="https://profit-and-discount-game.vercel.app", repo="profit-and-discount-game",
         desc="A voiced story game about profit and discount, playable in six Indian languages.",
         tags=["JavaScript", "i18n", "Voice-over"]),
    dict(slug="distance-formula", title="Distance Formula", kind="Maths lesson game", acc="blue",
         url="https://distance-formula.vercel.app", repo="distance-formula",
         desc="A whole lesson as one game: Swifty the bird helps you plot points and close the triangle.",
         tags=["JavaScript", "SVG", "Web Audio"]),
    dict(slug="power-up-bots", title="Power Up, Bots!", kind="3D picture book", acc="violet",
         url="https://powerupp-bots.vercel.app", repo="powerupp-bots",
         desc="A maths picture book that opens like a hardcover, with a laser game about equal halves.",
         tags=["CSS 3D", "JavaScript", "Voice-over"]),
    dict(slug="fish-rescue", title="The Great Fish Rescue", kind="3D storybook", acc="orange",
         url="https://fishrescue.vercel.app", repo="fishrescue",
         desc="A storybook set in the desert, with colour-sorting and counting games inside its pages.",
         tags=["CSS 3D", "JavaScript", "Web Audio"]),
    dict(slug="byte-saves-the-day", title="Byte Saves the Day", kind="3D storybook", acc="green",
         url="https://byte-save.vercel.app", repo="byte-save",
         desc="A hardcover storybook with two games inside. Each one turns the page when you finish.",
         tags=["CSS 3D", "JavaScript", "Web Audio"]),
]


def card(c, p):
    WD, HT = 600, 524
    soft, strong = c["acc"][p["acc"]]
    out = [tile(0, 0, WD, HT, c["tile"], c["line"], 24)]
    d, b = picture(14, 14, 572, 286, 16, p["slug"], "art", c["ink"])
    out.append(b)
    kw = W("m", p["kind"], 15) + 28
    out.append(f'<rect x="28" y="28" width="{f1(kw)}" height="32" rx="16" fill="#FFFFFF" fill-opacity=".94"/>')
    out.append(T(42, 49, p["kind"], "m", 15, "#17181C"))
    fits("b", p["title"], 30, WD - 60, -0.5, "card title")
    out.append(T(30, 354, p["title"], "b", 30, c["ink"], ls=-0.5))
    for k, ln in enumerate(wrap("r", p["desc"], 20, WD - 60, 2, f"card {p['slug']}")):
        out.append(T(30, 392 + k * 29, ln, "r", 20, c["muted"]))
    cx = 30
    for t in p["tags"]:
        s, w = chip(cx, 458, t, soft, strong, 16, 36, 14)
        out.append(s)
        cx += w + 8
    play = "Play ↗"
    if cx + 20 > WD - 30 - W("b", play, 19):
        raise SystemExit(f"card {p['slug']}: tags run into the Play link")
    out.append(T(WD - 30, 482, play, "b", 19, strong, anchor="end"))
    alt = f'{p["title"]}, {p["kind"].lower()}. {p["desc"]} Built with {", ".join(p["tags"])}.'
    return doc(WD, HT, p["title"], alt, "\n".join(out), d)


# ========================================================== more projects
MORE = [
    dict(slug="royal-bloom-fest", title="The Royal Bloom Fest", kind="3D storybook", icon="flower", acc="pink",
         desc="A palace festival story with a heavier-or-lighter weighing game.",
         live="https://bloom-fest-tawny.vercel.app", repo="bloom-fest-"),
    dict(slug="saving-the-parade", title="Saving the Parade", kind="3D storybook", icon="flag", acc="orange",
         desc="A story with an equal-parts game bound in after page three.",
         live="https://saving-the-parade.vercel.app", repo="saving-the-parade"),
    dict(slug="palace-turns-25", title="The Palace Turns 25", kind="Video storybook", icon="castle", acc="violet",
         desc="Six story clips, then a party page full of tappable hotspots.",
         live="https://palace-turn-24.vercel.app", repo="palace-turn-24"),
    dict(slug="kabir-and-gogo", title="Kabir & Gogo", kind="Flipbook", icon="book", acc="blue",
         desc="A hardcover flipbook with peel-over video pages.",
         live="https://kabir-and-gogo.vercel.app", repo="kabir-and-gogo"),
    dict(slug="kabir-lost-princess", title="Kabir and the Lost Princess", kind="3D video storybook", icon="crown", acc="green",
         desc="A 3D video storybook built on the same flipbook engine.",
         live="https://the-kabir-and-lost-princess.vercel.app", repo="the-kabir-and-lost-princess"),
    dict(slug="heavy-and-light", title="Heavy and Light", kind="Mini game", icon="kettle", acc="orange",
         desc="Eight rounds on a working balance scale, up to dog vs elephant.",
         live="https://heavy-and-light-game.vercel.app", repo="heavy-and-light-game-"),
    dict(slug="coordinate-geometry", title="Co-ordinate Geometry", kind="Mini game", icon="plane", acc="blue",
         desc="Fly aircraft across an ocean chart, then name the axes and quadrants.",
         live="https://co-ordinate-geometry.vercel.app", repo="Co-Ordinate-Geometry"),
    dict(slug="fancy-dress", title="The Fancy Dress Competition", kind="Storybook", icon="mask", acc="pink",
         desc="A story with two games inside: Heavy & Light and How Many Blocks?",
         live=None, repo="fancy-dress-1-new-"),
    dict(slug="fancy-dress-2", title="Fancy Dress 2: Balancing Act", kind="Learning game", icon="scale", acc="violet",
         desc="A Unity learning game rebuilt in plain HTML and JavaScript.",
         live=None, repo="fancy-dress-2"),
]


def mini(c, m):
    WD, HT = 400, 236
    soft, strong = c["acc"][m["acc"]]
    out = [tile(0, 0, WD, HT, c["tile"], c["line"], 22),
           f'<circle cx="50" cy="52" r="28" fill="{soft}"/>', at(50, 52, icon(m["icon"], strong, 2.2)),
           T(92, 58, m["kind"], "m", 16, strong)]
    fits("b", m["title"], 24, WD - 48, -0.4, "more-project title")
    out.append(T(24, 126, m["title"], "b", 24, c["ink"], ls=-0.4))
    for k, ln in enumerate(wrap("r", m["desc"], 18, WD - 48, 2, f"more-project {m['slug']}")):
        out.append(T(24, 160 + k * 26, ln, "r", 18, c["muted"]))
    out.append(T(WD - 24, 214, "Play \u2197" if m["live"] else "Source \u2197", "b", 17, strong, anchor="end"))
    return doc(WD, HT, m["title"], f'{m["title"]}, {m["kind"].lower()}. {m["desc"]}', "\n".join(out))


FOOTER = dict(left="Thanks for stopping by.", right="Designed and built by Aniket Chauhan \u00b7 Delhi, 2026")


def footer(c):
    WD, HT = 1200, 112
    out = [f'<path d="M0,2 H{WD}" stroke="{c["line"]}" stroke-width="2"/>',
           T(0, 72, FOOTER["left"], "s", 38, c["ink"])]
    x = W("s", FOOTER["left"], 38) + 22
    for i, k in enumerate(("orange", "blue", "green", "violet", "pink")):
        out.append(f'<circle cx="{f1(x + i * 16)}" cy="60" r="5" fill="{c["acc"][k][1]}"/>')
    out.append(T(WD, 70, FOOTER["right"], "r", 18, c["muted"], anchor="end"))
    return doc(WD, HT, "Footer", f'{FOOTER["left"]} {FOOTER["right"]}', "\n".join(out))


# ============================================================= experience
EXPERIENCE = [  # dates, role, place, accent, badge
    ("2023 – 2026", "BA English Language & Literature", "Delhi University", "green", "Education"),
    ("Jun 2024 – Apr 2025", "Graphic Designer", "CCIE Hub, Delhi", "blue", None),
    ("May 2025 – Nov 2025", "Graphic Designer", "ConveGenius.AI, Noida", "violet", None),
    ("Nov 2025 – present", "AI Content Designer (UI/UX)", "ConveGenius.AI, Noida", "orange", "Now"),
]


def experience(c):
    WD, HT, g = 1200, 266, 16
    col = (WD - 3 * g) / 4
    out = [f'<path d="M14,22 H{WD - 14}" stroke="{c["line"]}" stroke-width="2" stroke-linecap="round"/>']
    for i, (dates, role, place, acc, badge) in enumerate(EXPERIENCE):
        x = i * (col + g)
        soft, strong = c["acc"][acc]
        now = badge == "Now"
        if now:
            out.append(pulse_dot(x + 28, 22, 8, strong))
        else:
            out.append(f'<circle cx="{f1(x + 28)}" cy="22" r="7" fill="{c["tile"]}" stroke="{strong}" stroke-width="3"/>')
        y = 54
        out.append(tile(x, y, col, 210, soft if now else c["tile"], None if now else c["line"]))
        out.append(T(x + 24, y + 40, dates, "m", 15, strong))
        if badge:
            bw = W("m", badge, 13) + 22
            out.append(f'<rect x="{f1(x + col - 20 - bw)}" y="{y + 20}" width="{f1(bw)}" height="28" rx="14" '
                       f'fill="{strong if now else c["chip"]}"/>')
            out.append(T(x + col - 20 - bw / 2, y + 39, badge, "m", 13, c["tile"] if now else c["muted"], anchor="middle"))
            fits("m", dates, 15, col - 48 - bw - 10, 0, "experience dates")
        for k, ln in enumerate(wrap("b", role, 22, col - 48, 2, "experience role")):
            out.append(T(x + 24, y + 86 + k * 29, ln, "b", 22, c["ink"]))
        fits("r", place, 17, col - 48, 0, "experience place")
        out.append(T(x + 24, y + 178, place, "r", 17, c["muted"]))
    desc = "; ".join(f"{r}, {p}, {d}" for d, r, p, _, _ in EXPERIENCE) + "."
    return doc(WD, HT, "Experience", desc, "\n".join(out))


# ================================================================= skills
SKILLS = [
    ("Design", "orange", "pen", ["UI/UX design", "Graphic design", "Design thinking", "Visual storytelling", "Brand communication"]),
    ("Development", "blue", "code", ["HTML & CSS", "JavaScript", "Three.js & CSS 3D", "GSAP & Canvas", "Web Audio & PWAs"]),
    ("Content", "green", "spark", ["Learning game design", "AI-assisted visuals", "Social media creatives", "Campaign graphics", "Voice & localisation"]),
    ("Tools", "violet", "grid", ["VS Code", "Git & GitHub", "Vercel", "Claude Code", "ChatGPT"]),
]


def skills(c):
    WD, HT, g = 1200, 340, 16
    col = (WD - 3 * g) / 4
    out = []
    for i, (title, acc, ic, items) in enumerate(SKILLS):
        x = i * (col + g)
        soft, strong = c["acc"][acc]
        out.append(tile(x, 0, col, HT, soft, None))
        out.append(f'<circle cx="{f1(x + 52)}" cy="56" r="26" fill="{c["tile"]}"/>')
        out.append(at(x + 52, 56, icon(ic, strong, 2.2)))
        out.append(T(x + 28, 130, title, "b", 25, c["ink"], ls=-0.3))
        for k, it in enumerate(items):
            fits("r", it, 18, col - 64, 0, "skill")
            out.append(f'<circle cx="{f1(x + 32)}" cy="{168 + k * 31 - 6}" r="3" fill="{strong}"/>')
            out.append(T(x + 46, 168 + k * 31, it, "r", 18, c["muted"]))
    desc = "; ".join(f"{t}: {', '.join(its)}" for t, _, _, its in SKILLS) + "."
    return doc(WD, HT, "Skills", desc, "\n".join(out))


# ================================================================ contact
CONTACT = dict(eyebrow="GET IN TOUCH", line1="Have an idea in mind?", line2="Let's build it together.",
               note="Portfolio, LinkedIn and email are just below.")
BUTTONS = [  # slug, label, icon, primary
    ("portfolio", "View portfolio", "globe", True),
    ("linkedin", "LinkedIn", "person", False),
    ("email", "Email me", "mail", False),
]


def contact(c):
    WD, HT = 1200, 256
    k = CONTACT
    A = c["acc"]
    defs = f'<clipPath id="cc"><rect x="1" y="1" width="{WD - 2}" height="{HT - 2}" rx="24"/></clipPath>'
    out = [tile(0, 0, WD, HT, c["tile"], None, 24),
           '<g clip-path="url(#cc)">'
           f'<circle cx="1090" cy="40" r="150" fill="{A["orange"][0]}" class="dr" style="animation-duration:11s"/>'
           f'<circle cx="1170" cy="230" r="120" fill="{A["blue"][0]}" class="dr" style="animation-duration:9s;animation-delay:-3s"/>'
           f'<circle cx="960" cy="250" r="96" fill="{A["violet"][0]}" class="dr" style="animation-duration:13s;animation-delay:-6s"/>'
           f'<circle cx="1010" cy="118" r="54" fill="{A["green"][0]}" class="dr" style="animation-duration:8s;animation-delay:-2s"/>'
           "</g>",
           tile(0, 0, WD, HT, "none", c["line"], 24)]
    out.append(T(52, 66, k["eyebrow"], "m", 15, A["pink"][1], ls=2))
    fits("b", k["line1"], 50, 780, -1.2, "contact")
    out.append(T(50, 128, k["line1"], "b", 50, c["ink"], ls=-1.2))
    fits("s", k["line2"], 52, 780, 0, "contact")
    out.append(T(52, 182, k["line2"], "s", 52, A["orange"][1]))
    out.append(T(52, 222, k["note"], "r", 19, c["muted"]))
    css = ".dr{animation:dr 10s ease-in-out infinite alternate}@keyframes dr{from{transform:translate(0,0)}to{transform:translate(-16px,12px)}}"
    return doc(WD, HT, "Contact", f'{k["line1"]} {k["line2"]} {k["note"]}', "\n".join(out), defs, css)


def button(c, label, ic, primary):
    H, size = 64, 20
    w = round(28 + 24 + 12 + W("b", label, size) + 10 + 14 + 28)
    bg, fg = (c["ink"], c["tile"]) if primary else (c["tile"], c["ink"])
    out = [tile(0, 0, w, H, bg, None if primary else c["line"], 32),
           at(28 + 12, H / 2, icon(ic, fg, 2)),
           T(28 + 24 + 12, H / 2 + size * 0.36, label, "b", size, fg)]
    ax = w - 28 - 10
    out.append(f'<path d="M{ax - 4},{H / 2 + 5} L{ax + 6},{H / 2 - 5} M{ax - 2},{H / 2 - 5} H{ax + 6} V{H / 2 + 3}" '
               f'stroke="{fg}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')
    return doc(w, H, label, label, "\n".join(out))


# =================================================================== main
def main():
    files = {}
    for theme, c in THEMES.items():
        files[f"hero-{theme}.svg"] = hero(c)
        for slug, num, title, sub, acc in SECTIONS:
            files[f"sections/{slug}-{theme}.svg"] = section(c, num, title, sub, acc)
        for p in PROJECTS:
            files[f"cards/{p['slug']}-{theme}.svg"] = card(c, p)
        files[f"experience-{theme}.svg"] = experience(c)
        files[f"skills-{theme}.svg"] = skills(c)
        files[f"contact-{theme}.svg"] = contact(c)
        files[f"footer-{theme}.svg"] = footer(c)
        for m in MORE:
            files[f"more/{m['slug']}-{theme}.svg"] = mini(c, m)
        for slug, label, ic, primary in BUTTONS:
            files[f"buttons/{slug}-{theme}.svg"] = button(c, label, ic, primary)
    import xml.dom.minidom
    total = 0
    for rel, svg in files.items():
        xml.dom.minidom.parseString(svg.encode("utf-8"))  # fail on broken markup
        path = os.path.join(ASSETS, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
        total += len(svg.encode("utf-8"))
    print(f"{len(files)} files, {total / 1024:.0f} KB")


if __name__ == "__main__":
    main()
