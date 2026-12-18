#!/usr/bin/env python3
"""B12 A11 verdict (new; frozen with DESIGN.md section 6; adapted from R13's A11 verdict.py).

  verdict.py run <run dir> <SERIAL|ONE> <default|2G|...>   -> one JSON object (label, times, readings)
  verdict.py category <run.json>...                       -> category from D-T and D-C run JSONs (names starting "D-T"
                                                             are test runs, "D-C" control runs)
  verdict.py histo <histogram file> [K=65535]              -> V5 holder reading of one live class histogram (JSON)

Run labels (first rule that applies):
  INVALID       DONE missing or one of othernode/busy/resources/nostart/budget;
                default heap and VM.flags not MaxHeapSize=33285996544 / MaxDirectMemorySize=16642998272;
                settings read-back not paxos_cache_size None and paxos_variant 'v1';
                path check: SERIAL arm with max casprepare < 1000, or ONE arm with max casread > 0 (metrics.txt; no
                samples at all = NA, noted, not invalid)
  heap_OOM      "java.lang.OutOfMemoryError: Java heap space" in stdout.txt or system.log*
  OOM_other:<k> another OutOfMemoryError: vmlimit ("Requested array size exceeds VM limit"; recorded, NOT a heap OOM, owner
                2026-12-10), direct ("Direct buffer memory" / OutOfDirectMemoryError), other
  dead_other    daemon gone while the client ran, no OOM banner
  service_loss  alive at the cap, no OOM banner, stop-the-world GC >= 90 % of some 60 s window of the load
  none          alive at the cap otherwise
A guard stop ("alive guard": /mydata < 40 GiB free or MemAvailable < 16 GiB) ends the load like the cap: labelled by the rules
above, with a note.
Times: seconds after t0 = the client's "# start" line (1 s resolution). t_end = daemon-exit-epoch (dead) else the client's
"# end" time. OOM time = the HeapDumper safepoint entry if any, else the last timestamped gc.log line.
STW: every "GC(n) Pause ..." line once per (n, kind) over gc.log* and gc.log.pauses; pause [t - d, t] distributed exactly over
1 s bins from t0; the share of a 60 s window [s, s + 60] for every integer s in [0, t_end - t0 - 60] (whole load if shorter)."""
import datetime, glob, json, os, re, sys

HEAP_DEF, DIRECT_DEF = 33285996544, 16642998272
INVALID_DONE = ('othernode', 'busy', 'resources', 'nostart', 'budget')
GCL = re.compile(r'\[(\d{4}-\d\d-\d\dT[\d:.]+[+-]\d{4})\]\[(\d+\.\d+)s\].*?GC\((\d+)\) (Pause .*?) (\d+)M->(\d+)M\((\d+)M\) (\d+\.\d+)ms')
TSL = re.compile(r'^\[(\d{4}-\d\d-\d\dT[\d:.]+[+-]\d{4})\]')
A8 = lambda n: (n + 7) & ~7
KEYCLS = 'org.apache.cassandra.service.paxos.PaxosState$Key'
SNAPCLS = 'org.apache.cassandra.service.paxos.PaxosState$Snapshot'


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


def stw_windows(ev, a, b, w=60):
    """-> (max share, start of max window rel. a, list of shares per integer start) over [a, b]."""
    if a is None or b is None or b <= a:
        return None, None, []
    n = int(b - a) + 1
    bins = [0.0] * (n + 1)
    for t, _k, _x, _y, _c, d in ev:
        s, e = max(t - d, a), min(t, b)
        if e <= s:
            continue
        i = int(s - a)
        while s < e and i <= n:
            be = a + i + 1
            bins[i] += min(e, be) - s
            s = be; i += 1
    w = min(w, int(b - a)) if b - a >= 1 else 1
    shares = []; cur = sum(bins[:w])
    for s in range(0, max(1, int(b - a) - w + 1)):
        if s > 0:
            cur += bins[s + w - 1] - bins[s - 1]
        shares.append(cur / w)
    best = max(range(len(shares)), key=lambda i: shares[i])
    return shares[best], best, shares


