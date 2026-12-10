#!/usr/bin/env python3
"""Stage-4 harness, order 83, case hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous.
Checks the unit-tier readings (target/sms-readings.txt) against the frozen B2f/B2g bands as amended (A3, A4).
usage: python3 -I check-unit.py <sms-readings.txt>
Prints one PASS/MISS line per band and a final 'VERDICT <row>' line (A4 verdict table)."""
import math
import re
import sys

kv = lambda s: dict(re.findall(r"(\w+)=(\S+)", s))


def main(path):
    runs, calls, loaded, problems, bad = {}, {}, {}, None, 0
    for ln in open(path).read().splitlines():
        try:
            if ln.startswith("RUN "):
                d = kv(ln)
                runs[d["run"]] = d
            elif ln.startswith("CALL "):
                d = kv(ln)
                calls.setdefault(d["run"], []).append({k: int(v) for k, v in d.items() if k != "run"})
            elif ln.startswith("LOADED "):
                d = kv(ln)
                loaded[d["table"]] = d
            elif ln.startswith("PROBLEMS"):
                problems = ln
            if ln.startswith(("ENV", "CONF", "LOADED", "LIMIT", "CELLCLASSES", "END", "PROBLEMS")):
                print("INFO " + ln)
        except (KeyError, ValueError) as e:
            bad += 1
            print("INFO malformed line ignored: %r (%s)" % (ln[:120], e))
    res = []

    def check(name, ok, note=""):
        res.append((name, bool(ok)))
        print(("PASS " if ok else "MISS ") + name + (": " + note if note else ""))
        return ok

    if "capProbe" not in loaded or "capProbeWide" not in loaded or not runs:
        print("MISS validity: readings incomplete (LOADED/RUN lines missing)")
        print("VERDICT Invalid (no readings)")
        return
    rows = int(loaded["capProbe"]["cells"])
    wide = int(loaded["capProbeWide"]["cells"])
    big = 1 << 40
    validity = []
    validity.append(check("validity: one region per table, no store file (memstore only)",
                          all(loaded[t]["regions"] == "1" and loaded[t]["storeFiles"] == "0" for t in loaded)))
    caps, middles, control, other = [], [], [], []
    rowsig = {}
    for arm in sorted(runs):
        r, cs = runs[arm], calls.get(arm, [])
        setL, clientM = int(r["setL"]), int(r["clientM"])
        L = min(setL, clientM)
        iswide = r["table"] == "capProbeWide"
        total = wide if iswide else rows
        validity.append(check(arm + " all cells returned (%d)" % total, int(r["cells"]) == total and
                              int(r["cells"]) == int(r["expectCells"]), "cells=%s" % r["cells"]))
        validity.append(check(arm + " server L read back = set L (during and after the scan)",
                              int(r["reflectedL"]) == setL and int(r["reflectedAfter"]) == setL,
                              "reflected=%s/%s" % (r["reflectedL"], r["reflectedAfter"])))
        if not cs:
            check(arm + " observer saw calls", False)
            continue
        h = max(c["maxCellHeap"] for c in cs)
        k = math.ceil(L / h)
        sw_lo, sw_hi = (25, 27) if iswide else (12, 14)
        print("INFO %s L=%d h=%d k=%d calls=%d cells/call=%s rpcCalls(client)=%s bytesInResults=%s sumHeap=%d" % (
            arm, L, h, k, len(cs), [c["cells"] for c in cs][:12] + (["..."] if len(cs) > 12 else []),
            r["rpcCalls"], r["bytesInResults"], sum(c["heap"] for c in cs)))
        rowsig[arm] = [c["cells"] for c in cs]
        if r["rowFilter"] == "true":  # U9: B2f bypass (b)
            other.append(check(arm + " row filter: one call carrying the whole %d-cell row (heap >= L + h)" % total,
                               len(cs) == 1 and cs[0]["cells"] == total and cs[0]["heap"] >= L + h,
                               "calls=%d cells=%s heap=%s" % (len(cs), cs[0]["cells"], cs[0]["heap"])))
            continue
        if L >= rows * h:  # U4: the key does not bind (A3)
            other.append(check(arm + " L > table: 2 calls, the first ends at the pread switch (cum %d-%d), "
                               "the second carries the rest (>= %d cells)" % (sw_lo, sw_hi, total - sw_hi),
                               len(cs) == 2 and sw_lo <= cs[0]["cum"] <= sw_hi and cs[1]["cells"] >= total - sw_hi,
                               "cells/call=%s" % [c["cells"] for c in cs]))
            continue
        tgt = caps if setL <= clientM else control
        tgt.append(check(arm + " cap: every call heap < L + h (%d)" % (L + h),
                         all(c["heap"] < L + h for c in cs), "max heap=%d" % max(c["heap"] for c in cs)))
        sw = [i for i, c in enumerate(cs[:-1]) if sw_lo <= c["cum"] <= sw_hi and c["cells"] < k][:1]
        mids = [c for i, c in enumerate(cs[:-1]) if i not in sw]
        badm = [(c["idx"], c["cells"], c["heap"]) for c in mids if not (c["cells"] == k and L <= c["heap"] < L + h)]
        (middles if setL <= clientM else control).append(check(
            arm + " every non-final call except the pread-switch call: exactly k=%d cells, heap in [L, L + h)" % k,
            len(mids) > 0 and not badm,
            "middle calls=%d, switch call idx=%s, outside=%s" % (len(mids), sw, badm[:5])))
    # positive control matches the server-L arms (B2f: "the same numbers as the server-L rows")
    for s, c in (("U1", "U5"), ("U2", "U6"), ("U3", "U7")):
        if s in rowsig and c in rowsig:
            other.append(check("%s cells per call == %s cells per call" % (c, s), rowsig[s] == rowsig[c],
                                 "%d vs %d calls" % (len(rowsig[c]), len(rowsig[s]))))
    allok = all(ok for _, ok in res)
    capok = all(caps) and len(caps) > 0
    ctrlok = all(control) and len(control) > 0
    print("SUMMARY bands=%d pass=%d miss=%d malformed=%d" % (len(res), sum(ok for _, ok in res),
                                                              sum(not ok for _, ok in res), bad))
    bypass = any(n.startswith("U9") and ok for n, ok in res)
    if not all(validity):
        print("VERDICT Invalid (a validity check missed)")
    elif not ctrlok:
        print("VERDICT Not confirmed (client-Lc positive control did not chunk as predicted)")
    elif not capok:
        print("VERDICT Refuted (a call at a server L carried >= L + h with no filterRow filter)")
    elif allok:
        print("VERDICT Confirmed — %s" % ("caps only on some paths (bypass)" if bypass else "caps"))
    else:
        print("VERDICT Partial (cap holds; another band missed)")


if __name__ == "__main__":
    main(sys.argv[1])
