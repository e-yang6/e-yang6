#!/usr/bin/env python3
"""Draws the rose card for one mood, as an animated SVG. Standard library only.

    python3 rose/card.py thrilled            # writes rose/now-light.svg and rose/now-dark.svg
    python3 rose/card.py --all --out preview  # every mood, for a look
"""
import argparse
import math
import os

W, H = 830, 270
NAME = "Ethan Yang"
ROLE = ("computer engineering at ", "uoft")
FIELDS = "apis, music, volleyball"

MOODS = {
    #              open  droop  sway  sway_s  breathe  caption
    "napping":     (0.58, 58,   1.0,  9.0,    0.010,   "petals closed · no commits in a while"),
    "daydreaming": (0.74, 24,   2.0,  7.0,    0.015,   "drifting · a quiet couple of days"),
    "curious":     (0.86, -12,  2.5,  5.0,    0.020,   "opening up · a light day of commits"),
    "focused":     (0.95, 0,    1.5,  6.0,    0.020,   "in bloom · a steady day of commits"),
    "thrilled":    (1.06, 0,    4.0,  2.4,    0.045,   "full bloom · one of my biggest days"),
}

THEMES = {
    "light": dict(text="#1f2328", soft="#59636e", faint="#818b98", petal_hi="#e0313f", petal_lo="#5c0613",
                  core="#3a0309", rim="#ff6b74", leaf_hi="#4f9a4a", leaf_lo="#1f4d22", stem="#2f6b31"),
    "dark":  dict(text="#f0f6fc", soft="#9198a1", faint="#6e7681", petal_hi="#f0414e", petal_lo="#6a0816",
                  core="#2a0206", rim="#ff8a91", leaf_hi="#5cae55", leaf_lo="#21522a", stem="#3a7d3b"),
}

FONT = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Helvetica, Arial, sans-serif"


def f(x):
    return f"{x:.2f}".rstrip("0").rstrip(".")


def petal_path(L, w):
    """A petal pointing up from the origin: narrow base, wide rounded top with a small notch."""
    return (f"M0,0 C{f(w*0.95)},{f(-L*0.12)} {f(w*1.15)},{f(-L*0.72)} {f(w*0.55)},{f(-L*0.97)} "
            f"Q{f(w*0.2)},{f(-L*1.07)} 0,{f(-L*0.99)} Q{f(-w*0.2)},{f(-L*1.07)} {f(-w*0.55)},{f(-L*0.97)} "
            f"C{f(-w*1.15)},{f(-L*0.72)} {f(-w*0.95)},{f(-L*0.12)} 0,0Z")


def bloom(o, t):
    """The flower head, centred on (0,0), seen from slightly above (squashed vertically)."""
    rings = [  # n, length, width, angle offset, gradient
        (5, 74 * o, 44 * o, 0, "g0"),
        (5, 62 * o, 38 * o, 36, "g1"),
        (4, 46 * max(o, .8), 31 * max(o, .8), 12, "g2"),
        (4, 33 * max(o, .85), 24 * max(o, .85), 57, "g3"),
        (3, 21, 17, 20, "g4"),
    ]
    out = ['<g transform="scale(1,0.64)">']
    for n, L, w, off, g in rings:
        d = petal_path(L, w)
        for i in range(n):
            a = off + i * 360 / n
            out.append(f'<path d="{d}" transform="rotate({f(a)})" fill="url(#{g})" '
                       f'stroke="{t["core"]}" stroke-opacity=".55" stroke-width="1.1"/>')
    # the tight spiral at the heart
    out.append(f'<ellipse rx="11" ry="10" fill="{t["core"]}"/>')
    out.append(f'<path d="M-7,3 C-11,-7 7,-13 9,-2 C10,6 -3,9 -4,1 C-4,-5 4,-5 3,0" fill="none" '
               f'stroke="{t["petal_hi"]}" stroke-width="2.2" stroke-linecap="round" opacity=".9"/>')
    out.append('</g>')
    # soft highlight on the upper-left of the bloom
    out.append('<ellipse cx="-14" cy="-14" rx="34" ry="18" fill="url(#shine)"/>')
    return "\n".join(out)


def leaf(x, y, ang, s):
    return (f'<path d="M0,0 C{f(12*s)},{f(-14*s)} {f(34*s)},{f(-14*s)} {f(46*s)},0 '
            f'C{f(34*s)},{f(10*s)} {f(12*s)},{f(10*s)} 0,0Z" fill="url(#leaf)" '
            f'transform="translate({f(x)},{f(y)}) rotate({f(ang)})"/>'
            f'<path d="M0,0 L{f(42*s)},0" stroke="#163a19" stroke-opacity=".5" stroke-width="1" '
            f'transform="translate({f(x)},{f(y)}) rotate({f(ang)})"/>')


