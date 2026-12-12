#!/usr/bin/env python3
"""A18 derivation scoring (DESIGN.md v3 section 3.1 step 8; the `derive_stats.py` role of section 7).

Separate from the derivation tool on purpose: only this script reads the section 3.2 reference rows, and only at
scoring time, after the raw outputs are frozen and hashed.  Standard library only.

Reports per case
  * row counts (tool rows, reference rows, final rows if given),
  * the rank of each reference / final row in the tool's list (best-ranked matching tool row),
  * precision and recall of the raw output against the reference rows and against the final rows
    (precision over all rows and at k = 1, 5, 10),
  * release agreement (phantom vs phantom, or the reference release site among the tool's release candidates),
  * the THROWER baseline: precision/recall of the tool's THROWER rows, and the THROWER-vs-D1 difference
    (D1 = final rows when given, else the reference rows, labelled as such),
  * per final row, the "evidence needed" field if the final rows carry it.
Completeness (section 3.1 step 8): over the raw outputs of the other ledger = yes groups, how many groups have at least
one proposed point (all rows, and top-1 / top-5) that the 7-case build does not cover.

Matching rule (frozen with this script): a tool row matches a reference/final site token if
  * the token names a file or class and a line: same file basename (or the tool row's class) and |dline| <= --tol;
  * the token names a method and a line (no class): same method and |dline| <= --tol;
  * the token is a bare ':line': it inherits the last file/class/method named earlier in the same cell, else the
    Allocation cell's first class; with no context at all it matches on |dline| <= --tol alone (flagged "weak");
  * the token names Class.method without a line: same class (or file basename) and same method.
"""

import argparse
import collections
import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import yamlmini  # noqa: E402

DEFAULT_TOL = 5

TOK_FILE = re.compile(r"(?P<file>[A-Z][\w$]*)\.java(?::(?P<l1>\d+)(?:\s*[-–]\s*(?P<l2>\d+))?)?")
TOK_CM = re.compile(r"(?<![\w$])(?P<cls>[A-Z][\w$]*(?:[.$][A-Z][\w$]*)*)\.(?P<meth><init>|[a-z_][\w$]*)"
                    r"(?::(?P<line>\d+))?")
TOK_ML = re.compile(r"(?<![\w.$])(?P<meth>[a-z_][\w$]*):(?P<line>\d+)")
TOK_BARE = re.compile(r"(?<![\w.:$])`?:(?P<l1>\d{1,5})(?:\s*[-–]\s*(?P<l2>\d+))?")


# ---------------------------------------------------------------------------------------------------------------------
# Site tokens
# ---------------------------------------------------------------------------------------------------------------------

def site_tokens(cell, fallback_cls=None):
    toks, taken = [], []
    ctx = {"file": None, "cls": None, "meth": None}

    def free(m):
        return not any(a <= m.start() < b for a, b in taken)

    events = []
    for m in TOK_FILE.finditer(cell):
        events.append((m.start(), "file", m))
    for m in TOK_CM.finditer(cell):
        if m.group("meth") in ("java",):
            continue
        events.append((m.start(), "cm", m))
    for m in TOK_ML.finditer(cell):
        events.append((m.start(), "ml", m))
    for m in TOK_BARE.finditer(cell):
        events.append((m.start(), "bare", m))
    events.sort(key=lambda e: (e[0], ["file", "cm", "ml", "bare"].index(e[1])))
    for _, kind, m in events:
        if not free(m):
            continue
        taken.append(m.span())
        if kind == "file":
            ctx["file"] = m.group("file")
            ctx["cls"] = m.group("file")
            if m.group("l1"):
                toks.append({"file": m.group("file"), "line": int(m.group("l1")),
                             "line2": int(m.group("l2")) if m.group("l2") else None, "text": m.group(0)})
        elif kind == "cm":
            cls = re.split(r"[.$]", m.group("cls"))[0]
            ctx["cls"], ctx["meth"] = cls, m.group("meth")
            toks.append({"cls": cls, "inner": re.split(r"[.$]", m.group("cls"))[-1], "meth": m.group("meth"),
                         "line": int(m.group("line")) if m.group("line") else None, "text": m.group(0)})
        elif kind == "ml":
            ctx["meth"] = m.group("meth")
            toks.append({"cls": ctx["cls"], "meth": m.group("meth"), "line": int(m.group("line")),
                         "text": m.group(0)})
        elif kind == "bare":
            toks.append({"cls": ctx["cls"] or fallback_cls, "meth": ctx["meth"] if not ctx["cls"] else None,
                         "line": int(m.group("l1")), "line2": int(m.group("l2")) if m.group("l2") else None,
                         "weak": not (ctx["cls"] or ctx["meth"] or fallback_cls), "text": m.group(0)})
    return toks


