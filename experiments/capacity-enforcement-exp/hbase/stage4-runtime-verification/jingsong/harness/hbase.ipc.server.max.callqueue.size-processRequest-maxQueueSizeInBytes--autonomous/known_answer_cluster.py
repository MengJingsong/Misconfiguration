#!/usr/bin/env python3
"""Stage-4 o55: hand-made known-answer inputs for analyze_cluster.py, one per verdict branch (plus an NA-sample pass).
Usage: known_answer_cluster.py <harness-dir> <out-dir>   -> <out>/ka-cluster/<case>/<arm>/..."""
import os, subprocess, sys, shutil

H, OUT = sys.argv[1], os.path.join(sys.argv[2], "ka-cluster")
MIB = 1048576
S = 4194443
ARMS = {"C1": (67108864, 10000, 15), "C2": (134217728, 10000, 31), "C3": (268435456, 10000, 63),
        "C4": (2147483648, 10000, 96), "C5": (2147483648, 8, 12)}
T0 = 1796790000.0


def write_arm(d, arm, mod):
    size, length, adm = ARMS[arm]
    adm = mod.get("adm", adm)
    K = 96
    os.makedirs(d, exist_ok=True)
    marks = {"B0": T0 - 1, "GATE_ON": T0, "LOAD_START": T0 + 0.01, "P_BEGIN": T0 + 45, "P_END": T0 + 48,
             "GATE_OFF": T0 + 60, "LOAD_EXIT": T0 + 62, "DRAIN": T0 + 77}
    with open(os.path.join(d, "marks.txt"), "w") as f:
        for k, v in marks.items():
            f.write("MARK %s epoch=%.3f\n" % (k, v))
    Q = adm * S
    with open(os.path.join(d, "samples.txt"), "w") as f:
        for i in range(-3, 85):
            e = T0 + i + 0.5
            if mod.get("allNA") or (mod.get("oneNA") and i == 40):
                f.write("JMX epoch=%.3f queueSize=NA numCallsInGeneralQueue=NA numActiveGeneralHandler=NA callQueueTooBig=NA "
                        "nettyDirectMemoryUsage=NA numOpenConnections=NA regionCount=NA vmrssKB=NA\n" % e)
                continue
            if i < 0 or i >= 61:
                q, nq, na = 0, 0, 0
            else:
                q = mod.get("qmax", Q) if i == 3 else Q
                na = min(4, adm)
                nq = adm - na
            f.write("JMX epoch=%.3f queueSize=%d numCallsInGeneralQueue=%d numActiveGeneralHandler=%d callQueueTooBig=%d "
                    "nettyDirectMemoryUsage=%d numOpenConnections=10 regionCount=3 vmrssKB=1000000\n" % (
                        e, q, nq, na, 0 if i < 1 else K - adm, 33554432 + (adm * 8 * MIB if 0 <= i < 61 else 0)))
    dD = mod.get("dD", adm * 8 * MIB + 100 * 1024)
    with open(os.path.join(d, "mem.txt"), "w") as f:
        f.write("MEM B0 epoch=%.3f histTotal=56000000 bytesB=36000000 nmtInternalKB=35813 nmtTotalKB=2455866 vmrssKB=903636\n" % (T0 - 2))
        f.write("MEM P epoch=%.3f histTotal=76000000 bytesB=56000000 nmtInternalKB=%d nmtTotalKB=2512571 vmrssKB=1242820\n" % (T0 + 46, 35813 + dD // 1024))
        f.write("MEM DRAIN epoch=%.3f histTotal=86000000 bytesB=66000000 nmtInternalKB=35909 nmtTotalKB=2464866 vmrssKB=1196148\n" % (T0 + 78))
    if not mod.get("nocq"):
        byte = mod.get("byteCap", (K - adm) if arm in ("C1", "C2", "C3") else 0)
        count = (K - adm) if arm == "C5" else 0
        other = mod.get("other", 0)
        ok = adm - other
        with open(os.path.join(d, "cqload-main.out"), "w") as f:
            f.write("1796790000000 GO C=8 T=12 value=4194304 prefix=r\n")
            if byte:
                f.write("FIRST byteCap org.apache.hadoop.hbase.CallQueueTooBigException: Call queue is full on x, is hbase.ipc.server.max.callqueue.size too small? | echo CQLOAD ok=99\n")
            f.write("1796790010000 PROGRESS ok=0 byteCap=%d countCap=%d other=%d\n" % (byte, count, other))
            f.write("1796790062000 CQLOAD C=8 T=12 value=4194304 ok=%d byteCap=%d countCap=%d other=%d\n" % (ok, byte, count, other))
    wok = 7 if mod.get("warmfail") else 8
    with open(os.path.join(d, "cqload-warm.out"), "w") as f:
        f.write("1796789990000 CQLOAD C=8 T=1 value=4194304 ok=%d byteCap=%d countCap=0 other=0\n" % (wok, 8 - wok))
    with open(os.path.join(d, "rs-conf-keys.txt"), "w") as f:
        f.write("<name>hbase.ipc.server.max.callqueue.size</name><value>%d</value>\n" % size)
        f.write("<name>hbase.ipc.server.max.callqueue.length</name><value>%d</value>\n" % length)


CASES = {
    "pass": ({}, "Confirmed - caps"),
    "pass-oneNA": ({a: {"oneNA": 1} for a in ARMS}, "Confirmed - caps"),
    "pass-race": ({"C2": {"adm": 33}}, "Confirmed - caps"),
    "overshoot": ({"C1": {"qmax": 67108864 + 8 * 4194816}}, "Refuted (check does not bind"),
    "no-byte-reject": ({"C2": {"byteCap": 0}}, "Refuted (check does not bind"),
    "flat": ({"C1": {"dD": 96 * 8 * MIB}}, "Refuted (queueSize capped but direct memory flat"),
    "missing-cqload": ({"C3": {"nocq": 1}}, "Not confirmed (missing/failed reading"),
    "all-NA": ({"C4": {"allNA": 1}}, "Not confirmed (missing/failed reading"),
    "other": ({"C2": {"other": 2}}, "Not confirmed (interference"),
    "c5-not-seen": ({"C5": {"adm": 40}}, "Not confirmed (invalid: C5"),
    "warm-fail": ({"C3": {"warmfail": 1}}, "Not confirmed (invalid arm"),
    "c4-not-above-c3": ({"C4": {"dD": 63 * 8 * MIB}}, "Not confirmed (C4 does not exceed C3"),
    "partial": ({"C2": {"dD": 31 * 8 * MIB + 100 * MIB}}, "Partial - caps"),
}
ok_all = True
if os.path.exists(OUT):
    shutil.rmtree(OUT)
for case, (mods, expect) in CASES.items():
    for arm in ARMS:
        write_arm(os.path.join(OUT, case, arm), arm, mods.get(arm, {}))
    r = subprocess.run([sys.executable, os.path.join(H, "analyze_cluster.py"), os.path.join(OUT, case)],
                       capture_output=True, text=True)
    got = [l for l in r.stdout.splitlines() if l.startswith("CLUSTER VERDICT:")]
    got = got[0][len("CLUSTER VERDICT: "):] if got else "NO VERDICT (rc=%d) %s" % (r.returncode, r.stderr[-300:])
    res = got.startswith(expect)
    ok_all &= res
    print("KA-CLUSTER %-16s expected=%-52s got=%s -> %s" % (case, expect, got, "OK" if res else "MISMATCH"))
print("KA-CLUSTER ALL %s" % ("OK" if ok_all else "MISMATCH"))
