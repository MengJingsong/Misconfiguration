#!/usr/bin/env python3
"""Order 68 (A3/A7, 2026-12-10): exact model of ChunkCreator.MemStoreChunkPool, used to state the frozen predictions.
Traced from rel/2.6.7 ChunkCreator.java:
  getChunk (360-377): reuse an idle chunk from reclaimedChunks; else create a pool chunk iff chunkCount < maxCount
    (chunkCount += 1, never decremented); else null -> on-demand chunk (191-203). Every chunk goes into chunkIdMap (267).
  putbackChunks (391-398, 594-622): a pool chunk is queued iff maxCount - queue > 0, else removed from chunkIdMap;
    an on-demand chunk is removed.
  onHeapMemoryTune (436-458): newMaxCount > maxCount -> maxCount = newMaxCount (line 444, nothing allocated);
    smaller -> maxCount = newMaxCount and the queue is polled down to newMaxCount; the polled chunks are NOT removed
    from chunkIdMap (leaked: live, never reused).
State: maxCount m, created c, queue q, pool chunks in use up, leaked L, pool chunks dropped d, on-demand in use uo.
mapped (= live chunk objects held by ChunkCreator or users) = c - d + uo."""


class Pool:
    def __init__(self, m, pool=True):
        self.pool = pool
        self.m, self.c, self.q, self.up, self.L, self.d, self.uo = (m if pool else 0), 0, 0, 0, 0, 0, 0

    def take(self, n):
        """returns (fromPool, created_now, onDemand) and a handle (pool_taken, od_taken)"""
        if not self.pool:
            self.uo += n
            return (0, 0, n), (0, n)
        r = min(self.q, n)
        self.q -= r
        new = min(n - r, max(0, self.m - self.c))
        self.c += new
        od = n - r - new
        self.up += r + new
        self.uo += od
        return (r + new, new, od), (r + new, od)

    def putback(self, h):
        kp, ko = h
        for _ in range(kp):
            if self.m - self.q > 0:
                self.q += 1
            else:
                self.d += 1
        self.up -= kp
        self.uo -= ko

    def tune(self, newm):
        if not self.pool:
            return
        if newm < self.m:
            self.m = newm
            while self.q > newm:
                self.q -= 1
                self.L += 1
        else:
            self.m = newm

    def mapped(self):
        return self.c - self.d + self.uo

    def snap(self):
        return dict(maxCount=self.m, created=self.c, poolSize=self.q, mapped=self.mapped(), leaked=self.L)


def unit_arm(P, D=400):
    """B2c sequence; P in {0, 0.25, 0.5, 1.0}; maxCounts from caps.py (64/128/32 x 4P)."""
    m0, mu, md = int(256 * P), int(512 * P), int(128 * P)
    p = Pool(m0, pool=P > 0)
    rows = {}
    rows['U0-init'] = dict(p.snap(), fromPool=0, held=0)

    def cycle(tag):
        (fp, _, od), h = p.take(D)
        rows[tag + '-loaded'] = dict(p.snap(), fromPool=fp, held=D)
        p.putback(h)
        rows[tag + '-flushed'] = dict(p.snap(), fromPool=0, held=0)
    cycle('U1')
    p.tune(mu); rows['U2-tuneUp'] = dict(p.snap(), fromPool=0, held=0)
    cycle('U3')
    p.tune(md); rows['U4-tuneDown'] = dict(p.snap(), fromPool=0, held=0)
    p.tune(mu); rows['U5a-tuneUpAgain'] = dict(p.snap(), fromPool=0, held=0)
    cycle('U5')
    return rows


def cluster_arm(P, n0, n1, U, S=3, W=11):
    """A7 sequence for one boot: S system-store chunks taken at start and kept (active segments), warm-up W chunks
    taken and flushed, rounds A, C, E of U chunks; tunes up (n1), down (n0), up (n1). Returns reading -> mapped and
    per-round on-demand counts."""
    p = Pool(n0, pool=P > 0)
    out = {}
    p.take(S)
    _, h = p.take(W); p.putback(h)
    out['B'] = p.snap()
    od = {}
    for rnd, after in (('A', [('T1', n1)]), ('C', [('T2', n0), ('T3', n1)]), ('E', [])):
        (fp, new, o), h = p.take(U)
        od[rnd] = o
        out['L' + rnd] = p.snap()
        p.putback(h)
        out['F' + rnd] = p.snap()
        for name, m in after:
            p.tune(m)
            out[name] = p.snap()
    return out, od


if __name__ == '__main__':
    import json, sys
    for P in (0.0, 0.25, 0.5, 1.0):
        for k, v in unit_arm(P).items():
            print('unit', P, k, v)
    caps = {0.0: (0, 0), 0.1: (44, 79), 0.25: (110, 198), 0.5: (220, 397), 1.0: (441, 794)}
    U = int(sys.argv[1]) if len(sys.argv) > 1 else 251
    for P, (n0, n1) in caps.items():
        out, od = cluster_arm(P, n0, n1, U)
        print('cluster P=%s n0=%d n1=%d onDemand=%s' % (P, n0, n1, od))
        for k, v in out.items():
            print('   ', k, v)
