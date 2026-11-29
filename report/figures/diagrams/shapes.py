"""Drawing primitives shared by the report's diagrams: boxes with a logo above the name,
database cylinders, right-angled connectors with rounded elbows, masked labels beside a
line, and a legend strip under the drawing."""
import style as S

LINE = 16           # baseline distance of 12-unit text
ASC, DESC = 9, 3    # glyph extent above and below the baseline


def snap(v):
    return round(v / 4) * 4


def box_height(nlines, has_logo=True):
    return snap((8 + S.LOGO + 6 if has_logo else 10) + LINE * nlines + 6)


def node(cx, top, w, name, lines=(), logos=(), kind='backend', h=None):
    """A box centred on cx: logos centred above the name, then the name, then detail lines."""
    lines = list(lines)
    h = h or box_height(1 + len(lines), bool(logos))
    fill, stroke, dash = {
        'backend': (S.PAPER, S.INK, ''),
        'focal': (S.ACCENT_TINT, S.ACCENT, ''),
        'external': ('rgba(31,36,48,0.04)', 'rgba(31,36,48,0.45)', ''),
        'store': ('rgba(31,36,48,0.05)', S.MUTED, ''),
        'ok': ('rgba(46,125,50,0.07)', '#2e7d32', ''),
        'refuse': ('rgba(180,68,28,0.06)', S.ACCENT, ''),
    }[kind]
    x0 = cx - w / 2
    out = [f'<rect x="{x0:.1f}" y="{top:.1f}" width="{w:.1f}" height="{h:.1f}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="1"{dash}/>']
    y = top + 8
    if logos:
        out += logos_row(logos, cx, y + S.LOGO / 2)
        y += S.LOGO + 6
    block = 1 + len(lines)
    y0 = top + (h - (y - top) - LINE * block) / 2 + (y - top) + ASC + 2 if not logos else y + ASC + 2
    out.append(S.text(cx, y0, name, S.NAME, True, anchor='middle'))
    for j, l in enumerate(lines):
        out.append(S.text(cx, y0 + LINE * (j + 1), l, S.LABEL, anchor='middle', fill=S.INK))
    return '\n'.join(out), (x0, top, x0 + w, top + h)


def logos_row(slugs, cx, cy):
    gap = 6
    total = len(slugs) * S.LOGO + (len(slugs) - 1) * gap
    x = cx - total / 2 + S.LOGO / 2
    out = []
    for s in slugs:
        out.append(S.logo(s, x, cy))
        x += S.LOGO + gap
    return out


def cylinder(cx, top, w, name, lines=(), logos=(), h=None, kind='store'):
    """A database cylinder: elliptic top and bottom, logos and text inside the body."""
    lines = list(lines)
    ry = 7
    h = h or snap(box_height(1 + len(lines), bool(logos)) + 2 * ry)
    x0, x1 = cx - w / 2, cx + w / 2
    fill = 'rgba(31,36,48,0.05)' if kind == 'store' else S.PAPER
    body = (f'<path d="M{x0:.1f},{top + ry:.1f} A{w / 2:.1f},{ry} 0 0,1 {x1:.1f},{top + ry:.1f} V{top + h - ry:.1f} '
            f'A{w / 2:.1f},{ry} 0 0,1 {x0:.1f},{top + h - ry:.1f} Z" fill="{S.PAPER}" stroke="{S.MUTED}" stroke-width="1"/>'
            f'<path d="M{x0:.1f},{top + ry:.1f} A{w / 2:.1f},{ry} 0 0,1 {x1:.1f},{top + ry:.1f} V{top + h - ry:.1f} '
            f'A{w / 2:.1f},{ry} 0 0,1 {x0:.1f},{top + h - ry:.1f} Z" fill="{fill}" stroke="none"/>'
            f'<path d="M{x0:.1f},{top + ry:.1f} A{w / 2:.1f},{ry} 0 0,0 {x1:.1f},{top + ry:.1f}" fill="none" stroke="{S.MUTED}" stroke-width="1"/>')
    out = [body]
    y = top + 2 * ry + 4
    if logos:
        out += logos_row(logos, cx, y + S.LOGO / 2)
        y += S.LOGO + 6
    out.append(S.text(cx, y + ASC + 2, name, S.NAME, True, anchor='middle'))
    for j, l in enumerate(lines):
        out.append(S.text(cx, y + ASC + 2 + LINE * (j + 1), l, S.LABEL, anchor='middle'))
    return '\n'.join(out), (x0, top, x1, top + h)


