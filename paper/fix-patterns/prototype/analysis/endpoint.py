#!/usr/bin/env python3
"""endpoint.py: E of one run (DESIGN 5.1 "E = the case's frozen endpoint reached (OOM, ExitUtil.terminate, halt, hprof
creation, process exit)"; definitions in cases.json, as f2/queue-counted.sh ep()).

E is true if any of:
  oom                 'OutOfMemoryError' in logs/nm.log or nm.out (any thread; f2/queue-counted.sh ep());
  exitutil_terminate  'ExitUtil: Exiting with status' in logs/nm.log;
  exitutil_halt       'ExitUtil: Halt with status' in logs/nm.log;
  process_exit        the NM exited before cluster_stop: endpoint.txt starts 'victim NM=exited', or the run.log line
                      'victim NM=exited', or nm.exit written before the cluster_stop line;
  hprof               an *.hprof in the run directory other than the ledger's diagnostic dump (diag-0.9B.hprof).
Fallback for filed copies without logs/nm.log and nm.out: the sections of endpoint.txt (lib.sh cluster_stop:
"first OutOfMemoryError in NM log", "nm.out" (first 30 non-ulimit lines only), "dumps"); the output names the source.
t_endpoint (used by probe.py: ops after the endpoint count as ERR) is the earliest time found: the NM log line time
(log4j, UTC offset from cases.json; used only if it falls inside the run.log time span), the nm.exit time (if before
cluster_stop), an hprof's mtime. If E is true and no time is found, t_endpoint is null and probe.py says so.
Not measured: none of logs/nm.log, nm.out, endpoint.txt present.

Usage: endpoint.py RUN_DIR [--cases cases.json] [--out endpoint.json]
"""
import argparse, glob, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a18common as C  # noqa: E402

SCRIPT = "endpoint.py"


def scan_log(lines, patterns, off_min):
    """First match per pattern: {kind: {line, t}} with t from the nearest preceding log4j timestamp."""
    hits = {}
    last_t = None
    for i, line in enumerate(lines):
        t = C.log4j_epoch(line, off_min)
        if t is not None:
            last_t = t
        for kind, pat in patterns.items():
            if kind not in hits and pat in line:
                hits[kind] = {"line": i + 1, "text": line.strip()[:200], "t": last_t}
    return hits


def endpoint_txt_sections(path):
    secs, cur = {}, "_head"
    secs[cur] = []
    for line in C.read_lines(path):
        if line.startswith("--- "):
            cur = line[4:].strip()
            secs[cur] = []
        else:
            secs[cur].append(re.sub(r"^\d+[-:](?!\d\d-\d\d )", "", line) if cur.startswith("first OutOfMemoryError") or cur == "markers" else line)
    return secs


def sec(secs, prefix):
    for k, v in secs.items():
        if k.startswith(prefix):
            return v
    return None


