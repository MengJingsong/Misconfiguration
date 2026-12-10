#!/usr/bin/env python3
"""Order 77: known-answer tests of analyze_unit.py and analyze_cluster.py (run before the freeze).
Usage: known_answer.py <work dir (~/writeup-hbase/s4/o77)>
Builds inputs under harness/known-answer/ from the real pre-freeze instcheck output (prefreeze/) plus hand-made edits, one
per verdict branch, runs each script and compares the verdict line with the expected one."""
import os, re, shutil, subprocess, sys
W = sys.argv[1]
H = os.path.join(W, 'harness'); K = os.path.join(H, 'known-answer'); P = os.path.join(W, 'prefreeze')
shutil.rmtree(K, ignore_errors=True); os.makedirs(K)
real = open(os.path.join(P, 'unit-instcheck-readings.txt')).read()
ARMS = 'u1_inst_2m,u2_inst_2m'
def unit(name, text, arms, expect):
    f = os.path.join(K, 'unit-' + name + '.txt'); open(f, 'w').write(text)
    o = subprocess.run(['python3', os.path.join(H, 'analyze_unit.py'), f, '--arms', arms], stdout=subprocess.PIPE,
                       universal_newlines=True).stdout
    v = [l for l in o.splitlines() if l.startswith('UNIT-VERDICT')][-1]
    ok = v.split(' | ')[0] == 'UNIT-VERDICT ' + expect
    print('KA unit %-14s expect=%-18s got=%s  %s' % (name, expect, v.split(' | ')[0][13:], 'OK' if ok else 'MISMATCH'))
    return ok
res = []
res.append(unit('pass-real', real, ARMS, 'Confirmed — caps'))
res.append(unit('refute-below', re.sub(r'(FSC-FLUSH u1_inst_2m i=3 heap=)\d+', r'\g<1>2000000', real), ARMS, 'Refuted'))
res.append(unit('refute-peak', re.sub(r'peakSampler=\d+', 'peakSampler=99999999', real), ARMS, 'Refuted'))
res.append(unit('partial-count', re.sub(r'(FSC-RESULT u1_inst_2m .*?)storefiles=\d+', r'\g<1>storefiles=999', real), ARMS, 'Partial'))
res.append(unit('malformed', real.replace('FSC-FLUSH u1_inst_2m i=2 heap=2256256', 'FSC-FLUSH u1_inst_2m i=2 heap=NA'), ARMS, 'Not confirmed'))
res.append(unit('missing-arm', real, ARMS + ',u1_8m', 'Not confirmed'))
res.append(unit('error-line', real + 'FSC-ERROR u2_inst_2m java.lang.OutOfMemoryError\n', ARMS, 'Not confirmed'))
ctrl = ('FSC-START u1_control_1g maxHeap=1 t=1\nFSC-INFO u1_control_1g regions=1\n'
        'FSC-RESULT u1_control_1g F=1073741824 eff=1073741824 batches=2 peakSampler=2256256 samples=9 peakAfterPut=2256256 '
        'after0=1128256 storefiles=0 flushCalls=0 blocked=0 residual=2256256 quiesceTimedOut=false\n'
        'FSC-AFTER u1_control_1g 1128256,2256256\nFSC-END u1_control_1g t=2\n'
        'FSC-START u2_control_1g maxHeap=1 t=1\nFSC-RESULT u2_control_1g F=1073741824 eff=1073741824 entries=20 seq=1019 '
        'storefiles=1 flushCalls=1 residual=256\nFSC-FLUSH u2_control_1g i=0 heap=2256256 off=0 data=2112000 seq=1019 thread=main tms=1\n'
        'FSC-FILES u2_control_1g 2000000\nFSC-END u2_control_1g t=2\n')
res.append(unit('controls-pass', ctrl, 'u1_control_1g,u2_control_1g', 'Confirmed — caps'))
res.append(unit('control-flush', ctrl.replace('storefiles=0 flushCalls=0', 'storefiles=3 flushCalls=0'), 'u1_control_1g,u2_control_1g', 'Not confirmed'))
res.append(unit('tableattr-32m', real.replace('u1_inst_2m', 'u1_tableAttr_8m_over_32m').replace('eff=2097152', 'eff=33554432'),
                'u1_tableAttr_8m_over_32m', 'Refuted'))
