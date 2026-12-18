#!/usr/bin/env python3
"""overhead.py: A18 overhead and false-refusal benchmark, Hadoop (DESIGN-v3 6 and 7; OH-PACKAGE.md).

Python 3 standard library only; run with python3 -I. Reads run directories (oh-run.sh, oh-warmup.sh layout) and
writes JSON / Markdown. Never writes into a run directory. Deterministic (no clock, sorted keys).

Reuses the frozen parsers of prototype/analysis (not modified; imported read-only, sha256-checked against the frozen
MANIFEST, no bytecode written there): a18common (run.log, ledger.csv, ledger.log, log4j time), held.gc_time (GC-log
date stamps), gccost.SYSGC_RE / pause_s (System.gc() records, record pauses), probe.pct (percentiles).

Subcommands
  budget WARMUP_RUN... [--f2-budget budget.json] [--out oh-budget.json]
      B per daemon (nn, nm) and heap by the AMENDMENT-A2 rule (f2/budget.py): H = "PS Old Gen" Usage.max (all
      warm-ups of a heap must agree), L_base = max over the warm-ups of heap used after 2 x jcmd GC.run minus ledger
      charges (OFF: 0), C_cache = 0 (DESIGN 2.3, Hadoop), B = int(0.85 x H - C_cache - L_base). NM at 2 GiB: the frozen
      F2 B is used (budget.json "B"); the value from these warm-ups is reported beside it.
  run RUN_DIR [--out metrics.json]
      Per-run metrics (OH-PACKAGE 5): throughput, latencies, CPU, GC pause fraction, allocation rate per measured
      daemon and phase; ledger counters, ledger System.gc() count and STW, ledger footprint, refusals; validity.
  report RUN_DIR_OR_METRICS_JSON... [--out-json overhead.json] [--out-md overhead.md] [--include-smoke]
      Per workload x heap: per-round paired ratios of OFF, ON vs the round's BASE (mean of B1 and B2), the A/A
      (B2 vs B1), mean delta with a 95 % t CI, the A/A noise floor, the detectable effect (80 % power), the
      thresholds (reported, not tuned), refusal and System.gc() counts, the K7 criterion at the default heap, and
      the x5 -> x10 rule (cells listed under "extend").
"""
import argparse, glob, hashlib, json, math, os, re, statistics, struct, sys

sys.dont_write_bytecode = True   # never write __pycache__ into the frozen analysis directory
HERE = os.path.dirname(os.path.abspath(__file__))
ANALYSIS = os.environ.get("A18_ANALYSIS") or next(
    (d for d in (os.path.join(HERE, "..", "..", "analysis"), os.path.join(HERE, "analysis-copy"))
     if os.path.exists(os.path.join(d, "a18common.py"))), None)
FROZEN = {  # prototype/analysis/MANIFEST.sha256 (F2-SIGNED, 2026-12-17)
    "a18common.py": "12e79672abd2297afe841b1e129ec20bf66905192483e7184bcefd0608b7ab6a",
    "held.py": "6745060b12c3445c6c23c2de4daa5c235ba8a451af7a1c099e9d34a6ddebb090",
    "gccost.py": "da9b9af3cb197a4e2747561799989efa96a1651c309c6fc8c0983206c12b0997",
    "probe.py": "30894e4ab0f2c7cef4a400df95122295416ebcaa6b3cf2a6166882db76adb1c1",
}
if ANALYSIS is None:
    sys.exit("overhead.py: frozen analysis scripts not found (set A18_ANALYSIS)")
for _f, _h in FROZEN.items():
    with open(os.path.join(ANALYSIS, _f), "rb") as _fh:
        if hashlib.sha256(_fh.read()).hexdigest() != _h:
            sys.exit("overhead.py: %s/%s does not have the frozen sha256" % (ANALYSIS, _f))
sys.path.insert(0, os.path.abspath(ANALYSIS))
import a18common as C          # noqa: E402
from held import gc_time       # noqa: E402
from gccost import SYSGC_RE, pause_s   # noqa: E402
from probe import pct          # noqa: E402

H_ROOM = 0.15
C_CACHE = 0
ARMS = ("B1", "B2", "OFF", "ON")
WORKLOADS = ("nnbench", "terasort", "cfail")
HEAPS = ("default", "2g")
NN_OPS = ("create", "mkdirs", "fileStatus")
THR_LOSS_MAX = 0.05      # DESIGN 6: throughput loss <= 5 %
P99_MAX = 0.10           # DESIGN 6: p99 <= +10 %
CI_HALF_MAX = 0.025      # DESIGN 6: x5 -> x10 if the 95 % CI half-width of the throughput difference > 2.5 %
ROUNDS_MIN, ROUNDS_MAX = 5, 10

# Student t quantiles (two-sided 95 %: 0.975; one-sided 80 % power: 0.80), df 1..30; normal beyond.
T975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
        2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]
T80 = [1.376, 1.061, 0.978, 0.941, 0.920, 0.906, 0.896, 0.889, 0.883, 0.879, 0.876, 0.873, 0.870, 0.868, 0.866,
       0.865, 0.863, 0.862, 0.861, 0.860, 0.859, 0.858, 0.858, 0.857, 0.856, 0.856, 0.855, 0.855, 0.854, 0.854]


def tq(table, df, normal):
    return table[df - 1] if 1 <= df <= len(table) else normal


def r6(x):
    return None if x is None else round(x, 6)


def lines(path):
    return C.read_lines(path) if path and os.path.exists(path) else []


# ===================================================================== budget
def read_kv(p):   # warmup.txt format of hooks/hadoop/harness/f2-warmup.sh (as f2/budget.py read_kv)
    d = {}
    for line in lines(p):
        k, _, v = line.strip().partition(" ")
        d[k] = v
    return d


