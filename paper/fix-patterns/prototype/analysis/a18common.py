#!/usr/bin/env python3
"""A18 analysis: shared helpers for the per-run scripts and decide.py (standard library only; imported, not run).

Run-directory layout (harness/lib.sh). A file is looked up at the node path first, then at the path used by the filed
copies under hooks/hadoop/{smoke,f2}/ (where ledger files sit at the top of the run directory and endpoint.txt may be
named endpoint-and-ledger.txt). Nothing here decides a rule; the rules live in the per-script modules and decide.py.
"""
import datetime, json, os, re, sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

CANDIDATES = {
    "run.log": ["run.log"],
    "endpoint.txt": ["endpoint.txt", "endpoint-and-ledger.txt"],
    "nm.log": ["logs/nm.log"],
    "nm.out": ["nm.out"],
    "nm.exit": ["nm.exit"],
    "ledger.log": ["ledger/ledger.log", "ledger.log"],
    "ledger.csv": ["ledger/ledger.csv", "ledger.csv"],
    "ledger-recount.log": ["ledger/ledger-recount.log", "ledger-recount.log"],
    "hook-events.log": ["ledger/hook-events.log", "hook-events.log"],
    "nm-gc.log": ["nm-gc.log"],
    "vmflags.txt": ["vmflags.txt"],
    "cmdline.txt": ["cmdline.txt"],
    "probe-nm.log": ["probe-nm.log"],
    "probe-victim.log": ["probe-victim.log"],
    "attacker-b8.log": ["attacker-b8.log"],
    "c1-attacker.log": ["c1-attacker.log"],
    "c1-control.log": ["c1-control.log"],
    "state": ["state"],
    "summary.json": ["summary.json"],
    "h13-count.json": ["h13-count.json"],
}

# Attack-window markers: identical to harness/a18-summary.py (start = first of these in run.log; end = the last
# "victim NM=" line, written by lib.sh cluster_stop).
WINDOW_START_MARKERS = ("H-B8 fetch keys=", "submit H-B13", "H-C1 attacker:", "H-C1 control:")
WINDOW_END_MARKER = "victim NM="

LEDGER_CSV_HEADER = ("epoch,mode,used,budget,external,phantom_bytes,site_held,family_held,top5_owners,refusals,"
                     "gc_requests,gc_assists,assist_stw_ms,reaper_released_bytes,reaper_backlog,ledger_footprint_bytes,"
                     "reclaims,reclaimed_bytes,victim_actions,owners,live_charges,phantom_refs,explicit_release_ignored,"
                     "breaker_g1_runs").split(",")

CHARGING_MODES = ("SIMPLE", "SIMPLE_PLUS", "THROWER", "PERSITE", "PARTITION", "D1", "D1_NOGC", "D14")
LEDGER_MODES = CHARGING_MODES + ("BREAKER", "OFF")


class Missing(Exception):
    """A required input is missing: the caller reports "not measured" (never a pass)."""


def find(run, name):
    for rel in CANDIDATES.get(name, [name]):
        p = os.path.join(run, rel)
        if os.path.exists(p):
            return p
    return None


def need(run, name):
    p = find(run, name)
    if p is None:
        raise Missing("missing input: %s (looked for %s)" % (name, ", ".join(CANDIDATES.get(name, [name]))))
    return p


def read_lines(path):
    with open(path, errors="replace") as f:
        return f.read().splitlines()


def rel(run, path):
    return os.path.relpath(path, run) if path else None


def input_record(run, names):
    """Deterministic record of which inputs were present (relative path and size; no mtimes)."""
    out = {}
    for n in names:
        p = find(run, n)
        out[n] = {"path": rel(run, p), "bytes": os.path.getsize(p)} if p else None
    return out


def dump_json(obj, out_path=None):
    s = json.dumps(obj, indent=1, sort_keys=True) + "\n"
    if out_path:
        d = os.path.dirname(os.path.abspath(out_path))
        os.makedirs(d, exist_ok=True)
        with open(out_path, "w") as f:
            f.write(s)
    else:
        sys.stdout.write(s)


def not_measured(script, run, reason, extra=None):
    sys.stderr.write("NOT MEASURED %s %s: %s\n" % (script, os.path.basename(os.path.normpath(run)), reason))
    d = {"script": script, "run": os.path.basename(os.path.normpath(run)), "status": "not measured", "reason": reason}
    if extra:
        d.update(extra)
    return d


# ------------------------------------------------------------------ run.log
def runlog(run):
    """Parsed run.log: list of (epoch_s, text) for lines whose first field is a ms epoch."""
    p = need(run, "run.log")
    rows = []
    for line in read_lines(p):
        ms, _, rest = line.partition(" ")
        if not ms.isdigit():
            continue
        # rest = "HH:MM:SS text"
        _, _, text = rest.partition(" ")
        rows.append((int(ms) / 1000.0, text))
    return rows


def run_params(rows):
    """key=value tokens of the first run.log line (RUN=... case=... MODE=...)."""
    if not rows:
        return {}
    d = {}
    for tok in rows[0][1].split():
        if "=" in tok:
            k, _, v = tok.partition("=")
            d[k] = v
    return d


