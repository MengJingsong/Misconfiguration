#!/usr/bin/env python3
"""Frozen predictions (A3, A8) computed from source arithmetic only (no readings).
h = Mutation.heapSize() of the workload put (instrument check HeapSizeCheck.java, deterministic).
Chunk per submit: RequestRowsChecker (<2048 rows/server) and RequestHeapSizeChecker (sum+h <= 4194304),
SimpleRequestController.java:470-517; one region server."""
MAXREQ, MAXROWS = 4194304, 2048

def chunk_rows(h):
    return min(MAXROWS, MAXREQ // h)

def unit():
    h, N = 1376, 20000
    cr = chunk_rows(h); C = cr * h
    out = {"h": h, "chunk_rows": cr, "C": C}
    for lab, L in (("U1", 65536), ("U2", 524288), ("U3", 2097152), ("U4", 8388608), ("U5", 65536)):
        fl = L // h; rpf = fl + 1
        if rpf <= cr:   # whole buffer drains in one submit
            flushes = N // rpf; minaf = 0
        else:
            flushes = 1 + (N - rpf) // cr; minaf = (rpf - cr) * h
        out[lab] = dict(L=L, maxAfter=fl * h, minAfterFill=minaf, flushes=flushes,
                        peak_max=L + h, peak_min=(L - C) if rpf > cr else None, rows=N)
    out["U6"] = dict(L=65536, maxAfter_max=65536, peak_min=4096 * h - C, peak_max=4096 * h, rows=4096)
    return out

def cluster():
    h, total, cp = 10592, 536870912, 33554432
    cr = chunk_rows(h); C = cr * h
    n = total // h; per = cp // h; K = n // per
    runs = {"C0": 2097152, "C1": 16777216, "C2": 67108864, "C3": 268435456, "C4": 1073741824}
    out = {"h": h, "chunk_rows": cr, "C": C, "n": n, "perCp": per, "K": K, "runs": {}}
    for r, L in runs.items():
        fl = L // h; rpf = fl + 1
        rows = []
        for k in range(1, K + 1):
            i = k * per
            if i < rpf:
                b = i
            elif rpf <= cr:
                b = i % rpf
            else:
                b = (rpf - cr) + ((i - rpf) % cr)
            rows.append((k, i, b, b * h))
        out["runs"][r] = dict(L=L, rpf=rpf, fill_k=next((k for k, i, b, c in rows if i >= rpf), None), cps=rows)
    return out

if __name__ == "__main__":
    import json, sys
    u, c = unit(), cluster()
    if "--json" in sys.argv:
        print(json.dumps({"unit": u, "cluster": c})); sys.exit()
    print("UNIT h=%d chunk_rows=%d C=%d" % (u["h"], u["chunk_rows"], u["C"]))
    for lab in ("U1", "U2", "U3", "U4", "U5"):
        d = u[lab]
        print("  %s L=%d maxAfter=%d minAfterFill=%d flushes=%d (+-1) sampledPeak<=%d%s rows=%d" % (
            lab, d["L"], d["maxAfter"], d["minAfterFill"], d["flushes"], d["peak_max"],
            "" if d["peak_min"] is None else " and >%d" % d["peak_min"], d["rows"]))
    d = u["U6"]; print("  U6 L=65536 maxAfter<=%d sampledPeak in [%d, %d] rows=%d" % (d["maxAfter_max"], d["peak_min"], d["peak_max"], d["rows"]))
    print("CLUSTER h=%d chunk_rows=%d C=%d n=%d perCp=%d K=%d" % (c["h"], c["chunk_rows"], c["C"], c["n"], c["perCp"], c["K"]))
    for r, d in c["runs"].items():
        print("  %s L=%d rpf=%d first-k-after-fill=%s" % (r, d["L"], d["rpf"], d["fill_k"]))
        print("    k: cur/h = " + " ".join("%d:%d" % (k, b) for k, i, b, cb in d["cps"]))
