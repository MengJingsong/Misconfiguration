#!/usr/bin/env python3
"""Stage-4 o47: known-answer tests for analyze.py (one hand-made input per verdict branch, plus marker/malformed
lines and missing/NA samples). Writes the inputs under harness/known-answer/, runs analyze.py on each, and compares
the VERDICT line with the expected prefix. Usage: known-answer.py <harness-dir>"""
import os, subprocess, sys

H = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
KA = os.path.join(H, "known-answer")
A = os.path.join(H, "analyze.py")
ARR = 1048592
UP = {"U0": (None, 3, 1, 30, 10, 100, 0, 11, 10, 89, 11), "U1": (20, 3, 1, 20, 20, 20, 80, 20, 19, 0, 20),
      "U2": (50, 3, 1, 50, 50, 50, 50, 50, 49, 0, 50), "U3": (80, 3, 1, 80, 80, 80, 20, 80, 79, 0, 80),
      "U4": (200, 3, 1, 200, 200, 100, 0, 100, 99, 0, 100), "U5": (None, 1, 3, 10, 30, 10, 90, 10, 7, 0, 10)}

def uline(arm, over=None):
    key, hc, hr, mq, rq, acc, rej, cnt, abq, inl, ret = UP[arm]
    d = dict(accepted=acc, rejected=rej, counter=cnt, abq=abq, inline=inl, held=1 if arm != "U5" else 3, retained=ret,
             bB0=5000000, bB1=5000000 + ret * ARR + 1234, retainedAfter=0, counterAfter=0)
    d.update(over or {})
    d["dB"] = d["bB1"] - d["bB0"]
    return ("O47U arm=%s key=%s hc=%d hr=%d n=100 maxQueueLength=%d rsRsreportMaxQueueLength=%d accepted=%d rejected=%d "
            "counter=%d abq=%d inline=%d held=%d retained=%d bB0=%d bB1=%d dB=%d tot0=1 dTot=1 mxDelta=1 retainedAfter=%d "
            "counterAfter=%d bAfter=5000100 dBAfter=100") % (arm, key or "unset", hc, hr, mq, rq, d["accepted"], d["rejected"],
            d["counter"], d["abq"], d["inline"], d["held"], d["retained"], d["bB0"], d["bB1"], d["dB"], d["retainedAfter"], d["counterAfter"])

def unit_file(name, overrides=None, drop=(), extra=()):
    p = os.path.join(KA, name)
    with open(p, "w") as f:
        f.write("O47U-JVM maxHeap=2306867200 gc=PS Scavenge,PS MarkSweep args=[-Xmx2200m]\n")
        f.write(uline("U0").replace("arm=U0", "arm=W") + "\n")
        f.write("O47U-WARMUP-DONE (line arm=W is discarded)\n")
        for a in UP:
            if a in drop:
                continue
            f.write(uline(a, (overrides or {}).get(a)) + "\n")
        for e in extra:
            f.write(e + "\n")
        f.write("O47U-CHECK arm=U1 FAIL [retained 100 != 20]\n")   # marker line that must be ignored
    return p

CP = {"C0": (11, 289, 0, "rejCount"), "C1": (20, 0, 280, "rejCount"), "C2": (80, 0, 220, "rejCount"),
      "C3": (160, 0, 140, "rejCount"), "P1": (300, 0, 0, "rejCount"), "P2": (63, 0, 237, "rejBytes")}

