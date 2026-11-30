"""Readings for the B3 cluster tier (o57). Usage: python3 -I analyze-cluster.py <run1/cluster dir>
Applies the S4-A6 rules: rolled = every *.cq4 but the newest; a rolled > M sample is a violation only if the next
sample is also > M; mean totals over samples after the first deletion."""
import os, re, sys, statistics
C = sys.argv[1]
M = {'K1': 2147483648, 'K2': 1099511627776, 'K3': 1073741824, 'K4a': 2147483648, 'K4b': 2147483648}
GiB = 1 << 30
res = {}
for L in ['K1', 'K2', 'K3', 'K4a', 'K4b']:
    d = os.path.join(C, L)
    if not os.path.exists(os.path.join(d, 'stress-summary.txt')):
        continue
    m = M[L]
    rows = []
    for ln in open(os.path.join(d, 'fql.csv')):
        p = ln.strip().split(',')
        if p[0] == 'epoch_ms' or p[1] == 'NA':
            continue
        rows.append(dict(t=int(p[0]), ap=int(p[1]), al=int(p[2]), n=int(p[3]), new=int(p[4]), rolled=int(p[5]), meta=int(p[6])))
    t_dis = int(open(os.path.join(d, 't-disable.txt')).read())
    t_en = int(open(os.path.join(d, 't-enable.txt')).read())
    arch = open(os.path.join(d, 'archiver.log'), errors='replace').read().splitlines()
    rel = [int(re.search(r'rolled file size (\d+)', x).group(1)) for x in arch if 'rolled file size' in x]
    dels = [x for x in arch if 'Deleted chronicle store file' in x]
    delsz = [int(re.search(r'store file size: (\d+)', x).group(1)) for x in dels]
    counter = [int(re.search(r'bytes in store files: (\d+)', x).group(1)) for x in dels]
    first_del_ts = None
    if dels:
        # archiver.log timestamps are UTC ISO; convert to epoch ms
        import datetime
        ts = re.search(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d),(\d{3})', dels[0])
        dt = datetime.datetime.strptime(ts.group(1), '%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc)
        first_del_ts = int(dt.timestamp() * 1000) + int(ts.group(2))
    act = [r for r in rows if r['t'] <= t_dis]
    viol = 0
    for i in range(len(rows) - 1):
        if rows[i]['rolled'] > m and rows[i + 1]['rolled'] > m:
            viol += 1
    over_once = sum(r['rolled'] > m for r in rows)
    tot_over = sum(r['ap'] > m + r['new'] + r['meta'] for r in rows)
    post = [r for r in act if first_del_ts and r['t'] >= first_del_ts]
    ss = open(os.path.join(d, 'stress-summary.txt'), errors='replace').read()
    oprate = re.search(r'Op rate\s*:\s*([\d,]+)', ss)
    errs = re.search(r'Total errors\s*:\s*([\d,]+)', ss)
    print(f"{L}: M={m} ({m/GiB:.3f} GiB) samples={len(rows)} active={len(act)} op_rate={oprate.group(1) if oprate else '?'} errors={errs.group(1) if errs else '?'}")
    print(f"   releases={len(rel)} release_sizes={sorted(set(rel))} deletions={len(dels)} deleted_sizes(min/max)={(min(delsz), max(delsz)) if delsz else None}")
    print(f"   counter after deletions={counter}")
    print(f"   max apparent={max(r['ap'] for r in rows)} ({max(r['ap'] for r in rows)/GiB:.3f} GiB) max allocated={max(r['al'] for r in rows)} max rolled={max(r['rolled'] for r in rows)} ({max(r['rolled'] for r in rows)/GiB:.3f} GiB) max newest={max(r['new'] for r in rows)} max cq4 count={max(r['n'] for r in rows)}")
    print(f"   samples rolled>M={over_once}, persisting (next also >M)={viol}, samples apparent > M+newest+meta={tot_over}")
    res[L] = dict(post=post, rows=rows, act=act, rel=rel, dels=dels, m=m)
    if post:
        print(f"   S4-A11: post rows={len(post)} mean apparent={statistics.mean(r['ap'] for r in post)} mean retained rolled count={statistics.mean(r['n']-1 for r in post):.3f}")
        print(f"   after first deletion: n={len(post)} mean apparent={statistics.mean(r['ap'] for r in post)/GiB:.3f} GiB mean rolled={statistics.mean(r['rolled'] for r in post)/GiB:.3f} GiB rolled-file count set={sorted(set(r['n']-1 for r in post))} max rolled={max(r['rolled'] for r in post)/GiB:.3f} GiB")
    fin = rows[-1]
    print(f"   final sample: apparent={fin['ap']} ({fin['ap']/GiB:.3f} GiB) cq4={fin['n']} rolled={fin['rolled']}")
    # apparent at minute marks after enable
    marks = []
    for k in range(1, 15):
        cand = [r for r in rows if r['t'] - t_en <= k * 60000]
        if cand:
            marks.append(f"{k}m:{cand[-1]['ap']/GiB:.2f}")
    print('   apparent GiB by minute after enable: ' + ' '.join(marks))

# S4-A6 (iii), (iv) with S4-A11
if 'K1' in res and 'K2' in res:
    k1max = max(r['ap'] for r in res['K1']['rows']); k2fin = res['K2']['rows'][-1]['ap']; k2max = max(r['ap'] for r in res['K2']['rows'])
    print(f"(iii) K2 final apparent={k2fin} max={k2max}; 2 x K1 max apparent={2*k1max}; K2 grows={k2fin >= 2*k1max}")
if 'K1' in res and 'K3' in res and res['K1']['post'] and res['K3']['post']:
    a1 = statistics.mean(r['ap'] for r in res['K1']['post']); a3 = statistics.mean(r['ap'] for r in res['K3']['post'])
    n1 = statistics.mean(r['n']-1 for r in res['K1']['post']); n3 = statistics.mean(r['n']-1 for r in res['K3']['post'])
    print(f"(iv) mean apparent after first deletion: K1={a1:.0f} K3={a3:.0f}; retained rolled count K1={n1:.3f} K3={n3:.3f}; follows={a3 < a1 and n3 < n1}")
# K4: old files (listed after K4a) that persist after K4b
def names(f):
    return [x.split()[-1] for x in open(f) if x.strip().endswith('.cq4')]
fa = os.path.join(C, 'K4a', 'ls-after.txt'); fb = os.path.join(C, 'K4b', 'ls-after.txt')
if os.path.exists(fa) and os.path.exists(fb):
    old = names(fa); after = names(fb)
    print(f"K4: old files after K4a={old}; after K4b={after}; old persisting={[x for x in old if x in after]}")
