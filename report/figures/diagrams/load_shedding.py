"""Figure 5.1, the load-shedding design's three layers -> diagrams/load-shedding-layers.html."""
import os

import shapes as D
import style as S

A, B, C = 76, 300, 522          # refusals, decisions, store and broker


def build():
    nodes, wires, labels = [], [], []

    def add(item):
        nodes.append(item[0])
        return item[1]

    client = add(D.node(B, 8, 150, 'Client / JMeter', [], ['apachejmeter'], kind='external'))
    n = add(D.node(B, 96, 216, 'Layer 1: gateway', ['Nginx limit_req per client IP', 'ORDER_RATE / ORDER_BURST'], ['nginx']))
    r429 = add(D.plain(540, (n[1] + n[3]) / 2, 112, 44, ['429 Too Many', 'Requests'], 'refuse'))
    wires.append(D.wire([(B, client[3]), (B, n[1])]))
    labels.append(D.label(B + 10, (client[3] + n[1]) / 2 + 4, ['POST /api/orders'], anchor='start'))
    ny = (n[1] + n[3]) / 2
    wires.append(D.wire([(n[2], ny), (r429[0], ny)], color=S.ACCENT, marker='arrow-accent'))
    labels.append(D.label((n[2] + r429[0]) / 2, ny - 26, ['over the', 'rate'], fill=S.ACCENT))

    # layer 2: admission checks in their order
    zt = n[3] + 32
    rows = [zt + 64, zt + 144, zt + 224, zt + 304]
    dec = [('Idempotency lookup:', 'key known?'), ('Outbox backlog below', 'MaxOutboxBacklog?'),
           ('Unfinished orders below', 'MaxInFlightOrders?'), ('Concurrency', 'slot free?')]
    res = [(['200 original order', '(admission never', 'refuses it)'], 'ok'), (['503 + Retry-After', 'reason=backlog'], 'refuse'),
           (['503 + Retry-After', 'reason=inflight'], 'refuse'), (['503 + Retry-After', 'reason=concurrency'], 'refuse')]
    ds, rs = [], []
    for y, q, (rl, kind) in zip(rows, dec, res):
        ds.append(add(D.diamond(B, y, 236, 62, list(q))))
        rs.append(add(D.plain(A, y, 136, 20 + D.LINE * len(rl), rl, kind)))
    w = add(D.cylinder(C, rows[3] - 46, 150, 'PostgreSQL:', ['order + Outbox row,', 'one transaction'], ['postgresql']))
    # D1 (review E): the unfinished-order check is skipped when its limit is 0, as in the official runs
    labels.append(D.label(B + 126, rows[2] - 4, ['skipped when the limit is 0,', 'as in the official runs'], anchor='start', fill=S.MUTED))
    wires.append(D.wire([(B, n[3]), (B, ds[0][1])]))
    for k in range(4):
        y = rows[k]
        first = k == 0
        wires.append(D.wire([(ds[k][0], y), (rs[k][2], y)], color=S.ACCENT if not first else S.MUTED,
                            marker='arrow-accent' if not first else 'arrow'))
        labels.append(D.label((ds[k][0] + rs[k][2]) / 2, y - 10, ['yes' if first else 'no'], fill=S.ACCENT if not first else S.INK))
        if k < 3:
            wires.append(D.wire([(B, ds[k][3]), (B, ds[k + 1][1])]))
            labels.append(D.label(B + 10, (ds[k][3] + ds[k + 1][1]) / 2 + 4, ['no' if first else 'yes'], anchor='start'))
    wires.append(D.wire([(ds[3][2], rows[3]), (w[0], rows[3])]))
    labels.append(D.label((ds[3][2] + w[0]) / 2, rows[3] - 10, ['yes']))
    zb = max(w[3], rs[3][3]) + 16
    zone = (f'<rect x="4" y="{zt}" width="596" height="{zb - zt}" rx="8" fill="rgba(31,36,48,0.02)" stroke="{S.MUTED}" stroke-width="1"/>'
            + S.logo('dotnet', 22, zt + 18) + S.text(36, zt + 22, 'Layer 2: Order Service admission', S.NAME, True))

    # after the commit: the answer, publication and layer 3
    cy = zb + 32
    created = add(D.plain(380, cy, 120, 36, ['201 Created'], 'ok'))
    wires.append(D.wire([(w[0], rows[3] + 26), (380, rows[3] + 26), (380, created[1])]))
    p = add(D.node(C, cy + 32, 164, 'Outbox publisher', ['mandatory + confirms'], ['dotnet']))
    wires.append(D.wire([(C + 24, w[3]), (C + 24, p[1])]))
    q = add(D.node(C - 22, p[3] + 56, 196, 'Layer 3: bounded queues', ['RabbitMQ main queues', 'max-length, reject-publish'], ['rabbitmq']))
    wires.append(D.wire([(C + 40, p[3]), (C + 40, q[1])]))
    wires.append(D.wire([(C - 40, q[1]), (C - 40, p[3])], dashed=True, color=S.ACCENT, marker='arrow-accent'))
    labels.append(D.label(C - 50, p[3] + 26, ['queue full: nack,', 'Outbox retries later'], anchor='end', fill=S.ACCENT))
    inv = add(D.node(286, q[1], 164, 'Inventory Service', ['Redis Lua reservation'], ['redis', 'lua'], h=q[3] - q[1]))
    wk = add(D.node(A, q[1], 140, 'Process Worker', [], ['dotnet'], h=q[3] - q[1]))
    qy = (q[1] + q[3]) / 2
    wires.append(D.wire([(q[0], qy), (inv[2], qy)]))
    wires.append(D.wire([(inv[0], qy), (wk[2], qy)]))
    leg, _ = D.legend([('call', 'admitted path'), ('accent', 'refusal or retry')], 8, q[3] + 32)
    body = '\n'.join([zone] + wires + labels + nodes + [leg])
    return body, 604, q[3] + 44


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'load-shedding-layers.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'load-shedding-layers', "The load-shedding design's three layers",
        'Gateway rate limit, the four admission checks in Order Service and the bounded RabbitMQ queues, with where each refuses work.',
        w, h, body))
    print(out, w, h)
