"""Draft figure for Section 1.2: the five objectives and four research questions, and where the report addresses
and answers each -> objectives-map.html. Rows: O1 to O5 (Section 1.2) and RQ1 to RQ4 (Section 1.2.1), short labels
in the report's own words. Columns: the chapters named in "Structure of the Report"; each chip is the section or
table that Section 7.1 "Achieved Results" cites for that item. O1 has no cited section in 7.1 ("first objective"),
so its row names the chapters' part in the build as plain text. Section 7.1 answers all nine (accent chip).
Only facts the report states; SOURCES.md gives the line of each."""
import os
import sys

import style as S   # noqa: E402

X0 = 4              # left margin, so no stroke touches the page edge
LABEL_W = 312       # code + label column
COLS = [  # (chapter, header lines, width)
    (4, ['Chapter 4', 'System', 'Design'], 72),
    (5, ['Chapter 5', 'Development', 'and Testing'], 96),
    (6, ['Chapter 6', 'Deployment', 'and Evaluation'], 124),
]
ROW_H = 22
GROUP_H = 24

GROUPS = [
    ('Objectives (Section 1.2)', [
        ('O1', 'Build the event-driven system and both baselines', {4: ['design'], 5: ['implementation'], 6: ['EC2 deployment']}),
        ('O2', 'Compare the designs under the same workload', {6: ['6.3.6']}),
        ('O3', 'Check the inventory invariants', {6: ['Table 6.3']}),
        ('O4', 'Measure acceptance and completion separately', {6: ['6.4']}),
        ('O5', 'Accepted orders reach a terminal state', {6: ['Table 6.3, check 5']}),
    ]),
    ('Research questions (Section 1.2.1)', [
        ('RQ1', 'Invariants under concurrent requests', {6: ['Table 6.3', '6.5.1']}),
        ('RQ2', 'Synchronous baseline and event-driven design', {4: ['4.6.1'], 6: ['6.6.3']}),
        ('RQ3', 'Load shedding under overload, and recovery', {6: ['6.6.4']}),
        ('RQ4', '1, 2 and 4 Inventory Service replicas', {6: ['6.4.5']}),
    ]),
]


def chip(x, cy, t, accent=False):
    w = S.width(t, S.LABEL) + 12
    stroke = S.ACCENT if accent else 'rgba(31,36,48,0.35)'
    fill = S.ACCENT_TINT if accent else S.PAPER
    out = (f'<rect x="{x:.1f}" y="{cy - 9:.1f}" width="{w:.1f}" height="18" rx="9" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
           + S.text(x + w / 2, cy + 4, t, S.LABEL, accent, anchor='middle', fill=S.ACCENT if accent else S.INK))
    return out, w


def build():
    out, rows_svg = [], []
    xs, x = {}, LABEL_W
    for key, _, w in COLS:
        xs[key] = (x, w)
        x += w
    W = x
    # header: chapter names (Structure of the Report); the first group title sits on the header's last line
    hy = 14
    for key, lines, w in COLS:
        x0, _ = xs[key]
        for j, l in enumerate(lines):
            out.append(S.text(x0 + w / 2, hy + j * 14, l, S.NAME if j == 0 else S.TAG, j == 0, anchor='middle',
                              fill=S.INK if j == 0 else S.MUTED))
    y = hy + 2 * 14 + 10
    top = y
    out.append(f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="{S.INK}" stroke-width="1"/>')
    for gi, (title, rows) in enumerate(GROUPS):
        if gi == 0:
            out.append(S.text(X0, hy + 2 * 14, title, S.TAG, True, fill=S.SOFT))
        else:
            rows_svg.append(S.text(X0, y + 16, title, S.TAG, True, fill=S.SOFT))
            y += GROUP_H
        for code, lab, cells in rows:
            cy = y + ROW_H / 2
            rows_svg.append(S.text(X0, cy + 4, code, S.LABEL, True))
            rows_svg.append(S.text(X0 + 36, cy + 4, lab, S.LABEL))
            for key, (x0, w) in xs.items():
                items = cells.get(key, [])
                if not items:
                    continue
                if code == 'O1':   # not a cited section: the chapter's part in the build, as plain text
                    rows_svg.append(S.text(x0 + w / 2, cy + 4, items[0], S.LABEL, anchor='middle', fill=S.MUTED))
                    continue
                ws = [S.width(t, S.LABEL) + 12 for t in items]
                cx = x0 + (w - sum(ws) - 6 * (len(ws) - 1)) / 2
                for t in items:
                    svg, cw = chip(cx, cy, t)
                    rows_svg.append(svg)
                    cx += cw + 6
            y += ROW_H
            if not (gi == len(GROUPS) - 1 and code == rows[-1][0]):
                rows_svg.append(f'<line x1="0" y1="{y}" x2="{W}" y2="{y}" stroke="{S.RULE}" stroke-width="1"/>')
    bot = y
    for key, (x0, w) in xs.items():
        out.append(f'<line x1="{x0}" y1="{top}" x2="{x0}" y2="{bot}" stroke="{S.RULE}" stroke-width="1"/>')
    out += rows_svg
    out.append(f'<line x1="0" y1="{bot}" x2="{W}" y2="{bot}" stroke="{S.INK}" stroke-width="1"/>')
    # legend: what a chip means, the focal fact that Section 7.1 answers all nine, and the O1 row
    ly = bot + 24
    lx = X0
    s1, w1 = chip(lx, ly - 4, '6.3.6')
    t1 = 'cited in Section 7.1'
    out += [s1, S.text(lx + w1 + 8, ly, t1, S.TAG, fill=S.MUTED)]
    lx += w1 + 8 + S.width(t1, S.TAG) + 22
    s2, w2 = chip(lx, ly - 4, '7.1', accent=True)
    t2 = 'Achieved Results answers all nine'
    out += [s2, S.text(lx + w2 + 8, ly, t2, S.TAG, fill=S.MUTED)]
    lx += w2 + 8 + S.width(t2, S.TAG) + 22
    out.append(S.text(lx, ly, 'design', S.LABEL, fill=S.MUTED))
    out.append(S.text(lx + S.width('design', S.LABEL) + 8, ly, 'O1: part of the build', S.TAG, fill=S.MUTED))
    return '\n'.join(out), W, ly + 10


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'objectives-map.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'objectives-map', 'Objectives and research questions, and where the report answers them',
        'The five objectives O1 to O5 and the four research questions RQ1 to RQ4, each with the chapter sections '
        'and tables that address it; Section 7.1 answers all nine.', w, h, body))
    print(out, w, h)
