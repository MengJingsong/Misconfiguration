#!/usr/bin/env python3
"""Order 71 cluster-tier analyzer (B3 as amended A5-A8 and the band list A9, frozen 2026-12-10).
Usage: analyze_cluster.py <cluster phase dir: marks.txt, master.log.copy, regions-*.txt, jmx-regions-*.json> [--n 50000]
Prints the readings per table, one line per band (PASS/FAIL), the optional replay reading and 'VERDICT <row>'."""
import re, sys, os, json

C = 1056
MIB = 1 << 20
TEXP = {'t_def': 2097148, 't_f001': 1342177, 't_f005': 6710886, 't_f010': 13421772, 't_pc': 2097148}
BASIC4 = ['t_def', 't_f001', 't_f005', 't_f010']
TABLES = ['t_none'] + BASIC4 + ['t_pc']
UNIT = {'': 1, 'K': 1 << 10, 'M': 1 << 20, 'G': 1 << 30, 'T': 1 << 40}
RE_T = re.compile(r'Store=f, in-memory flush size threshold=([0-9.]+) ?([KMGT]?)B')
RE_IMF = re.compile(r'IN-MEMORY FLUSH: Pushing active segment into compaction pipeline')
RE_FLAT = re.compile(r'Compaction pipeline segment type=CSLMImmutableSegment, .*?cellCount=(\d+), cellSize=(\d+), totalHeapSize=(\d+).* flattened')
RE_FIN = re.compile(r'Finished flush of ')


def load(d):
    marks = {}
    for line in open(os.path.join(d, 'marks.txt')):
        p = line.split()
        if len(p) == 4 and p[0] == 'MARK':
            marks[p[1]] = (float(p[2]), int(p[3]))
    log = open(os.path.join(d, 'master.log.copy'), errors='replace').read().split('\n')
    return marks, log


def window(log, marks, a, b):
    if a not in marks or b not in marks:
        return None
    return log[marks[a][1]:marks[b][1]]   # lines after mark a up to and including the line count at mark b


def enc_of(d, label):
    p = os.path.join(d, 'regions-%s.txt' % label)
    if not os.path.exists(p):
        return None
    for line in open(p):
        f = line.split()
        if len(f) >= 3 and f[0] == 'REGION':
            return f[2]
    return None


def memstore(d, label, table, enc):
    p = os.path.join(d, 'jmx-regions-%s.json' % label)
    try:
        j = json.load(open(p))
        for b in j.get('beans', []):
            k = 'Namespace_default_table_%s_region_%s_metric_memStoreSize' % (table, enc)
            if k in b:
                return int(b[k])
    except Exception:
        return None
    return None


