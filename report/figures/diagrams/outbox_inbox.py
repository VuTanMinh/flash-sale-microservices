"""Figure in Section 2.3.3: the Transactional Outbox and the Inbox (idempotent consumer)
-> diagrams/outbox-inbox.html. A generic pattern drawing: producer, its database with the
business row and the outbox row, the relay, the broker, the consumer and its database with
the Inbox row and the business change."""
import os

import shapes as D
import style as S

A, B, C = 76, 302, 528          # column centres
W = 140


def zone(x0, y0, x1, y1, title):
    return (f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="8" fill="rgba(31,36,48,0.02)" '
            f'stroke="{S.MUTED}" stroke-width="1" stroke-dasharray="4,3"/>'
            + D.label((x0 + x1) / 2, y0 + 18, [title], size=S.TAG, fill=S.SOFT))


def build():
    nodes, wires, labels, zones = [], [], [], []

    def add(item):
        svg, box = item
        nodes.append(svg)
        return box

    # row 1: producer -> its database (one transaction) ; relay -> broker
    r1 = 40
    prod = add(D.node(A, r1, W, 'Producer service', ['handles the request'], h=96))
    zx0, zx1 = B - 92, B + 92
    zones.append(zone(zx0, r1 - 32, zx1, r1 + 104, "Producer's database"))
    biz = add(D.plain(B, r1 + 18, 160, 30, ['business row']))
    obx = add(D.plain(B, r1 + 62, 160, 30, ['outbox row (the event)'], kind='focal'))
    relay = add(D.node(C, r1, W, 'Outbox relay', ['reads unpublished', 'rows, publishes'], h=96))
    wires.append(D.wire([(prod[2], r1 + 40), (zx0, r1 + 40)], color=S.ACCENT, marker='arrow-accent'))
    labels.append(D.label((prod[2] + zx0) / 2, r1 + 30, ['one'], fill=S.ACCENT))
    labels.append(D.label((prod[2] + zx0) / 2, r1 + 62, ['transaction'], fill=S.ACCENT))
    wires.append(D.wire([(obx[2], (obx[1] + obx[3]) / 2), (relay[0], (obx[1] + obx[3]) / 2)]))
    labels.append(D.label((zx1 + relay[0]) / 2, (obx[1] + obx[3]) / 2 - 10, ['poll']))

    # row 2: broker -> consumer -> its database (one transaction)
    r2 = 236
    broker = add(D.node(C, r2, W, 'Message broker', ['delivers at least', 'once'], h=96))
    cons = add(D.node(B, r2, W, 'Consumer service', ['checks the Inbox', 'first'], h=96))
    cx0, cx1 = 8, A + 92
    czone_top = r2 - 32
    zones.append(zone(cx0, czone_top, cx1, r2 + 104, "Consumer's database"))
    inbox = add(D.plain((cx0 + cx1) / 2, r2 + 18, 152, 30, ['Inbox row (message id)'], kind='focal'))
    change = add(D.plain((cx0 + cx1) / 2, r2 + 62, 152, 30, ['business change']))
    # relay -> broker: publish, the broker confirms
    wires.append(D.wire([(C, relay[3]), (C, broker[1])]))
    labels.append(D.label(C - 10, (relay[3] + broker[1]) / 2 - 12, ['publish; after the broker', 'confirms, the row is', 'marked published'], anchor='end'))
    # broker -> consumer delivery (dashed), consumer -> broker ack (dashed)
    wires.append(D.wire([(broker[0], r2 + 30), (cons[2], r2 + 30)], dashed=True))
    labels.append(D.label((cons[2] + broker[0]) / 2, r2 + 20, ['deliver']))
    wires.append(D.wire([(cons[2], r2 + 66), (broker[0], r2 + 66)], dashed=True))
    labels.append(D.label((cons[2] + broker[0]) / 2, r2 + 86, ['ack after']))
    labels.append(D.label((cons[2] + broker[0]) / 2, r2 + 102, ['commit']))
    # consumer -> its database, one transaction
    wires.append(D.wire([(cons[0], r2 + 40), (cx1, r2 + 40)], color=S.ACCENT, marker='arrow-accent'))
    labels.append(D.label((cx1 + cons[0]) / 2, r2 + 30, ['one'], fill=S.ACCENT))
    labels.append(D.label((cx1 + cons[0]) / 2, r2 + 62, ['transaction'], fill=S.ACCENT))
    # duplicate note under the consumer's database
    note_y = r2 + 132
    labels.append(D.label(cx0 + 4, note_y, ['A message id already in the Inbox is acknowledged without a second change;',
                                             'the unique Inbox key also stops two copies delivered at the same time.'], anchor='start', fill=S.MUTED))

    leg, lx = D.legend([('call', 'call or database write'), ('msg', 'message through the broker'),
                        ('accent', 'one local transaction')], 8, note_y + 52)
    body = '\n'.join(zones + wires + labels + nodes + [leg])
    return body, 604, note_y + 64


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'outbox-inbox.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'outbox-inbox', 'Transactional Outbox and Inbox',
        'A producer writes its business row and an outbox row in one transaction; a relay publishes the stored '
        'event and marks it published after the broker confirms; the consumer writes an Inbox row with the '
        'message id and its business change in one transaction and acknowledges after the commit.', w, h, body))
    print(out, w, h)
