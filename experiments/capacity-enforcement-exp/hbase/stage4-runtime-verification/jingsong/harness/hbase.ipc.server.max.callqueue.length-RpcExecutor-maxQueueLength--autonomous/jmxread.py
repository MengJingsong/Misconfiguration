#!/usr/bin/env python3
"""Stage-4 o53 (copied from o51, which copied o43): read RegionServer IPC/Server JMX (localhost:16030). Usage: jmxread.py snap | --loop <sec>
One line per reading: JMX epoch=<s> numCallsInGeneralQueue=.. queueSize=.. numActiveGeneralHandler=.. callQueueTooBig=..
numGeneralCallsDropped=.. numLifoModeSwitches=.. memStoreSize=.. regionCount=..   (NA if absent)."""
import json, sys, time, urllib.request
BASE = "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub="
IPC = ["numCallsInGeneralQueue", "queueSize", "numActiveGeneralHandler", "exceptions.callQueueTooBig",
       "numGeneralCallsDropped", "numLifoModeSwitches", "numOpenConnections", "nettyDirectMemoryUsage"]
SRV = ["memStoreSize", "regionCount"]
def get(sub):
    try:
        with urllib.request.urlopen(BASE + sub, timeout=5) as r:
            b = json.load(r).get("beans", [])
            return b[0] if b else {}
    except Exception:
        return {}
def snap():
    i, s = get("IPC"), get("Server")
    parts = ["JMX epoch=%.3f" % time.time()]
    parts += ["%s=%s" % (k.replace("exceptions.", ""), i.get(k, "NA")) for k in IPC]
    parts += ["%s=%s" % (k, s.get(k, "NA")) for k in SRV]
    return " ".join(parts)
if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--loop":
        p = float(sys.argv[2])
        while True:
            t = time.time(); print(snap(), flush=True); time.sleep(max(0.0, p - (time.time() - t)))
    else:
        print(snap())
