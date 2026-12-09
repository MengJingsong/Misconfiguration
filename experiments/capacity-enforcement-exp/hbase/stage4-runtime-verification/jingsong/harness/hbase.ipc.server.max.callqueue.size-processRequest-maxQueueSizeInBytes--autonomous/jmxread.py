#!/usr/bin/env python3
"""Stage-4 o55: read RegionServer IPC JMX (localhost:16130, B3a). Usage: jmxread.py snap [rspid] | --loop <sec> [rspid]
One line per reading: JMX epoch=<s> queueSize=.. numCallsInGeneralQueue=.. numActiveGeneralHandler=.. callQueueTooBig=..
nettyDirectMemoryUsage=.. numOpenConnections=.. regionCount=.. vmrssKB=..   (NA if absent / failed read)."""
import json, sys, time, urllib.request
BASE = "http://localhost:16130/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub="
IPC = ["queueSize", "numCallsInGeneralQueue", "numActiveGeneralHandler", "exceptions.callQueueTooBig",
       "nettyDirectMemoryUsage", "numOpenConnections"]
SRV = ["regionCount"]
def get(sub):
    try:
        with urllib.request.urlopen(BASE + sub, timeout=5) as r:
            b = json.load(r).get("beans", [])
            return b[0] if b else {}
    except Exception:
        return {}
def rss(pid):
    try:
        for l in open("/proc/%s/status" % pid):
            if l.startswith("VmRSS"):
                return l.split()[1]
    except Exception:
        pass
    return "NA"
def snap(pid):
    i, s = get("IPC"), get("Server")
    parts = ["JMX epoch=%.3f" % time.time()]
    parts += ["%s=%s" % (k.replace("exceptions.", ""), i.get(k, "NA")) for k in IPC]
    parts += ["%s=%s" % (k, s.get(k, "NA")) for k in SRV]
    parts.append("vmrssKB=%s" % (rss(pid) if pid else "NA"))
    return " ".join(parts)
if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--loop":
        p = float(sys.argv[2]); pid = sys.argv[3] if len(sys.argv) > 3 else None
        while True:
            t = time.time(); print(snap(pid), flush=True); time.sleep(max(0.0, p - (time.time() - t)))
    else:
        print(snap(sys.argv[2] if len(sys.argv) > 2 else None))
