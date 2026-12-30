#!/usr/bin/env python3
"""Draw the animated SVGs used in the profile README.

    python scripts/render.py hero --photo avatar.png --out assets
    python scripts/render.py pipeline --out assets
    python scripts/render.py activity --user <login> --out dist   # needs GITHUB_TOKEN

Every SVG is self-contained (fonts and photo are embedded), animates with CSS only,
and stands still for visitors who prefer reduced motion.
"""
import argparse
import base64
import io
import json
import os
import random
import urllib.request
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

# ---------------------------------------------------------------- content
NAME = "Sepehr Maadani"
ROLE = "DevOps & Platform Engineer"
PLACE = "Finland"
TYPED = [
    "Kubernetes platforms with Argo CD",
    "Terraform, Ansible and Bicep",
    "AWS, Azure and Hetzner Cloud",
    "Signed images, checked by policy",
    "Metrics, logs and traces in Grafana",
]
STAGES = [
    ("Build", ["GitHub Actions", "GitLab CI", "Azure DevOps", "Docker", "Harbor"]),
    ("Secure", ["Cosign", "SonarQube", "Kyverno", "OPA", "External Secrets"]),
    ("Provision", ["Terraform", "Ansible", "Bicep", "AWS, Azure", "Hetzner Cloud"]),
    ("Deliver", ["Argo CD", "FluxCD", "Helm", "Traefik", "Cloudflare"]),
    ("Run", ["Kubernetes, K3s", "EKS, ECS, AKS", "Cilium", "PostgreSQL", "Kafka, Redis"]),
    ("Observe", ["Prometheus", "Grafana", "Loki, Mimir", "Tempo, OTel", "ELK"]),
]

# ---------------------------------------------------------------- palette
BG = "#040a07"
RAMP = [(6, 28, 17), (13, 110, 58), (43, 214, 116), (214, 255, 228)]  # dark -> highlight
GREEN, SOFT, MUTED, HEAD = "#3dff8b", "#c9f7d9", "#6fae88", "#effff4"

BITS = "01"  # rain.woff2 holds these two digits, drawn to fill a square cell
FONTS = Path(__file__).parent / "fonts"


def b64(data):
    return base64.b64encode(data).decode()


def face(family, file, weight=400):
    data = b64((FONTS / file).read_bytes())
    return (f"@font-face{{font-family:{family};font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


def base_css():
    return (
        face("Rain", "rain.woff2")
        + face("Mono", "martian-mono-400.woff2", 400)
        + face("Mono", "martian-mono-700.woff2", 700)
        + "text{white-space:pre}.r{font-family:Rain,monospace}"
        ".m{font-family:Mono,ui-monospace,monospace}.b{font-weight:700}"
    )


STILL = ("@media (prefers-reduced-motion:reduce)"
         "{*{animation:none!important}.live{display:none}}")


def ramp(t):
    t = max(0.0, min(1.0, t)) * (len(RAMP) - 1)
    i = min(int(t), len(RAMP) - 2)
    f = t - i
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * f) for a, b in zip(RAMP[i], RAMP[i + 1]))


def svg(w, h, label, css, body, defs=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{escape(label)}"><title>{escape(label)}</title>'
        f"<style>{base_css()}{css}{STILL}</style><defs>"
        f'<clipPath id="card"><rect width="{w}" height="{h}" rx="14"/></clipPath>{defs}</defs>'
        f'<g clip-path="url(#card)"><rect width="{w}" height="{h}" fill="{BG}"/>{body}</g></svg>\n'
    )