def row_site(row):
    """(basename-class, line, class, method) of a tool row / final row."""
    site = row.get("site") or ""
    m = re.match(r"^(?P<path>.*?)(?::(?P<line>\d+))?$", site)
    base = os.path.basename(m.group("path"))
    base = base[:-5] if base.endswith(".java") else base
    line = int(m.group("line")) if m.group("line") else None
    return base, line, row.get("class") or base, row.get("method")


def tok_matches(tok, row, tol):
    base, line, cls, meth = row_site(row)
    names = {base, cls}
    tline = tok.get("line")

    def line_ok():
        if tline is None or line is None:
            return False
        hi = tok.get("line2") or tline
        return tline - tol <= line <= hi + tol

    if tok.get("file"):
        return tok["file"] in names and line_ok()
    if tok.get("cls") and tline is not None:
        return tok["cls"] in names and line_ok()
    if tok.get("cls") and tline is None:
        m = tok.get("meth")
        want = tok.get("inner") if m == "<init>" else m
        return tok["cls"] in names and meth == want
    if tok.get("meth") and tline is not None:
        return meth == tok["meth"] and line_ok()
    if tok.get("weak"):
        return line_ok()
    return False


# ---------------------------------------------------------------------------------------------------------------------
# Inputs: reference rows (DESIGN.md section 3.2), final rows, raw outputs
# ---------------------------------------------------------------------------------------------------------------------

def cells(row):
    row = row.strip().strip("|")
    return [c.strip() for c in re.split(r"(?<!\\)\|", row)]


def read_reference(design_path):
    """Read only the section 3.2 table of the design. Returns (rows, sha256 of the table text)."""
    with open(design_path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("### 3.2 Reference rows"))
    i = start + 1
    while i < len(lines) and not lines[i].lstrip().startswith("|"):
        i += 1
    tab = []
    while i < len(lines) and lines[i].lstrip().startswith("|"):
        tab.append(lines[i])
        i += 1
    header = [c.lower() for c in cells(tab[0])]
    rows = []
    for t in tab[2:]:
        c = cells(t)
        d = dict(zip(header, c))
        rows.append({"case": d.get("case", ""), "site_cell": d.get("site (file:line)", c[1] if len(c) > 1 else ""),
                     "allocation": d.get("allocation", ""), "size": d.get("size", ""),
                     "release": d.get("release", ""), "raw": t})
    h = hashlib.sha256("\n".join(tab).encode("utf-8")).hexdigest()
    return rows, h


