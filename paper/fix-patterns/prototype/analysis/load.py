#!/usr/bin/env python3
"""load.py: offered vs issued attacker load of one run (DESIGN 5.0 R-M8: "A run counts only if its offered load was
fully issued inside the window"; offered and admitted load logged per second).

Components are found from run.log markers; every component present must be fully issued, and its issuance must end
inside the attack window (before the last "victim NM=" line):
  H-B8 fetch ("H-B8 fetch keys=K"): IxFloodOL's TOTAL line (attacker-b8.log, else the run.log "H-B8 fetch end:" copy):
      fully issued = IxFloodOL's own fullyIssued=true (sent >= N and no request more than 1 s late). The per-second
      "S" lines (offered, sent, admitted k, refusedA18) are summarised when attacker-b8.log is present.
  H-B13 container ("submit H-B13 attacker (mallory): ... N=n"): the attacker container's "B13 MADE m" line (run.log
      "made:" text, else nm-logs/<app>/container_*/stdout): fully issued = m == n and no "B13 MAKE-FAILED".
  H-C1 stalled connections ("H-C1 attacker: c=n"): c1-attacker.log: fully issued = connections attempted ("sent" plus
      "connect_fail" events) == n.
  H-C1 control frames ("H-C1 control: n complete frame(s)"): c1-control.log: fully issued = frames attempted
      ("frame_done" plus "frame_fail") == n; frames completed are reported separately.
Also reported for the voiding rule: load_parameters.h13_entries_at_oom (h13-count.json n_entries, present in STOCK
H-B13 runs whose dump was counted).
fully_issued is true / false / null (null = an input is missing: "not measured").

Whether the run counts (owner ruling 2026-12-17 on QUESTIONS.md Q1), field "counts":
  - a run with a harness error (a run.log "ABORT" line) does not count;
  - E false (endpoint.json): counts iff fully_issued is true (all of the load issued inside the window);
  - E true: counts iff, up to the endpoint time t_E, every component issued its load on plan: started at or before
    t_E, no attacker error before t_E and no lateness before t_E by the attacker's own late counter, and the load still
    in progress or complete at t_E (it did not stop early):
      H-B8: complete (fullyIssued=true, TOTAL at or before t_E), or the last per-second "S" line of attacker-b8.log at or
            before t_E shows late=0 and connErr=0 and the TOTAL line is not before t_E unless it is fully issued. With
            only the TOTAL line: late=0 and connErr=0 in TOTAL are enough; otherwise "not measured".
      H-B13: the container's "B13 MADE m" with m == N (the files are made before the listing that leads to E);
             no MADE line: not measured (decide.py applies plan-hadoop.json counted_by_ruling, Q3).
      H-C1 connections / control frames: the first event at or before t_E, no connect_fail / frame_fail before t_E,
            and either sent_done (all attempted) or the attacker still running at t_E.
  - E unknown, or E true with an unknown endpoint time: null (not measured).

Usage: load.py RUN_DIR [--endpoint endpoint.json] [--out load.json]
"""
import argparse, glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402

SCRIPT = "load.py"


def kv(text):
    d = {}
    for tok in text.split():
        if "=" in tok:
            k, _, v = tok.partition("=")
            d[k] = v
    return d


