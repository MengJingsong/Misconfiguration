#!/usr/bin/env python3
"""Unit-tier bands (case B2f/B2g as amended A3), order 62.
usage: analyze_unit.py <unit-lines.txt> <probe|instcheck>
Input lines (from TestNamespaceSpaceQuotaCapProbe):
  NSQ,<ns>,<limit>,<r>,<acc>,<rej>,<direct>,<snapUsage>,<sum/limit/viol or empty>,<fsLen>,<why>,synced=<b>,rsViolation=<..>,t=<ms>
  NSQEND,<ns>,<limit>,<rounds>,<direct>,<snap>,<target>,<fsLen>,t=<ms>
Prints one line per band (PASS/FAIL/NA) and a VERDICT line.
"""
import sys

MiB = 1024 * 1024
CMAX = int(1.08 * MiB)          # largest per-round HFile increment allowed by source arithmetic (A3)
PUTS = 64

def parse(path):
    rounds, ends, bad = {}, {}, []
    for ln in open(path, encoding='utf-8', errors='replace'):
        ln = ln.rstrip('\n')
        if not ln.strip() or ln.startswith('ENV') or ln.startswith('NSQSTART'):
            continue
        f = ln.split(',')
        try:
            if f[0] == 'NSQ':
                if len(f) < 14:
                    raise ValueError('short NSQ line')
                tgt = f[8]
                if tgt:
                    a, b, c = tgt.split('/')
                    tgt = (int(a), int(b), c == 'true')
                else:
                    tgt = None
                rec = dict(ns=f[1], limit=int(f[2]), r=int(f[3]), acc=int(f[4]), rej=int(f[5]),
                           direct=int(f[6]), snap=int(f[7]), target=tgt, fs=int(f[9]), why=f[10],
                           synced=(f[11] == 'synced=true'))
                rounds.setdefault(f[1], []).append(rec)
            elif f[0] == 'NSQEND':
                tgt = f[6]
                tgt = tuple(tgt.split('/')) if tgt else None
                ends[f[1]] = dict(ns=f[1], limit=int(f[2]), rounds=int(f[3]), direct=int(f[4]), snap=int(f[5]),
                                  target=(int(tgt[0]), int(tgt[1]), tgt[2] == 'true') if tgt else None, fs=int(f[7]))
            else:
                bad.append(ln)
        except (ValueError, IndexError) as e:
            bad.append(ln + '  <-- ' + str(e))
    return rounds, ends, bad

