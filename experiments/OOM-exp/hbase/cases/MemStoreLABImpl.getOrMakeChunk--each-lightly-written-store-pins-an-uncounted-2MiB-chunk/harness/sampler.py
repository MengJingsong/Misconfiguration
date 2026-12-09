#!/usr/bin/env python3
"""hbase:S8 sampler (design §2.6): every 1 s RS VmRSS + alive flag; every 2 s the RS JMX Server bean (memStoreSize,
memStoreHeapSize, memStoreOffHeapSize, regionCount, storeCount, blockCacheSize, flushQueueLength).
jstat -gc runs as a separate process (run.sh). Usage: sampler.py <rs-pid> <stopfile>. Reads only /jmx."""
import json, os, sys, time, urllib.request

pid, stop = int(sys.argv[1]), sys.argv[2]
SRV = "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server"
KEYS = ("memStoreSize", "memStoreHeapSize", "memStoreOffHeapSize", "regionCount", "storeCount", "blockCacheSize",
        "flushQueueLength", "storeFileCount", "totalRequestCount")


def jmx():
    try:
        with urllib.request.urlopen(SRV, timeout=1.5) as r:
            b = json.load(r)["beans"][0]
        return {k: b.get(k) for k in KEYS if k in b}
    except Exception as e:  # noqa: BLE001
        return {"err": type(e).__name__}


i = 0
while not os.path.exists(stop):
    t = time.time()
    rec = {"t": int(t * 1000)}
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    rec["rssKB"] = int(line.split()[1])
        rec["alive"] = 1
    except OSError:
        rec["alive"] = 0
    if rec["alive"] and i % 2 == 0:
        rec["srv"] = jmx()
    print(json.dumps(rec), flush=True)
    i += 1
    time.sleep(max(0.0, 1.0 - (time.time() - t)))
