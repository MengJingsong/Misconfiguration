#!/usr/bin/env python3
"""Known-answer inputs for analyze_unit.py (o56). Writes known-answer/unit/<case>.txt and checks each verdict.
Usage: known_answer_unit.py <harness-dir>"""
import contextlib
import io
import os
import sys

H = sys.argv[1]
sys.path.insert(0, os.path.join(H, "analysis"))
import analyze_unit  # noqa: E402

MIB = 1048576
PFX = "2026-12-09T03:07:24,000 INFO  [Main] ipc.TestO56MaxRequestSize(72): "
WPFX = "2026-12-09T03:07:25,647 WARN  [NettyRpcServer-2-2] ipc.NettyRpcFrameDecoder(85): "


def warn(L, M):
    return WPFX + ('RPC data length of %d received from 127.0.0.1 is greater than max allowed %d. Set '
                   '"hbase.ipc.max.request.size" on server to override this limit (not recommended)' % (L, M))


def arm(M, name, L, B, k, ds, dp, resp, written, w=0, after=0):
    out = [PFX + "O56 ARM-START limit=%d arm=%s L=%d B=%d k=%d base=0 t_ms=1" % (M, name, L, B, k)]
    out += [warn(L, M)] * w
    out.append(PFX + "O56 RESULT impl=netty limit=%d arm=%s L=%d B=%d k=%d delta_stable=%d delta_peak=%d "
                     "response=%s written=%d" % (M, name, L, B, k, ds, dp, resp, written))
    out.append(PFX + "O56 RELEASE limit=%d arm=%s delta_after_close=%d" % (M, name, after))
    return out


def good(M, mod=None):
    mod = mod or {}
    rtb = "EXCEPTION org.apache.hadoop.hbase.exceptions.RequestTooBigException"
    a = {
        "warmup": (M + 1, 65536, 1, 0, 2048, rtb, 65540, 1),
        "S-under": (M, M - 1, 1, M + 4 * MIB, M + 4 * MIB, "none", M + 3, 0),
        "S-over": (M + 1, M, 1, 0, 2048, rtb, 2555919, 1),
        "F-eq": (M, M, 1, 0, M + 4 * MIB, "OK callId=1", M + 4, 0),
        "F-over": (M + 1, M + 1, 1, 0, 2048, rtb, 2555925, 1),
        "K4": (M, M - 1, 4, 4 * (M + 4 * MIB), 4 * (M + 4 * MIB), "none", M + 3, 0),
    }
    a.update(mod)
    lines = [PFX + "O56 SERVER limit=%d name=o56-%d class=NettyRpcServer maxRequestSize=%d port=1" % (M, M // MIB, M),
             PFX.replace("TestO56MaxRequestSize(72)", "NettyRpcServer(297)") +
             "Using org.apache.hbase.thirdparty.io.netty.buffer.UnpooledByteBufAllocator for buffer allocation"]
    for name in ["warmup", "S-under", "S-over", "F-eq", "F-over", "K4"]:
        if name in a and a[name] is not None:
            L, B, k, ds, dp, resp, wr, w = a[name]
            lines += arm(M, name, L, B, k, ds, dp, resp, wr, w)
    return lines


HEAD = [PFX + "O56 LIMITS o56.limits=4,16 o56.impl=null",
        PFX + "O56 KA alloc_delta=1048576 release_delta=0 expected=1048576"]
M4, M16 = 4 * MIB, 16 * MIB
CASES = {
    "pass": (HEAD + good(M4) + good(M16) + [PFX + "O56 DONE"], "Confirmed - caps"),
    "refute-over-accepted": (HEAD + good(M4) + good(M16, {"S-over": (M16 + 1, M16, 1, 0, 2048, "OK callId=1", M16 + 4, 0)}),
                             "Refuted"),
    "refute-over-buffered": (HEAD + good(M4) + good(M16, {"S-over": (M16 + 1, M16, 1, M16 + 4 * MIB, M16 + 4 * MIB, "none",
                                                                     M16 + 4, 1)}), "Refuted"),
    "k4-band-miss": (HEAD + good(M4) + good(M16, {"K4": (M16, M16 - 1, 4, 4 * M16 + 20 * MIB, 4 * M16 + 20 * MIB, "none",
                                                         M16 + 3, 0)}), "Not confirmed"),
    "instrument-miss-flat": (HEAD + good(M4, {"S-under": (M4, M4 - 1, 1, 0, 0, "none", M4 + 3, 0)}) + good(M16),
                             "Not confirmed"),
    # malformed: an echoed source line quoting the WARN text (no WARN level), a RESULT marker without fields, and
    # the F-over arm missing its WARN line (only the echo) -> its WARN band fails; F-eq missing entirely
    "malformed-missing": (HEAD + good(M4) + [l for l in good(M16, {"F-eq": None,
                                                                   "F-over": (M16 + 1, M16 + 1, 1, 0, 2048, "EOF/x", 9, 0)})] +
                          [PFX + 'source echo: LOG.warn("RPC data length of 16777217 received from x is greater than max allowed 16777216.")',
                           PFX + "O56 RESULT", ], "Not confirmed"),
    "ka-wrong": ([HEAD[0], PFX + "O56 KA alloc_delta=0 release_delta=0 expected=1048576"] + good(M4) + good(M16),
                 "Not confirmed"),
    "empty-file": ([], "Not confirmed"),
}
os.makedirs(os.path.join(H, "known-answer", "unit"), exist_ok=True)
bad = 0
for name, (lines, exp) in CASES.items():
    p = os.path.join(H, "known-answer", "unit", name + ".txt")
    with open(p, "w") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        got = analyze_unit.main(p, "4,16")
    ok = got == exp
    bad += not ok
    print("%-4s %-24s expected=%-18s got=%s" % ("OK" if ok else "BAD", name, exp, got))
print("known-answer unit: %d/%d OK" % (len(CASES) - bad, len(CASES)))
sys.exit(1 if bad else 0)
