#!/usr/bin/env python3
# B9 (copied from B6) 1-s sampler (design §2.7): RegionServer /jmx IPC bean (nettyDirectMemoryUsage, connections, handlers, queue,
# sent bytes, multiResponseTooLarge), JDK BufferPool "direct", heap usage (java.lang Memory), and the RS's RSS
# from /proc. One JSON line per sample. Usage: sampler.py <rs pid> <out.jsonl> <stop file>
import json, os, sys, time, urllib.request

pid, out, stop = sys.argv[1], sys.argv[2], sys.argv[3]
BASE = "http://localhost:16030/jmx?qry="
Q = {
    "ipc": "Hadoop:service=HBase,name=RegionServer,sub=IPC",
    "direct": "java.nio:type=BufferPool,name=direct",
    "mem": "java.lang:type=Memory",
}
KEEP_IPC = ["nettyDirectMemoryUsage", "numOpenConnections", "numActiveHandler", "numActiveGeneralHandler",
            "queueSize", "numCallsInGeneralQueue", "sentBytes", "receivedBytes", "exceptions.multiResponseTooLarge",
            "nettyTotalPendingOutboundBytes", "nettyMaxPendingOutboundBytes", "exceptions.callQueueTooBig",
            "ProcessCallTime_num_ops", "exceptions"]


def rss():
    try:
        with open("/proc/%s/status" % pid) as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) * 1024
    except Exception:
        return None
    return None


with open(out, "a") as fo:
    while not os.path.exists(stop):
        t0 = time.time()
        rec = {"t": int(t0 * 1000), "rss": rss()}
        if rec["rss"] is None:
            rec["dead"] = True
            fo.write(json.dumps(rec) + "\n"); fo.flush()
            break
        for k, q in Q.items():
            try:
                with urllib.request.urlopen(BASE + q, timeout=2) as r:
                    beans = json.loads(r.read().decode()).get("beans", [])
                b = beans[0] if beans else {}
                if k == "ipc":
                    rec["ipc"] = {x: b.get(x) for x in KEEP_IPC if x in b}
                elif k == "direct":
                    rec["direct"] = {"used": b.get("MemoryUsed"), "cap": b.get("TotalCapacity"), "count": b.get("Count")}
                else:
                    hm = b.get("HeapMemoryUsage", {})
                    rec["heap"] = {"used": hm.get("used"), "committed": hm.get("committed"), "max": hm.get("max")}
            except Exception as e:
                rec[k + "_err"] = type(e).__name__
        fo.write(json.dumps(rec) + "\n"); fo.flush()
        dt = time.time() - t0
        if dt < 1.0:
            time.sleep(1.0 - dt)
