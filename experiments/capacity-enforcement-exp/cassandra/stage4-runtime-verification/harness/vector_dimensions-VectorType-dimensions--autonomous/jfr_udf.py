import json,sys,collections
ev=json.load(open(sys.argv[1]))['recording']['events']
c=collections.Counter()
for e in ev:
    v=e['values']; st=v.get('stackTrace') or {'frames':[]}
    fr=[f['method']['type']['name']+'.'+f['method']['name'] for f in st['frames']]
    if any('VectorCodec$FixedLength.serialize' in f for f in fr):
        udf=[f for f in fr if '/udf/gen/' in f or 'udf.gen' in f]
        c[(v['allocationSize'], udf[0].split('.')[0][-40:] if udf else 'no-udf-frame', (v.get('eventThread') or {}).get('javaName','?')[:30])]+=1
for k,n in sorted(c.items()): print(k,n)
