#!/usr/bin/env python3
"""Known-answer inputs for analyze_cluster.py (run1 mode), one per verdict branch. Builds synthetic arm folders in
the formats the real instcheck produced (readings.txt READING lines, measure-lib live-heap/jmx JSON, PE log lines,
/conf XML, poll TSV), applies one mutation per case, runs the frozen script and compares the VERDICT.
usage: known_answer_cluster.py <workdir> <analyze_cluster.py>"""
import json
import os
import shutil
import subprocess
import sys

OC = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'
ARMS = [('K262144', 262144, None), ('K102452', 102452, None), ('K102451', 102451, None), ('K4096', 4096, None),
        ('PC', 4096, 33554432)]
PE_OK = ('2026-12-10T07:27:54,466 INFO  [TestClient-0] hbase.PerformanceEvaluation: Finished class '
         'org.apache.hadoop.hbase.PerformanceEvaluation$SequentialWriteTest in 4080ms at offset 0 for 1000 rows\n'
         '2026-12-10T07:27:54,466 INFO  [TestClient-0] hbase.PerformanceEvaluation: Finished TestClient-0 in 4080ms over 1000 rows\n')


def synth(d, mut):
    for arm, knob, fl in ARMS:
        a = os.path.join(d, arm)
        os.makedirs(a, exist_ok=True)
        mslab = knob >= 102452
        st = dict(lb=31_500_000, cb=3, mb=3699, fl_b=0, fl_n1=0, alive=1, pe=PE_OK, knob=knob, jmx_n1=None)
        if fl:
            st.update(dl=33_000_000, dc=0, dm=32_000_000, fl_n1=3)
        elif mslab:
            st.update(dl=50 * 2097168 + 100_000, dc=50, dm=1000 * 102452)
        else:
            st.update(dl=1000 * 102472 + 80_000, dc=0, dm=1000 * 102452)
        if mut:
            mut(arm, st)
        lines = ['READING regions t0=aaa TestTable=bbb',
                 'READING label=B epoch=1 flushes_t0=1 flushes_TestTable=%d rs_alive=1' % st['fl_b'],
                 'READING label=N1 epoch=2 flushes_t0=1 flushes_TestTable=%d rs_alive=%d' % (st['fl_n1'], st['alive']),
                 'READING label=F epoch=3 flushes_t0=1 flushes_TestTable=%d rs_alive=1' % (st['fl_n1'] + 1)]
        if st.get('echo'):
            lines.append('  READING label=N1 epoch=9 flushes_t0=1 flushes_TestTable=7 rs_alive=0')
        open(os.path.join(a, 'readings.txt'), 'w').write('\n'.join(lines) + '\n')
        for lab, l, c in (('B', st['lb'], st['cb']), ('N1', st['lb'] + st['dl'], st['cb'] + st['dc']),
                          ('F', st['lb'] + 1000, st['cb'] + st['dc'])):
            json.dump({'live_bytes': l, 'classes': {OC: {'instances': c, 'bytes': c * 40}}},
                      open(os.path.join(a, 'live-%s.json' % lab), 'w'))
        for lab, m in (('B', st['mb']), ('N1', st['mb'] + st['dm']), ('F', st['mb'])):
            if lab == 'N1' and st['jmx_n1'] is not None:
                open(os.path.join(a, 'jmx-N1.json'), 'w').write(st['jmx_n1'])
            else:
                json.dump({'memStoreSize': m, 'memStoreHeapSize': m, 'memStoreOffHeapSize': 0},
                          open(os.path.join(a, 'jmx-%s.json' % lab), 'w'))
        if not st.get('nope'):
            open(os.path.join(a, 'pe-TestTable.out'), 'w').write(st['pe'])
        open(os.path.join(a, 'rs-conf.xml'), 'w').write(
            '<configuration><property><name>hbase.hregion.memstore.mslab.max.allocation</name><value>%d</value>'
            '<final>false</final><source>hbase-site.xml</source></property></configuration>' % st['knob'])
        open(os.path.join(a, 'poll-memstore.tsv'), 'w').write('epoch_ms\tx\n1\t3699\n2\tNA\n3\t%d\n' % (3699 + st['dm']))


def mk(f):
    return f


CASES = [
    ('pass', None, 'Confirmed'),
    ('echoed-line', lambda a, s: s.update(echo=True), 'Confirmed'),
    ('refuted-mem-halved', lambda a, s: a in ('K102451', 'K4096') and s.update(dm=s['dm'] // 2, dl=s['dl'] // 2),
     'Refuted'),
    ('refuted-heap-cut', lambda a, s: a == 'K4096' and s.update(dl=40_000_000), 'Refuted'),
    ('puts-fail-below-S', lambda a, s: a == 'K4096' and s.update(pe='ERROR java.io.IOException\n'), 'Refuted'),
    ('pe-log-missing', lambda a, s: a == 'K4096' and s.update(nope=True), 'Not confirmed'),
    ('never-fired', lambda a, s: a == 'K102451' and s.update(dc=50, dl=50 * 2097168), 'Not confirmed'),
    ('invalid-no-chunks', lambda a, s: a == 'K262144' and s.update(dc=0), 'Invalid run'),
    ('pc-unbounded', lambda a, s: a == 'PC' and s.update(fl_n1=0, dm=102_452_000, dl=102_552_000), 'Not confirmed'),
    ('flush-in-knob-arm', lambda a, s: a == 'K262144' and s.update(fl_n1=1), 'Not confirmed'),
    ('jmx-missing', lambda a, s: a == 'K4096' and s.update(jmx_n1=''), 'Not confirmed'),
    ('jmx-traceback', lambda a, s: a == 'K4096' and s.update(jmx_n1='Traceback (most recent call last):\n  x\n'),
     'Not confirmed'),
    ('pe-recreated', lambda a, s: a == 'K262144' and s.update(
        pe='2026-12-10T07:27:50,000 INFO  [main] hbase.PerformanceEvaluation: Table will be recreated: [x]\n' + PE_OK),
     'Not confirmed'),
    ('wrong-conf', lambda a, s: a == 'K4096' and s.update(knob=262144), 'Not confirmed'),
    ('side-boundary-0-chunks', lambda a, s: a == 'K102452' and s.update(dc=0, dl=1000 * 102472 + 80_000), 'Partial'),
    ('side-live-high', lambda a, s: a == 'K102451' and s.update(dl=1000 * 102472 + 7_000_000), 'Partial'),
]


def main():
    work, script = sys.argv[1], sys.argv[2]
    shutil.rmtree(work, ignore_errors=True)
    bad = 0
    for name, mut, want in CASES:
        d = os.path.join(work, name)
        synth(d, mut)
        out = subprocess.run([sys.executable, script, d, 'run1'], capture_output=True, text=True).stdout
        v = [l for l in out.splitlines() if l.startswith('VERDICT ')]
        got = v[-1][8:] if v else 'NONE'
        ok = got.startswith(want)
        bad += not ok
        print('%-4s %-24s expected=%-14s got=%s' % ('OK' if ok else 'BAD', name, want, got))
    print('KNOWN-ANSWER cluster: %d/%d as expected' % (len(CASES) - bad, len(CASES)))


if __name__ == '__main__':
    main()
