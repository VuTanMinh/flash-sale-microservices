"""Draft figure for Section 5.12: defects found during development, grouped by mechanism
-> defects-by-mechanism.html. Each entry: what the defect was, the fix, and the check that now guards it
(verifier or unit tests with their passed count, a mark where a committed negative control exists, and the
test-plan cases). No dates or schedule. Every label is listed with its source in SOURCES.md."""
import os
import sys

import style as S   # noqa: E402

W = 604
COLS = [(8, 96), (112, 190), (312, 152), (474, 126)]   # (left, width): mechanism, defect, fix, guard
LH, PAD, DOT = 15, 7, 3.2
ARROW = '\u2192'
FILL_OK = '#2e7d32'

# (mechanism or None to continue the group, defect, fix, (check, count, negative control), test-plan cases)
ROWS = [
    ('Order intake', 'Same-key requests that lost the unique-index race got HTTP 500',
     'Catch 23505 and re-read the winning order', ('order-api', 30, False), 'TP-A05, A07'),
    ('Outbox and publication', 'A message with no binding was dropped, yet marked published',
     'Bind required queues; mandatory: true, confirms', ('publication', 18, False), 'TP-O02'),
    ('Stock reservation', 'Any database error was taken as a duplicate; the result was lost',
     'Only a unique-key violation (23505) is a duplicate', ('cross-store', 11, False), 'TP-I03'),
    (None, 'A replay of a NOT_OPEN rejection could deduct stock after warm-up',
     'Look up the stored result before reserve.lua', ('unit tests', 3, True), 'TP-I04'),
    ('Correctness validator', 'Two of its four checks could never fail: PASS on a double deduction',
     'Rewritten checks; no data is INCONCLUSIVE', ('validator', 28, True), 'TP-W02'),
    ('Delivery ordering', 'OrderProcessed before the stock result was dead-lettered and lost',
     'Delayed retries of 2, 4 and 8~s, then the DLQ', ('delivery-ordering', 44, True), 'TP-M02'),
    ('Consumers and reconciliation', 'Serial result handling, short reconciliation timeout: long drains',
     f'Consumers 1{ARROW}4, timeout 30{ARROW}120~s, Worker 32{ARROW}20', ('EC2 confirmation', None, False),
     'TP-X07, X08'),
    ('Process Worker', 'A full queue could outlast the retry ladder: message dead-lettered',
     'Wait for queue capacity on a refused publish', ('unit tests', 7, False), 'TP-X14'),
]


def wrap(s, maxw, bold=False):
    """Wrap at spaces only; '~' is a space that never breaks."""
    lines, cur = [], ''
    for word in s.split(' '):
        cand = (cur + ' ' + word) if cur else word
        if cur and S.width(cand.replace('~', ' '), S.LABEL, bold) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    lines.append(cur)
    return [l.replace('~', ' ') for l in lines]


def cell(x, top, lines, bold=False, fill=None):
    return [S.text(x, top + PAD + 9 + k * LH, t, S.LABEL, bold, fill=fill or S.INK) for k, t in enumerate(lines)]


def guard(x, top, check, n, neg, tp):
    name, cnt = check, n
    out = []
    base = top + PAD + 9
    lines = wrap(name, COLS[3][1] - (30 if cnt is not None else 0))
    for k, t in enumerate(lines):
        out.append(S.text(x, base + k * LH, t, S.LABEL))
    last = lines[-1]
    y = base + (len(lines) - 1) * LH
    if cnt is not None:
        nx = x + S.width(last, S.LABEL) + 4
        out.append(S.text(nx, y, str(cnt), S.LABEL, True, fill=FILL_OK))
        if neg:
            out.append(f'<circle cx="{nx + S.width(str(cnt), S.LABEL, True) + 6:.1f}" cy="{y - 4.2:.1f}" r="{DOT}" fill="{S.ACCENT}"/>')
    out.append(S.text(x, y + LH, tp, S.LABEL, fill=S.SOFT))
    return out, len(lines) + 1


def build():
    out = []
    hy = 20
    for (x, _), h in zip(COLS, ['Mechanism', 'Defect found', 'Fix', 'Guarding check']):
        out.append(S.text(x, hy, h, S.TAG, True, fill=S.SOFT))
    y = hy + 10
    out.append(f'<line x1="4" y1="{y}" x2="{W - 4}" y2="{y}" stroke="{S.MUTED}" stroke-width="1"/>')
    # rows grouped by mechanism; a group is shaded as one band
    groups, cur = [], None
    for r in ROWS:
        if r[0] is not None:
            cur = [r]
            groups.append(cur)
        else:
            cur.append(r)
    for gi, grp in enumerate(groups):
        g_top = y
        parts = []
        for ri, (mech, defect, fix, check, tp) in enumerate(grp):
            dl = wrap(defect, COLS[1][1])
            fl = wrap(fix, COLS[2][1])
            gsvg, gn = guard(COLS[3][0], y, *check, tp)
            n = max(len(dl), len(fl), gn)
            if ri == 0:
                ml = wrap(mech, COLS[0][1], bold=True)
                parts += cell(COLS[0][0], y, ml, bold=True)
                n = max(n, len(ml))
            else:
                parts.append(f'<line x1="{COLS[1][0]}" y1="{y}" x2="{W - 4}" y2="{y}" stroke="{S.RULE}" stroke-width="1"/>')
            parts += cell(COLS[1][0], y, dl) + cell(COLS[2][0], y, fl) + gsvg
            y += 2 * PAD + 9 + (n - 1) * LH + 4
        if gi % 2 == 0:
            out.append(f'<rect x="4" y="{g_top:.1f}" width="{W - 8}" height="{y - g_top:.1f}" fill="{S.PAPER2}"/>')
        out += parts
    out.append(f'<line x1="4" y1="{y}" x2="{W - 4}" y2="{y}" stroke="{S.MUTED}" stroke-width="1"/>')
    ly = y + 18
    out.append(f'<circle cx="{COLS[0][0] + 3}" cy="{ly - 4}" r="{DOT}" fill="{S.ACCENT}"/>')
    out.append(S.text(COLS[0][0] + 11, ly, 'committed negative control: a deliberate break makes the check fail.'
                      '  Green: checks or tests passed', S.TAG, fill=S.MUTED))
    return '\n'.join(out), W, ly + 8


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'defects-by-mechanism.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'defects-by-mechanism', 'Defects found during development, by mechanism',
        'For each mechanism: the defects found while building it, the fix, and the check that now guards each fix.',
        w, h, body))
    print(out, w, h)
