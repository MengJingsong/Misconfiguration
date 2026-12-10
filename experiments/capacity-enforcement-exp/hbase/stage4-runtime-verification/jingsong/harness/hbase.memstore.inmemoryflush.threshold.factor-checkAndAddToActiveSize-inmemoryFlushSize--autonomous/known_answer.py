#!/usr/bin/env python3
"""Order 71: known-answer inputs for analyze_unit.py and analyze_cluster.py (one per verdict branch, plus a
malformed line and a missing/NA reading). Builds them under known-answer/, runs the analyzers, compares the
VERDICT prefix with the expected one. Usage: known_answer.py <harness dir>"""
import os, sys, json, subprocess, shutil
H = sys.argv[1]
K = os.path.join(H, 'known-answer'); shutil.rmtree(K, ignore_errors=True); os.makedirs(K)
C = 1056; N = 50000
TEXP = {'null': 2097148, '0.01': 1342177, '0.05': 6710886, '0.1': 13421772}

def probe(tag, T, F, sd, maxA, act, hmin=1160.0, hmax=1160.5, n=N):
    sds = ','.join('%dx%d' % kv for kv in sorted(sd.items())) or '-'
    mn = min(sd) if sd else 9223372036854775807; mx = max(sd) if sd else 0
    return ('PROBE %s T=%d c=%d predictedS=%d predictedF=%d F=%d minS=%d maxS=%d maxActiveAfterPut=%d activeNow=%d '
            'heapPerCell=1160 N=%d Sdist=%s hpcMin=%.3f hpcMax=%.3f' % (tag, T, C, (T // C + 1) * C, n // (T // C + 1), F, mn, mx, maxA, act, n, sds, hmin, hmax))

def good_unit():
    L = []
    for f in ['null', '0.01', '0.05', '0.1']:
        T = TEXP[f]; n = T // C + 1
        L.append(probe('sweep factor=' + f, T, N // n, {n * C: N // n}, (n - 1) * C, (N % n) * C))
    T = TEXP['0.01']; n = T // C + 1
    L.append(probe('concurrent', T, 39, {n * C: 39}, 1343000, 0))
    L.append(probe('replay-on', T, 0, {}, N * C, N * C, -1, 0))
    L.append(probe('replay-off+1', T, 1, {N * C: 1}, N * C, C))
    return L

def unit_case(name, lines, sf='Tests run: 3, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 30 s - in org.apache.hadoop.hbase.regionserver.TestInMemoryFlushThresholdProbe'):
    d = os.path.join(K, 'unit-' + name); os.makedirs(d)
    open(os.path.join(d, 'probe-lines.txt'), 'w').write('\n'.join(lines) + '\n')
    open(os.path.join(d, 'org.apache.hadoop.hbase.regionserver.TestInMemoryFlushThresholdProbe.txt'), 'w').write(sf + '\n')
    return d

cases = []
L = good_unit(); cases.append(('unit', unit_case('pass', L), 'Confirmed'))
L = good_unit(); T = TEXP['0.01']; L[4] = probe('concurrent', T, 39, {1343232: 38, 1344288: 1}, 0, 0)
cases.append(('unit', unit_case('over-cap', L), 'Refuted'))
L = good_unit(); L = [l for l in L if 'replay-on' not in l] + ['PROBE replay-on garbled line T=']
cases.append(('unit', unit_case('malformed-missing', L), 'Not confirmed'))
L = good_unit(); L[5] = probe('replay-on', T, 3, {N * C // 3: 3}, N * C, 0, -1, 0)
cases.append(('unit', unit_case('replay-bypass-differs', L), 'Partial'))
L = good_unit(); L[0] = probe('sweep factor=null', TEXP['0.01'], 39, {1343232: 39}, 1342176, 0)
cases.append(('unit', unit_case('knob-not-reaching', L), 'Refuted'))

# ---- cluster
SF = {'t_def': 2097148, 't_f001': 1342177, 't_f005': 6710886, 't_f010': 13421772, 't_pc': 2097148}
PR = {'t_def': '2.00 MB', 't_f001': '1.28 MB', 't_f005': '6.40 MB', 't_f010': '12.80 MB', 't_pc': '2.00 MB'}
def cluster_case(name, mod=None, nojmx=None, replay='ok', mssmod=None, pcflush=3):
    d = os.path.join(K, 'cluster-' + name); os.makedirs(d)
    log, marks = ['2026-12-10 boot line'], []
    def mark(m): marks.append('MARK %s 1796880000.0 %d' % (m, len(log)))
    mark('started')
    for t in ['t_none', 't_def', 't_f001', 't_f005', 't_f010', 't_pc']:
        enc = ('%032x' % (abs(hash(t)) % (1 << 120)))
        open(os.path.join(d, 'regions-%s.txt' % t), 'w').write('REGION %s %s\n' % (t, enc))
        mark('pre-' + t)
        log.append('INFO  [RS_OPEN_REGION] regionserver.HRegion: Onlined %s' % enc)
        if t != 't_none':
            log.append('INFO  [StoreOpener-%s-1] regionserver.CompactingMemStore: Store=f, in-memory flush size threshold=%s, immutable segments index type=CHUNK_MAP, compactor=BASIC' % (enc, PR[t]))
        mark('created-' + t)
        F, S = 0, []
        if t != 't_none':
            T = SF[t]; n = T // C + 1; F = N // n; S = [n * C] * F
        if mod: F, S = mod(t, F, S)
        for i in range(F):
            log.append('TRACE [RpcServer.default.FPBQ.Fifo.handler=29] regionserver.CompactingMemStore: IN-MEMORY FLUSH: Pushing active segment into compaction pipeline')
            if i < len(S) and i % 3 != 2:
                log.append('DEBUG [MemStoreCompactor] regionserver.CompactionPipeline: Compaction pipeline segment type=CSLMImmutableSegment, empty=no, cellCount=%d, cellSize=%d, totalHeapSize=%d, min timestamp=1, max timestamp=2Num uniques -1;  flattened' % (S[i] // C, S[i], S[i] + 100000))
        if t == 't_pc':
            for _ in range(pcflush):
                log.append('INFO  [MemStoreFlusher.0] regionserver.HRegion: Finished flush of dataSize ~15.0 M/15728640, heapSize ~16.0 M/16777300, currentSize=1.0 M/1048576 for %s in 300ms, sequenceid=9, compaction requested=false' % enc)
        mark('loaded-' + t); mark('settled-' + t); mark('jmx-' + t)
        mss = N * C if t != 't_pc' else 9000000
        if mssmod: mss = mssmod(t, mss)
        if nojmx == t:
            open(os.path.join(d, 'jmx-regions-%s.json' % t), 'w').write('Traceback: urllib.error.URLError\n')
        else:
            json.dump({'beans': [{'name': 'Hadoop:service=HBase,name=RegionServer,sub=Regions',
                                  'Namespace_default_table_%s_region_%s_metric_memStoreSize' % (t, enc): mss}]},
                      open(os.path.join(d, 'jmx-regions-%s.json' % t), 'w'))
        mark('dropped-' + t)
    if replay:
        enc = 'ab' * 16
        open(os.path.join(d, 'regions-replay.txt'), 'w').write('REGION t_f001 %s\n' % enc)
        mark('prekill-replay')
        log.append('INFO  [RS_OPEN_REGION] regionserver.HRegion: Replaying edits from file:/x/data/default/t_f001/%s/recovered.edits/0000000000000000005' % enc)
        if replay == 'bypass-differs':
            log.append('TRACE [x] regionserver.CompactingMemStore: IN-MEMORY FLUSH: Pushing active segment into compaction pipeline')
        log.append('INFO  [RS_OPEN_REGION] regionserver.HRegion: Finished flush of dataSize ~50.35 MB/52800000, heapSize ~56 M/58000000, currentSize=0 B/0 for %s in 900ms' % enc)
        mark('reopened-replay'); mark('plus100-replay')
    open(os.path.join(d, 'master.log.copy'), 'w').write('\n'.join(log) + '\n')
    open(os.path.join(d, 'marks.txt'), 'w').write('\n'.join(marks) + '\n')
    return d

cases.append(('cluster', cluster_case('pass'), 'Confirmed'))
cases.append(('cluster', cluster_case('over-cap', mod=lambda t, F, S: (F, ([S[0] + 2 * C] + S[1:]) if t == 't_f005' else S)), 'Refuted'))
cases.append(('cluster', cluster_case('jmx-NA', nojmx='t_f010'), 'Not confirmed'))
cases.append(('cluster', cluster_case('none-shows-lines', mod=lambda t, F, S: ((2, [2097216, 2097216]) if t == 't_none' else (F, S))), 'Not confirmed'))
cases.append(('cluster', cluster_case('replay-differs', replay='bypass-differs'), 'Partial'))
cases.append(('cluster', cluster_case('F-off-by-2', mod=lambda t, F, S: ((F + 2, S) if t == 't_f001' else (F, S))), 'Partial'))
cases.append(('cluster', cluster_case('replay-not-tested', replay=None), 'Confirmed'))
cases.append(('cluster', cluster_case('store-tracks-T', mssmod=lambda t, m: 13500000 if t == 't_f010' else m), 'Refuted'))
cases.append(('cluster', cluster_case('pc-no-flush', pcflush=0), 'Not confirmed'))

bad = 0
for kind, d, exp in cases:
    script = os.path.join(H, 'analyze_%s.py' % kind)
    out = subprocess.run([sys.executable, script, d], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True).stdout
    v = [l for l in out.split('\n') if l.startswith('VERDICT ')]
    got = v[-1][8:] if v else '(no verdict: %s)' % out[-300:]
    ok = got.startswith(exp)
    bad += not ok
    print('%s %-8s %-28s expected %-14s got %s' % ('OK ' if ok else 'BAD', kind, os.path.basename(d), exp, got))
print('known-answer: %d of %d as expected' % (len(cases) - bad, len(cases)))
sys.exit(1 if bad else 0)
