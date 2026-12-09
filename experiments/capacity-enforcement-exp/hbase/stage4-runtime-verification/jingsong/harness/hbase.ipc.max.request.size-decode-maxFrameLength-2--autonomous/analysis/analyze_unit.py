#!/usr/bin/env python3
"""Stage-4 o56 unit-tier analysis (B2f/B2g as amended A2; frozen with the design).

Usage: analyze_unit.py <lines.txt> <limits MiB, comma-separated, e.g. 4,16,64>

<lines.txt> is the ordered extract of TestO56MaxRequestSize-output.txt made by unit-run.sh (O56 probe lines, the
server's 'RPC data length of' WARN lines and the 'for buffer allocation' lines, in file order). Each WARN line is
attributed to the arm whose 'O56 ARM-START' line precedes it. Only lines that match the strict patterns below count;
anything else (an echoed source line, a marker without fields) is ignored and listed as 'IGNORED'.

Frozen bands per limit M (bytes), 1 MiB = 1048576, 256 KiB = 262144:
  S-under : M <= d_stable <= M + 4 MiB + 256 KiB ; d_peak <= 2M + 8 MiB ; response == 'none'
  S-over  : d_peak < 1 MiB ; d_stable < 256 KiB ; response not 'OK...' ; exactly 1 WARN naming (M+1, M)
  F-eq    : response == 'OK callId=1'
  F-over  : response not 'OK...' ; exactly 1 WARN naming (M+1, M)
  K4      : 4M <= d_stable <= 4(M + 4 MiB + 256 KiB)
  release : |delta_after_close| <= 256 KiB for every arm except the warm-up (B2h)
Validity (any failure -> Not confirmed): KA line alloc_delta == expected and release_delta == 0; for every limit an
'O56 SERVER' line with class NettyRpcServer and maxRequestSize == M; one 'UnpooledByteBufAllocator for buffer
allocation' line per server; every (limit, arm) present exactly once.
Verdict (A2 mapping): Refuted if any S-over/F-over response starts with 'OK', or any S-over d_stable >= M/2;
otherwise Confirmed - caps if every band and validity check passes; otherwise Not confirmed.
"""
import re
import sys

MIB, KIB = 1048576, 1024
ARMS = ["S-under", "S-over", "F-eq", "F-over", "K4"]
P = {
    "start": re.compile(r"O56 ARM-START limit=(\d+) arm=(\S+) L=(\d+) B=(\d+) k=(\d+) base=(-?\d+) t_ms=(\d+)\s*$"),
    "result": re.compile(r"O56 RESULT impl=(\w+) limit=(\d+) arm=(\S+) L=(\d+) B=(\d+) k=(\d+) delta_stable=(-?\d+) "
                         r"delta_peak=(-?\d+) response=(.*) written=(\d+)\s*$"),
    "release": re.compile(r"O56 RELEASE limit=(\d+) arm=(\S+) delta_after_close=(-?\d+)\s*$"),
    "warn": re.compile(r"\bWARN\b.*RPC data length of (\d+) received from \S+ is greater than max allowed (\d+)\."),
    "ka": re.compile(r"O56 KA alloc_delta=(-?\d+) release_delta=(-?\d+) expected=(\d+)\s*$"),
    "server": re.compile(r"O56 SERVER limit=(\d+) name=\S+ class=(\w+) maxRequestSize=(\d+) port=\d+\s*$"),
    "alloc": re.compile(r"Using \S*UnpooledByteBufAllocator for buffer allocation"),
    "limits": re.compile(r"O56 LIMITS o56\.limits=(\S+) "),
}


