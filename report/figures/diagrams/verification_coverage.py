"""Draft figure for Chapter 5: verification coverage per mechanism -> verification-coverage.html.
One row per mechanism: unit tests (TRX counters of the full check plus the Redis test run), the runtime
verifiers with the checks they passed in the full check (deployment checker and runtime accounts: latest
stand-alone runs), a mark where a committed negative control exists, and the test-plan IDs.
Every number is listed with its source in SOURCES.md."""
import os
import sys

import shapes as D  # noqa: E402
import style as S   # noqa: E402

W = 604
X_MECH, UNIT_C, X_VER, X_TP = 8, 158, 188, 467   # mechanism left, unit-test centre, verifiers left, cases left
VER_R = X_TP - 4                                # right edge of the verifier column
PITCH, LINE2 = 21, 16                            # row height (one line) and extra per added line
NEG = True
EN = '–'

# (mechanism, unit tests, unit-test negative control, [(verifier, checks, negative control)], test-plan cases)
ROWS = [
    ('Order intake and states', 76, NEG, [('order-api', 30, False)], f'TP-A01{EN}A07, E03'),
    ('Outbox and publication', 2, False, [('outbox', 12, False), ('publication', 18, False),
                                          ('write-failures', 40, False)], f'TP-O01{EN}O03, W05, B05'),
    ('Stock reservation (Lua)', 8, NEG, [('inventory', 36, False), ('cross-store', 11, False)], f'TP-I01{EN}I04'),
    ('Order workflow', 0, False, [('workflow', 66, NEG), ('stock-results', 10, False), ('db-exceptions', 7, False)],
     'TP-W01, W03, W04'),
    ('Correctness validator', 0, False, [('validator', 28, NEG), ('real-runs', 7, False)], 'TP-W02, X10, X11'),
    ('Inbox and ordering', 5, False, [('delivery', 41, NEG), ('delivery-ordering', 44, NEG)], 'TP-M01, M02'),
    ('Retries and DLQ', 0, False, [('failures', 74, NEG)], 'TP-F01'),
    ('Reconciliation', 10, False, [('reconciliation', 35, NEG)], 'TP-F02'),
    ('Process Worker', 14, False, [('worker', 56, NEG), ('processing', 41, NEG)], 'TP-P01, P02, X14'),
    ('Metrics and tracing', 1, False, [('metrics', 17, NEG), ('timestamps', 40, NEG), ('trace', 28, NEG)],
     'TP-P03, P04, P06'),
    ('Run data extraction', 0, False, [('collector', 30, NEG), ('extract', 57, NEG)], 'TP-P07, P08'),
    ('Load shedding', 3, False, [('load-shedding', 45, NEG), ('replicas', 5, NEG)], 'TP-L01, L02, L04, L05'),
    ('Database ownership', 0, False, [('environment', 49, False), ('erd', 32, False), ('accounts', 64, NEG),
                                      ('reset-seed', 8, False)], 'TP-E01, E02, E04, B03'),
    ('EC2 deployment', 0, False, [('deployment', 25, NEG), ('ec2-stack', 89, NEG)], f'TP-L03, L06{EN}L08, X04{EN}X06'),
]

GAP, DOT = 12, 3.2
FILL_OK = '#2e7d32'


def item_w(name, n, neg):
    return S.width(name, S.LABEL) + 4 + S.width(str(n), S.LABEL, True) + (9 if neg else 0)


def item(x, base, name, n, neg):
    out = [S.text(x, base, name, S.LABEL, fill=S.INK)]
    nx = x + S.width(name, S.LABEL) + 4
    out.append(S.text(nx, base, str(n), S.LABEL, True, fill=FILL_OK))
    if neg:
        out.append(f'<circle cx="{nx + S.width(str(n), S.LABEL, True) + 6:.1f}" cy="{base - 4.2:.1f}" r="{DOT}" fill="{S.ACCENT}"/>')
    return '\n'.join(out)


def layout(items):
    lines, cur, x = [], [], X_VER
    for it in items:
        w = item_w(*it)
        if cur and x + w > VER_R:
            lines.append(cur)
            cur, x = [], X_VER
        cur.append(it)
        x += w + GAP
    lines.append(cur)
    return lines


def build():
    out = []
    hy = 14
    out.append(S.text(X_MECH, hy + 6, 'Mechanism', S.TAG, True, fill=S.SOFT))
    out.append(S.text(UNIT_C, hy, 'Unit', S.TAG, True, anchor='middle', fill=S.SOFT))
    out.append(S.text(UNIT_C, hy + 13, 'tests', S.TAG, True, anchor='middle', fill=S.SOFT))
    out.append(S.text(X_VER, hy + 6, 'Runtime verifiers and the checks each passed', S.TAG, True, fill=S.SOFT))
    out.append(S.text(X_TP, hy + 6, 'Test-plan cases', S.TAG, True, fill=S.SOFT))
    y = hy + 20
    out.append(f'<line x1="4" y1="{y}" x2="{W - 4}" y2="{y}" stroke="{S.MUTED}" stroke-width="1"/>')
    total = 0
    for i, (mech, unit, uneg, vers, tp) in enumerate(ROWS):
        lines = layout(vers)
        tpl = S.wrap(tp, W - 4 - X_TP, S.LABEL)
        n = max(len(lines), len(tpl))
        h = PITCH + LINE2 * (n - 1)
        if i % 2 == 0:
            out.append(f'<rect x="4" y="{y:.1f}" width="{W - 8}" height="{h}" fill="{S.PAPER2}"/>')
        base = y + PITCH / 2 + 4.2
        out.append(S.text(X_MECH, base, mech, S.LABEL, True))
        total += unit
        if unit:
            out.append(S.text(UNIT_C, base, str(unit), S.LABEL, True, anchor='middle'))
            if uneg:
                out.append(f'<circle cx="{UNIT_C + S.width(str(unit), S.LABEL, True) / 2 + 6:.1f}" cy="{base - 4.2:.1f}" r="{DOT}" fill="{S.ACCENT}"/>')
        else:
            out.append(S.text(UNIT_C, base, EN, S.LABEL, anchor='middle', fill=S.SOFT))
        for k, ln in enumerate(lines):
            x = X_VER
            for it in ln:
                out.append(item(x, base + k * LINE2, *it))
                x += item_w(*it) + GAP
        for k, t in enumerate(tpl):
            out.append(S.text(X_TP, base + k * LINE2, t, S.LABEL))
        y += h
    out.append(f'<line x1="4" y1="{y}" x2="{W - 4}" y2="{y}" stroke="{S.MUTED}" stroke-width="1"/>')
    assert total == 119, total
    ly = y + 18
    out.append(S.text(X_MECH, ly, 'Total', S.LABEL, True))
    out.append(S.text(UNIT_C, ly, '119', S.LABEL, True, anchor='middle'))
    out.append(f'<circle cx="{X_VER + 3}" cy="{ly - 4}" r="{DOT}" fill="{S.ACCENT}"/>')
    out.append(S.text(X_VER + 11, ly, 'committed negative control: a deliberate break makes the check fail', S.TAG, fill=S.MUTED))
    out.append(S.text(X_VER, ly + 15, 'Checks from the full check; runtime accounts from its latest run', S.TAG, fill=S.MUTED))
    return '\n'.join(out), W, ly + 21


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'verification-coverage.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'verification-coverage', 'Verification coverage per mechanism',
        'For each mechanism: its unit tests, the runtime verifiers with the checks they passed, '
        'which of them have a committed negative control, and the test-plan cases they support.', w, h, body))
    print(out, w, h)
