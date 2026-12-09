#!/usr/bin/env python3
"""Known-answer inputs for analyze_cluster.py (o56). Builds known-answer/cluster/<case>/<session>/... in the layout
cluster-run.sh writes (instcheck spec: IC M=32 MiB n=24/40 x1, ICD default with F=48 MiB) and checks each verdict.
Usage: known_answer_cluster.py <harness-dir>"""
import contextlib
import io
import json
import os
import shutil
import sys

H = sys.argv[1]
sys.path.insert(0, os.path.join(H, "analysis"))
import analyze_cluster  # noqa: E402

MIB = 1048576
M = 32 * MIB
BASEI = 300 * MIB
WL = "2026-12-09 03:10:00,000 WARN  [RS-EventLoopGroup-1-3] ipc.NettyRpcFrameDecoder: "


def wline(L, mx):
    return WL + ('RPC data length of %d received from 10.10.1.3 is greater than max allowed %d. Set '
                 '"hbase.ipc.max.request.size" on server to override this limit (not recommended)\n' % (L, mx))


def direct(path, internal):
    with open(path, "w") as f:
        if internal is None:
            f.write('Traceback (most recent call last):\n  ... AttachNotSupportedException\n')
        else:
            json.dump({"pid": 1, "nmt": {"Internal": {"reserved": internal, "committed": internal}}}, f)


def arm(d, dh, da, warns=(), raw_warn=""):
    os.makedirs(d, exist_ok=True)
    direct(os.path.join(d, "base.direct.json"), BASEI)
    direct(os.path.join(d, "hold.direct.json"), None if dh is None else BASEI + dh)
    direct(os.path.join(d, "after.direct.json"), BASEI + da)
    with open(os.path.join(d, "warn.txt"), "w") as f:
        for L, mx in warns:
            f.write(wline(L, mx))
        f.write(raw_warn)


def session(root, tag, key, start_ok=True):
    S = os.path.join(root, tag)
    os.makedirs(S, exist_ok=True)
    with open(os.path.join(S, "hbase-site.xml"), "w") as f:
        f.write("<configuration>\n")
        if key is not None:
            f.write("  <property><name>hbase.ipc.max.request.size</name><value>%d</value></property>\n" % key)
        f.write("</configuration>\n")
    with open(os.path.join(S, "start.txt"), "w") as f:
        f.write("-XX:MaxDirectMemorySize=%d\n-XX:NativeMemoryTracking=summary\n" % (1610612736 if start_ok else 1))
    return S


def build(root, mod):
    S = session(root, "IC", M)
    arm(os.path.join(S, "w2a"), mod.get("w2a", M + 8 * MIB), 4 * MIB)
    arm(os.path.join(S, "w2b"), mod.get("w2b", 4 * MIB), 4 * MIB, mod.get("w2b_warn", [(M + 1, M)]),
        mod.get("w2b_raw", ""))
    arm(os.path.join(S, "w2c"), mod.get("w2c", 4 * M + 32 * MIB), 16 * MIB)
    w1 = os.path.join(S, "w1")
    os.makedirs(w1, exist_ok=True)
    with open(os.path.join(w1, "put-1-n24.out"), "w") as f:
        f.write("SLF4J: noise\nRESULT ok ncells=24 ms=900\n")
    with open(os.path.join(w1, "put-2-n40.out"), "w") as f:
        f.write("RESULT %s ncells=40 ms=800 %s\n" % (mod.get("over", "fail"),
                "org.apache.hadoop.hbase.exceptions.RequestTooBigException: RPC data length ..."))
    with open(os.path.join(w1, "warn.txt"), "w") as f:
        for L, mx in mod.get("w1_warn", [(40 * MIB + 2600, M)]):
            f.write(wline(L, mx))
    with open(os.path.join(w1, "jmx-before.txt"), "w") as f:
        f.write("JMX ms=1 receivedBytes=1000 requestTooBig=2 RequestSize_max=0 RequestSize_num_ops=1 "
                "nettyDirectMemoryUsage=1 numOpenConnections=1\n")
    with open(os.path.join(w1, "jmx-after.txt"), "w") as f:
        f.write("JMX ms=2 receivedBytes=%s requestTooBig=3 RequestSize_max=0 RequestSize_num_ops=9 "
                "nettyDirectMemoryUsage=1 numOpenConnections=1\n" % mod.get("rb_after", 1000 + 24 * MIB + 5000))
    if not mod.get("no_icd"):
        S2 = session(root, "ICD", None)
        arm(os.path.join(S2, "w2d"), mod.get("w2d", 48 * MIB + 8 * MIB), 4 * MIB)


CASES = {
    "pass": ({}, "Confirmed - caps"),
    "refute-w2b-buffered": ({"w2b": M + 4 * MIB, "w2b_warn": []}, "Refuted"),
    "refute-over-put-ok": ({"over": "ok", "w1_warn": [], "rb_after": 1000 + 64 * MIB}, "Refuted"),
    "control-flat": ({"w2d": 4 * MIB}, "Not confirmed"),
    "w2c-band-miss": ({"w2c": 4 * M + 48 * MIB}, "Not confirmed"),
    "nmt-NA-and-jmx-NA": ({"w2a": None, "rb_after": "NA"}, "Not confirmed"),
    # malformed: the w2b WARN appears only as an echoed line without the WARN level -> not counted -> band fails
    "malformed-warn": ({"w2b_warn": [], "w2b_raw": "echo: RPC data length of 33554433 received from x is greater "
                                                   "than max allowed 33554432.\nRESULT\n"}, "Not confirmed"),
    "missing-session": ({"no_icd": True}, "Not confirmed"),
}
base = os.path.join(H, "known-answer", "cluster")
shutil.rmtree(base, ignore_errors=True)
bad = 0
for name, (mod, exp) in CASES.items():
    root = os.path.join(base, name)
    build(root, mod)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        got = analyze_cluster.main(root, "instcheck")
    ok = got == exp
    bad += not ok
    print("%-4s %-22s expected=%-18s got=%s" % ("OK" if ok else "BAD", name, exp, got))
print("known-answer cluster: %d/%d OK" % (len(CASES) - bad, len(CASES)))
sys.exit(1 if bad else 0)
