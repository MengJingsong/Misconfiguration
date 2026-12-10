#!/usr/bin/env python3
"""Stage-4 harness, order 83, case hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous.
Checks the cluster-tier readings against the frozen B3f/B3g bands as amended (A6, A7).
usage: python3 -I check-cluster.py <outdir> <NROWS>
<outdir> holds rpc.log (HoldObserver lines + ARM markers), <arm>.probe.out, <arm>.base.json / <arm>.held.json /
<arm>.held.txt for held arms. Prints one PASS/MISS line per band, INFO lines, and 'VERDICT <row>'."""
import json
import os
import re
import sys

B = 76000          # A6: one HFile data block, uncompressed (<= 64 KiB + one 10,275-byte cell + checksums)
NOISE = 4 << 20    # A6: live-heap [B noise allowance between two idle-RS readings (stated, not fitted)
TB_SWITCH = 14     # A6: the pread->stream switch ends the first RPC after <= 14 rows (13 by source)
WANT = {"W0": 8388608, "A8": 8388608, "B8": 8388608, "A1": 1048576, "A100": 104857600, "A2G": 2147483648,
        "PC": 2147483648, "REF": 2147483648, "I8": 8388608, "I1": 1048576, "I2G": 2147483648, "IPC": 2147483648}
kv = lambda s: dict(re.findall(r"(\w+)=(\S+)", s))


def want(arm):
    for p in sorted(WANT, key=len, reverse=True):
        if arm.startswith(p):
            return WANT[p]
    return None


