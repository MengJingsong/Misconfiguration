#!/usr/bin/env python3
"""Order 57 cluster-tier analysis (B3 as amended A7-A9, frozen). Usage: analyze_cluster.py ARMDIR [ARMDIR ...] [--main]

Each ARMDIR holds cluster-run.log, flush-lines.txt (grep -n of the master log), heap-B.json, heap-E1.json,
heap-E2.json, samples.jsonl. The arm's F is read from cluster-run.log ("F=<bytes>").

Per arm:
  workload flushes = 'Finished flush of ... heapSize ~x/<bytes>' lines of the master region BEFORE the line
  'Force flush master local region.'; h_forced = the first Finished flush after it; later ones (close) recorded only.
  W = sum(workload flush heaps) + h_forced.  m = max(workload flush heaps + [h_forced]) (operand peak at flush start).
  P = max(sample live_bytes) - B.live_bytes (sampled real-heap peak, 2 s);  R = E2.live_bytes - B.live_bytes.
  validity: KNOB-OK line; no abort; >= 80 % of samples readable; W >= 64 MiB (else Not confirmed, B3g row 7)
  cap arm (W > F):
    C2  every workload flush heap <= 4F + 1 MiB and h_forced <= 4F + 1 MiB; at most one workload flush heap < F
    C3  n_w >= 1 and floor((W - h_forced)/(4F + 1 MiB)) <= n_w <= floor((W - h_forced)/F) + 1
    C5  P <= 4F + 1 MiB + R + 16 MiB
  control arm (W <= F):  C4  n_w == 0 and h_forced == W  (memstore grew to W with no size flush)
                         C5c P >= 0.75 * W
  control arm with W > F (F = 128 MiB, W above it): C2/C3 as a cap arm, plus C4' m >= F and C5c' P >= 0.75 * F
  --main relations (means over the reps of each F):  C6 m(8) < m(32) < m(128);  C7 P(8) < P(128) and P(32) < P(128)
  recorded only: P(8) vs P(32), E1 - E2 vs h_forced, close flushes, RegionTooBusy count, WAL/HFile listings.
Verdict (B3g as amended A9): C2 upper or C5 violated -> Refuted (ceiling did not bind / real heap not capped);
n_w == 0 at a cap arm -> Refuted (check does not cause flushes); C7 or C6 fails -> Refuted (usage does not follow F);
>1 sub-F flush, C4/C5c fails, C3 count off, validity fails, missing data -> Not confirmed; all hold -> Confirmed - caps.
"""
import json, os, re, sys

MIB = 1 << 20
FIN = re.compile(r'Finished flush of dataSize ~[^/]+/(\d+), heapSize ~[^/]+/(\d+), currentSize=[^/]+/(\d+) for (\w+)')


def load_json(p):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return None