def wire(points, dashed=False, color=None, marker='arrow', r=8, width=1.2):
    """A connector through points with rounded right-angle elbows."""
    color = color or S.MUTED
    d = f'M{points[0][0]:.1f},{points[0][1]:.1f}'
    for i in range(1, len(points) - 1):
        (x0, y0), (x1, y1), (x2, y2) = points[i - 1], points[i], points[i + 1]
        def toward(a, b, k):
            dx, dy = b[0] - a[0], b[1] - a[1]
            ln = max(abs(dx), abs(dy)) or 1
            return a[0] + dx / ln * k, a[1] + dy / ln * k
        rr = min(r, max(abs(x1 - x0), abs(y1 - y0)) / 2, max(abs(x2 - x1), abs(y2 - y1)) / 2)
        p1 = toward((x1, y1), (x0, y0), rr)
        p2 = toward((x1, y1), (x2, y2), rr)
        d += f' L{p1[0]:.1f},{p1[1]:.1f} Q{x1:.1f},{y1:.1f} {p2[0]:.1f},{p2[1]:.1f}'
    d += f' L{points[-1][0]:.1f},{points[-1][1]:.1f}'
    dash = ' stroke-dasharray="5,4"' if dashed else ''
    mk = f' marker-end="url(#{marker})"' if marker else ''
    return f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{dash}{mk}/>'


def label(x, y, lines, anchor='middle', size=S.LABEL, fill=None, mono=False):
    """Text lines on opaque paper masks; (x, y) is the first baseline."""
    fill = fill or S.INK
    out = []
    for j, l in enumerate(lines):
        w = S.width(l, size, mono=mono)
        x0 = x - w / 2 if anchor == 'middle' else (x - w if anchor == 'end' else x)
        out.append(f'<rect x="{x0 - 2:.1f}" y="{y + j * LINE - ASC - 2:.1f}" width="{w + 4:.1f}" height="14" fill="{S.PAPER}"/>')
        out.append(S.text(x, y + j * LINE, l, size, anchor=anchor, fill=fill, mono=mono))
    return '\n'.join(out)


def legend(items, x, y):
    """A horizontal legend strip: (kind, text) with kind 'call', 'msg' or 'accent'."""
    out = []
    for kind, t in items:
        if kind == 'call':
            out.append(f'<line x1="{x}" y1="{y - 4}" x2="{x + 28}" y2="{y - 4}" stroke="{S.MUTED}" stroke-width="1.2" marker-end="url(#arrow)"/>')
        elif kind == 'msg':
            out.append(f'<line x1="{x}" y1="{y - 4}" x2="{x + 28}" y2="{y - 4}" stroke="{S.MUTED}" stroke-width="1.2" stroke-dasharray="5,4" marker-end="url(#arrow)"/>')
        elif kind == 'accent':
            out.append(f'<line x1="{x}" y1="{y - 4}" x2="{x + 28}" y2="{y - 4}" stroke="{S.ACCENT}" stroke-width="1.2" marker-end="url(#arrow-accent)"/>')
        out.append(S.text(x + 36, y, t, S.TAG, fill=S.MUTED))
        x += 36 + S.width(t, S.TAG) + 24
    return '\n'.join(out), x


