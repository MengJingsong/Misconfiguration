#!/usr/bin/env python3
"""fingerprint.py: holder fingerprint and size check of one diagnostic run (DESIGN 5.1 "Holder fingerprint" and "Size
check"; F2-PACKAGE 3 "Diagnostic fingerprint runs": "Pass if the fingerprinted holder bytes <= 1.1 x ledger per-site
held + delta. Not counted for E.").

Inputs: the ledger's diagnostic dump (DIAG_HPROF=1: dumpHeap(live) the first time used >= 0.9 B; default
RUN_DIR/diag-0.9B.hprof), its DIAG_DUMP_START / DIAG_DUMP_DONE lines in ledger.log, ledger.csv, budget.json (delta),
fingerprint-specs.json (frozen per-family root classes and followed classes; the heap-dump walk is hprof.py, adapted from
the cases' hprof_scan.py / hprof_histo.py and the harness's h13-fit.py size model).
Holder bytes: the union of the objects reached from the family's roots (fingerprint-specs.json), sized with the ledger's
model (compressed oops). Ledger held: family_held of the family in the last ledger.csv row at or before
DIAG_DUMP_START ("before") and in the first row at or after DIAG_DUMP_DONE ("after"); the dump is a stop-the-world
VM operation between the two (QUESTIONS.md Q19).
Result: "pass" if holder <= 1.1 x held(before) + delta; "fail" if holder > 1.1 x held(after) + delta; otherwise
"inconclusive" (the verdict depends on charges taken between the two rows). Size check: relative error
(held(before) - holder) / holder, per family (the specs fingerprint families, not single sites).
The array-size fingerprint counts (arrays of a type and minimum length over the whole dump) are reported as well.
Not measured: no dump, no DIAG_DUMP lines, or no ledger rows around the dump.
Ledger bookkeeping (owner ruling 2026-12-17): objects of fingerprint-specs.json expected_unfollowed_classes
(a18.ledger.Charge, a18.ledger.Owner) are not holder bytes; they are reported apart as "ledger's own memory overhead"
(fingerprint.ledger_overhead: shallow bytes and % of holder), an input of the overhead section later.

Usage: fingerprint.py RUN_DIR --family H-B8|H-B13|H-C1 --budget budget.json [--specs fingerprint-specs.json]
                      [--hprof PATH] [--out fingerprint.json]
"""
import argparse, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402
import hprof as HP  # noqa: E402

SCRIPT = "fingerprint.py"
DIAG_NAME = "diag-0.9B.hprof"


def holder_bytes(h, spec):
    names = set(spec["follow_classes"])
    root_classes = [r["class"] for r in spec["roots"]]
    attach_classes = [a["class"] for a in spec.get("attach", [])]
    cids = []
    for n in set(root_classes) | names | set(attach_classes):
        cids.extend(h.cid_by_name.get(n, []))
    h.scan(cids)
    excl = set(spec.get("exclude_fields", []))
    roots = []
    for r in spec["roots"]:
        rc = set(h.cid_by_name.get(r["class"], []))
        cond = r.get("field_is")
        for oid, (cid, _) in h.inst.items():
            if cid not in rc:
                continue
            if cond:
                f = h.fields(oid)
                ok = True
                for fname, classes in cond.items():
                    v = f.get(fname, (None, 0))[1]
                    if not v or h.kind_name(v) not in classes:
                        ok = False
                if not ok:
                    continue
            roots.append(oid)
    roots.sort()
    reached, unfollowed = set(), 0
    unf = {}        # (referring class.field) -> [count, set of target oids]
    stack = []
    for oid in roots:
        if spec.get("count_roots", True):
            reached.add(oid)
        rf = spec.get("root_fields")
        rk = h.kind_name(oid)
        for fname, (t, v) in sorted(h.fields(oid).items()):
            if t != 2 or not v or fname in excl or (rf is not None and fname not in rf):
                continue
            stack.append((v, rk, fname))
    while stack:
        v, rk, fname = stack.pop()
        if v in reached:
            continue
        if v in h.parr:
            reached.add(v)
            continue
        if v in h.inst and h.kind_name(v) in names:
            reached.add(v)
            vk = h.kind_name(v)
            for f2, (t, w) in h.fields(v).items():
                if t == 2 and w and f2 not in excl and w not in reached:
                    stack.append((w, vk, f2))
            continue
        unfollowed += 1
        u = unf.setdefault("%s.%s" % (rk, fname), [0, set()])
        u[0] += 1
        u[1].add(v)
    for a in spec.get("attach", []):
        ac = set(h.cid_by_name.get(a["class"], []))
        for oid, (cid, _) in list(h.inst.items()):
            if cid in ac and oid not in reached:
                v = h.fields(oid).get(a["field"], (None, 0))[1]
                if v and v in reached:
                    reached.add(oid)
    by = {}
    total = 0
    for oid in reached:
        s = h.size_of(oid)
        k = h.kind_name(oid)
        total += s
        b = by.setdefault(k, [0, 0])
        b[0] += 1
        b[1] += s
    arrays = []
    for af in spec.get("array_fingerprints", []):
        t = HP.PRIM_TYPE[af["type"]]
        lens = {}
        cnt = byt = 0
        for oid, (tt, n) in h.parr.items():
            if tt == t and n >= af["min_len"]:
                cnt += 1
                byt += HP.align8(16 + n * HP.T_SIZE[t])
                lens[n] = lens.get(n, 0) + 1
        top = sorted(lens.items(), key=lambda x: (-x[1], x[0]))[:5]
        arrays.append({"type": af["type"], "min_len": af["min_len"], "count": cnt, "bytes": byt,
                       "top_lengths": [{"length": n, "count": c} for n, c in top]})
    # unfollowed references by referring field and target class (diagnostic: a holder class missing from the spec
    # shows up here as many distinct targets of a holder class; shared objects and class objects show few targets)
    allt = set()
    for k in unf:
        allt |= unf[k][1]
    cls = h.classes_of(allt) if allt else {}
    expected = set(spec.get("expected_unfollowed_classes", []))
    unf_out, unexpected = {}, 0
    ovh = {}          # ledger bookkeeping objects (expected classes), distinct targets over all fields
    for k, (n, ts) in sorted(unf.items()):
        tc = {}
        for o in ts:
            c, b = cls.get(o, ("?", 0))
            e = tc.setdefault(c, [0, 0])
            e[0] += 1
            e[1] += b
        unf_out[k] = {"refs": n, "distinct_targets": len(ts),
                      "target_classes": {c: {"objects": tc[c][0], "shallow_bytes": tc[c][1],
                                             "expected": c in expected} for c in sorted(tc)}}
        unexpected += sum(tc[c][0] for c in tc if c not in expected)
    seen = set()
    for k, (n, ts) in sorted(unf.items()):
        for o in ts:
            c, b = cls.get(o, ("?", 0))
            if c in expected and o not in seen:
                seen.add(o)
                e = ovh.setdefault(c, [0, 0])
                e[0] += 1
                e[1] += b
    ob = sum(v[1] for v in ovh.values())
    overhead = {"what": "ledger's own memory overhead (not holder bytes; owner ruling 2026-12-17): shallow bytes of the "
                        "distinct ledger bookkeeping objects referenced from the holder",
                "bytes": ob, "pct_of_holder": round(100.0 * ob / total, 3) if total else None,
                "by_class": {c: {"objects": v[0], "shallow_bytes": v[1]} for c, v in sorted(ovh.items())}}
    return {"roots": len(roots), "objects": len(reached), "holder_bytes": total, "unfollowed_refs": unfollowed,
            "ledger_overhead": overhead,
            "unfollowed_by_field": unf_out, "unfollowed_unexpected_targets": unexpected,
            "expected_unfollowed_classes": sorted(expected),
            "by_class": {k: {"count": v[0], "bytes": v[1]} for k, v in sorted(by.items())},
            "array_fingerprints": arrays}