# ---------------------------------------------------------------- loose rain behind the text
def rain(rng, x0, x1, h, size, opacity, gap=1.0):
    """Falling columns. Each one steps cell by cell, the way a terminal would draw it."""
    out, css, n = [], [], 0
    x = x0
    while x < x1:
        length = rng.randint(7, 20)
        travel = h + (length + 2) * size
        steps = round(travel / size)
        dur = round(steps * rng.uniform(0.07, 0.17), 2)
        delay = round(-rng.uniform(0, dur), 2)
        ys = " ".join(str(-(length - i) * size) for i in range(length))
        chars = "".join(rng.choice(BITS) for _ in range(length))
        xs = " ".join([f"{x:g}"] * length)
        out.append(
            f'<g class="live c{n}" opacity="{opacity * rng.uniform(.55, 1):.2f}">'
            f'<text class="r" font-size="{size}" x="{xs}" y="{ys}" fill="url(#tail)">{chars}</text>'
            f'<text class="r" font-size="{size}" x="{x:g}" y="0" fill="{HEAD}">{rng.choice(BITS)}</text></g>')
        css.append(f".c{n}{{animation:f{n} {dur}s steps({steps}) {delay}s infinite}}"
                   f"@keyframes f{n}{{to{{transform:translateY({steps * size}px)}}}}")
        n += 1
        x += size * gap
    return "".join(out), "".join(css)


TAIL = (f'<linearGradient id="tail" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{GREEN}" '
        f'stop-opacity="0"/><stop offset="1" stop-color="{GREEN}"/></linearGradient>')


