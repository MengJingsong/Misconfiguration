#!/usr/bin/env python3
# OOM-exp hbase:B3 per-run readings (stdlib only; python3 -I summ.py <run dir>).
# U: jstat (OU/EU), gc-victim.log (old gen and heap before/after each GC, STW), /proc VmRSS/VmSwap.
# K: JMX IPC bean (receivedBytes, queueSize, RequestSize_max, numOpenConnections, exceptions).
# Service: probe; attacker log; endpoint times relative to the latch (t = 0).
import glob, json, os, re, sys, datetime

R = sys.argv[1]
def rd(p):
    try: return open(p, errors='replace').read().splitlines()
    except Exception: return []

att = rd(R + '/out/attacker.txt')
latch = next((int(l.split()[0]) for l in att if ' LATCH ' in l), None)
first = next((int(l.split()[0]) for l in att if ' FIRST ' in l), None)
summ = next((l for l in att if ' SUMMARY ' in l), '')
replies = [l for l in att if ' REPLY ' in l]
resets = [l for l in att if ' EOF ' in l or ' RESET ' in l]
runlog = rd(R + '/run.log')
vexit = next((int(l.split()[0]) for l in runlog if 'VICTIM-EXIT' in l), None)
res = ' '.join(rd(R + '/RESULT'))
end = vexit or (int(replies[-1].split()[0]) if replies else None) or latch
rel = lambda t: (t - latch) / 1000.0 if (t and latch) else None
print('RUN', os.path.basename(R), '|', res)
print('attacker: latch=%s first_frame=+%.3fs %s' % (latch, rel(first) or 0, summ.split('SUMMARY', 1)[-1].strip()))
if replies:
    print('  replies: first +%.2fs, last +%.2fs, n=%d' % (rel(int(replies[0].split()[0])), rel(int(replies[-1].split()[0])), len(replies)))
    cls = {}
    for l in replies:
        m = re.search(r'(OK|EXC \S+)', l); cls[m.group(1)] = cls.get(m.group(1), 0) + 1
    print('  reply classes:', cls)
if resets: print('  resets/EOF: n=%d first +%.2fs' % (len(resets), rel(int(resets[0].split()[0]))))
if vexit: print('victim exit (kill -0 fails) at +%.2fs' % rel(vexit))

# jstat
js = [l.split() for l in rd(R + '/samples/jstat.txt')]
hdr = next((x for x in js if 'OU' in x), None)
if hdr:
    i_ou, i_eu, i_oc, i_fgc, i_ygc = hdr.index('OU'), hdr.index('EU'), hdr.index('OC'), hdr.index('FGC'), hdr.index('YGC')
    rows = [x for x in js if len(x) == len(hdr) and x[1][0].isdigit()]
    def f(x, i): return float(x[i])
    pre = [x for x in rows if latch and int(x[0]) < latch]
    win = [x for x in rows if latch and int(x[0]) >= latch]
    if pre:
        b = pre[-1]
        print('jstat before latch: OU=%.1f MiB EU=%.1f MiB OC=%.1f MiB' % (f(b, i_ou) / 1024, f(b, i_eu) / 1024, f(b, i_oc) / 1024))
    if win:
        mo = max(win, key=lambda x: f(x, i_ou)); mt = max(win, key=lambda x: f(x, i_ou) + f(x, i_eu))
        print('jstat window: peak OU=%.1f MiB at +%.1fs (OC %.1f MiB); peak OU+EU=%.1f MiB at +%.1fs; FGC %s->%s YGC %s->%s; samples=%d' % (
            f(mo, i_ou) / 1024, rel(int(mo[0])), f(mo, i_oc) / 1024, (f(mt, i_ou) + f(mt, i_eu)) / 1024, rel(int(mt[0])),
            win[0][i_fgc], win[-1][i_fgc], win[0][i_ygc], win[-1][i_ygc], len(win)))
        last = win[-1]
        print('jstat last sample: +%.1fs OU=%.1f MiB EU=%.1f MiB' % (rel(int(last[0])), f(last, i_ou) / 1024, f(last, i_eu) / 1024))

# proc
pr = rd(R + '/samples/proc.txt')
rss = [(int(l.split()[0]), int(l.split()[2])) for l in pr if 'VmRSS:' in l]
swp = [int(l.split()[5]) for l in pr if 'VmSwap:' in l and len(l.split()) > 5]
if rss:
    print('VmRSS: before %.0f MiB, peak %.0f MiB; VmSwap max %d kB' % (
        [r for t, r in rss if latch and t < latch][-1] / 1024 if latch and any(t < latch for t, r in rss) else 0,
        max(r for t, r in rss) / 1024, max(swp) if swp else -1))

