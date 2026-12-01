"""Draft figure for Chapter 6 (Performance Testing): the official experiment matrix -> experiment-matrix.html.
Rows: C1, C2, C3 and C4 with 1, 2 and 4 Inventory consumers; columns: the offered rates. Each cell says whether it
ran in the official matrix and how many runs (counted from runs.csv). Below: the naive baseline (not in the matrix),
the supplementary session and the post-freeze back-pressure comparison, and the conditions fixed in every official
run. Every word and number is listed with its source in SOURCES.md."""
import collections
import csv
import os
import sys

import shapes as D  # noqa: E402
import style as S   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(os.path.dirname(HERE), 'official', 'runs.csv')

W = 604
X0 = 4                      # left edge of the grid
LAB_W = 200                 # row-label column
COL_W = 76                  # one offered rate
TOT_W = W - 2 * X0 - LAB_W - 4 * COL_W   # runs per row
HEAD_H, ROW_H = 32, 20
RATES = (50, 100, 200, 400)
ROWS = [('C1', '1', 'C1  Synchronous baseline'),
        ('C2', '1', 'C2  Event-driven design'),
        ('C3', '1', 'C3  Load-shedding design'),
        ('C4', '1', 'C4  Replica design, 1 consumer'),
        ('C4', '2', 'C4  Replica design, 2 consumers'),
        ('C4', '4', 'C4  Replica design, 4 consumers')]

RAN_FILL = 'rgba(46,125,50,0.07)'
RAN_STROKE = '#2e7d32'


def counts():
    c = collections.Counter()
    for r in csv.DictReader(open(RUNS, encoding='utf8')):
        assert r['status'] == 'PASS'
        c[(r['config'], r['replicas'], int(r['rate']))] += 1
    return c


def tline(x, y, runs, size=S.LABEL, fill=S.INK, anchor='start'):
    """One text line of (text, bold) runs."""
    out = f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}">'
    for t, b in runs:
        out += (f'<tspan font-weight="700">' if b else '<tspan>') + S.esc(t) + '</tspan>'
    return out + '</text>'


