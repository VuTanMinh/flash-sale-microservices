"""Chapter 2 and 3 figures: 2.1 the checks of one reserve.lua call, 2.2 RabbitMQ exchanges,
queues and dead-lettering, 3.1 use cases -> diagrams/<name>.html."""
import os
import sys

import shapes as D
import style as S

HERE = os.path.dirname(os.path.abspath(__file__))
M = True     # a mono run


def lua():
    nodes, wires, labels = [], [], []

    def add(item):
        nodes.append(item[0])
        return item[1]

    X, R = 210, 500
    start = add(D.rbox(X, 24, 400, 36, [[('Start: one atomic Redis call to ', 0), ('reserve.lua', M)]], 'external', rx=18))
    dup = add(D.rdiamond(X, 124, 240, 76, [[('SISMEMBER', M), (': order ID', 0)], [('already in the set?', 0)]]))
    opn = add(D.rdiamond(X, 244, 240, 76, [[('EXISTS', M), (': sale-open', 0)], [('marker present?', 0)]]))
    stk = add(D.rdiamond(X, 380, 252, 108, [[('GET', M), (', ', 0), ('tonumber', M), (':', 0)], [('stock missing,', 0)],
                                             [('non-numeric or ≤ 0?', 0)]]))
    wr = add(D.rbox(X, 508, 264, 48, [[('DECR', M), (' stock by one, then', 0)], [('SADD', M), (' the order ID to the set', 0)]]))
    ok = add(D.rbox(X, 592, 180, 36, [[('End: ', 0), ('RESERVED', M)]], 'ok', rx=18))
    e1 = add(D.rbox(R, 124, 176, 36, [[('End: ', 0), ('DUPLICATE', M)]], 'external', rx=18))
    e2 = add(D.rbox(R, 244, 176, 36, [[('End: ', 0), ('NOT_OPEN', M)]], 'refuse', rx=18))
    e3 = add(D.rbox(R, 380, 176, 36, [[('End: ', 0), ('REJECTED', M)]], 'refuse', rx=18))
    for a, b, lab in ((start, dup, None), (dup, opn, 'No'), (opn, stk, 'Yes'), (stk, wr, 'No'), (wr, ok, None)):
        wires.append(D.wire([(X, a[3]), (X, b[1])]))
        if lab:
            labels.append(D.label(X + 10, (a[3] + b[1]) / 2 + 4, [lab], anchor='start'))
    for d, e, lab in ((dup, e1, 'Yes'), (opn, e2, 'No'), (stk, e3, 'Yes')):
        y = (d[1] + d[3]) / 2
        wires.append(D.wire([(d[2], y), (e[0], y)]))
        labels.append(D.label((d[2] + e[0]) / 2, y - 10, [lab]))
    return '\n'.join(wires + labels + nodes), 604, ok[3] + 8


def rabbit():
    nodes, wires, labels = [], [], []

    def add(item):
        nodes.append(item[0])
        return item[1]

    L_, T, R_ = 146, 302, 458
    o = add(D.rbox(96, 26, 160, 44, [[('Order Service', 0)], [('Outbox publisher', 0)]]))
    i = add(D.rbox(T, 26, 160, 44, [[('Inventory Service', 0)], [('Outbox publisher', 0)]]))
    w = add(D.rbox(508, 26, 160, 44, [[('Process Worker', 0)], [('event publishers', 0)]]))
    ex = add(D.rbox(T, 110, 336, 44, [[('Direct exchange ', 0), ('flashsale.order.exchange', M)],
                                       [('Routing keys are event type names', 0)]], 'focal'))
    wires.append(D.wire([(96, o[3]), (96, 110), (ex[0], 110)]))
    wires.append(D.wire([(T, i[3]), (T, ex[1])]))
    wires.append(D.wire([(508, w[3]), (508, 110), (ex[2], 110)]))
    qs = [('OrderPlaced', 'Inventory Service', L_), ('ProcessWorker.StockReserved', None, R_),
          ('StockReserved', 'Order Service', L_), ('StockRejected', 'Order Service', R_),
          ('OrderProcessingStarted', 'Order Service', L_), ('OrderProcessed', 'Order Service', R_)]
    levels = [200, 200, 276, 276, 352, 352]
    boxes = []
    for (q, who, x), y in zip(qs, levels):
        rows = [[(q, M)], [('Process Worker (key ', 0), ('StockReserved', M), (')', 0)]] if who is None else [[(q, M)], [(who, 0)]]
        if who is None:          # the long second line wraps inside the box
            rows = [[(q, M)], [('Process Worker (key', 0)], [('StockReserved', M), (')', 0)]]
        boxes.append(add(D.rbox(x, y, 256, 60, rows)))
    wires.append(f'<path d="M{T},{ex[3]} V{levels[-1]}" stroke="{S.MUTED}" stroke-width="1.2" fill="none"/>')
    for b, y in zip(boxes, levels):
        if b[0] > T:
            wires.append(D.wire([(T, y), (b[0], y)]))
        else:
            wires.append(D.wire([(T, y), (b[2], y)]))
    note_y = 404
    labels.append(D.rich(T, note_y, [('Main queue names match their keys except where shown.', 0)])[0])
    labels.append(D.rich(T, note_y + 16, [('Load-shedding design: ', 0), ('max-length', M), (' with ', 0), ('reject-publish', M), ('.', 0)])[0])
    # D2 (review E): the delayed retry queues of Order Service, bound to flashsale.dlx
    labels.append(D.rich(T, note_y + 32, [('Order Service retry queues ', 0), ('OrderProcessed.retry.', M), ('1–3 and', 0)])[0])
    labels.append(D.rich(T, note_y + 48, [('OrderProcessingStarted.retry.', M), ('1–3 (2, 4 and 8 s) return each message to its main queue.', 0)])[0])
    SH = 32
    dlx = add(D.rbox(T, 464 + SH, 372, 32, [[('Direct dead-letter exchange ', 0), ('flashsale.dlx', M)]], 'store'))
    # dead-letter paths (dashed) from each queue's outer side to a rail, down to the DLX
    for b, y in zip(boxes, levels):
        if b[0] > T:
            wires.append(f'<path d="M{b[2]},{y} H595" stroke="{S.MUTED}" stroke-width="1" stroke-dasharray="5,4" fill="none"/>')
        else:
            wires.append(f'<path d="M{b[0]},{y} H9" stroke="{S.MUTED}" stroke-width="1" stroke-dasharray="5,4" fill="none"/>')
    wires.append(D.wire([(9, levels[0]), (9, 464 + SH), (dlx[0], 464 + SH)], dashed=True))
    wires.append(D.wire([(595, levels[1]), (595, 464 + SH), (dlx[2], 464 + SH)], dashed=True))
    d1 = add(D.rbox(100, 572 + SH, 184, 72, [[('Inventory Service DLQ', 0)], [('OrderPlaced.dlq', M)]], 'store'))
    d2 = add(D.rbox(T, 572 + SH, 216, 104, [[('Order Service DLQs', 0)], [('StockReserved.dlq', M)], [('StockRejected.dlq', M)],
                                          [('OrderProcessingStarted.dlq', M)], [('OrderProcessed.dlq', M)]], 'store'))
    d3 = add(D.rbox(504, 572 + SH, 184, 72, [[('Process Worker DLQ', 0)], [('ProcessWorker.', M)], [('StockReserved.dlq', M)]], 'store'))
    wires.append(D.wire([(T, dlx[3]), (T, d2[1])]))
    wires.append(D.wire([(T - 24, dlx[3]), (T - 24, 500 + SH), (100, 500 + SH), (100, d1[1])]))
    wires.append(D.wire([(T + 24, dlx[3]), (T + 24, 500 + SH), (504, 500 + SH), (504, d3[1])]))
    leg, _ = D.legend([('call', 'publish or route'), ('msg', 'dead-lettering')], 8, d2[3] + 28)
    return '\n'.join(wires + labels + nodes + [leg]), 604, d2[3] + 40


