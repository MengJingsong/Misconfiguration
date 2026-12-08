#!/usr/bin/env python3
# U33 sampler (U12's; U33 case file §2.6; AppsCompleted appended as the last column): every 1 s VmRSS/VmHWM of the RM; every 2 s the RM JMX beans (K side: QueueMetrics,
# RpcActivityForPort8032, ClusterMetrics, JvmMetrics); every 1 s scans the RM log and .out for OutOfMemoryError and
# writes the endpoint flag file (epoch ms, first line) once.
# Usage: python3 -I sampler.py <pid> <host> <rm log> <rm out> <flag file> > sampler.log
import json, os, sys, time, urllib.request
pid, host, log, out, flag = sys.argv[1:6]
beans = {"q": "Hadoop:service=ResourceManager,name=QueueMetrics,q0=root,q1=default",
         "r": "Hadoop:service=ResourceManager,name=RpcActivityForPort8032",
         "c": "Hadoop:service=ResourceManager,name=ClusterMetrics",
         "j": "Hadoop:service=ResourceManager,name=JvmMetrics"}
fields = {"q": ["AppsSubmitted", "AppsPending", "AppsRunning", "AppsKilled", "AppsFailed", "AMResourceLimitMB"],
          "r": ["ReceivedBytes", "RpcProcessingTimeAvgTime", "CallQueueLength", "NumOpenConnections"],
          "c": ["NumActiveNMs"], "j": ["MemHeapUsedM", "GcTimeMillis", "GcCount"], "q2": ["AppsCompleted"]}
print("# epoch_ms VmRSS_kB VmHWM_kB " + " ".join(f for k in ("q","r","c","j","q2") for f in fields[k]), flush=True)
offs = {log: 0, out: 0}
i = 0
while os.path.exists(f"/proc/{pid}"):
    t = int(time.time() * 1000)
    rss = hwm = "-"
    try:
        for l in open(f"/proc/{pid}/status"):
            if l.startswith("VmRSS"): rss = l.split()[1]
            if l.startswith("VmHWM"): hwm = l.split()[1]
    except OSError:
        break
    vals = []
    if i % 2 == 0:
        got = {}
        for k in "qrcj":
            try:
                got[k] = json.load(urllib.request.urlopen(f"http://{host}:8088/jmx?qry={beans[k]}", timeout=1.5))["beans"][0]
                vals += [str(got[k].get(f, "-")) for f in fields[k]]
            except Exception:
                vals += ["-"] * len(fields[k])
        vals += [str(got["q"].get(f, "-")) if "q" in got else "-" for f in fields["q2"]]
    print(t, rss, hwm, *vals, flush=True)
    if not os.path.exists(flag):
        for p in (log, out):
            try:
                with open(p, "rb") as f:
                    f.seek(offs[p]); data = f.read(); offs[p] += len(data)
                for l in data.decode(errors="replace").splitlines():
                    if "OutOfMemoryError" in l:
                        with open(flag, "w") as g: g.write(f"{t} {os.path.basename(p)}: {l[:300]}\n")
                        break
            except OSError:
                pass
    i += 1
    time.sleep(max(0, 1 - (time.time() - t / 1000)))