def main(path, limits_mib):
    limits = [int(x) * MIB for x in limits_mib.split(",")]
    arms, cur, ka, servers, nalloc, ignored = {}, None, None, {}, 0, []
    try:
        lines = open(path, errors="replace").read().splitlines()
    except OSError as e:
        print("MISSING input %s: %s" % (path, e))
        lines = []
    for ln in lines:
        m = P["start"].search(ln)
        if m:
            cur = (int(m.group(1)), m.group(2))
            a = arms.setdefault(cur, {"n_start": 0, "warn": []})
            a["n_start"] += 1
            continue
        m = P["result"].search(ln)
        if m:
            key = (int(m.group(2)), m.group(3))
            a = arms.setdefault(key, {"n_start": 0, "warn": []})
            a.update(impl=m.group(1), L=int(m.group(4)), B=int(m.group(5)), k=int(m.group(6)),
                     ds=int(m.group(7)), dp=int(m.group(8)), resp=m.group(9).strip(), written=int(m.group(10)))
            a["n_result"] = a.get("n_result", 0) + 1
            continue
        m = P["release"].search(ln)
        if m:
            arms.setdefault((int(m.group(1)), m.group(2)), {"n_start": 0, "warn": []})["after"] = int(m.group(3))
            continue
        m = P["warn"].search(ln)
        if m:
            if cur is None:
                ignored.append("WARN before any arm: " + ln[:160])
            else:
                arms[cur]["warn"].append((int(m.group(1)), int(m.group(2))))
            continue
        m = P["ka"].search(ln)
        if m:
            ka = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
            continue
        m = P["server"].search(ln)
        if m:
            servers[int(m.group(1))] = (m.group(2), int(m.group(3)))
            continue
        if P["alloc"].search(ln):
            nalloc += 1
            continue
        if P["limits"].search(ln) or "O56 DONE" in ln:
            continue
        ignored.append(ln[:160])

    fails, refute, valid = [], [], []

    def chk(name, ok, val):
        print("CHECK %-38s %-60s %s" % (name, val, "PASS" if ok else "FAIL"))
        if not ok:
            fails.append(name)

    # validity
    if ka is None:
        valid.append("no KA line")
    elif not (ka[0] == ka[2] and ka[1] == 0):
        valid.append("KA %s" % (ka,))
    print("VALID KA %s" % (ka,))
    for M in limits:
        sv = servers.get(M)
        print("VALID SERVER limit=%d %s" % (M, sv))
        if sv is None or sv[0] != "NettyRpcServer" or sv[1] != M:
            valid.append("server limit=%d %s" % (M, sv))
    print("VALID unpooled-allocator lines=%d servers=%d" % (nalloc, len(limits)))
    if nalloc < len(limits):
        valid.append("allocator lines %d < %d" % (nalloc, len(limits)))

    for M in limits:
        for arm in ARMS:
            a = arms.get((M, arm))
            tag = "M=%dMiB %s" % (M // MIB, arm)
            if not a or a.get("n_result") != 1 or a.get("n_start") != 1 or "after" not in a:
                valid.append("missing/duplicate %s: %s" % (tag, a))
                print("MISSING %s %s" % (tag, a))
                continue
            ds, dp, resp, w = a["ds"], a["dp"], a["resp"], a["warn"]
            print("READ %s L=%d B=%d k=%d d_stable=%d (%.3f MiB) d_peak=%d (%.3f MiB) response=%s written=%d "
                  "warn=%s after=%d" % (tag, a["L"], a["B"], a["k"], ds, ds / MIB, dp, dp / MIB, resp, a["written"],
                                        w, a["after"]))
            if arm == "S-under":
                chk(tag + " d_stable", M <= ds <= M + 4 * MIB + 256 * KIB, "%d in [%d, %d]" % (ds, M, M + 4 * MIB + 256 * KIB))
                chk(tag + " d_peak", dp <= 2 * M + 8 * MIB, "%d <= %d" % (dp, 2 * M + 8 * MIB))
                chk(tag + " response", resp == "none", resp)
            elif arm == "S-over":
                chk(tag + " d_peak", dp < MIB, "%d < %d" % (dp, MIB))
                chk(tag + " d_stable", ds < 256 * KIB, "%d < %d" % (ds, 256 * KIB))
                chk(tag + " response not OK", not resp.startswith("OK"), resp)
                chk(tag + " WARN", w == [(M + 1, M)], "%s == [(%d, %d)]" % (w, M + 1, M))
                if resp.startswith("OK"):
                    refute.append(tag + " accepted (response OK)")
                if ds >= M / 2:
                    refute.append(tag + " body buffered (d_stable >= M/2)")
            elif arm == "F-eq":
                chk(tag + " response", resp == "OK callId=1", resp)
            elif arm == "F-over":
                chk(tag + " response not OK", not resp.startswith("OK"), resp)
                chk(tag + " WARN", w == [(M + 1, M)], "%s == [(%d, %d)]" % (w, M + 1, M))
                if resp.startswith("OK"):
                    refute.append(tag + " accepted (response OK)")
            elif arm == "K4":
                hi = 4 * (M + 4 * MIB + 256 * KIB)
                chk(tag + " d_stable", 4 * M <= ds <= hi, "%d in [%d, %d]" % (ds, 4 * M, hi))
            chk(tag + " release", abs(a["after"]) <= 256 * KIB, "|%d| <= %d" % (a["after"], 256 * KIB))
    for x in ignored:
        print("IGNORED " + x)
    print("SUMMARY band_fails=%d validity_fails=%d refuting=%d" % (len(fails), len(valid), len(refute)))
    for v in valid:
        print("VALIDITY-FAIL " + v)
    for r in refute:
        print("REFUTING " + r)
    if refute:
        verdict = "Refuted"
    elif not fails and not valid:
        verdict = "Confirmed - caps"
    else:
        verdict = "Not confirmed"
    print("VERDICT unit: " + verdict)
    return verdict


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
