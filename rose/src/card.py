#!/usr/bin/env python3
"""Packs the frames from model.py into the cards in ../cards: five moods, light and dark.

    pip install pillow numpy
    python card.py --frames frames

Each card is one SVG with the frames, the font and the CSS inside it, because GitHub shows README
images without scripts or outside files.
"""
import argparse
import base64
import glob
import html
import io
import json
import os

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "cards")

NAME = "Ethan Yang"
LINES = ["computer engineering @ uoft", "apis, music, volleyball"]
SAYS = {"napping": None, "daydreaming": "just drifting…", "curious": "hm, what's that?",
        "focused": "in the zone", "thrilled": "on a roll"}
SECONDS = {"napping": 6.4, "daydreaming": 5.6, "curious": 4.0, "focused": 4.8, "thrilled": 2.4}  # same as model.py
FRAMES = 32
# the black of the profile picture with a red glow, and a soft blush by day
THEMES = {
    "dark": dict(bg="#0e0a0b", glow="#7a0f1d", glow_a=0.45, ink="#f6ece9", accent="#ff7a86",
                 muted="#a3969a", bubble="#f6ece9", edge="#f6ece9", said="#2a0a10", zzz="#a3969a", spark="#ffd38a"),
    "light": dict(bg="#f7ebe8", glow="#ffffff", glow_a=0.9, ink="#2a0f14", accent="#a8162d",
                  muted="#6f5c60", bubble="#ffffff", edge="#e8d6d3", said="#2a0a10", zzz="#8d7a7e", spark="#e0a030"),
}

W, H = 830, 300
FW, FH, COLS = 440, 520, 8
SHOWN = 0.7
# the rose fills about x 90-350, y 95-470 of a frame; sit it on the right with its shadow near the bottom
X, Y = W - 350 * SHOWN - 44, H - 470 * SHOWN - 14


def at(fx, fy):
    """A point in frame pixels -> card pixels."""
    return X + fx * SHOWN, Y + fy * SHOWN


def tidy(path, base):
    """Fade the shadow-catcher shadow out well before the disc's edge, so no ring shows on the card."""
    a = np.asarray(Image.open(path).convert("RGBA")).astype(float)
    y, x = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    far = np.hypot((x - base["x"]) / (base["rx"] * 0.8), (y - base["y"]) / (base["ry"] * 0.8))
    fade = np.clip(1.0 - far, 0, 1)
    fade = fade * fade * (3 - 2 * fade)
    shadow = (a[..., :3].max(-1) < 10) & (y > base["y"] - base["ry"] * 1.4)
    a[..., 3] = np.where(shadow, a[..., 3] * fade * 0.85, a[..., 3])
    return Image.fromarray(a.round().astype("uint8"), "RGBA")


