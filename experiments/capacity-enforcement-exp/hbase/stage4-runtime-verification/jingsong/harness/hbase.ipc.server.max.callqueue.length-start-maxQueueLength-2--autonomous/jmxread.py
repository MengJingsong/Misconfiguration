#!/usr/bin/env python3
"""Stage-4 o46 (adapted from o44): read the HMaster IPC JMX bean (localhost:16010). Usage: jmxread.py snap | --loop <sec>
One line per reading: JMX epoch=<s> numCallsInGeneralQueue=.. numActiveHandler=.. numActiveGeneralHandler=.. queueSize=..
callQueueTooBig=.. numOpenConnections=.. numCallsInPriorityQueue=..   (NA if absent or the read failed)."""
import json, sys, time, urllib.request
URL = "http://localhost:16010/jmx?qry=Hadoop:service=HBase,name=Master,sub=IPC"
IPC = ["numCallsInGeneralQueue", "numActiveHandler", "numActiveGeneralHandler", "queueSize",
       "exceptions.callQueueTooBig", "numOpenConnections", "numCallsInPriorityQueue"]
def get():
    try:
        with urllib.request.urlopen(URL, timeout=5) as r:
            b = json.load(r).get("beans", [])
            return b[0] if b else {}
    except Exception:
        return {}
def snap():
    i = get()
    return " ".join(["JMX epoch=%.3f" % time.time()] + ["%s=%s" % (k.replace("exceptions.", ""), i.get(k, "NA")) for k in IPC])
if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--loop":
        p = float(sys.argv[2])
        while True:
            t = time.time(); print(snap(), flush=True); time.sleep(max(0.0, p - (time.time() - t)))
    else:
        print(snap())