def main():
    path, mode = sys.argv[1], sys.argv[2]
    if mode == 'probe':
        quota = [('capns4', 4 * MiB), ('capns8', 8 * MiB), ('capns16', 16 * MiB)]
        ctl, ctl_rounds = 'freens', 40
    else:
        quota = [('icns2', 2 * MiB)]
        ctl, ctl_rounds = 'icfree', 5
    rounds, ends, bad = parse(path)
    res = []   # (band, status, text, kind) kind: core|refute|valid

    def band(name, ok, text, kind='core'):
        st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
        res.append((name, st, text, kind))

    band('P0 parse', not bad, '%d malformed line(s)%s' % (len(bad), (': ' + bad[0][:160]) if bad else ''), 'valid')
    finals = {}
    for ns, L in quota:
        rs = rounds.get(ns, [])
        e = ends.get(ns)
        if not rs or e is None:
            band('U0 %s present' % ns, None, 'no rounds or no NSQEND line', 'valid')
            continue
        rs.sort(key=lambda x: x['r'])
        band('U0 %s synced' % ns, all(x['synced'] for x in rs),
             'Master snapshot == direct within 30 s in %d/%d rounds' % (sum(x['synced'] for x in rs), len(rs)), 'valid')
        kstar = next((x['r'] for x in rs if x['direct'] > L), None)
        if kstar is None:
            band('U1 %s crossing' % ns, None, 'direct never exceeded L=%d (max %d)' % (L, max(x['direct'] for x in rs)), 'valid')
            continue
        pre = [x for x in rs if x['r'] <= kstar]
        post = [x for x in rs if x['r'] > kstar]
        ok_pre = all(x['acc'] == PUTS and x['rej'] == 0 for x in pre)
        ok_post = len(post) >= 1 and all(x['acc'] == 0 and x['rej'] == PUTS and 'NO_INSERTS' in x['why'] for x in post)
        incs = [b['direct'] - a['direct'] for a, b in zip([dict(direct=0)] + pre[:-1], pre)]
        band('U1 %s rejection starts at k*+1' % ns, ok_pre and ok_post,
             'k*=%d (first round with direct>L); rounds 1..k* accepted 64/64: %s; %d later rounds rejected 64/64 with NO_INSERTS: %s; '
             'per-round increments %d..%d B' % (kstar, ok_pre, len(post), ok_post, min(incs), max(incs)))
        # refute: in violation (Master target) but puts accepted for more than 2 later rounds
        first_v = next((x['r'] for x in rs if x['target'] and x['target'][2]), None)
        acc_after = sum(1 for x in rs if first_v is not None and x['r'] > first_v and x['acc'] > 0)
        band('R2 %s accepted rounds after violation <= 2' % ns, acc_after <= 2,
             'first round with target inViolation=true: %s; rounds with accepted puts after it: %d' % (first_v, acc_after), 'refute')
        fin = e['direct']; finals[ns] = fin
        band('U2 %s final in (L, L+1.08 MiB]' % ns, L < fin <= L + CMAX and e['snap'] == fin and e['target'] and e['target'][0] == fin,
             'final direct=%d snap=%d target.sum=%s; overshoot=%d B (%.3f MiB)' % (fin, e['snap'], e['target'][0] if e['target'] else None,
                                                                                fin - L, (fin - L) / MiB))
        band('R4 %s final <= L+2c\'' % ns, fin <= L + 2 * CMAX, 'final-L = %.3f MiB (refuted above %.3f MiB)' % ((fin - L) / MiB, 2 * CMAX / MiB), 'refute')
        cons = [x for x in rs if x['target'] and (x['target'][2] != (x['target'][0] > x['target'][1]) or x['target'][1] != L)]
        band('U3 %s target consistent (viol == sum>L, limit==L)' % ns, not cons and all(x['target'] for x in rs),
             '%d rounds; inconsistent: %s' % (len(rs), [(x['r'], x['target']) for x in cons][:5]), 'refute')
        fsbad = [x for x in rs if not (0 <= x['fs'] - x['direct'] <= 0.01 * x['direct'])]
        band('U4 %s fsLen - direct in [0, 1%%]' % ns, not fsbad,
             'max fsLen-direct = %d B; failing rounds %s' % (max(x['fs'] - x['direct'] for x in rs), [x['r'] for x in fsbad][:5]))
    # control
    rs = sorted(rounds.get(ctl, []), key=lambda x: x['r'])
    e = ends.get(ctl)
    if not rs or e is None:
        band('C1 %s present' % ctl, None, 'no control rounds', 'valid')
    else:
        allacc = len(rs) == ctl_rounds and all(x['acc'] == PUTS and x['rej'] == 0 for x in rs)
        band('C1 %s all %d rounds accepted, final >= %d MiB' % (ctl, ctl_rounds, ctl_rounds), allacc and e['direct'] >= ctl_rounds * MiB,
             'rounds=%d accepted-all=%s final direct=%d (%.3f MiB)' % (len(rs), allacc, e['direct'], e['direct'] / MiB), 'valid')
        fsbad = [x for x in rs if not (0 <= x['fs'] - x['direct'] <= 0.01 * x['direct'])]
        band('U4 %s fsLen - direct in [0, 1%%]' % ctl, not fsbad, 'failing rounds %s' % [x['r'] for x in fsbad][:5])
        if finals:
            band('R3 final usage below control', all(v < e['direct'] - MiB for v in finals.values()),
                 'finals %s vs control %d' % (finals, e['direct']), 'refute')
    if len(finals) >= 2:
        vals = sorted(finals.values())
        band('R3 final follows L (not flat)', vals[-1] - vals[0] > MiB, 'finals %s' % finals, 'refute')
    if mode == 'probe':   # B2e step 2: TestNamespaceQuotaViolationStore (boundary sum == L is observance)
        import os, re
        bp = os.path.join(os.path.dirname(os.path.abspath(path)), 'mvn-test-boundary-summary.txt')
        m = None
        if os.path.exists(bp):
            for ln in open(bp):
                mm = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+).*TestNamespaceQuotaViolationStore', ln)
                if mm:
                    m = mm
        if m is None:
            band('U5 boundary test ran', None, 'no TestNamespaceQuotaViolationStore summary line in %s' % bp, 'valid')
        else:
            n, fl, er = int(m.group(1)), int(m.group(2)), int(m.group(3))
            band('U5 boundary test TestNamespaceQuotaViolationStore passes', n >= 1 and fl == 0 and er == 0,
                 'Tests run %d, Failures %d, Errors %d' % (n, fl, er), 'refute')
    for b in res:
        print('%-4s %s: %s' % (b[1], b[0], b[2]))
    refuted = any(b[1] == 'FAIL' and b[3] == 'refute' for b in res)
    invalid = any(b[1] in ('FAIL', 'NA') and b[3] == 'valid' for b in res)
    core_ok = all(b[1] == 'PASS' for b in res)
    if refuted:
        v = 'Refuted'
    elif invalid:
        v = 'Not confirmed'
    elif core_ok:
        v = 'Confirmed - caps'
    else:
        v = 'Partial - caps'
    print('VERDICT (%s): %s' % (mode, v))

if __name__ == '__main__':
    main()