def diamond(cx, cy, w, h, lines):
    """A decision diamond with its question centred inside."""
    pts = f'{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}'
    out = [f'<polygon points="{pts}" fill="{S.PAPER}" stroke="{S.INK}" stroke-width="1"/>']
    y0 = cy - LINE * (len(lines) - 1) / 2 + 4
    for j, l in enumerate(lines):
        out.append(S.text(cx, y0 + j * LINE, l, S.LABEL, anchor='middle'))
    return '\n'.join(out), (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def plain(cx, cy, w, h, lines, kind='backend', rx=6, bold_first=False, mono_runs=()):
    """A box with centred text lines and no logo."""
    fill, stroke = {'backend': (S.PAPER, S.INK), 'ok': ('rgba(46,125,50,0.07)', '#2e7d32'),
                    'refuse': ('rgba(180,68,28,0.06)', S.ACCENT), 'external': ('rgba(31,36,48,0.04)', 'rgba(31,36,48,0.45)'),
                    'focal': (S.ACCENT_TINT, S.ACCENT)}[kind]
    out = [f'<rect x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1"/>']
    y0 = cy - LINE * (len(lines) - 1) / 2 + 4
    for j, l in enumerate(lines):
        out.append(S.text(cx, y0 + j * LINE, l, S.NAME if (bold_first and j == 0) else S.LABEL, bold_first and j == 0,
                          anchor='middle', mono=j in mono_runs))
    return '\n'.join(out), (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def actor(cx, top, name_lines):
    """A UML stick-figure actor with its name below."""
    out = [f'<g stroke="{S.INK}" stroke-width="1.4" fill="none"><circle cx="{cx}" cy="{top + 6}" r="6"/>'
           f'<path d="M{cx},{top + 12} V{top + 28} M{cx - 11},{top + 18} H{cx + 11} M{cx - 9},{top + 40} L{cx},{top + 28} L{cx + 9},{top + 40}"/></g>']
    for j, l in enumerate(name_lines):
        out.append(S.text(cx, top + 56 + j * LINE, l, S.NAME, True, anchor='middle'))
    return '\n'.join(out), (cx - 12, top, cx + 12, top + 56 + LINE * (len(name_lines) - 1) + 3)


def rich(x, y, runs, anchor='middle', size=S.LABEL, bold=False):
    """One text line of mixed runs [(text, mono)], anchored as a whole."""
    w = sum(S.width(t, size, bold, m) for t, m in runs)
    x0 = x - w / 2 if anchor == 'middle' else (x - w if anchor == 'end' else x)
    out = f'<text x="{x0:.1f}" y="{y:.1f}" font-size="{size}" fill="{S.INK}"' + (' font-weight="700"' if bold else '') + '>'
    for t, m in runs:
        out += (f'<tspan font-family="{S.MONO}">' if m else '<tspan>') + S.esc(t) + '</tspan>'
    return out + '</text>', w


def rbox(cx, cy, w, h, rows, kind='backend', rx=6):
    """A box holding rich lines; each row is a list of (text, mono) runs."""
    fill, stroke = {'backend': (S.PAPER, S.INK), 'ok': ('rgba(46,125,50,0.07)', '#2e7d32'),
                    'refuse': ('rgba(180,68,28,0.06)', S.ACCENT), 'external': ('rgba(31,36,48,0.04)', 'rgba(31,36,48,0.45)'),
                    'focal': (S.ACCENT_TINT, S.ACCENT), 'store': ('rgba(31,36,48,0.05)', S.MUTED)}[kind]
    out = [f'<rect x="{cx - w / 2:.1f}" y="{cy - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1"/>']
    y0 = cy - LINE * (len(rows) - 1) / 2 + 4
    for j, r in enumerate(rows):
        out.append(rich(cx, y0 + j * LINE, r)[0])
    return '\n'.join(out), (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def rdiamond(cx, cy, w, h, rows):
    pts = f'{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}'
    out = [f'<polygon points="{pts}" fill="{S.PAPER}" stroke="{S.INK}" stroke-width="1"/>']
    y0 = cy - LINE * (len(rows) - 1) / 2 + 4
    for j, r in enumerate(rows):
        out.append(rich(cx, y0 + j * LINE, r)[0])
    return '\n'.join(out), (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