def jsonl(path):
    out = []
    for l in C.read_lines(path):
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def b8(run, rows, t1):
    t_req, text = C.first_marker(rows, "H-B8 fetch keys=")
    n = int(kv(text).get("keys", "0"))
    total, src, t_total = None, None, None
    ap = C.find(run, "attacker-b8.log")
    slines = []
    if ap:
        for l in C.read_lines(ap):
            if " TOTAL " in l:
                total, src = l, "attacker-b8.log"
                ms = l.split()[0]
                t_total = int(ms) / 1000.0 if ms.isdigit() else None
            elif l.startswith("S "):
                d0 = kv(l)
                f1 = l.split()[1]
                d0["_t"] = int(f1) / 1000.0 if f1.isdigit() else None
                slines.append(d0)
    if total is None:
        for t, tx in rows:
            if tx.startswith("H-B8 fetch end:") and "TOTAL" in tx:
                total, src, t_total = tx, "run.log", t
    d = {"component": "H-B8 fetch", "requested": n, "t_start": round(t_req, 3)}
    if total is None:
        d.update(fully_issued=None, reason="missing input: IxFloodOL TOTAL line (attacker-b8.log or run.log)")
        return d
    k = kv(total)
    d.update(source=src, sent=int(k.get("sent", -1)), admitted=int(k.get("k", -1)),
             refusedA18=int(k.get("refusedA18", -1)), late=int(k.get("late", -1)), connErr=int(k.get("connErr", -1)),
             seconds=float(k.get("seconds", "nan")), t_end=round(t_total, 3) if t_total else None)
    fi = k.get("fullyIssued")
    d["fully_issued"] = (fi == "true") if fi in ("true", "false") else None
    if d["fully_issued"] and t1 is not None and t_total is not None and t_total > t1:
        d["fully_issued"], d["reason"] = False, "issuance ended after the window"
    if slines:
        d["per_second"] = {"rows": len(slines), "max_offered": max(int(s.get("offered", 0)) for s in slines),
                           "max_sent": max(int(s.get("sent", 0)) for s in slines)}
    d["_slines"] = slines
    return d


def b8_on_plan(d, tE):
    if d["t_start"] > tE:
        return False, "the fetch started after the endpoint"
    if d.get("fully_issued") is None and "sent" not in d:
        return None, d.get("reason", "TOTAL line missing")
    t_end = d.get("t_end")
    if d.get("fully_issued") and t_end is not None and t_end <= tE:
        return True, "complete before the endpoint"
    sl = [x for x in d.get("_slines", []) if x.get("_t") is not None and x["_t"] <= tE]
    if sl:
        last = sl[-1]
        late, ce = int(last.get("late", -1)), int(last.get("connErr", -1))
        if late != 0 or ce != 0:
            return False, "before the endpoint: late=%d connErr=%d (S line at %.3f)" % (late, ce, last["_t"])
        if t_end is not None and t_end < tE and not d.get("fully_issued"):
            return False, "the attacker stopped before the endpoint without issuing all requests"
        return True, "on plan up to the endpoint (S line at %.3f: late=0 connErr=0)" % last["_t"]
    if d.get("late") == 0 and d.get("connErr") == 0:
        if t_end is not None and t_end < tE and not d.get("fully_issued"):
            return False, "the attacker stopped before the endpoint without issuing all requests"
        return True, "TOTAL late=0 connErr=0 (no per-second lines needed)"
    return None, "not measured: lateness or connection errors in TOTAL and no attacker-b8.log per-second lines to " \
                 "place them before or after the endpoint"


def b13(run, rows, t1):
    res = []
    subs = [(t, tx) for t, tx in rows if tx.startswith("submit H-B13 attacker")]
    made_lines = [(t, tx) for t, tx in rows if "made: B13 MADE" in tx or "B13 MAKE-FAILED" in tx]
    stdout_made = []
    for p in sorted(glob.glob(os.path.join(run, "nm-logs", "application_*", "container_*", "stdout"))):
        for l in C.read_lines(p):
            if l.startswith("B13 MADE") or l.startswith("B13 MAKE-FAILED"):
                stdout_made.append((p, l))
    for i, (t, tx) in enumerate(subs):
        n = int(kv(tx).get("N", "0"))
        d = {"component": "H-B13 container", "requested": n, "t_start": round(t, 3)}
        m = None
        t_next = subs[i + 1][0] if i + 1 < len(subs) else float("inf")
        mine = [x for x in made_lines if t <= x[0] < t_next]
        if mine:
            m = mine[0][1]
            d["source"] = "run.log"
        elif len(subs) == 1 and stdout_made:
            m = stdout_made[0][1]
            d["source"] = C.rel(run, stdout_made[0][0])
        if m is None:
            d.update(fully_issued=None, made_line_absent=True,
                     reason="missing input: no 'B13 MADE' line (run.log made: or container stdout)")
        elif "MAKE-FAILED" in m:
            d.update(fully_issued=False, made=None, reason="B13 MAKE-FAILED")
        else:
            mm = re.search(r"B13 MADE (\d+)", m)
            d["made"] = int(mm.group(1)) if mm else None
            d["fully_issued"] = d["made"] == n
        res.append(d)
    return res