def analyse(run, family, budget, specs, hprof_path=None):
    name = os.path.basename(os.path.normpath(run))
    spec = specs.get(family)
    if spec is None:
        raise SystemExit("fingerprint.py: no spec for family %s" % family)
    delta = int(C.get_path(budget, spec["delta_path"]))
    base = {"script": SCRIPT, "run": name, "family": family, "delta": delta,
            "delta_source": "budget.json " + " / ".join(spec["delta_path"])}
    hp = hprof_path or os.path.join(run, DIAG_NAME)
    ev = C.ledger_events(run)
    if ev is None:
        return C.not_measured(SCRIPT, run, "missing input: ledger.log", base)
    st = [e for e in ev if e["action"] == "DIAG_DUMP_START"]
    dn = [e for e in ev if e["action"] == "DIAG_DUMP_DONE"]
    er = [e for e in ev if e["action"].startswith("DIAG_DUMP_ERROR")]
    if not os.path.exists(hp):
        why = ("ledger.log has DIAG_DUMP_ERROR" if er else "ledger.log has no DIAG_DUMP_START (used never reached 0.9 B)"
               if not st else "dump file missing")
        return C.not_measured(SCRIPT, run, "missing input: %s (%s)" % (os.path.basename(hp), why), base)
    if not st or not dn:
        return C.not_measured(SCRIPT, run, "missing input: DIAG_DUMP_START/DONE lines in ledger.log", base)
    t_s, t_d = st[0]["t"], dn[0]["t"]
    rows, src = C.ledger_rows(run)
    before = [r for r in rows if r["epoch"] <= t_s]
    after = [r for r in rows if r["epoch"] >= t_d]
    if not before or not after:
        return C.not_measured(SCRIPT, run, "missing input: ledger rows before and after the dump", base)
    rb, ra = before[-1], after[0]
    hb = rb.get("family_held", {}).get(family, 0)
    ha = ra.get("family_held", {}).get(family, 0)
    fp = holder_bytes(HP.Hprof(hp), spec)
    lim_b, lim_a = 1.1 * hb + delta, 1.1 * ha + delta
    if fp["holder_bytes"] <= lim_b:
        res = "pass"
    elif fp["holder_bytes"] > lim_a:
        res = "fail"
    else:
        res = "inconclusive"
    sites = {s: v for s, v in rb.get("site_held", {}).items() if C.family_of_site(s) == family}
    return dict(base, status="measured", hprof=os.path.relpath(hp, run) if hp.startswith(run) else hp,
                dump={"start": t_s, "done": t_d, "used_at_start": st[0]["used"], "budget": st[0]["budget"]},
                ledger_rows_source=src,
                held_before={"epoch": rb["epoch"], "family_held": hb, "site_held": sites},
                held_after={"epoch": ra["epoch"], "family_held": ha},
                fingerprint=fp, limit_before=int(lim_b), limit_after=int(lim_a), result=res,
                size_check={"charged": hb, "fingerprint": fp["holder_bytes"],
                            "relative_error": round((hb - fp["holder_bytes"]) / fp["holder_bytes"], 4)
                            if fp["holder_bytes"] else None})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--family", required=True, choices=["H-B8", "H-B13", "H-C1"])
    ap.add_argument("--budget", required=True)
    ap.add_argument("--specs", default=os.path.join(C.SCRIPT_DIR, "fingerprint-specs.json"))
    ap.add_argument("--hprof")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    C.dump_json(analyse(a.run, a.family, C.load_json(a.budget), C.load_json(a.specs), a.hprof), a.out)


if __name__ == "__main__":
    main()