def old_gen_pool(p):
    if not os.path.exists(p):
        return None
    for b in C.load_json(p).get("beans", []):
        if b.get("name", "").endswith("name=PS Old Gen"):
            return {"max": b["Usage"]["max"], "committed": b["Usage"]["committed"]}
    return None


def cmd_budget(a):
    per = {}
    for run in a.runs:
        params = C.run_params(C.runlog(run))
        heap = params.get("HEAP")
        for d in ("nn", "nm"):
            kv = read_kv(os.path.join(run, "warmup-%s.txt" % d))
            if not kv:
                continue
            used = int(float(kv.get("heap_used_after_gc_bytes") or 0))
            led = kv.get("ledger_used", "")
            led = int(led) if led.isdigit() else 0
            pool = old_gen_pool(os.path.join(run, "jmx-pools-%s.json" % d))
            per.setdefault((heap, d), []).append({
                "run": os.path.basename(os.path.normpath(run)), "heap_after_gc": used, "ledger_used": led,
                "l_base": used - led, "old_gen_max": pool["max"] if pool else None,
                "max_heap_flag": int(kv["max_heap_flag"]) if kv.get("max_heap_flag", "").isdigit() else None,
                "heap_after_histo_gc": int(float(kv.get("heap_used_after_histo_gc_bytes") or 0))})
    f2 = C.load_json(a.f2_budget) if a.f2_budget else None
    out = {"rule": "B = int((1 - h) x H - C_cache - L_base), h = 0.15, C_cache = 0 (DESIGN 2.3 Hadoop), H = 'PS Old Gen'"
                   " Usage.max at the OFF idle warm-ups (AMENDMENT-A2), L_base = max over the warm-ups of heap used"
                   " after 2 x jcmd GC.run - ledger charges (OFF: 0) (R-M6; f2/budget.py)",
           "h": H_ROOM, "c_cache": C_CACHE, "status": "DRAFT (not frozen; the owner signs OH-SIGNED)", "daemons": {}}
    for (heap, d), ws in sorted(per.items()):
        hs = sorted({w["old_gen_max"] for w in ws})
        key = "%s@%s" % (d, heap)
        e = {"warmups": sorted(ws, key=lambda w: w["run"]), "n_warmups": len(ws), "H_values": hs,
             "H_agree": len(hs) == 1 and hs[0] is not None, "xmx": sorted({w["max_heap_flag"] for w in ws})}
        if e["H_agree"]:
            H = hs[0]
            L = max(w["l_base"] for w in ws)
            B = int((1 - H_ROOM) * H - C_CACHE - L)
            e.update({"H": H, "L_base": L, "B_rule": B, "B": B, "B_source": "this rule, these warm-ups"})
            if d == "nm" and heap == "2g" and f2:
                e["B"] = f2["B"]
                e["B_source"] = ("frozen F2 B (f2/budget.json, signed 2026-12-17: H %d, L_base %d); B_rule from these"
                                 " idle warm-ups is reported only" % (f2["H"], f2["l_base_nm"]))
                e["F2_H_equal"] = f2["H"] == H
        else:
            e["B"] = None
            e["B_source"] = "not measured: warm-ups disagree on H or H missing"
        out["daemons"][key] = e
    C.dump_json(out, a.out)


# ===================================================================== per run
def phases_of(rows):
    ph = {}
    for t, text in rows:
        m = re.match(r"PHASE (\S+) (BEGIN|END)(?: rc=(-?\d+))?", text)
        if not m:
            continue
        p = ph.setdefault(m.group(1), {})
        if m.group(2) == "BEGIN":
            p["t0"] = t
        else:
            p["t1"] = t
            p["rc"] = int(m.group(3)) if m.group(3) is not None else None
    for p in ph.values():
        if "t0" in p and "t1" in p:
            p["dur_s"] = round(p["t1"] - p["t0"], 3)
    return ph


def cpu_phase(run, phase):
    """CPU seconds in the phase: NN, NM process (utime + stime) and the node (/proc/stat busy)."""
    p = os.path.join(run, "cpu.log")
    tck, b, e = 100, None, None
    for line in lines(p):
        f = line.split()
        if line.startswith("# CLK_TCK"):
            tck = int(f[2])
            continue
        if len(f) < 8:
            continue
        if f[1] == phase + ":BEGIN":
            b = f
        elif f[1] == phase + ":END":
            e = f
    if not b or not e:
        return None

    def dif(i, j):
        try:
            return ((int(e[i]) + int(e[j])) - (int(b[i]) + int(b[j]))) / tck
        except ValueError:
            return None
    try:
        node = (int(e[6]) - int(b[6])) / tck
    except ValueError:
        node = None
    return {"nn_cpu_s": r6(dif(2, 3)), "nm_cpu_s": r6(dif(4, 5)), "node_cpu_s": r6(node)}


GC_REC_RE = re.compile(r"\[(?:Full )?GC \(")
STOPPED_RE = re.compile(r"Total time for which application threads were stopped: ([0-9.]+) seconds")


def gc_phase(run, d, t0, t1):
    """GC pause fraction in [t0, t1]: record pauses (GC lines) and safepoint stops (PrintGCApplicationStoppedTime)."""
    g = os.path.join(run, "%s-gc.log" % d)
    if not os.path.exists(g):
        return None
    rec = stop = 0.0
    nrec = nstop = 0
    for l in lines(g):
        t = gc_time(l)
        if t is None or t < t0 or t > t1:
            continue
        if GC_REC_RE.search(l) and "[Times:" in l:
            ps = pause_s(l)
            if ps is not None:
                rec += ps
                nrec += 1
        m = STOPPED_RE.search(l)
        if m:
            stop += float(m.group(1))
            nstop += 1
    dur = t1 - t0
    return {"gc_records": nrec, "gc_pause_s": r6(rec), "gc_pause_frac": r6(rec / dur) if dur > 0 else None,
            "safepoint_stops": nstop, "stopped_s": r6(stop), "stopped_frac": r6(stop / dur) if dur > 0 else None}


