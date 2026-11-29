"""Figure 4.1, system architecture and event flow -> diagrams/system-architecture.html."""
import os

import shapes as D
import style as S

A, B, C = 72, 302, 532          # column centres
W = 132                         # box width


def build():
    nodes, wires, labels = [], [], []

    def add(item):
        svg, box = item
        nodes.append(svg)
        return box

    client = add(D.node(A, 8, W, 'Clients', ['demonstration page,', 'JMeter'], ['react', 'apachejmeter'], kind='external'))
    worker = add(D.node(B, 8, W + 8, 'Process Worker', ['deterministic delay,', 'success only'], ['dotnet']))
    redis = add(D.cylinder(C, 4, W, 'Redis', ['stock + reserved set', '(Lua, atomic)'], ['redis', 'lua']))
    nginx = add(D.node(A, 172, W, 'Nginx gateway', ['rate limit (429)'], ['nginx']))
    top2 = 312
    order = add(D.node(A, top2, W, 'Order Service', ['API, admission', '(503), Outbox', 'publisher,', 'reconciliation'],
                       ['dotnet'], kind='focal', h=144))
    mq = add(D.node(B, top2, W + 8, 'RabbitMQ', ['exchange +', 'bounded queues,', 'retry queues, DLQs'], ['rabbitmq'], h=144))
    inv = add(D.node(C, top2, W, 'Inventory Service', ['Inbox, Lua', 'reservation,', 'Outbox publisher'], ['dotnet'], h=144))
    pg_top = 540
    pgo = add(D.cylinder(196, pg_top, 184, 'schema order_service', ['orders, Outbox, Inbox,', 'status history'], ['postgresql']))
    pgi = add(D.cylinder(416, pg_top, 184, 'schema inventory_service', ['results Outbox, Inbox'], ['postgresql'], h=pgo[3] - pgo[1]))
    # one PostgreSQL instance holding both schemas
    zx0, zx1, zy0, zy1 = 96, 516, pg_top - 36, pgo[3] + 12
    zone = (f'<rect x="{zx0}" y="{zy0}" width="{zx1 - zx0}" height="{zy1 - zy0}" rx="8" fill="rgba(31,36,48,0.02)" '
            f'stroke="{S.MUTED}" stroke-width="1" stroke-dasharray="4,3"/>'
            + D.label((zx0 + zx1) / 2, zy0 + 18, ['PostgreSQL 16.14, one instance (database flashsale)'], size=S.TAG, fill=S.SOFT))

    # synchronous calls (solid)
    wires.append(D.wire([(A, client[3]), (A, nginx[1])]))
    labels.append(D.label(A + 10, (client[3] + nginx[1]) / 2 - 4, ['POST /api/orders,', 'GET status'], anchor='start'))
    wires.append(D.wire([(A, nginx[3]), (A, order[1])]))
    wires.append(D.wire([(A, order[3]), (A, (pgo[1] + pgo[3]) / 2), (pgo[0], (pgo[1] + pgo[3]) / 2)],
                        color=S.ACCENT, marker='arrow-accent'))
    labels.append(D.label(A + 10, order[3] + 30, ['one transaction'], anchor='start', fill=S.ACCENT))
    wires.append(D.wire([(C, inv[1]), (C, redis[3])]))
    wires.append(D.wire([(C, inv[3]), (C, (pgi[1] + pgi[3]) / 2), (pgi[2], (pgi[1] + pgi[3]) / 2)]))
    # broker messages (dashed), each pair as two parallel lines
    ym = top2 + 72
    wires.append(D.wire([(order[2], ym - 24), (mq[0], ym - 24)], dashed=True))
    labels.append(D.label((order[2] + mq[0]) / 2, ym - 34, ['OrderPlaced']))
    wires.append(D.wire([(mq[0], ym + 24), (order[2], ym + 24)], dashed=True))
    labels.append(D.label((order[2] + mq[0]) / 2, ym + 44, ['stock results,', 'Worker events']))
    wires.append(D.wire([(mq[2], ym - 24), (inv[0], ym - 24)], dashed=True))
    labels.append(D.label((mq[2] + inv[0]) / 2, ym - 34, ['OrderPlaced']))
    wires.append(D.wire([(inv[0], ym + 24), (mq[2], ym + 24)], dashed=True))
    labels.append(D.label((mq[2] + inv[0]) / 2, ym + 44, ['StockReserved /', 'StockRejected']))
    wires.append(D.wire([(B - 28, mq[1]), (B - 28, worker[3])], dashed=True))
    labels.append(D.label(B - 38, (worker[3] + mq[1]) / 2 - 4, ['StockReserved'], anchor='end'))
    wires.append(D.wire([(B + 28, worker[3]), (B + 28, mq[1])], dashed=True))
    labels.append(D.label(B + 38, (worker[3] + mq[1]) / 2 - 12, ['OrderProcessingStarted,', 'OrderProcessed'], anchor='start'))

    # monitoring in the same Compose stack: Prometheus scrapes the three .NET services,
    # Grafana's dashboards query Prometheus
    mon_top = zy1 + 48
    prom = add(D.node(190, mon_top, 164, 'Prometheus', ['scrapes /metrics of the', 'three .NET services', 'every 5 s'], ['prometheus']))
    graf = add(D.node(432, mon_top, 148, 'Grafana', ['dashboards that', 'query Prometheus'], ['grafana'], h=prom[3] - prom[1]))
    my0, my1 = mon_top - 36, prom[3] + 12
    zone += (f'<rect x="{zx0}" y="{my0}" width="{zx1 - zx0}" height="{my1 - my0}" rx="8" fill="rgba(31,36,48,0.02)" '
             f'stroke="{S.MUTED}" stroke-width="1" stroke-dasharray="4,3"/>'
             + D.label((zx0 + zx1) / 2, my0 + 18, ['Monitoring, in the same Compose stack'], size=S.TAG, fill=S.SOFT))
    ymid = (prom[1] + prom[3]) / 2
    wires.append(D.wire([(graf[0], ymid), (prom[2], ymid)]))
    labels.append(D.label((prom[2] + graf[0]) / 2, ymid - 8, ['queries']))

    leg, lx = D.legend([('call', 'call: HTTP request or database / Redis command'),
                        ('msg', 'message through RabbitMQ (asynchronous)')], 8, my1 + 36)
    body = '\n'.join([zone] + wires + labels + nodes + [leg])
    return body, 604, my1 + 48


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'system-architecture.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'system-architecture', 'System architecture and event flow',
        'Clients (demonstration page and JMeter), Nginx, Order Service, RabbitMQ, Inventory Service, Process Worker, '
        'Redis, one PostgreSQL instance with two schemas, and Prometheus and Grafana for monitoring, with HTTP and '
        'database calls and broker messages.', w, h, body))
    print(out, w, h)
