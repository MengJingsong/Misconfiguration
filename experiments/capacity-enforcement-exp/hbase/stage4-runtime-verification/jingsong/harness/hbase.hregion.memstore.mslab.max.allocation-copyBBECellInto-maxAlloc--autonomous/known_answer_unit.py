#!/usr/bin/env python3
"""Known-answer inputs for analyze_unit.py (run1 mode), one per verdict branch. Builds synthetic probe outputs from
the B2c formulas (and the per-cell overheads seen in the instcheck), applies one mutation per case, runs the
frozen script and compares the VERDICT with the expected one.
usage: known_answer_unit.py <workdir> <analyze_unit.py>"""
import json
import math
import os
import shutil
import subprocess
import sys

S = 102432
BASE = 40_000_000


def synth(d, mut=None):
    os.makedirs(d, exist_ok=True)
    arms = [('K262144', '262144', 1000, 0), ('K102432', '102432', 1000, 0), ('K102431', '102431', 1000, 0),
            ('K4096', '4096', 1000, 0), ('KOFF', 'off', 1000, 0), ('N500', '262144', 500, 0),
            ('N2000', '262144', 2000, 0), ('PC', '4096', 1000, 33554432),
            ('R262144', '262144', 1000, 0), ('R102432', '102432', 1000, 0), ('R102431', '102431', 1000, 0),
            ('R4096', '4096', 1000, 0), ('ROFF', 'off', 1000, 0)]
    for tag, knob, n, fl in arms:
        mslab = knob in ('262144', '102432')
        if fl:
            lc, held, flushes, heap = 0, 16 * 102448 + 16 * 81, 3, 16 * 102520
        elif mslab:
            lc = math.ceil(n / 20)
            held, flushes, heap = lc * 2097168 + n * 95, 0, n * 102504
        else:
            lc = -1 if knob == 'off' else 0
            held, flushes, heap = n * 102448 + n * 81, 0, n * 102520
        r = dict(tag=tag, knob=knob, cells=n, S=S, labChunks=lc, mappedDelta=max(lc, 0), dataSize=n * S,
                 heapSizeAcct=heap, flushes=flushes, rejected=0, cellClass='x')
        flushed = 5000
        if mut:
            held, flushed = mut(tag, r, held, flushed)
        lines = ['START tag=%s knob=%s n=%d' % (tag, knob, n)]
        lines.append('RESULT ' + ' '.join('%s=%s' % kv for kv in r.items()))
        if mut and getattr(mut, 'echo', False) and tag == 'K4096':
            lines.append('   RESULT tag=K4096 knob=4096 labChunks=50 dataSize=0 rejected=9')
        lines.append('AFTERFLUSH mapped=0')
        open(os.path.join(d, tag + '.out'), 'w').write('\n'.join(lines) + '\n')
        for lab, v in (('base', BASE), ('held', BASE + held), ('flushed', BASE + flushed)):
            json.dump({'live_bytes': v}, open(os.path.join(d, '%s-%s.json' % (tag, lab)), 'w'))
    open(os.path.join(d, 'K4194304.out'), 'w').write(
        'RESULT tag=K4194304 knob=4194304 construct=FAILED exc=x root=java.lang.IllegalArgumentException rootMsg=m\n')


def m_refuted(tag, r, held, fl):
    return (held // 2 if tag in ('K102431', 'K4096', 'KOFF') else held), fl


def m_never(tag, r, held, fl):
    if tag == 'K4096':
        r['labChunks'] = 50
    return held, fl


def m_invalid(tag, r, held, fl):
    if tag == 'K262144':
        r['labChunks'] = 0
    return held, fl


def m_side(tag, r, held, fl):
    return (held + 3 * 1048576 if tag == 'K102431' else held), fl


def m_echo(tag, r, held, fl):
    return held, fl


m_echo.echo = True


def m_pc(tag, r, held, fl):
    if tag == 'PC':
        r['flushes'] = 0
        return 1000 * 102529, fl
    return held, fl


def m_data(tag, r, held, fl):
    if tag == 'K4096':
        r['dataSize'] = 0
    return held, fl


def m_nsweep(tag, r, held, fl):
    return (50 * 2097168 + 1000 * 95 if tag == 'N2000' else held), fl


def m_reject(tag, r, held, fl):
    if tag == 'K102431':
        r['rejected'] = 1000
    return held, fl


CASES = [
    ('pass', None, 'Confirmed'),
    ('refuted-halved', m_refuted, 'Refuted'),
    ('never-fired', m_never, 'Not confirmed'),
    ('invalid', m_invalid, 'Invalid run'),
    ('side-band', m_side, 'Partial'),
    ('echoed-line', m_echo, 'Confirmed'),
    ('pc-no-flush', m_pc, 'Not confirmed'),
    ('datasize', m_data, 'Refuted'),
    ('nsweep-flat', m_nsweep, 'Not confirmed'),
    ('rejected', m_reject, 'Refuted'),
    ('missing-json', 'missing', 'Not confirmed'),
]


def main():
    work, script = sys.argv[1], sys.argv[2]
    shutil.rmtree(work, ignore_errors=True)
    bad = 0
    for name, mut, want in CASES:
        d = os.path.join(work, name)
        synth(d, None if mut == 'missing' else mut)
        if mut == 'missing':
            os.remove(os.path.join(d, 'K102431-held.json'))
        out = subprocess.run([sys.executable, script, d, 'run1'], capture_output=True, text=True).stdout
        v = [l for l in out.splitlines() if l.startswith('VERDICT ')]
        got = v[-1][8:] if v else 'NONE'
        ok = got.startswith(want)
        bad += not ok
        print('%-5s %-16s expected=%-14s got=%s' % ('OK' if ok else 'BAD', name, want, got))
    print('KNOWN-ANSWER unit: %d/%d as expected' % (len(CASES) - bad, len(CASES)))


if __name__ == '__main__':
    main()
