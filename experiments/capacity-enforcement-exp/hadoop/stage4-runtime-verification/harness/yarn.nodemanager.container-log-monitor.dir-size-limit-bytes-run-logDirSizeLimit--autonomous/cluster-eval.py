#!/usr/bin/env python3
# Order 63 cluster-tier evaluation against the frozen A8 bands. Usage: cluster-eval.py <arms dir>
import sys, os, re, datetime, calendar
c = 1048577
base = sys.argv[1]
arms = [('E50', 50000000, True), ('E100', 100000000, True), ('E1G', 1000000000, True), ('C', None, False)]
def utc_epoch(s):  # '2026-12-05 22:50:39,648'
    d = datetime.datetime.strptime(s[:19], '%Y-%m-%d %H:%M:%S')
    return calendar.timegm(d.timetuple()) + int(s[20:23]) / 1000.0
allok = True
for a, L, en in arms:
    d = os.path.join(base, a)
    rows = [l.strip().split(',') for l in open(os.path.join(d, 'sampler.csv')) if l.strip()]
    rows = [(float(r[0]), int(r[1]), int(r[2]), int(r[3]), int(r[4])) for r in rows if len(r) == 5]
    fin = dict(kv.split('=') for kv in open(os.path.join(d, 'final.txt')).read().split())
    dfinal = int(fin['D_final_files']); stdout = int(fin['stdout'])
    kl = open(os.path.join(d, 'kill-lines.txt')).read()
    kills = re.findall(r'^(\S+ \S+) WARN .*is logging beyond the container (single log directory|total log) limit', kl, re.M)
    m = re.findall(r'Limit: (\d+) Log Directory Size: (\d+)', kl)
    am = open(os.path.join(d, 'am-exitstatus.txt')).read() if os.path.exists(os.path.join(d, 'am-exitstatus.txt')) else ''
    es = re.findall(r'containerID=(container_\S+_000002), state=COMPLETE, exitStatus=(-?\d+)', am)
    mon = open(os.path.join(d, 'monitor-enabled.txt')).read().strip().split(': ')[-1]
    first = next((r for r in rows if r[1] > 0), None)
    print(f'== {a}: monitor-enabled={mon} kills={kills} limit/size={m} AM exitStatus={es}')
    print(f'   D_final(files)={dfinal} stdout={stdout} stdout/c={stdout / c:.3f} du_sb={fin["du_sb"]} du_sB1={fin["du_sB1"]} other files={dfinal - stdout}')
    if en:
        Lm, dcheck = int(m[0][0]), int(m[0][1])
        tk = utc_epoch(kills[0][0])
        t0 = first[0]
        pre = [r for r in rows if t0 + 10 <= r[0] <= tk]
        rate = (pre[-1][1] - pre[0][1]) / (pre[-1][0] - pre[0][0])
        post = [r[1] for r in rows if r[0] >= tk + 3]
        flat = max(post) - min(post)
        maxs = max(r[1] for r in rows)
        b1 = L < dcheck <= L + 3 * c; b2 = dcheck <= dfinal <= L + 5 * c; b3 = flat <= 4096; b4 = Lm == L
        b5 = len(kills) == 1 and kills[0][1] == 'single log directory' and es and es[0][1] == '-109'
        print(f'   Limit={Lm} D_check={dcheck} D_check-L={dcheck - L} ({(dcheck - L) / c:.2f} c) D_final-L={dfinal - L} ({(dfinal - L) / c:.2f} c) max sample={maxs}')
        print(f'   r={rate:.0f} B/s  t_kill={tk - t0:.1f} s  L/r={L / rate:.1f} s  post-kill samples={len(post)} spread={flat}  D_final/L={dfinal / L:.5f}')
        print(f'   bands: Limit=L {b4}; L<D_check<=L+3c {b1}; D_check<=D_final<=L+5c {b2}; flat {b3}; one single-dir kill & -109 {b5}')
        allok &= b1 and b2 and b3 and b4 and bool(b5)
    else:
        b = (not kills) and stdout == 300 * c and dfinal <= 300 * c + 65536 and es and es[0][1] == '0'
        print(f'   control: no kill {not kills}; stdout==300c {stdout == 300 * c}; D_final<=300c+65536 {dfinal <= 300 * c + 65536}; exit 0 {bool(es) and es[0][1] == "0"} -> {b}')
        allok &= bool(b)
print('ALL A8 BANDS MET' if allok else 'SOME BAND MISSED')
