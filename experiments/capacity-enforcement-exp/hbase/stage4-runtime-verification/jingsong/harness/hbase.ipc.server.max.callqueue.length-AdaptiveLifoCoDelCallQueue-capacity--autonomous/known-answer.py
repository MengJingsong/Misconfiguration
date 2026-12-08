#!/usr/bin/env python3
"""Stage-4 o41: known-answer check of analyze.py on synthetic inputs (before any reading).
Usage: known-answer.py <analyze.py> <scratch dir>. Prints expected vs got verdict per case and ALL OK / FAILED."""
import os, subprocess, sys, shutil

AN, TMP = sys.argv[1], sys.argv[2]
MIB = 1 << 20
B1M = 1048592


def unit_lines(mod=None):
    L = []
    for _ in range(19):
        L.append("O41-HOLD type=default.FPBQ.Codel L=10 firstDispatch=true handlerEntered=true")
    for c in (1, 10, 250, 1000):
        L.append("O41-U1 cap=%d softLimit=5 offered=%d accepted=%d rejected=50 firstFalseAt=%d size=%d" % (c, c + 50, c, c + 1, c))
    for tag in ("U2", "F"):
        for l in (10, 50, 100, 200, 400):
            L.append("O41-%s type=x L=%d cap=%d accepted=%d rejected=%d queueLen=%d heapDeltaB=%d bytesBDeltaB=0" % (
                tag, l, max(l, 250), l + 1, 599 - l, l, (l + 1) * B1M + 50000))
    L.append("O41-UB type=codel L=10 handlerBlocked=false dispatched=600 accepted=590 rejected=10 ran=590 dropped=0 queueLenAfterSettle=0 heapDeltaB=0")
    L.append("O41-U3 L=100 cap=250 D=16 dispatched=1600 acceptedQueued=103 rejected=1497 finalSize=103 maxSeen=103 samplesOverCap=0")
    L.append("O41-U3 L=250 cap=250 D=16 dispatched=1600 acceptedQueued=250 rejected=1350 finalSize=250 maxSeen=250 samplesOverCap=0")
    L.append("O41-U3 L=400 cap=400 D=16 dispatched=1600 acceptedQueued=400 rejected=1200 finalSize=400 maxSeen=400 samplesOverCap=0")
    L.append("O41-U4 start=100 step=initial limit=100 hardLimit=250 accepted=100 rejected=499 queueLen=100")
    L.append("O41-U4 start=100 step=resize200 limit=200 hardLimit=250 accepted=100 rejected=200 queueLen=200")
    L.append("O41-U4 start=100 step=resize400 limit=200 hardLimit=250 accepted=0 rejected=300 queueLen=200")
    L.append("O41-U4 start=300 step=initial limit=300 hardLimit=300 accepted=300 rejected=299 queueLen=300")
    L.append("O41-U4 start=300 step=resize400 limit=300 hardLimit=300 accepted=0 rejected=300 queueLen=300")
    if mod:
        L = mod(L)
    return L


def write_unit(name, lines):
    d = os.path.join(TMP, name); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "lines.txt"), "w").write("\n".join(lines) + "\n")
    open(os.path.join(d, "warn.txt"), "w").write(
        "WARN Requested soft limit 400 exceeds queue hard limit/capacity 250. A region server restart\n"
        "WARN Requested soft limit 400 exceeds queue hard limit/capacity 300. A region server restart\n")
    return [os.path.join(d, "lines.txt"), os.path.join(d, "warn.txt")]


