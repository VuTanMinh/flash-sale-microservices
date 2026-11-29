"""Figure 4.11, order state machine, from report/figures/state-machine.mmd -> diagrams/state-machine.html.

The source's states, transitions (with their labels) and note are read from the file;
their places are set in PLACE. A transition or state without a place stops the run.
"""
import os
import re

import shapes as D
import style as S

HERE = os.path.dirname(os.path.abspath(__file__))
SW, SH = 176, 36              # state box
PLACE = {                     # centre of each state; [*]start and [*]end are the markers
    '[*]start': (300, 16), 'PendingStock': (300, 84),
    'Confirmed': (300, 204), 'Processing': (300, 316), 'Completed': (300, 428),
    'Rejected': (100, 428), 'ProcessingFailed': (500, 428), '[*]end': (300, 528),
}


def parse(path):
    lines = open(path, encoding='utf8').read().splitlines()
    assert lines[0].strip() == 'stateDiagram-v2'
    trans, note, i = [], None, 1
    while i < len(lines):
        s = lines[i].strip()
        i += 1
        if not s:
            continue
        m = re.fullmatch(r'(\[\*\]|\w+) --> (\[\*\]|\w+)(?:: (.+))?', s)
        if m:
            a = '[*]start' if m.group(1) == '[*]' else m.group(1)
            b = '[*]end' if m.group(2) == '[*]' else m.group(2)
            trans.append((a, b, m.group(3)))
            continue
        m = re.fullmatch(r'note right of (\w+)', s)
        if m:
            body = []
            while lines[i].strip() != 'end note':
                body.append(lines[i].strip())
                i += 1
            i += 1
            note = (m.group(1), body)
            continue
        raise SystemExit(f'state-machine.mmd: construct not supported: {s!r}')
    return trans, note


def build():
    trans, note = parse(os.path.join(S.FIG, 'state-machine.mmd'))
    states = {s for t in trans for s in t[:2]}
    missing = states - set(PLACE)
    if missing:
        raise SystemExit(f'no place for {missing}')
    nodes, wires, labels = [], [], []
    for s in states:
        cx, cy = PLACE[s]
        if s == '[*]start':
            nodes.append(f'<circle cx="{cx}" cy="{cy}" r="9" fill="{S.INK}"/>')
        elif s == '[*]end':
            nodes.append(f'<circle cx="{cx}" cy="{cy}" r="11" fill="{S.PAPER}" stroke="{S.INK}" stroke-width="1.4"/>'
                         f'<circle cx="{cx}" cy="{cy}" r="6" fill="{S.INK}"/>')
        else:
            kind = 'focal' if s == 'PendingStock' else 'backend'
            fill, stroke = (S.ACCENT_TINT, S.ACCENT) if kind == 'focal' else (S.PAPER, S.INK)
            nodes.append(f'<rect x="{cx - SW / 2}" y="{cy - SH / 2}" width="{SW}" height="{SH}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1"/>')
            nodes.append(S.text(cx, cy + 4.5, s, S.NAME, True, anchor='middle'))

    def edge(s, side):
        cx, cy = PLACE[s]
        if s.startswith('[*]'):
            r = 9 if s == '[*]start' else 11
            return {'top': (cx, cy - r), 'bottom': (cx, cy + r), 'left': (cx - r, cy), 'right': (cx + r, cy)}[side]
        return {'top': (cx, cy - SH / 2), 'bottom': (cx, cy + SH / 2), 'left': (cx - SW / 2, cy), 'right': (cx + SW / 2, cy)}[side]

    drawn = set()
    for a, b, lab in trans:
        (ax, ay), (bx, by) = PLACE[a], PLACE[b]
        if ax == bx:                        # straight down
            pts = [edge(a, 'bottom'), edge(b, 'top')]
            lx, ly, anchor = ax + 12, (pts[0][1] + pts[1][1]) / 2 + 4, 'start'
        elif by > ay and b != '[*]end':     # leave sideways, then down into the target
            p0 = edge(a, 'left' if bx < ax else 'right')
            pts = [p0, (bx, p0[1]), edge(b, 'top')]
            lx, ly, anchor = bx + 12, (p0[1] + pts[2][1]) / 2 + 4, 'start'
        else:                               # down from the state, then across into the final marker
            p0 = edge(a, 'bottom')
            pts = [p0, (ax, by), edge(b, 'left' if ax < bx else 'right')]
            lx = None
        wires.append(D.wire(pts, color=S.INK if lab else S.MUTED, marker='arrow-ink' if lab else 'arrow'))
        if lab and lx is not None:
            labels.append(D.label(lx, ly, [lab], anchor=anchor))
        drawn.add((a, b, lab))
    if note:
        s, body = note
        cx, cy = PLACE[s]
        nw = max(S.width(l, boxed=True) for l in body) + 20
        nh = 12 + D.LINE * len(body)
        # the note sits above its state, in the free space right of the main column
        nx0, ny0 = cx - nw / 2, cy - SH / 2 - 36 - nh
        wires.append(f'<path d="M{cx},{ny0 + nh} V{cy - SH / 2}" stroke="{S.MUTED}" stroke-width="1" stroke-dasharray="4,3"/>')
        nodes.append(f'<rect x="{nx0}" y="{ny0}" width="{nw}" height="{nh}" rx="4" fill="{S.PAPER2}" stroke="rgba(31,36,48,0.35)" stroke-width="1"/>')
        for j, l in enumerate(body):
            nodes.append(S.text(cx, ny0 + 6 + D.ASC + 2 + j * D.LINE, l, anchor='middle', fill=S.INK))
        bottom = ny0 + nh
    return '\n'.join(wires + labels + nodes), 604, max(bottom, PLACE['[*]end'][1] + 12) + 8, trans


if __name__ == '__main__':
    body, w, h, trans = build()
    out = os.path.join(HERE, 'state-machine.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'state-machine', 'Order state machine',
        f'Six order states and {len(trans)} transitions, from acceptance to the final states; ProcessingFailed has no incoming transition.',
        w, h, body))
    print(out, w, h)