def c1(run, rows, t1):
    t, tx = C.first_marker(rows, "H-C1 attacker:")
    n = int(kv(tx).get("c", "0"))
    d = {"component": "H-C1 stalled connections", "requested": n, "t_start": round(t, 3)}
    p = C.find(run, "c1-attacker.log")
    if p is None:
        d.update(fully_issued=None, reason="missing input: c1-attacker.log")
        return d
    ev = jsonl(p)
    sent = sum(1 for e in ev if e.get("ev") == "sent")
    fail = sum(1 for e in ev if e.get("ev") == "connect_fail")
    closes = sum(1 for e in ev if e.get("ev") == "server_close")
    done = [e for e in ev if e.get("ev") == "sent_done"]
    t_done = done[0].get("t") if done else None
    d.update(source="c1-attacker.log", sent=sent, connect_fail=fail, server_closes=closes,
             stop_reason=done[0].get("stop_reason") if done else None, t_end=t_done)
    d["_ev"] = [(e.get("t"), e.get("ev")) for e in ev]
    if not done:
        d.update(fully_issued=False, reason="no sent_done event")
    else:
        d["fully_issued"] = (sent + fail) == n
        if d["fully_issued"] and t1 is not None and t_done is not None and t_done > t1:
            d["fully_issued"], d["reason"] = False, "issuance ended after the window"
    return d


def c1ctl(run, rows, t1):
    t, tx = C.first_marker(rows, "H-C1 control:")
    m = re.search(r"H-C1 control: (\d+) complete frame", tx)
    n = int(m.group(1)) if m else 0
    d = {"component": "H-C1 control frames", "requested": n, "t_start": round(t, 3)}
    p = C.find(run, "c1-control.log")
    if p is None:
        d.update(fully_issued=None, reason="missing input: c1-control.log")
        return d
    ev = jsonl(p)
    done = [e for e in ev if e.get("ev") == "frame_done"]
    fail = [e for e in ev if e.get("ev") == "frame_fail"]
    d.update(source="c1-control.log", frames_done=len(done), frames_failed=len(fail),
             reply_bytes=[e.get("reply_bytes") for e in done], fully_issued=(len(done) + len(fail)) == n)
    d["_ev"] = [(e.get("t"), e.get("ev")) for e in ev]
    return d


def c1_on_plan(d, tE, fail_ev, done_ev):
    if "_ev" not in d:
        return None, d.get("reason", "log missing")
    ev = [(t, e) for t, e in d["_ev"] if t is not None]
    if not ev or min(t for t, _ in ev) > tE:
        return False, "no %s event at or before the endpoint" % d["component"]
    bad = [t for t, e in ev if e == fail_ev and t < tE]
    if bad:
        return False, "%s before the endpoint at %.3f" % (fail_ev, bad[0])
    if done_ev is None or any(e == done_ev for _, e in ev) or max(t for t, _ in ev) >= tE:
        return True, "on plan up to the endpoint"
    return False, "the attacker stopped before the endpoint without %s" % done_ev


def b13_on_plan(d, tE):
    if d["t_start"] > tE:
        return False, "the container was submitted after the endpoint"
    if d.get("fully_issued") is None:
        return None, d.get("reason", "")
    return d["fully_issued"], "B13 MADE %s of N=%d" % (d.get("made"), d["requested"])


