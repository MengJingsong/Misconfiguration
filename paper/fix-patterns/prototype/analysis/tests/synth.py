"""Synthetic inputs for the analysis unit tests: run directories in the node layout (harness/lib.sh), a minimal HPROF
writer, and per-run result JSON for decide.py. Small, deterministic; nothing here reads the filed runs."""
import datetime, json, os, struct, sys

ANALYSIS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ANALYSIS not in sys.path:
    sys.path.insert(0, ANALYSIS)

T0 = 1797600000.0          # attack window start (epoch s)
T1 = T0 + 100.0            # window end (last "victim NM=" line)


def w(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def runlog(run, mode="D1", case="H-B8", extra=(), start="H-B8 fetch keys=100", end=True):
    """run.log in the harness format "ms HH:MM:SS text". extra: [(epoch_s, text)] inserted in time order."""
    rows = [(T0 - 10, "RUN=%s case=%s MODE=%s" % (os.path.basename(run), case, mode))]
    if start:
        rows.append((T0, start))
    rows += list(extra)
    if end:
        rows.append((T1, "victim NM=running"))
    rows.sort(key=lambda r: r[0])
    lines = []
    for t, text in rows:
        hms = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%H:%M:%S")
        lines.append("%d %s %s" % (int(round(t * 1000)), hms, text))
    w(os.path.join(run, "run.log"), "\n".join(lines) + "\n")


def log4j(t):
    """NM log4j time stamp (UTC) of epoch t."""
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]


