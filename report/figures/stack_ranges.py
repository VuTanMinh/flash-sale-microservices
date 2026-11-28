"""Layout copies of the generated result tables that fit the page at a legible size.

The analysis scripts write each cell as "median (min--max)" on one line, which makes the tables too wide to print
at the report's table size. This script writes a copy of each table to figures/layout/ in which every such cell
puts the range on a second line (\\stk{median}{(min--max)}) and long header labels are broken into two lines.
No value, row or column changes; the generated originals stay untouched.

    python report/figures/stack_ranges.py
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCES = ['official/tab-api.tex', 'official/tab-decision.tex', 'official/tab-stages.tex',
           'official/tab-recovery.tex', 'official/tab-overload.tex', 'official/tab-reliability.tex',
           'official/tab-cpu.tex', 'official/tab-resources.tex', 'official/tab-correctness.tex',
           'supplementary/tab-supp-anchor.tex', 'supplementary/tab-supplementary.tex',
           'backpressure/tab-backpressure.tex']
RANGE = re.compile(r'^(\s*)(\S(?:.*?\S)?)\s+(\([^()]*--[^()]*\))(\s*)$')


def stack_header(cell):
    m = re.match(r'^(\s*\\textbf\{)(.*)(\}\s*)$', cell)
    if not m:
        return cell
    words = m.group(2).split(' ')
    if len(m.group(2)) <= 10 or len(words) < 2:
        return cell
    # break at the space closest to the middle
    best = min(range(1, len(words)), key=lambda i: abs(len(' '.join(words[:i])) - len(' '.join(words[i:]))))
    return f"{m.group(1)}\\stk{{{' '.join(words[:best])}}}{{{' '.join(words[best:])}}}{m.group(3)}"


def ragged_spec(text):
    """p-columns in the tabular spec are set ragged-right, so cell text is never stretched (justified)."""
    def fix(m):
        return m.group(0).replace('p{', '>{\\raggedright\\arraybackslash}p{') if 'raggedright' not in m.group(0) else m.group(0)
    return re.sub(r'\\begin\{tabular\}\{(?:[^{}]|\{[^{}]*\})*\}', fix, text, count=1)


def convert(text):
    text = ragged_spec(text)
    out = []
    for line in text.split('\n'):
        if '&' not in line or line.lstrip().startswith('%'):
            out.append(line)
            continue
        body, end = (line.rsplit('\\\\', 1) + [''])[:2] if line.rstrip().endswith('\\\\') or '\\\\' in line else (line, None)
        cells = body.split('&')
        if '\\rowcolor' in line:
            cells = [stack_header(c) if '\\multicolumn' not in c else c for c in cells]
        else:
            cells = [RANGE.sub(lambda m: f'{m.group(1)}\\stk{{{m.group(2)}}}{{{m.group(3)}}}{m.group(4)}', c) for c in cells]
        new = '&'.join(cells)
        out.append(new + ('\\\\' + end if end is not None else ''))
    return '\n'.join(out)


def main():
    for rel in SOURCES:
        src = os.path.join(HERE, rel)
        dst = os.path.join(HERE, 'layout', os.path.basename(rel))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(src, encoding='utf8') as f:
            text = f.read()
        with open(dst, 'w', encoding='utf8', newline='\n') as f:
            f.write(convert(text))
        print('layout/' + os.path.basename(rel))


if __name__ == '__main__':
    main()
