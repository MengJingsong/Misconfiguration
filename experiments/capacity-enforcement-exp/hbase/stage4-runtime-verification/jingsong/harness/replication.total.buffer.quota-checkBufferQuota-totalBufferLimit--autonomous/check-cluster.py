#!/usr/bin/env python3
"""Cluster-tier band check (B3f/B3g as amended A6-A7, order 103).
Usage: check-cluster.py ARMDIR ARM L          (one arm)
       check-cluster.py --summary DIR ARM...  (relations across arms; reads DIR/<ARM>/check-cluster.json)
ARMDIR holds used.csv ("<epoch> <value|NA>" every 5 s), enable.epoch, hist-b0-a.json, hist-a.json (measure-lib live-heap),
warn-lines.txt ("peer=N, can't read more edits from WAL as buffer usage XB exceeds limit LB").
Prints PASS/FAIL per frozen band, INFO for recorded-only values, then "ROW <row>".
"""
import json
import os
import statistics
import sys

S_MIN, S_MAX = 8200, 8700          # bytes per PE WAL entry, accounting estimate (A7, from source)
ENTRY = 'org.apache.hadoop.hbase.wal.WAL$Entry'
OBS = {'IC': 60}                   # observation seconds after enable (default 120)


def summary(d, arms):
    fails = 0
    vals = {}
    for a in arms:
        try:
            vals[a] = json.load(open(os.path.join(d, a, 'check-cluster.json')))
        except Exception as e:
            print('FAIL ALL %s present: %s' % (a, e))
            fails += 1
    for key in ('plateau', 'd_entries'):
        seq = [vals[a].get(key) for a in arms if a in vals]
        ok = len(seq) == len(arms) and all(x is not None for x in seq) and all(seq[i] < seq[i + 1] for i in range(len(seq) - 1))
        print('%s ALL %s monotone %s: %s' % ('PASS' if ok else 'FAIL', key, '<'.join(arms), seq))
        fails += 0 if ok else 1
    print('BANDS failed=%d' % fails)
    print('ROW %s' % ('confirmed' if fails == 0 else 'relations-failed'))


