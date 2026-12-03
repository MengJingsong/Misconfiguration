#!/usr/bin/env python3
# AM2 collection + B2e steps 4-5 checks + B2f comparison. Usage: unit-analyze.py <test log> <out dir>
import sys,re,collections
log,out=sys.argv[1],sys.argv[2]
msgs=[]
for line in open(log,errors='replace'):
    line=line.rstrip('\n')
    m=re.match(r'^INFO  \[main\] [0-9T:,\-]+ (.*)$',line)
    if m: msgs.append(m.group(1))
txt=''.join(msgs)
rows=['PROBE '+r.strip() for r in txt.split('PROBE ')[1:]]
# cut anything after the last field of each row
clean=[]
for r in rows:
    m=re.match(r'(PROBE arm=[AB].*?pickSize=\d+|PROBE arm=Q n=\d+ strategyPick=\w+ pickLevel=-?\d+ pickSize=\d+|PROBE arm=Q w=.*?pickSize=\d+)',r)
    clean.append(m.group(1) if m else 'UNPARSED '+r[:200])
open(out+'/probe.txt','w').write('\n'.join(clean)+'\n')
def kv(r): return dict(x.split('=',1) for x in r.split()[1:] if '=' in x)
A=[kv(r) for r in clean if r.startswith('PROBE arm=A')]
B=[kv(r) for r in clean if r.startswith('PROBE arm=B')]
QS=[kv(r) for r in clean if r.startswith('PROBE arm=Q n=')]
QL=[kv(r) for r in clean if r.startswith('PROBE arm=Q w=')]
print('rows: A',len(A),'B',len(B),'Qstrategy',len(QS),'Qlevel',len(QL),'unparsed',sum(r.startswith('UNPARSED') for r in clean))
# step 4: size independence
g=collections.defaultdict(set)
for a in A: g[(a['w'],a['mtc'],a['n'],a['level'])].add((a['t'],a['f'],a['count'],a['maxOverlap'],a['pick'],a['pickSize']))
diff=[k for k,v in g.items() if len(v)!=1]
print('step4 (w,mtc,n) groups',len(g),'size-dependent groups',len(diff), diff[:5])
# predictions
def pred_pick(w,n,mtc):
    t=2 if w<=0 else 2+w; f=2-w if w<0 else 2+w
    if n<t: return False,0
    fn=f  # all levels same w
    msc=max(f,mtc)
    if n<=f: return True,n
    if n<=f*fn or msc==f: return True,(n if n<=msc else msc)
    limit=min(msc,n); step=f; ps=f
    while True:
        ps=step; step*=fn
        if step>limit: break
    if w<0: ps*= limit//ps
    return True,ps
miss_ov=[a for a in A if int(a['maxOverlap'])!=int(a['n'])]
miss_lvl=[a for a in A if a['level']!='0']
miss_pick=[]
for a in A:
    p,ps=pred_pick(int(a['w']),int(a['n']),int(a['mtc']))
    if (a['pick']=='true')!=p or int(a['pickSize'])!=ps: miss_pick.append((a['w'],a['mtc'],a['size'],a['n'],a['pick'],a['pickSize'],p,ps))
print('A maxOverlap!=n',len(miss_ov),'A level!=0',len(miss_lvl),'A pick/pickSize vs code-derived prediction misses',len(miss_pick),miss_pick[:6])
for w in ['0','2','6','14','-8']:
    first={}
    for a in A:
        if a['w']==w and a['pick']=='true':
            k=(a['size'],a['mtc']); first.setdefault(k,(int(a['n']),a['levelBytes'],a['t']))
    print('A w',w,'first pick (size,mtc)->(n,levelBytes,t):',sorted(first.items()))
# B2f explicit pickSize list
for w,n in [('0','5'),('0','40'),('2','17'),('2','40'),('-8','40'),('6','40'),('14','40')]:
    print('A pickSize w',w,'n',n,sorted({(a['size'],a['mtc'],a['pickSize']) for a in A if a['w']==w and a['n']==n}))
print('B rows:'); [print('  ',{k:b[k] for k in ('w','t','n','level','count','levelBytes','maxOverlap','pick')}) for b in B]
print('Q strategy rows:'); [print('  ',q) for q in QS]
print('Q level rows (level,count,maxOverlap,t,pick) per n:')
for q in QL: print('   n',q['n'],'level',q['level'],'count',q['count'],'t',q['t'],'maxOverlap',q['maxOverlap'],'pick',q['pick'],'levelBytes',q['levelBytes'])
