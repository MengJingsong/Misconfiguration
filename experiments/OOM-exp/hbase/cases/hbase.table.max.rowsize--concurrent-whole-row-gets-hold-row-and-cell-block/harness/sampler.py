#!/usr/bin/env python3
# C7 1-s samplers (design §2.7). Two modes, run as two processes so a stalled /jmx (GC) does not stop the /proc samples:
#   jmx:  RegionServer /jmx sub=Server (blockCacheSize/Count, ByteBuffAllocator*, storeFileCount, compactionQueueLength),
#         sub=IPC (handlers, queue, nettyDirectMemoryUsage, sent bytes), JDK BufferPool direct, java.lang Memory.
#   proc: RS RSS and /proc/<pid>/io rchar, node MemAvailable.
# One JSON line per sample. Usage: sampler.py jmx|proc <rs pid> <out.jsonl> <stop file>
import json, os, sys, time, urllib.request

mode, pid, out, stop = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
BASE = "http://localhost:16030/jmx?qry="
Q = {
    "srv": "Hadoop:service=HBase,name=RegionServer,sub=Server",
    "ipc": "Hadoop:service=HBase,name=RegionServer,sub=IPC",
    "direct": "java.nio:type=BufferPool,name=direct",
    "mem": "java.lang:type=Memory",
}
KEEP = {
    "srv": ["blockCacheSize", "blockCacheCount", "blockCacheFreeSize", "blockCacheEvictionCount", "blockCacheMissCount",
            "ByteBuffAllocatorHeapAllocationBytes", "ByteBuffAllocatorPoolAllocationBytes", "ByteBuffAllocatorUsedBufferCount",
            "ByteBuffAllocatorTotalBufferCount", "storeFileCount", "compactionQueueLength", "regionCount", "memStoreSize",
            "getRequestCount", "readRequestCount"],
    "ipc": ["numActiveHandler", "numActiveGeneralHandler", "numCallsInGeneralQueue", "queueSize", "nettyDirectMemoryUsage",
            "numOpenConnections", "sentBytes", "receivedBytes", "nettyTotalPendingOutboundBytes", "nettyMaxPendingOutboundBytes",
            "exceptions", "exceptions.RowTooBigException", "exceptions.callQueueTooBig", "ProcessCallTime_num_ops",
            "ResponseSize_max", "ResponseSize_num_ops"],
}


def proc():
    r = {}
    try:
        with open("/proc/%s/status" % pid) as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    r["rss"] = int(line.split()[1]) * 1024
        with open("/proc/%s/io" % pid) as f:
            for line in f:
                if line.startswith("rchar:"):
                    r["rchar"] = int(line.split()[1])
    except Exception:
        r["dead"] = True
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                r["memavail"] = int(line.split()[1]) * 1024
    return r


with open(out, "a") as fo:
    while not os.path.exists(stop):
        t0 = time.time()
        rec = {"t": int(t0 * 1000)}
        if mode == "proc":
            rec.update(proc())
        else:
            if not os.path.exists("/proc/%s" % pid):
                rec["dead"] = True
            else:
                for k, q in Q.items():
                    try:
                        with urllib.request.urlopen(BASE + q, timeout=3) as r:
                            beans = json.loads(r.read().decode()).get("beans", [])
                        b = beans[0] if beans else {}
                        if k in KEEP:
                            rec[k] = {x: b.get(x) for x in KEEP[k] if x in b}
                        elif k == "direct":
                            rec["direct"] = {"used": b.get("MemoryUsed"), "cap": b.get("TotalCapacity"), "count": b.get("Count")}
                        else:
                            hm = b.get("HeapMemoryUsage", {})
                            rec["heap"] = {"used": hm.get("used"), "committed": hm.get("committed"), "max": hm.get("max")}
                    except Exception as e:
                        rec[k + "_err"] = type(e).__name__
        fo.write(json.dumps(rec) + "\n"); fo.flush()
        if rec.get("dead") and mode == "jmx":
            # keep the proc sampler running for MemAvailable; the jmx one idles
            time.sleep(1.0); continue
        dt = time.time() - t0
        if dt < 1.0:
            time.sleep(1.0 - dt)
