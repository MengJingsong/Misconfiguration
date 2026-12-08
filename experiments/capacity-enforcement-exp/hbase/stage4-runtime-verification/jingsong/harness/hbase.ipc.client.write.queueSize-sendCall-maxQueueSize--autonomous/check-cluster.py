#!/usr/bin/env python3
"""Check the cluster-tier probe outputs against the frozen B3f predictions (A10, A12) and print one line per item.
Written after run 1's readings; it implements only the frozen criteria (case-amended.FROZEN.md A10, A12, A13).
It also prints, for information only (no band was frozen on it), the after-value of the forced full GCs in the GC log."""
import re, sys, os, glob
D = sys.argv[1]; MiB = 1024.0 * 1024.0
fails = []
def chk(ok, msg):
    print(('PASS ' if ok else 'MISS ') + msg)
    if not ok: fails.append(msg)
def rd(name):
    t = open(os.path.join(D, name + '.out'), errors='replace').read()
    g = dict(re.findall(r'(\w+)=(-?[\d.]+)', ' '.join(l for l in t.splitlines() if re.search(r'\] (BASELINE|ISSUED|DONE|LIVE)', l))))
    r = {'text': t}
    m = re.search(r'BASELINE heapUsed=(\d+)', t); r['base'] = int(m.group(1)) if m else None
    m = re.search(r'LIVE \S+ outstandingBefore=(\d+) heapUsedAfterGC=(\d+) heapMiB=\S+ outstandingAfter=(\d+)', t)
    if m: r['ob'], r['h'], r['oa'] = int(m.group(1)), int(m.group(2)), int(m.group(3))
    m = re.search(r'DONE ok=(\d+) fail=(\d+) peakOutstanding=(\d+)', t)
    if m: r['ok'], r['fail'], r['peak'] = map(int, m.groups())
    m = re.search(r'WRITERS n=(\d+)', t); r['nw'] = int(m.group(1)) if m else None
    rej = re.findall(r"WARN .*AsyncRpcRetryingCaller: Call to .* for '([wr])\S*' .*\n.*Can't add Call\[id=(\d+)", t)
    r['rej_r'] = len({i for p, i in rej if p == 'r'}); r['rej_w'] = len({i for p, i in rej if p == 'w'})
    r['rej_all'] = len(set(re.findall(r"Can't add Call\[id=(\d+)", t)))
    r['fail_stbe'] = len([l for l in t.splitlines() if '] FAIL ' in l and 'ServerTooBusyException' in l])
    r['fail_wq'] = len([l for l in t.splitlines() if '] FAIL ' in l and 'to the write queue' in l])
    m = re.search(r'STALLSUM blockedOnBlockingRpcConnection=(\d+) liveIssuers=(\d+)', t)
    if m: r['blocked'], r['issuers'] = map(int, m.groups())
    m = re.search(r'STALLSUM writers=\[.*?state=(\w+) top=(\S+)\]', t)
    if m: r['wstate'], r['wtop'] = m.groups()
    gl = open(os.path.join(D, name + '.gc.log')).read()
    fg = re.findall(r'Full GC \(System\.gc\(\)\)\s+(\d+)([KMG])->(\d+)([KMG])', gl)
    u = {'K': 1 / 1024.0, 'M': 1.0, 'G': 1024.0}
    r['fullgc_after_mib'] = [float(b) * u[bu] for a, au, b, bu in fg]
    return r
def live_band(r, tag):
    d = (r['h'] - r['base']) / MiB; omin, omax = min(r['ob'], r['oa']), max(r['ob'], r['oa'])
    lo = omin * 14 / 1024.0 - 20; hi = omax * 24 / 1024.0 + 20
    chk(lo <= d <= hi, f"{tag}: dH_live {d:.2f} MiB in LIVE band [{lo:.1f}, {hi:.1f}] (outstanding {r['ob']}->{r['oa']})")
    if len(r['fullgc_after_mib']) >= 3:
        g = r['fullgc_after_mib'][2] - r['base'] / MiB
        print(f"INFO {tag}: GC-log after-value of the LIVE full GC minus BASELINE = {g:.1f} MiB = {g*1024/max(r['ob'],1):.2f} KiB per outstanding put (outstandingBefore {r['ob']}); band would be [{r['ob']*14/1024-20:.1f}, {r['ob']*24/1024+20:.1f}]")