def system_gc(run, d):
    """System.gc()-caused collections over the whole run (count, STW ms) (gccost.py records)."""
    g = os.path.join(run, "%s-gc.log" % d)
    if not os.path.exists(g):
        return None
    n, ms = 0, 0.0
    for l in lines(g):
        if SYSGC_RE.search(l):
            n += 1
            ms += (pause_s(l) or 0) * 1000
    return {"collections": n, "stw_ms": round(ms, 1)}


def jstat_samples(run, d):
    """jstat -gc -t samples as (epoch_s, EC, EU, YGC, FGC) (KB); epoch from sun.rt.createVmBeginTime."""
    vs = lines(os.path.join(run, "vmstart-%s.txt" % d))
    if not vs or "=" not in vs[0]:
        return None
    try:
        start = int(vs[0].split("=", 1)[1]) / 1000.0
    except ValueError:
        return None
    hdr, out = None, []
    for l in lines(os.path.join(run, "jstat-%s.log" % d)):
        f = l.split()
        if not f:
            continue
        if f[0] == "Timestamp":
            hdr = f
            continue
        if hdr is None or len(f) != len(hdr):
            continue
        try:
            v = dict(zip(hdr, f))
            out.append((start + float(v["Timestamp"]), float(v["EC"]), float(v["EU"]), int(v["YGC"]), int(v["FGC"])))
        except (KeyError, ValueError):
            continue
    return out


def alloc_phase(samples, t0, t1):
    """Eden allocation in [t0, t1] from consecutive jstat samples: dEU without a GC; (EC_prev - EU_prev) + EU plus
    (k - 1) x EC with k collections in between (eden assumed full at each GC). Bytes per second."""
    if not samples:
        return None
    s = [x for x in samples if t0 <= x[0] <= t1]
    if len(s) < 2:
        return None
    tot = 0.0
    for a, b in zip(s, s[1:]):
        k = (b[3] - a[3]) + (b[4] - a[4])
        tot += max(0.0, b[2] - a[2]) if k == 0 else (max(0.0, a[1] - a[2]) + b[2] + (k - 1) * b[1])
    return r6(tot * 1024 / (s[-1][0] - s[0][0]))


def ledger_part(run, d):
    ld = os.path.join(run, "ledger-%s" % d)
    if not os.path.isdir(ld):
        return {"status": "absent"}
    rows, src = C.ledger_rows(ld)
    ev = C.ledger_events(ld)
    if not rows and ev is None:
        return {"status": "absent"}
    o = {"status": "measured", "csv_rows": len(rows)}
    if rows:
        last = rows[-1]
        for k in ("refusals", "gc_requests", "gc_assists", "assist_stw_ms", "reaper_released_bytes"):
            o[k] = last.get(k)
        for k in ("used", "ledger_footprint_bytes", "owners", "live_charges", "phantom_refs", "phantom_bytes"):
            vals = [r.get(k) for r in rows if isinstance(r.get(k), int)]
            o[k + "_max"] = max(vals) if vals else None
        o["budget"] = last.get("budget")
        o["mode"] = last.get("mode")
    if ev is not None:
        acts = {}
        for e in ev:
            acts[e["action"]] = acts.get(e["action"], 0) + 1
        o["actions"] = acts
        o["refuse_lines"] = acts.get("REFUSE", 0)
        o["refuse_by_site"] = {}
        for e in ev:
            if e["action"] == "REFUSE":
                o["refuse_by_site"][e["site"]] = o["refuse_by_site"].get(e["site"], 0) + 1
        st = C.ledger_start(ld)
        o["start"] = st
    he = os.path.join(ld, "hook-events.log")
    if os.path.exists(he):
        evict = guard = 0
        for l in lines(he):
            f = l.split()
            if len(f) >= 8 and f[7] == "EVICT":
                cnt = [x for x in f[8:] if x.startswith("count=")]
                evict += int(cnt[0][6:]) if cnt else 1
            elif len(f) >= 8 and f[7] == "GUARD_OVERBUDGET":
                guard += 1
        o["evicted_entries"] = evict
        o["guard_overbudget"] = guard
    return o


A18_CLASS_RE = re.compile(r"a18\.ledger\.|A18")


def histo_part(run, d):
    p = os.path.join(run, "histo-%s-end.txt" % d)
    if not os.path.exists(p):
        return None
    n = b = 0
    total = None
    classes = {}
    for l in lines(p):
        f = l.split()
        if len(f) >= 4 and f[0].endswith(":") and A18_CLASS_RE.search(f[3]):
            n += int(f[1])
            b += int(f[2])
            classes[f[3]] = int(f[2])
        elif f and f[0] == "Total" and len(f) >= 3:
            total = int(f[2])
    return {"a18_instances": n, "a18_bytes": b, "a18_classes": classes, "live_total_bytes": total}


def nnbench_out(path):
    d = {}
    for l in lines(path):
        for k, rx in (("ops", r"# operations: (\d+)"), ("elapsed_ms", r"Elapsed Time: (\d+)"),
                      ("ops_per_s", r"Ops per sec: ([0-9.]+)"), ("avg_ms", r"Average Time: (\d+)")):
            m = re.search(rx, l)
            if m:
                d[k] = float(m.group(1))
    return d


def nnbench_window(path, op, phase_end):
    """The tool's measured section of op: 'Starting N op(s).' .. '--- op inputs ---' (log4j lines of the client; its
    time zone is recovered as the multiple of 15 min nearest to phase END - last client log line)."""
    ls = [l for l in lines(path) if C.log4j_epoch(l) is not None]
    if not ls or phase_end is None:
        return None
    off = round((phase_end - C.log4j_epoch(ls[-1])) / 900.0) * 900.0
    t0 = t1 = None
    for l in ls:
        if re.search(r"Starting \d+ %s\(s\)\." % re.escape(op), l):
            t0 = C.log4j_epoch(l) + off
        elif "--- %s inputs ---" % op in l and t0 is not None:
            t1 = C.log4j_epoch(l) + off
    return (t0, t1) if t0 is not None and t1 is not None and t1 > t0 else None


