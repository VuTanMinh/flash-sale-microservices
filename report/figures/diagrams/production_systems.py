"""Draft figure for Section 2.1: the three production flash-sale systems of the paragraph "Production flash-sale
systems" set against this study -> production-systems.html. Rows: the four building blocks the paragraph names and
what each account reports. A cell is filled only where that paragraph says so; otherwise it reads "not described".
Citation numbers as printed in report.pdf. The "This study" column (accent, the focal element) uses the same
paragraph and the report's own design wording. SOURCES.md gives the line of each label and number."""
import os
import sys

import style as S   # noqa: E402

X0 = 4
LABEL_W = 170
COL_WS = [108, 104, 102, 116]   # the focal column is widest; 4 units spare at the right edge
COL_X = [LABEL_W + sum(COL_WS[:i]) for i in range(len(COL_WS))]
LH = 14             # line pitch inside a cell
PAD = 5             # padding above and below the text of a row

COLS = [('Alibaba', '[19], [2]'), ('Shopify', '[40], [41]'), ('Amazon', '[43]'), ('This study', '')]

ND = None           # "not described"
GROUPS = [
    ('Building blocks described', [
        (['Atomic in-memory reservation'],
         [['Redis + Lua [2]'], ND, ND, ['Redis Lua script']]),
        (['Processing behind a queue'],
         [['RocketMQ [2]'], ND, ND, ['RabbitMQ']]),
        (['Admission control at the edge'],
         [['traffic limitation [2]'], ['leaky bucket [40]'], ND,
          ['Nginx rate limit,', 'admission limits']]),
        (['Idempotent retries'],
         [ND, ['idempotency key', 'per payment [41]'], ND, ['idempotency keys,', 'Inbox tables']]),
    ]),
    ('What the account reports', [
        (['Peak rates'],
         [['491,000 sales/s [19]', '583,000 tx/s [2]'], ND, ['146 million', 'requests/s [43]'],
          ['up to 400/s offered,', 'one EC2 host']]),
        (['Comparison with a', 'synchronous baseline'],
         [ND, ND, ND, ['66 official runs']]),
        (['Correctness invariants stated'],
         [ND, ND, ND, ['checked every run']]),
    ]),
]


def cell(cx, top, lines, accent):
    """A filled mark and its text lines, centred in the cell; None gives a muted 'not described'."""
    if lines is None:
        return S.text(cx, top + PAD + 10, 'not described', S.TAG, anchor='middle', fill='#7a8394')
    w = max(S.width(l, S.TAG) for l in lines)
    x0 = cx - (w + 12) / 2
    color = S.ACCENT if accent else S.INK
    out = [f'<circle cx="{x0 + 4:.1f}" cy="{top + PAD + 6:.1f}" r="3.5" fill="{color}"/>']
    for j, l in enumerate(lines):
        out.append(S.text(x0 + 12, top + PAD + 10 + j * LH, l, S.TAG, fill=S.INK))
    return '\n'.join(out)


def build():
    out, body = [], []
    W = LABEL_W + sum(COL_WS)
    # header
    for i, (name, cite) in enumerate(COLS):
        cx = COL_X[i] + COL_WS[i] / 2
        focal = name == 'This study'
        out.append(S.text(cx, 16, name, S.NAME, True, anchor='middle', fill=S.ACCENT if focal else S.INK))
        if cite:
            out.append(S.text(cx, 31, cite, S.TAG, anchor='middle', fill=S.MUTED))
    y = 40
    top = y
    out.append(f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="{S.INK}" stroke-width="1"/>')
    for gi, (title, rows) in enumerate(GROUPS):
        body.append(S.text(X0, y + 15, title, S.TAG, True, fill=S.SOFT))
        y += 20
        for ri, (label, cells) in enumerate(rows):
            n = max([len(label)] + [len(c) for c in cells if c])
            h = 2 * PAD + 12 + (n - 1) * LH
            for j, l in enumerate(label):
                body.append(S.text(X0, y + PAD + 10 + j * LH, l, S.LABEL))
            for i, c in enumerate(cells):
                body.append(cell(COL_X[i] + COL_WS[i] / 2, y, c, accent=(i == len(COLS) - 1)))
            y += h
            last = gi == len(GROUPS) - 1 and ri == len(rows) - 1
            if not last:
                body.append(f'<line x1="0" y1="{y:.1f}" x2="{W}" y2="{y:.1f}" stroke="{S.RULE}" stroke-width="1"/>')
    bot = y
    # tint behind the focal column, column separators
    xs, xw = COL_X[-1], COL_WS[-1]
    out.insert(0, f'<rect x="{xs}" y="{top}" width="{xw}" height="{bot - top:.1f}" fill="{S.ACCENT_TINT}"/>')
    for i in range(len(COLS)):
        x = COL_X[i]
        out.append(f'<line x1="{x}" y1="{top}" x2="{x}" y2="{bot:.1f}" stroke="{S.RULE}" stroke-width="1"/>')
    out += body
    out.append(f'<line x1="0" y1="{bot:.1f}" x2="{W}" y2="{bot:.1f}" stroke="{S.INK}" stroke-width="1"/>')
    # legend
    ly = bot + 22
    out.append(f'<circle cx="{X0 + 4}" cy="{ly - 4}" r="3.5" fill="{S.INK}"/>')
    t1 = 'described in the published account (citation)'
    out.append(S.text(X0 + 12, ly, t1, S.TAG, fill=S.MUTED))
    lx = X0 + 12 + S.width(t1, S.TAG) + 22
    t2 = 'not described'
    out.append(S.text(lx, ly, t2, S.TAG, fill='#7a8394'))
    out.append(S.text(lx + S.width(t2, S.TAG) + 8, ly, 'in that account', S.TAG, fill=S.MUTED))
    lx += S.width(t2 + ' in that account', S.TAG) + 30
    out.append(S.text(lx, ly, 'tx/s = transactions per second', S.TAG, fill=S.MUTED))
    return '\n'.join(out), W, ly + 10


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'production-systems.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'production-systems', 'Published production flash-sale systems and this study',
        'Which building blocks the published accounts of Alibaba, Shopify and Amazon describe, and what each reports, '
        'set against this study: only this study compares with a synchronous baseline and states its correctness invariants.',
        w, h, body))
    print(out, w, h)
