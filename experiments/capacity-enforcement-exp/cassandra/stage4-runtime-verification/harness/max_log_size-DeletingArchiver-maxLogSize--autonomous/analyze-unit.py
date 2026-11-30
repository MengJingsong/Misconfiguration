"""Unit-tier (B2) readings for o57. Usage: python3 -I analyze-unit.py <run1/unit dir>
Rewritten 2026-11-25: S from S.txt; S4-A4 (i)-(iii) with the S4-A9 window (write-phase samples with
releases so far = seen-1-untracked >= floor(M/S)+1); S4-A3 for R<=C and R<=M; U1 summary lines."""
import glob, os, re, sys, statistics
U = sys.argv[1]
def grab(label, tag):
    out = []
    for f in sorted(glob.glob(os.path.join(U, label, '*.log'))):
        for l in open(f, errors='replace'):
            i = l.find(tag)
            if i >= 0:
                out.append(l[i:].strip())
    return out
print('== U1')
for l in grab('u1', 'U1END,'):
    print(' ', l)
for M in (1048575, 5242880, 11010048, 104857600):
    rows = [l.split(',') for l in grab('u1', 'U1,%d,' % M)]
    if rows:
        last = rows[-1]
        print(f'  M={M}: steps={len(rows)} C_20={last[3]} D_20={last[4]} kept={last[5]} expected={last[6]} {last[8]}')
        ck = [int(r[3]) for r in rows]
        print(f'    C_k sequence: {ck}')
S = int(open(os.path.join(U, 'S.txt')).read().split('=')[1])
print('== U2, S =', S)
for m in ['u2_calibrate', 'u2_half', 'u2_1_5', 'u2_3_5']:
    rows = []
    for l in grab(m, 'U2S,'):
        p = l.split(',')
        if p[1] == 'label':
            continue
        kv = dict(x.split('=') for x in p[12:] if '=' in x)
        rows.append(dict(M=int(p[2]), t=int(p[3]), C=int(p[4]), R=int(p[5]), A=int(p[6]), n=int(p[7]), fifo=int(p[8]),
                         untr=int(p[9]), rtr=int(p[10]), ph=p[11], seen=int(kv['seen'])))
    if not rows:
        print(m, 'no samples'); continue
    M = rows[0]['M']
    k = M // S
    w = [r for r in rows if r['ph'] == 'write']
    for r in w:
        r['rel'] = r['seen'] - 1 - r['untr']
    post = [r for r in w if r['rel'] >= k + 1] if M < (1 << 40) else []
    allt = [r for r in rows if r['untr'] == 0]
    print(f"{m}: M={M} floor(M/S)={k} samples={len(rows)} write={len(w)} post={len(post)} maxReleasesSeen={max(r['rel'] for r in w)}")
    print(f"   (i) C>M samples={sum(r['C'] > M for r in rows)} maxC={max(r['C'] for r in rows)}")
    if post:
        mf = statistics.mean(r['fifo'] for r in post)
        print(f"   (ii) mean tracked rolled files over post={mf:.3f} (target {k} +/- 0.5) set={sorted(set(r['fifo'] for r in post))} pass={abs(mf-k) <= 0.5}")
        print(f"   C over post: set={sorted(set(r['C'] for r in post))}")
    print(f"   S4-A3: all-tracked samples={len(allt)} R>C={sum(r['R'] > r['C'] for r in allt)} R>M={sum(r['R'] > M for r in allt)} maxR_alltracked={max((r['R'] for r in allt), default=None)}")
    print(f"   samples with untracked rolled file={sum(r['untr'] > 0 for r in rows)} maxUntracked={max(r['untr'] for r in rows)} maxR={max(r['R'] for r in rows)} maxA={max(r['A'] for r in w)}")
    print(f"   final sample: C={rows[-1]['C']} R={rows[-1]['R']} cq4={rows[-1]['n']} fifo={rows[-1]['fifo']}")
    for l in grab(m, 'U2END,'):
        print('  ', l[:400])
    rel = [int(x) for x in re.findall(r'rolled file size (\d+)', '\n'.join(grab(m, 'rolled file size')))]
    dels = grab(m, 'Deleted chronicle store file')
    fails = grab(m, 'Failed to delete')
    print(f"   DEBUG releases={len(rel)} distinct lengths={sorted(set(rel))} deletions={len(dels)} delete failures={len(fails)}")
# du.csv
du = os.path.join(U, 'du.csv')
if os.path.exists(du):
    mx = {}
    for l in open(du):
        p = l.strip().split(',')
        if len(p) < 4: continue
        a, b = mx.get(p[1], (0, 0))
        mx[p[1]] = (max(a, int(p[2])), max(b, int(p[3])))
    print('== du max (apparent, allocated):', mx)
