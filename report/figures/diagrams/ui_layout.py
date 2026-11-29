"""Figure in Section 4.3: low-fidelity layout of the demonstration page's flash-sale screen
(regions and what each shows) -> diagrams/ui-layout.html. Drawn from the built page
(demo-results/ui/index.html); it is a description of the layout, not an earlier mockup."""
import os

import shapes as D
import style as S

X0, X1 = 8, 596                 # page frame
GAP = 12


def region(x0, y0, x1, y1, lines, kind='external', bold_first=True):
    return D.plain((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, lines, kind=kind, bold_first=bold_first)


def build():
    parts = []

    def add(item):
        svg, box = item
        parts.append(svg)
        return box

    frame = (f'<rect x="{X0}" y="8" width="{X1 - X0}" height="0" rx="8" fill="none" stroke="{S.INK}" stroke-width="1"/>')
    x0, x1 = X0 + GAP, X1 - GAP
    y = 8 + GAP
    # title row: title and clock | mode switch
    mid = x0 + 0.62 * (x1 - x0)
    add(region(x0, y, mid - 6, y + 40, ['Flash Sale title and sale clock'], bold_first=False))
    add(region(mid + 6, y, x1, y + 40, ['Mode: Live API | Simulation'], kind='focal', bold_first=False))
    y += 40 + GAP
    # simulation-only controls
    add(region(x0, y, x1, y + 48, ['Simulation controls (Simulation mode only)',
                                   'scenario, Worker concurrency, Start the sale, Reset']))
    y += 48 + GAP
    # two columns
    split = x0 + 5 / 12 * (x1 - x0)
    top = y
    ly = top
    add(region(x0, ly, split - 6, ly + 64, ['Product photo'], bold_first=False))
    ly += 64 + 8
    add(region(x0, ly, split - 6, ly + 48, ['Name, price, stock bar', '"Only N left", "N sold"'], bold_first=True))
    ly += 48 + 8
    add(region(x0, ly, split - 6, ly + 48, ['Buy button', 'locks after the first press'], kind='focal'))
    ly += 48 + 8
    add(region(x0, ly, split - 6, ly + 64, ['Refusal notice', '429 or 503, then a retry', 'with the same key']))
    ly += 64
    ry = top
    add(region(split + 6, ry, x1, ry + 30, ['Behind the Buy button: status badge'], bold_first=True))
    ry += 30 + 8
    add(region(split + 6, ry, x1, ry + 48, ['Five counters', "Live API: this order's times; Simulation: totals"]))
    ry += 48 + 8
    add(region(split + 6, ry, x1, ry + 80, ['Order path, five stages',
                                            'Nginx gateway, Order Service + Outbox,', 'RabbitMQ, Inventory Service + Redis Lua,',
                                            'Process Worker']))
    ry += 80 + 8
    add(region(split + 6, ry, x1, ry + 48, ['Event log', 'the requests sent and the key moments']))
    ry += 48
    y = max(ly, ry) + GAP
    add(region(x0, y, x1, y + 36, ['Next drops (preview only, not for sale)'], bold_first=False))
    y += 36 + GAP
    frame = (f'<rect x="{X0}" y="8" width="{X1 - X0}" height="{y - 8}" rx="8" fill="none" stroke="{S.INK}" stroke-width="1"/>')
    return frame + '\n' + '\n'.join(parts), 604, y + 8


if __name__ == '__main__':
    body, w, h = build()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ui-layout.html')
    open(out, 'w', encoding='utf8').write(S.page(
        'ui-layout', 'Layout of the demonstration page',
        'The flash-sale screen: title and clock, the mode switch, the simulation controls, the product card on the '
        'left, the panel behind the Buy button on the right, and the next drops below.', w, h, body))
    print(out, w, h)