def std_arm_dir(root, arm, L, acc, S, perslot, count_override=None, active=1):
    d = os.path.join(root, arm); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "rs-instantiated.txt"), "w").write(
        "Instantiated default.FPBQ.Codel with queueClass=class org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue; numCallQueues=1, maxQueueLength=%d, handlerCount=1\n" % L)
    open(os.path.join(d, "rs-allocator.txt"), "w").write("Using org.apache.hadoop.hbase.ipc.HeapByteBufAllocator for buffer allocation\n")
    open(os.path.join(d, "rs-cmdline.txt"), "w").write("-Xmx2g -XX:+UseG1GC -Xms2g -XX:NativeMemoryTracking=summary\n")
    t0 = 1000.0
    open(os.path.join(d, "marks.txt"), "w").write("MARK B0 epoch=%f\nMARK QFILL_START epoch=%f\nMARK GATE_OFF epoch=%f\n" % (t0 - 5, t0, t0 + 120))
    dm = int(acc * perslot)
    open(os.path.join(d, "mem.txt"), "w").write(
        "MEM B0 epoch=1 histTotal=30000000 bytesB=10000000 nmtInternalKB=26000 nmtTotalKB=1 vmrssKB=1\n"
        "MEM P epoch=2 histTotal=%d bytesB=10000000 nmtInternalKB=%d nmtTotalKB=1 vmrssKB=1\n" % (30000000 + dm - 2048 * 1024, 26000 + 2048))
    q = acc - 1 if count_override is None else count_override
    with open(os.path.join(d, "samples.txt"), "w") as f:
        for t in range(-10, 125):
            e = t0 + t
            hold = 0 <= t < 120
            f.write("JMX epoch=%f numCallsInGeneralQueue=%d queueSize=%d numActiveGeneralHandler=%d callQueueTooBig=%d "
                    "numGeneralCallsDropped=0 numLifoModeSwitches=0 numOpenConnections=2 memStoreSize=2119251 regionCount=3\n" % (
                        e, q if hold else 0, acc * S if hold else 0, active if hold else 0, (600 - acc) if hold else 0))
    with open(os.path.join(d, "qfill-main.out"), "w") as f:
        for t in range(0, 120, 5):
            f.write("QFILL HOLD epoch=%f t=%d sent=600 done_ok=0 rejected_tooBig=%d dropped=0 other=0 pending=%d\n" % (t0 + t + 3, t, 600 - acc, acc))
        f.write("QFILL HOLD_END epoch=%f\n" % (t0 + 121))


def online_dir(root, bq=200, cq=200, reload_n=2):
    """A8 layout: fills A (L=100), B (after update 200), C (after update 400), 600 each."""
    d = os.path.join(root, "ONLINE"); os.makedirs(d, exist_ok=True)
    std_arm_dir(root, "ONLINE", 100, 101, 1048720, 2.0 * MIB)
    t0 = 1000.0
    st = {"A": t0, "B": t0 + 100, "C": t0 + 200}
    mk = {"B0": t0 - 5, "UPDATE200": t0 + 80, "UPDATE400": t0 + 180}
    for p, x in st.items():
        mk["QFILL_%s_START" % p] = x; mk["GATE_OFF_%s" % p] = x + 60
    open(os.path.join(d, "marks.txt"), "w").write("".join("MARK %s epoch=%f\n" % kv for kv in mk.items()))
    open(os.path.join(d, "mem.txt"), "w").write(
        "MEM B0 epoch=1 histTotal=30000000 bytesB=1 nmtInternalKB=26000 nmtTotalKB=1 vmrssKB=1\n"
        "MEM PA epoch=2 histTotal=%d bytesB=1 nmtInternalKB=26000 nmtTotalKB=1 vmrssKB=1\n"
        "MEM PB epoch=3 histTotal=%d bytesB=1 nmtInternalKB=26000 nmtTotalKB=1 vmrssKB=1\n"
        "MEM PC epoch=4 histTotal=%d bytesB=1 nmtInternalKB=26000 nmtTotalKB=1 vmrssKB=1\n" % (
            30000000 + 202 * MIB, 30000000 + 402 * MIB, 30000000 + (cq * 2 + 5) * MIB))
    qv = {"A": 100, "B": bq, "C": cq}
    with open(os.path.join(d, "samples.txt"), "w") as f:
        for t in range(-10, 270):
            e = t0 + t
            ph = "A" if t < 100 else ("B" if t < 200 else "C")
            inph = 0 <= (t - (st[ph] - t0)) < 60
            cum = {"A": 0, "B": 499, "C": 499 + 600 - qv["B"] - 1}[ph] + (600 - qv[ph] - 1 if inph else 0)
            f.write("JMX epoch=%f numCallsInGeneralQueue=%d queueSize=1 numActiveGeneralHandler=%d callQueueTooBig=%d "
                    "numGeneralCallsDropped=0 numLifoModeSwitches=0 numOpenConnections=2 memStoreSize=5 regionCount=3\n" % (
                        e, qv[ph] if inph else 0, 1 if inph else 0, cum if t >= 0 else 0))
    for p in "ABC":
        with open(os.path.join(d, "qfill-%s.out" % p), "w") as f:
            for t in range(0, 60, 5):
                f.write("QFILL HOLD epoch=%f t=%d sent=600 done_ok=0 rejected_tooBig=%d dropped=0 other=0 pending=%d\n" % (
                    st[p] + t + 2, t, 600 - qv[p] - 1, qv[p] + 1))
            f.write("QFILL HOLD_END epoch=%f\n" % (st[p] + 61))
    open(os.path.join(d, "warn-lines.txt"), "w").write("WARN Requested soft limit 400 exceeds queue hard limit/capacity 250.\n")
    open(os.path.join(d, "reload-lines.txt"), "w").write("Reloading the configuration from disk.\n" * reload_n)


