#!/usr/bin/env python3
"""refusals.py: refusals and ledger evictions of one run (DESIGN 5.1 R; F2-PACKAGE 3 "What each run reports", ruling M2).

Wraps the frozen per-run summary harness/a18-summary.py (sha256 recorded in the output): it is executed in-process on
the run directory (runpy), so its owner classes (attacker = the H-B8 attacker job, CONTAINER owners of user mallory,
CONN owners on the H-C1 attacker's local ports; everything else "other") and its refusal and eviction counts are used
as they are. HELD_THRESHOLD is unset while it runs (the held check is held.py's). On top of it this script adds:
  * the arm's own sites (DESIGN 5.1: "R = refusals at the arm's own charge or check sites (for BREAKER, its check
    sites)"): the site role is the token between '.' and '@' of the site name (IMPL-NOTES 2, 10, 11; SITE_ROLES below);
    a mode's own roles are MODE_OWN_ROLES below (D1 = "D1's points plus SIMPLE's points", DESIGN 2.1);
  * R(attacker) (ruling M2) = attacker refusals at own sites + ledger evictions of attacker-owned entries, the two
    terms reported separately; collateral = evictions of other owners (not part of R);
  * the other-owner refusals by owner kind (false-refusal candidates: victim, system, other); decide.py counts every
    refusal of a matched-control run as a false refusal (the control client is the "attacker" owner there);
  * RECLAIM, GC_ASSIST, GUARD_OVERBUDGET and DIAG_DUMP counts from ledger.log / hook-events.log.
Filed copies (ledger files at the top of the run directory) are staged into the node layout with symlinks in a
temporary directory before a18-summary.py runs.
Not measured: a ledger mode (not STOCK/OFF) without ledger.log. STOCK and OFF: "n/a" (no ledger output). hook-events.log absent
with ledger.log present = no EVICT/GUARD event written (the hook creates the file on its first event; noted).

a18-summary.py lookup (smoke-check fix 2026-12-17, QUESTIONS.md Q26): the explicit --summary path, else
$A18_BASE/harness/a18-summary.py (node layout; A18_BASE defaults to /mydata/jingsong-oom/a18-proto), else
../hooks/hadoop/harness/a18-summary.py next to this analysis directory (repo / work-copy layout). The first path that
exists is used and must have the frozen sha256 (FROZEN_SUMMARY_SHA256, F2-PACKAGE 2); a mismatch is refused
("not measured"), never replaced by another copy.

Usage: refusals.py RUN_DIR [--summary PATH] [--out refusals.json]
"""
import argparse, contextlib, hashlib, io, os, runpy, shutil, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402

SCRIPT = "refusals.py"
FROZEN_SUMMARY_SHA256 = "38cb32e41ffc9deabfaeb3cf5238fc834fef2a063ee6d44b0939a79cee9892bb"
REPO_SUMMARY = os.path.normpath(os.path.join(C.SCRIPT_DIR, "..", "hooks", "hadoop", "harness", "a18-summary.py"))


def summary_candidates(explicit=None):
    if explicit:
        return [explicit]
    base = os.environ.get("A18_BASE", "/mydata/jingsong-oom/a18-proto")
    return [os.path.join(base, "harness", "a18-summary.py"), REPO_SUMMARY]


def find_summary(explicit=None):
    """(path, None) for the first existing candidate with the frozen sha256, else (path or None, reason)."""
    cands = summary_candidates(explicit)
    for p in cands:
        if os.path.exists(p):
            h = sha256(p)
            if h != FROZEN_SUMMARY_SHA256:
                return p, "a18-summary.py at %s has sha256 %s, not the frozen %s: refused" % (p, h, FROZEN_SUMMARY_SHA256)
            return p, None
    return None, "missing a18-summary.py (looked for %s)" % ", ".join(cands)

# site role token -> role (IMPL-NOTES 2 (sites 1-12), 10 (joincopy), 11 (H-C1 frame, breaker))
SITE_ROLES = {"list": "D1", "join": "D1", "joincopy": "D1", "entry": "D1", "spill": "D1", "queue": "D1",
              "frame": "D1", "counter": "SIMPLE", "diagnostics": "SIMPLE", "splus": "SIMPLE_PLUS",
              "breaker": "BREAKER", "thrower": "THROWER"}
MODE_OWN_ROLES = {"SIMPLE": {"SIMPLE"}, "SIMPLE_PLUS": {"SIMPLE_PLUS"}, "BREAKER": {"BREAKER"},
                  "THROWER": {"THROWER"}, "PERSITE": {"D1"}, "PARTITION": {"D1"}, "D1": {"D1", "SIMPLE"},
                  "D1_NOGC": {"D1", "SIMPLE"}, "D14": {"D1", "SIMPLE"}, "OFF": set()}


def site_role(site):
    if "." not in site or "@" not in site:
        return None
    return SITE_ROLES.get(site.split(".", 1)[1].split("@", 1)[0])


def owner_kind(owner):
    if owner.startswith("CONTAINER:"):
        return "victim" if owner.endswith("|victim") else "container"
    if owner.startswith("JOB:"):
        return "job"
    if owner.startswith("CONN:"):
        return "connection"
    if owner.startswith("OTHER:") or owner.startswith("SYSTEM"):
        return "system"
    return "other"


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def stage(run):
    """Return (dir to run a18-summary on, temp dir or None)."""
    if os.path.exists(os.path.join(run, "ledger", "ledger.log")):
        return run, None
    tmp = tempfile.mkdtemp(prefix="a18-refusals-")
    os.makedirs(os.path.join(tmp, "ledger"))
    for name in ("ledger.log", "hook-events.log", "ledger.csv"):
        p = C.find(run, name)
        if p:
            os.symlink(os.path.abspath(p), os.path.join(tmp, "ledger", name))
    for name in ("state", "c1-attacker.log", "nm-gc.log", "run.log"):
        p = C.find(run, name)
        if p:
            os.symlink(os.path.abspath(p), os.path.join(tmp, name))
    return tmp, tmp


