#!/usr/bin/env python3
"""Order 75: known-answer check of analyze_unit.py and analyze_cluster.py (pre-freeze, 2026-12-10).
Builds hand-made inputs from the REAL pre-freeze instcheck outputs (unit instcheck2; cluster instcheck arms m2, ns),
one per verdict branch, under <out>/, runs both analyzers on each and compares the VERDICT with the expected one.
Usage: known_answer.py <run folder R> <out dir>"""
import os
import re
import shutil
import subprocess
import sys

R, OUT = sys.argv[1], sys.argv[2]
H = os.path.join(R, 'harness')
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
UF = ['caprow-lines.txt', 'org.apache.hadoop.hbase.regionserver.TestBlockingMemStoreSizeCap.txt']
CF = ['shell-writer.out', 'readings/storefiles-after-seed.txt', 'readings/rs-key-counts.txt',
      'readings/rs-key-lines.txt', 'readings/jmx-regions-plateau.json', 'readings/heap-base2.json',
      'readings/heap-p1.json', 'readings/heap-p2.json']


def unit_case(name, edit=None):
    d = os.path.join(OUT, 'unit-' + name)
    os.makedirs(d)
    for f in UF:
        shutil.copy(os.path.join(R, 'unit/instcheck2', f), d)
    if edit:
        p = os.path.join(d, 'caprow-lines.txt')
        t = edit(open(p).read())  # read before truncating
        open(p, 'w').write(t)
    return d


def cluster_case(name, edit=None):
    d = os.path.join(OUT, 'cluster-' + name)
    for a in ('m2', 'ns'):
        os.makedirs(os.path.join(d, a, 'readings'))
        for f in CF:
            s = os.path.join(R, 'cluster/instcheck', a, f)
            if os.path.exists(s):
                shutil.copy(s, os.path.join(d, a, f))
    if edit:
        edit(d)
    return d


def sub(path, pat, rep):
    t = open(path).read()
    t2 = re.sub(pat, rep, t, count=1, flags=re.M)
    assert t2 != t, (path, pat)
    open(path, 'w').write(t2)