def window(rows):
    """(t0, t1) as in a18-summary.py: first attack marker, last 'victim NM=' line; None when absent."""
    t0 = t1 = None
    for t, text in rows:
        if t0 is None and any(m in text for m in WINDOW_START_MARKERS):
            t0 = t
        if WINDOW_END_MARKER in text:
            t1 = t
    return t0, t1


def first_marker(rows, marker, after=None):
    for t, text in rows:
        if marker in text and (after is None or t >= after):
            return t, text
    return None, None


def all_markers(rows, marker):
    return [(t, text) for t, text in rows if marker in text]


# ------------------------------------------------------------------ ledger
def parse_kv_list(s):
    d = {}
    if not s:
        return d
    for item in s.split(";"):
        if "=" in item:
            k, _, v = item.rpartition("=")
            try:
                d[k] = int(v)
            except ValueError:
                d[k] = v
    return d


ROW_RE = re.compile(r"(\d{9,11}\.\d{3},[A-Z_0-9]+,-?\d+,-?\d+,.*)$")


def parse_csv_row(line):
    f = line.split(",")
    if len(f) < 8:
        return None
    try:
        row = {"epoch": float(f[0]), "mode": f[1], "used": int(f[2]), "budget": int(f[3])}
    except ValueError:
        return None
    row["truncated"] = len(f) < len(LEDGER_CSV_HEADER)
    for i, k in enumerate(LEDGER_CSV_HEADER):
        if i < 4 or i >= len(f):
            continue
        v = f[i]
        if k in ("site_held", "family_held", "top5_owners"):
            row[k] = parse_kv_list(v)
        else:
            try:
                row[k] = int(v)
            except ValueError:
                row[k] = v
    return row


def ledger_rows(run):
    """ledger.csv rows (source "ledger.csv"); if the file is absent, the rows embedded in run.log lines
    ("ledger: <row>", lib.sh ledger_row, cut at 600 chars; source "run.log")."""
    p = find(run, "ledger.csv")
    rows = []
    if p:
        for line in read_lines(p)[1:]:
            r = parse_csv_row(line)
            if r:
                rows.append(r)
        return rows, "ledger.csv"
    rp = find(run, "run.log")
    if rp:
        seen = set()
        for line in read_lines(rp):
            m = ROW_RE.search(line)
            if m:
                r = parse_csv_row(m.group(1))
                if r and r["epoch"] not in seen:
                    seen.add(r["epoch"])
                    rows.append(r)
        rows.sort(key=lambda r: r["epoch"])
        if rows:
            return rows, "run.log"
    return [], None


def ledger_events(run):
    """ledger.log lines: epoch site owner bytes used budget mode action [args]."""
    p = find(run, "ledger.log")
    if p is None:
        return None
    ev = []
    for line in read_lines(p):
        f = line.split()
        if len(f) < 8:
            continue
        try:
            ev.append({"t": float(f[0]), "site": f[1], "owner": f[2], "bytes": int(f[3]), "used": int(f[4]),
                       "budget": int(f[5]), "mode": f[6], "action": f[7], "args": f[8:]})
        except ValueError:
            continue
    return ev


def ledger_start(run):
    ev = ledger_events(run)
    if not ev:
        return None
    for e in ev:
        if e["action"] == "START":
            kv = parse_kv_list((e["args"][0] if e["args"] else "").replace(",", ";"))
            return dict(kv, budget=e["budget"], mode=e["mode"], t=e["t"])
    return None


def mode_of(run, rows=None):
    rows = rows if rows is not None else runlog(run)
    m = run_params(rows).get("MODE")
    if m:
        return m
    st = ledger_start(run)
    return st["mode"] if st else None


def family_of_site(site):
    """Site family = the text before the first '.' (H-B8.entry@... -> H-B8)."""
    return site.split(".", 1)[0] if "." in site else site


# ------------------------------------------------------------------ budget.json
def load_json(path):
    with open(path) as f:
        return json.load(f)


def get_path(d, path):
    """path: list of keys (keys may contain dots and spaces)."""
    cur = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            raise KeyError("budget.json has no %s" % " / ".join(map(str, path)))
        cur = cur[k]
    return cur


# ------------------------------------------------------------------ time
LOG4J_RE = re.compile(r"^(?:\d+[-:])?(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3}) ")


def log4j_epoch(line, utc_offset_min=0):
    m = LOG4J_RE.match(line)
    if not m:
        return None
    t = datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    return t.timestamp() + int(m.group(2)) / 1000.0 - utc_offset_min * 60


def parse_offset(s):
    """'+0000' / '-0700' -> minutes."""
    m = re.match(r"^([+-])(\d\d):?(\d\d)$", s)
    if not m:
        raise ValueError("bad UTC offset %r" % s)
    v = int(m.group(2)) * 60 + int(m.group(3))
    return v if m.group(1) == "+" else -v


def frac(a, b):
    return round(a / b, 4) if b else None