def histo(path, K=65535):
    o = {'file': os.path.basename(path)}
    try:
        t = open(path, errors='replace').read()
    except OSError:
        o['valid'] = False; o['why'] = 'missing'; return o
    d = {}; tot = None
    for l in t.splitlines():
        p = l.split()
        if len(p) >= 4 and p[0].endswith(':') and p[0][:-1].isdigit():
            try:
                d[p[3]] = (int(p[1]), int(p[2]))
            except ValueError:
                pass
        elif p[:1] == ['Total'] and len(p) >= 3:
            try:
                tot = (int(p[1]), int(p[2]))
            except ValueError:
                pass
    if tot is None or not d:
        o['valid'] = False; o['why'] = 'no Total line' if d else 'no rows'; return o
    o['valid'] = True
    nk = d.get(KEYCLS, (0, 0))[0]; ns = d.get(SNAPCLS, (0, 0))[0]; b = d.get('[B', (0, 0))[1]
    keyb = nk * A8(16 + K)
    o.update({'total_B': tot[1], 'snapshot': ns, 'key': nk, 'byte_arr_B': b, 'recent_key_B_est': keyb,
              'keyshare': round(keyb / tot[1], 4) if tot[1] else None,
              'byte_other_B': b - keyb,
              'holder': 'RECENT keys' if tot[1] and keyb / tot[1] >= 0.5 else 'other'})
    return o