def analyse(run, cases_path, case_key="hadoop-nm"):
    cfg = C.load_json(cases_path)[case_key]
    off = C.parse_offset(cfg.get("nm_log_utc_offset", "+0000"))
    pats = cfg["log_patterns"]
    nmlog, nmout, ept = C.find(run, "nm.log"), C.find(run, "nm.out"), C.find(run, "endpoint.txt")
    if not (nmlog or nmout or ept):
        return C.not_measured(SCRIPT, run, "missing input: none of logs/nm.log, nm.out, endpoint.txt")
    try:
        rows = C.runlog(run)
    except C.Missing:
        rows = []
    span = (rows[0][0], rows[-1][0]) if rows else None
    stop_t = None
    for t, text in rows:
        if C.WINDOW_END_MARKER in text:
            stop_t = t   # last cluster_stop line
    evidence, times, sources, notes = [], [], [], []

    def add(kind, src, detail, t=None, t_src=None):
        evidence.append({"kind": kind, "source": src, "detail": detail})
        if t is not None:
            if span and not (span[0] - 60 <= t <= span[1] + 60):
                notes.append("%s time %.3f outside the run.log span: not used" % (kind, t))
            else:
                times.append((t, t_src or src))

    if nmlog or nmout:
        for name, p in (("nm.log", nmlog), ("nm.out", nmout)):
            if not p:
                continue
            sources.append(C.rel(run, p))
            use = pats if name == "nm.log" else {"oom": pats["oom"]}
            for kind, h in sorted(scan_log(C.read_lines(p), use, off).items()):
                add(kind, name, "line %d: %s" % (h["line"], h["text"]), h["t"], name + " log time")
    else:
        sources.append(C.rel(run, ept) + " (fallback: harness summary of nm.log; nm.out section is the first 30 lines)")
        s = endpoint_txt_sections(ept)
        oom = [l for l in (sec(s, "first OutOfMemoryError") or []) if l.strip()]
        if oom:
            h = scan_log(oom, {"oom": pats["oom"]}, off).get("oom")
            if h:
                add("oom", "endpoint.txt nm.log section", h["text"], h["t"], "nm.log log time")
        for kind in ("exitutil_terminate", "exitutil_halt"):
            h = scan_log(oom + (sec(s, "markers") or []), {kind: pats[kind]}, off).get(kind)
            if h:
                add(kind, "endpoint.txt", h["text"], h["t"], "nm.log log time")
        h = scan_log(sec(s, "nm.out") or [], {"oom": pats["oom"]}, off).get("oom")
        if h:
            add("oom", "endpoint.txt nm.out section", h["text"])
        for l in sec(s, "dumps") or []:
            m = re.search(r"(\S+\.hprof)\s*$", l)
            if m and os.path.basename(m.group(1)) not in cfg["hprof_not_endpoint"]:
                add("hprof", "endpoint.txt dumps section", os.path.basename(m.group(1)))
    # process exit
    if ept:
        head = C.read_lines(ept)[:1]
        if head and head[0].startswith("victim NM=exited"):
            add("process_exit", "endpoint.txt", head[0].strip())
    for t, text in rows:
        if "victim NM=exited" in text:
            add("process_exit", "run.log", text[:120])
            break
    ex = C.find(run, "nm.exit")
    if ex:
        txt = " ".join(C.read_lines(ex)).strip()
        m = re.match(r"exit=(-?\d+)\s+(\d+)", txt)
        if m:
            t_exit = int(m.group(2)) / 1000.0
            if stop_t is not None and t_exit < stop_t:
                add("process_exit", "nm.exit", "exit=%s before cluster_stop" % m.group(1), t_exit, "nm.exit")
            elif stop_t is None:
                notes.append("nm.exit present (exit=%s) but run.log has no cluster_stop line: not used" % m.group(1))
    # hprof files in the run directory
    for p in sorted(glob.glob(os.path.join(run, cfg["hprof_glob"]))):
        b = os.path.basename(p)
        if b in cfg["hprof_not_endpoint"]:
            notes.append("%s is the diagnostic dump (not an endpoint)" % b)
            continue
        add("hprof", "run directory", b, os.path.getmtime(p), "hprof mtime")
    # de-duplicate evidence kinds in order
    kinds = sorted(set(e["kind"] for e in evidence))
    t_end, t_src = (min(times) if times else (None, None))
    E = bool(evidence)
    return {"script": SCRIPT, "run": os.path.basename(os.path.normpath(run)), "status": "measured", "E": E,
            "kinds": kinds, "evidence": evidence, "t_endpoint": round(t_end, 3) if t_end is not None else None,
            "t_endpoint_source": t_src, "t_endpoint_unknown": E and t_end is None, "sources": sources, "notes": notes,
            "rule": "DESIGN 5.1 E; cases.json hadoop-nm"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--cases", default=os.path.join(C.SCRIPT_DIR, "cases.json"))
    ap.add_argument("--out")
    a = ap.parse_args()
    if not os.path.isdir(a.run):
        sys.exit("no run directory %s" % a.run)
    C.dump_json(analyse(a.run, a.cases), a.out)


if __name__ == "__main__":
    main()