def cpu_window(run, t0, t1):
    """CPU seconds in [t0, t1] from the 1 s sampler (cpu-samples.log), rate between the first and last sample inside
    the window scaled to the window length; None without two samples inside."""
    s = []
    for l in lines(os.path.join(run, "cpu-samples.log")):
        f = l.split()
        if len(f) != 5:
            continue
        try:
            s.append((int(f[0]) / 1000.0, int(f[1]), int(f[2]), int(f[3])))
        except ValueError:
            continue
    tck = 100
    for l in lines(os.path.join(run, "cpu.log")):
        if l.startswith("# CLK_TCK"):
            tck = int(l.split()[2])
    s = [x for x in s if t0 <= x[0] <= t1]
    if len(s) < 2 or s[-1][0] <= s[0][0]:
        return None
    k = (t1 - t0) / (s[-1][0] - s[0][0]) / tck
    return {"nn_cpu_s": r6((s[-1][1] - s[0][1]) * k), "nm_cpu_s": r6((s[-1][2] - s[0][2]) * k),
            "node_cpu_s": r6((s[-1][3] - s[0][3]) * k)}


class AvroReader:
    """Minimal Avro binary datum decoder for MapReduce .jhist files ("Avro-Binary" header line, the writer schema as
    one JSON line, then the Event datums back to back; Hadoop 3 default mapreduce.jobhistory.jhist.format=binary).
    Unions decode as {record name: value} for records, as the bare value otherwise (the Avro JSON shape)."""

    def __init__(self, data, schema):
        self.b, self.i, self.names = data, 0, {}
        self.schema = self.register(schema)

    def register(self, s):
        if isinstance(s, dict):
            if s.get("type") in ("record", "error"):
                self.names[s["name"]] = s
                for f in s["fields"]:
                    f["type"] = self.register(f["type"])
            elif s.get("type") in ("enum", "fixed"):
                self.names[s["name"]] = s
            elif s.get("type") == "array":
                s["items"] = self.register(s["items"])
            elif s.get("type") == "map":
                s["values"] = self.register(s["values"])
        elif isinstance(s, list):
            return [self.register(x) for x in s]
        return s

    def long(self):
        shift = n = 0
        while True:
            c = self.b[self.i]
            self.i += 1
            n |= (c & 0x7F) << shift
            if not c & 0x80:
                return (n >> 1) ^ -(n & 1)
            shift += 7

    def raw(self, n):
        v = self.b[self.i:self.i + n]
        if len(v) < n:
            raise EOFError
        self.i += n
        return v

    def blocks(self, item):
        out = []
        while True:
            n = self.long()
            if n == 0:
                return out
            if n < 0:
                n = -n
                self.long()
            for _ in range(n):
                out.append(item())

    def read(self, s):
        if isinstance(s, str):
            if s in self.names:
                return self.read(self.names[s])
            if s == "null":
                return None
            if s == "boolean":
                return self.raw(1) != b"\x00"
            if s in ("int", "long"):
                return self.long()
            if s == "float":
                return struct.unpack("<f", self.raw(4))[0]
            if s == "double":
                return struct.unpack("<d", self.raw(8))[0]
            if s in ("string", "bytes"):
                v = self.raw(self.long())
                return v.decode("utf-8", "replace") if s == "string" else v
            raise ValueError("avro type %r" % s)
        if isinstance(s, list):
            b = s[self.long()]
            v = self.read(b)
            nm = b if isinstance(b, str) else b.get("name")
            if nm in self.names and self.names[nm].get("type") == "record":
                return {nm: v}
            return v
        t = s["type"]
        if t in ("record", "error"):
            return {f["name"]: self.read(f["type"]) for f in s["fields"]}
        if t == "enum":
            return s["symbols"][self.long()]
        if t == "array":
            return self.blocks(lambda: self.read(s["items"]))
        if t == "map":
            return dict(self.blocks(lambda: (self.read("string"), self.read(s["values"]))))
        if t == "fixed":
            return self.raw(s["size"])
        return self.read(t)

    def datums(self):
        while self.i < len(self.b):
            try:
                yield self.read(self.schema)
            except (EOFError, IndexError):
                return


def jhist_events(path):
    """Events of a .jhist file, JSON ("Avro-Json") or binary ("Avro-Binary"), as {"type": ..., "event": {...}}."""
    with open(path, "rb") as f:
        data = f.read()
    head, _, rest = data.partition(b"\n")
    if head.strip() == b"Avro-Binary":
        sch, _, body = rest.partition(b"\n")
        for d in AvroReader(body, json.loads(sch.decode())).datums():
            yield d
        return
    for l in data.decode("utf-8", "replace").splitlines():
        if l.startswith("{"):
            try:
                j = json.loads(l)
            except ValueError:
                continue
            if "event" in j:
                yield j


def jhist(path):
    """Per job: name, attempt durations (successful map attempts; reduce shuffle and total) from a .jhist file."""
    start, maps, red, name, status = {}, [], [], None, None
    for j in jhist_events(path):
        ev = j.get("event", {})
        if not isinstance(ev, dict) or not ev:
            continue
        body = list(ev.values())[0]
        t = j.get("type")
        if t == "JOB_SUBMITTED":
            name = body.get("jobName")
        elif t in ("MAP_ATTEMPT_STARTED", "REDUCE_ATTEMPT_STARTED"):
            start[body.get("attemptId")] = body.get("startTime")
        elif t == "MAP_ATTEMPT_FINISHED" and body.get("taskStatus") == "SUCCEEDED":
            s = start.get(body.get("attemptId"))
            if s:
                maps.append(body["finishTime"] - s)
        elif t == "REDUCE_ATTEMPT_FINISHED" and body.get("taskStatus") == "SUCCEEDED":
            s = start.get(body.get("attemptId"))
            if s:
                red.append({"shuffle": body["shuffleFinishTime"] - s, "total": body["finishTime"] - s})
        elif t == "JOB_FINISHED":
            status = "SUCCEEDED"
        elif t in ("JOB_FAILED", "JOB_KILLED"):
            status = t
    return {"name": name, "status": status, "maps": maps, "reduces": red}