# cluster
C = os.path.join(K, 'cluster')
def cl(name, edit, expect):
    d = os.path.join(C, name)
    for a in ('I4', 'IC'):
        shutil.copytree(os.path.join(P, 'cluster', a), os.path.join(d, a))
    edit(d)
    o = subprocess.run(['python3', os.path.join(H, 'analyze_cluster.py'), d, 'I4', 'IC'], stdout=subprocess.PIPE,
                       universal_newlines=True).stdout
    open(os.path.join(d, 'analysis.out'), 'w').write(o)
    v = [l for l in o.splitlines() if l.startswith('CLUSTER-VERDICT')][-1]
    ok = v.split(' | ')[0] == 'CLUSTER-VERDICT ' + expect
    print('KA cluster %-14s expect=%-18s got=%s  %s' % (name, expect, v.split(' | ')[0][16:], 'OK' if ok else 'MISMATCH'))
    return ok
def sub(path, a, b, count=1):
    s = open(path).read(); assert a in s, (path, a); open(path, 'w').write(s.replace(a, b, count))
res.append(cl('pass-real', lambda d: None, 'Confirmed — caps'))
res.append(cl('refute-above', lambda d: sub(os.path.join(d, 'I4', 'm2-lines.txt'), 'heapSize ~4.89 MB/5130384', 'heapSize ~40.89 MB/42876384'), 'Refuted'))
res.append(cl('refute-below', lambda d: sub(os.path.join(d, 'I4', 'm2-lines.txt'), 'heapSize ~4.89 MB/5130384', 'heapSize ~3.00 MB/3145728'), 'Refuted'))
def m3big(d):
    open(os.path.join(d, 'I4', 'm3-004.json'), 'w').write('{"classes": {"org.apache.hadoop.hbase.regionserver.OnheapChunk": {"instances": 40, "bytes": 1}}}')
res.append(cl('partial-m3', m3big, 'Partial'))
def allna(d):
    t = open(os.path.join(d, 'IC', 'm1-poll.tsv')).read().splitlines()
    open(os.path.join(d, 'IC', 'm1-poll.tsv'), 'w').write('\n'.join([t[0]] + ['1\tNA\tNA\tNA\tNA'] * 5) + '\n')
res.append(cl('m1-all-NA', allna, 'Not confirmed'))
def m3err(d):
    import glob
    for p in glob.glob(os.path.join(d, 'I4', 'm3-*.json')): open(p, 'w').write('Traceback: jcmd failed\n')
res.append(cl('m3-errors', m3err, 'Not confirmed'))
res.append(cl('other-cause', lambda d: open(os.path.join(d, 'I4', 'm2-lines.txt'), 'a').write(
    '2026-12-10T06:51:20,000 INFO  [regionserver.LogRoller] wal.AbstractFSWAL: Too many WALs; count=40, max=32; forcing (partial) flush of 1 region(s): a0ae39d0db7912ae3416975f9d21b54a[info0]\n'), 'Not confirmed'))
res.append(cl('control-flush', lambda d: open(os.path.join(d, 'IC', 'm2-lines.txt'), 'a').write(
    '2026-12-10T06:53:30,000 INFO  [MemStoreFlusher.0] regionserver.HRegion: Finished flush of dataSize ~30.10 MB/31560000, heapSize ~32.28 MB/33845832, currentSize=0 B/0 for 2a8b2734e2d77662c86ec853a1d430bf in 900ms, sequenceid=9, compaction requested=false\n'), 'Not confirmed'))
res.append(cl('pe-unfinished', lambda d: sub(os.path.join(d, 'IC', 'pe.out'), 'for 30000 rows', 'for 29999 rows', 5), 'Not confirmed'))
print('KA summary: %d/%d as expected' % (sum(res), len(res)))
