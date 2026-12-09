#!/usr/bin/env python3
"""1-s sampler for hbase:B1: RS VmRSS, alive, and RS JMX (IPC + Server). Usage: sampler.py <rs-pid> <stopfile>.
Reads only /jmx (never /rs-status, /dump or the task monitor, which stringify in-flight requests: HBASE-30092)."""
import json, os, sys, time, urllib.request

pid, stop = int(sys.argv[1]), sys.argv[2]
IPC = "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC"
SRV = "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server"
IPC_KEYS = ("receivedBytes", "sentBytes", "queueSize", "numActiveHandler", "numCallsInGeneralQueue",
            "numOpenConnections")
SRV_KEYS = ("memStoreSize", "memStoreHeapSize", "appendCount", "regionCount", "totalRequestCount")


def jmx(url, keys):
    try:
        with urllib.request.urlopen(url, timeout=0.8) as r:
            b = json.load(r)["beans"][0]
        d = {k: b.get(k) for k in keys if k in b}
        d.update({k: v for k, v in b.items() if k.startswith("Append_num_ops") or k == "appendNumOps"})
        return d
    except Exception as e:  # noqa: BLE001
        return {"err": type(e).__name__}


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
    if rec["alive"]:
        rec["ipc"] = jmx(IPC, IPC_KEYS)
        rec["srv"] = jmx(SRV, SRV_KEYS)
    print(json.dumps(rec), flush=True)
    time.sleep(max(0.0, 1.0 - (time.time() - t)))