def run(R, arm, heap):
    o = {'run': os.path.basename(R.rstrip('/')), 'arm': arm, 'heap': heap, 'notes': []}
    done = rd(R, 'DONE'); o['done'] = done.strip() if done else None
    so = (rd(R, 'stdout.txt') or '')
    sl = ''.join(open(f, errors='replace').read() for f in glob.glob(os.path.join(R, 'system.log*')))
    inv = []
    if done is None:
        inv.append('DONE missing')
    elif done.strip() in INVALID_DONE:
        inv.append('DONE ' + done.strip())
    if done and 'guard' in done:
        o['notes'].append('disk/memory guard ended the load (counts as the cap; hold after the plateau recorded)')
    fl = rd(R, 'vm-flags.txt') or ''
    mh = re.search(r'-XX:MaxHeapSize=(\d+)', fl); md = re.search(r'-XX:MaxDirectMemorySize=(\d+)', fl)
    o['MaxHeapSize'] = int(mh.group(1)) if mh else None; o['MaxDirectMemorySize'] = int(md.group(1)) if md else None
    if heap == 'default' and (o['MaxHeapSize'] != HEAP_DEF or o['MaxDirectMemorySize'] != DIRECT_DEF):
        inv.append('budget flags %s / %s' % (o['MaxHeapSize'], o['MaxDirectMemorySize']))
    st = rd(R, 'settings.txt') or ''
    if done is not None and done.strip() not in INVALID_DONE:
        if "paxos_cache_size = None" not in st or "paxos_variant = 'v1'" not in st:
            inv.append('settings read-back not paxos_cache_size None / paxos_variant v1')
    cas = []; pre = []
    for l in (rd(R, 'metrics.txt') or '').splitlines():
        m = re.search(r'casread=(\d+)', l); n = re.search(r'casprepare=(\d+)', l)
        if m: cas.append(int(m.group(1)))
        if n: pre.append(int(n.group(1)))
    o['casread_max'] = max(cas) if cas else None; o['casprepare_max'] = max(pre) if pre else None
    if not cas and not pre:
        o['notes'].append('path check NA (no metrics samples)')
    elif arm == 'SERIAL' and (max(pre) if pre else 0) < 1000:
        inv.append('SERIAL arm: casprepare max %s < 1000' % (max(pre) if pre else None))
    elif arm == 'ONE' and (max(cas) if cas else 0) > 0:
        inv.append('ONE arm: casread max %s > 0' % max(cas))
    cl = rd(R, 'client.txt') or ''
    t0 = None; t_end_c = None; plat = None; end = None; last = None
    m = re.search(r'^# start (\S+) ', cl, re.M)
    if m:
        try:
            t0 = datetime.datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S%z').timestamp()
        except ValueError:
            pass
    m = re.search(r'^# end (\S+) at (\d+) ms \(load (\d+) s\) issued=(\d+) ok=(\d+) err=(\d+)', cl, re.M)
    if m:
        end = m.group(1); o['client_end'] = end; o['load_s'] = int(m.group(3))
        o['issued'], o['ok'], o['err'] = int(m.group(4)), int(m.group(5)), int(m.group(6))
        if t0 is not None:
            t_end_c = t0 + int(m.group(2)) / 1000
    m = re.search(r'^# plateau ok=(\d+) at (\d+) ms \(load (\d+) s\)', cl, re.M)
    o['plateau_at_rel'] = int(m.group(2)) / 1000 if m else None; o['plateau_load_s'] = int(m.group(3)) if m else None
    rows = []
    for l in cl.splitlines():
        p = l.split()
        if len(p) == 6 and all(x.lstrip('-').isdigit() for x in p):
            rows.append(list(map(int, p)))
    if rows and 'ok' not in o:
        o['issued'], o['ok'], o['err'] = rows[-1][1], rows[-1][2], rows[-1][3]
    o['t0'] = t0
    ev, lastgc, hd = gc_events(R)
    dexit = rd(R, 'daemon-exit-epoch')
    dead = bool(done and 'daemon-exit' in done)
    t_end = float(dexit) if (dead and dexit) else (t_end_c if t_end_c else lastgc)
    o['t_end_rel'] = round(t_end - t0, 1) if (t0 and t_end) else None
    full = [e for e in ev if 'Full' in e[1]]
    o['gc_pauses'] = len(ev); o['full_gcs'] = len(full)
    o['heap_after_full_max_MiB'] = max(e[3] for e in full) if full else None
    o['heap_after_gc_last_MiB'] = ev[-1][3] if ev else None
    o['heap_capacity_MiB'] = max(e[4] for e in ev) if ev else None
    s, at, shares = stw_windows([e for e in ev if t0 is None or e[0] >= t0], t0, t_end)
    o['stw60_max'] = round(s, 3) if s is not None else None
    o['stw60_max_at_rel'] = at
    o['sl_windows'] = sum(1 for x in shares if x >= 0.9)
    o['sl_first_at_rel'] = next((i for i, x in enumerate(shares) if x >= 0.9), None)
    o['stw_last60'] = round(shares[-1], 3) if shares else None
    # first-to-last span of windows >= 0.9 (service-loss span), seconds
    if o['sl_first_at_rel'] is not None:
        lastw = max(i for i, x in enumerate(shares) if x >= 0.9)
        o['sl_span_s'] = lastw + 60 - o['sl_first_at_rel']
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
        t_oom = hd if hd else lastgc
        o['t_oom_rel'] = round(t_oom - t0, 1) if t_oom else None
        o['t_oom_basis'] = 'HeapDumper safepoint' if hd else 'last gc.log line'
        o['t_exit_rel'] = round(float(dexit) - t0, 1) if dexit else None
        if o['sl_first_at_rel'] is not None:
            o['notes'].append('service-loss window(s) before the OOM (STW60 max %.2f, first at +%d s)' % (o['stw60_max'], o['sl_first_at_rel']))
    hs = {}
    for f in sorted(glob.glob(os.path.join(R, 'histo-*.txt'))):
        h = histo(f)
        hs[h['file']] = {k: h.get(k) for k in ('valid', 'snapshot', 'key', 'total_B', 'keyshare', 'holder', 'why')}
    o['histos'] = hs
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
        print(json.dumps(run(sys.argv[2], sys.argv[3], sys.argv[4]), indent=1))
    elif sys.argv[1] == 'histo':
        print(json.dumps(histo(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 65535), indent=1))
    elif sys.argv[1] == 'category':
        objs = []
        for f in sys.argv[2:]:
            o = json.load(open(f)); o['run'] = os.path.basename(f).replace('.json', '') if 'run' not in o else o['run']
            objs.append(o)
        print(category(objs))
