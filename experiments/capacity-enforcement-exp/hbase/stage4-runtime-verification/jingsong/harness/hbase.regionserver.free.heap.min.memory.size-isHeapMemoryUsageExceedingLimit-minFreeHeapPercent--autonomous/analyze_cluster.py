#!/usr/bin/env python3
"""Order 79 cluster tier analyzer (frozen bands C0, CS1, CS2, CR0-CR6 and the verdict mapping of A8/A9).
Usage: analyze_cluster.py <phase dir>   (holds S-F<F>-X<X>/ and R-<case>/ from cluster-run.sh)
Reads per S boot: state.txt, key-lines.txt, heap-mxbean.json (live boots);
per R case: marks.txt, cap.json, heap-mxbean.json, rs-window.log, poll.tsv, heap-pre.json, heap-post.json, pe-read.out.
Prints one line per band and a final 'VERDICT: ...' line."""
import json, os, re, sys

D = sys.argv[1]
MiB = 1024 * 1024
H = 2147483648
S_BOOTS = [(0, '0.70', 'b'), (0, '0.72', 'o'), (10, '0.60', 'b'), (10, '0.62', 'o'),
           (20, '0.50', 'b'), (20, '0.52', 'o'), (30, '0.40', 'b'), (30, '0.42', 'o')]
CAP = {'F0': 1073741824, 'F10': 1073741824, 'F20': 1073741824, 'F30': 644245120, 'ctl1': 858993472,
       'base': 644245120}
KIND = {'F0': 'acc', 'F10': 'acc', 'F20': 'acc', 'F30': 'ref', 'ctl1': 'acc', 'base': 'off'}
checks, refuted, notconf = [], [], []


def chk(name, ok, note=''):
    checks.append((name, bool(ok), note))
    return bool(ok)


def rd(path):
    try:
        return open(path, errors='replace').read()
    except OSError:
        return None


def jload(path):
    t = rd(path)
    if t is None:
        return None
    try:
        return json.loads(t)
    except ValueError:
        return None


def heap_max(path):
    t = rd(path)
    if not t:
        return None
    m = re.search(r'"HeapMemoryUsage\.max":\s*(\d+)', t)
    return int(m.group(1)) if m else None


# ---------------- Phase S
for f, x, kind in S_BOOTS:
    A = os.path.join(D, 'S-F%d-X%s' % (f, x))
    st, kl = rd(os.path.join(A, 'state.txt')), rd(os.path.join(A, 'key-lines.txt'))
    tag = 'S F=%d X=%s (%s)' % (f, x, 'boundary' if kind == 'b' else 'over')
    if st is None or kl is None:
        chk(tag, False, 'missing'); notconf.append(tag + ' missing'); continue
    m = re.search(r'alive90=(yes|no)', st)
    if not m:
        chk(tag, False, 'malformed state'); notconf.append(tag + ' malformed'); continue
    alive = m.group(1) == 'yes'
    started = 'HeapMemoryManager: Starting, tuneOn=' in kl
    exc = re.findall(r'Current heap configuration for MemStore and BlockCache exceeds the allowed heap usage\. '
                     r'At least ([0-9.]+) of the heap', kl)
    failed = 'Region server startup failed' in kl
    if kind == 'b':
        hm = heap_max(os.path.join(A, 'heap-mxbean.json')) if alive else None
        ok = alive and started and not exc and not failed
        chk('CS1 ' + tag + ' starts (alive 90 s, Starting line, no refusal)', ok,
            'alive=%s starting=%s exceeds=%d failed=%s' % (alive, started, len(exc), failed))
        chk('C0 ' + tag + ' H = %d' % H, hm == H, str(hm))
        if hm != H:
            notconf.append(tag + ' H')
        if not ok:
            if exc or (not alive and failed):
                refuted.append(tag + ' refused at the boundary')
            else:
                notconf.append(tag + ' not started')
    else:
        fok = bool(exc) and all(f <= round(float(v) * 100) <= f + 1 for v in exc)
        ok = (not alive) and fok and failed and not started
        chk('CS2 ' + tag + ' refused (exceeds line, startup failed, gone within 90 s)', ok,
            'alive=%s exceeds=%s failed=%s starting=%s' % (alive, exc, failed, started))
        if not ok:
            if alive and started and not exc:
                refuted.append(tag + ' over-limit RS started')
            else:
                notconf.append(tag + ' refusal evidence incomplete')