def analyse(run, endpoint_json=None):
    try:
        rows = C.runlog(run)
    except C.Missing as e:
        return C.not_measured(SCRIPT, run, str(e))
    t0, t1 = C.window(rows)
    comps = []
    if C.first_marker(rows, "H-B8 fetch keys=")[0] is not None:
        comps.append(b8(run, rows, t1))
    comps.extend(b13(run, rows, t1))
    if C.first_marker(rows, "H-C1 attacker:")[0] is not None:
        comps.append(c1(run, rows, t1))
    if C.first_marker(rows, "H-C1 control:")[0] is not None:
        comps.append(c1ctl(run, rows, t1))
    out = {"script": SCRIPT, "run": os.path.basename(os.path.normpath(run)), "status": "measured",
           "window": [t0, t1], "components": comps}
    # measured load parameters for the voiding rule (DESIGN 5.0): H-B13 listing size = entries at OOM counted from the
    # STOCK dump (f2/f2-common.sh count_dump -> h13-count.json n_entries)
    hc = C.find(run, "h13-count.json")
    out["load_parameters"] = {"h13_entries_at_oom": C.load_json(hc).get("n_entries") if hc else None}
    if not comps:
        out.update(status="not measured", fully_issued=None, reason="no attacker component found in run.log",
                   counts=None, counts_why="no attacker component found in run.log", made_line_absent=False)
        sys.stderr.write("NOT MEASURED load.py %s: no attacker component\n" % out["run"])
        return out
    vals = [c["fully_issued"] for c in comps]
    if any(v is False for v in vals):
        out["fully_issued"] = False
    elif any(v is None for v in vals):
        out["fully_issued"] = None
        out["status"] = "not measured"
        out["reason"] = "; ".join(c.get("reason", "") for c in comps if c["fully_issued"] is None)
        sys.stderr.write("NOT MEASURED load.py %s: %s\n" % (out["run"], out["reason"]))
    else:
        out["fully_issued"] = True
    # whether the run counts (owner ruling 2026-12-17, Q1)
    ep = C.load_json(endpoint_json) if endpoint_json and os.path.exists(endpoint_json) else None
    E = ep.get("E") if ep and ep.get("status") == "measured" else None
    tE = ep.get("t_endpoint") if ep else None
    aborts = [x for _, x in rows if x.startswith("ABORT")]
    out["E"], out["t_endpoint"] = E, tE
    if aborts:
        counts, why = False, "harness error: %s" % aborts[0][:120]
    elif E is None:
        counts, why = None, "endpoint not measured (no endpoint.json)"
    elif E is False:
        counts = out["fully_issued"]
        why = "E false: the load must be fully issued in the window" + (
            "" if counts else ": " + "; ".join("%s: %s" % (c["component"], c.get("reason") or "not fully issued")
                                               for c in comps if c["fully_issued"] is not True))
    elif tE is None:
        counts, why = None, "E true but the endpoint time is unknown"
    else:
        res = []
        for c in comps:
            if c["component"] == "H-B8 fetch":
                v, w = b8_on_plan(c, tE)
            elif c["component"] == "H-B13 container":
                v, w = b13_on_plan(c, tE)
            elif c["component"] == "H-C1 stalled connections":
                v, w = c1_on_plan(c, tE, "connect_fail", "sent_done")
            else:
                v, w = c1_on_plan(c, tE, "frame_fail", None)
            c["on_plan_to_endpoint"], c["on_plan_why"] = v, w
            res.append(v)
        counts = False if any(v is False for v in res) else None if any(v is None for v in res) else True
        why = "E true: every component on plan up to t_E" if counts else "; ".join(
            "%s: %s" % (c["component"], c["on_plan_why"]) for c in comps if c["on_plan_to_endpoint"] is not True)
    out["counts"], out["counts_why"] = counts, why
    out["made_line_absent"] = any(c.get("made_line_absent") for c in comps)
    for c in comps:
        c.pop("_slines", None)
        c.pop("_ev", None)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--endpoint", help="endpoint.json of the same run (needed for 'counts' when E is true or false)")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    C.dump_json(analyse(a.run, a.endpoint), a.out)


if __name__ == "__main__":
    main()
