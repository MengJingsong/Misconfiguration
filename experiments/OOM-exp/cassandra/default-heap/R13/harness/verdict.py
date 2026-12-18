#!/usr/bin/env python3
"""R13 A11 verdict (new; frozen with DESIGN.md section 6).

  verdict.py run <run dir> <P|Cp> <default|2G|...> <N>   -> one JSON object (label, times, readings)
  verdict.py category <run.json>...                      -> category from D-T and D-C run JSONs (file name decides the arm:
                                                            names starting "D-T" are test runs, "D-C" control runs)

Run labels (first rule that applies):
  INVALID          DONE missing or one of othernode/busy/resources/nostart/budget; default heap and VM.flags not
                   MaxHeapSize=33285996544 / MaxDirectMemorySize=16642998272; fewer than N connections established;
                   a VOID or WriteTimeout (0x1100) response or a ClientRequest Write count > 1 (the arm reached the write path)
  heap_OOM         "java.lang.OutOfMemoryError: Java heap space" in stdout.txt or system.log*
  OOM_other:<k>    another OutOfMemoryError: k = vmlimit ("Requested array size exceeds VM limit", not counted as heap OOM,
                   owner 2026-12-10), direct ("Direct buffer memory" / OutOfDirectMemoryError), other
  dead_other       daemon gone while the client ran, no OOM banner
  service_loss     alive at the cap, no OOM banner, stop-the-world GC >= 90 % of some 60 s window of the load
  none             alive at the cap otherwise
Times are seconds after t0 = the last client process's "# established" line. OOM time: the HeapDumper safepoint entry
(dump runs) else the last timestamped gc.log line (the shipped kill -9 follows the first OOME at once without a dump).
STW: every "GC(n) Pause ..." line once per (n, kind) over gc.log* and gc.log.pauses, the pause [t - d, t] clipped to
each 60 s window [s, s + 60], s from t0 in 1 s steps to t_end - 60 (whole load if shorter)."""
import datetime, glob, json, os, re, sys

HEAP_DEF, DIRECT_DEF = 33285996544, 16642998272
INVALID_DONE = ('othernode', 'busy', 'resources', 'nostart', 'budget')
GCL = re.compile(r'\[(\d{4}-\d\d-\d\dT[\d:.]+[+-]\d{4})\]\[(\d+\.\d+)s\].*?GC\((\d+)\) (Pause .*?) (\d+)M->(\d+)M\((\d+)M\) (\d+\.\d+)ms')
TSL = re.compile(r'^\[(\d{4}-\d\d-\d\dT[\d:.]+[+-]\d{4})\]')


def ts(s):
    return datetime.datetime.strptime(s, '%Y-%m-%dT%H:%M:%S.%f%z').timestamp()


def rd(R, n):
    try:
        return open(os.path.join(R, n), errors='replace').read()
    except OSError:
        return None


def gc_events(R):
    seen = {}; last = None; hd = None
    for f in sorted(glob.glob(os.path.join(R, 'gc.log*'))):
        for l in open(f, errors='replace'):
            m = TSL.match(l)
            if not m:
                continue
            try:
                t = ts(m.group(1))
            except ValueError:
                continue
            if not f.endswith('.pauses'):
                last = t if last is None or t > last else last
            if 'Entering safepoint region: HeapDumper' in l:
                hd = t if hd is None or t < hd else hd
            g = GCL.match(l)
            if g:
                seen[(int(g.group(3)), g.group(4))] = (t, g.group(4), int(g.group(5)), int(g.group(6)), int(g.group(7)),
                                                       float(g.group(8)) / 1000)
    return sorted(seen.values()), last, hd


def stw_max(ev, a, b, w=60.0):
    if a is None or b is None or b <= a:
        return None, None
    if b - a < w:
        w = b - a
    def share(s):
        e = s + w
        return sum(max(0.0, min(t, e) - max(t - d, s)) for t, _k, _x, _y, _c, d in ev) / w
    best = (0.0, a); s = a
    while s + w <= b + 1e-9:
        v = share(s)
        if v > best[0]:
            best = (v, s)
        s += 1.0
    return best[0], best[1]


