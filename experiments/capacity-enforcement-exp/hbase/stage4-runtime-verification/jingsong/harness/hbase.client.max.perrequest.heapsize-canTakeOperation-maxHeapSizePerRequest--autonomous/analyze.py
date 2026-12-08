#!/usr/bin/env python3
"""Stage-4 harness o13: checks run-1 readings against the frozen bands (case-amended.md A3, A6). Written before the freeze.
Usage: analyze.py unit <unit-lines.txt> <mvn-test.log>   |   analyze.py cluster <out-dir>"""
import re, sys, os, glob
H_U, CELL_U = 10336, 10035          # unit tier Put (HCalc)
H_C, CELL_C = 10384, 10056          # cluster tier PE Put (HCalc)

def unit(lines, mvn):
    t = open(lines).read()
    checks = re.findall(r'^CHECK run=(\S+) (.*) (PASS|FAIL)$', t, re.M)
    print('UNIT CHECK lines: %d, PASS %d, FAIL %d' % (len(checks), sum(c[2] == 'PASS' for c in checks),
                                                       sum(c[2] == 'FAIL' for c in checks)))
    for c in checks:
        if c[2] == 'FAIL': print('  FAIL', c[0], c[1])
    for m in re.finditer(r'^RUN (.*)$', t, re.M): print('  RUN', m.group(1))
    s = re.findall(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)', open(mvn).read())
    print('surefire:', s[-1] if s else 'none')
    # race SKIPs (task-count) recorded only
    print('otherSkip per run:', re.findall(r'^RUN run=(\S+) .* otherSkip=(\d+)', t, re.M))

def maxof(f, key):
    v = [int(x) for x in re.findall(key + r'=(\d+)', open(f).read(), re.I)]
    return max(v) if v else None

def cluster(d):
    res = {}
    def band(name, v, lo, hi):
        ok = v is not None and lo <= v <= hi
        print('BAND %-14s %-22s %s in [%s, %s] -> %s' % (name[0], name[1], v, lo, hi, 'PASS' if ok else 'FAIL'))
        res.setdefault('n', []).append(ok)
        return ok
    idle = open(os.path.join(d, 'idle.txt')).read().splitlines()
    print('IDLE', idle[0]); print('IDLE', idle[-1])
    mx = {}
    for run, L in [('L262144', 262144), ('L1048576', 1048576), ('L4194304', 4194304), ('L16777216', 16777216),
                   ('CALL262144', 262144), ('CBUF16777216', 16777216)]:
        f = os.path.join(d, run)
        if not os.path.exists(f + '.poll'):
            print('MISSING', run); res.setdefault('n', []).append(False); continue
        rq = maxof(f + '.poll', 'RequestSize_max'); qs = maxof(f + '.poll', 'queueSize')
        jm = open(f + '.jmx').read()
        ex = re.search(r'EXIT (\d+)', jm); cnt = re.search(r'COUNT (\d+) row', jm)
        b = re.search(r'BEFORE \S+ (.*)', jm).group(1); a = re.search(r'AFTER \S+ (.*)', jm).group(1)
        g = lambda s, k: int(re.search(k + r'=(\d+)', s, re.I).group(1))
        dmulti = g(a, 'rpcMultiRequestCount') - g(b, 'rpcMultiRequestCount')
        dbytes = g(a, 'receivedBytes') - g(b, 'receivedBytes')
        dops = g(a, 'RequestSize_num_ops') - g(b, 'RequestSize_num_ops')
        rss = maxof(f + '.poll', 'VmRSS_kB')
        print('RUN %s L=%d RequestSize_max=%s queueSize_max=%s exit=%s count=%s dMulti=%d dReceivedBytes=%d dOps=%d '
              'RS_VmRSS_max_kB=%s' % (run, L, rq, qs, ex and ex.group(1), cnt and cnt.group(1), dmulti, dbytes, dops, rss))
        band((run, 'exit==0'), int(ex.group(1)) if ex else None, 0, 0)
        band((run, 'count==80000'), int(cnt.group(1)) if cnt else None, 80000, 80000)
        if run.startswith('L'):
            k = L // H_C
            print('     k=%d pred~%d (k*(CELL+51)) ratio to L=%.4f' % (k, k * (CELL_C + 51), (rq or 0) / L))
            band((run, 'RequestSize_max'), rq, int(0.85 * L), L + 4096)
            band((run, 'queueSize_max<=8(L+4K)'), qs, 0, 8 * (L + 4096))
            mx[L] = rq
        elif run.startswith('CALL'):
            band((run, 'RequestSize_max'), rq, 1000 * CELL_C, 1000 * H_C + 4096)
        else:
            n = 2097152 // H_C + 1
            band((run, 'RequestSize_max'), rq, n * CELL_C, n * H_C + 4096)
    Ls = sorted(mx)
    for a, b in zip(Ls, Ls[1:]):
        r = (mx[b] / mx[a]) if mx[a] and mx[b] else None
        band(('ratio', '%d/%d' % (b, a)), None if r is None else round(r, 4), 3.7, 4.3)
    print('CLUSTER BANDS: %d/%d PASS' % (sum(res['n']), len(res['n'])))

if __name__ == '__main__':
    if sys.argv[1] == 'unit': unit(sys.argv[2], sys.argv[3])
    else: cluster(sys.argv[2])
