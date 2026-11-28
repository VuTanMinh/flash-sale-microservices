"""Draw the report's sequence diagrams as vector figures from their .mmd sources.

Reads report/figures/seq-<name>.mmd (a fixed subset of the Mermaid sequence syntax) and
writes report/figures/seq-<name>.pdf in standard UML form: participant boxes on top with
the technology logo inside, dashed lifelines, solid calls with filled heads, dashed replies
with open heads, failed calls ending in a cross, numbered steps, notes, and loop, alt and
par frames with the operator in the top-left corner. The .mmd files stay the only source.

Any line outside the supported subset stops the run with an error, so nothing in a source
is silently dropped. Every text is set at 9 pt (step numbers 8 pt bold) and the drawing is
placed at its natural size, so the printed size equals the size set here.

    python report/figures/seq_tikz.py            # all diagrams
    python report/figures/seq_tikz.py fail-c0-race happy-path-1
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = ['happy-path-1', 'happy-path-2', 'happy-path-3', 'happy-path-4',
         'rejection-1', 'rejection-2', 'rejection-3', 'planned-processing',
         'fail-c0-race', 'fail-cross-store', 'fail-crash-before-ack', 'fail-broker-down',
         'fail-publish-before-mark', 'fail-duplicates', 'fail-retry-dlq',
         'fail-reconciliation', 'fail-worker-killed', 'fail-overload-refusal']
# diagrams too wide for one drawing: drawn as part (a) and part (b), cut before this step
SPLIT = {'happy-path-1': 5, 'fail-broker-down': 4}
LOGO = [  # first match on the participant label wins
    ('nginx', 'nginx'), ('postgres', 'postgresql'), ('rabbitmq', 'rabbitmq'),
    ('redis', 'redis'), ('order service', 'dotnet'), ('inventory service', 'dotnet'),
    ('outbox publisher', 'dotnet'), ('process worker', 'dotnet'), ('consumer', 'dotnet'),
    ('reconciliation', 'dotnet'), ('attempt', 'dotnet'),
]

# sizes in points at printed size
MAXW = 450.0        # widest drawing allowed (text width 453.5 pt)
LEAD = 11.0         # baseline distance of 9 pt text
ASC, DESC = 7.0, 2.5  # glyph extent above and below the baseline
R = 7.0             # step circle radius
LOGO_PT = 13.0      # logo edge length (24 units at scale 0.54)
PAD = 5.0           # inner padding of a participant box
PLABEL = 70.0       # widest line of a participant name
NOTEW = 150.0       # widest text of a note over one participant
COLGAP = 12.0       # smallest clear space between two participant boxes
MARGIN = 8.0        # clear space between a message label and a lifeline
FRAME_PAD = 10.0    # frame border outside its contents

STYLE = {'->>': 'call', '-->>': 'reply', '-x': 'lost'}


class Unsupported(Exception):
    pass


# ---------------------------------------------------------------- parsing
def parse(path):
    lines = open(path, encoding='utf8').read().splitlines()
    body = [(i + 1, l.strip()) for i, l in enumerate(lines) if l.strip()]
    if not body or body[0][1] != 'sequenceDiagram':
        raise Unsupported(f'{path}: first line must be sequenceDiagram')
    parts, events, stack = [], [], []
    num = None
    ids = {}
    for ln, s in body[1:]:
        where = f'{os.path.basename(path)}:{ln}'
        m = re.fullmatch(r'(participant|actor)\s+(\w+)(?:\s+as\s+(.+))?', s)
        if m:
            ids[m.group(2)] = len(parts)
            parts.append({'id': m.group(2), 'label': (m.group(3) or m.group(2)).split('<br/>'),
                          'actor': m.group(1) == 'actor'})
            continue
        if s == 'autonumber off':
            num = None
            continue
        m = re.fullmatch(r'autonumber(?:\s+(\d+))?', s)
        if m:
            num = int(m.group(1) or 1)
            continue
        m = re.fullmatch(r'(\w+)\s*(-->>|->>|-x)\s*(\w+)\s*:\s*(.+)', s)
        if m:
            a, arrow, b, text = m.groups()
            for p in (a, b):
                if p not in ids:
                    raise Unsupported(f'{where}: participant {p} used before it is declared')
            events.append({'k': 'msg', 'a': ids[a], 'b': ids[b], 'style': STYLE[arrow],
                           'text': text.strip(), 'num': num})
            if num is not None:
                num += 1
            continue
        m = re.fullmatch(r'Note over (\w+)(?:\s*,\s*(\w+))?\s*:\s*(.+)', s)
        if m:
            over = [m.group(1)] + ([m.group(2)] if m.group(2) else [])
            for p in over:
                if p not in ids:
                    raise Unsupported(f'{where}: note over undeclared participant {p}')
            events.append({'k': 'note', 'over': [ids[p] for p in over],
                           'text': m.group(3).strip().split('<br/>')})
            continue
        m = re.fullmatch(r'(loop|alt|par)\s+(.+)', s)
        if m:
            if stack:
                raise Unsupported(f'{where}: nested frames are not supported')
            stack.append(m.group(1))
            events.append({'k': 'open', 'op': m.group(1), 'cond': m.group(2).strip()})
            continue
        m = re.fullmatch(r'(else|and)\s+(.+)', s)
        if m:
            want = {'else': 'alt', 'and': 'par'}[m.group(1)]
            if not stack or stack[-1] != want:
                raise Unsupported(f'{where}: {m.group(1)} outside a {want} frame')
            events.append({'k': 'branch', 'op': m.group(1), 'cond': m.group(2).strip()})
            continue
        if s == 'end':
            if not stack:
                raise Unsupported(f'{where}: end without a frame')
            stack.pop()
            events.append({'k': 'close'})
            continue
        raise Unsupported(f'{where}: construct not supported: {s!r}')
    if stack:
        raise Unsupported(f'{path}: frame not closed')
    return parts, events


# ---------------------------------------------------------------- text
def esc(s):
    out = []
    for ch in s:
        if ch == '\\':
            out.append(r'\textbackslash{}')
        elif ch in '{}_&%#$':
            out.append('\\' + ch)
        elif ch == '~':
            out.append(r'\textasciitilde{}')
        elif ch == '^':
            out.append(r'\textasciicircum{}')
        elif ch == '\u2212':
            out.append(r'\textminus{}')
        elif ord(ch) > 127:
            raise Unsupported(f'character {ch!r} has no mapping')
        else:
            out.append(ch)
    return ''.join(out)


FONTS = {'r': r'\fontsize{9}{11}\selectfont\sffamily',
         'b': r'\fontsize{9}{11}\selectfont\sffamily\bfseries',
         'n': r'\fontsize{8}{8}\selectfont\sffamily\bfseries'}
PREAMBLE = ('\\documentclass[tikz,border=2pt]{standalone}\n\\usepackage[T1]{fontenc}\n'
            '\\usepackage{lmodern}\n\\usepackage{textcomp}\n'
            '\\usetikzlibrary{arrows.meta}\n')


def measure(words, tmp):
    """Width in pt of every (style, word) pair and of a space, set by TeX itself."""
    words = sorted(words)
    with open(os.path.join(tmp, 'measure.tex'), 'w', encoding='utf8') as f:
        f.write('\\documentclass{article}\n\\usepackage[T1]{fontenc}\n\\usepackage{lmodern}\n'
                '\\usepackage{textcomp}\n\\begin{document}\n')
        for st in FONTS:
            f.write(f'\\setbox0\\hbox{{{FONTS[st]} x x}}\\setbox2\\hbox{{{FONTS[st]} xx}}'
                    f'\\typeout{{SPACE:{st}:\\the\\dimexpr\\wd0-\\wd2\\relax}}\n')
        for i, (st, w) in enumerate(words):
            f.write(f'\\setbox0\\hbox{{{FONTS[st]} {esc(w)}}}\\typeout{{W:{i}:\\the\\wd0}}\n')
        f.write('\\end{document}\n')
    run_tex(tmp, 'measure')
    log = open(os.path.join(tmp, 'measure.log'), encoding='latin1').read().replace('\n', '')
    width = {}
    for st in FONTS:
        width[(st, ' ')] = float(re.search(rf'SPACE:{st}:([\d.]+)pt', log).group(1))
    for i, key in enumerate(words):
        width[key] = float(re.search(rf'W:{i}:([\d.]+)pt', log).group(1))
    return width


def run_tex(tmp, name):
    r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', name + '.tex'],
                       cwd=tmp, capture_output=True, text=True, encoding='latin1')
    if r.returncode:
        raise RuntimeError(f'pdflatex failed for {name}:\n' + r.stdout[-3000:])


def tokens(s):
    """Words of s split into breakable parts: after a hyphen or a slash inside a word."""
    out = []
    for word in s.split():
        parts = [p for p in re.split(r'(?<=[-/])', word) if p]
        merged = []
        for p in parts:   # keep parts of at least three characters
            if merged and (len(merged[-1]) < 3 or len(p) < 3):
                merged[-1] += p
            else:
                merged.append(p)
        out += [(p, j == 0) for j, p in enumerate(merged)]
    return out


class Text:
    def __init__(self, width):
        self.w = width

    def width(self, s, st='r'):
        toks = tokens(s)
        return (sum(self.w[(st, t)] for t, _ in toks)
                + self.w[(st, ' ')] * sum(1 for j, (_, sp) in enumerate(toks) if sp and j))

    def wrap(self, s, maxw, st='r'):
        lines, cur = [], ''
        for t, sp in tokens(s):
            cand = (cur + (' ' if sp else '') + t) if cur else t
            if cur and self.width(cand, st) > maxw:
                lines.append(cur)
                cur = t
            else:
                cur = cand
        if cur:
            lines.append(cur)
        return lines

    def block(self, pieces, maxw, st='r'):
        """Wrap each forced-break piece; return lines and the widest line."""
        lines = []
        for p in pieces:
            lines += self.wrap(p, maxw, st)
        return lines, max(self.width(l, st) for l in lines)


def all_words(parts, events):
    out = set()
    for p in parts:
        for l in p['label']:
            out |= {('b', t) for t, _ in tokens(l)}
    for e in events:
        if e['k'] == 'msg':
            out |= {('r', t) for t, _ in tokens(e['text'])}
            if e['num'] is not None:
                out.add(('n', str(e['num'])))
        elif e['k'] == 'note':
            for l in e['text']:
                out |= {('r', t) for t, _ in tokens(l)}
        elif e['k'] in ('open', 'branch'):
            out |= {('r', t) for t, _ in tokens('[' + e['cond'] + ']')}
            if e['k'] == 'open':
                out.add(('b', e['op']))
    for st in FONTS:
        out.add((st, 'x'))
    return out


def slug_for(label):
    low = ' '.join(label).lower()
    for key, slug in LOGO:
        if key in low:
            return slug
    return None


# ---------------------------------------------------------------- layout
def label_room(e, x, n, cap):
    """Width a message label may use: the clear space between its two lifelines."""
    a, b = e['a'], e['b']
    lead = R + 4 if e['num'] is not None else 8
    if a == b:
        return (x[a + 1] - x[a] - lead - MARGIN) if a < n - 1 else cap
    return abs(x[b] - x[a]) - 2 * MARGIN - R


def layout(parts, events, T, cap):
    """Column positions for labels wrapped at most cap wide; a label across several
    columns then uses all the room between its two lifelines."""
    n = len(parts)
    boxw = []
    for p in parts:
        p['lines'], tw = T.block(p['label'], PLABEL, 'b')
        boxw.append(max(tw + 2 * PAD, 24.0) if p['actor'] else max(tw, LOGO_PT) + 2 * PAD)
    need = [(i, i + 1, (boxw[i] + boxw[i + 1]) / 2 + COLGAP) for i in range(n - 1)]
    for e in events:
        if e['k'] != 'msg':
            continue
        a, b = e['a'], e['b']
        _, w = T.block([e['text']], cap)
        if a == b:
            if a < n - 1:
                need.append((a, a + 1, w + (R + 4 if e['num'] is not None else 8) + MARGIN))
        else:
            need.append((min(a, b), max(a, b), w + 2 * MARGIN + R))
    gaps = [0.0] * (n - 1)
    for _ in range(6):
        for lo, hi, req in sorted(need, key=lambda t: t[1] - t[0]):
            cur = sum(gaps[lo:hi])
            if cur < req:
                add = (req - cur) / (hi - lo)
                for g in range(lo, hi):
                    gaps[g] += add
    x = [boxw[0] / 2]
    for g in gaps:
        x.append(x[-1] + g)
    right_extra = 0.0
    for e in events:
        if e['k'] == 'msg':
            e['lines'], e['w'] = T.block([e['text']], label_room(e, x, n, cap))
            if e['a'] == e['b'] == n - 1:
                right_extra = max(right_extra, e['w'] + R + 4 + MARGIN)
    # horizontal extents of every event
    for e in events:
        if e['k'] == 'msg':
            a, b = e['a'], e['b']
            if a == b:
                e['ext'] = (x[a] - R, x[a] + max(26.0, (R + 4 if e['num'] is not None else 8) + e['w']))
            else:
                e['ext'] = (min(x[a], x[b]) - R, max(x[a], x[b]) + R)
        elif e['k'] == 'note':
            ov = e['over']
            if len(ov) == 1:
                e['lines'], w = T.block(e['text'], NOTEW)
                bw = w + 10
                c = x[ov[0]]
                lo, hi = x[0] - boxw[0] / 2, x[-1] + boxw[-1] / 2
                # keep the note inside the row of participant boxes, still over its lifeline
                c = min(max(c, lo + bw / 2), hi - bw / 2) if bw < hi - lo else (lo + hi) / 2
                c = min(max(c, x[ov[0]] - bw / 2 + 10), x[ov[0]] + bw / 2 - 10)
                e['box'] = (c - bw / 2, c + bw / 2)
            else:
                lo, hi = min(x[i] for i in ov), max(x[i] for i in ov)
                bw = max(hi - lo + 28, 0)
                e['lines'], w = T.block(e['text'], bw - 10)
                if w + 10 > bw:
                    bw = w + 10
                mid = (lo + hi) / 2
                e['box'] = (mid - bw / 2, mid + bw / 2)
            e['ext'] = e['box']
    # frames: union of their contents, widened to fit the operator and condition
    cur = None
    for e in events:
        if e['k'] == 'open':
            cur = e
            e['items'] = []
            e['branches'] = []
        elif e['k'] == 'branch':
            cur['branches'].append(e)
        elif e['k'] == 'close':
            lo = min(it['ext'][0] for it in cur['items']) - FRAME_PAD
            hi = max(it['ext'][1] for it in cur['items']) + FRAME_PAD
            tab = T.width(cur['op'], 'b') + 10
            condw = max(T.width('[' + c['cond'] + ']') for c in [cur] + cur['branches'])
            want = tab + 8 + min(condw, 110) + 8
            if hi - lo < want:
                hi = lo + want
            cur['box'] = (lo, hi)
            cur['tab'] = tab
            cur['ext'] = (lo, hi)
            e['frame'] = cur
            cur = None
        elif cur is not None:
            cur['items'].append(e)
    left = min([x[i] - boxw[i] / 2 for i in range(n)] + [e['ext'][0] for e in events if 'ext' in e])
    right = max([x[i] + boxw[i] / 2 for i in range(n)] + [e['ext'][1] for e in events if 'ext' in e]
                + [x[-1] + right_extra])
    return x, boxw, left, right


def build(name, parts, events, T):
    best = None
    for c in range(280, 39, -5):   # the wrap width that needs the fewest text lines
        x, boxw, left, right = layout(parts, events, T, c)
        if right - left <= MAXW:
            lines = sum(len(e['lines']) for e in events if e['k'] in ('msg', 'note'))
            if best is None or (lines, right - left) < best[0]:
                best = ((lines, right - left), c)
    if best is None:
        raise Unsupported(f'{name}: no layout fits in {MAXW} pt')
    cap = best[1]
    x, boxw, left, right = layout(parts, events, T, cap)
    n = len(parts)
    out = []          # tikz commands, y grows downwards in this code (negated on output)
    cuts = [[] for _ in range(n)]   # y intervals where a lifeline is interrupted
    texts = []        # (x0, y0, x1, y1) of every text line, to interrupt lifelines

    def P(xv, yv):
        return f'({xv:.2f}pt,{-yv:.2f}pt)'

    def line_text(s, xv, base, st='r', anchor='base'):
        w = T.width(s, st)
        x0 = xv - w / 2 if anchor == 'base' else xv
        texts.append((x0, base - ASC, x0 + w, base + DESC))
        out.append(f'\\node[anchor={anchor},inner sep=0,font=\\f{st}] at {P(xv, base)} {{{esc(s)}}};')

    # participant boxes
    hl = max(len(p['lines']) for p in parts)
    text_top = PAD + LOGO_PT + 4          # logo centred above the name, same place in every box
    H = max([text_top + ASC + (hl - 1) * LEAD + DESC + PAD]
            + [28 + ASC + DESC + 4 + (len(p['lines']) - 1) * LEAD for p in parts if p['actor']])
    for i, p in enumerate(parts):
        cx = x[i]
        tw = max(T.width(l, 'b') for l in p['lines'])
        k = len(p['lines'])
        if p['actor']:
            top = 2.0
            hx = cx
            out.append(f'\\draw[line width=0.7pt] {P(hx, top + 3.5)} circle (3.5pt);')
            out.append(f'\\draw[line width=0.7pt] {P(hx, top + 7)} -- {P(hx, top + 15)} '
                       f'{P(hx - 6, top + 10)} -- {P(hx + 6, top + 10)} '
                       f'{P(hx - 5.5, top + 22)} -- {P(hx, top + 15)} -- {P(hx + 5.5, top + 22)};')
            base0 = H - 4 - DESC - (k - 1) * LEAD
            for j, l in enumerate(p['lines']):
                line_text(l, cx, base0 + j * LEAD, 'b')
        else:
            x0, x1 = cx - boxw[i] / 2, cx + boxw[i] / 2
            out.append(f'\\draw[line width=0.6pt,draw=black!75,fill=black!4,rounded corners=1.5pt] '
                       f'{P(x0, 0)} rectangle {P(x1, H)};')
            slug = slug_for(p['label'])
            if slug:
                out.append(f'\\node[inner sep=0] at {P(cx, PAD + LOGO_PT / 2)} '
                           f'{{\\techlogo[{LOGO_PT / 24:.3f}]{{{slug}}}}};')
            base0 = text_top + ASC
            for j, l in enumerate(p['lines']):
                line_text(l, cx, base0 + j * LEAD, 'b')
    y = H + 10.0
    frame = None
    for e in events:
        k = e['k']
        if k == 'msg':
            a, b = e['a'], e['b']
            num = e['num']
            if a == b:
                xa = x[a]
                lx = xa + (R + 4 if num is not None else 8)
                base = y + ASC
                for j, l in enumerate(e['lines']):
                    line_text(l, lx, base + j * LEAD, anchor='base west')
                ay = base + (len(e['lines']) - 1) * LEAD + DESC + 4.5
                s0 = xa + (R if num is not None else 0)
                out.append(f'\\draw[{arrow_style(e["style"])}] {P(s0, ay)} -- {P(xa + 26, ay)} -- '
                           f'{P(xa + 26, ay + 12)} -- {P(xa + 0.3, ay + 12)};')
                if num is not None:
                    circle(out, cuts[a], xa, ay, num, P)
                y = ay + 12 + 10.5
            else:
                mid = (x[a] + x[b]) / 2
                base = y + ASC
                for j, l in enumerate(e['lines']):
                    line_text(l, mid, base + j * LEAD)
                ay = base + (len(e['lines']) - 1) * LEAD + DESC + 4.5
                d = 1 if x[b] > x[a] else -1
                s0 = x[a] + d * (R if num is not None else 0)
                if e['style'] == 'lost':
                    xe = x[b] - d * 1.0
                    out.append(f'\\draw[line width=0.6pt] {P(s0, ay)} -- {P(xe, ay)};')
                    out.append(f'\\draw[line width=0.9pt] {P(xe - 3.2, ay - 3.2)} -- {P(xe + 3.2, ay + 3.2)} '
                               f'{P(xe - 3.2, ay + 3.2)} -- {P(xe + 3.2, ay - 3.2)};')
                else:
                    out.append(f'\\draw[{arrow_style(e["style"])}] {P(s0, ay)} -- {P(x[b], ay)};')
                if num is not None:
                    circle(out, cuts[a], x[a], ay, num, P)
                y = ay + 10.5
        elif k == 'note':
            x0, x1 = e['box']
            top = y + 1
            nl = len(e['lines'])
            bot = top + 4 + ASC + (nl - 1) * LEAD + DESC + 4
            out.append(f'\\draw[line width=0.5pt,draw=black!55,fill=yellow!9] {P(x0, top)} rectangle {P(x1, bot)};')
            for i in range(n):
                if x0 - 2 <= x[i] <= x1 + 2:
                    cuts[i].append((top - 0.5, bot + 0.5))
            for j, l in enumerate(e['lines']):
                out.append(f'\\node[anchor=base,inner sep=0,font=\\fr] at {P((x0 + x1) / 2, top + 4 + ASC + j * LEAD)} {{{esc(l)}}};')
            y = bot + 10.5
        elif k == 'open':
            frame = e
            fx0, fx1 = e['box']
            e['top'] = y
            tab = e['tab']
            base = y + 3.5 + ASC
            out.append(f'\\node[anchor=base west,inner sep=0,font=\\fb] at {P(fx0 + 5, base)} {{{e["op"]}}};')
            th = base + DESC + 3
            out.append(f'\\draw[line width=0.5pt] {P(fx0, th)} -- {P(fx0 + tab - 4, th)} -- '
                       f'{P(fx0 + tab, th - 4)} -- {P(fx0 + tab, y)};')
            cond_x = fx0 + tab + 6
            lines = T.wrap('[' + e['cond'] + ']', fx1 - cond_x - 6)
            for j, l in enumerate(lines):
                line_text(l, cond_x, base + j * LEAD, anchor='base west')
            for i in range(n):
                if fx0 <= x[i] <= fx0 + tab + 1:
                    cuts[i].append((y, th + 0.5))
            y = max(th, base + (len(lines) - 1) * LEAD + DESC) + 10
        elif k == 'branch':
            fx0, fx1 = frame['box']
            sep = y - 2
            frame.setdefault('seps', []).append(sep)
            base = sep + 3.5 + ASC
            lines = T.wrap('[' + e['cond'] + ']', fx1 - fx0 - 12)
            for j, l in enumerate(lines):
                line_text(l, fx0 + 6, base + j * LEAD, anchor='base west')
            y = base + (len(lines) - 1) * LEAD + DESC + 10
        elif k == 'close':
            f = e['frame']
            fx0, fx1 = f['box']
            bot = y - 3
            out.insert(0, f'\\draw[line width=0.5pt] {P(fx0, f["top"])} rectangle {P(fx1, bot)};')
            for s in f.get('seps', []):
                out.insert(0, f'\\draw[line width=0.5pt,dash pattern=on 3pt off 2pt] {P(fx0, s)} -- {P(fx1, s)};')
            frame = None
            y = bot + 10.5
    end = y - 4
    # lifelines, interrupted wherever text or a note crosses them
    for i in range(n):
        iv = list(cuts[i])
        for (x0, y0, x1, y1) in texts:
            if x0 - 3.5 <= x[i] <= x1 + 3.5 and y0 > H:
                iv.append((y0 - 3.5, y1 + 3.5))
        iv.sort()
        segs, s = [], H
        for (a, b) in iv:
            if a > s:
                segs.append((s, a))
            s = max(s, b)
        if end > s:
            segs.append((s, end))
        for (a, b) in segs:
            if b - a > 0.5:
                out.insert(0, f'\\draw[line width=0.5pt,draw=black!50,dash pattern=on 2.5pt off 2pt] '
                              f'{P(x[i], a)} -- {P(x[i], b)};')
    tex = (PREAMBLE + '\\input{tech-logos.tex}\n'
           + ''.join(f'\\newcommand{{\\f{k}}}{{{v}}}\n' for k, v in FONTS.items())
           + '\\begin{document}\n\\begin{tikzpicture}\n' + '\n'.join(out)
           + '\n\\end{tikzpicture}\n\\end{document}\n')
    return tex, {'cap': cap, 'width': right - left, 'height': end}


def arrow_style(st):
    if st == 'call':
        return 'line width=0.6pt,-{Triangle[length=5pt,width=4.4pt]}'
    if st == 'reply':
        return 'line width=0.6pt,dash pattern=on 3pt off 2pt,-{Straight Barb[length=4.5pt,width=6pt]}'
    raise ValueError(st)


def circle(out, cut, xv, ay, num, P):
    out.append(f'\\node[circle,fill=black!80,text=white,inner sep=0,minimum size={2 * R}pt,font=\\fn] '
               f'at {P(xv, ay)} {{{num}}};')
    cut.append((ay - R - 2, ay + R + 2))


def split(parts, events, step):
    """Cut a diagram before message number step (with the notes and frame openings that
    lead into it); each part keeps only the participants it uses, in the source order."""
    k = next(i for i, e in enumerate(events) if e['k'] == 'msg' and e['num'] == step)
    while k and events[k - 1]['k'] in ('note', 'open'):
        k -= 1
    out = []
    for evs in (events[:k], events[k:]):
        depth = 0
        for e in evs:
            depth += {'open': 1, 'close': -1}.get(e['k'], 0)
            if depth < 0:
                raise Unsupported('a frame crosses the split point')
        if depth:
            raise Unsupported('a frame crosses the split point')
        used = set()
        for e in evs:
            used |= {e['a'], e['b']} if e['k'] == 'msg' else set(e.get('over', []))
        keep = [i for i in range(len(parts)) if i in used]
        new = {old: j for j, old in enumerate(keep)}
        evs = [dict(e) for e in evs]
        for e in evs:
            if e['k'] == 'msg':
                e['a'], e['b'] = new[e['a']], new[e['b']]
            elif e['k'] == 'note':
                e['over'] = [new[i] for i in e['over']]
        out.append(([dict(parts[i]) for i in keep], evs))
    return out


def main(names):
    tmp = tempfile.mkdtemp(prefix='seq-tikz-')
    shutil.copy(os.path.join(HERE, 'tech-logos.tex'), tmp)
    jobs = []
    for nm in names:
        parts, events = parse(os.path.join(HERE, f'seq-{nm}.mmd'))
        if nm in SPLIT:
            for suffix, piece in zip('ab', split(parts, events, SPLIT[nm])):
                jobs.append((f'{nm}-{suffix}',) + piece)
        else:
            jobs.append((nm, parts, events))
    words = set()
    for _, parts, events in jobs:
        words |= all_words(parts, events)
    T = Text(measure(words, tmp))
    for nm, parts, events in jobs:
        tex, info = build(nm, parts, events, T)
        open(os.path.join(tmp, f'seq-{nm}.tex'), 'w', encoding='utf8').write(tex)
        run_tex(tmp, f'seq-{nm}')
        shutil.copy(os.path.join(tmp, f'seq-{nm}.pdf'), os.path.join(HERE, f'seq-{nm}.pdf'))
        print(f'seq-{nm}.pdf  width {info["width"]:.0f} pt  height {info["height"]:.0f} pt  wrap {info["cap"]} pt')
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main(sys.argv[1:] or NAMES)
