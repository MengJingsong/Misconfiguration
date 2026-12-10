#!/usr/bin/env python3
"""Order 77 unit-tier analysis (frozen with case-amended.md, A3/A4 of 2026-12-10).

Usage: analyze_unit.py <readings.txt> [--arms a,b,...]
Reads FSC-* lines written by TestFlushSizeCap and checks every frozen band of B2f (as amended A3) per arm, then maps the
tier to a B2g row (A4). Prints one 'BAND <arm> <name> PASS|FAIL|NA <detail>' line per band, 'VALID <arm> ...' lines and
a final 'UNIT-VERDICT <verdict> | <reasons>'.
Constants (A3, source-derived, set before any reading): heap per 1,056-B cell h in [1080, 1200] B; one U1 batch
B_u = 1000 * 1200 B; U2 entry e = 100 * h in [108000, 120000] B; MIB = 1048576.
"""
import re
import sys

MIB = 1048576
H_MIN, H_MAX = 1080, 1200
B_U = 1000 * H_MAX
E_MIN, E_MAX = 100 * H_MIN, 100 * H_MAX
BASE = 1024  # allowance: an empty region already accounts the segment overhead (256 B in the pre-freeze instcheck)
MAIN_ARMS = ['u1_2m', 'u1_8m', 'u1_32m', 'u1_control_1g', 'u1_tableAttr_8m_over_32m',
             'u2_2m', 'u2_8m', 'u2_32m', 'u2_control_1g']


def kv(s):
    return {k: v for k, v in re.findall(r'(\w+)=(\S+)', s)}


def to_int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def parse(path):
    arms = {}
    for line in open(path, errors='replace'):
        line = line.rstrip('\n')
        m = re.match(r'^(FSC-[A-Z]+) (\S+) ?(.*)$', line)
        if not m:
            continue
        tag, arm, rest = m.groups()
        a = arms.setdefault(arm, {'result': None, 'flush': [], 'after': None, 'errors': [], 'info': [],
                                  'files': None, 'end': False, 'malformed': 0})
        if tag == 'FSC-RESULT':
            a['result'] = kv(rest)
        elif tag == 'FSC-FLUSH':
            d = kv(rest)
            heap, off = to_int(d.get('heap')), to_int(d.get('off'))
            if heap is None or off is None:
                a['malformed'] += 1
            else:
                a['flush'].append({'op': heap + off, 'data': to_int(d.get('data')), 'thread': d.get('thread', '?'),
                                   'i': to_int(d.get('i'))})
        elif tag == 'FSC-AFTER':
            vals = [to_int(x) for x in rest.split(',') if x.strip()]
            a['after'] = vals
        elif tag == 'FSC-ERROR':
            a['errors'].append(rest)
        elif tag == 'FSC-INFO':
            a['info'].append(kv(rest))
        elif tag == 'FSC-FILES':
            a['files'] = [to_int(x) for x in rest.split(',') if x.strip()]
        elif tag == 'FSC-END':
            a['end'] = True
    return arms


def band(out, arm, name, ok, detail):
    st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
    out.append((arm, name, st, detail))
    print('BAND %s %s %s %s' % (arm, name, st, detail))
    return st