def five_arm(d, flat=False):
    """Synthetic m4, m8, pc arms derived from the real m2 arm: B, message, plateau, FIRSTBUSY ok and heap scaled."""
    MB = 1024 * 1024
    base = int(re.search(r'"live_bytes": (\d+)', open(os.path.join(d, 'm2/readings/heap-base2.json')).read()).group(1))
    for a, mult in (('m4', 4), ('m8', 8), ('pc', 2)):
        shutil.copytree(os.path.join(d, 'm2'), os.path.join(d, a))
        if a == 'pc':  # same B as m2 (4 MiB x 4): the m2 readings unchanged
            continue
        B = mult * 8 * MB // 2 * 2
        ok = (B - 256) // 1136 + 1
        sub(os.path.join(d, a, 'shell-writer.out'), r'^FIRSTBUSY (epoch=\S+ t=\S+) ok=\d+ Over memstore limit=16.0 M',
            r'FIRSTBUSY \1 ok=%d Over memstore limit=%d.0 M' % (ok, B // MB))
        sub(os.path.join(d, a, 'shell-writer.out'), r'^RESULT ok=\d+', 'RESULT ok=%d' % ok)
        sub(os.path.join(d, a, 'readings/jmx-regions-plateau.json'), r'(table_blk_region_[0-9a-f]+_metric_memStoreHeapSize": )\d+',
            r'\g<1>%d' % (256 + ok * 1136))
        dh = 16365688 + 4096 * mult if flat else int(16365688 * mult / 2.0)
        sub(os.path.join(d, a, 'readings/heap-p2.json'), r'"live_bytes": \d+', '"live_bytes": %d' % (base + dh))


cases = []
uenv = dict(os.environ, ANALYZE_CASES='1:1,1:2,2:1,1:0', ANALYZE_THREADS='2')
cases.append(('unit', unit_case('pass'), uenv, 'Confirmed'))
cases.append(('unit', unit_case('partial-h-not-constant', lambda t: t.replace('mult=2 B=2097152 flushRead=1048576 h0=256 accepted=1846 lastDelta=1136',
                                                                             'mult=2 B=2097152 flushRead=1048576 h0=256 accepted=1846 lastDelta=1180')), uenv, 'Partial'))
cases.append(('unit', unit_case('refuted-rejected-reach-memstore', lambda t: t.replace('hAfterRejects=1048784', 'hAfterRejects=1049920')), uenv, 'Refuted'))
cases.append(('unit', unit_case('refuted-never-rejected', lambda t: re.sub(r'(mult=1 B=1048576 [^\n]*?) msg=[^\n]*', r'\1 msg=null', t, count=1)), uenv, 'Refuted'))
cases.append(('unit', unit_case('missing-lines', lambda t: ''), uenv, 'Not confirmed'))
cases.append(('unit', unit_case('malformed-and-echo', lambda t: t.replace('CAPROW mode=single flush=2097152', 'CAPROW mode=single flush=abc') +
                                '    System.out.println(String.format("CAPROW mode=single flush=%d mult=%d B=%d"\n'), uenv, 'Not confirmed'))
cenv = dict(os.environ, ARMS='m2,ns')
cases.append(('cluster', cluster_case('pass'), cenv, 'Confirmed'))
cases.append(('cluster', cluster_case('partial-heap-out-of-band', lambda d: sub(os.path.join(d, 'm2/readings/heap-p2.json'), r'"live_bytes": \d+', '"live_bytes": 62447768')), cenv, 'Partial'))
cases.append(('cluster', cluster_case('refuted-plateau-above-cap', lambda d: sub(os.path.join(d, 'm2/readings/jmx-regions-plateau.json'), r'(table_blk_region_[0-9a-f]+_metric_memStoreHeapSize": )\d+', r'\g<1>17777840')), cenv, 'Refuted'))
cases.append(('cluster', cluster_case('refuted-ok-grows-after-cap', lambda d: sub(os.path.join(d, 'm2/shell-writer.out'), r'^RESULT ok=\d+', 'RESULT ok=15000')), cenv, 'Refuted'))
cases.append(('cluster', cluster_case('missing-jmx-NA', lambda d: open(os.path.join(d, 'm2/readings/jmx-regions-plateau.json'), 'w').write('{"error": "NA"}\n')), cenv, 'Not confirmed'))
cases.append(('cluster', cluster_case('missing-heap-NA', lambda d: open(os.path.join(d, 'm2/readings/heap-p2.json'), 'w').write('jcmd failed\n')), cenv, 'Not confirmed'))
cases.append(('cluster', cluster_case('ns-blocked', lambda d: sub(os.path.join(d, 'ns/shell-writer.out'), r'^RESULT ok=(\d+) busy=0', r'RESULT ok=\1 busy=3')), cenv, 'Not confirmed'))
cases.append(('cluster', cluster_case('no-firstbusy-echo-only', lambda d: sub(os.path.join(d, 'm2/shell-writer.out'), r'^FIRSTBUSY ', 'hbase:040:0> FIRSTBUSY ')), cenv, 'Not confirmed'))
cases.append(('cluster', cluster_case('5arm-pass', five_arm), dict(os.environ), 'Confirmed'))
cases.append(('cluster', cluster_case('5arm-heap-flat', lambda d: five_arm(d, flat=True)), dict(os.environ), 'Refuted'))
allok = True
for tier, d, env, exp in cases:
    script = os.path.join(H, 'analyze_%s.py' % tier)
    out = subprocess.run([sys.executable, script, d], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         universal_newlines=True).stdout
    open(os.path.join(d, 'analyzer-output.txt'), 'w').write(out)
    v = [l for l in out.splitlines() if l.startswith('VERDICT:')]
    got = v[-1] if v else 'NO VERDICT LINE'
    ok = got.startswith('VERDICT: ' + exp)
    allok &= ok
    print('%-8s %-36s expected %-14s got %-70s %s' % (tier, os.path.basename(d), exp, got[:70], 'OK' if ok else 'MISMATCH'))
print('ALL KNOWN ANSWERS OK' if allok else 'KNOWN-ANSWER MISMATCH')
