#!/usr/bin/env python3
"""Stage-4 o55: hand-made known-answer inputs for analyze_unit.py, one per verdict branch. Writes them under
<out>/ka-unit/<case>/<arm>/cq-lines.txt, runs analyze_unit.py on each and compares the verdict prefix with the expected one.
Usage: known_answer_unit.py <harness-dir> <out-dir>"""
import os, subprocess, sys, shutil

H, OUT = sys.argv[1], os.path.join(sys.argv[2], "ka-unit")
MIB = 1048576
S = 4194446
CAPS = {"U1": 33554432, "U2": 67108864, "U3": 134217728, "U4": 1073741824}


def line(arm, cap, K=64, **over):
    N = cap // S if K * S > cap else K
    d = dict(arm=arm, cap=cap, value=4194304, K=K, S=S, q0=0, plateau=N * S, max=N * S, admitted=N,
             queued=N - min(4, N), active=min(4, N), enteredAtPlateau=min(4, N), entered=N, rejectedAtPlateau=K - N,
             byteMsg=K - N, countMsg=0, ok=N, cqtb=K - N, other=0, after=0, dm0=58720256, dmPlateau=58720256 + N * 8 * MIB,
             pin0=5632, pinPlateau=5632 + N * 8 * MIB, pinAfter=34304, plateauAfterMs=5600)
    d.update(over)
    return "2026-12-09T03:00:00,000 INFO  [main] ipc.TestCallQueueSizeCap(237): CQRESULT " + " ".join(
        "%s=%s" % (k, v) for k, v in d.items()) + "\n"


CASES = {
    "pass": ({}, "Confirmed - caps"),
    "overshoot": ({"U1": {"max": 33554432 + 10}}, "Refuted (operand exceeded"),
    "malformed": ({"U2": "MALFORMED"}, "Not confirmed (missing/malformed"),
    "missing": ({"U3": None}, "Not confirmed (missing/malformed"),
    "other": ({"U2": {"other": 2, "ok": 13}}, "Not confirmed (invalid run"),
    "flat": ({"U1": {"pinPlateau": 5632 + 64 * 8 * MIB}}, "Refuted (operand capped but held direct memory flat"),
    "control-rejects": ({"U4": {"cqtb": 3, "ok": 61}}, "Not confirmed (control arm rejects"),
    "drift": ({"U3": {"after": 4194446}}, "Refuted (accounting drift"),
    "partial": ({"U2": {"pinPlateau": 5632 + 15 * 8 * MIB + 3 * MIB}}, "Partial - caps"),
}

ok_all = True
if os.path.exists(OUT):
    shutil.rmtree(OUT)
for case, (mods, expect) in CASES.items():
    for arm, cap in CAPS.items():
        m = mods.get(arm, {})
        if m is None:
            continue
        os.makedirs(os.path.join(OUT, case, arm), exist_ok=True)
        with open(os.path.join(OUT, case, arm, "cq-lines.txt"), "w") as f:
            if m == "MALFORMED":
                f.write(line(arm, cap).replace(" pin0=5632", " pin0=NA"))
            else:
                f.write("CQINFO arm=%s echo line with CQRESULT-like words admitted=99\n" % arm)
                f.write(line(arm, cap, **m))
    r = subprocess.run([sys.executable, os.path.join(H, "analyze_unit.py"), os.path.join(OUT, case)],
                       capture_output=True, text=True)
    got = [l for l in r.stdout.splitlines() if l.startswith("UNIT VERDICT:")]
    got = got[0][len("UNIT VERDICT: "):] if got else "NO VERDICT (rc=%d) %s" % (r.returncode, r.stderr[-200:])
    res = got.startswith(expect)
    ok_all &= res
    print("KA-UNIT %-16s expected=%-55s got=%s -> %s" % (case, expect, got, "OK" if res else "MISMATCH"))
print("KA-UNIT ALL %s" % ("OK" if ok_all else "MISMATCH"))