def arm(d):
    r = {'dir': d, 'problems': []}
    log = open(os.path.join(d, 'cluster-run.log'), errors='replace').read() if os.path.exists(os.path.join(d, 'cluster-run.log')) else ''
    m = re.search(r' F=(\d+) alters=(\d+)', log)
    if not m:
        r['problems'].append('no F in cluster-run.log'); return r
    r['F'], r['alters'] = int(m.group(1)), int(m.group(2))
    r['knob_ok'] = ('KNOB-OK flushSize=%d' % r['F']) in log
    wl, forced, close, marker = [], None, [], False
    toobusy = abort = 0
    fl = os.path.join(d, 'flush-lines.txt')
    for line in (open(fl, errors='replace') if os.path.exists(fl) else []):
        if 'Force flush master local region' in line:
            marker = True; continue
        if 'too busy' in line:
            toobusy += 1
        if re.search(r'ABORTING|aborting|Failed to flush master local region', line):
            abort += 1
        mm = FIN.search(line)
        if mm:
            h = int(mm.group(2))
            if not marker:
                wl.append(h)
            elif forced is None:
                forced = h
            else:
                close.append(h)
    r.update(workload=wl, forced=forced, close=close, marker=marker, toobusy=toobusy, abort=abort)
    B, E1, E2 = (load_json(os.path.join(d, 'heap-%s.json' % x)) for x in ('B', 'E1', 'E2'))
    smp, nerr = [], 0
    sp = os.path.join(d, 'samples.jsonl')
    for line in (open(sp) if os.path.exists(sp) else []):
        try:
            o = json.loads(line)
        except ValueError:
            nerr += 1; continue
        if 'live_bytes' in o:
            smp.append(o['live_bytes'])
        else:
            nerr += 1
    r.update(nsamp=len(smp), nerr=nerr)
    if not (B and E1 and E2 and 'live_bytes' in B and 'live_bytes' in E1 and 'live_bytes' in E2):
        r['problems'].append('heap reading missing (B/E1/E2)')
    if forced is None:
        r['problems'].append('no forced flush after the marker' if marker else 'no Force flush marker')
    if r['problems']:
        return r
    r['W'] = sum(wl) + forced
    r['m'] = max(wl + [forced])
    r['P'] = (max(smp) - B['live_bytes']) if smp else None
    r['R'] = E2['live_bytes'] - B['live_bytes']
    r['E1mE2'] = E1['live_bytes'] - E2['live_bytes']
    return r


def check(r):
    out = []
    if r['problems']:
        return [('data', False, 'nc', '; '.join(r['problems']))]
    F, W, wl, hf, P, R = r['F'], r['W'], r['workload'], r['forced'], r['P'], r['R']
    out.append(('valid-knob', r['knob_ok'], 'nc', 'KNOB-OK flushSize=%d' % F))
    out.append(('valid-abort', r['abort'] == 0, 'nc', 'abort lines %d == 0' % r['abort']))
    tot = r['nsamp'] + r['nerr']
    out.append(('valid-samples', tot > 0 and r['nsamp'] >= 0.8 * tot, 'nc', 'readable samples %d of %d' % (r['nsamp'], tot)))
    out.append(('valid-W', W >= 64 * MIB, 'nc', 'W=%.1f MiB >= 64 MiB' % (W / MIB)))
    hi = 4 * F + MIB
    n = len(wl)
    if W > F:
        over = [h for h in wl if h > hi] + ([hf] if hf > hi else [])
        out.append(('C2-upper', not over, 'refute', 'flush heaps and h_forced <= 4F+1MiB=%d: %d above' % (hi, len(over))))
        sub = [h for h in wl if h < F]
        out.append(('C2-subF', len(sub) <= 1, 'nc', 'workload flushes with heap < F: %d (<= 1)' % len(sub)))
        out.append(('C3-n>=1', n >= 1, 'refute', 'workload flushes n_w=%d >= 1' % n))
        lo, up = (W - hf) // hi, (W - hf) // F + 1
        out.append(('C3-count', lo <= n <= up, 'nc', '%d <= n_w=%d <= %d' % (lo, n, up)))
        if F < 128 * MIB:
            if P is None:
                out.append(('C5', False, 'nc', 'no readable sample'))
            else:
                b = 4 * F + MIB + R + 16 * MIB
                out.append(('C5', P <= b, 'refute', 'P=%.1f MiB <= 4F+1MiB+R+16MiB=%.1f MiB (R=%.1f)' % (P / MIB, b / MIB, R / MIB)))
        else:
            out.append(("C4'", r['m'] >= F, 'nc', 'control above F: m=%.1f MiB >= F' % (r['m'] / MIB)))
            out.append(("C5c'", P is not None and P >= 0.75 * F, 'nc', 'control: P=%s MiB >= 0.75F' % (None if P is None else round(P / MIB, 1))))
    else:
        out.append(('C4', n == 0 and hf == W, 'nc', 'control: n_w=%d == 0, h_forced == W' % n))
        out.append(('C5c', P is not None and P >= 0.75 * W, 'nc', 'control: P=%s MiB >= 0.75W=%.1f' % (None if P is None else round(P / MIB, 1), 0.75 * W / MIB)))
    return out