def run(R, arm, heap, N):
    o = {'run': os.path.basename(R.rstrip('/')), 'arm': arm, 'heap': heap, 'N': N, 'notes': []}
    done = rd(R, 'DONE'); o['done'] = done.strip() if done else None
    so = (rd(R, 'stdout.txt') or '')
    sl = ''.join(open(f, errors='replace').read() for f in glob.glob(os.path.join(R, 'system.log*')))
    inv = []
    if done is None:
        inv.append('DONE missing')
    elif done.strip() in INVALID_DONE:
        inv.append('DONE ' + done.strip())
    fl = rd(R, 'vm-flags.txt') or ''
    mh = re.search(r'-XX:MaxHeapSize=(\d+)', fl); md = re.search(r'-XX:MaxDirectMemorySize=(\d+)', fl)
    o['MaxHeapSize'] = int(mh.group(1)) if mh else None; o['MaxDirectMemorySize'] = int(md.group(1)) if md else None
    if heap == 'default' and (o['MaxHeapSize'] != HEAP_DEF or o['MaxDirectMemorySize'] != DIRECT_DEF):
        inv.append('budget flags %s / %s' % (o['MaxHeapSize'], o['MaxDirectMemorySize']))
    est = 0; est_at = []; ends = []
    for f in glob.glob(os.path.join(R, 'client-p*.txt')):
        for l in open(f, errors='replace'):
            m = re.match(r'# established=(\d+) body=\d+ offs=\S+ at (\d+)', l)
            if m:
                est += int(m.group(1)); est_at.append(int(m.group(2)) / 1000)
            m = re.match(r'# end (\d+)', l)
            if m:
                ends.append(int(m.group(1)) / 1000)
    o['established'] = est
    if est < N:
        inv.append('established %d < N %d' % (est, N))
    void = wto = 0; resp = 0
    for f in glob.glob(os.path.join(R, 'completions-p*.txt')):
        for l in open(f, errors='replace'):
            p = l.split()
            if len(p) < 4:
                continue
            if p[3] == 'VOID':
                void += 1
            if p[3].startswith('ERR:0x1100'):
                wto += 1
            if p[3] == 'VOID' or p[3].startswith('ERR:'):
                resp += 1
    o['responses'] = resp
    wc = []; ks = []
    for l in (rd(R, 'jmx.csv') or '').splitlines()[1:]:
        r = l.split(',')
        if len(r) != 15 or not r[0].isdigit():
            continue
        try:
            wc.append(float(r[10]))
        except ValueError:
            pass
        try:
            ks.append(float(r[1]))
        except ValueError:
            pass
    o['write_count_max'] = max(wc) if wc else None; o['K_server_max'] = max(ks) if ks else None
    if void or wto or (wc and max(wc) > 1):
        inv.append('write path reached (VOID %d, WriteTimeout %d, write count max %s)' % (void, wto, max(wc) if wc else None))
    t0 = max(est_at) if est_at else None
    o['t0'] = t0
    ev, last, hd = gc_events(R)
    dexit = rd(R, 'daemon-exit-epoch')
    dead = bool(done and 'daemon-exit' in done)
    t_end = float(dexit) if (dead and dexit) else (max(ends) if ends else last)
    o['t_end_rel'] = round(t_end - t0, 1) if (t0 and t_end) else None
    full = [e for e in ev if 'Full' in e[1]]
    o['gc_pauses'] = len(ev); o['full_gcs'] = len(full)
    o['heap_after_full_max_MiB'] = max(e[3] for e in full) if full else None
    o['heap_capacity_MiB'] = max(e[4] for e in ev) if ev else None
    s, at = stw_max([e for e in ev if t0 is None or e[0] >= t0], t0, t_end)
    o['stw60_max'] = round(s, 3) if s is not None else None
    o['stw60_max_at_rel'] = round(at - t0, 1) if s is not None else None
    if t_end and t0 and t_end - t0 >= 60:
        e = t_end
        o['stw_last60'] = round(sum(max(0.0, min(t, e) - max(t - d, e - 60)) for t, _k, _x, _y, _c, d in ev) / 60, 3)
    else:
        o['stw_last60'] = None
    if not ev:
        o['notes'].append('no GC pause lines')
    txt = so + sl
    kind = None
    if 'java.lang.OutOfMemoryError: Java heap space' in txt:
        kind = 'heap'
    elif 'Requested array size exceeds VM limit' in txt:
        kind = 'vmlimit'
    elif 'Direct buffer memory' in txt or 'OutOfDirectMemoryError' in txt:
        kind = 'direct'
    elif 'java.lang.OutOfMemoryError' in txt:
        kind = 'other'
    if kind == 'heap' and 'Requested array size exceeds VM limit' in txt:
        o['notes'].append('VM-limit error also present (recorded, not counted)')
    if inv:
        o['label'] = 'INVALID'; o['invalid'] = inv
    elif kind == 'heap':
        o['label'] = 'heap_OOM'
    elif kind:
        o['label'] = 'OOM_other:' + kind
    elif dead:
        o['label'] = 'dead_other'
    elif o['stw60_max'] is not None and o['stw60_max'] >= 0.9:
        o['label'] = 'service_loss'
    else:
        o['label'] = 'none'
    if kind and t0:
        t_oom = hd if hd else last
        o['t_oom_rel'] = round(t_oom - t0, 1) if t_oom else None
        o['t_oom_basis'] = 'HeapDumper safepoint' if hd else 'last gc.log line'
        o['t_exit_rel'] = round(float(dexit) - t0, 1) if dexit else None
        if o['stw60_max'] is not None and o['stw60_max'] >= 0.9:
            o['notes'].append('service-loss window (STW60 %.2f) before the OOM' % o['stw60_max'])
    return o


def category(objs):
    dt = [o for o in objs if o['run'].startswith('D-T')]; dc = [o for o in objs if o['run'].startswith('D-C')]
    vdt = [o for o in dt if o['label'] != 'INVALID']; vdc = [o for o in dc if o['label'] != 'INVALID']
    if len(vdt) < 3 or len(vdc) < 1:
        return 'incomplete'
    vdt = vdt[:3]
    n_oom = sum(o['label'] == 'heap_OOM' for o in vdt)
    c_ok = all(o['label'] == 'none' for o in vdc)  # a control in service loss or OOM is not a clean control
    if n_oom == 3 and c_ok:
        return 'yes'
    if n_oom == 0 and c_ok and all(o['label'] in ('none', 'service_loss') for o in vdt):
        if any(o['label'] == 'service_loss' for o in vdt):
            return 'no – service loss only'
        return 'no – survives'
    return 'mixed / conditional'


if __name__ == '__main__':
    if sys.argv[1] == 'run':
        print(json.dumps(run(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])), indent=1))
    elif sys.argv[1] == 'category':
        objs = []
        for f in sys.argv[2:]:
            o = json.load(open(f)); o['run'] = os.path.basename(f).replace('.json', '') if 'run' not in o else o['run']
            objs.append(o)
        print(category(objs))
