#!/usr/bin/env python3
"""1-s sampler for hbase:B4: victim VmRSS, alive, and the victim's IPC JMX bean (K). Usage: sampler.py <pid> <rs|master> <stopfile>.
Reads only /jmx (never /rs-status, /dump or the task monitor, which stringify in-flight requests: HBASE-30092)."""
import json, os, sys, time, urllib.request

pid, victim, stop = int(sys.argv[1]), sys.argv[2], sys.argv[3]
if victim == "rs":
    IPC = "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC"
else:
    IPC = "http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=IPC"
KEYS = ("receivedBytes", "sentBytes", "queueSize", "numActiveHandler", "numCallsInGeneralQueue", "numOpenConnections",
        "exceptions.callQueueTooBig", "exceptions", "exceptions.NotServingRegionException")


def jmx(url):
    try:
        with urllib.request.urlopen(url, timeout=0.8) as r:
            beans = json.load(r)["beans"]
        if not beans:
            return {"err": "nobean"}
        b = beans[0]
        return {k: b.get(k) for k in KEYS if k in b}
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
        rec["ipc"] = jmx(IPC)
    print(json.dumps(rec), flush=True)
    time.sleep(max(0.0, 1.0 - (time.time() - t)))