def main():
    dirs = [a for a in sys.argv[1:] if not a.startswith('--')]
    main_mode = '--main' in sys.argv
    worst, reasons = 'Confirmed', []

    def down(kind, why):
        nonlocal worst
        if kind == 'refute':
            worst = 'Refuted'
        elif kind == 'nc' and worst != 'Refuted':
            worst = 'Not confirmed'
        reasons.append(why)
    arms = [arm(d) for d in dirs]
    print('%-14s %6s %4s %9s %4s %9s %9s %8s %8s %8s %8s %s' % ('arm', 'F MiB', 'alt', 'W MiB', 'n_w', 'm MiB', 'h_fc MiB',
                                                              'P MiB', 'R MiB', 'E1-E2', 'busy', 'samples'))
    for r in arms:
        nm = os.path.basename(r['dir'].rstrip('/'))
        if r['problems']:
            print('%-14s DATA PROBLEM: %s' % (nm, r['problems']))
        else:
            print('%-14s %6.0f %4d %9.2f %4d %9.2f %9.2f %8s %8.2f %8.2f %8d %d/%d' % (
                nm, r['F'] / MIB, r['alters'], r['W'] / MIB, len(r['workload']), r['m'] / MIB, r['forced'] / MIB,
                'NA' if r['P'] is None else '%.2f' % (r['P'] / MIB), r['R'] / MIB, r['E1mE2'] / MIB, r['toobusy'],
                r['nsamp'], r['nsamp'] + r['nerr']))
            print('   workload flush heaps MiB: %s' % ', '.join('%.2f' % (h / MIB) for h in r['workload']))
            if r['close']:
                print('   close flush heaps MiB (recorded only): %s' % ', '.join('%.3f' % (h / MIB) for h in r['close']))
        for band, ok, kind, text in check(r):
            print('   %-12s %s %s' % (band, 'ok  ' if ok else 'FAIL', text))
            if not ok:
                down(kind, '%s %s: %s' % (nm, band, text))
    if main_mode:
        byF = {}
        for r in arms:
            if not r['problems']:
                byF.setdefault(r['F'], []).append(r)
        need = (8 * MIB, 32 * MIB, 128 * MIB)
        if any(f not in byF for f in need):
            down('nc', 'missing F among %s' % [f // MIB for f in need])
        else:
            mm = {f: sum(x['m'] for x in byF[f]) / len(byF[f]) for f in need}
            Ps = {f: [x['P'] for x in byF[f] if x['P'] is not None] for f in need}
            pm = {f: (sum(v) / len(v) if v else None) for f, v in Ps.items()}
            print('means: m MiB %s; P MiB %s' % ({f // MIB: round(v / MIB, 2) for f, v in mm.items()},
                                                 {f // MIB: (None if v is None else round(v / MIB, 2)) for f, v in pm.items()}))
            ok6 = mm[need[0]] < mm[need[1]] < mm[need[2]]
            print('   C6 %s m(8) < m(32) < m(128)' % ('ok  ' if ok6 else 'FAIL'))
            if not ok6:
                down('refute', 'C6 operand peak not monotonic in F')
            if None in pm.values():
                down('nc', 'C7 missing P')
            else:
                ok7 = pm[need[0]] < pm[need[2]] and pm[need[1]] < pm[need[2]]
                print('   C7 %s P(8) < P(128) and P(32) < P(128)' % ('ok  ' if ok7 else 'FAIL'))
                print('   rec  P(8) %s P(32) (recorded only)' % ('<' if pm[need[0]] < pm[need[1]] else '>='))
                if not ok7:
                    down('refute', 'C7 real-heap peak does not follow F')
    print('VERDICT cluster: %s%s' % (worst, ' - caps' if worst == 'Confirmed' else ''))
    for x in reasons:
        print('  reason: %s' % x)
    return 0


if __name__ == '__main__':
    sys.exit(main())
