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
fully_issued is true / false / null (null = an input is missing: "not measured"; decide.py does not count such a run).

Usage: load.py RUN_DIR [--out load.json]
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
                slines.append(kv(l))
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
    return d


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
            d.update(fully_issued=None, reason="missing input: no 'B13 MADE' line (run.log made: or container stdout)")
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
    return d


def analyse(run):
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
        out.update(status="not measured", fully_issued=None, reason="no attacker component found in run.log")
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
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    C.dump_json(analyse(a.run), a.out)


if __name__ == "__main__":
    main()
