"""UML class diagrams from report/figures/class-<name>.mmd -> diagrams/class-<name>.html.

Uses the parser of class_tikz.py (classes, attributes, operations, a stereotype, relations
--> and ..> with a label). Each class is a three-part box: name, attributes, operations;
a static operation is underlined. Places and routes are set in LAYOUT; a class or relation
without one stops the run.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import class_tikz as P      # parser
import shapes as D
import style as S

LINE = D.LINE
LAYOUT = {
    'order-service': {
        'rows': [['OrderStatusHistory', 'OutboxEvent', 'ProcessedMessage'], ['Order'],
                 ['OrderState', 'InvalidOrderStateTransitionException']],
        'centre': {'OrderStatusHistory': 92, 'OutboxEvent': 302, 'ProcessedMessage': 510, 'Order': 302,
                   'OrderState': 92, 'InvalidOrderStateTransitionException': 448},
        'gap': [72, 72],
    },
    'event-contracts': {
        'rows': [['OrderPlacedEto', 'StockReservedEto', 'StockRejectedEto'],
                 ['OrderProcessingStartedEto', 'OrderProcessedEto']],
        'centre': {'OrderPlacedEto': 98, 'StockReservedEto': 302, 'StockRejectedEto': 506,
                   'OrderProcessingStartedEto': 196, 'OrderProcessedEto': 408},
        'gap': [28], 'auto': True,
    },
}


def box(cname, c, cx, top):
    head = ([f'«{c["stereo"]}»'] if c['stereo'] else []) + [cname]
    rows = [('a', a) for a in c['attrs']]
    ops = [o for o in c['ops']]
    w = max([S.width(cname, S.NAME, True, boxed=True)] + [S.width(a.rstrip('$'), boxed=True) for a in c['attrs'] + ops]) + 20
    w = max(w, 120)
    hh = 8 + LINE * len(head) + 2
    ha = 8 + LINE * max(len(rows), 1)
    ho = 8 + LINE * max(len(ops), 1)
    x0 = cx - w / 2
    out = [f'<rect x="{x0:.1f}" y="{top}" width="{w:.1f}" height="{hh + ha + ho}" rx="6" fill="{S.PAPER}" stroke="{S.INK}" stroke-width="1"/>',
           f'<rect x="{x0 + 0.5:.1f}" y="{top + 0.5}" width="{w - 1:.1f}" height="{hh - 0.5}" rx="6" fill="{S.PAPER2}"/>',
           f'<path d="M{x0:.1f},{top + hh} H{x0 + w:.1f} M{x0:.1f},{top + hh + ha} H{x0 + w:.1f}" stroke="{S.INK}" stroke-width="1"/>']
    y = top + 4 + D.ASC + 2
    for j, h in enumerate(head):
        bold = j == len(head) - 1
        out.append(S.text(cx, y + j * LINE, h, S.NAME if bold else S.TAG, bold, anchor='middle', fill=S.INK if bold else S.MUTED))
    y = top + hh + 4 + D.ASC + 2
    for j, (_, a) in enumerate(rows):
        out.append(S.text(x0 + 10, y + j * LINE, a, S.LABEL))
    y = top + hh + ha + 4 + D.ASC + 2
    for j, o in enumerate(ops):
        static = o.endswith('$')
        t = o[:-1] if static else o
        out.append(S.text(x0 + 10, y + j * LINE, t, S.LABEL))
        if static:
            out.append(f'<path d="M{x0 + 10:.1f},{y + j * LINE + 2.5:.1f} H{x0 + 10 + S.width(t):.1f}" stroke="{S.INK}" stroke-width="0.9"/>')
    return '\n'.join(out), (x0, top, x0 + w, top + hh + ha + ho)


def build(name):
    classes, rels = P.parse(os.path.join(S.FIG, f'class-{name}.mmd'))
    lay = LAYOUT[name]
    placed = [c for row in lay['rows'] for c in row]
    if sorted(placed) != sorted(classes):
        raise SystemExit(f'{name}: LAYOUT does not list exactly the classes of the source')
    nodes, boxes, top = [], {}, 8
    for i, row in enumerate(lay['rows']):
        bottom = top
        if 'centre' not in lay or row[0] not in lay['centre']:
            pass
        widths = [box(c, classes[c], 0, 0)[1] for c in row]
        widths = [w[2] - w[0] for w in widths]
        total = sum(widths) + 20 * (len(row) - 1)
        auto, xx = {}, 302 - total / 2
        for c, w in zip(row, widths):            # a row is centred, boxes 20 apart
            auto[c] = xx + w / 2
            xx += w + 20
        for cname in row:
            svg, b = box(cname, classes[cname], auto[cname] if lay.get('auto') else lay['centre'][cname], top)
            nodes.append(svg)
            boxes[cname] = b
            bottom = max(bottom, b[3])
        top = bottom + (lay['gap'][i] if i < len(lay['gap']) else 0)
    wires, labels = [], []
    for a, kind, b, lab in rels:
        ba, bb = boxes[a], boxes[b]
        dashed = kind == '..>'
        acx, bcx = (ba[0] + ba[2]) / 2, (bb[0] + bb[2]) / 2
        marker = 'arrow-open' if dashed else 'arrow'
        if bb[1] > ba[3]:                       # target below the source
            if abs(acx - bcx) < 2:
                pts = [(acx, ba[3]), (bcx, bb[1])]
                labels.append(D.label(acx + 10, (ba[3] + bb[1]) / 2 + 4, [lab], anchor='start'))
            else:
                # leave the source's bottom (shifted toward the target when the target is
                # under the source), run down, enter the target's top or its facing side
                sx = acx + (40 if bcx > acx else -40) if ba[2] - ba[0] > 120 else acx
                if bb[0] + 8 < sx < bb[2] - 8:
                    pts = [(sx, ba[3]), (sx, bb[1])]
                else:
                    side_x = bb[2] if bcx < sx else bb[0]
                    ty = (bb[1] + bb[3]) / 2
                    pts = [(sx, ba[3]), (sx, ty), (side_x, ty)]
                anchor = 'end' if bcx < sx else 'start'
                room = (sx - 12 - 4) if anchor == 'end' else 150
                labels.append(D.label(sx + (-10 if anchor == 'end' else 10), ba[3] + 22,
                                      S.wrap(lab, min(room, 150), boxed=True), anchor=anchor))
        else:
            raise SystemExit(f'{name}: relation {a}->{b} must point downwards')
        wires.append(D.wire(pts, dashed=dashed, marker=marker))
    h = max(b[3] for b in boxes.values()) + 8
    return '\n'.join(wires + labels + nodes), 604, h, classes, rels


TITLES = {'order-service': 'Order Service domain classes', 'event-contracts': 'Event contracts shared by all services'}

if __name__ == '__main__':
    for nm in sys.argv[1:] or list(LAYOUT):
        body, w, h, classes, rels = build(nm)
        open(os.path.join(HERE, f'class-{nm}.html'), 'w', encoding='utf8').write(S.page(
            f'class-{nm}', TITLES[nm], f'Classes {", ".join(classes)} with their members and {len(rels)} relation(s).', w, h, body))
        print(f'class-{nm}.html', w, h)