def read_ref_tsv(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            if not ln.strip() or ln.startswith("#"):
                continue
            p = ln.rstrip("\n").split("\t")
            p += [""] * (5 - len(p))
            rows.append({"case": p[0], "site_cell": p[1], "allocation": p[2], "size": p[3], "release": p[4],
                         "raw": ln.strip()})
    return rows, hashlib.sha256(open(path, "rb").read()).hexdigest()


def read_final(path):
    """Final rows after review: YAML {case, rows: [{site, allocation, release, decision, reason, evidence_needed}]}
    or TSV case<TAB>site<TAB>allocation<TAB>size<TAB>release[<TAB>evidence_needed]."""
    if path.endswith((".yaml", ".yml")):
        d = yamlmini.load(open(path, encoding="utf-8").read())
        out = []
        for r in d.get("rows") or []:
            if (r.get("decision") or "kept") == "dropped":
                continue
            out.append({"case": d.get("case", ""), "site_cell": r.get("site", ""),
                        "allocation": r.get("allocation", ""), "size": r.get("size", ""),
                        "release": r.get("release", ""), "evidence_needed": r.get("evidence_needed"),
                        "raw": json.dumps(r)})
        return out
    rows, _ = read_ref_tsv(path)
    return rows


def case_key(s):
    s = s.strip().strip("*`")
    return s.split("-", 1)[1] if re.match(r"^(C|H|HB)-", s) else s


def first_class(text):
    m = re.search(r"(?<![\w$])([A-Z][a-z0-9]+[A-Z][\w$]*)", text or "")
    return m.group(1) if m else None


# ---------------------------------------------------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------------------------------------------------

def score_against(tool_rows, refs, tol):
    """Returns dict with per-ref ranks, precision, recall."""
    per_ref = []
    matched_tool = set()
    for ref in refs:
        toks = site_tokens(ref["site_cell"], fallback_cls=first_class(ref.get("allocation")))
        ranks, weak = [], False
        for r in tool_rows:
            for t in toks:
                if tok_matches(t, r, tol):
                    ranks.append(r.get("rank", 0))
                    matched_tool.add(r.get("rank", id(r)))
                    weak = weak or bool(t.get("weak"))
                    break
        per_ref.append({"ref": ref, "tokens": [t["text"] for t in toks], "rank": min(ranks) if ranks else None,
                        "n_matching_tool_rows": len(ranks), "weak": weak})
    n = len(tool_rows)
    nref = len(refs)
    rec = sum(1 for p in per_ref if p["rank"] is not None)

    def p_at(k):
        top = [r for r in tool_rows if r.get("rank", 0) <= k]
        if not top:
            return None
        return sum(1 for r in top if r.get("rank") in matched_tool) / float(len(top))

    return {"per_ref": per_ref, "n_tool": n, "n_ref": nref,
            "precision": (len(matched_tool) / float(n)) if n else None,
            "precision_at": {k: p_at(k) for k in (1, 5, 10)},
            "recall": (rec / float(nref)) if nref else None}


def release_agreement(tool_rows, per_ref, tol):
    out = []
    by_rank = {r.get("rank"): r for r in tool_rows}
    for p in per_ref:
        ref = p["ref"]
        rr = (ref.get("release") or "").lower()
        if p["rank"] is None:
            out.append("no matching tool row")
            continue
        tr = by_rank.get(p["rank"]) or {}
        rel = tr.get("release") or {}
        tool_phantom = rel.get("phantom") is True or rel == "phantom"
        if "phantom" in rr and not site_tokens(ref.get("release", "")):
            out.append("agree (phantom)" if tool_phantom else "ref phantom, tool proposes candidates")
            continue
        toks = site_tokens(ref.get("release", ""), fallback_cls=first_class(ref.get("allocation")))
        if not toks:
            out.append("ref release has no site token (manual check)")
            continue
        hit = None
        for i, c in enumerate(rel.get("candidates") or [], 1):
            for t in toks:
                if tok_matches(t, {"site": c["site"], "method": None}, tol):
                    hit = i
                    break
            if hit:
                break
        out.append("release candidate #%d" % hit if hit else ("tool phantom" if tool_phantom else
                                                             "release not among tool candidates"))
    return out


def fmt(x):
    return "-" if x is None else ("%.2f" % x if isinstance(x, float) else str(x))


def score_case(raw, refs, finals, tol):
    case = raw.get("case")
    group = raw.get("group")
    rows = raw.get("points") or []
    thr = [dict(t, rank=i + 1) for i, t in enumerate(raw.get("thrower") or [])]
    myrefs = [r for r in refs if case_key(r["case"]) in (case, case_key(group or ""))]
    myfin = [r for r in finals if case_key(r["case"]) in (case, case_key(group or ""))]
    res = collections.OrderedDict()
    res["group"], res["case"] = group, case
    res["vs_reference"] = score_against(rows, myrefs, tol)
    res["vs_reference"]["release"] = release_agreement(rows, res["vs_reference"]["per_ref"], tol)
    res["thrower_vs_reference"] = score_against(thr, myrefs, tol)
    if myfin:
        res["vs_final"] = score_against(rows, myfin, tol)
        res["vs_final"]["release"] = release_agreement(rows, res["vs_final"]["per_ref"], tol)
        res["thrower_vs_final"] = score_against(thr, myfin, tol)
    d1 = myfin if myfin else myrefs
    d1_label = "final rows" if myfin else "reference rows (no final rows given)"
    tv = score_against(thr, d1, tol)
    res["thrower_diff"] = {
        "d1_label": d1_label,
        "d1_sites_not_in_thrower": [p["ref"]["site_cell"] for p in tv["per_ref"] if p["rank"] is None],
        "d1_sites_in_thrower": [p["ref"]["site_cell"] for p in tv["per_ref"] if p["rank"] is not None],
        "thrower_rows": [t.get("site") for t in thr],
        "thrower_rows_not_in_d1": [t.get("site") for t in thr
                                   if not any(tok_matches(tk, t, tol) for r in d1
                                              for tk in site_tokens(r["site_cell"],
                                                                    first_class(r.get("allocation"))))],
        "release": "THROWER: phantom only; D1: %s" % "; ".join((r.get("release") or "?")[:60] for r in d1),
    }
    res["evidence_needed"] = [(r["site_cell"], r.get("evidence_needed")) for r in myfin]
    return res


def completeness(other_raws, build_rows, tol):
    out = []
    for raw in other_raws:
        rows = raw.get("points") or []

        def uncovered(r):
            return not any(tok_matches(t, r, tol) for b in build_rows
                           for t in site_tokens(b["site_cell"], first_class(b.get("allocation"))))
        unc = [r for r in rows if uncovered(r)]
        out.append({"group": raw.get("group"), "case": raw.get("case"), "n_rows": len(rows),
                    "uncovered_all": len(unc),
                    "uncovered_top1": sum(1 for r in unc if r.get("rank", 99) <= 1),
                    "uncovered_top5": sum(1 for r in unc if r.get("rank", 99) <= 5)})
    groups = collections.OrderedDict()
    for o in out:
        g = groups.setdefault(o["group"], {"all": False, "top1": False, "top5": False})
        g["all"] |= o["uncovered_all"] > 0
        g["top1"] |= o["uncovered_top1"] > 0
        g["top5"] |= o["uncovered_top5"] > 0
    return out, groups


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw", nargs="+", help="points/<case>.raw.yaml files of the prototype cases")
    ap.add_argument("--design", help="DESIGN.md: read only its section 3.2 table (the reference rows)")
    ap.add_argument("--ref-tsv", help="alternative reference rows: case<TAB>site<TAB>allocation<TAB>size<TAB>release")
    ap.add_argument("--final", action="append", default=[], help="final rows after review (.yaml or .tsv); repeat")
    ap.add_argument("--completeness-dir", help="directory with raw outputs of the other ledger=yes groups")
    ap.add_argument("--tol", type=int, default=DEFAULT_TOL, help="line tolerance (default %d)" % DEFAULT_TOL)
    ap.add_argument("--out", default=os.path.join(HERE, "review-stats.md"))
    a = ap.parse_args(argv)

    refs, ref_hash, ref_src = [], None, None
    if a.design:
        refs, ref_hash = read_reference(a.design)
        ref_src = "%s section 3.2" % a.design
    elif a.ref_tsv:
        refs, ref_hash = read_ref_tsv(a.ref_tsv)
        ref_src = a.ref_tsv
    finals = []
    for f in a.final:
        finals.extend(read_final(f))

    raws = []
    for p in a.raw:
        text = open(p, encoding="utf-8").read()
        d = yamlmini.load(text)
        d["_path"], d["_sha256"] = p, hashlib.sha256(text.encode("utf-8")).hexdigest()
        raws.append(d)

    md = ["# A18 derivation: review statistics", ""]
    md.append("- Scorer: `score_points.py` sha256 `%s`; line tolerance %d." %
              (hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(), a.tol))
    if ref_src:
        md.append("- Reference rows: %s (%d rows; sha256 of the table text `%s`)." % (ref_src, len(refs), ref_hash))
    md.append("- Final rows: %d (%s)." % (len(finals), ", ".join(a.final) or "none given"))
    md.append("")
    md.append("| Group | raw sha256 | tool rows | ref rows | recall (ref) | precision (ref) | P@1 | P@5 | P@10 | "
              "final rows | recall (final) | precision (final) | THROWER recall (ref) |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    allres = []
    for d in raws:
        r = score_case(d, refs, finals, a.tol)
        allres.append(r)
        vr, vf = r["vs_reference"], r.get("vs_final")
        md.append("| %s | `%s…` | %d | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["group"], d["_sha256"][:12], vr["n_tool"], vr["n_ref"], fmt(vr["recall"]), fmt(vr["precision"]),
            fmt(vr["precision_at"][1]), fmt(vr["precision_at"][5]), fmt(vr["precision_at"][10]),
            fmt(vf["n_ref"]) if vf else "-", fmt(vf["recall"]) if vf else "-", fmt(vf["precision"]) if vf else "-",
            fmt(r["thrower_vs_reference"]["recall"])))
    md.append("")
    for r, d in zip(allres, raws):
        md.append("## %s" % r["group"])
        md.append("")
        for label, key in (("reference", "vs_reference"), ("final", "vs_final")):
            v = r.get(key)
            if not v or not v["per_ref"]:
                continue
            md.append("Against the %s rows (rank = best-ranked matching tool row):" % label)
            md.append("")
            md.append("| %s site | parsed tokens | rank | matching tool rows | release |" % label.capitalize())
            md.append("|---|---|---|---|---|")
            for p, rel in zip(v["per_ref"], v["release"]):
                md.append("| %s | %s | %s%s | %d | %s |" % (p["ref"]["site_cell"].replace("|", "/"),
                                                         ", ".join(p["tokens"]) or "(none)", fmt(p["rank"]),
                                                         " (weak)" if p["weak"] else "", p["n_matching_tool_rows"],
                                                         rel))
            md.append("")
        td = r["thrower_diff"]
        md.append("THROWER vs D1 (%s): THROWER rows %s; D1 sites covered by THROWER: %s; D1 sites not in THROWER: "
                  "%s; THROWER rows not in D1: %s. %s." % (
                      td["d1_label"], ", ".join(td["thrower_rows"]) or "none",
                      "; ".join(td["d1_sites_in_thrower"]) or "none",
                      "; ".join(td["d1_sites_not_in_thrower"]) or "none",
                      ", ".join(td["thrower_rows_not_in_d1"]) or "none", td["release"]))
        md.append("")
        if r["evidence_needed"]:
            md.append("Evidence needed per final row: " + "; ".join("%s: %s" % (s, e or "?")
                                                                    for s, e in r["evidence_needed"]))
            md.append("")

    if a.completeness_dir:
        others = []
        for p in sorted(glob.glob(os.path.join(a.completeness_dir, "*.raw.yaml"))):
            others.append(yamlmini.load(open(p, encoding="utf-8").read()))
        build = finals if finals else refs
        rows, groups = completeness(others, build, a.tol)
        md.append("## Completeness (other ledger = yes groups)")
        md.append("")
        md.append("Build sites: %s (%d rows). Groups with at least one proposed point the build does not cover: "
                  "**%d / %d** (any row), %d (top-5), %d (top-1)." % (
                      "final rows" if finals else "reference rows", len(build),
                      sum(1 for g in groups.values() if g["all"]), len(groups),
                      sum(1 for g in groups.values() if g["top5"]), sum(1 for g in groups.values() if g["top1"])))
        md.append("")
        md.append("| Group | case | rows | uncovered | uncovered in top-5 | uncovered top-1 |")
        md.append("|---|---|---|---|---|---|")
        for o in rows:
            md.append("| %s | %s | %d | %d | %d | %d |" % (o["group"], o["case"], o["n_rows"], o["uncovered_all"],
                                                       o["uncovered_top5"], o["uncovered_top1"]))
        md.append("")

    text = "\n".join(md) + "\n"
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    js = os.path.splitext(a.out)[0] + ".json"
    with open(js, "w", encoding="utf-8") as fh:
        json.dump(allres, fh, indent=1, default=str)
    print(text)


if __name__ == "__main__":
    main()