CONT_RE = re.compile(r"(container_\d+_\d+_\d+_(\d+))")


def cfail_nm(run):
    """Per worker container (sequence >= 2) from the NM log: RUNNING, 'Exit code ... is : N', EXITED_* times."""
    logs = sorted(glob.glob(os.path.join(run, "logs", "*nodemanager*.log")))
    c = {}
    for p in logs:
        for l in lines(p):
            m = CONT_RE.search(l)
            if not m or int(m.group(2)) < 2:
                continue
            t = C.log4j_epoch(l)
            if t is None:
                continue
            e = c.setdefault(m.group(1), {})
            if "transitioned from SCHEDULED to RUNNING" in l:
                e["running"] = t
            elif "Exit code from container" in l:
                e["exitcode_line"] = t
            elif "transitioned from RUNNING to EXITED_WITH_FAILURE" in l:
                e["exited"], e["failed"] = t, True
            elif "transitioned from RUNNING to EXITED_WITH_SUCCESS" in l:
                e["exited"], e["failed"] = t, False
    return c


def ms(xs):
    return [round(x * 1000, 3) for x in xs]


def run_metrics(run):
    rows = C.runlog(run)
    prm = C.run_params(rows)
    name = os.path.basename(os.path.normpath(run))
    wl, arm, heap = prm.get("WL"), prm.get("ARM"), prm.get("HEAP")
    out = {"run": name, "wl": wl, "arm": arm, "config": prm.get("CONFIG"), "heap": heap,
           "round": int(prm.get("ROUND", "0") or 0), "smoke": prm.get("SMOKE") == "1", "params": prm,
           "metrics": {}, "daemons": {}, "invalid": []}
    ph = phases_of(rows)
    out["phases"] = ph
    stop = [t for _, t in rows if t.startswith("daemons at stop:")]
    out["daemons_at_stop"] = stop[-1] if stop else None
    if not stop:
        out["invalid"].append("no 'daemons at stop' line")
    elif "exited" in stop[-1]:
        out["invalid"].append("a daemon exited before the stop: " + stop[-1])
    for p, v in sorted(ph.items()):
        if "dur_s" not in v:
            out["invalid"].append("phase %s incomplete" % p)
    M = out["metrics"]

    def per_phase(p, measured, win=None):
        """CPU, GC pause fraction and allocation of the measured daemons over the phase (or the window win)."""
        v = ph.get(p)
        if not v or "dur_s" not in v:
            return None
        t0, t1 = win if win else (v["t0"], v["t1"])
        cpu = cpu_window(run, t0, t1) if win else cpu_phase(run, p)
        if cpu:
            for k, x in cpu.items():
                if x is not None:
                    M["cpu.%s.%s" % (p, k)] = x
        for d in measured:
            g = gc_phase(run, d, t0, t1)
            if g:
                M["gc.%s.%s_pause_frac" % (p, d)] = g["gc_pause_frac"]
                M["gc.%s.%s_stopped_frac" % (p, d)] = g["stopped_frac"]
                out["daemons"].setdefault(d, {}).setdefault("gc_phase", {})[p] = g
            al = alloc_phase(jstat_samples(run, d), t0, t1)
            if al is not None:
                M["alloc.%s.%s_MBps" % (p, d)] = round(al / 1e6, 3)
        return cpu

    if wl == "nnbench":
        for op in NN_OPS:
            p = "nn-" + op
            nb = nnbench_out(os.path.join(run, "nnbench-%s.out" % op))
            out.setdefault("nnbench", {})[op] = nb
            v = ph.get(p, {})
            if v.get("rc") not in (0, None) or "ops_per_s" not in nb:
                out["invalid"].append("nnbench %s: rc=%s, no 'Ops per sec'" % (op, v.get("rc")) if "ops_per_s" not in nb
                                      else "nnbench %s: rc=%s" % (op, v.get("rc")))
                continue
            M["thr.%s.ops_per_s" % op] = nb["ops_per_s"]
            M["lat.%s.avg_ms" % op] = nb.get("avg_ms")
            win = nnbench_window(os.path.join(run, "nnbench-%s.out" % op), op, v.get("t1"))
            out["nnbench"][op]["window"] = [r6(win[0]), r6(win[1])] if win else None
            cpu = per_phase(p, ("nn",), win)
            if win and cpu and cpu["nn_cpu_s"] is not None and nb.get("ops"):
                M["cpu.%s.nn_cpu_ms_per_kop" % op] = round(cpu["nn_cpu_s"] * 1e6 / nb["ops"], 3)
    elif wl == "terasort":
        rows_n = int(prm.get("TS_ROWS", "0") or 0)
        jobs = {}
        for jf in sorted(glob.glob(os.path.join(run, "jhist", "*.jhist"))):
            j = jhist(jf)
            if j["name"]:
                jobs[j["name"]] = j
        out["jobs"] = {k: {"status": v["status"], "maps": len(v["maps"]), "reduces": len(v["reduces"])}
                       for k, v in sorted(jobs.items())}
        for p, jn, outf in (("teragen", "TeraGen", "teragen.out"), ("terasort", "TeraSort", "terasort.out")):
            v = ph.get(p, {})
            ok = any("completed successfully" in l for l in lines(os.path.join(run, outf)))
            if v.get("rc") != 0 or not ok:
                out["invalid"].append("%s: rc=%s, completed successfully=%s" % (p, v.get("rc"), ok))
                continue
            M["thr.%s.MBps" % p] = round(rows_n * 100 / 1e6 / v["dur_s"], 3)
            M["time.%s.s" % p] = v["dur_s"]
            j = jobs.get(jn)
            if j:
                if j["maps"]:
                    M["lat.%s.map_p50_ms" % p] = pct(j["maps"], 0.50)
                    M["lat.%s.map_p99_ms" % p] = pct(j["maps"], 0.99)
                if j["reduces"]:
                    sh = [x["shuffle"] for x in j["reduces"]]
                    M["lat.%s.shuffle_p50_ms" % p] = pct(sh, 0.50)
                    M["lat.%s.shuffle_p99_ms" % p] = pct(sh, 0.99)
            per_phase(p, ("nm",))
    elif wl == "cfail":
        v = ph.get("cfail", {})
        app = {}
        ap = os.path.join(run, "cfail-app.json")
        if os.path.exists(ap):
            try:
                app = C.load_json(ap).get("app", {})
            except ValueError:
                app = {}
        cs = cfail_nm(run)
        n = int(prm.get("CF_CONTAINERS", "0") or 0)
        nf = sum(1 for e in cs.values() if e.get("failed") is True)
        ns = sum(1 for e in cs.values() if e.get("failed") is False)
        out["cfail"] = {"app_state": app.get("state"), "final_status": app.get("finalStatus"),
                        "elapsed_ms": app.get("elapsedTime"), "exited_failure": nf, "exited_success": ns,
                        "client_rc": v.get("rc")}
        if app.get("state") != "FINISHED" or nf + ns != n or nf != n // 2:
            out["invalid"].append("cfail: app state %s, exited failure %d / success %d of %d"
                                  % (app.get("state"), nf, ns, n))
        elif "dur_s" in v:
            el = (app.get("elapsedTime") or 0) / 1000.0 or v["dur_s"]
            M["thr.cfail.containers_per_s"] = round(n / el, 4)
            M["time.cfail.app_s"] = round(el, 3)
            eh = [e["exited"] - e["exitcode_line"] for e in cs.values() if e.get("failed") and "exitcode_line" in e]
            lt = [e["exited"] - e["running"] for e in cs.values() if "exited" in e and "running" in e]
            out["cfail"]["exit_handling_ms"] = sorted(ms(eh))
            if eh:
                M["lat.cfail.exit_handling_p50_ms"] = pct(ms(eh), 0.50)
                M["lat.cfail.exit_handling_p99_ms"] = pct(ms(eh), 0.99)
            if lt:
                M["lat.cfail.lifetime_p50_ms"] = pct(ms(lt), 0.50)
                M["lat.cfail.lifetime_p99_ms"] = pct(ms(lt), 0.99)
            per_phase("cfail", ("nm",))
    else:
        out["invalid"].append("unknown workload %r" % wl)

    refusals = 0
    for d in ("nn", "nm"):
        dd = out["daemons"].setdefault(d, {})
        dd["system_gc"] = system_gc(run, d)
        dd["ledger"] = ledger_part(run, d)
        dd["histogram_end"] = histo_part(run, d)
        led = dd["ledger"]
        if led.get("status") == "measured":   # refusals = REFUSE lines + the H-B13 over-budget guard (refuses at once)
            refusals += (led.get("refuse_lines") or 0) + (led.get("guard_overbudget") or 0)
    sg = sum((out["daemons"][d]["system_gc"] or {}).get("collections", 0) for d in ("nn", "nm"))
    la = sum((out["daemons"][d]["ledger"].get("gc_assists") or 0) for d in ("nn", "nm")
             if out["daemons"][d]["ledger"].get("status") == "measured")
    out["refusals"] = refusals
    out["evicted_entries"] = out["daemons"]["nm"]["ledger"].get("evicted_entries", 0) or 0
    out["system_gc_collections"] = sg
    out["ledger_gc_assists"] = la
    out["system_gc_stw_ms"] = round(sum((out["daemons"][d]["system_gc"] or {}).get("stw_ms", 0) for d in ("nn", "nm")), 1)
    if out["config"] == "ON":
        for d in ("nn", "nm"):
            if out["daemons"][d]["ledger"].get("status") != "measured":
                out["invalid"].append("ON: no ledger output for %s" % d)
    if refusals and out["invalid"]:
        out["invalid_due_to_refusal"] = True
    out["valid"] = not out["invalid"]
    return out


