"""Figure in Chapter 1: the five designs and how they are compared -> diagrams/designs-overview.html.
Left: the five designs with their codes and what each adds (wording of Table 2.2); the event-driven, load-shedding
and replica designs build on each other, and C1 to C4 form the official runs. Right: the same workload drives the
official runs, and the same measurements are taken in every run. Only facts the report states."""
import os

import shapes as D
import style as S

L_CX, L_W = 162, 300            # designs column
R_CX, R_W = 486, 228            # workload and measurement column
H, GAP = 62, 12


def build():
    nodes, wires, labels, zones = [], [], [], []

    def add(item):
        svg, box = item
        nodes.append(svg)
        return box

    designs = [
        ('C0  Naive baseline', ['separate read, check and write, no concurrency', 'control; demonstrates the race only'], 'external'),
        ('C1  Synchronous baseline', ['one request with a conditional atomic', 'PostgreSQL UPDATE; the reference'], 'backend'),
        ('C2  Event-driven design', ['Outbox, RabbitMQ, atomic Redis Lua reservation,', 'idempotent consumers, retries and DLQs'], 'focal'),
        ('C3  Load-shedding design', ['C2 plus the Nginx rate limit, admission', 'limits in Order Service and bounded queues'], 'backend'),
        ('C4  Replica design', ['C3 with 1, 2 or 4 Inventory Service', 'replicas on the same host'], 'backend'),
    ]
    labels.append(D.label(L_CX, 16, ['Five designs (Table 2.2)'], size=S.TAG, fill=S.SOFT))
    boxes = [add(D.plain(L_CX, 26 + H / 2, L_W, H, [designs[0][0]] + designs[0][1], kind=designs[0][2], bold_first=True))]
    labels.append(D.label(L_CX, boxes[0][3] + 15, ['not in the official runs'], size=S.TAG, fill=S.SOFT))
    # the official runs: C1 to C4 inside one dashed frame
    ztop = boxes[0][3] + 26
    top = ztop + 30
    for name, lines, kind in designs[1:]:
        boxes.append(add(D.plain(L_CX, top + H / 2, L_W, H, [name] + lines, kind=kind, bold_first=True)))
        top += H + GAP
    zx0, zx1, zbot = L_CX - L_W / 2 - 10, L_CX + L_W / 2 + 10, boxes[4][3] + 10
    zones.append(f'<rect x="{zx0}" y="{ztop}" width="{zx1 - zx0}" height="{zbot - ztop}" rx="8" fill="rgba(31,36,48,0.02)" '
                 f'stroke="{S.MUTED}" stroke-width="1" stroke-dasharray="4,3"/>')
    labels.append(D.label(L_CX, ztop + 18, ['Official runs (66 runs)'], size=S.TAG, fill=S.SOFT))
    for a, b in ((boxes[2], boxes[3]), (boxes[3], boxes[4])):
        wires.append(D.wire([(L_CX, a[3]), (L_CX, b[1])], color=S.ACCENT, marker='arrow-accent'))

    # right column
    wy = ztop + 4
    work = add(D.plain(R_CX, wy + 140 / 2, R_W, 140, [
        'Same workload', 'JMeter on its own EC2 host,', 'open load on one hot product,', '50, 100 and 200 requests/s',
        '(400/s for C3 and C4),', '60 s per run, 3 runs per cell'], kind='backend', bold_first=True))
    meas = add(D.plain(R_CX, zbot - 4 - 140 / 2, R_W, 140, [
        'Measured in every run', 'correctness validator,', 'API latency p50, p95, p99,',
        'stock decision and completion,', 'accepted and completed rates,', 'refusals, backlog and CPU'],
        kind='ok', bold_first=True))
    cy_w, cy_m = (work[1] + work[3]) / 2, (meas[1] + meas[3]) / 2
    wires.append(D.wire([(work[0], cy_w), (zx1, cy_w)]))
    labels.append(D.label((work[0] + zx1) / 2, cy_w - 8, ['drives'], size=S.TAG, fill=S.MUTED))
    wires.append(D.wire([(zx1, cy_m), (meas[0], cy_m)]))
    labels.append(D.label((meas[0] + zx1) / 2, cy_m - 8, ['gives'], size=S.TAG, fill=S.MUTED))
    leg, _ = D.legend([('accent', 'adds to the design above'), ('call', 'workload and measurement')], 8, zbot + 26)
    body = '\n'.join(zones + wires + labels + nodes + [leg])
    return body, 604, zbot + 34


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'designs-overview.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'designs-overview', 'The five designs and how they are compared',
        'The naive baseline, the synchronous baseline and the event-driven, load-shedding and replica designs, '
        'the same open JMeter workload that drives the official runs and the measurements taken in every run.', w, h, body))
    print(out, w, h)