R = {os.path.basename(f)[:-4]: None for f in glob.glob(os.path.join(D, '*.out')) if not f.endswith('truncate.out') and 'stop-master' not in f and 'status' not in f and 'create' not in f}
for n in sorted(R): R[n] = rd(n)
for n in sorted(R):
    r = R[n]
    if n.startswith('burst'):
        q = int(re.search(r'Q(\d+)', n).group(1)); rep = n[-2:]
        chk(r['fail'] == 0 and r['ok'] == 20000, f"{n}: ok={r['ok']} fail={r['fail']} (== 20000 / 0)")
        chk(r['peak'] >= 1000, f"{n}: peakOutstanding {r['peak']} >= 1000")
        live_band(r, n)
        print(f"INFO {n}: rejection events measured rows={r['rej_r']} warm-up rows={r['rej_w']} all distinct ids={r['rej_all']}")
        if q == 100000: chk(r['rej_all'] == 0, f"{n}: 0 rejection events")
        if q == 16:
            p100k = R[f'burst-Q100000-{rep}']['peak']
            chk(r['peak'] >= 160, f"{n}: peakOutstanding {r['peak']} >= 160")
            chk(r['peak'] >= 0.5 * p100k, f"{n}: peakOutstanding {r['peak']} >= 0.5 x Q=100000 {p100k}")
            chk(r['fail_wq'] == 0, f"{n}: FAILs from write-queue rejection {r['fail_wq']} == 0")
    elif n.startswith('stall'):
        chk(r.get('blocked', 0) > 0 and r.get('blocked') == r.get('issuers'), f"{n}: STALLSUM issuers BLOCKED on BlockingRpcConnection {r.get('blocked')}/{r.get('issuers')} live issuers")
        chk(r.get('wstate') == 'RUNNABLE' and 'epoll' in r.get('wtop', '').lower(), f"{n}: writer {r.get('wstate')} top {r.get('wtop')} (RUNNABLE in socket write)")
        live_band(r, n)
        chk(r['fail'] == 0 and r['ok'] == 20000, f"{n}: after SIGCONT ok={r['ok']} fail={r['fail']}")
        print(f"INFO {n}: rejection events measured rows={r['rej_r']} warm-up rows={r['rej_w']}")
    elif n.startswith('control'):
        chk(r['peak'] <= 114, f"{n}: peakOutstanding {r['peak']} <= 114")
        chk(r['fail_stbe'] - 0 >= 19000, f"{n}: ServerTooBusy FAIL lines {r['fail_stbe']} (incl. warm-up) >= 19000; DONE fail={r['fail']} ok={r['ok']}")
        live_band(r, n)
        d = (r['h'] - r['base']) / MiB
        chk(d <= 30, f"{n}: dH_live {d:.2f} <= 30 MiB")
q16 = [R[n]['rej_r'] for n in R if 'Q16' in n]
chk(sum(q16) > 0, f"Q=16 runs: measured-row rejection events {q16} > 0 in at least one run")
a, b = R['pre-Q1000-r1'], R['pre-Q10000000-r1']
d = (b['base'] - a['base']) / MiB
chk(abs(d - b['nw'] * 64) <= 20, f"pre: BASELINE(1e7)-BASELINE(1000) = {d:.2f} MiB, n_c={b['nw']} (band n_c x 64 +- 20)")
burst_live_miss = [f for f in fails if f.startswith('burst') and 'LIVE band' in f]
print(f"SUMMARY runs={len(R)} misses={len(fails)} burst-LIVE-misses={len(burst_live_miss)}/6")