def cmd_run(a):
    C.dump_json(run_metrics(a.run), a.out)


# ===================================================================== report
def mean_ci(xs):
    n = len(xs)
    if n == 0:
        return None
    m = statistics.mean(xs)
    if n == 1:
        return {"n": 1, "mean": m, "sd": None, "half": None, "lo": None, "hi": None, "mde": None}
    sd = statistics.stdev(xs)
    half = tq(T975, n - 1, 1.96) * sd / math.sqrt(n)
    mde = (tq(T975, n - 1, 1.96) + tq(T80, n - 1, 0.8416)) * sd / math.sqrt(n)
    return {"n": n, "mean": m, "sd": sd, "half": half, "lo": m - half, "hi": m + half, "mde": mde}


def is_diff_metric(k):
    return k.startswith("gc.")      # fractions: delta in absolute points (BASE may be 0)


def compare(rounds, metric, arm):
    """Per-round paired deltas of arm vs BASE (mean of B1, B2); arm 'AA' = B2 vs B1."""
    d = []
    for r, runs in sorted(rounds.items()):
        try:
            if arm == "AA":
                x, base = runs["B2"]["metrics"][metric], runs["B1"]["metrics"][metric]
            else:
                x = runs[arm]["metrics"][metric]
                base = (runs["B1"]["metrics"][metric] + runs["B2"]["metrics"][metric]) / 2.0
        except (KeyError, TypeError):
            continue
        if x is None or base is None:
            continue
        if is_diff_metric(metric):
            d.append(x - base)
        elif base:
            d.append(x / base - 1.0)
    s = mean_ci(d)
    if s:
        s = {k: r6(v) if isinstance(v, float) else v for k, v in s.items()}
        s["per_round"] = [r6(x) for x in d]
        s["unit"] = "absolute" if is_diff_metric(metric) else "ratio-1"
    return s


