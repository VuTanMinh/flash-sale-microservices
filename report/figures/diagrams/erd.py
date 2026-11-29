"""Entity-relationship figures from report/figures/erd-<name>.mmd -> diagrams/erd-<name>.html.

Each table is a box: a header with the table name, then one row per column with its SQL
type, name, key mark (PK, UK) and comment. Tables are stacked top to bottom; a relation
between neighbours is a vertical line with crow's-foot ends and its label beside it.
Lines outside this subset of the Mermaid ER syntax stop the run.

    python report/figures/diagrams/erd.py [name ...]
"""
import os
import re
import sys

import shapes as D
import style as S

HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = {   # top-to-bottom order; neighbours carry the drawn relations
    'order-service': ['outbox_events', 'orders', 'order_status_history', 'processed_messages'],
    'inventory-service': ['outbox_events', 'processed_messages'],
    'baseline': ['inventory', 'baseline_orders'],
}
TITLE = {'order-service': "Order Service's order_service schema",
         'inventory-service': "Inventory Service's inventory_service schema",
         'baseline': 'Baseline tables'}
TW = 588          # table width
GAP_REL = 60      # space between two related tables
GAP = 28          # space between unrelated tables


class Unsupported(Exception):
    pass


def parse(path):
    lines = [l.strip() for l in open(path, encoding='utf8').read().splitlines() if l.strip()]
    if lines[0] != 'erDiagram':
        raise Unsupported('first line must be erDiagram')
    tables, rels, cur = {}, [], None
    for s in lines[1:]:
        if cur:
            if s == '}':
                cur = None
                continue
            m = re.fullmatch(r'(\w+) (\w+)(?: (PK|UK|FK))?(?: "([^"]*)")?', s)
            if not m:
                raise Unsupported(f'{path}: column not supported: {s!r}')
            tables[cur].append(m.groups())
            continue
        m = re.fullmatch(r'(\w+) \{', s)
        if m:
            cur = m.group(1)
            tables[cur] = []
            continue
        m = re.fullmatch(r'(\w+) ([|}][|o])--([o|][|{]) (\w+) : "([^"]*)"', s)
        if m:
            rels.append(m.groups())
            continue
        raise Unsupported(f'{path}: construct not supported: {s!r}')
    return tables, rels


def end_mark(x, y, sign, kind):
    """Cardinality mark where a vertical line meets a table edge at (x, y); sign +1 means the
    line leaves downwards. kind: 'one' (||) or 'many0' (zero or more: crow's foot and circle)."""
    st = f'stroke="{S.INK}" stroke-width="1.2" fill="none"'
    if kind == 'one':
        return (f'<path d="M{x - 7},{y + sign * 8} H{x + 7} M{x - 7},{y + sign * 13} H{x + 7}" {st}/>')
    return (f'<path d="M{x - 8},{y} L{x},{y + sign * 12} L{x + 8},{y} M{x},{y} V{y + sign * 12}" {st}/>'
            f'<circle cx="{x}" cy="{y + sign * 18}" r="5" fill="{S.PAPER}" stroke="{S.INK}" stroke-width="1.2"/>')


def kind_of(sym):
    return 'one' if sym == '||' else 'many0'