def check_u1(arm, a, out, flags):
    r = a['result']
    F = to_int(r.get('F'))
    eff = to_int(r.get('eff'))
    nb = to_int(r.get('batches'))
    control = 'control' in arm
    expectF = 8 * MIB if 'tableAttr' in arm else F
    valid = (eff == expectF and not a['errors'] and a['end'] and r.get('quiesceTimedOut') == 'false'
             and a['malformed'] == 0 and a['after'] is not None and None not in a['after'] and len(a['after']) == nb)
    print('VALID %s %s eff=%s expectF=%s errors=%d end=%s quiesceTimedOut=%s malformed=%d afterLen=%s'
          % (arm, 'yes' if valid else 'no', eff, expectF, len(a['errors']), a['end'], r.get('quiesceTimedOut'),
             a['malformed'], None if a['after'] is None else len(a['after'])))
    if 'tableAttr' in arm and eff == 32 * MIB:
        flags.append('REFUTED-precedence: %s effective flush size = 32 MiB (table attribute did not win)' % arm)
    if not valid:
        flags.append('INVALID: %s' % arm)
        return
    Hmin, Hmax = nb * 1000 * H_MIN, nb * 1000 * H_MAX
    sf = to_int(r.get('storefiles'))
    peaks = [to_int(r.get('peakSampler')), to_int(r.get('peakAfterPut'))]
    if control:
        band(out, arm, 'storefiles==0', sf == 0, 'storefiles=%s' % sf)
        band(out, arm, 'flushCalls==0', len(a['flush']) == 0, 'flushCalls=%d' % len(a['flush']))
        band(out, arm, 'peak_in_[Hmin,Hmax]', all(p is not None and Hmin <= p <= Hmax for p in peaks),
             'peakSampler=%s peakAfterPut=%s band=[%d,%d]' % (peaks[0], peaks[1], Hmin, Hmax))
        if sf != 0 or a['flush']:
            flags.append('INVALID-control: %s shows flushes' % arm)
        return
    U = 4 * eff + B_U + BASE
    lo = max(1, (Hmin - U) // U)
    hi = Hmax // eff
    band(out, arm, 'storefiles_in_band', sf is not None and lo <= sf <= hi, 'storefiles=%s band=[%d,%d]' % (sf, lo, hi))
    ops = [f['op'] for f in a['flush']]
    bad_lo = [f for f in a['flush'] if f['op'] <= eff]
    bad_hi = [o for o in ops if o > U]
    band(out, arm, 'every_flush_operand_in_(F,4F+B]', len(ops) > 0 and not bad_lo and not bad_hi,
         'n=%d min=%s max=%s band=(%d,%d] below=%d above=%d' % (len(ops), min(ops) if ops else None,
                                                                max(ops) if ops else None, eff, U, len(bad_lo), len(bad_hi)))
    band(out, arm, 'peak_<=_4F+B', all(p is not None and p <= U for p in peaks),
         'peakSampler=%s peakAfterPut=%s bound=%d' % (peaks[0], peaks[1], U))
    if any(p is not None and p > U for p in peaks) or bad_hi:
        flags.append('REFUTED-peak: %s memstore above 4F+B' % arm)
    if [f for f in bad_lo if f['thread'].startswith('MemStoreFlusher')]:
        flags.append('REFUTED-flush-below-F: %s size-triggered flush started at operand <= F' % arm)


def check_u2(arm, a, out, flags):
    r = a['result']
    F = to_int(r.get('F'))
    eff = to_int(r.get('eff'))
    ne = to_int(r.get('entries'))
    seq = to_int(r.get('seq'))
    control = 'control' in arm
    valid = (eff == F and not a['errors'] and a['end'] and a['malformed'] == 0 and seq == 1000 + ne - 1
             and len(a['flush']) >= 1)
    print('VALID %s %s eff=%s F=%s errors=%d end=%s seq=%s expectSeq=%s flushCalls=%d'
          % (arm, 'yes' if valid else 'no', eff, F, len(a['errors']), a['end'], seq, 1000 + ne - 1, len(a['flush'])))
    if not valid:
        flags.append('INVALID: %s' % arm)
        return
    inrep = [f['op'] for f in a['flush'][:-1]]
    final = a['flush'][-1]['op']
    fdata = a['flush'][-1]['data'] or 0
    sf = to_int(r.get('storefiles'))
    band(out, arm, 'storefiles==inreplay+final', sf == len(inrep) + (1 if fdata > 0 else 0),
         'storefiles=%s inreplay=%d final=%d' % (sf, len(inrep), final))
    if control:
        band(out, arm, 'inreplay==0', len(inrep) == 0, 'inreplay=%d' % len(inrep))
        band(out, arm, 'final_in_[ne*Emin,ne*Emax]', ne * E_MIN <= final <= ne * E_MAX,
             'final=%d band=[%d,%d]' % (final, ne * E_MIN, ne * E_MAX))
        if inrep:
            flags.append('INVALID-control: %s shows in-replay flushes' % arm)
        return
    lo = (ne * E_MIN) // (F + E_MAX)
    hi = (ne * E_MAX) // F
    band(out, arm, 'inreplay_count_in_band', lo <= len(inrep) <= hi, 'inreplay=%d band=[%d,%d]' % (len(inrep), lo, hi))
    bad = [o for o in inrep if not (F < o <= F + E_MAX + BASE)]
    band(out, arm, 'every_inreplay_operand_in_(F,F+e]', len(inrep) > 0 and not bad,
         'n=%d min=%s max=%s band=(%d,%d] outside=%d' % (len(inrep), min(inrep) if inrep else None,
                                                         max(inrep) if inrep else None, F, F + E_MAX + BASE, len(bad)))
    if [o for o in inrep if o <= F]:
        flags.append('REFUTED-replay-flush-below-F: %s' % arm)
    if [o for o in inrep if o > F + E_MAX + BASE]:
        flags.append('REFUTED-replay-overshoot: %s' % arm)


def main():
    path = sys.argv[1]
    want = MAIN_ARMS
    if len(sys.argv) > 3 and sys.argv[2] == '--arms':
        want = sys.argv[3].split(',')
    arms = parse(path)
    out, flags = [], []
    missing = []
    for arm in want:
        a = arms.get(arm)
        if a is None or a['result'] is None:
            missing.append(arm)
            print('VALID %s no missing-result errors=%s' % (arm, a['errors'] if a else 'no lines'))
            continue
        if arm.startswith('u1'):
            check_u1(arm, a, out, flags)
        elif arm.startswith('u2'):
            check_u2(arm, a, out, flags)
    fails = [b for b in out if b[2] != 'PASS']
    ref = [f for f in flags if f.startswith('REFUTED')]
    inv = [f for f in flags if f.startswith('INVALID')]
    if ref:
        v = 'Refuted'
        why = ref
    elif missing or inv:
        v = 'Not confirmed'
        why = ['missing: %s' % ','.join(missing)] * bool(missing) + inv
    elif fails:
        v = 'Partial'
        why = ['%s %s %s' % (b[0], b[1], b[2]) for b in fails]
    else:
        v = 'Confirmed — caps'
        why = ['all %d bands pass in %d arms' % (len(out), len(want))]
    print('UNIT-VERDICT %s | %s' % (v, '; '.join(why)))


if __name__ == '__main__':
    main()