def load_metrics(paths):
    res = []
    for p in paths:
        if os.path.isdir(p):
            mp = os.path.join(p, "metrics.json")
            res.append(C.load_json(mp) if os.path.exists(mp) and not os.path.exists(os.path.join(p, "run.log"))
                       else run_metrics(p))
        else:
            res.append(C.load_json(p))
    return res


def build_report(ms_, include_smoke=False):
    cells = {}
    excluded = []
    for m in ms_:
        if m.get("smoke") and not include_smoke:
            excluded.append({"run": m["run"], "why": "smoke"})
            continue
        if m.get("arm") not in ARMS or m.get("wl") not in WORKLOADS or m.get("heap") not in HEAPS:
            excluded.append({"run": m.get("run"), "why": "unknown arm/workload/heap"})
            continue
        c = cells.setdefault((m["wl"], m["heap"]), {"runs": [], "rounds": {}})
        c["runs"].append(m)
    rep = {"thresholds": {"throughput_loss_max": THR_LOSS_MAX, "p99_increase_max": P99_MAX, "refusals": 0,
                          "ledger_system_gc_at_default_heap": 0, "ci_half_width_x10_rule": CI_HALF_MAX,
                          "note": "reported, not tuned (DESIGN 6); point estimate decides 'met', CI upper bound shown"},
           "cells": {}, "excluded": excluded, "extend": []}
    k7 = {"criterion": "default heap, every workload: throughput loss <= 5 %, p99 <= +10 %, 0 refusals, 0 ledger "
                       "System.gc()", "cells": {}}
    for (wl, heap), c in sorted(cells.items()):
        valid_by_round = {}
        invalid = []
        for m in c["runs"]:
            if m.get("valid"):
                valid_by_round.setdefault(m["round"], {})[m["arm"]] = m
            else:
                invalid.append({"run": m["run"], "arm": m["arm"], "round": m["round"], "invalid": m["invalid"],
                                "refusals": m.get("refusals")})
        complete = {r: v for r, v in valid_by_round.items() if all(a in v for a in ARMS)}
        metrics = sorted({k for v in complete.values() for a in ARMS for k in v[a]["metrics"]})
        cell = {"rounds_complete": sorted(complete), "n_rounds": len(complete), "invalid_runs": invalid,
                "incomplete_rounds": sorted(set(valid_by_round) - set(complete)), "metrics": {}}
        for k in metrics:
            row = {"base_mean": r6(statistics.mean([x for v in complete.values() for a in ("B1", "B2")
                                                     for x in [v[a]["metrics"].get(k)] if x is not None]) or 0)}
            for arm in ("OFF", "ON", "AA"):
                row[arm] = compare(complete, k, arm)
            aa = row["AA"]
            row["noise_floor"] = r6(max(abs(aa["lo"]), abs(aa["hi"]))) if aa and aa.get("lo") is not None else None
            for arm in ("OFF", "ON"):
                s = row[arm]
                if s and s.get("lo") is not None and row["noise_floor"] is not None:
                    s["resolved"] = (s["lo"] > 0 or s["hi"] < 0) and abs(s["mean"]) > row["noise_floor"]
            cell["metrics"][k] = row
        # thresholds on ON vs BASE
        thr = {}
        for k, row in cell["metrics"].items():
            s = row["ON"]
            if s is None:
                continue
            if k.startswith("thr."):
                thr[k] = {"loss": r6(-s["mean"]), "loss_ci_upper": r6(-s["lo"]) if s.get("lo") is not None else None,
                          "met": -s["mean"] <= THR_LOSS_MAX}
            elif k.startswith("lat.") and k.endswith("_p99_ms"):
                thr[k] = {"increase": r6(s["mean"]), "increase_ci_upper": r6(s["hi"]) if s.get("hi") is not None else None,
                          "met": s["mean"] <= P99_MAX}
        on_runs = [m for m in c["runs"] if m["arm"] == "ON"]
        cell["refusals_ON"] = sum(m.get("refusals") or 0 for m in on_runs)
        cell["evicted_entries_ON"] = sum(m.get("evicted_entries") or 0 for m in on_runs)
        cell["system_gc_ON"] = sum(m.get("system_gc_collections") or 0 for m in on_runs)
        cell["ledger_gc_assists_ON"] = sum(m.get("ledger_gc_assists") or 0 for m in on_runs)
        cell["system_gc_all_arms"] = {a: sum(m.get("system_gc_collections") or 0 for m in c["runs"] if m["arm"] == a)
                                      for a in ARMS}
        foot = [((m["daemons"].get(d) or {}).get("ledger") or {}).get("ledger_footprint_bytes_max")
                for m in on_runs for d in ("nn", "nm")]
        hist = [((m["daemons"].get(d) or {}).get("histogram_end") or {}).get("a18_bytes") for m in on_runs
                for d in ("nn", "nm")]
        cell["ledger_footprint_ON"] = {
            "csv_estimate_max_bytes": max([x for x in foot if isinstance(x, int)], default=None),
            "histogram_a18_bytes_max": max([x for x in hist if isinstance(x, int)], default=None)}
        cell["thresholds_ON"] = {
            "throughput": thr and {k: v for k, v in thr.items() if k.startswith("thr.")},
            "p99": {k: v for k, v in thr.items() if k.startswith("lat.")},
            "refusals_zero": cell["refusals_ON"] == 0,
            "ledger_system_gc_zero": cell["system_gc_ON"] == 0 and cell["ledger_gc_assists_ON"] == 0}
        allmet = (cell["n_rounds"] >= ROUNDS_MIN and bool(thr) and all(v["met"] for v in thr.values())
                  and cell["thresholds_ON"]["refusals_zero"] and cell["thresholds_ON"]["ledger_system_gc_zero"])
        cell["all_thresholds_met"] = allmet
        # x5 -> x10 rule on the throughput metrics (OFF, ON and A/A deltas)
        halves = {"%s:%s" % (k, arm): row[arm]["half"] for k, row in cell["metrics"].items() if k.startswith("thr.")
                  for arm in ("OFF", "ON", "AA") if row[arm] and row[arm].get("half") is not None}
        cell["ci_half_widths_throughput"] = {k: r6(v) for k, v in sorted(halves.items())}
        cell["extend_to_10"] = (ROUNDS_MIN <= cell["n_rounds"] < ROUNDS_MAX and
                                any(v > CI_HALF_MAX for v in halves.values()))
        if cell["extend_to_10"]:
            rep["extend"].append("%s:%s" % (wl, heap))
        rep["cells"]["%s:%s" % (wl, heap)] = cell
        hard_fail = not (cell["thresholds_ON"]["refusals_zero"] and cell["thresholds_ON"]["ledger_system_gc_zero"])
        if heap == "default":
            # False: a threshold failed (a refusal or a ledger System.gc() fails at any round count); None: fewer
            # than ROUNDS_MIN complete rounds (or no ON throughput delta) and no hard failure; True: all met
            k7["cells"][wl] = (False if hard_fail else allmet if (cell["n_rounds"] >= ROUNDS_MIN and thr) else None)
    vals = [k7["cells"].get(w, None) for w in WORKLOADS]
    k7["met"] = False if any(v is False for v in vals) else (None if any(v is None for v in vals) else True)
    rep["K7"] = k7
    return rep