# ---------------------------------------------------------------- portrait
def prepare(photo, cells):
    """Photo -> (cells x cells luminance grid, 400px luminance image), both 0..1."""
    import cv2
    import numpy as np
    from PIL import Image, ImageOps

    im = ImageOps.exif_transpose(Image.open(photo)).convert("RGBA")
    cut_out = im.getchannel("A").getextrema()[0] < 40  # background already removed
    im = ImageOps.fit(im, (1024, 1024), Image.LANCZOS)
    alpha = np.array(im.getchannel("A"), np.float32) / 255
    flat = Image.new("RGBA", im.size, (0, 0, 0, 255))
    flat.alpha_composite(im)
    rgb = np.array(flat.convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    # Where is the person? Find the face, then separate them from the background.
    faces = cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    ).detectMultiScale(gray, 1.08, 6, minSize=(90, 90))
    if len(faces):
        x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
        # Zoom so the head fills the frame, without ever leaving the photo.
        side = int(min(1024, h * 1.8))
        cx, cy = x + w // 2, y + int(h * .56)
        left = int(np.clip(cx - side // 2, 0, 1024 - side))
        top = int(np.clip(cy - side // 2, 0, 1024 - side))
        alpha = cv2.resize(alpha[top:top + side, left:left + side], (512, 512), interpolation=cv2.INTER_AREA)
        crop = rgb[top:top + side, left:left + side]
        rgb = cv2.resize(crop, (512, 512), interpolation=cv2.INTER_AREA)
        s = 512 / side
        x, y, w, h = [int(v) for v in ((x - left) * s, (y - top) * s, w * s, h * s)]
    else:
        x = y = w = h = 0
        rgb = cv2.resize(rgb, (512, 512), interpolation=cv2.INTER_AREA)
        alpha = cv2.resize(alpha, (512, 512), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)

    keep = np.ones((512, 512), np.float32)
    if cut_out:
        keep = alpha
    elif len(faces):
        mask = np.full((512, 512), cv2.GC_PR_BGD, np.uint8)
        cv2.rectangle(mask, (0, 0), (511, max(y - int(h * .5), 2)), cv2.GC_BGD, -1)
        cv2.ellipse(mask, (x + w // 2, y + h // 2), (int(w * .72), int(h * .9)), 0, 0, 360, cv2.GC_PR_FGD, -1)
        cv2.rectangle(mask, (max(x - w // 2, 0), min(y + int(h * 1.35), 511)),
                      (min(x + w + w // 2, 511), 511), cv2.GC_PR_FGD, -1)
        cv2.ellipse(mask, (x + w // 2, y + h // 2), (int(w * .36), int(h * .46)), 0, 0, 360, cv2.GC_FGD, -1)
        cv2.setRNGSeed(7)
        cv2.grabCut(rgb, mask, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
        fg = np.isin(mask, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.float32)
        if .12 < fg.mean() < .9:  # otherwise the split failed: keep the whole photo
            keep = .16 + .84 * cv2.GaussianBlur(fg, (0, 0), 5)

    # Local contrast, then stretch the tones of the face (or of the whole photo) to full range.
    # Side light is evened out first: a face half in shadow loses an eye once it is only 66 cells wide.
    lum = cv2.bilateralFilter(gray, 7, 22, 5).astype(np.float32) + 6
    light = cv2.GaussianBlur(lum * keep, (0, 0), 42) / (cv2.GaussianBlur(keep, (0, 0), 42) + 1e-3)
    lum = np.clip(lum * (128 / np.maximum(light, 12)) ** .75, 0, 255).astype(np.uint8)
    lum = cv2.createCLAHE(1.6, (4, 4)).apply(lum).astype(np.float32)
    zone = keep > .6
    if w:
        oval = np.zeros((512, 512), np.uint8)
        cv2.ellipse(oval, (x + w // 2, y + int(h * .54)), (int(w * .4), int(h * .5)), 0, 0, 360, 1, -1)
        zone = oval > 0
    lo, hi = np.percentile(lum[zone], (4, 97))
    lum = np.clip((lum - lo) / max(hi - lo, 1), -.25, 1.15)
    lum += .55 * (lum - cv2.GaussianBlur(lum, (0, 0), 14)) + .8 * (lum - cv2.GaussianBlur(lum, (0, 0), 4))
    # Clothes darker than the face still need to read as a body.
    body = gray.astype(np.float32) / 255
    sharp = np.clip(np.maximum(lum, .10 + .9 * body ** .8 * .55), 0, 1)
    sharp = sharp * .35 + .65 * sharp * sharp * (3 - 2 * sharp)  # deepen eyes, brows and mouth
    sharp = sharp * keep + .07 * (1 - keep)  # faint code keeps running where nobody stands

    # Dissolve the edges into the rain.
    yy, xx = np.mgrid[0:512, 0:512] / 511.0
    d = np.maximum(np.abs(xx - .5), np.abs(yy - .5) * .96) * 2
    sharp *= np.clip((1.0 - d) / .26, 0, 1) ** 1.3

    grid = cv2.resize(sharp.astype(np.float32), (cells, cells), interpolation=cv2.INTER_AREA)
    small = cv2.resize(sharp.astype(np.float32), (400, 400), interpolation=cv2.INTER_AREA)
    return grid, small


def portrait(rng, grid, small, cell, ox, oy):
    """The photo redrawn in glyphs, uncovered over and over by rain passing in front of it."""
    import numpy as np
    from PIL import Image

    n = grid.shape[0]
    size = n * cell

    # 1. A faint green print of the photo keeps the likeness readable between the glyphs.
    lut = np.array([[int(ramp(i / 255 * .8)[k:k + 2], 16) for k in (1, 3, 5)] for i in range(256)], np.uint8)
    bg = np.array([int(BG[k:k + 2], 16) for k in (1, 3, 5)], np.float32)
    a = np.clip(small * 3, 0, 1)[..., None]
    print_ = lut[(small * 255).astype(np.uint8)] * a + bg * (1 - a)
    buf = io.BytesIO()
    Image.fromarray(print_.astype(np.uint8)).save(buf, "JPEG", quality=70)
    out = [f'<image x="{ox}" y="{oy}" width="{size}" height="{size}" opacity=".85" '
           f'href="data:image/jpeg;base64,{b64(buf.getvalue())}"/>']

    # 2. One glyph per cell, brightness quantised to a few inks.
    levels = 11
    chars = [[rng.choice(BITS) for _ in range(n)] for _ in range(n)]
    noise = np.array([[rng.uniform(-.7, .7) for _ in range(n)] for _ in range(n)])  # frays the frame edge
    ink = np.clip(np.round(grid ** .95 * levels + noise * (grid < .14)), 0, levels).astype(int)
    for lv in range(1, levels + 1):
        rows = []
        for r in range(n):
            line = "".join(chars[r][c] if ink[r, c] == lv else " " for c in range(n)).rstrip()
            if line:
                rows.append(f'<text x="{ox}" y="{oy + (r + 1) * cell - 1}">{line}</text>')
        out.append(f'<g class="r" font-size="{cell}" fill="{ramp(.04 + .96 * lv / levels)}">{"".join(rows)}</g>')

    # 3. Rain. A background-coloured veil sits over each column; the drop is the clear gap in it.
    period = size + 14 * cell
    css, veils, heads = [], [], []
    steps = period // cell
    css.append(f".v,.h{{animation:drop 6s steps({steps}) infinite}}"
               f"@keyframes drop{{to{{transform:translateY({period}px)}}}}")
    for c in range(n):
        x = ox + c * cell
        dur = rng.uniform(4.2, 9.5)
        start = -rng.uniform(0, dur)
        style = f'style="animation-duration:{dur:.2f}s;animation-delay:{start:.2f}s"'
        veils.append(f'<rect class="v" x="{x}" y="{oy - period}" width="{cell + .3}" '
                     f'height="{period * 2}" fill="url(#veil)" {style}/>')
        if c % 3 == 0 and 3 < c < n - 4:
            marks = "".join(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" fill="{BG}"/>'
                f'<text class="r" font-size="{cell}" x="{x}" y="{y + cell - 1}" fill="{HEAD}">{rng.choice(BITS)}</text>'
                for y in (oy - cell, oy - cell - period))
            heads.append(f'<g class="h live" {style}>{marks}</g>')
    defs = (
        f'<linearGradient id="veil" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="{oy}" y2="{oy + period}" '
        f'spreadMethod="repeat"><stop offset="0" stop-color="{BG}" stop-opacity=".46"/>'
        f'<stop offset=".45" stop-color="{BG}" stop-opacity=".4"/>'
        f'<stop offset="1" stop-color="{BG}" stop-opacity="0"/></linearGradient>'
        f'<clipPath id="ph"><rect x="{ox}" y="{oy}" width="{size}" height="{size}"/></clipPath>'
        # heads fade out near the frame edge so no hard border shows
        f'<radialGradient id="edge"><stop offset=".62" stop-color="#fff"/><stop offset="1" stop-color="#000"/>'
        f'</radialGradient><mask id="soft" maskUnits="userSpaceOnUse" x="{ox}" y="{oy}" width="{size}" height="{size}">'
        f'<rect x="{ox}" y="{oy}" width="{size}" height="{size}" fill="url(#edge)"/></mask>')
    out.append(f'<g class="live" clip-path="url(#ph)">{"".join(veils)}</g>'
               f'<g mask="url(#soft)" opacity=".9">{"".join(heads)}</g>')
    return "".join(out), "".join(css), defs


# ---------------------------------------------------------------- text blocks
ADV = 0.70  # Martian Mono advance width, in em


def decode(rng, text, x, y, size):
    """Letters resolve out of rain glyphs, once, on load."""
    adv, out = size * ADV, []
    css = ("@keyframes in{0%,99%{opacity:0}to{opacity:1}}@keyframes out{0%,99%{opacity:1}to{opacity:0}}"
           "@keyframes blip{0%{opacity:0}1%,99%{opacity:1}to{opacity:0}}")
    for i, ch in enumerate(text):
        if ch == " ":
            continue
        t = .5 + i * .09 + rng.uniform(0, .35)
        gx = x + i * adv
        out.append(f'<text class="m b" x="{gx:.1f}" y="{y}" font-size="{size}" fill="{HEAD}" '
                   f'style="animation:in {t:.2f}s both">{escape(ch)}</text>')
        for k in range(3):
            out.append(f'<text class="r" opacity="0" x="{gx:.1f}" y="{y}" font-size="{size * .7:.0f}" fill="{GREEN}" '
                       f'style="animation:blip {t / 3:.2f}s {t / 3 * k:.2f}s">{rng.choice(BITS)}</text>')
    return "".join(out), css


def typed(x, y, w, size):
    """A prompt that types each line, waits, deletes it and moves on."""
    adv, slot, total = size * ADV, 4.6, 4.6 * len(TYPED)
    h = size * 2.5
    tx, base = x + 18 + adv * 2, y + h / 2 + size * .36
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#071a10" stroke="#14532f"/>',
           f'<text class="m b" x="{x + 18}" y="{base:.1f}" font-size="{size}" fill="{GREEN}">$</text>',
           '<g clip-path="url(#prompt)">']
    css = ["@keyframes blink{50%{opacity:0}}.cur{animation:blink 1s step-end infinite}"]
    for i, line in enumerate(TYPED):
        n = len(line)
        a = i * 100 / len(TYPED)
        p = lambda s: f"{a + s / total * 100:.3f}%"
        end = p(slot)
        hide0 = "" if i == 0 else f"0%,{a - .001:.3f}%{{opacity:0}}"
        hide1 = "" if i == len(TYPED) - 1 else f"{a + slot / total * 100 + .001:.3f}%,to{{opacity:0}}"
        css.append(
            f".l{i}{{animation:l{i} {total}s step-end infinite}}"
            f"@keyframes l{i}{{{hide0}{p(0)},{end}{{opacity:1}}{hide1}}}"
            f".k{i}{{animation:k{i} {total}s infinite}}"
            f"@keyframes k{i}{{0%{{transform:none}}{p(.15)}{{transform:none;animation-timing-function:steps({n})}}"
            f"{p(.15 + n * .045)}{{transform:translateX({n * adv:.1f}px);animation-timing-function:step-end}}"
            f"{p(slot - .55)}{{transform:translateX({n * adv:.1f}px);animation-timing-function:steps({n})}}"
            f"{p(slot - .1)},to{{transform:none}}}}")
        out.append(
            f'<g class="l{i}" opacity="{int(i == 0)}">'
            f'<text class="m" x="{tx:.1f}" y="{base:.1f}" font-size="{size}" fill="{SOFT}">{escape(line)}</text>'
            f'<g class="k{i} live"><rect x="{tx:.1f}" y="{y + 1}" width="{w}" height="{h - 2}" fill="#071a10"/>'
            f'<rect class="cur" x="{tx + 1:.1f}" y="{y + h * .25:.1f}" width="{adv * .8:.1f}" height="{h * .5:.1f}" '
            f'fill="{GREEN}"/></g></g>')
    out.append("</g>")
    defs = f'<clipPath id="prompt"><rect x="{x + 1}" y="{y + 1}" width="{w - 2}" height="{h - 2}" rx="5"/></clipPath>'
    return "".join(out), "".join(css), defs


def hero(photo, out):
    cells, cell = 66, 8
    grid, small = prepare(photo, cells)
    label = f"{NAME}, {ROLE}, {PLACE}. Portrait drawn in falling green code."
    for name, (w, h) in {"hero": (1200, 540), "hero-mobile": (600, 800)}.items():
        rng = random.Random(77)
        wide = name == "hero"
        ox, oy = (14, 6) if wide else (36, 10)
        face_, css1, d1 = portrait(rng, grid, small, cell, ox, oy)
        back, css2 = rain(rng, 0, w, h, 16, .30 if wide else .26, 1.5)
        if wide:
            tx, ty, big, mid, sm, box = 572, 214, 58, 24, 18, 560
        else:
            tx, ty, big, mid, sm, box = 36, 602, 50, 23, 17, 528
        nm, css3 = decode(rng, NAME, tx - 3, ty, big)
        line2 = (f'<text class="m" x="{tx}" y="{ty + big * .95:.0f}" font-size="{mid}" fill="{GREEN}">{escape(ROLE)}</text>'
                 f'<text class="m" x="{tx}" y="{ty + big * .95 + mid * 1.7:.0f}" font-size="{sm}" fill="{MUTED}">{PLACE}</text>')
        prompt, css4, d4 = typed(tx, round(ty + big * .95 + mid * 1.7 + 30), box, 17 if wide else 16)
        # A soft clearing keeps the words readable over the rain.
        clear = (f'<rect x="{ox}" y="{oy}" width="{cells * cell}" height="{cells * cell}" fill="url(#clr)"/>'
                 f'<rect x="{tx - 60}" y="{ty - 120}" width="{box + 120}" height="{330 if wide else 320}" fill="url(#clr)"/>')
        defs = (TAIL + d1 + d4 + f'<radialGradient id="clr"><stop offset=".55" stop-color="{BG}" stop-opacity=".9"/>'
                f'<stop offset="1" stop-color="{BG}" stop-opacity="0"/></radialGradient>')
        (out / f"{name}.svg").write_text(
            svg(w, h, label, css1 + css2 + css3 + css4, back + clear + face_ + nm + line2 + prompt, defs), "utf-8")


# ---------------------------------------------------------------- pipeline
def pipeline(out):
    label = "How I ship: " + ". ".join(f"{s}: {', '.join(t)}" for s, t in STAGES)
    for name in ("pipeline", "pipeline-mobile"):
        rng = random.Random(11)
        wide = name == "pipeline"
        body, css = [], []
        T = 9.0
        if wide:
            w, h, x0, step = 1200, 314, 46, 192
            y = 74
            length = w
            body.append(f'<path d="M0 {y}H{w}" stroke="#14532f" stroke-width="2"/>')
        else:
            w, h, y0, step = 600, 764, 56, 122
            x = 46
            length = h
            body.append(f'<path d="M{x} 0V{h}" stroke="#14532f" stroke-width="2"/>')
        # Packets: short trains of glyphs travelling the whole route.
        travel = length + 160
        axis = "X" if wide else "Y"
        css.append(f".p{{animation:go {T}s linear infinite}}@keyframes go{{to{{transform:translate{axis}({travel}px)}}}}"
                   f".n{{animation:hit {T / 3}s infinite}}@keyframes hit{{0%{{fill:{HEAD}}}30%,to{{fill:{GREEN}}}}}"
                   f".g{{animation:glow {T / 3}s infinite}}@keyframes glow{{0%{{opacity:.55}}45%,to{{opacity:0}}}}")
        for k in range(3):
            glyphs = "".join(
                f'<text class="r" font-size="15" {f"""x="{-20 - j * 16}" y="{y + 6}" """ if wide else f"""x="{x - 7.5}" y="{-10 - j * 16}" """}'
                f'fill="{HEAD if j == 0 else GREEN}" opacity="{1 - j * .15:.2f}">{rng.choice(BITS)}</text>' for j in range(6))
            back = (f'<rect x="-104" y="{y - 9}" width="100" height="18" fill="{BG}"/>' if wide else
                    f'<rect x="{x - 9}" y="-106" width="18" height="100" fill="{BG}"/>')
            body.append(f'<g class="p live" style="animation-delay:{-k * T / 3:.2f}s">{back}{glyphs}</g>')
        for i, (stage, tools) in enumerate(STAGES):
            pos = x0 + i * step if wide else y0 + i * step
            # the packet head reaches this node after (pos + 12) px of travel
            t = -(T / 3) + ((pos + 12) / travel * T) % (T / 3)
            cx, cy = (pos + 7, y) if wide else (x, pos)
            delay = f'style="animation-delay:{t:.2f}s"'
            body.append(f'<circle class="g live" cx="{cx}" cy="{cy}" r="24" fill="{GREEN}" opacity="0" {delay}/>'
                        f'<rect x="{cx - 11}" y="{cy - 11}" width="22" height="22" rx="4" fill="{BG}"/>'
                        f'<rect class="n" x="{cx - 8}" y="{cy - 8}" width="16" height="16" rx="2.5" fill="{GREEN}" {delay}/>')
            if wide:
                body.append(f'<text class="m b" x="{pos}" y="{y + 58}" font-size="21" fill="{HEAD}">{stage}</text>')
                body += [f'<text class="m" x="{pos}" y="{y + 92 + j * 28}" font-size="15.5" fill="{SOFT}">{escape(s)}</text>'
                         for j, s in enumerate(tools)]
            else:
                body.append(f'<text class="m b" x="92" y="{pos + 8}" font-size="23" fill="{HEAD}">{stage}</text>')
                for j in range(2):
                    body.append(f'<text class="m" x="92" y="{pos + 40 + j * 28}" font-size="17" fill="{SOFT}">'
                                f'{escape(", ".join(tools[j * 3:j * 3 + 3]))}</text>')
        (out / f"{name}.svg").write_text(svg(w, h, label, "".join(css), "".join(body)), "utf-8")


# ---------------------------------------------------------------- activity
# Every number on this card is read from the GitHub API for the given account. If the API
# fails the script stops with an error, so the last correct card stays online.
QUERY = """query($u:String!){user(login:$u){
contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
all:repositories(ownerAffiliations:OWNER,privacy:PUBLIC){totalCount}
own:repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false){nodes{
languages(first:20,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""


def fetch(user):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": user}}).encode(),
        {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors") or not (data.get("data") or {}).get("user"):
        raise SystemExit(f"GitHub API did not return the profile: {data.get('errors')}")
    u = data["data"]["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    sizes = {}
    for repo in u["own"]["nodes"]:
        for e in repo["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    return {
        "total": cal["totalContributions"],
        "days": [(d["date"], d["contributionCount"]) for wk in cal["weeks"] for d in wk["contributionDays"]],
        "repos": u["all"]["totalCount"],
        "languages": sorted(sizes.items(), key=lambda x: -x[1]),
    }


def add_account(d, other):
    """Add the daily counts of a second account of the same person.

    GitHub only returns private work here if that account shares its private contribution
    counts, and then only as numbers per day: no repository, organisation or code.
    """
    if not other["total"]:
        print("::warning::The second account shows no contributions, so only the main account is counted. "
              "Turn on 'Private contributions' in its profile.")
        return d
    per_day = dict(d["days"])
    for day, n in other["days"]:
        per_day[day] = per_day.get(day, 0) + n
    return {**d, "total": d["total"] + other["total"], "days": sorted(per_day.items()), "combined": True}


def shares(languages, top):
    """Largest languages as percentages; the rest is grouped as Other."""
    whole = sum(n for _, n in languages)
    if not whole:
        return []
    rows = [(k, n / whole * 100) for k, n in languages[:top]]
    rest = 100 - sum(p for _, p in rows)
    return rows + ([("Other", rest)] if rest >= .05 else [])


def year_json(login, note, d, folder):
    """One account's days, for its year film (scripts/year/render.mjs)."""
    if d["total"]:
        (folder / f"year-{login}.json").write_text(json.dumps({
            "login": login, "note": note, "total": d["total"],
            "year": {"name": login, "from": d["days"][0][0], "days": [n for _, n in d["days"]],
                     "languages": [k for k, _ in d["languages"]]},
        }), "utf-8")


def activity(d, out):
    """Contributions by month as columns of digits: the taller the column, the busier the month."""
    days, total = d["days"], d["total"]
    months = {}
    for day, n in days:
        months[day[:7]] = months.get(day[:7], 0) + n
    months = list(months.items())[-12:]
    active = sum(n > 0 for _, n in days)
    best_day, best = max(days, key=lambda x: x[1])
    nice = date.fromisoformat(best_day).strftime("%-d %b %Y")
    both = d.get("combined")
    stats = [(f"{total:,}", "contributions, work + personal" if both else "contributions in the last year"), (str(active), "active days")]
    if best:
        stats.append((str(best), f"on the busiest day, {nice}"))
    stats.append((str(d["repos"]), "public repositories"))
    peak = max(max(n for _, n in months), 1)
    langs = shares(d["languages"], 4)
    label = (f"{total} contributions in the last year{' across work and personal accounts' if both else ''} on {active} active days. {d['repos']} public repositories. "
             + "Languages: " + ", ".join(f"{k} {p:.1f}%" for k, p in langs) + ".")
    css = "@keyframes tw{0%,to{opacity:1}50%{opacity:.45}}.t{animation:tw 3s steps(4) infinite}"
    for name in ("activity", "activity-mobile"):
        wide = name == "activity"
        rng = random.Random(3)
        body, rows, size = [], 11, 18
        if wide:
            w, h, bx, by, pitch, lx, ly, lw = 1200, 400, 480, 246, 57, 48, 338, 1104
            spots = [(48, 82 + i * 62) for i in range(4)]
        else:
            w, h, bx, by, pitch, lx, ly, lw = 600, 660, 36, 416, 45, 36, 512, 528
            spots = [(36, 70), (36, 142), (330, 70), (330, 142)]
            stats = [(b, c.replace("contributions in the last year", "contributions, 1 year")
                      .replace("contributions, work + personal", "work + personal, 1 year")
                      .replace("on the busiest day", "best day")) for b, c in stats]
        for (big, small), (x, y) in zip(stats, spots):
            body.append(f'<text class="m b" x="{x}" y="{y}" font-size="30" fill="{HEAD}">{big}</text>'
                        f'<text class="m" x="{x}" y="{y + 22}" font-size="14.5" fill="{MUTED}">{escape(small)}</text>')
        for i, (m, n) in enumerate(months):
            x = bx + i * pitch
            filled = max(round(n / peak * rows), 1) if n else 0
            for r in range(rows):
                on = r < filled
                for c in range(2):
                    fill = (HEAD if r == filled - 1 else ramp(.35 + .35 * r / rows)) if on else "#0b2617"
                    extra = (f' class="r t" style="animation-delay:{-rng.uniform(0, 3):.2f}s"' if on else ' class="r"')
                    body.append(f'<text{extra} x="{x + c * size}" y="{by - r * size}" font-size="{size}" '
                                f'fill="{fill}">{rng.choice(BITS)}</text>')
            body.append(f'<text class="m" x="{x}" y="{by + 28}" font-size="14.5" fill="{MUTED}">'
                        f'{date.fromisoformat(m + "-01").strftime("%b")}</text>')
        if langs:
            body.append(f'<text class="m" x="{lx}" y="{ly - 14}" font-size="14.5" fill="{MUTED}">'
                        "Languages in my public repositories</text>")
            x, inks = lx, [HEAD, GREEN, "#1fa35a", "#13683a", "#0f3d25"]
            for i, (k, p) in enumerate(langs):
                seg = max(lw * p / 100, 3)
                body.append(f'<rect x="{x:.1f}" y="{ly}" width="{max(seg - 3, 2):.1f}" height="10" rx="2" fill="{inks[i]}"/>')
                x += seg
                kx, ky = (lx + i * 221, ly + 38) if wide else (lx + i % 2 * 264, ly + 40 + i // 2 * 32)
                body.append(f'<rect x="{kx}" y="{ky - 11}" width="11" height="11" rx="2" fill="{inks[i]}"/>'
                            f'<text class="m" x="{kx + 20}" y="{ky}" font-size="15" fill="{SOFT}">{escape(k)} {p:.1f}%</text>')
        (out / f"{name}.svg").write_text(svg(w, h, label, css, "".join(body)), "utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["hero", "pipeline", "activity"])
    ap.add_argument("--photo")
    ap.add_argument("--user")
    ap.add_argument("--also", help="second account whose contributions are added")
    ap.add_argument("--years", type=Path, help="also write each account's days, for the year films, to this folder")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.what == "hero":
        if not a.photo:
            ap.error("hero needs --photo")
        hero(a.photo, a.out)
    elif a.what == "pipeline":
        pipeline(a.out)
    else:
        if not a.user:
            ap.error("activity needs --user")
        data = fetch(a.user)
        other = fetch(a.also) if a.also else None
        activity(add_account(data, other) if other else data, a.out)
        if a.years:
            a.years.mkdir(parents=True, exist_ok=True)
            year_json(a.user, "personal account" if other else "", data, a.years)
            if other:
                year_json(a.also, "work account", other, a.years)
