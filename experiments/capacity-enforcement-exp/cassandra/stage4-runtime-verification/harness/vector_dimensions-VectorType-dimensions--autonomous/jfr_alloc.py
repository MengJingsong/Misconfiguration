import json,sys,collections
ev=json.load(open(sys.argv[1]))['recording']['events']
c=collections.Counter(); big=collections.Counter(); tot=0
for e in ev:
    tot+=1
    st=e['values'].get('stackTrace') or {'frames':[]}
    fr=[f['method']['type']['name']+'.'+f['method']['name'] for f in st['frames']]
    sz=e['values']['allocationSize']
    if any('VectorCodec$FixedLength.serialize' in f for f in fr):
        c[sz]+=1
    elif sz>=1000000:
        big[(sz, fr[0] if fr else '?', fr[1] if len(fr)>1 else '')]+=1
print("total OutsideTLAB events", tot)
print("# VectorCodec$FixedLength.serialize allocations: size count")
for k,v in sorted(c.items()): print("SER", k, v)
print("# other allocations >= 1,000,000 B (size, top frames): count")
for k,v in sorted(big.items()): print("OTHER", k, v)
