import sys,re,glob,os,collections
L=sys.argv[1]  # local copy of node logs dir
log=open(os.path.join(L,'cluster.log')).read()
rec=collections.defaultdict(dict)
for m in re.finditer(r'RECORD (\S+) ks=(\S+) count=(\S*) live=(\S*) total=(\S*) du=(\S*)',log):
    rec[m.group(2)][m.group(1)]=dict(count=m.group(3),live=m.group(4),du=m.group(6))
def rows(path,multi=False):
    out=[]
    for l in open(path):
        f=l.strip().split(',')
        if multi:
            if len(f)!=6: continue
            ts,ks,c,lv,du,p=f
        else:
            if len(f)!=5: continue
            ts,c,lv,du,p=f; ks=None
        try: out.append((int(ts),ks,int(c),int(lv),int(du or 0),p))
        except ValueError: pass
    return out
MiB=1048576
print('== Phase A/B (per keyspace)')
for ks in ['ucs_l4','ucs_t4','ucs_t8','ucs_t16']:
    t={'ucs_l4':2,'ucs_t4':4,'ucs_t8':8,'ucs_t16':16}[ks]
    r=rec.get(ks,{}); S=int(r.get('A-first-flush(S)',{}).get('live',0) or 0)
    fa=os.path.join(L,'samples-%s-A.csv'%ks)
    if not os.path.exists(fa): continue
    a=rows(fa)
    if not a: continue
    pc=max(x[2] for x in a); pl=max(x[3] for x in a); pd=max(x[4] for x in a)
    iv=[a[i+1][0]-a[i][0] for i in range(len(a)-1)]
    print(f"{ks} t={t} S={S} ({S/MiB:.2f} MiB) samples={len(a)} interval med={sorted(iv)[len(iv)//2] if iv else '-'}s")
    print(f"  A peak count={pc} (t-1={t-1})  peak live={pl} ({pl/MiB:.1f} MiB, {pl/S if S else 0:.2f} S; (t-1)S={(t-1)*S/MiB:.1f} MiB)  peak du={pd/MiB:.1f} MiB")
    print(f"  A end: {r.get('A-end')}")
    lv=os.path.join(L,'levels-%s-A.txt'%ks)
    if os.path.exists(lv):
        mx=collections.defaultdict(lambda:(0,0))
        for l in open(lv):
            m=re.search(r'Level (\d+) sstables (\d+) max overlap (\d+)',l)
            if m: i,s,o=map(int,m.groups()); mx[i]=(max(mx[i][0],s),max(mx[i][1],o))
        print('  A debug max per level (sstables, maxOverlap):',dict(mx))
    fb=os.path.join(L,'samples-%s-B.csv'%ks)
    print(f"  B quiescent: {r.get('B-quiescent')}  after compact: {r.get('B-after-compact')}")
    for k in ('B-quiescent','B-after-compact'):
        if k in r and S: print(f"    {k}: live/S={int(r[k]['live'])/S:.2f}")
print('== Phase C')
for ks in ['ucs_l4_u','ucs_t4_u','ucs_t8_u','ucs_t16_u']:
    r=rec.get(ks,{})
    if not r: continue
    S=int(r.get('C-first-flush(S)',{}).get('live',0) or 0)
    print(ks, {k:(v['count'],v['live'],v['du']) for k,v in r.items()}, 'S=',S)
fc=os.path.join(L,'samples-C.csv')
if os.path.exists(fc):
    c=rows(fc,True); pk=collections.defaultdict(lambda:[0,0])
    for x in c: pk[x[1]][0]=max(pk[x[1]][0],x[2]); pk[x[1]][1]=max(pk[x[1]][1],x[3])
    print('  C peak (count, live):',dict(pk))
for ph in ('C-quiescent','C-after-compact'):
    v=[int(rec[k][ph]['live']) for k in ['ucs_l4_u','ucs_t4_u','ucs_t8_u','ucs_t16_u'] if ph in rec.get(k,{})]
    if v: print(f"  {ph}: live MiB {[round(x/MiB,1) for x in v]} spread (max-min)/mean={(max(v)-min(v))/(sum(v)/len(v)):.3f}")