def build(name):
    tables, rels = parse(os.path.join(S.FIG, f'erd-{name}.mmd'))
    order = ORDER[name]
    if set(order) != set(tables):
        raise Unsupported(f'{name}: ORDER does not list exactly the tables of the source')
    pairs = {}
    for a, ca, cb, b, lab in rels:
        ia, ib = order.index(a), order.index(b)
        if abs(ia - ib) != 1:
            raise Unsupported(f'{name}: relation {a}-{b} is not between neighbours')
        pairs[min(ia, ib)] = (a, ca, cb, b, lab)
    x0 = 8
    wt = max(S.width(t, mono=True) for rows in tables.values() for t, *_ in rows) + 16
    wn = max(S.width(n) for rows in tables.values() for _, n, *_ in rows) + 16
    wk = S.width('PK', bold=True, mono=True) + 14
    wc = TW - wt - wn - wk
    out, y = [], 8
    boxes = []
    for i, t in enumerate(order):
        rows = tables[t]
        top = y
        head = 26
        parts = [f'<rect x="{x0}" y="{top}" width="{TW}" height="HEIGHT" rx="6" fill="{S.PAPER}" stroke="{S.INK}" stroke-width="1"/>',
                 f'<path d="M{x0 + 0.5},{top + head} H{x0 + TW - 0.5}" stroke="{S.INK}" stroke-width="1"/>',
                 f'<rect x="{x0 + 0.5}" y="{top + 0.5}" width="{TW - 1}" height="{head - 0.5}" rx="6" fill="{S.PAPER2}"/>',
                 S.text(x0 + TW / 2, top + 18, t, S.NAME, True, anchor='middle')]
        ry = top + head
        for j, (typ, col, key, com) in enumerate(rows):
            cl = S.wrap(com or '', wc - 12, boxed=True) if com else ['']
            rh = 5 + D.LINE * len(cl)
            if j:
                parts.append(f'<path d="M{x0 + 0.5},{ry} H{x0 + TW - 0.5}" stroke="{S.RULE}" stroke-width="1"/>')
            b = ry + 2 + D.ASC + 2
            parts.append(S.text(x0 + 8, b, typ, S.MONO_SZ, mono=True, fill=S.MUTED))
            parts.append(S.text(x0 + wt + 4, b, col, S.LABEL))
            if key:
                parts.append(S.text(x0 + wt + wn + wk / 2, b, key, S.MONO_SZ, True, True, anchor='middle', fill=S.ACCENT if key == 'PK' else S.INK))
            for k, l in enumerate(cl):
                parts.append(S.text(x0 + wt + wn + wk + 4, b + k * D.LINE, l, S.LABEL, fill=S.MUTED))
            ry += rh
        h = ry - top
        parts[0] = parts[0].replace('HEIGHT', f'{h}')
        # column dividers
        for xd in (x0 + wt, x0 + wt + wn, x0 + wt + wn + wk):
            parts.insert(2, f'<path d="M{xd},{top + head} V{ry - 0.5}" stroke="{S.RULE}" stroke-width="1"/>')
        out.append('\n'.join(parts))
        boxes.append((top, ry))
        y = ry + (GAP_REL if i in pairs else GAP)
    wires = []
    for i, (a, ca, cb, b, lab) in pairs.items():
        lx = x0 + wt + wn / 2
        y1, y2 = boxes[i][1], boxes[i + 1][0]
        upper_sym, lower_sym = (ca, cb) if order.index(a) == i else (cb, ca)
        wires.append(f'<path d="M{lx},{y1} V{y2}" stroke="{S.INK}" stroke-width="1.2"/>')
        wires.append(end_mark(lx, y1, 1, kind_of(upper_sym)))
        wires.append(end_mark(lx, y2, -1, kind_of(lower_sym)))
        wires.append(D.label(lx + 16, (y1 + y2) / 2 + 4, [lab], anchor='start'))
    body = '\n'.join(wires + out)
    return body, TW + 16, y - (GAP_REL if len(order) - 1 in pairs else GAP) + 8


def main(names):
    for nm in names:
        body, w, h = build(nm)
        tables, rels = parse(os.path.join(S.FIG, f'erd-{nm}.mmd'))
        desc = f'Tables {", ".join(tables)} with their columns, keys and {len(rels)} logical relation(s).'
        open(os.path.join(HERE, f'erd-{nm}.html'), 'w', encoding='utf8').write(S.page(f'erd-{nm}', TITLE[nm], desc, w, h, body))
        print(f'erd-{nm}.html', w, h)


if __name__ == '__main__':
    main(sys.argv[1:] or list(ORDER))