def pctf(x, unit):
    if x is None:
        return "-"
    return ("%+.2f pp" % (x * 100)) if unit == "absolute" else ("%+.2f %%" % (x * 100))


def to_md(rep):
    L = ["# A18 Hadoop overhead report (overhead.py)", "",
         "Delta = mean over complete rounds of the per-round paired delta vs the round's BASE (mean of B1, B2); "
         "A/A = B2 vs B1. 95 % t CI. Noise floor = largest |A/A CI bound|. Detectable effect (MDE) = (t.975 + t.80) "
         "sd / sqrt(n). Thresholds are reported, not tuned (DESIGN 6).", ""]
    k7 = rep["K7"]
    L.append("**K7 (default heap):** %s %s" % ({True: "met", False: "not met", None: "not determined"}[k7["met"]],
                                                json.dumps(k7["cells"], sort_keys=True)))
    L.append("")
    if rep["extend"]:
        L.append("**x5 -> x10:** extend %s" % ", ".join(rep["extend"]))
        L.append("")
    for key, c in sorted(rep["cells"].items()):
        L.append("## %s (rounds complete: %d)" % (key, c["n_rounds"]))
        L.append("")
        L.append("| metric | BASE mean | OFF delta [95 % CI] | ON delta [95 % CI] | A/A [95 % CI] | noise floor | ON MDE |")
        L.append("|---|---|---|---|---|---|---|")
        for k, row in sorted(c["metrics"].items()):
            def f(s):
                if not s:
                    return "-"
                if s.get("lo") is None:
                    return "%s (n=1)" % pctf(s["mean"], s["unit"])
                return "%s [%s, %s]" % (pctf(s["mean"], s["unit"]), pctf(s["lo"], s["unit"]), pctf(s["hi"], s["unit"]))
            unit = (row["ON"] or row["AA"] or row["OFF"] or {}).get("unit", "ratio-1")
            L.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                k, row["base_mean"], f(row["OFF"]), f(row["ON"]), f(row["AA"]), pctf(row["noise_floor"], unit),
                pctf((row["ON"] or {}).get("mde"), unit)))
        L.append("")
        L.append("- refusals (ON): %d; ledger evictions (ON): %d; System.gc() collections (ON): %d; ledger GC assists "
                 "(ON): %d; System.gc() by arm: %s" % (c["refusals_ON"], c["evicted_entries_ON"], c["system_gc_ON"],
                                                       c["ledger_gc_assists_ON"], json.dumps(c["system_gc_all_arms"])))
        L.append("- ledger footprint (ON): %s" % json.dumps(c["ledger_footprint_ON"], sort_keys=True))
        L.append("- thresholds (ON): %s" % json.dumps(c["thresholds_ON"], sort_keys=True))
        L.append("- all thresholds met: %s; x10: %s; invalid runs: %d; incomplete rounds: %s"
                 % (c["all_thresholds_met"], c["extend_to_10"], len(c["invalid_runs"]), c["incomplete_rounds"]))
        L.append("")
    if rep["excluded"]:
        L.append("Excluded: %s" % ", ".join("%s (%s)" % (e["run"], e["why"]) for e in rep["excluded"]))
    return "\n".join(L) + "\n"


def cmd_report(a):
    rep = build_report(load_metrics(a.inputs), a.include_smoke)
    C.dump_json(rep, a.out_json)
    if a.out_md:
        with open(a.out_md, "w") as f:
            f.write(to_md(rep))
    if a.extend_list:
        with open(a.extend_list, "w") as f:
            f.write("".join(x + "\n" for x in rep["extend"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("budget")
    b.add_argument("runs", nargs="+")
    b.add_argument("--f2-budget")
    b.add_argument("--out")
    r = sp.add_parser("run")
    r.add_argument("run")
    r.add_argument("--out")
    p = sp.add_parser("report")
    p.add_argument("inputs", nargs="+")
    p.add_argument("--out-json")
    p.add_argument("--out-md")
    p.add_argument("--extend-list")
    p.add_argument("--include-smoke", action="store_true")
    a = ap.parse_args()
    {"budget": cmd_budget, "run": cmd_run, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
