#!/usr/bin/env python3
"""Stage-4 o11, pre-freeze: exact predictions from the pinned source (rel/2.6.7), no reading involved.
Simulates BufferedMutatorImpl.mutate/doFlush + QueueRowAccess (SKIP/END rows re-queued at the tail) + AsyncProcess.submit
row loop + SimpleRequestController checkers (TaskCount never binds without in-flight tasks; RequestHeapSize;
SubmittedSize; RequestRows), in the checker order of SimpleRequestController.newChecker (:213-222) and the code logic of
canTakeRow (:166-193). Inputs: h from HCalc (run1/hcalc.txt). The task-counter race (AsyncRequestFutureImpl.java:245-246)
is not simulated; its allowance is stated in A3/A6."""
from collections import deque
import json, sys

def round_(q, C, perReq, perRows, srv):
    """one AsyncProcess.submit(task, atLeastOne) over the queue q (list of row ids); returns dict"""
    remainder = len(q); heap = 0; reqheap = {}; reqrows = {}; isEnd = False
    inc = []; skip = 0; end = 0
    for _ in range(remainder):
        r = q.popleft(); s = srv(r); hr = H[r]
        if isEnd: code = 'END'
        else:
            code = 'INCLUDE'
            # TaskCountChecker: INCLUDE (no task in flight; regions/servers <= limits)
            cur = reqheap.get(s, 0)
            if not (cur == 0 or cur + hr <= perReq): code = 'SKIP'
            if heap >= C: code = 'END'; isEnd = True
            if code != 'END':
                cr = reqrows.get(s, 0)
                if not (cr == 0 or cr < perRows): code = 'SKIP'
        if code == 'INCLUDE':
            heap += hr; reqheap[s] = reqheap.get(s, 0) + hr; reqrows[s] = reqrows.get(s, 0) + 1; inc.append(r)
        elif code == 'SKIP':
            skip += 1; q.append(r)
        else:
            end += 1; q.append(r); break
    return {'rows': len(inc), 'heap': heap, 'perServer': dict(sorted(reqheap.items())), 'end': end, 'skip': skip}

def flush_all(q, C, perReq, perRows, srv, out):
    while q:
        out.append(round_(q, C, perReq, perRows, srv))

H = {}
def unit(C, perReq, perRows, h, n=3072):
    global H
    H = {i: h for i in range(n)}
    q = deque(range(n)); out = []
    srv = lambda r: 'sn' if r % 3 in (0, 1) else 'sn2'
    flush_all(q, C, perReq, perRows, srv, out)
    return out

def cluster(C, perReq, perRows, h, W, n=20000):
    """PE sequentialWrite: mutate one Put at a time, doFlush(false) while buffer > W, then close() = flush all; one region."""
    global H
    H = {i: h for i in range(n)}
    q = deque(); cur = 0; out = []
    srv = lambda r: 'rs'
    for i in range(n):
        q.append(i); cur += h
        while cur > W and q:
            rd = round_(q, C, perReq, perRows, srv); out.append(rd); cur -= rd['heap']
    flush_all(q, C, perReq, perRows, srv, out)
    return out

def summ(name, out, C):
    full = out[:-1]
    print("%s C=%d R=%d rows=%s heap=%s last=%s endTotal=%d skipTotal=%d" % (
        name, C, len(out), sorted(set(o['rows'] for o in full)) or '-', sorted(set(o['heap'] for o in full)) or '-',
        (out[-1]['rows'], out[-1]['heap'], out[-1]['end']), sum(o['end'] for o in out), sum(o['skip'] for o in out)))

if __name__ == '__main__':
    hu, hc = int(sys.argv[1]), int(sys.argv[2])
    MiB = 1 << 20; GiB = 1 << 30
    res = {}
    for name, C, pr, rows in [('U1', MiB, GiB, 1000000), ('U2', 4 * MiB, GiB, 1000000), ('U3', 16 * MiB, GiB, 1000000),
                              ('U4', GiB, GiB, 1000000), ('U5', 16 * MiB, 4 * MiB, 1000000), ('U6', 4 * MiB, 4 * MiB, 2048)]:
        o = unit(C, pr, rows, hu); summ(name, o, C); res[name] = o
        if name in ('U5', 'U6'):
            for k, x in enumerate(o): print("   %s round %d: %s" % (name, k, x))
    W = 64 * MiB
    for name, C, pr, rows in [('A', MiB, GiB, 1000000), ('B', 4 * MiB, GiB, 1000000), ('C', 16 * MiB, GiB, 1000000),
                              ('D', GiB, GiB, 1000000), ('F16', 16 * MiB, GiB, 1000000), ('F1G', GiB, GiB, 1000000)]:
        o = cluster(C, pr, rows, hc, W); summ(name, o, C); res[name] = o
    json.dump({k: [(x['rows'], x['heap'], x['end'], x['skip']) for x in v] for k, v in res.items()},
              open(sys.argv[3], 'w'))