def build():
    n = counts()
    out = []
    cx = lambda j: X0 + LAB_W + COL_W * j + COL_W / 2          # noqa: E731
    xt = X0 + LAB_W + 4 * COL_W
    # header
    y = 4
    out.append(S.text(X0 + 4, y + 13, 'Official matrix', S.NAME, True))
    out.append(S.text(X0 + 4, y + 28, 'design and Inventory consumers', S.TAG, fill=S.SOFT))
    out.append(S.text(X0 + LAB_W + 2 * COL_W, y + 13, 'Offered rate (requests/s)', S.TAG, anchor='middle', fill=S.SOFT))
    for j, r in enumerate(RATES):
        out.append(S.text(cx(j), y + 28, str(r), S.LABEL, True, anchor='middle'))
    out.append(S.text(xt + TOT_W / 2, y + 28, 'Runs', S.LABEL, True, anchor='middle'))
    top = y + HEAD_H + 2
    out.append(f'<line x1="{X0}" y1="{top - 2}" x2="{W - X0}" y2="{top - 2}" stroke="{S.INK}" stroke-width="0.8"/>')
    col_tot = [0] * 4
    for i, (cfg, rep, name) in enumerate(ROWS):
        ry = top + i * ROW_H
        if i % 2:
            out.append(f'<rect x="{X0}" y="{ry}" width="{W - 2 * X0}" height="{ROW_H}" fill="{S.PAPER2}"/>')
        out.append(S.text(X0 + 4, ry + 14, name, S.LABEL))
        row_tot = 0
        for j, r in enumerate(RATES):
            k = n.get((cfg, rep, r), 0)
            bx, bw, by, bh = X0 + LAB_W + COL_W * j + 5, COL_W - 10, ry + 3, ROW_H - 6
            if k:
                out.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="3" fill="{RAN_FILL}" stroke="{RAN_STROKE}" stroke-width="0.8"/>')
                out.append(S.text(cx(j), ry + 14, f'{k} runs', S.LABEL, anchor='middle'))
            else:
                out.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="3" fill="none" stroke="{S.MUTED}" stroke-width="0.8" stroke-dasharray="3,3"/>')
                out.append(S.text(cx(j), ry + 14, 'not run', S.TAG, anchor='middle', fill=S.SOFT))
            row_tot += k
            col_tot[j] += k
        out.append(S.text(xt + TOT_W / 2, ry + 14, str(row_tot), S.LABEL, anchor='middle'))
    ty = top + len(ROWS) * ROW_H
    out.append(f'<line x1="{X0}" y1="{ty}" x2="{W - X0}" y2="{ty}" stroke="{S.INK}" stroke-width="0.8"/>')
    cells = sum(1 for v in n.values() if v)
    total = sum(n.values())
    out.append(S.text(X0 + 4, ty + 14, f'Total: {cells} cells, each run 3 times', S.LABEL, True))
    for j in range(4):
        out.append(S.text(cx(j), ty + 14, str(col_tot[j]), S.LABEL, anchor='middle'))
    out.append(S.text(xt + TOT_W / 2, ty + 14, str(total), S.LABEL, True, anchor='middle', fill=S.ACCENT))
    assert total == 66 and cells == 22
    y = ty + ROW_H + 2
    out.append(f'<line x1="{X0}" y1="{y - 4}" x2="{W - X0}" y2="{y - 4}" stroke="{S.INK}" stroke-width="0.8"/>')

    # runs outside the official matrix
    lines = [
        [('C0 naive baseline: ', True), ('not in the official matrix; race demonstration only (TP-B01)', False)],
        [('Supplementary: ', True), ('18 runs (6 cells \u00d7 3) on a second host pair, never pooled', False)],
        [('', False), ('C1 at 400/s; C1, C2, C3 at 200/s with stock 2,000; C2 at 100/s (anchor); C2 at 400/s', False)],
        [('Post-freeze back-pressure: ', True), ('18 runs, frozen against fixed Process Worker', False)],
        [('', False), ('on one host pair; C3 at 200 and 400/s, C4 with 1 consumer at 400/s; 3 runs per cell and version', False)],
    ]
    by = y + 2
    bh = 8 + 15 * len(lines)
    out.append(f'<rect x="{X0}" y="{by}" width="{W - 2 * X0}" height="{bh}" rx="5" fill="rgba(31,36,48,0.03)" '
               f'stroke="{S.MUTED}" stroke-width="0.8" stroke-dasharray="4,3"/>')
    for k, ln in enumerate(lines):
        x = X0 + 10 if ln[0][0] else X0 + 22
        out.append(tline(x, by + 16 + 15 * k, ln))
    y = by + bh + 14
    out.append(tline(X0 + 4, y, [('Every official run: ', True),
                                 ('60 s of submit-only load; full reset, seed and warm-up before the run;', False)], size=S.TAG, fill=S.MUTED))
    out.append(tline(X0 + 4, y + 13, [('stock 100,000 on one hot product; EC2 backend m7i-flex.large, JMeter c7i-flex.large', False)],
                     size=S.TAG, fill=S.MUTED))
    return '\n'.join(out), W, y + 17


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(HERE, 'experiment-matrix.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'experiment-matrix', 'The official experiment matrix',
        'C1, C2, C3 and C4 with 1, 2 and 4 Inventory consumers against offered rates of 50, 100, 200 and 400 requests/s: '
        '22 cells run 3 times each, 66 official runs; C1 and C2 not run at 400/s. Below: the naive baseline outside '
        'the matrix, the 18 supplementary runs and the 18 post-freeze back-pressure runs, and the conditions fixed in '
        'every official run.', w, h, body))
    print(out, w, h)
