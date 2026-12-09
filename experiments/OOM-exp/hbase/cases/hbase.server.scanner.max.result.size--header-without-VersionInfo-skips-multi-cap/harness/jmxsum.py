#!/usr/bin/env python3
# Print the 1-s samples of a run (jmx.jsonl) relative to T_MULTI: t(s), RSS MiB, nettyDirectMemoryUsage MiB,
# JDK direct MiB, heap used MiB, sentBytes MiB, active handlers, multiResponseTooLarge. Usage: jmxsum.py <run dir> [from] [to]
import json, sys, re
d = sys.argv[1]; lo = float(sys.argv[2]) if len(sys.argv) > 2 else -1e9; hi = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
tm = int(re.search(r'T_MULTI=(\d+)', open(d + '/run.log').read()).group(1))
M = lambda x: None if x is None else round(x / 2**20, 1)
print("t_s rss_MiB nettyDM_MiB jdkDirect_MiB heapUsed_MiB sent_MiB handlers mrtl")
for l in open(d + '/jmx.jsonl'):
    r = json.loads(l); t = (r['t'] - tm) / 1000
    if t < lo or t > hi: continue
    i = r.get('ipc', {}); dd = r.get('direct', {}); h = r.get('heap', {})
    print(f"{t:.1f} {M(r.get('rss'))} {M(i.get('nettyDirectMemoryUsage'))} {M(dd.get('used'))} {M(h.get('used'))} {M(i.get('sentBytes'))} {i.get('numActiveHandler')} {i.get('exceptions.multiResponseTooLarge')}" + (" DEAD" if r.get('dead') else "") + (" ERR" if any(k.endswith('_err') for k in r) else ""))