def sparkle(x, y, r, delay, dur, color):
    p = f"M0,{-r} Q{r*.18},{-r*.18} {r},0 Q{r*.18},{r*.18} 0,{r} Q{-r*.18},{r*.18} {-r},0 Q{-r*.18},{-r*.18} 0,{-r}Z"
    return (f'<g transform="translate({f(x)},{f(y)})"><path d="{p}" fill="{color}" opacity="0">'
            f'<animate attributeName="opacity" values="0;1;0" dur="{dur}s" begin="{delay}s" repeatCount="indefinite"/>'
            f'<animateTransform attributeName="transform" type="scale" values=".3;1.1;.3" dur="{dur}s" '
            f'begin="{delay}s" repeatCount="indefinite"/></path></g>')


def card(mood, theme):
    o, droop, sway, sway_s, breathe, caption = MOODS[mood]
    t = THEMES[theme]
    bx, by = 128, 258                                   # where the stem leaves the ground
    R = 142                                             # stem length
    d = math.radians(droop)
    tx, ty = bx + R * math.sin(d) * 0.55, by - R * (1 - 0.25 * (1 - math.cos(d)))
    # stem: straight up from the base, bending toward the tip direction
    c1 = (bx, by - R * 0.45)
    c2 = (tx - 40 * math.sin(d), ty + 40 * math.cos(d))
    head = 30                                           # bloom centre sits this far past the tip
    hx, hy = tx + head * math.sin(d), ty - head * math.cos(d)

    defs = f"""<defs>
<linearGradient id="g0" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{t['petal_lo']}"/><stop offset=".75" stop-color="{t['petal_hi']}"/><stop offset="1" stop-color="{t['rim']}"/></linearGradient>
<linearGradient id="g1" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{t['petal_lo']}"/><stop offset=".8" stop-color="{t['petal_hi']}"/><stop offset="1" stop-color="{t['rim']}"/></linearGradient>
<linearGradient id="g2" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{t['core']}"/><stop offset=".85" stop-color="{t['petal_hi']}"/><stop offset="1" stop-color="{t['rim']}"/></linearGradient>
<linearGradient id="g3" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{t['core']}"/><stop offset="1" stop-color="{t['petal_hi']}"/></linearGradient>
<linearGradient id="g4" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{t['core']}"/><stop offset="1" stop-color="{t['petal_lo']}"/></linearGradient>
<linearGradient id="leaf" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{t['leaf_hi']}"/><stop offset="1" stop-color="{t['leaf_lo']}"/></linearGradient>
<radialGradient id="shine"><stop offset="0" stop-color="#ffffff" stop-opacity=".22"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>
<radialGradient id="glow"><stop offset="0" stop-color="{t['petal_hi']}" stop-opacity=".35"/><stop offset="1" stop-color="{t['petal_hi']}" stop-opacity="0"/></radialGradient>
</defs>"""

    extras_back, extras_front = [], []
    if mood == "focused":
        extras_back.append(f'<circle cx="{f(hx)}" cy="{f(hy)}" r="78" fill="url(#glow)">'
                           f'<animate attributeName="opacity" values=".5;1;.5" dur="4s" repeatCount="indefinite"/></circle>')
    if mood == "thrilled":
        extras_back.append(f'<circle cx="{f(hx)}" cy="{f(hy)}" r="92" fill="url(#glow)">'
                           f'<animate attributeName="opacity" values=".6;1;.6" dur="1.2s" repeatCount="indefinite"/></circle>')
        for x, y, r, dl in [(-70, -40, 9, 0), (66, -52, 11, .5), (78, 18, 7, 1.1), (-62, 30, 8, 1.6), (8, -78, 7, .8)]:
            extras_front.append(sparkle(hx + x, hy + y, r, dl, 1.8, "#ffd166"))
        # a petal drifting down
        extras_front.append(
            f'<path d="{petal_path(16, 9)}" fill="{t["petal_hi"]}" opacity="0">'
            f'<animateMotion path="M{f(hx+30)},{f(hy+10)} C{f(hx+70)},{f(hy+60)} {f(hx+20)},{f(hy+110)} {f(hx+80)},{f(by-4)}" '
            f'dur="5s" repeatCount="indefinite" rotate="auto"/>'
            f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.1;.8;1" dur="5s" repeatCount="indefinite"/></path>')
    if mood == "napping":
        for i, (dx, size) in enumerate([(0, 14), (16, 18), (34, 22)]):
            extras_front.append(
                f'<text x="{f(hx-30+dx)}" y="{f(hy-48-i*18)}" font-family="{FONT}" font-weight="700" '
                f'font-size="{size}" fill="{t["soft"]}" opacity="0">z'
                f'<animate attributeName="opacity" values="0;1;0" dur="3s" begin="{i}s" repeatCount="indefinite"/>'
                f'<animateTransform attributeName="transform" type="translate" values="0,6;0,-8" dur="3s" '
                f'begin="{i}s" repeatCount="indefinite"/></text>')
    if mood == "daydreaming":
        bx2, by2 = hx - 44, hy - 22          # bubbles rise up and to the left, away from the text
        for i, (dx, dy, r) in enumerate([(0, 0, 3.5), (-10, -8, 5), (-20, -16, 6.5)]):
            extras_front.append(
                f'<circle cx="{f(bx2+dx)}" cy="{f(by2+dy)}" r="{r}" fill="{t["faint"]}" opacity=".7">'
                f'<animate attributeName="opacity" values=".25;.8;.25" dur="3s" begin="{i*.4}s" repeatCount="indefinite"/></circle>')
        cx, cy = bx2 - 62, by2 - 30
        extras_front.append(
            f'<g><animateTransform attributeName="transform" type="translate" values="0,0;0,-4;0,0" dur="4s" repeatCount="indefinite"/>'
            f'<path d="M{f(cx-34)},{f(cy+12)} a14,14 0 0 1 6,-26 a18,18 0 0 1 32,-6 a14,14 0 0 1 24,10 a12,12 0 0 1 -4,22 z" '
            f'fill="none" stroke="{t["faint"]}" stroke-width="2"/>'
            f'<text x="{f(cx)}" y="{f(cy+6)}" text-anchor="middle" font-family="{FONT}" font-size="22" fill="{t["soft"]}">♪</text></g>')
    if mood == "curious":
        extras_front.append(
            f'<text x="{f(hx-62)}" y="{f(hy-40)}" font-family="{FONT}" font-weight="700" font-size="30" fill="{t["soft"]}">?'
            f'<animateTransform attributeName="transform" type="translate" values="0,0;0,-6;0,0" dur="1.6s" repeatCount="indefinite"/></text>')

    stem = (f'<path d="M{bx},{by} C{f(c1[0])},{f(c1[1])} {f(c2[0])},{f(c2[1])} {f(tx)},{f(ty)}" fill="none" '
            f'stroke="{t["stem"]}" stroke-width="6" stroke-linecap="round"/>')
    leaves = leaf(bx + 1, by - 52, -28, 1.0) + leaf(bx - 1, by - 88, 205, 0.85)

    flower = f"""<g>
<animateTransform attributeName="transform" type="rotate" values="{-sway} {bx} {by};{sway} {bx} {by};{-sway} {bx} {by}" dur="{sway_s}s" repeatCount="indefinite" calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"/>
{stem}
{leaves}
<g transform="translate({f(hx)},{f(hy)}) rotate({droop})"><g>
<animateTransform attributeName="transform" type="scale" values="1;{1+breathe};1" dur="{max(sway_s/2, 1.2)}s" repeatCount="indefinite"/>
{bloom(o, t)}
</g></g>
</g>"""

    ground = f'<ellipse cx="{bx}" cy="{by+2}" rx="46" ry="5" fill="{t["text"]}" opacity=".08"/>'
    text = f"""<g font-family="{FONT}">
<text x="280" y="108" font-size="46" font-weight="700" fill="{t['text']}">{NAME}</text>
<text x="281" y="148" font-size="22" fill="{t['text']}">{ROLE[0]}<tspan font-weight="700">{ROLE[1]}</tspan></text>
<text x="281" y="180" font-size="18" fill="{t['soft']}">{FIELDS}</text>
<circle cx="287" cy="215" r="5" fill="{t['petal_hi']}"><animate attributeName="opacity" values="1;.35;1" dur="2.4s" repeatCount="indefinite"/></circle>
<text x="300" y="220" font-size="15" fill="{t['faint']}">{caption}</text>
</g>"""

    alt = f"{NAME}, {ROLE[0]}{ROLE[1]}. A red rose whose mood follows my commits: {caption}."
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{alt}">
<title>{alt}</title>
{defs}
{ground}
{''.join(extras_back)}
{flower}
{''.join(extras_front)}
{text}
</svg>
"""


def write(mood, out, prefix="now"):
    os.makedirs(out, exist_ok=True)
    for theme in THEMES:
        with open(os.path.join(out, f"{prefix}-{theme}.svg"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(card(mood, theme))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mood", nargs="?", choices=MOODS, default="focused")
    p.add_argument("--all", action="store_true")
    p.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__)))
    a = p.parse_args()
    if a.all:
        for m in MOODS:
            write(m, a.out, prefix=m)
    else:
        write(a.mood, a.out)