# JMX
jm = []
for l in rd(R + '/samples/jmx.txt'):
    t, _, j = l.partition(' ')
    try:
        b = json.loads(j)['beans'][0]; jm.append((int(t), b))
    except Exception:
        pass
if jm and latch:
    pre = [b for t, b in jm if t < latch]; win = [b for t, b in jm if t >= latch]
    b0 = pre[-1] if pre else jm[0][1]
    if win:
        g = lambda k: max(b.get(k, 0) for b in win)
        print('JMX: receivedBytes +%d B; queueSize max %d; RequestSize_max %s; numOpenConnections max %d; exceptions %d->%d; nettyDirectMemoryUsage max %d; numCallsInGeneral/PriorityQueue max %d/%d' % (
            g('receivedBytes') - b0.get('receivedBytes', 0), g('queueSize'), g('RequestSize_max'), g('numOpenConnections'),
            b0.get('exceptions', 0), g('exceptions'), g('nettyDirectMemoryUsage'), g('numCallsInGeneralQueue'), g('numCallsInPriorityQueue')))

# GC log
vpid = next((l.split('pid=')[1].split()[0] for l in runlog if ' VICTIM ' in l), '')
gl = rd(R + '/logs/gc-victim-pid%s.log' % vpid) or rd(R + '/logs/gc-victim.log')
def gts(l):
    m = re.match(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3})([-+]\d{4})', l)
    if not m: return None
    d = datetime.datetime.strptime(m.group(1) + m.group(2), '%Y-%m-%dT%H:%M:%S.%f%z')
    return int(d.timestamp() * 1000)
old_peak = 0; heap_peak = 0; stw = []; fulls = 0; cmf = 0
for l in gl:
    t = gts(l)
    if t is None or (latch and t < latch): continue
    for m in re.finditer(r'CMS(?:-initial-mark)?: (\d+)K(?:->(\d+)K)?\((\d+)K\)', l):
        old_peak = max(old_peak, int(m.group(1)))
    for m in re.finditer(r'\] (\d+)K->(\d+)K\((\d+)K\)', l):
        heap_peak = max(heap_peak, int(m.group(1)))
    if 'Full GC' in l: fulls += 1
    if 'concurrent mode failure' in l: cmf += 1
    m = re.search(r'stopped: ([\d.]+) seconds', l)
    if m: stw.append((t, float(m.group(1))))
print('GC log window: peak old (CMS lines) %.1f MiB; peak heap before a GC %.1f MiB; Full GC %d; concurrent mode failure %d; max STW %.2fs; total STW %.1fs' % (
    old_peak / 1024, heap_peak / 1024, fulls, cmf, max([s for t, s in stw] or [0]), sum(s for t, s in stw)))
tail = [l for l in gl if 'Total time' not in l and 'concurrent-' not in l][-3:]
for l in tail: print('  gc tail:', l[:260])

# probe
pb = [l.split() for l in rd(R + '/out/probe.txt')]
ops = [(int(x[0]), x[1], int(x[2]), x[3]) for x in pb if len(x) >= 4 and x[1] in ('put', 'get')]
def stats(sel, name):
    if not sel: print('probe %s: none' % name); return
    ok = sum(1 for o in sel if o[3] == 'OK'); lat = sorted(o[2] for o in sel)
    cl = {}
    for o in sel:
        if o[3] != 'OK': cl[o[3]] = cl.get(o[3], 0) + 1
    print('probe %s: %d/%d OK, p50 %d ms, p99 %d ms, failures %s' % (name, ok, len(sel), lat[len(lat) // 2], lat[min(len(lat) - 1, int(len(lat) * 0.99))], cl))
if latch:
    stats([o for o in ops if latch - 30000 <= o[0] < latch], 'baseline 30 s')
    stats([o for o in ops if latch <= o[0] <= (end or latch)], 'attack (latch..exit/last reply)')
    stats([o for o in ops if o[0] > (end or latch)], 'after')
    ff = next((o for o in ops if o[0] >= latch and o[3] != 'OK'), None)
    if ff: print('probe first failure at +%.1fs: %s' % (rel(ff[0]), ff[3]))

# threadview
tv = rd(R + '/samples/threadview.txt')
if tv:
    mx = max(tv, key=lambda l: int(re.search(r'inflating=(\d+)', l).group(1)) if 'inflating=' in l else -1)
    print('threadview max:', mx[:400])
# endpoint excerpt
for l in rd(R + '/out/endpoint.txt')[:12]: print('  ep:', l[:300])
