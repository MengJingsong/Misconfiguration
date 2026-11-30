#!/usr/bin/env python3
# Unit-tier readings from run1/unit/<run>/ (out.txt, histo.txt, gc.log, datadb-count.txt). Usage: analyze-unit.py <run1/unit>
import os, re, sys, glob
D = sys.argv[1]
def runs():
    for d in sorted(glob.glob(os.path.join(D, 'c509*'))):
        yield os.path.basename(d), d
res = {}
for name, d in runs():
    out = open(os.path.join(d, 'out.txt')).read()
    m = re.match(r'(c509(?:-unbounded)?)-S(\d+)-(stall|free)', name); copy, S, mode = m.group(1), int(m.group(2)), m.group(3)
    base = float(re.search(r'^BASE heapMiB=([\d.]+)', out, re.M).group(1))
    maxb = int(re.search(r'maxBytes=(\d+)', out).group(1))
    state = (re.search(r'^STATE (\S+)', out, re.M) or [None, None])[1]
    result = re.search(r'^RESULT accepted=(\d+) produced=(\d+)', out, re.M)
    ex = re.search(r'^exit=(\d+)', out, re.M)
    hist = [int(l.split()[1]) for l in open(os.path.join(d, 'histo.txt')) if 'Buffer' in l]
    dd = open(os.path.join(d, 'datadb-count.txt')).read().split()
    r = dict(copy=copy, S=S, mode=mode, base=base, maxBytes=maxb, state=state, buffers=hist,
             result=result.groups() if result else None, exit=ex.group(1) if ex else None, datadb=dd[0], datamb=dd[1] if len(dd) > 1 else None)
    if mode == 'stall':
        hold = re.findall(r'^HOLD t=(\d+)s accepted=(\d+) currentSize=(\d+) produced=(\d+) inPut=(\w+) heapDeltaMiB=([-\d.]+)', out, re.M)
        r['hold'] = hold
        acc = {h[1] for h in hold}; cs = {h[2] for h in hold}; pr = {h[3] for h in hold}; ip = {h[4] for h in hold}
        hd = [float(h[5]) for h in hold]
        r.update(acc=sorted(acc), cs=sorted(cs), produced=sorted(pr), inPut=sorted(ip), hd_min=min(hd), hd_max=max(hd),
                 hd_mean=sum(hd)/len(hd), flat_pct=100*(max(hd)-min(hd))/(sum(hd)/len(hd)) if sum(hd) else None,
                 k=(sum(hd)/len(hd))/(2*S))
    else:
        fr = re.findall(r'^FREE t=([\d.]+)s accepted=(\d+) currentSize=(\d+) produced=(\d+) inPut=(\w+) heapUsedMiB=([\d.]+)', out, re.M)
        r['nfree'] = len(fr); r['free_inPut_true'] = sum(1 for f in fr if f[4] == 'true')
        r['free_last_accepted'] = fr[-1][1] if fr else None
        gc = open(os.path.join(d, 'gc.log')).read()
        full = [int(x) for x in re.findall(r'Pause Full \(Heap Inspection Initiated GC\) \d+M->(\d+)M', gc)]
        r['nfull'] = len(full); r['full_after_max'] = max(full) if full else None
        r['peak_delta'] = (max(full) - base) if full else None
    res[name] = r
for n, r in res.items():
    print('==', n)
    for k, v in r.items():
        if k != 'hold': print(f'  {k}: {v}')
# relations (stock stall)
st = {r['S']: r for r in res.values() if r['copy'] == 'c509' and r['mode'] == 'stall'}
if all(s in st for s in (4, 16, 64)):
    print('RATIO hd(64)/hd(16) = %.3f   hd(16)/hd(4) = %.3f' % (st[64]['hd_mean']/st[16]['hd_mean'], st[16]['hd_mean']/st[4]['hd_mean']))
    print('K ' + '  '.join('S=%d k=%.3f' % (s, st[s]['k']) for s in (4, 16, 64)))
    for s in (4, 16, 64):
        fr = res.get(f'c509-S{s}-free')
        if fr and fr['peak_delta'] is not None:
            print('FREE S=%d peak_delta=%d MiB bound 2*S*k*1.1=%.1f MiB  -> %s' % (s, fr['peak_delta'], 2*s*st[s]['k']*1.1, fr['peak_delta'] <= 2*s*st[s]['k']*1.1))
ub = res.get('c509-unbounded-S16-stall')
if ub and 16 in st:
    print('UNBOUNDED/STOCK S=16 stall heapDelta ratio = %.3f' % (ub['hd_mean']/st[16]['hd_mean']))