# ---------------- Phase R
peak = {}
for c in ['F0', 'F10', 'F20', 'F30', 'ctl1', 'base']:
    A = os.path.join(D, 'R-' + c)
    cap_pred, kind = CAP[c], KIND[c]
    tag = 'R-' + c
    cap = jload(os.path.join(A, 'cap.json'))
    win = rd(os.path.join(A, 'rs-window.log'))
    poll = rd(os.path.join(A, 'poll.tsv'))
    hpre, hpost = jload(os.path.join(A, 'heap-pre.json')), jload(os.path.join(A, 'heap-post.json'))
    pe = rd(os.path.join(A, 'pe-read.out'))
    if cap is None or win is None or poll is None or hpre is None or hpost is None or pe is None:
        chk(tag + ' inputs', False, 'missing/unreadable'); notconf.append(tag + ' missing'); continue
    hm = heap_max(os.path.join(A, 'heap-mxbean.json'))
    chk('CR0 %s H = %d' % (tag, H), hm == H, str(hm))
    if hm != H:
        notconf.append(tag + ' H')
    # CR1 capacity
    try:
        capv = int(cap['blockCacheSize']) + int(cap['blockCacheFreeSize'])
    except (KeyError, ValueError, TypeError):
        capv = None
    ok1 = capv is not None and abs(capv - cap_pred) <= MiB
    chk('CR1 %s capacity %s MiB (pred %.1f +-1)' % (tag, None if capv is None else round(capv / MiB, 2),
                                                    cap_pred / MiB), ok1)
    # CR2 window log
    ton = re.findall(r'HeapMemoryManager: Starting, tuneOn=(true|false)', win)
    exf = [int(float(v) * 100) for v in
           re.findall(r'from HeapMemoryTuner exceeds the allowed heap usage\. At least ([0-9.Ee-]+) of the heap', win)]
    sets = [int(v) for v in re.findall(r'Setting block cache heap size to (\d+) and memstore heap size', win)]
    alarm = len(re.findall(r'above heap occupancy alarm watermark', win))
    if kind == 'acc':
        ok2 = ton == ['true'] and len(sets) >= 1 and all(abs(s - cap_pred) <= MiB for s in sets) and not exf
    elif kind == 'ref':
        ok2 = ton == ['true'] and len(sets) == 0 and len(exf) >= 5 and all(v == 30 for v in exf)
    else:
        ok2 = ton == ['false'] and not sets and not exf
    chk('CR2 %s window log: tuneOn=%s Setting=%d %s exceeds=%d %s' % (tag, ton, len(sets),
        sorted(set(sets))[:3], len(exf), sorted(set(exf))), ok2)
    chk('CR3 %s no heap-occupancy alarm in window' % tag, alarm == 0, str(alarm))
    if alarm:
        notconf.append(tag + ' alarm')
    # poll
    lines = poll.strip().split('\n')
    hdr = lines[0].split('\t') if lines else []
    try:
        ib = [i for i, h in enumerate(hdr) if h.endswith('#blockCacheSize')][0]
        ie = [i for i, h in enumerate(hdr) if h.endswith('#blockCacheEvictionCount')][0]
    except IndexError:
        ib = ie = None
    bsz, evc = [], []
    for l in lines[1:]:
        p = l.split('\t')
        if ib is None or len(p) != len(hdr):
            continue
        if p[ib] != 'NA':
            try:
                bsz.append(int(p[ib]))
            except ValueError:
                pass
        if p[ie] != 'NA':
            try:
                evc.append(int(p[ie]))
            except ValueError:
                pass
    finished = len(re.findall(r'Finished TestClient-\d+ in \d+ms over 200000 rows', pe))
    ok4 = bool(evc) and max(evc) > 0 and finished == 4
    chk('CR4 %s limit reached: evictions max %s, PE clients finished %d/4 (samples %d)'
        % (tag, max(evc) if evc else None, finished, len(bsz)), ok4)
    pk = max(bsz) if bsz else None
    peak[c] = pk
    ok5 = pk is not None and 0.90 * cap_pred <= pk <= 1.2 * 0.99 * cap_pred
    chk('CR5 %s peak blockCacheSize %s MiB in [%.1f, %.1f]' % (tag, None if pk is None else round(pk / MiB, 1),
        0.90 * cap_pred / MiB, 1.188 * cap_pred / MiB), ok5)
    try:
        dT = int(hpost['live_bytes']) - int(hpre['live_bytes'])
    except (KeyError, ValueError, TypeError):
        dT = None
    ok6 = dT is not None and 0.85 * cap_pred <= dT <= cap_pred + 64 * MiB
    chk('CR6 %s live-heap delta %s MiB in [%.1f, %.1f]' % (tag, None if dT is None else round(dT / MiB, 1),
        0.85 * cap_pred / MiB, (cap_pred + 64 * MiB) / MiB), ok6)
    # refutation logic
    if c == 'F30':
        if (capv is not None and capv > cap_pred + MiB) or sets:
            refuted.append('R-F30 runtime check did not bind (capacity %s, Setting lines %d)' % (capv, len(sets)))
    if kind == 'acc' and c != 'ctl1' and exf and capv is not None and abs(capv - CAP['F30']) <= MiB:
        refuted.append('%s in-limit proposal refused' % tag)
    for n, ok in (('CR1', ok1), ('CR2', ok2), ('CR4', ok4), ('CR5', ok5), ('CR6', ok6)):
        if not ok:
            notconf.append('%s %s' % (tag, n))
if peak.get('F30') is not None and peak.get('F10') is not None and peak['F30'] >= peak['F10']:
    refuted.append('R-F30 peak reaches R-F10 peak')

for n, ok, note in checks:
    print('%s %s%s' % ('PASS' if ok else 'FAIL', n, (' -- ' + note) if note else ''))
if refuted:
    print('VERDICT: Refuted (%s)' % refuted[:4])
elif notconf or not all(ok for _, ok, _ in checks):
    print('VERDICT: Not confirmed (%s)' % (sorted(set(notconf))[:8] or 'band failure'))
else:
    print('VERDICT: Confirmed - caps (Phase S and Phase R rows confirmed)')
