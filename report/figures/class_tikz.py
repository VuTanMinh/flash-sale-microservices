"""Draw the report's class diagrams as vector UML figures from their .mmd sources.

Reads report/figures/class-<name>.mmd (classes with attributes, operations and an optional
stereotype; associations --> and dependencies ..> with a label) and writes
report/figures/class-<name>.pdf. Each class is a three-part box (name, attributes,
operations); a static operation is underlined. Where each class sits and how each relation
is routed (right angles, label beside the line) is set in LAYOUT below. A line outside this
subset, or a class or relation without a layout entry, stops the run with an error.
Text is 9 pt at printed size; the figure is included at its natural size.

    python report/figures/class_tikz.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

# place: TikZ position of each class; route: path between two classes (%(lab)s = label node)
LAYOUT = {
    'order-service': {
        'place': {
            'OutboxEvent': 'at (0,0)',
            'OrderStatusHistory': '[left=8mm of OutboxEvent.north west, anchor=north east]',
            'ProcessedMessage': '[right=8mm of OutboxEvent.north east, anchor=north west]',
            'Order': '[below=26mm of OutboxEvent.south, anchor=north]',
            'OrderState': '[below=22mm of Order.south, anchor=north, xshift=-42mm]',
            'InvalidOrderStateTransitionException': '[below=22mm of Order.south, anchor=north, xshift=48mm]',
        },
        'route': {
            ('OutboxEvent', 'Order'): '(OutboxEvent.south) -- %(lab)s (Order.north)',
            ('OrderStatusHistory', 'Order'): '(OrderStatusHistory.south) |- %(lab)s (Order.west)',
            ('Order', 'OrderState'): '([xshift=-10mm]Order.south) |- %(lab)s (OrderState.east)',
            ('Order', 'InvalidOrderStateTransitionException'):
                '([xshift=10mm]Order.south) |- %(lab)s (InvalidOrderStateTransitionException.west)',
        },
        'label': {
            ('OutboxEvent', 'Order'): 'right=4pt, pos=0.45, align=left',
            ('OrderStatusHistory', 'Order'): 'right=4pt, pos=0.2, align=left',
            ('Order', 'OrderState'): 'left=4pt, pos=0.15, align=right',
            ('Order', 'InvalidOrderStateTransitionException'): 'right=4pt, pos=0.15, align=left',
        },
    },
    'event-contracts': {
        'place': {
            'StockReservedEto': 'at (0,0)',
            'OrderPlacedEto': '[left=8mm of StockReservedEto.north west, anchor=north east]',
            'StockRejectedEto': '[right=8mm of StockReservedEto.north east, anchor=north west]',
            'OrderProcessingStartedEto': '[anchor=north east] at ([yshift=-8mm, xshift=-4mm]OrderPlacedEto.south -| StockReservedEto.south)',
            'OrderProcessedEto': '[anchor=north west] at ([yshift=-8mm, xshift=4mm]OrderPlacedEto.south -| StockReservedEto.south)',
        },
        'route': {}, 'label': {},
    },
}


class Unsupported(Exception):
    pass


def parse(path):
    lines = [l.strip() for l in open(path, encoding='utf8').read().splitlines() if l.strip()]
    if lines[0] != 'classDiagram':
        raise Unsupported('first line must be classDiagram')
    classes, rels, cur = {}, [], None
    for s in lines[1:]:
        if cur is not None:
            if s == '}':
                cur = None
            elif re.fullmatch(r'<<\w+>>', s):
                classes[cur]['stereo'] = s[2:-2]
            elif '(' in s:
                classes[cur]['ops'].append(s)
            else:
                classes[cur]['attrs'].append(s)
            continue
        m = re.fullmatch(r'class (\w+)( \{)?', s)
        if m:
            classes[m.group(1)] = {'stereo': None, 'attrs': [], 'ops': []}
            cur = m.group(1) if m.group(2) else None
            continue
        m = re.fullmatch(r'(\w+) (-->|\.\.>) (\w+) : (.+)', s)
        if m:
            rels.append(m.groups())
            continue
        raise Unsupported(f'{path}: construct not supported: {s!r}')
    return classes, rels


def esc(s):
    return s.replace('\\', r'\textbackslash{}').replace('_', r'\_').replace('&', r'\&').replace('#', r'\#')


def member(s):
    if s.endswith('$'):
        return r'\underline{' + esc(s[:-1]) + '}'
    return esc(s)


TEMPLATE = r"""\documentclass[tikz,border=3pt]{standalone}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usetikzlibrary{shapes.multipart,arrows.meta,positioning}
\begin{document}
\fontsize{9}{11}\selectfont\sffamily
\begin{tikzpicture}[
  cls/.style={rectangle split, rectangle split parts=3, draw=violet!70, fill=violet!6,
              inner xsep=5pt, inner ysep=5pt, rectangle split part align={center,left,left}},
  assoc/.style={-{Stealth[length=2.2mm]}, thick},
  dep/.style={-{Straight Barb[length=2.2mm]}, thick, dashed},
  lbl/.style={inner sep=0pt, text width=25mm, execute at begin node={\hyphenpenalty=10000 }}]
%s
\end{tikzpicture}
\end{document}
"""


def build(name, classes, rels):
    lay = LAYOUT[name]
    if set(lay['place']) != set(classes):
        raise Unsupported(f'{name}: LAYOUT does not list exactly the classes of the source')
    out = []
    for cname in lay['place']:      # in layout order, so that relative places resolve
        c = classes[cname]
        head = (r'\begin{tabular}{@{}c@{}}{\guillemotleft}' + c['stereo'] + r'{\guillemotright}\\\textbf{'
                + esc(cname) + r'}\end{tabular}' if c['stereo'] else r'\textbf{' + esc(cname) + '}')
        rows = lambda xs: r'\begin{tabular}{@{}l@{}}' + r'\\'.join(member(x) for x in xs) + r'\end{tabular}'
        attrs = rows(c['attrs']) if c['attrs'] else r'\strut'
        ops = rows(c['ops']) if c['ops'] else r'\strut'
        out.append(f'\\node[cls] ({cname}) {lay["place"][cname]} {{{head}\\nodepart{{two}}{attrs}\\nodepart{{three}}{ops}}};')
    for a, kind, b, label in rels:
        if (a, b) not in lay['route']:
            raise Unsupported(f'{name}: no route for {a} {kind} {b}')
        lab = f'node[lbl, {lay["label"][(a, b)]}] {{{esc(label)}}}'
        out.append(f'\\draw[{"dep" if kind == "..>" else "assoc"}] ' + lay['route'][(a, b)] % {'lab': lab} + ';')
    return TEMPLATE % '\n'.join(out)


def run(name):
    classes, rels = parse(os.path.join(HERE, f'class-{name}.mmd'))
    tex = build(name, classes, rels)
    tmp = tempfile.mkdtemp(prefix='class-tikz-')
    open(os.path.join(tmp, f'class-{name}.tex'), 'w', encoding='utf8').write(tex)
    r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', f'class-{name}.tex'],
                       cwd=tmp, capture_output=True, text=True, encoding='latin1')
    if r.returncode:
        raise RuntimeError(r.stdout[-3000:])
    shutil.copy(os.path.join(tmp, f'class-{name}.pdf'), os.path.join(HERE, f'class-{name}.pdf'))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f'class-{name}.pdf')


if __name__ == '__main__':
    for nm in sys.argv[1:] or list(LAYOUT):
        run(nm)