def arm_dir(base, arm, k=None, ans=None, rej=None, rtype=None, slope=2.0, qna=False, memna=False, valid=True, stuck=False):
    k0, a0, r0, t0 = CP[arm]
    k = k0 if k is None else k; ans = a0 if ans is None else ans; rej = r0 if rej is None else rej; rtype = rtype or t0
    d = os.path.join(base, arm); os.makedirs(d, exist_ok=True)
    pend = 300 - ans - rej
    rc = rej if rtype == "rejCount" else 0; rb = rej if rtype == "rejBytes" else 0
    L = ("FLOOD t=40.0 epoch=1000.000 started=300 rejected=%d rejCount=%d rejBytes=%d rejOther=0 answered=%d ok=0 other=0 pending=%d"
         % (rej, rc, rb, ans, pend))
    with open(os.path.join(d, "marks.txt"), "w") as f:
        f.write(("VALID maxQueueLength=x rsReportMaxQueueLength=y\n" if valid else "INVALID expected x/y\n") +
                "MARK BASE_DONE epoch=900.000\nMARK FLAG_ON epoch=901.000\nMARK FLOOD_START epoch=901.500\n"
                "MARK PLATEAU epoch=930.000\nLOADEDLINE %s\nMARK RELEASE epoch=960.000\nMARK FLOOD_EXIT epoch=965.000\n" % L)
    with open(os.path.join(d, "flood-warm.out"), "w") as f:
        f.write("FLOOD FINAL t=1.0 epoch=1.0 started=3 rejected=0 rejCount=0 rejBytes=0 rejOther=0 answered=3 ok=0 other=0 pending=0\n")
    with open(os.path.join(d, "flood-main.out"), "w") as f:
        f.write("FLOOD setup master=x\nFLOOD first-answered t=1 msg=org.apache.hadoop.hbase.YouAreDeadException: x\n" + L + "\n")
        f.write("FLOOD FINAL t=70.0 epoch=1001.0 started=300 rejected=%d rejCount=%d rejBytes=%d rejOther=0 answered=%d ok=0 other=0 pending=0\n"
                % (rej, rc, rb, 300 - rej))
    with open(os.path.join(d, "samples.txt"), "w") as f:
        for e in range(895, 970):
            v = "NA" if qna else (0 if e < 903 or e > 961 else k - 1)
            qs = "NA" if qna else (0 if e < 903 or e > 961 else k * 1048656)
            f.write("JMX epoch=%d.000 numCallsInGeneralQueue=%s numActiveHandler=1 queueSize=%s callQueueTooBig=0 numOpenConnections=1 numCallsInPriorityQueue=0\n"
                    % (e, v, qs))
        if stuck:
            f.write("JMX epoch=980.000 numCallsInGeneralQueue=%d numActiveHandler=1 queueSize=%d callQueueTooBig=0 numOpenConnections=1 numCallsInPriorityQueue=0\n" % (k - 1, k * 1048656))
        f.write("Traceback (most recent call last): malformed line\n")
    base_b = 50 * 1048576
    with open(os.path.join(d, "mem.txt"), "w") as f:
        for i in (1, 2, 3):
            f.write("MEM B%d epoch=1 histTotal=1 bytesB=%d\n" % (i, base_b + i * 100000))
        for i in (1, 2, 3):
            f.write("MEM L%d epoch=1 histTotal=1 bytesB=%s\n" % (i, "NA" if memna else str(int(base_b + k * slope * 1048576 + i * 1000))))
        for i in (1, 2, 3):
            f.write("MEM A%d epoch=1 histTotal=1 bytesB=%d\n" % (i, base_b + 2 * 1048576))
    with open(os.path.join(d, "hold-lines.txt"), "w") as f:
        f.write("O47 epoch=1 thread=MasterFifoRpcScheduler.RSReport.handler-pool-0 HOLD begin calls=4\n")

def cluster_dir(name, mods):
    base = os.path.join(KA, name)
    for arm in CP:
        arm_dir(base, arm, **mods.get(arm, {}))
    return base

def run(args, expect):
    r = subprocess.run([sys.executable, A] + args, capture_output=True, text=True)
    v = [l for l in r.stdout.splitlines() if l.startswith("VERDICT")]
    got = v[-1] if v else "NO VERDICT (rc=%d) %s" % (r.returncode, r.stderr.strip()[-200:])
    ok = got.split(": ", 1)[-1].startswith(expect)
    print("KA %-28s expected=%-40s got=%s %s" % (os.path.basename(args[1]), expect, got, "PASS" if ok else "FAIL"))
    return ok

if __name__ == "__main__":
    os.makedirs(KA, exist_ok=True)
    res = []
    res.append(run(["unit", unit_file("unit-pass.txt")], "Confirmed — caps"))
    res.append(run(["unit", unit_file("unit-refute.txt", {"U1": dict(accepted=100, rejected=0, counter=100, abq=99, retained=100,
                                                                      bB1=5000000 + 100 * ARR)})], "Refuted"))
    res.append(run(["unit", unit_file("unit-flat.txt", {"U2": dict(retained=20, bB1=5000000 + 20 * ARR),
                                                        "U3": dict(retained=20, bB1=5000000 + 20 * ARR)})], "Refuted"))
    res.append(run(["unit", unit_file("unit-heapmiss.txt", {"U2": dict(bB1=5000000 + 40 * ARR)})], "Partial"))
    res.append(run(["unit", unit_file("unit-control.txt", {"U4": dict(retained=90, bB1=5000000 + 90 * ARR)})], "Not confirmed"))
    res.append(run(["unit", unit_file("unit-missing-malformed.txt", drop=("U3",), extra=("O47U arm=U4 garbage-line",))], "Not confirmed"))
    res.append(run(["cluster", cluster_dir("cluster-pass", {})], "Confirmed — caps"))
    res.append(run(["cluster", cluster_dir("cluster-refute", {a: dict(k=300, rej=0) for a in ("C1", "C2", "C3")})], "Refuted"))
    res.append(run(["cluster", cluster_dir("cluster-flat", {"C1": dict(k=50, rej=250), "C2": dict(k=50, rej=250), "C3": dict(k=50, rej=250)})], "Refuted"))
    res.append(run(["cluster", cluster_dir("cluster-ctrlfail", {"P1": dict(k=150, rej=150)})], "Not confirmed"))
    res.append(run(["cluster", cluster_dir("cluster-notheld", {"C2": dict(ans=5, rej=215)})], "Not confirmed"))
    res.append(run(["cluster", cluster_dir("cluster-na-samples", {"P2": dict(qna=True), "C2": dict(memna=True)})], "Partial"))
    res.append(run(["cluster", cluster_dir("cluster-heapmiss", {"C3": dict(slope=3.5)})], "Partial"))
    res.append(run(["cluster", cluster_dir("cluster-stuck-after", {"C1": dict(stuck=True)})], "Partial"))
    print("KA SUMMARY %d/%d PASS" % (sum(res), len(res)))
    sys.exit(0 if all(res) else 1)
