#!/usr/bin/env python3
"""strict-lenient.py STEM STRICT LENIENT EXCEPTION NOTE : record both classes of a filed case (owner rule 2026-12-09).

Phase 1 is frozen: owner calls are not ruled one by one. Each call is reported with two classes, strict (literal result
of the frozen design) and lenient (with the correction the call proposes). EXCEPTION = 'yes' when the call changed a
band or the verdict mapping after readings existed ("design changed after readings", the 42/45 kind; the owner looks at
each and the paper lists them separately), else 'no' (instrument, runbook or heap-size changes do not count).
Writes: a "Strict / lenient" section in results/<stem>.md; the _INDEX.md §1 Outcome-class cell
"<lenient> (lenient; strict: <strict>[; design changed after readings])" when the classes differ; queue.csv keeps the
lenient class (as file-stage4.py wrote it)."""
import os, sys
stem, strict, lenient, exc, note = sys.argv[1:6]
assert exc in ('yes', 'no')
HERE = os.path.dirname(os.path.abspath(__file__))
S3 = os.path.abspath(os.path.join(HERE, '..', '..', 'stage3-ai-deep-read', 'jingsong'))
rp = os.path.join(HERE, 'results', stem + '.md')
sec = '\n## Strict / lenient (owner rule 2026-12-09, not ruled individually)\n\n- **Strict** (literal result of the frozen design): %s\n- **Lenient** (with the correction the owner call proposes): %s\n- **Design changed after readings:** %s\n\n%s\n' % (
    strict, lenient, 'yes — listed separately for the owner and in the paper' if exc == 'yes' else 'no', note)
t = open(rp).read()
assert '## Strict / lenient' not in t
open(rp, 'w').write(t.rstrip('\n') + '\n' + sec)
if strict != lenient:
    ip = os.path.join(S3, '_INDEX.md'); L = open(ip).read().split('\n')
    hit = [i for i, l in enumerate(L) if '](cases/%s.md)' % stem in l and l.startswith('| [')]
    assert len(hit) == 1
    cells = L[hit[0]].split(' | ')
    cells[-1] = '%s (lenient; strict: %s%s) |' % (lenient, strict, '; design changed after readings' if exc == 'yes' else '')
    L[hit[0]] = ' | '.join(cells); open(ip, 'w').write('\n'.join(L))
print('recorded', stem, 'strict', strict, 'lenient', lenient, 'exception', exc)
