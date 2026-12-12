import sys; sys.path.insert(0,'/users/jason92/a18/prototype/derive')
import yamlmini
d=yamlmini.load(open(sys.argv[1]).read())
n=int(sys.argv[2]) if len(sys.argv)>2 else 15
print(d['dump_top_n_holders'], d['dump_array_fingerprints'])
for c in d['thrower_chains']: print('CHAIN',c)
print('npoints',len(d['points']))
for p in d['points'][:n]: print(p['rank'],p['score'],p['site'].split('/')[-1],p['method'],p['alloc_kind'],p['size_flag'],repr(p['size_expr'])[:40],'|',p['code'][:70],'|',p['ranking'], 'REL:', 'phantom' if p['release'].get('phantom') else [c['site'].split('/')[-1]+':'+c['kind'] for c in p['release']['candidates'][:2]])
for t in d['thrower']: print('THROWER',t.get('site','').split('/')[-1],t.get('allocation'),t.get('size_flag'),t.get('code'))
e=d['existing_points']
print('counters',len(e['simple_counters']),'peritem',len(e['breaker_per_item_checks']))
for c in e['simple_counters'][:6]: print('  C',c['site'].split('/')[-1],c['kind'],c['code'][:90])
for c in e['breaker_per_item_checks'][:4]: print('  P',c['site'].split('/')[-1],c['code'][:90])
print('drops',d['allowlist_drops'])
