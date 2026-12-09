#!/usr/bin/env python3
"""Order 57 cluster tier: live-heap sampler of the HMaster during the alter workload (measure-lib live_heap,
finalize=False: one full GC + class histogram per sample). Usage: sampler.py PID OUT STOPFILE INTERVAL_S
Writes one JSON object per line: epoch, seconds, live_bytes (histogram Total) and KeyValue instances; a failed
sample is written as {"epoch":..., "error":...} (NA)."""
import json, os, sys, time
sys.path.insert(0, '/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib')
import jvm
pid, out, stop, iv = int(sys.argv[1]), sys.argv[2], sys.argv[3], float(sys.argv[4])
CL = ('org.apache.hadoop.hbase.KeyValue',)
with open(out, 'a') as f:
    while not os.path.exists(stop):
        t0 = time.time()
        try:
            r = jvm.live_heap(pid, CL, 0, finalize=False)
            f.write(json.dumps({'epoch': r['epoch'], 'seconds': r['seconds'], 'live_bytes': r['live_bytes'],
                                'kv': r['classes'][CL[0]]['instances']}) + '\n')
        except Exception as e:  # NA sample
            f.write(json.dumps({'epoch': round(t0, 3), 'error': str(e)[:200]}) + '\n')
        f.flush()
        time.sleep(max(0.0, iv - (time.time() - t0)))
