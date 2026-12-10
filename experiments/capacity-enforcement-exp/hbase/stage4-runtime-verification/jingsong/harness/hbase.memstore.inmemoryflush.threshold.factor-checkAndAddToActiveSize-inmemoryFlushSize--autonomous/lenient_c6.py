#!/usr/bin/env python3
"""Order 71, LENIENT reading (written 2026-12-10 AFTER run 1's readings; owner call 1; the frozen analyze_cluster.py
output is kept and reported beside it). Only change: the store total of a table is the sum of memStoreSize over ALL
of the table's regions in the /jmx reading (t_pc split into two daughters near the end of its load, at
IncreasingToUpperBoundRegionSplitPolicy initialSize = 2 x MEMSTORE_FLUSHSIZE = 33,554,432 B), instead of the one
region listed right after create. Also prints the t_pc data-size accounting check and its MemStoreFlusher flushes.
Usage: lenient_c6.py <cluster phase dir> [--n 50000]"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze_cluster as A

def memstore_all(d, label, table, enc):
    p = os.path.join(d, 'jmx-regions-%s.json' % label)
    try:
        j = json.load(open(p))
    except Exception:
        return None
    tot, k = 0, 0
    for b in j.get('beans', []):
        for key, v in b.items():
            if re.fullmatch(r'Namespace_default_table_%s_region_[0-9a-f]+_metric_memStoreSize' % re.escape(table), key):
                tot += int(v); k += 1
                print('LENIENT region key %s = %s' % (key, v))
    return tot if k else None

A.memstore = memstore_all
d = sys.argv[1]
marks, log = A.load(d)
enc = A.enc_of(d, 't_pc')
w = A.window(log, marks, 'created-t_pc', 'jmx-t_pc') or []
fl = [x for x in w if 'Finished flush of' in x and enc in x]
for x in fl:
    m = re.search(r'\[([^\]]+)\].*Finished flush of dataSize ~[^/]+/(\d+)', x)
    print('LENIENT t_pc flush thread=%s dataSize=%s' % (m.group(1), m.group(2)))
print('LENIENT t_pc MemStoreFlusher flushes (flush-size cap) = %d' % sum(1 for x in fl if 'MemStoreFlusher' in x))
A.main()