def cluster_root(name, tweak=None):
    root = os.path.join(TMP, name)
    shutil.rmtree(root, ignore_errors=True); os.makedirs(root)
    for L in (10, 50, 100, 200, 400):
        std_arm_dir(root, "L%d" % L, L, L + 1, 1048720, 2.0 * MIB)
    online_dir(root)
    std_arm_dir(root, "PC", 400, 99, 1048720, 2.0 * MIB)
    std_arm_dir(root, "SC", 100, 101, 2097300, 4.0 * MIB)
    if tweak:
        tweak(root)
    return root


def run(args):
    out = subprocess.run([sys.executable, AN] + args, capture_output=True, text=True).stdout
    v = [l for l in out.splitlines() if l.startswith("VERDICT")]
    return v[0] if v else out[-500:]


cases = []
cases.append(("unit pass", ["unit"] + write_unit("u-pass", unit_lines()), "Confirmed — caps"))
cases.append(("unit queue over L", ["unit"] + write_unit("u-over", unit_lines(
    lambda L: [l.replace("L=50 cap=250 accepted=51 rejected=549 queueLen=50", "L=50 cap=250 accepted=56 rejected=544 queueLen=55") for l in L])), "Refuted"))
cases.append(("unit heap miss", ["unit"] + write_unit("u-heap", unit_lines(
    lambda L: [l.replace("heapDeltaB=%d" % (201 * B1M + 50000), "heapDeltaB=%d" % (100 * B1M)) if l.startswith("O41-U2 ") else l for l in L])),
    "Partial"))
cases.append(("unit handler never entered", ["unit"] + write_unit("u-inv", unit_lines(
    lambda L: [l.replace("handlerEntered=true", "handlerEntered=false", 1) if i == 0 else l for i, l in enumerate(L)])), "Not confirmed"))
cases.append(("cluster pass", ["cluster", cluster_root("c-pass")], "Confirmed — caps"))


def t_over(root):
    std_arm_dir(root, "L100", 100, 101, 1048720, 2.0 * MIB, count_override=104)
cases.append(("cluster count over L", ["cluster", cluster_root("c-over", t_over)], "Refuted"))


def t_memhigh(root):
    std_arm_dir(root, "L200", 200, 201, 1048720, 3.0 * MIB)
cases.append(("cluster memory over band", ["cluster", cluster_root("c-mem", t_memhigh)], "Refuted for memory"))


def t_gate(root):
    std_arm_dir(root, "L50", 50, 51, 1048720, 2.0 * MIB, active=0)
cases.append(("cluster gate failed", ["cluster", cluster_root("c-gate", t_gate)], "Not confirmed"))


def t_online_stuck(root):
    online_dir(root, bq=100, cq=100, reload_n=0)
cases.append(("cluster online update not applied", ["cluster", cluster_root("c-onl", t_online_stuck)], "Not confirmed"))


def t_online_grew(root):
    online_dir(root, bq=200, cq=400)
cases.append(("cluster online grew past 250", ["cluster", cluster_root("c-grow", t_online_grew)], "Refuted"))


def t_low(root):
    std_arm_dir(root, "L400", 400, 401, 1048720, 0.9 * MIB)
cases.append(("cluster memory below band", ["cluster", cluster_root("c-low", t_low)], "Partial"))

allok = True
for name, args, exp in cases:
    got = run(args)
    ok = ("VERDICT" in got) and (exp in got.split(":", 1)[1].split("(fails")[0])
    allok &= ok
    print("%-30s expect=%-22s %s | %s" % (name, exp, "OK" if ok else "MISMATCH", got[:230]))
print("KNOWN-ANSWER", "ALL OK" if allok else "FAILED")
