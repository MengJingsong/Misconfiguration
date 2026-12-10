#!/usr/bin/env python3
"""Order 79: build case-amended.md from case-as-filed.md by inserting the dated stage-4 audit amendments A1-A9
(2026-12-10, all before any reading of run 1) in front of the given anchor lines. Usage: amend.py <workdir>"""
import sys, os

W = sys.argv[1]
src = open(os.path.join(W, 'case-as-filed.md')).read().split('\n')
blocks = {}  # anchor prefix -> text inserted before the first line starting with it
for name in sorted(os.listdir(os.path.join(W, 'harness', 'amendments'))):
    if not name.endswith('.md'):
        continue
    t = open(os.path.join(W, 'harness', 'amendments', name)).read().rstrip('\n')
    anchor, _, body = t.partition('\n')
    assert anchor.startswith('ANCHOR: '), name
    blocks.setdefault(anchor[len('ANCHOR: '):], []).append(body.strip('\n'))
out, used = [], set()
for line in src:
    for a, bodies in blocks.items():
        if a not in used and line.startswith(a):
            for b in bodies:
                out.extend(b.split('\n'))
                out.append('')
            used.add(a)
    out.append(line)
missing = set(blocks) - used
assert not missing, missing
open(os.path.join(W, 'case-amended.md'), 'w').write('\n'.join(out))
print('inserted', sum(len(v) for v in blocks.values()), 'blocks at', len(used), 'anchors')