def sheet(mood, frames, quality):
    paths = sorted(glob.glob(os.path.join(frames, mood, "*.png")))
    if len(paths) != FRAMES:
        raise SystemExit(f"{mood} has {len(paths)} frames in {frames}, not {FRAMES}; run model.py first")
    with open(os.path.join(frames, mood, "base.json")) as fh:
        base = json.load(fh)
    out = Image.new("RGBA", (COLS * FW, -(-len(paths) // COLS) * FH))
    for i, p in enumerate(paths):
        out.paste(tidy(p, base), (i % COLS * FW, i // COLS * FH))
    data = io.BytesIO()
    out.save(data, "WEBP", quality=quality, alpha_quality=90, method=6)
    return base64.b64encode(data.getvalue()).decode(), out.size


def film(mood):
    keys = "".join(f"{i * 100 / FRAMES:.3f}%{{transform:translate({-(i % COLS) * FW}px,{-(i // COLS) * FH}px)}}"
                   for i in range(FRAMES))
    return f".film{{animation:film {SECONDS[mood]}s infinite step-end}}@keyframes film{{{keys}}}"


def bubble(text, t):
    if not text:
        return "", ""
    wide = 26 + 8.4 * len(text)
    right, top = at(110, 0)[0], 26
    # always visible; it just floats a little (so it still shows where animations don't run)
    css = ".say{animation:say 3.2s infinite ease-in-out}@keyframes say{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}"
    svg = (f'<g class="say"><path d="M{right - 30:.0f} {top + 28}l22 16l-6 -20z" fill="{t["bubble"]}" stroke="{t["edge"]}"/>'
           f'<rect x="{right - wide:.1f}" y="{top}" width="{wide:.1f}" height="36" rx="18" fill="{t["bubble"]}" stroke="{t["edge"]}"/>'
           f'<rect x="{right - 40:.1f}" y="{top + 26}" width="20" height="9" fill="{t["bubble"]}"/>'
           f'<text x="{right - wide / 2:.1f}" y="{top + 23.5}" text-anchor="middle" font-size="16" font-weight="600" '
           f'fill="{t["said"]}">{html.escape(text)}</text></g>')
    return css, svg


def extras(mood, t):
    css, svg = "", ""
    if mood == "napping":
        css += ".z{opacity:0;animation:z 3.6s infinite ease-out}@keyframes z{0%{opacity:0;transform:translate(0,8px)}30%{opacity:1}100%{opacity:0;transform:translate(10px,-22px)}}"
        for k, (fx, fy, size) in enumerate([(300, 190, 16), (325, 160, 20), (352, 125, 25)]):
            zx, zy = at(fx, fy)
            svg += (f'<text class="z" style="animation-delay:{k * 1.2}s" x="{zx:.0f}" y="{zy:.0f}" '
                    f'font-size="{size}" font-weight="700" fill="{t["zzz"]}">z</text>')
    if mood == "thrilled":
        css += ".sp{opacity:0;animation:sp 1.8s infinite ease-in-out;transform-box:fill-box;transform-origin:center}@keyframes sp{0%,100%{opacity:0;transform:scale(.3)}50%{opacity:1;transform:scale(1)}}"
        for k, (fx, fy, r) in enumerate([(70, 130, 9), (375, 110, 11), (385, 250, 7), (60, 270, 8), (230, 70, 7)]):
            cx, cy = at(fx, fy)
            svg += (f'<path class="sp" style="animation-delay:{k * 0.35:.2f}s" fill="{t["spark"]}" d="M{cx} {cy - r}'
                    f'Q{cx + r * .18} {cy - r * .18} {cx + r} {cy}Q{cx + r * .18} {cy + r * .18} {cx} {cy + r}'
                    f'Q{cx - r * .18} {cy + r * .18} {cx - r} {cy}Q{cx - r * .18} {cy - r * .18} {cx} {cy - r}Z"/>')
    return css, svg


def draw(mood, theme, art, font):
    t, (data, size) = THEMES[theme], art
    css = ("@font-face{font-family:F;font-weight:300 900;src:url(data:font/woff2;base64,%s) format('woff2')}"
           "text{font-family:F,system-ui,-apple-system,'Segoe UI',sans-serif}%s" % (font, film(mood)))
    bcss, bsvg = bubble(SAYS[mood], t)
    ecss, esvg = extras(mood, t)
    alt = f"{NAME}, {LINES[0]}. Beside the name is a 3D red rose whose mood follows my commits; right now it's {mood}."
    gx, gy = at(220, 210)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(alt)}">
<title>{html.escape(alt)}</title>
<style>{css}{bcss}{ecss}</style>
<defs><clipPath id="card"><rect width="{W}" height="{H}" rx="18"/></clipPath>
<radialGradient id="glow"><stop offset="0" stop-color="{t['glow']}" stop-opacity="{t['glow_a']}"/><stop offset="1" stop-color="{t['glow']}" stop-opacity="0"/></radialGradient></defs>
<g clip-path="url(#card)">
<rect width="{W}" height="{H}" fill="{t['bg']}"/>
<ellipse cx="{gx:.0f}" cy="{gy:.0f}" rx="230" ry="190" fill="url(#glow)"/>
<text x="46" y="150" font-size="64" font-weight="700" letter-spacing="-1.5" fill="{t['ink']}">{html.escape(NAME)}</text>
<text x="48" y="192" font-size="21" font-weight="600" fill="{t['accent']}">{html.escape(LINES[0])}</text>
<text x="48" y="224" font-size="18" font-weight="500" fill="{t['muted']}">{html.escape(LINES[1])}</text>
<svg x="{X:.1f}" y="{Y:.1f}" width="{FW * SHOWN:.1f}" height="{FH * SHOWN:.1f}" viewBox="0 0 {FW} {FH}">
<image class="film" width="{size[0]}" height="{size[1]}" href="data:image/webp;base64,{data}"/>
</svg>
{esvg}
{bsvg}
</g>
</svg>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="frames")
    ap.add_argument("--quality", type=int, default=82)
    ap.add_argument("--mood", choices=list(SECONDS))
    a = ap.parse_args()
    with open(os.path.join(HERE, "Figtree.woff2"), "rb") as fh:
        font = base64.b64encode(fh.read()).decode()
    os.makedirs(OUT, exist_ok=True)
    for mood in [a.mood] if a.mood else list(SECONDS):
        art = sheet(mood, a.frames, a.quality)
        for theme in THEMES:
            path = os.path.join(OUT, f"{mood}-{theme}.svg")
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(draw(mood, theme, art, font))
            print(f"{path}: {os.path.getsize(path) // 1024} KB")


if __name__ == "__main__":
    main()