def main(d, nrows):
    res, bad = [], 0

    def check(name, ok, note=""):
        res.append((name, bool(ok)))
        print(("PASS " if ok else "MISS ") + name + (": " + note if note else ""))
        return ok

    arms, cur = {}, None
    try:
        lines = open(os.path.join(d, "rpc.log")).read().splitlines()
    except OSError:
        lines = []
    for ln in lines:
        try:
            if ln.startswith("ARM ") and " start " in ln:
                f = ln.split()
                a = kv(ln)
                cur = f[1]
                arms[cur] = {"serverL": a["serverL"], "clientMax": int(a["clientMax"]), "held": a["held"] == "1",
                             "rpcs": [], "released": []}
            elif ln.startswith("ARM ") and " end " in ln:
                cur = None
            elif ln.startswith("RPC ") and cur:
                a = kv(ln)
                arms[cur]["rpcs"].append({k: int(a[k]) for k in ("heap", "data", "cells", "maxCellHeap")})
            elif ln.startswith("RELEASED ") and cur:
                arms[cur]["released"].append(ln)
        except (KeyError, ValueError, IndexError) as e:
            bad += 1
            print("INFO malformed line ignored: %r (%s)" % (ln[:100], e))
    if not arms:
        print("MISS validity: no ARM/RPC readings")
        print("VERDICT Invalid (no readings)")
        return
    validity, capped, middle, control, held, ref, online = [], [], [], [], [], [], []
    pattern8 = {}  # A7 'online change had no effect': the arm's middle RPCs follow the 8 MiB startup value
    for name, a in arms.items():
        if name == "W0":
            continue
        rp = a["rpcs"]
        sl = int(a["serverL"]) if a["serverL"].isdigit() else -1
        validity.append(check(name + " server L (/conf) = intended %s" % want(name), sl == want(name),
                              "serverL=%s" % a["serverL"]))
        probe = {}
        try:
            pl = open(os.path.join(d, name + ".probe.out")).read().splitlines()
            probe = kv(([l for l in pl if l.startswith("DONE ")] or [""])[0])
            onnext = [int(kv(l)["cells"]) for l in pl if l.startswith("ONNEXT ")]
            errs = [l for l in pl if l.startswith("ERROR")]
        except OSError:
            onnext, errs = [], ["no probe output"]
        sc = [r["cells"] for r in rp]
        validity.append(check(name + " probe: all %d cells, no error, client cells per response == server cells per "
                              "RPC" % nrows, probe.get("cells") == str(nrows) and not errs and onnext == sc,
                              "client cells=%s rpcs=%s errs=%d server rpcs=%d" % (probe.get("cells"), probe.get("rpcs"),
                                                                              len(errs), len(rp))))
        if not rp:
            continue
        h = max(r["maxCellHeap"] for r in rp)
        cm = a["clientMax"]
        L = min(sl, cm) if sl > 0 else cm
        blk = sl <= cm  # the block limit (maxQuotaResultSize = server L) applies only when the server key binds
        print("INFO %s L=%d (server %s, client %d) h=%d rpcs=%d cells/rpc=%s max heap=%d client maxSer=%s ms=%s" % (
            name, L, a["serverL"], cm, h, len(rp), sc[:8] + (["..."] if len(sc) > 8 else []),
            max(r["heap"] for r in rp), probe.get("maxSer"), probe.get("ms")))
        if L >= nrows * h:  # 2 GiB arms: uncapped reference
            ref.append(check(name + " L > table: one RPC carries all but the first <= %d rows" % TB_SWITCH,
                             max(sc) >= nrows - TB_SWITCH, "max cells/RPC=%d" % max(sc)))
        else:
            tgt = capped if blk else control
            tgt.append(check(name + " cap: every RPC heap operand < L + h (%d)" % (L + h),
                             all(r["heap"] < L + h for r in rp), "max=%d" % max(r["heap"] for r in rp)))
            lo = L - (B + h if blk else 0)
            mids = rp[2:-1]  # A6: RPC 1 ends at the pread->stream switch; RPC 2 follows the scanner re-open (cap only)
            pattern8[name] = len(mids) > 0 and all(8388608 - B - h <= r["heap"] < 8388608 + h for r in mids)
            out = [(i + 1, r["cells"], r["heap"]) for i, r in enumerate(mids) if not (lo <= r["heap"] < L + h)]
            (middle if blk else control).append(check(
                name + " every RPC except the first two and the last: heap in [%d, %d)" % (lo, L + h),
                len(mids) > 0 and not out, "middle=%d outside=%s" % (len(mids), out[:4])))
        if a["held"]:
            try:
                ht = open(os.path.join(d, name + ".held.txt")).read()
                hk = kv(ht)
                hop, hn = int(hk["heap"]), int(hk["n"])
                b0 = json.load(open(os.path.join(d, name + ".base.json")))
                b1 = json.load(open(os.path.join(d, name + ".held.json")))
                dB = b1["classes"]["[B"]["bytes"] - b0["classes"]["[B"]["bytes"]
                dT = b1["live_bytes"] - b0["live_bytes"]
                dK = (b1["classes"]["org.apache.hadoop.hbase.SizeCachedNoTagsKeyValue"]["instances"]
                      - b0["classes"]["org.apache.hadoop.hbase.SizeCachedNoTagsKeyValue"]["instances"])
            except (OSError, KeyError, ValueError, TypeError) as e:
                held.append(check(name + " held RS live heap readable", False, str(e)[:120]))
                continue
            print("INFO %s HELD rpc n=%d heap operand=%d cells=%s; live-heap delta: [B %d, Total %d (recorded), "
                  "SizeCachedNoTagsKeyValue instances %d" % (name, hn, hop, hk.get("cells"), dB, dT, dK))
            validity.append(check(name + " hold on the 2nd cell-bearing RPC", hn == 2 and len(a["released"]) == 1,
                                  "n=%d released=%d" % (hn, len(a["released"]))))
            held.append(check(name + " held RS live [B delta in [0.99*Hop - 4 MiB, Hop + 2B + 4 MiB] = [%d, %d]" % (
                0.99 * hop - NOISE, hop + 2 * B + NOISE), 0.99 * hop - NOISE <= dB <= hop + 2 * B + NOISE,
                "d[B=%d Hop=%d ratio=%.4f" % (dB, hop, dB / hop if hop else 0)))
    print("SUMMARY bands=%d pass=%d miss=%d malformed=%d" % (len(res), sum(ok for _, ok in res),
                                                              sum(not ok for _, ok in res), bad))
    if not all(validity):
        print("VERDICT Invalid (a validity check missed)")
    elif not control or not all(control):
        print("VERDICT Not confirmed (positive control: client 8 MiB not capped as predicted)")
    elif not all(capped):
        miss = [n.split()[0] for n, ok in res if not ok and "cap:" in n]
        a8ok = all(ok for n, ok in res if n.startswith("A8") and "cap:" in n)
        if a8ok and all(m.startswith(("A1", "A100")) and pattern8.get(m) for m in miss):
            print("VERDICT Partial (startup value capped, online change had no effect)")
        else:
            print("VERDICT Refuted (an RPC at a server-capped L carried >= L + h)")
    elif not all(held) or not all(ref):
        print("VERDICT Not confirmed (per-RPC operand capped, but held RS memory or the uncapped reference "
              "does not follow)")
    elif all(ok for _, ok in res):
        print("VERDICT Confirmed — caps")
    else:
        print("VERDICT Partial (cap holds; another band missed)")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
