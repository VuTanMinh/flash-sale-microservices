"""Shared style for the report's diagrams: one palette, system fonts, the technology logos,
text measurement and the HTML page that holds each diagram as an inline SVG.

Sizes are in SVG units. Each figure is placed in the report at its natural size, where
one unit prints as 0.75 pt, so 12 units of text print at 9 pt.
"""
import html
import os
import re

from PIL import ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.dirname(HERE)

# palette: white paper, near-black ink, one restrained accent for the focal path
PAPER = '#ffffff'
PAPER2 = '#f4f4f2'
INK = '#1f2430'
MUTED = '#4a5568'
SOFT = '#5a6478'
RULE = 'rgba(31,36,48,0.14)'
ACCENT = '#b4441c'
ACCENT_TINT = 'rgba(180,68,28,0.08)'
LINK = '#2e5aa8'

SANS = "Arial, 'Helvetica Neue', Helvetica, sans-serif"
MONO = "Consolas, 'Courier New', monospace"

# type ramp in SVG units (printed pt = units x 0.75)
NAME = 13      # node and participant names, weight 700
LABEL = 12     # message and arrow labels, body text in boxes
MONO_SZ = 12   # field types, ports, code-like text
TAG = 11       # frame operators, zone titles, legend
NUM = 11       # step numbers

MAXW = 604     # widest drawing: the text width (453.5 pt)

_FONTS = {}


def font(bold=False, mono=False, size=LABEL):
    key = (bold, mono, size)
    if key not in _FONTS:
        name = ('consolab.ttf' if bold else 'consola.ttf') if mono else ('arialbd.ttf' if bold else 'arial.ttf')
        _FONTS[key] = ImageFont.truetype(os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts', name), size * 8)
    return _FONTS[key]


def width(text, size=LABEL, bold=False, mono=False, spacing=0.0, boxed=False):
    """Advance width of text in SVG units."""
    if not text:
        return 0.0
    drawn = font(bold, mono, size).getlength(text) / 8 + spacing * size * len(text)
    # never less than the diagram checker's budget (0.60 em a character sans, 0.62 mono),
    # so a box sized from this width passes its fit test whatever face renders the text
    budget = len(text) * size * ((0.62 if mono else 0.60) + spacing) - 0.25 * size
    return max(drawn, budget) if boxed else drawn


def tokens(s):
    """Words of s split into breakable parts: after a hyphen or a slash inside a word."""
    out = []
    for word in s.split():
        parts = [p for p in re.split(r'(?<=[-/])', word) if p]
        merged = []
        for p in parts:
            if merged and (len(merged[-1]) < 3 or len(p) < 3):
                merged[-1] += p
            else:
                merged.append(p)
        out += [(p, j == 0) for j, p in enumerate(merged)]
    return out


def wrap(s, maxw, size=LABEL, bold=False, mono=False, boxed=False):
    lines, cur = [], ''
    for t, sp in tokens(s):
        cand = (cur + (' ' if sp else '') + t) if cur else t
        if cur and width(cand, size, bold, mono, boxed=boxed) > maxw:
            lines.append(cur)
            cur = t
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def esc(s):
    return html.escape(s, quote=True)


# ---------------------------------------------------------------- logos
def _logos():
    """Colour logos (Simple Icons, CC0) from tech-logos.tex as SVG path data, 24x24 units."""
    src = open(os.path.join(FIG, 'tech-logos.tex'), encoding='utf8').read()
    colors = dict(re.findall(r'definecolor\{logo-(\w+)\}\{HTML\}\{(\w+)\}', src))
    paths = dict(re.findall(r'csname techlogo@(\w+)\\endcsname\{\\fill\[logo-\w+\] svg \{([^}]*)\}', src))
    return {k: (paths[k], '#' + colors[k]) for k in paths}


LOGOS = _logos()
LOGO = 16      # logo edge, the same in every figure


def logo(slug, cx, cy, size=LOGO):
    """A logo centred at (cx, cy); it is marked decorative for screen readers."""
    d, color = LOGOS[slug]
    s = size / 24
    return (f'<g class="logo" data-logo="{slug}" aria-hidden="true" '
            f'transform="translate({cx - size / 2:.2f},{cy - size / 2:.2f}) scale({s:.4f})">'
            f'<path d="{d}" fill="{color}"/></g>')


# ---------------------------------------------------------------- page
MARKERS = f'''<marker id="arrow" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{MUTED}"/></marker>
<marker id="arrow-ink" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{INK}"/></marker>
<marker id="arrow-accent" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{ACCENT}"/></marker>
<marker id="arrow-open" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polyline points="0 0, 8 3, 0 6" fill="none" stroke="{MUTED}" stroke-width="1.2"/></marker>'''


def page(slug, title, desc, w, h, body):
    """A self-contained page holding one accessible SVG drawn on a w x h viewBox."""
    w, h = int(-(-w // 4) * 4), int(-(-h // 4) * 4)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: {SANS}; background: {PAPER}; color: {INK}; padding: 24px; }}
  .diagram-container {{ width: 100%; overflow-x: auto; }}
  svg {{ width: 100%; min-width: {w}px; max-width: {w}px; display: block; }}
  @media print {{
    .diagram-container {{ overflow-x: visible; }}
    svg {{ min-width: 0; }}
  }}
</style>
</head>
<body>
<div class="diagram-container">
<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="{slug}-title {slug}-desc" font-family="{SANS}">
<title id="{slug}-title">{esc(title)}</title>
<desc id="{slug}-desc">{esc(desc)}</desc>
<defs>
{MARKERS}
</defs>
<rect width="100%" height="100%" fill="{PAPER}"/>
{body}
</svg>
</div>
</body>
</html>
'''


def text(x, y, s, size=LABEL, bold=False, mono=False, anchor='start', fill=INK, spacing=None, cls=None):
    attrs = f' font-family="{MONO}"' if mono else ''
    attrs += ' font-weight="700"' if bold else ''
    attrs += f' letter-spacing="{spacing}em"' if spacing else ''
    attrs += f' class="{cls}"' if cls else ''
    return (f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{attrs}>'
            f'{esc(s)}</text>')
