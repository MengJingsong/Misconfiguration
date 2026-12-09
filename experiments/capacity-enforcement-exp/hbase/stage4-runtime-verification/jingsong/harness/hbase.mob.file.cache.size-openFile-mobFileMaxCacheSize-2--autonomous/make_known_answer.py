#!/usr/bin/env python3
"""Writes the synthetic known-answer inputs for analyze_unit.py and analyze_cluster.py (A8), one directory per
verdict branch, under harness/known-answer/{unit,cluster}/<case>/, with expected.txt holding the expected verdict
prefix. Real pre-freeze instcheck outputs are checked separately (known_answer.sh)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_unit import pred, pred_evicted  # noqa: E402

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'known-answer')
CL = ['org.apache.hadoop.hbase.mob.CachedMobFile', 'org.apache.hadoop.hbase.io.hfile.HFilePreadReader']


def heap_json(path, live, cached, readers):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump({'live_bytes': live, 'classes': {CL[0]: {'instances': cached, 'bytes': 0},
                                               CL[1]: {'instances': readers, 'bytes': 0}}}, open(path, 'w'))


def unit_case(name, expected, mutate=None, F=200, K=2000, caps=(0, 20, 50, 1000), r=234000):
    d = os.path.join(BASE, 'unit', name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'expected.txt'), 'w').write(expected + '\n')
    for c in caps:
        arm = 'cap%d' % c
        if c <= 0:
            s1 = s2 = mx = 0; miss = ev = 0
        elif c < F:
            s1, s2, mx = pred(c, F), pred(c, 2 * F), c + 1; miss, ev = 2 * F, pred_evicted(c, 2 * F)
        else:
            s1 = s2 = mx = F; miss, ev = F, 0
        st = {'arm': arm, 'c': c, 's1': s1, 's2': s2, 'mx': mx, 'miss': miss, 'ev': ev, 'bad': 0,
              'fds2': 2 * s2, 'heap0': 20000000, 'heap2': 20000000 + s2 * r, 'cached2': s2, 'rd2': 200 + s2,
              'drop': None, 'na': False, 'echo': False}
        if mutate:
            mutate(st)
        L = ['O59 ARM=%s CAP=%d PHASE=START F=%d K=%d pid=1 xmx=1 gc=PS' % (arm, c, F, K),
             '2026-12-08 INFO [main] O59 ARM=%s CAP=%d PHASE=SAMPLE at=p2 size=99999 (log-prefixed echo, ignored)' % (arm, c),
             'O59 ARM=%s CAP=%d PHASE=SAMPLE at=before size=0 maxSize=-1 miss=0 access=0 evicted=0 mobFds=0 liveHeap=%d' % (arm, c, st['heap0']),
             'O59 ARM=%s CAP=%d PHASE=PASS1 maxSize=%d badValues=%d' % (arm, c, st['mx'], st['bad']),
             'O59 ARM=%s CAP=%d PHASE=SAMPLE at=p1 size=%d maxSize=%d miss=%d access=%d evicted=%d mobFds=%d liveHeap=%d' % (
                 arm, c, st['s1'], st['mx'], min(st['miss'], F) if c > 0 else 0, F, pred_evicted(c, F) if 0 < c < F else 0, 2 * st['s1'], st['heap0'] + st['s1'] * r),
             'O59 ARM=%s CAP=%d PHASE=PASS2 maxSize=%d' % (arm, c, st['mx']),
             'O59 ARM=%s CAP=%d PHASE=SAMPLE at=p2 size=%d maxSize=%d miss=%d access=%d evicted=%d mobFds=%s liveHeap=%s' % (
                 arm, c, st['s2'], st['mx'], st['miss'], 2 * F, st['ev'], 'NA' if st['na'] else st['fds2'], st['heap2'])]
        if st['drop'] == 'p2':
            L = [l for l in L if 'at=p2 size=%d' % st['s2'] not in l or 'ignored' in l]
        open(os.path.join(d, 'lines-%s.txt' % arm), 'w').write('\n'.join(L) + '\n')
        heap_json(os.path.join(d, arm, 'before.heap.json'), st['heap0'], 0, 200)
        heap_json(os.path.join(d, arm, 'p2.heap.json'), st['heap2'], st['cached2'], st['rd2'])


def cluster_case(name, expected, mutate=None, F=400, K=4000, arms=(('C0', 0), ('C1000', 1000), ('C50', 50), ('C200', 200), ('C50r', 50), ('C1000r', 1000)), r=420000):
    d = os.path.join(BASE, 'cluster', name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'expected.txt'), 'w').write(expected + '\n')
    S = []
    for arm, c in arms:
        if c <= 0:
            s1 = s2 = 0; miss = ev = 0; acc = 0
        elif c < F:
            s1, s2 = pred(c, F), pred(c, 2 * F); miss, ev = 2 * F, pred_evicted(c, 2 * F); acc = 2 * F
        else:
            s1 = s2 = F; miss, ev = F, 0; acc = 2 * F
        st = {'arm': arm, 'c': c, 's1': s1, 's2': s2, 'miss': miss, 'ev': ev, 'fds2': s2, 'heap0': 60000000,
              'heap2': 60000000 + 2500000 + s2 * r, 'rd0': 403, 'rd2': 403 + s2, 'jmx2': s2, 'bad': 0, 'na': False,
              'drop_client': False}
        if mutate:
            mutate(st)
        S.append('O59C ARM=%s CAP=%d PHASE=base epoch=1 rspid=1 mobFds=0 allFds=500 jmxCount=0 jmxMiss=0 jmxEvicted=0 jmxAccess=0 liveHeap=%d CachedMobFile=0 HFilePreadReader=%d' % (arm, c, st['heap0'], st['rd0']))
        S.append('O59C ARM=%s CAP=%d PHASE=p1 epoch=2 rspid=1 mobFds=%d allFds=500 jmxCount=%d jmxMiss=%d jmxEvicted=0 jmxAccess=%d liveHeap=%d CachedMobFile=%d HFilePreadReader=%d' % (
            arm, c, st['s1'], st['s1'], min(miss, F), F if c > 0 else 0, st['heap0'] + st['s1'] * r, st['s1'], st['rd0'] + st['s1']))
        S.append('O59C ARM=%s CAP=%d PHASE=p2 epoch=3 rspid=1 mobFds=%d allFds=500 jmxCount=%s jmxMiss=%d jmxEvicted=%d jmxAccess=%d liveHeap=%d CachedMobFile=%d HFilePreadReader=%d' % (
            arm, c, st['fds2'], 'NA' if st['na'] else st['jmx2'], st['miss'], st['ev'], acc, st['heap2'], st['s2'], st['rd2']))
        os.makedirs(os.path.join(d, arm), exist_ok=True)
        if not st['drop_client']:
            open(os.path.join(d, arm, 'client.txt'), 'w').write(
                'warm: MOBCAP cmd=warm ok=20 bad=0 ms=1 epoch=1\n'
                'pass1: MOBCAP cmd=read ok=%d bad=%d ms=1 epoch=2\npass2: MOBCAP cmd=read ok=%d bad=0 ms=1 epoch=3\n' % (F - st['bad'], st['bad'], F))
    S.insert(1, '  echoed: O59C ARM=C50 CAP=50 PHASE=p2 jmxCount=999 (indented echo, ignored)')
    open(os.path.join(d, 'samples.txt'), 'w').write('\n'.join(S) + '\n')


def only(arm_c, **kv):
    def m(st):
        if st['c'] == arm_c if isinstance(arm_c, int) else st['arm'] == arm_c:
            st.update(kv)
    return m


if __name__ == '__main__':
    import shutil
    shutil.rmtree(BASE, ignore_errors=True)
    unit_case('pass', 'Confirmed')
    unit_case('overshoot', 'Refuted (row 2', only(20, mx=30))
    unit_case('leak', 'Refuted (row 3', only(50, fds2=380, rd2=200 + 190, heap2=20000000 + 190 * 234000))
    unit_case('control-fail', 'Not confirmed (row 4', only(1000, s2=10, mx=10, fds2=20, cached2=10, rd2=210, heap2=20000000 + 10 * 234000))
    unit_case('values-not-resolved', 'Not confirmed (MOB values', only(20, bad=3))
    unit_case('missing-sample', 'Not confirmed (a reading', only(50, drop='p2'))
    unit_case('na-field', 'Not confirmed (a reading', only(20, na=True))
    unit_case('heap-band-off', 'Partial', only(50, heap2=20000000 + 36 * 234000 + 12 * 2**20))
    cluster_case('pass', 'Confirmed')
    cluster_case('overshoot', 'Refuted (row 2', only('C200', s1=230, jmx2=194))
    cluster_case('leak', 'Refuted (row 3', only('C50', fds2=380, rd2=403 + 380, heap2=60000000 + 380 * 420000))
    cluster_case('control-fail', 'Not confirmed (row 4', only('C1000', s1=0, s2=0, jmx2=0, fds2=0, rd2=403, heap2=60000000, miss=0))
    cluster_case('client-missing', 'Not confirmed (a reading', only('C50r', drop_client=True))
    cluster_case('jmx-na', 'Not confirmed (a reading', only('C200', na=True))
    cluster_case('read-fail', 'Not confirmed (reads failed', only('C0', bad=5))
    cluster_case('fd-band-off', 'Partial', only('C200', fds2=197))
    print('written under', BASE)
