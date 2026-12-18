#!/usr/bin/env python3
"""smoke-check-report.py OUT/<run>: parser-coverage checklist of the uncounted smoke (smoke-check.sh; QUESTIONS.md
Q26). For each real-format input it says whether the parser found it and shows the parsed values to inspect by hand.
"ok" means "parsed", not "passed": this smoke gives no verdict and its outcome changes no rule."""
import json, os, sys


def j(d, n):
    p = os.path.join(d, n + ".json")
    return json.load(open(p)) if os.path.exists(p) else {}


def line(ok, what, val):
    print("%-5s %-58s %s" % ("ok" if ok else "CHECK", what, val))


def main():
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    d = sys.argv[1]
    ep, pr, ld, hd, dr, rf, gc, fp = (j(d, n) for n in
                                      ("endpoint", "probe", "load", "held", "drift", "refusals", "gccost", "fingerprint"))
    print("# parser coverage: %s" % os.path.basename(os.path.normpath(d)))
    line(ep.get("status") == "measured" and "logs/nm.log" in ep.get("sources", []), "endpoint: logs/nm.log read",
         "E=%s kinds=%s sources=%s" % (ep.get("E"), ep.get("kinds"), ep.get("sources")))
    h8 = any(c["component"] == "H-B8 fetch" for c in ld.get("components", []))
    for p, v in sorted(pr.get("probes", {}).items()):
        if p == "probe-victim.log" and h8 and str(v.get("reason", "")).startswith("missing input"):
            print("%-5s %-58s %s" % ("-", "probe: %s" % p, "absent, expected when VICTIMJOBS=0 (no victim probe in "
                                                           "this H-B8 run)"))
            continue
        line(v.get("status") == "measured", "probe: %s" % p, "ops=%s P=%s p50=%s p99=%s" % (
            v.get("ops"), v.get("P"), v.get("p50"), v.get("p99")))
    for c in ld.get("components", []):
        ps = c.get("per_second", {})
        src = c.get("source")
        ok = c.get("fully_issued") is not None and (c["component"] != "H-B8 fetch" or (src == "attacker-b8.log" and ps))
        line(ok, "load: %s (%s)" % (c["component"], src), "issued=%s per-second rows=%s counts=%s (%s)" % (
            c.get("fully_issued"), ps.get("rows"), ld.get("counts"), ld.get("counts_why")))
        if c["component"] == "H-B8 fetch" and c.get("fully_issued") is False and c.get("late", 0) > 0 and \
                rf.get("ledger_actions", {}).get("DIAG_DUMP_START", 0) + (1 if fp.get("dump") else 0) > 0:
            print("      note: late=%s: the diagnostic dumpHeap(live) stop-the-world pause made the open-loop attacker "
                  "fall behind (IxFloodOL counts a request > 1 s late). Expected in a fingerprint run (not counted for "
                  "E); not a parser problem." % c.get("late"))
    cols = hd.get("collections", [])
    line(hd.get("status") == "measured" and hd.get("collector") == "Parallel" and cols,
         "held: nm-gc.log Parallel Full GC records in the window",
         "collector=%s in window=%s of %s causes=%s" % (hd.get("collector"), hd.get("old_gen_collections_in_window"),
                                                        hd.get("old_gen_collections_in_log"),
                                                        sorted({c["cause"] for c in cols})))
    line("diag_dump_gc" in hd, "held: the dumpHeap(live) GC ('Heap Dump Initiated GC')", hd.get("diag_dump_gc"))
    sj = hd.get("summary_json")
    line(bool(sj and sj.get("agrees")), "held: agrees with the harness summary.json", sj)
    line(hd.get("status") == "measured", "held: result (not a verdict)", "%s max_old_after=%s threshold=%s" % (
        hd.get("result"), hd.get("max_old_after"), hd.get("threshold")))
    line(dr.get("ledger_rows_source") == "ledger.csv" and dr.get("a", {}).get("recount_source") == "ledger-recount.log",
         "drift: ledger.csv + ledger-recount.log", "points=%s a=%s b=%s" % (
             dr.get("quiescent_points"), dr.get("a", {}).get("status"), dr.get("b", {}).get("status")))
    for r in dr.get("a", {}).get("rows", []):
        print("      drift (a) %s %s: held=%s recount=%s diff=%s -> %s" % (
            r.get("kind"), r.get("site"), r.get("held"), r.get("recount"), r.get("diff"), r.get("result")))
    line(rf.get("status") == "measured" and rf.get("consistent_with_a18_summary"), "refusals: ledger.log + a18-summary",
         "total=%s evictions att/coll=%s/%s actions=%s" % (
             rf.get("refusals_total"), rf.get("evictions", {}).get("attacker", {}).get("count"),
             rf.get("evictions", {}).get("collateral", {}).get("count"), rf.get("ledger_actions")))
    line(gc.get("gc_log", {}).get("status") == "measured", "gccost: System.gc() records in nm-gc.log",
         json.dumps(gc.get("gc_log"), sort_keys=True)[:200])
    f = fp.get("fingerprint", {})
    line(fp.get("status") == "measured" and f.get("roots", 0) > 0, "fingerprint: dump read, roots found",
         "roots=%s objects=%s holder=%s unfollowed_refs=%s" % (f.get("roots"), f.get("objects"), f.get("holder_bytes"),
                                                               f.get("unfollowed_refs")))
    ub = f.get("unfollowed_by_field", {})
    line(f.get("unfollowed_unexpected_targets", 1) == 0, "fingerprint: unfollowed refs only to expected classes",
         "unfollowed=%s unexpected targets=%s (expected classes: %s)" % (
             f.get("unfollowed_refs"), f.get("unfollowed_unexpected_targets"), f.get("expected_unfollowed_classes")))
    lo = f.get("ledger_overhead")
    if lo is not None:
        print("%-5s %-58s %s" % ("-", "fingerprint: ledger's own memory overhead (not holder)",
                                 "%s B = %s %% of holder %s" % (lo["bytes"], lo["pct_of_holder"], lo["by_class"])))
    for k, v in sorted(ub.items()):
        for c, t in sorted(v["target_classes"].items()):
            print("      unfollowed %-66s -> %-28s %8d objects %12d B shallow%s" % (
                k, c, t["objects"], t["shallow_bytes"], "" if t["expected"] else "  UNEXPECTED"))
    for k, v in sorted(f.get("by_class", {}).items()):
        print("      by class %-70s %8d objects %14d B" % (k, v["count"], v["bytes"]))
    for a in f.get("array_fingerprints", []):
        print("      array fingerprint %s >= %d: %d arrays, %d B, top lengths %s" % (
            a["type"], a["min_len"], a["count"], a["bytes"], a["top_lengths"]))
    line(fp.get("status") == "measured", "fingerprint: rule result and size check (not a verdict)",
         "%s held_before=%s limit_before=%s rel.error=%s%s" % (
             fp.get("result"), fp.get("held_before", {}).get("family_held"), fp.get("limit_before"),
             fp.get("size_check", {}).get("relative_error"), "" if fp.get("status") == "measured"
             else " reason=%s" % fp.get("reason")))
    print("\nInspect by hand: by-class list against the hooks (all holder classes present, nothing unexpected), "
          "unfollowed_refs (a large count = a class missing from fingerprint-specs.json), the size-check relative "
          "error, and the held collections' causes.")


if __name__ == "__main__":
    main()
