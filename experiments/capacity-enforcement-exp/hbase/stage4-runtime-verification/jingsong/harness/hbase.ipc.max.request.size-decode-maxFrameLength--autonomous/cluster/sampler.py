#!/usr/bin/env python3
"""Stage-4 o48 cluster sampler (B3d as amended A3). Usage: sampler.py <rs_pid> <out_file> <stop_file>
Every ~1 s one line: S ms=<epoch ms> rss_kb=<VmRSS> internal_kb=<NMT Internal committed KB> receivedBytes=<JMX>
requestTooBig=<JMX> openConn=<JMX> directUsed=<JMX BufferPool direct MemoryUsed>   (NA when a read fails).
NMT via jcmd VM.native_memory summary scale=KB (JDK 8 jcmd); JMX from localhost:16030 (values cached ~10 s)."""
import json, os, re, subprocess, sys, time, urllib.request
JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd"
pid, out, stopf = sys.argv[1], sys.argv[2], sys.argv[3]
def jmx(q):
    try:
        with urllib.request.urlopen("http://localhost:16030/jmx?qry=" + q, timeout=3) as r:
            b = json.load(r).get("beans", [])
            return b[0] if b else {}
    except Exception:
        return {}
def nmt():
    try:
        o = subprocess.run([JCMD, pid, "VM.native_memory", "summary", "scale=KB"], capture_output=True,
                           text=True, timeout=10).stdout
        m = re.search(r"-\s+Internal \(reserved=(\d+)KB, committed=(\d+)KB\)", o)
        return m.group(2) if m else "NA"
    except Exception:
        return "NA"
def rss():
    try:
        for l in open("/proc/%s/status" % pid):
            if l.startswith("VmRSS:"):
                return l.split()[1]
    except Exception:
        pass
    return "NA"
with open(out, "a") as f:
    while not os.path.exists(stopf):
        t = time.time()
        ipc = jmx("Hadoop:service=HBase,name=RegionServer,sub=IPC")
        bp = jmx("java.nio:type=BufferPool,name=direct")
        f.write("S ms=%d rss_kb=%s internal_kb=%s receivedBytes=%s requestTooBig=%s openConn=%s directUsed=%s\n" % (
            int(t * 1000), rss(), nmt(), ipc.get("receivedBytes", "NA"), ipc.get("exceptions.requestTooBig", "NA"),
            ipc.get("numOpenConnections", "NA"), bp.get("MemoryUsed", "NA")))
        f.flush()
        time.sleep(max(0.0, 1.0 - (time.time() - t)))