def gc_stamp(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "+0000"


def full_gc(t, after_k, cause="Ergonomics", before_k=900000, cap_k=2000000):
    return ("%s: 12.345: [Full GC (%s) [PSYoungGen: 1K->0K(2K)] [ParOldGen: %dK->%dK(%dK)] 3K->2K(4K), "
            "[Metaspace: 1K->1K(2K)], 0.5000000 secs] [Times: user=1.00 sys=0.00, real=0.50 secs]"
            % (gc_stamp(t), cause, before_k, after_k, cap_k))


def nm_gc_log(run, lines, flags="-XX:+UseParallelGC"):
    w(os.path.join(run, "nm-gc.log"), "CommandLine flags: %s\n" % flags + "\n".join(lines) + "\n")


CSV_HEADER = ("epoch,mode,used,budget,external,phantom_bytes,site_held,family_held,top5_owners,refusals,gc_requests,"
              "gc_assists,assist_stw_ms,reaper_released_bytes,reaper_backlog,ledger_footprint_bytes,reclaims,"
              "reclaimed_bytes,victim_actions,owners,live_charges,phantom_refs,explicit_release_ignored,breaker_g1_runs")


def csv_row(t, site_held, family_held, mode="D1", used=0, budget=1000000):
    sh = ";".join("%s=%d" % kv for kv in sorted(site_held.items()))
    fh = ";".join("%s=%d" % kv for kv in sorted(family_held.items()))
    return "%.3f,%s,%d,%d,0,0,%s,%s,,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0" % (t, mode, used, budget, sh, fh)


def ledger_csv(run, rows):
    w(os.path.join(run, "ledger", "ledger.csv"), CSV_HEADER + "\n" + "\n".join(rows) + "\n")


def ledger_log(run, lines):
    w(os.path.join(run, "ledger", "ledger.log"), "\n".join(lines) + "\n")


def recount_log(run, lines):
    w(os.path.join(run, "ledger", "ledger-recount.log"), "\n".join(lines) + "\n")


def probe_log(run, name, entries):
    """entries: [(epoch_s, "OK"|"ERR", ms)]"""
    w(os.path.join(run, name), "\n".join("%.3f %d %s %d" % (t, i, s, ms) for i, (t, s, ms) in enumerate(entries)) + "\n")


def budget(B=1000000, **over):
    b = {"B": B, "H": 2 * B, "held_check": {"H-B8": 1024000}, "cases": {"H-B8": {"delta": 0}, "H-B13": {"delta": 0}},
         "delta_combined_h8_c1": 0}
    b.update(over)
    return b


# ------------------------------------------------------------------ HPROF writer (JAVA PROFILE 1.0.2, 4-byte ids)
class HprofWriter:
    """Writes STRING, LOAD CLASS and one HEAP DUMP SEGMENT with CLASS DUMP, INSTANCE DUMP and array records."""
    TYPES = {"ref": 2, "boolean": 4, "char": 5, "byte": 8, "short": 9, "int": 10, "long": 11}

    def __init__(self):
        self.recs, self.heap = [], []
        self.sid = 1
        self.cls = {}            # name -> (cid, [(fname, type)], super cid)
        self.next_id = 0x1000

    def _id(self):
        self.next_id += 0x10
        return self.next_id

    def _string(self, s):
        sid = self.sid
        self.sid += 1
        self.recs.append((0x01, struct.pack(">I", sid) + s.encode()))
        return sid

    def cls_(self, name, fields, sup=None):
        """fields: [(name, 'ref'|'int'|...)]; name with '.' (written with '/')."""
        cid = self._id()
        nsid = self._string(name.replace(".", "/"))
        self.recs.append((0x02, struct.pack(">IIII", len(self.cls) + 1, cid, 0, nsid)))
        fl = [(self._string(fn), self.TYPES[t]) for fn, t in fields]
        sup_cid = self.cls[sup][0] if sup else 0
        # id cid, u4 stack, id super, id loader, id signers, id pd, id res1, id res2, u4 inst size, u2 cp, u2 st, u2 nf
        body = struct.pack(">II", cid, 0) + struct.pack(">IIIIII", sup_cid, 0, 0, 0, 0, 0) + struct.pack(">I", 0)
        body += struct.pack(">HH", 0, 0) + struct.pack(">H", len(fl))
        for fsid, t in fl:
            body += struct.pack(">IB", fsid, t)
        self.heap.append(b"\x20" + body)
        self.cls[name] = (cid, fields, sup)
        return cid

    def layout(self, name):
        out, c = [], name
        while c:
            cid, fields, sup = self.cls[c]
            out.extend(fields)
            c = sup
        return out

    def inst(self, name, values):
        """values: {field: int}; refs are object ids (0 = null). Returns the object id."""
        oid = self._id()
        fmt = {"ref": ">I", "boolean": ">B", "char": ">H", "byte": ">b", "short": ">h", "int": ">i", "long": ">q"}
        data = b"".join(struct.pack(fmt[t], values.get(fn, 0)) for fn, t in self.layout(name))
        self.heap.append(b"\x21" + struct.pack(">IIII", oid, 0, self.cls[name][0], len(data)) + data)
        return oid

    def prim_array(self, typ, n):
        oid = self._id()
        t = self.TYPES[typ]
        size = {2: 4, 4: 1, 5: 2, 8: 1, 9: 2, 10: 4, 11: 8}[t]
        self.heap.append(b"\x23" + struct.pack(">IIIB", oid, 0, n, t) + b"\0" * (n * size))
        return oid

    def obj_array(self, elem_cls_name, refs):
        oid = self._id()
        self.heap.append(b"\x22" + struct.pack(">IIII", oid, 0, len(refs), self.cls[elem_cls_name][0])
                         + b"".join(struct.pack(">I", r) for r in refs))
        return oid

    def write(self, path):
        out = b"JAVA PROFILE 1.0.2\0" + struct.pack(">IQ", 4, 0)
        for tag, body in self.recs:
            out += struct.pack(">BII", tag, 0, len(body)) + body
        seg = b"".join(self.heap)
        out += struct.pack(">BII", 0x1C, 0, len(seg)) + seg
        out += struct.pack(">BII", 0x2C, 0, 0)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(out)


# ------------------------------------------------------------------ per-run result JSON for decide.py
def result(rd, name, E, fully=True, P=None, counts="same", made_absent=False, mode="D1", ref_own=0, ref_att_own=0, ref_total=None, ev_att=0, ev_coll=0,
           held="pass", drift=True, h13=None, endpoint_status="measured", refusals_status="measured", fingerprint=None):
    """Write RESULTS/<name>/*.json in the shape pipeline.py writes. P: {probe: value or None}."""
    d = os.path.join(rd, name)
    os.makedirs(d, exist_ok=True)

    def dj(n, o):
        with open(os.path.join(d, n + ".json"), "w") as f:
            json.dump(o, f, sort_keys=True)

    dj("run", {"run": name})
    dj("endpoint", {"status": endpoint_status, "E": E if endpoint_status == "measured" else None,
                    "t_endpoint": T0 + 50 if E else None, "reason": "synthetic"})
    counts = fully if counts == "same" else counts
    comps = [{"component": "H-B13 container", "fully_issued": None, "made_line_absent": True}] if made_absent else []
    dj("load", {"status": "measured" if fully is not None else "not measured", "fully_issued": fully,
                "counts": counts, "counts_why": "synthetic", "made_line_absent": made_absent, "components": comps,
                "load_parameters": {"h13_entries_at_oom": h13}, "reason": "synthetic"})
    P = P if P is not None else {"probe-nm.log": 1.0, "probe-victim.log": 1.0}
    dj("probe", {"status": "measured", "post_endpoint_rule": "applied (synthetic)" if E else "n/a (E false)",
                 "probes": {p: ({"status": "measured", "P": v} if v is not None else {"status": "not measured"})
                            for p, v in P.items()}})
    if refusals_status == "measured":
        rt = ref_own if ref_total is None else ref_total
        dj("refusals", {"status": "measured", "mode": mode,
                        "refusals": {"attacker_own_sites": {"count": ref_att_own},
                                     "other_own_sites": {"count": ref_own - ref_att_own}},
                        "refusals_total": rt, "evictions": {"attacker": {"count": ev_att}, "collateral": {"count": ev_coll}},
                        "R_attacker": {"gt0": (ref_att_own + ev_att) > 0}})
    elif refusals_status == "n/a":
        dj("refusals", {"status": "n/a", "mode": mode})
    else:
        dj("refusals", {"status": "not measured", "mode": mode})
    if held == "missing":
        dj("held", {"status": "not measured", "reason": "missing input: nm-gc.log"})
    else:
        dj("held", {"status": "measured", "result": held})
    if drift == "n/a":
        dj("drift", {"status": "n/a", "drift_pass": "n/a", "mode": mode})
    else:
        dj("drift", {"status": "measured", "drift_pass": drift, "mode": mode})
    if fingerprint is not None:
        dj("fingerprint", fingerprint)
