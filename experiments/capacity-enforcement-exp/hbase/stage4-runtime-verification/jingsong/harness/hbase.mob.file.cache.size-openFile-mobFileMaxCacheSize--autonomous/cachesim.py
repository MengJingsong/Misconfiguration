#!/usr/bin/env python3
"""Serial model of MobFileCache.openFile/evict (rel/2.6.7 MobFileCache.java:136-170, 204-235).
Prints predicted max size, final size, evicted files, evict() calls (= 'MobFileCache Statistics' log lines),
for S (cache size), ratio r, and a list of distinct-file misses (warm W then F measured)."""
import sys, json

def sim(S, n_misses, ratio=0.5, warm=0):
    if S <= 0:
        return dict(S=S, max=0, final=0, evicted=0, evict_calls=0, miss=0, base=0)
    m = {}  # name -> access count
    acc = 0; evicted = 0; calls = 0; mx = 0; base = None
    for i in range(n_misses):
        if i == warm:
            base = len(m)
        if len(m) > S:                       # MobFileCache.java:219
            calls += 1                        # evict() -> printStatistics() logs one INFO line
            files = sorted(m.items(), key=lambda kv: -kv[1])   # most recent first (CachedMobFile.compareTo)
            start = int(S * ratio)            # :150
            for name, _ in files[start:]:
                del m[name]; evicted += 1
        acc += 1
        m['f%d' % i] = acc                    # put + access
        mx = max(mx, len(m))
    if base is None:
        base = len(m)
    return dict(S=S, max=mx, final=len(m), evicted=evicted, evict_calls=calls, miss=n_misses, base=base)

if __name__ == '__main__':
    W = int(sys.argv[1]); F = int(sys.argv[2])
    for S in map(int, sys.argv[3:]):
        r = sim(S, W + F, warm=W)
        r['delta_cached'] = r['final'] - r['base']
        print(json.dumps(r))