def run_summary(script, rdir):
    saved_argv, saved_thr = sys.argv, os.environ.pop("HELD_THRESHOLD", None)
    buf = io.StringIO()
    try:
        sys.argv = [script, rdir]
        with contextlib.redirect_stdout(buf):
            g = runpy.run_path(script, run_name="a18_summary")
    finally:
        sys.argv = saved_argv
        if saved_thr is not None:
            os.environ["HELD_THRESHOLD"] = saved_thr
    return g["out"], g["cls"]


def analyse(run, summary_script=None):
    name = os.path.basename(os.path.normpath(run))
    try:
        rows = C.runlog(run)
    except C.Missing as e:
        return C.not_measured(SCRIPT, run, str(e))
    mode = C.mode_of(run, rows)
    led = C.find(run, "ledger.log")
    if mode in ("STOCK", "OFF"):
        return {"script": SCRIPT, "run": name, "status": "n/a", "mode": mode,
                "reason": "%s: no ledger output (OFF writes no ledger files, IMPL-NOTES 5)" % mode}
    if led is None:
        return C.not_measured(SCRIPT, run, "missing input: ledger.log (mode %s)" % mode, {"mode": mode})
    summary_script, why = find_summary(summary_script)
    if why:
        return C.not_measured(SCRIPT, run, why, {"mode": mode})
    rdir, tmp = stage(run)
    try:
        summ, cls = run_summary(summary_script, rdir)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    own_roles = MODE_OWN_ROLES.get(mode, set())
    ev = C.ledger_events(run)
    counts = {"REFUSE": 0, "RECLAIM": 0, "GC_ASSIST": 0, "DIAG_DUMP_START": 0, "DIAG_DUMP_DONE": 0, "other": 0}
    reclaimed = 0
    ref = {"attacker_own_sites": {"count": 0, "bytes": 0}, "attacker_other_sites": {"count": 0, "bytes": 0},
           "other_own_sites": {"count": 0, "bytes": 0}, "other_other_sites": {"count": 0, "bytes": 0}}
    by_site, other_by_kind = {}, {}
    for e in ev:
        a = e["action"]
        if a.startswith("GC_ASSIST"):
            counts["GC_ASSIST"] += 1
        elif a in counts:
            counts[a] += 1
        else:
            counts["other"] += 1
        if a == "RECLAIM":
            reclaimed += e["bytes"]
        if a != "REFUSE":
            continue
        c = cls(e["owner"])
        own = site_role(e["site"]) in own_roles
        key = "%s_%s" % (c, "own_sites" if own else "other_sites")
        ref[key]["count"] += 1
        ref[key]["bytes"] += e["bytes"]
        s = by_site.setdefault(e["site"], {"role": site_role(e["site"]), "own": own, "attacker": 0, "other": 0})
        s[c] += 1
        if c == "other":
            k = owner_kind(e["owner"])
            other_by_kind[k] = other_by_kind.get(k, 0) + 1
    hook = C.find(run, "hook-events.log")
    notes = []
    if hook is None:
        notes.append("hook-events.log absent: no EVICT or GUARD_OVERBUDGET event was written in this run")
    # consistency with a18-summary.py
    tot_attacker = ref["attacker_own_sites"]["count"] + ref["attacker_other_sites"]["count"]
    tot_other = ref["other_own_sites"]["count"] + ref["other_other_sites"]["count"]
    consistent = (tot_attacker == summ["refusals"]["attacker"]["count"] and tot_other == summ["refusals"]["other"]["count"])
    if not consistent:
        notes.append("refusal counts differ from a18-summary.py")
    r_ref = ref["attacker_own_sites"]["count"]
    r_ev = summ["evictions"]["attacker"]["count"]
    out = {"script": SCRIPT, "run": name, "status": "measured", "mode": mode, "own_roles": sorted(own_roles),
           "a18_summary": {"path": os.path.abspath(summary_script), "sha256": sha256(summary_script),
                           "refusals": summ["refusals"], "evictions": summ["evictions"],
                           "R_attacker": summ["R_attacker"], "guard_events": summ["guard_events"],
                           "attacker_job": summ["attacker_job"], "c1_attacker_lports": summ["c1_attacker_lports"]},
           "consistent_with_a18_summary": consistent,
           "refusals": ref, "refusals_total": tot_attacker + tot_other, "refusals_by_site": by_site,
           "other_refusals_by_owner_kind": other_by_kind,
           "evictions": {"attacker": summ["evictions"]["attacker"], "collateral": summ["evictions"]["other"],
                         "by_owner": summ["evictions_by_owner"]},
           "R_attacker": {"refusals_own_sites": r_ref, "evictions_of_attacker_entries": r_ev, "gt0": (r_ref + r_ev) > 0},
           "ledger_actions": counts, "reclaimed_bytes": reclaimed, "guard_events": summ["guard_events"],
           "notes": notes}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--summary", "--summary-script", dest="summary",
                    help="explicit a18-summary.py (must have the frozen sha256)")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    C.dump_json(analyse(a.run, a.summary), a.out)


if __name__ == "__main__":
    main()
