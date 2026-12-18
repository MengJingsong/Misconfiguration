#!/usr/bin/env python3
"""A11 B27, added after the freeze (2026-12-17 21:55 EST; owner call, see RESULTS.md): second GC reading of a run whose
shipped GC log rotation (10 files x 10 MB) dropped the start of the load phase.
1. If <run>/gc-archive/ exists (harness/gc-archive.sh): build <run>-gcfull/ = symlinks to every file of <run> except gc.log*,
   plus the current gc.log* files and every archived file whose first line is not the first line of a current file
   (one copy per GC log file, no overlap), then run the FROZEN b27class.py on it unchanged -> <run>-gcfull/class.json.
2. Always: a lower bound from system.log GCInspector lines ("G1 Young/Old Generation GC in N ms", logged for >= 200 ms
   collections; both are stop-the-world on JDK 11 G1): max 60-s STW fraction over [t0, t0 + load_s] with the frozen max60(),
   and the fraction of the gc.log pause time that GCInspector saw in the interval both cover.
usage: gc-full.py <run-dir>   (prints JSON)"""
import datetime, glob, json, os, re, sys

H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import importlib.util
spec = importlib.util.spec_from_file_location('b27class', os.path.join(H, 'b27class.py'))
bc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bc)

d = os.path.abspath(sys.argv[1].rstrip('/'))
r = json.load(open(d + '/run.json'))
t0, end = r['t0'], r['t0'] + 1000 * r.get('load_s', r['seconds'])
out = {'run': os.path.basename(d), 't0': t0, 'end': end}


def first(f):
    with open(f, 'rb') as fh:
        return fh.readline()[:40]


cur = sorted(glob.glob(d + '/gc.log*'))
arch = sorted(glob.glob(d + '/gc-archive/*.log'))
if arch:
    g = d + '-gcfull'
    os.makedirs(g, exist_ok=True)
    for f in os.listdir(d):
        if f.startswith('gc.log') or f in ('gc-archive', 'class.json'):
            continue
        dst = os.path.join(g, f)
        if not os.path.lexists(dst):
            os.symlink(os.path.join(d, f), dst)
    heads = {first(f) for f in cur}
    for i, f in enumerate(cur):
        dst = os.path.join(g, os.path.basename(f))
        if not os.path.lexists(dst):
            os.symlink(f, dst)
    n = 0
    for f in arch:
        if first(f) in heads:
            continue
        dst = os.path.join(g, 'gc.log.arch%03d' % n); n += 1
        if not os.path.lexists(dst):
            os.symlink(f, dst)
    os.system(f'python3 {H}/b27class.py {g} > {g}/class.json')
    c = json.load(open(g + '/class.json'))
    ps = bc.pauses(g)
    out['gcfull'] = {k: c.get(k) for k in ('outcome', 'class', 'max60_all', 'max60_excl', 'max60_excl_at_s', 'last60_all',
                                           'longest_pause_ms', 'full_gcs_non_instrument', 'service_loss', 'gc_pauses')}
    out['gcfull']['archived_files_added'] = n
    out['gcfull']['first_pause_s'] = round((ps[0][0] - t0) / 1000, 1) if ps else None

# GCInspector lower bound
ps_all = bc.pauses(d)
gi = []
for l in open(d + '/system.log', errors='replace'):
    m = re.search(r'GCInspector\.java:\d+ - (G1 \w+ Generation) GC in (\d+)ms', l)
    t = re.search(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d),(\d{3})', l)
    if m and t:
        e = datetime.datetime.strptime(t.group(1), '%Y-%m-%dT%H:%M:%S').replace(
            tzinfo=datetime.timezone.utc).timestamp() * 1000 + int(t.group(2))
        gi.append((e - int(m.group(2)), e, False, m.group(1)))
b, at = bc.max60(gi, t0, end)
out['gcinspector'] = {'n': len(gi), 'max60_lower_bound': round(b, 3) if b is not None else None,
                      'at_s': round((at - t0) / 1000, 1) if at else None,
                      'full_gcs': sum(1 for x in gi if 'Old' in x[3] and t0 <= x[1] <= end),
                      'stw_s_in_load': round(sum(min(y, end) - max(x, t0) for x, y, _, _ in gi if y > t0 and x < end) / 1000, 1)}
if ps_all:
    a2 = max(ps_all[0][0], t0)
    if a2 < end:
        tot = sum(min(y, end) - max(x, a2) for x, y, _, _ in ps_all if y > a2 and x < end)
        seen = sum(min(y, end) - max(x, a2) for x, y, _, _ in gi if y > a2 and x < end)
        out['gcinspector']['overlap_s'] = round((end - a2) / 1000, 1)
        out['gcinspector']['gclog_stw_s_in_overlap'] = round(tot / 1000, 1)
        out['gcinspector']['gcinspector_stw_s_in_overlap'] = round(seen / 1000, 1)
        out['gclog_first_pause_s'] = round((ps_all[0][0] - t0) / 1000, 1)
print(json.dumps(out, indent=1))
