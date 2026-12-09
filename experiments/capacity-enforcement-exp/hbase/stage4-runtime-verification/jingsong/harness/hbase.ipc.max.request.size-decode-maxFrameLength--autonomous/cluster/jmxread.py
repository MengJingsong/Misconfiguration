#!/usr/bin/env python3
"""Stage-4 o48: one read of the RegionServer IPC bean (localhost:16030). Prints
JMX ms=<epoch ms> receivedBytes=.. requestTooBig=.. openConn=..   (NA if absent)."""
import json, time, urllib.request
try:
    with urllib.request.urlopen("http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=IPC",
                                timeout=5) as r:
        b = (json.load(r).get("beans") or [{}])[0]
except Exception:
    b = {}
print("JMX ms=%d receivedBytes=%s requestTooBig=%s openConn=%s" % (
    int(time.time() * 1000), b.get("receivedBytes", "NA"), b.get("exceptions.requestTooBig", "NA"),
    b.get("numOpenConnections", "NA")))