def main():
    if sys.argv[1] == '--summary':
        return summary(sys.argv[2], sys.argv[3:])
    d, arm, L = sys.argv[1], sys.argv[2], int(sys.argv[3])
    quota = arm != 'CTRL'
    fails, rows, out = [], set(), {'arm': arm, 'L': L}

    def band(name, ok, detail, row=None):
        print('%s %s %s: %s' % ('PASS' if ok else 'FAIL', arm, name, detail))
        if not ok:
            fails.append(name)
            if row:
                rows.add(row)
        return ok

    enable = int(open(os.path.join(d, 'enable.epoch')).read().split()[0])
    obs = OBS.get(arm, 120)
    samples = []
    for line in open(os.path.join(d, 'used.csv')):
        p = line.split()
        if len(p) != 2 or not p[0].isdigit():
            continue
        samples.append((int(p[0]), None if not p[1].isdigit() else int(p[1])))
    pre = [v for t, v in samples if t < enable and v is not None]
    post = [(t, v) for t, v in samples if enable <= t <= enable + obs + 2]
    post_num = [v for t, v in post if v is not None]
    print('INFO %s samples total=%d pre-enable numeric=%d post-enable window=%d (NA %d)' % (
        arm, len(samples), len(pre), len(post), len(post) - len(post_num)))
    band('B0 counter == 0 before enable', len(pre) > 0 and max(pre) == 0,
         'max %s over %d samples' % (max(pre) if pre else 'NA', len(pre)), 'not-reached')
    last = post_num[-12:]
    if len(last) < 12:
        band('>= 12 numeric samples in the observation', False, str(len(last)), 'incomplete')
        plateau = None
    else:
        plateau = statistics.median(last)
        out['plateau'] = plateau
        print('INFO %s plateau(median last 12)=%d last12=%s max_after_enable=%d' % (arm, plateau, last, max(post_num)))
        band('flat: max-min of last 12 <= 3*S_MAX', max(last) - min(last) <= 3 * S_MAX,
             '%d' % (max(last) - min(last)), 'incomplete')
        if quota:
            lo, hi = L, L + 3 * S_MAX
            ok = band('plateau in [L, L+3s]', lo <= plateau <= hi, '%d in [%d, %d]' % (plateau, lo, hi))
            if not ok:
                rows.add('refuted' if plateau > hi else 'not-reached')
        else:
            lo, hi = 9 * 16777216, 9 * 16777216 + 9 * S_MAX
            band('CTRL plateau in [144 MiB, 144 MiB + 9s]', lo <= plateau <= hi,
                 '%d in [%d, %d]' % (plateau, lo, hi), 'control-failed')
    # histograms
    try:
        b0 = json.load(open(os.path.join(d, 'hist-b0-a.json')))
        b0b = json.load(open(os.path.join(d, 'hist-b0-b.json')))
        ha = json.load(open(os.path.join(d, 'hist-a.json')))
        hb = json.load(open(os.path.join(d, 'hist-b.json')))
    except Exception as e:
        band('histograms readable', False, str(e), 'incomplete')
        b0 = None
    if b0:
        e0, ea, eb = (h['classes'][ENTRY]['instances'] for h in (b0, ha, hb))
        de = ea - e0
        dh = ha['live_bytes'] - b0['live_bytes']
        out['d_entries'] = de
        out['d_heap'] = dh
        print('INFO %s Total b0-a=%d b0-b=%d a=%d b=%d (noise b0: %d, after: %d); WAL$Entry b0=%d a=%d b=%d' % (
            arm, b0['live_bytes'], b0b['live_bytes'], ha['live_bytes'], hb['live_bytes'],
            b0b['live_bytes'] - b0['live_bytes'], hb['live_bytes'] - ha['live_bytes'], e0, ea, eb))
        for c in sorted(ha['classes']):
            print('INFO %s class %s b0-a=%s a=%s' % (arm, c, b0['classes'][c], ha['classes'][c]))
        band('baseline WAL$Entry <= 10', e0 <= 10, str(e0), 'incomplete')
        if plateau is not None:
            if de > 0:
                bpe = plateau / float(de)
                band('counter/dEntries in [8200, 8700] B', S_MIN <= bpe <= S_MAX, '%.1f (dEntries %d)' % (bpe, de),
                     'refuted-heap' if bpe < S_MIN / 2.0 else 'incomplete')
            else:
                band('counter/dEntries in [8200, 8700] B', False, 'dEntries %d' % de, 'refuted-heap' if plateau > 0 else 'not-reached')
            ratio = dh / float(plateau) if plateau else float('nan')
            out['heap_ratio'] = ratio
            if arm in ('L32', 'L64', 'CTRL'):
                band('heap delta / counter in [0.75, 1.25]', 0.75 <= ratio <= 1.25, '%.3f (delta %d)' % (ratio, dh),
                     'refuted-heap' if ratio >= 2 else 'incomplete')
            else:
                print('INFO %s heap delta / counter = %.3f (delta %d) [recorded only]' % (arm, ratio, dh))
    # WARN lines
    n, used = 0, []
    for line in open(os.path.join(d, 'warn-lines.txt')):
        line = line.strip()
        if line.startswith('peer=') and "can't read more edits from WAL as buffer usage" in line:
            try:
                used.append(int(line.split('buffer usage ')[1].split('B')[0]))
                n += 1
            except (IndexError, ValueError):
                pass
    out['warn'] = n
    print('INFO %s WARN lines=%d used in WARN [min %s, max %s]' % (arm, n, min(used) if used else 'NA', max(used) if used else 'NA'))
    if quota:
        band('WARN lines > 0', n > 0, str(n), 'not-reached')
    else:
        band('WARN lines == 0', n == 0, str(n), 'control-failed')
    for r in ('refuted', 'refuted-heap', 'control-failed', 'not-reached', 'incomplete'):
        if r in rows:
            row = r
            break
    else:
        row = 'confirmed' if not fails else 'incomplete'
    out['row'] = row
    out['failed'] = fails
    json.dump(out, open(os.path.join(d, 'check-cluster.json'), 'w'), indent=1)
    print('BANDS failed=%d' % len(fails))
    print('ROW %s' % row)


main()