def usecases():
    nodes, wires = [], []
    bx0, bx1, by0, by1 = 152, 452, 8, 524
    nodes.append(f'<rect x="{bx0}" y="{by0}" width="{bx1 - bx0}" height="{by1 - by0}" rx="8" fill="rgba(31,36,48,0.02)" stroke="{S.INK}" stroke-width="1"/>')
    nodes.append(S.text(302, by0 + 22, 'Flash-sale system', S.NAME, True, anchor='middle'))
    cases = [('Place order',), ('Retry order with the same', 'Idempotency-Key'), ('Check order status',),
             ('Seed and warm up stock',), ('Run an experiment',), ('Validate a run',), ('Monitor dashboards',)]
    ys = [64, 128, 192, 280, 344, 408, 472]
    ell = []
    for c, y in zip(cases, ys):
        rx, ry = 128, 24 if len(c) == 1 else 31
        nodes.append(f'<ellipse cx="302" cy="{y}" rx="{rx}" ry="{ry}" fill="{S.PAPER}" stroke="{S.INK}" stroke-width="1"/>')
        y0 = y - D.LINE * (len(c) - 1) / 2 + 4
        for j, l in enumerate(c):
            nodes.append(S.text(302, y0 + j * D.LINE, l, S.LABEL, anchor='middle', mono=(j == 1)))
        ell.append((302 - rx, y, 302 + rx))
    a1 = D.actor(56, 92, ['Buyer'])
    a2 = D.actor(548, 92, ['Load generator', 'or client'])
    a3 = D.actor(56, 316, ['Operator'])
    nodes += [a1[0], a2[0], a3[0]]
    for k in range(3):
        wires.append(f'<line x1="67" y1="104" x2="{ell[k][0]}" y2="{ell[k][1]}" stroke="{S.MUTED}" stroke-width="1"/>')
        wires.append(f'<line x1="537" y1="104" x2="{ell[k][2]}" y2="{ell[k][1]}" stroke="{S.MUTED}" stroke-width="1"/>')
    for k in range(3, 7):
        wires.append(f'<line x1="67" y1="328" x2="{ell[k][0]}" y2="{ell[k][1]}" stroke="{S.MUTED}" stroke-width="1"/>')
    return '\n'.join(nodes[:2] + wires + nodes[2:]), 604, by1 + 8


FIGS = {
    'reserve-lua-checks': (lua, 'The checks made by one atomic reserve.lua call',
                           'Duplicate, sale-open and stock checks of reserve.lua with their four end results.'),
    'rabbitmq-topology': (rabbit, 'RabbitMQ exchanges, queues and dead-lettering',
                          'Three publishers, the direct exchange, six main queues, the dead-letter exchange and three DLQ groups.'),
    'use-cases': (usecases, 'Use cases for buyers, client applications and operators',
                  'Three actors and the seven use cases of the flash-sale system.'),
}

if __name__ == '__main__':
    for nm in sys.argv[1:] or list(FIGS):
        fn, title, desc = FIGS[nm]
        body, w, h = fn()
        open(os.path.join(HERE, f'{nm}.html'), 'w', encoding='utf8').write(S.page(nm, title, desc, w, h, body))
        print(nm, w, h)
