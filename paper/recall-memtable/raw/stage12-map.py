"""Map every in-scope stage-1 row to its stage-2 unit and band."""
import csv, importlib.util, sys
R="/proj/misconfiguration-PG0/git-repos/Misconfiguration"
SP="/tmp/claude-20001/-proj-misconfiguration-PG0-git-repos-Misconfiguration/793cdcd5-7e6d-5dc6-afbb-c672925a49bc/scratchpad"
P="src/java/org/apache/cassandra/"
files=set(P+l.strip() for l in open(SP+"/files.txt"))
def inscope(path,line):
    if path not in files: return False
    if path.endswith("db/ColumnFamilyStore.java"): return 996<=int(line)<=1444
    return True
res=R+"/codeql-queries/results/cassandra/"
bands={r['uid']:r for r in csv.DictReader(open(R+"/experiments/capacity-enforcement-exp/cassandra/stage2-ai-preprocessing/bands.csv"))}
out=[]
# narrowed rows
seen={}
for r in csv.DictReader(open(res+"NarrowedIfStatements.csv")):
    k=(r['path'],r['line']); seen[k]=seen.get(k,0)+1
    uid="%s:%s#%d"%(r['path'],r['line'],seen[k])
    if inscope(r['path'],r['line']):
        out.append(dict(query='Narrowed',path=r['path'][len(P):],line=r['line'],method=r['method'],cmp=f"{r['lhs']} {r['op']} {r['rhs']}",unit=uid))
for r in csv.DictReader(open(res+"HelperGuardedIfStatements.csv")):
    if inscope(r['path'],r['line']):
        out.append(dict(query='HelperGuarded',path=r['path'][len(P):],line=r['line'],method=r['method'],cmp=f"{r['helper']}@{r['helperLine']}: {r['lhs']} {r['op']} {r['rhs']}",unit="helper:"+r['helper']))
# enforcement: replicate dedupe
spec=importlib.util.spec_from_file_location("m",R+"/codeql-queries/scripts/make-stage2-batches.py")
m=importlib.util.module_from_spec(spec); sys.argv=['x']; spec.loader.exec_module(m)
enf=list(csv.DictReader(open(res+"EnforcementPlaces.csv")))
def rank(r):
    p=r['pattern']; return m.CONTEXT_ORDER.index(p.split('/',1)[1]) if p.startswith('comparison/') else 0
prim={}
for r in enf:
    if r['pattern'].startswith('verdict-'):
        if inscope(r['path'],r['line']):
            mm=r['detail'].split(' ')[0]
            out.append(dict(query='Enforcement-verdict',path=r['path'][len(P):],line=r['line'],method=r['method'],cmp=r['pattern']+' '+r['detail'],unit='E:verdict:'+mm))
        continue
    key=(r['path'],int(r['line']),r['pattern'].split('/')[0],r['lhs'],r['op'],r['rhs'],'' if r['pattern'].startswith('comparison/') else r['detail'])
    if key not in prim or rank(r)<rank(prim[key]): prim[key]=r
rows=sorted(prim.values(),key=lambda r:(r['path'],int(r['line']),r['pattern'],r['lhs'],r['op'],r['rhs'],r['detail']))
seen={}
for r in rows:
    k=(r['path'],r['line']); seen[k]=seen.get(k,0)+1
    if inscope(r['path'],r['line']):
        out.append(dict(query='Enforcement',path=r['path'][len(P):],line=r['line'],method=r['method'],cmp=(r['pattern']+' '+r['detail']).strip()+' | '+' '.join(x for x in (r['lhs'],r['op'],r['rhs']) if x),unit='E:%s:%s#%d'%(r['path'],r['line'],seen[k])))
cap=sorted(csv.DictReader(open(res+"CapacitySetPlaces.csv")),key=lambda r:(r['path'],int(r['line']),r['pattern'],r['detail'],r['target'],r['value']))
seen={}
for r in cap:
    k=(r['path'],r['line']); seen[k]=seen.get(k,0)+1
    if inscope(r['path'],r['line']):
        out.append(dict(query='CapacitySet',path=r['path'][len(P):],line=r['line'],method=r['method'],cmp=f"{r['pattern']} {r['detail']} {r['target']}={r['value']}",unit='C:%s:%s#%d'%(r['path'],r['line'],seen[k])))
missing=0
for o in out:
    b=bands.get(o['unit'])
    o['band']=b['band'] if b else 'NONE'; o['band_reason']=b['reason'] if b else ''
    if not b: missing+=1
w=csv.DictWriter(open(SP+"/match/stage12-rows.csv","w"),fieldnames=list(out[0].keys())); w.writeheader(); w.writerows(out)
from collections import Counter
print(len(out),"rows; missing band",missing)
print(Counter((o['query'],o['band']) for o in out))
units={o['unit']:o['band'] for o in out}
print(len(units),"units", Counter(units.values()))
