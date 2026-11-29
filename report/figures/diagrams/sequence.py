"""Sequence diagrams of the report, drawn from the .mmd sources in report/figures.

Reads seq-<name>.mmd with the parser and column layout of seq_tikz.py (the same subset of
the Mermaid sequence syntax; anything else stops the run) and writes
diagrams/seq-<name>.html: participant boxes with the logo above the name, dashed
lifelines, calls as solid arrows, replies as dashed arrows, a failed call ending in a
cross, step numbers in circles at the start of each arrow, notes, and loop, alt and par
frames with the operator in a tab. Message texts are never shortened; long ones wrap.

    python report/figures/diagrams/sequence.py [name ...]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import seq_tikz as L          # parser and column layout
import style as S

# the layout's measures, in SVG units (one unit prints as 0.75 pt)
L.MAXW = S.MAXW
L.LEAD = 16.0
L.ASC, L.DESC = 9.0, 3.0
L.R = 10.0
L.LOGO_PT = S.LOGO
L.PAD = 8.0
L.PLABEL = 100.0
L.NOTEW = 210.0
L.COLGAP = 16.0
L.MARGIN = 10.0
L.FRAME_PAD = 12.0
SIZES = {'r': (S.LABEL, False), 'b': (S.NAME, True), 'n': (S.NUM, True)}
GAP = 6.0       # clear space between a label's last line and its arrow


class Measure:
    def width(self, s, st='r'):
        size, bold = SIZES[st]
        return S.width(s, size, bold, boxed=st == 'b')

    def wrap(self, s, maxw, st='r'):
        size, bold = SIZES[st]
        return S.wrap(s, maxw, size, bold, boxed=st == 'b')

    def block(self, pieces, maxw, st='r'):
        lines = []
        for p in pieces:
            lines += self.wrap(p, maxw, st)
        return lines, max(self.width(l, st) for l in lines)


T = Measure()


def draw(name, parts, events):
    best = None
    for c in range(320, 47, -4):    # the wrap width that needs the fewest text lines
        x, boxw, left, right = L.layout(parts, events, T, c)
        if right - left <= S.MAXW - 8:
            lines = sum(len(e['lines']) for e in events if e['k'] in ('msg', 'note'))
            if best is None or (lines, right - left) < best[0]:
                best = ((lines, right - left), c)
    if best is None:
        raise L.Unsupported(f'{name}: no layout fits in {S.MAXW} units')
    cap = best[1]
    x, boxw, left, right = L.layout(parts, events, T, cap)
    off = 4 - left                       # 4 units of margin on the left
    x = [v + off for v in x]
    for e in events:
        for k in ('ext', 'box'):
            if k in e:
                e[k] = (e[k][0] + off, e[k][1] + off)
    W = right - left + 8
    n = len(parts)
    # a frame must hold its self-call labels at the checker's text budget, not only as drawn
    for e in events:
        if e['k'] == 'open':
            for it in e['items']:
                if it['k'] == 'msg' and it['a'] == it['b']:
                    lead = L.R + 6 if it['num'] is not None else 8
                    need = x[it['a']] + lead + max(S.width(l, boxed=True) for l in it['lines']) + 10
                    if need > e['box'][1]:
                        e['box'] = (e['box'][0], need)
                        W = max(W, need + 4)
    R, LEAD, ASC, DESC = L.R, L.LEAD, L.ASC, L.DESC
    frames, lifelines, arrows, labels, nodes = [], [], [], [], []
    cuts = [[] for _ in range(n)]
    texts = []

    def label(s, xv, base, anchor='middle', size=S.LABEL, bold=False, fill=S.INK):
        w = S.width(s, size, bold)
        x0 = xv - w / 2 if anchor == 'middle' else xv
        texts.append((x0, base - ASC, x0 + w, base + DESC))
        labels.append(S.text(xv, base, s, size, bold, anchor=anchor, fill=fill))

    # participants: logo centred above the name, the same place in every box
    hl = max(len(p['lines']) for p in parts)
    text_top = L.PAD + S.LOGO + 6
    H = max([text_top + 10 + (hl - 1) * LEAD + DESC + L.PAD]
            + [34 + 10 + (len(p['lines']) - 1) * LEAD + DESC + 4 for p in parts if p['actor']])
    for i, p in enumerate(parts):
        cx = x[i]
        k = len(p['lines'])
        if p['actor']:
            nodes.append(f'<g class="actor" stroke="{S.INK}" stroke-width="1.4" fill="none">'
                         f'<circle cx="{cx:.2f}" cy="8" r="5"/>'
                         f'<path d="M{cx:.2f},13 V25 M{cx - 9:.2f},18 H{cx + 9:.2f} M{cx - 8:.2f},34 L{cx:.2f},25 L{cx + 8:.2f},34"/></g>')
            base0 = H - 4 - DESC - (k - 1) * LEAD
            for j, l in enumerate(p['lines']):
                nodes.append(S.text(cx, base0 + j * LEAD, l, S.NAME, True, anchor='middle'))
        else:
            x0 = cx - boxw[i] / 2
            nodes.append(f'<rect x="{x0:.2f}" y="0.5" width="{boxw[i]:.2f}" height="{H - 1:.2f}" rx="6" '
                         f'fill="{S.PAPER}" stroke="{S.INK}" stroke-width="1"/>')
            slug = L.slug_for(p['label'])
            if slug:
                nodes.append(S.logo(slug, cx, L.PAD + S.LOGO / 2))
            for j, l in enumerate(p['lines']):
                nodes.append(S.text(cx, text_top + 10 + j * LEAD, l, S.NAME, True, anchor='middle'))
    y = H + 10.0
    frame = None
    for e in events:
        k = e['k']
        if k == 'msg':
            a, b, num = e['a'], e['b'], e['num']
            dash = ' stroke-dasharray="5,4"' if e['style'] == 'reply' else ''
            if a == b:
                xa = x[a]
                lx = xa + (R + 6 if num is not None else 8)
                base = y + ASC
                for j, l in enumerate(e['lines']):
                    label(l, lx, base + j * LEAD, anchor='start')
                ay = base + (len(e['lines']) - 1) * LEAD + DESC + GAP
                s0 = xa + (R if num is not None else 0)
                arrows.append(f'<path d="M{s0:.2f},{ay:.2f} H{xa + 28:.2f} V{ay + 14:.2f} H{xa + 1:.2f}" fill="none" '
                              f'stroke="{S.MUTED}" stroke-width="1.2"{dash} marker-end="url(#arrow)"/>')
                if num is not None:
                    circle(nodes, cuts[a], xa, ay, num, R)
                y = ay + 14 + 12
            else:
                mid = (x[a] + x[b]) / 2
                base = y + ASC
                for j, l in enumerate(e['lines']):
                    label(l, mid, base + j * LEAD)
                ay = base + (len(e['lines']) - 1) * LEAD + DESC + GAP
                d = 1 if x[b] > x[a] else -1
                s0 = x[a] + d * (R if num is not None else 0)
                if e['style'] == 'lost':
                    xe = x[b] - d * 1.0
                    arrows.append(f'<line x1="{s0:.2f}" y1="{ay:.2f}" x2="{xe:.2f}" y2="{ay:.2f}" stroke="{S.MUTED}" stroke-width="1.2"/>')
                    arrows.append(f'<path class="cross" d="M{xe - 4.5:.2f},{ay - 4.5:.2f} L{xe + 4.5:.2f},{ay + 4.5:.2f} '
                                  f'M{xe - 4.5:.2f},{ay + 4.5:.2f} L{xe + 4.5:.2f},{ay - 4.5:.2f}" stroke="{S.INK}" stroke-width="1.6"/>')
                else:
                    xe = x[b] - d * 1.0
                    arrows.append(f'<line x1="{s0:.2f}" y1="{ay:.2f}" x2="{xe:.2f}" y2="{ay:.2f}" stroke="{S.MUTED}" '
                                  f'stroke-width="1.2"{dash} marker-end="url(#arrow)"/>')
                if num is not None:
                    circle(nodes, cuts[a], x[a], ay, num, R)
                y = ay + 12
        elif k == 'note':
            x0, x1 = e['box']
            need = max(S.width(l, boxed=True) for l in e['lines']) + 16
            if x1 - x0 < need:                     # widen around the same centre
                c = (x0 + x1) / 2
                c = min(max(c, need / 2 + 2), W - need / 2 - 2)    # stay inside the drawing
                x0, x1 = c - need / 2, c + need / 2
            top = y + 2
            nl = len(e['lines'])
            bot = top + 6 + ASC + (nl - 1) * LEAD + DESC + 6
            labels.append(f'<rect x="{x0:.2f}" y="{top:.2f}" width="{x1 - x0:.2f}" height="{bot - top:.2f}" rx="4" '
                          f'fill="{S.PAPER2}" stroke="rgba(31,36,48,0.35)" stroke-width="1"/>')
            for i in range(n):
                if x0 - 2 <= x[i] <= x1 + 2:
                    cuts[i].append((top - 1, bot + 1))
            for j, l in enumerate(e['lines']):
                labels.append(S.text((x0 + x1) / 2, top + 6 + ASC + j * LEAD, l, anchor='middle'))
            y = bot + 12
        elif k == 'open':
            frame = e
            fx0, fx1 = e['box']
            e['top'] = y
            op = e['op'].upper()
            tabw = S.width(op, S.TAG, True, True, 0.12) + 14
            th = 22
            frames.append(f'<rect x="{fx0:.2f}" y="{y:.2f}" width="{tabw:.2f}" height="{th}" rx="2" '
                          f'fill="{S.PAPER}" stroke="rgba(31,36,48,0.40)" stroke-width="1"/>')
            labels.append(S.text(fx0 + tabw / 2, y + 15, op, S.TAG, True, True, anchor='middle', fill=S.MUTED, spacing=0.12))
            cond_x = fx0 + tabw + 8
            lines = S.wrap('[' + e['cond'] + ']', fx1 - cond_x - 8, boxed=True)
            for j, l in enumerate(lines):
                label(l, cond_x, y + 15 + j * LEAD, anchor='start', fill=S.MUTED)
            for i in range(n):
                if fx0 - 2 <= x[i] <= fx0 + tabw + 2:
                    cuts[i].append((y - 1, y + th + 1))
            y = max(y + th, y + 15 + (len(lines) - 1) * LEAD + DESC) + 12
        elif k == 'branch':
            fx0, fx1 = frame['box']
            sep = y - 2
            frame.setdefault('seps', []).append(sep)
            lines = S.wrap('[' + e['cond'] + ']', fx1 - fx0 - 16, boxed=True)
            for j, l in enumerate(lines):
                label(l, fx0 + 8, sep + 6 + ASC + j * LEAD, anchor='start', fill=S.MUTED)
            y = sep + 6 + ASC + (len(lines) - 1) * LEAD + DESC + 12
        elif k == 'close':
            f = e['frame']
            fx0, fx1 = f['box']
            bot = y - 2
            frames.insert(0, f'<rect x="{fx0:.2f}" y="{f["top"]:.2f}" width="{fx1 - fx0:.2f}" height="{bot - f["top"]:.2f}" '
                             f'rx="4" fill="rgba(31,36,48,0.025)" stroke="rgba(31,36,48,0.40)" stroke-width="1"/>')
            for s in f.get('seps', []):
                frames.append(f'<line x1="{fx0 + 8:.2f}" y1="{s:.2f}" x2="{fx1 - 8:.2f}" y2="{s:.2f}" '
                              f'stroke="rgba(31,36,48,0.40)" stroke-width="1" stroke-dasharray="4,3"/>')
            frame = None
            y = bot + 12
    end = y - 4
    for i in range(n):
        iv = list(cuts[i])
        for (x0, y0, x1, y1) in texts:
            if x0 - 4 <= x[i] <= x1 + 4 and y0 > H:
                iv.append((y0 - 4, y1 + 4))
        iv.sort()
        s = H
        for (a, b) in iv + [(end, end)]:
            if a > s + 0.5:
                lifelines.append(f'<line x1="{x[i]:.2f}" y1="{s:.2f}" x2="{x[i]:.2f}" y2="{min(a, end):.2f}" '
                                 f'stroke="rgba(31,36,48,0.45)" stroke-width="1" stroke-dasharray="3,3"/>')
            s = max(s, b)
    body = '\n'.join(frames + lifelines + arrows + labels + nodes)
    return body, W, end + 6, cap


def circle(nodes, cut, xv, ay, num, R):
    nodes.append(f'<g class="step"><circle cx="{xv:.2f}" cy="{ay:.2f}" r="{R}" fill="{S.INK}"/>'
                 + S.text(xv, ay + 3.9, str(num), S.NUM, True, anchor='middle', fill=S.PAPER) + '</g>')
    cut.append((ay - R - 3, ay + R + 3))


TITLES = {
    'happy-path-1': 'Successful order, part 1', 'happy-path-2': 'Successful order, part 2',
    'happy-path-3': 'Successful order, part 3', 'happy-path-4': 'Successful order, part 4',
    'rejection-1': 'Order rejection, part 1', 'rejection-2': 'Order rejection, part 2',
    'rejection-3': 'Order rejection, part 3', 'planned-processing': 'Processing transitions',
    'fail-c0-race': 'Concurrent stock decrements in the baseline', 'fail-cross-store': 'Write failure after Redis reservation',
    'fail-crash-before-ack': 'Consumer crash before acknowledgement', 'fail-broker-down': 'Outbox delivery after a broker outage',
    'fail-publish-before-mark': 'Crash before Outbox marking', 'fail-duplicates': 'Duplicate and out-of-order delivery',
    'fail-retry-dlq': 'Bounded retries and dead-letter replay', 'fail-reconciliation': 'Reconciliation of a lost stock result',
    'fail-worker-killed': 'Process Worker killed during processing', 'fail-overload-refusal': 'Refusal and retry under overload',
}


def main(names):
    out_dir = HERE
    for nm in names:
        parts, events = L.parse(os.path.join(S.FIG, f'seq-{nm}.mmd'))
        jobs = [(f'{nm}-{s}', p) for s, p in zip('ab', L.split(parts, events, L.SPLIT[nm]))] \
            if nm in L.SPLIT else [(nm, (parts, events))]
        for slug, (p, ev) in jobs:
            body, w, h, cap = draw(slug, p, ev)
            if w > S.MAXW:                  # a widened frame: lay out again in less room
                keep = L.MAXW
                L.MAXW = keep - (w - S.MAXW) - 4
                S_MAX = S.MAXW
                S.MAXW = L.MAXW
                p, ev = (L.parse(os.path.join(S.FIG, f'seq-{nm}.mmd')) if slug == nm
                         else dict(zip('ab', L.split(*L.parse(os.path.join(S.FIG, f'seq-{nm}.mmd')), L.SPLIT[nm])))[slug[-1]])
                body, w, h, cap = draw(slug, p, ev)
                L.MAXW, S.MAXW = keep, S_MAX
            title = TITLES[nm] + (f' ({slug[-1]})' if slug != nm else '')
            desc = (f'Sequence of {sum(1 for e in ev if e["k"] == "msg")} messages between '
                    + ', '.join(' '.join(q['label']) for q in p) + '.')
            open(os.path.join(out_dir, f'seq-{slug}.html'), 'w', encoding='utf8').write(
                S.page(f'seq-{slug}', title, desc, w, h, body))
            print(f'seq-{slug}.html  {w:.0f} x {h:.0f}  wrap {cap}')


if __name__ == '__main__':
    main(sys.argv[1:] or L.NAMES)