def main():
    d = sys.argv[1]
    nexp = 50000
    if '--n' in sys.argv:
        nexp = int(sys.argv[sys.argv.index('--n') + 1])
    marks, log = load(d)
    R = {}
    for t in TABLES:
        cw = window(log, marks, 'pre-' + t, 'created-' + t)
        lw = window(log, marks, 'created-' + t, 'settled-' + t)
        ww = window(log, marks, 'settled-' + t, 'jmx-' + t)
        enc = enc_of(d, t)
        r = dict(enc=enc, ok=cw is not None and lw is not None and enc is not None)
        if r['ok']:
            tl = [RE_T.search(x) for x in cw]
            tl = [m for m in tl if m]
            r['Tline'] = tl[-1].group(0) if tl else None
            r['Tparsed'] = float(tl[-1].group(1)) * UNIT[tl[-1].group(2)] if tl else None
            r['Tunit'] = UNIT[tl[-1].group(2)] if tl else None
            r['F'] = sum(1 for x in lw if RE_IMF.search(x))
            fl = [RE_FLAT.search(x) for x in lw]
            r['S'] = [int(m.group(2)) for m in fl if m]
            r['H'] = [int(m.group(3)) for m in fl if m]
            r['fin'] = sum(1 for x in lw + (ww or []) if RE_FIN.search(x) and enc in x)
        r['mss'] = memstore(d, t, t, enc) if enc else None
        R[t] = r
        print('READ %s enc=%s T-line=%r F=%s flattened=%d S-distinct=%s finished-flush(load+wait)=%s memStoreSize=%s' % (
            t, enc, r.get('Tline'), r.get('F'), len(r.get('S', [])), sorted(set(r.get('S', []))), r.get('fin'), r['mss']))
    bands = []
    def band(name, ok, note):
        bands.append((name, ok, note)); print('%s %s %s' % ('PASS' if ok else 'FAIL', name, note))
    notconf, refuted = [], []
    for t in TABLES:
        if not R[t]['ok'] or R[t]['mss'] is None:
            notconf.append('%s: missing marks/regions/jmx reading' % t)
    total = nexp * C
    for t in BASIC4:
        r = R[t]
        if not r['ok']:
            continue
        T = TEXP[t]; n = T // C + 1; Fexp = nexp // n
        if r['Tparsed'] is None:
            band('C1-T[%s]' % t, False, 'no threshold line'); notconf.append('%s: no threshold line' % t)
        else:
            res = 0.005 * r['Tunit']
            band('C1-T[%s]' % t, abs(r['Tparsed'] - T) <= res, '%r -> %.0f B, expected %d +- %.0f B (2-decimal print)' % (r['Tline'], r['Tparsed'], T, res))
        band('C2-F[%s]' % t, abs(r['F'] - Fexp) <= 1, 'F=%d expected %d +-1' % (r['F'], Fexp))
        if r['F'] == 0:
            notconf.append('%s: F=0 (store not compacting)' % t)
        band('C3-S[%s]' % t, 1 <= len(r['S']) <= max(r['F'], 0) and all(s == n * C for s in r['S']),
             '%d flattened, cellSize values %s, expected every = %d and 1 <= count <= F' % (len(r['S']), sorted(set(r['S'])), n * C))
        over = [s for s in r['S'] if s > T + C]
        if over:
            refuted.append('%s flattened cellSize > T + c: %s' % (t, sorted(set(over))))
        if r['mss'] is not None:
            band('C4-memStoreSize[%s]' % t, abs(r['mss'] - total) <= 0.02 * total, '%d expected %d +- 2%%' % (r['mss'], total))
            if r['mss'] <= 2 * T and r['mss'] < total / 2:
                refuted.append('%s memStoreSize %d tracks T (<= 2T and < N*c/2)' % (t, r['mss']))
    rs = [R[t] for t in BASIC4 if R[t]['ok']]
    if len(rs) == 4:
        if len(set(r['Tparsed'] for r in rs)) < 4 or len(set(tuple(sorted(set(r['S']))) for r in rs)) < 4:
            refuted.append('T lines or flattened S identical across the four tables')
    r = R['t_none']
    if r['ok']:
        ok = r['F'] == 0 and not r['S'] and r['Tline'] is None
        band('C5-t_none', ok, 'F=%d flattened=%d T-line=%r (want 0, 0, none)' % (r['F'], len(r['S']), r['Tline']))
        if r['F'] or r['S']:
            notconf.append('t_none shows in-memory lines (instrument)')
        if r['mss'] is not None:
            band('C4-memStoreSize[t_none]', abs(r['mss'] - total) <= 0.02 * total, '%d expected %d +- 2%%' % (r['mss'], total))
    r = R['t_pc']
    if r['ok']:
        T = TEXP['t_pc']; S0 = (T // C + 1) * C
        okS = any(s == S0 for s in r['S']) and all(s == S0 or s < T for s in r['S'])
        ok = r['fin'] >= 2 and r['mss'] is not None and r['mss'] < 16777216 + 2097216 and okS
        band('C6-t_pc', ok, 'finished flushes=%d (>= 2), memStoreSize=%s (< %d), flattened %s (>= 1 = %d, others < %d)' % (
            r['fin'], r['mss'], 16777216 + 2097216, sorted(set(r['S'])), S0, T))
        if r['fin'] == 0:
            notconf.append('t_pc shows no disk flush (positive control did not move)')
        over = [s for s in r['S'] if s > T + C]
        if over:
            refuted.append('t_pc flattened cellSize > T + c: %s' % over)
    # optional replay (B3e.4): does not change the verdict if not tested
    rw = window(log, marks, 'prekill-replay', 'reopened-replay')
    renc = enc_of(d, 'replay')
    replay_note = 'not run'
    if rw is not None and renc:
        idx = [i for i, x in enumerate(rw) if 'Replaying edits from' in x and renc in x]
        if not idx:
            replay_note = 'not tested (no Replaying edits line for %s)' % renc
        else:
            j = [i for i, x in enumerate(rw) if i > idx[0] and RE_FIN.search(x) and renc in x]
            end = j[0] if j else len(rw)
            f = sum(1 for x in rw[idx[0]:end] if RE_IMF.search(x))
            replay_note = '%d IN-MEMORY FLUSH lines between Replaying edits and the next Finished flush of %s (%s)' % (f, renc, 'flush found' if j else 'no flush line')
            band('R-replay', f == 0 and bool(j), replay_note)
        pw = window(log, marks, 'reopened-replay', 'plus100-replay')
        if pw is not None:
            print('RECORDED replay +100 cells: %d IN-MEMORY FLUSH lines' % sum(1 for x in pw if RE_IMF.search(x)))
    print('REPLAY ' + replay_note)
    failed = [n for n, ok, _ in bands if not ok]
    if notconf:
        v = 'Not confirmed (%s)' % '; '.join(notconf)
    elif refuted:
        v = 'Refuted (%s)' % '; '.join(refuted)
    elif not failed:
        v = 'Confirmed - caps'
    else:
        v = 'Partial (failed: %s)' % ', '.join(failed)
    print('VERDICT ' + v)


if __name__ == '__main__':
    main()
