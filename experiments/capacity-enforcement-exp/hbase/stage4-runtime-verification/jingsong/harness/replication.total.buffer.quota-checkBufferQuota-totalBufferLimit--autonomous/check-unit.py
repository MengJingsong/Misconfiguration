#!/usr/bin/env python3
"""Unit-tier band check (B2f/B2g as amended A2, order 103).
Usage: check-unit.py result-lines.txt warn-lines.txt [run|instcheck]
Reads the RESULT lines of TestTotalBufferQuotaCap and the WARN lines
"peer=<label>-p<k>, can't read more edits from WAL as buffer usage XB exceeds limit LB".
Prints one line per band (PASS/FAIL), then the matched B2g row:
  ROW confirmed | ROW refuted-quota | ROW refuted-overshoot | ROW not-reached | ROW control-failed
  | ROW accounting | ROW incomplete
"""
import re
import sys

R = 3
res_f, warn_f = sys.argv[1], sys.argv[2]
mode = sys.argv[3] if len(sys.argv) > 3 else "run"
expected = ["ICQ", "ICC"] if mode == "instcheck" else ["L1M", "L4M", "L16M", "CTRL", "BIG"]
quota_labels = {"L1M", "L4M", "L16M", "ICQ"}
ctrl_labels = {"CTRL", "ICC"}

cases = {}
for line in open(res_f):
    line = line.strip()
    if not line.startswith("RESULT "):
        continue
    kv = dict(re.findall(r"(\w+)=(\S+)", line))
    try:
        rec = {k: (v if k == "case" else int(v)) for k, v in kv.items()}
    except ValueError:
        print("MALFORMED", line)
        continue
    if "case" not in rec or "plateau" not in rec:
        print("MALFORMED", line)
        continue
    cases[rec["case"]] = rec

warn = {}
warn_re = re.compile(r"^peer=([A-Za-z0-9]+)-p(\d), can't read more edits from WAL as buffer usage (\d+)B exceeds limit (\d+)B$")
for line in open(warn_f):
    m = warn_re.match(line.strip())
    if not m:
        continue
    lab, used, lim = m.group(1), int(m.group(3)), int(m.group(4))
    w = warn.setdefault(lab, {"n": 0, "min_used": None, "max_used": 0, "limits": set()})
    w["n"] += 1
    w["min_used"] = used if w["min_used"] is None else min(w["min_used"], used)
    w["max_used"] = max(w["max_used"], used)
    w["limits"].add(lim)

fails = []      # (label, band)
rows = set()


def band(label, name, ok, detail):
    print("%s %s %s: %s" % ("PASS" if ok else "FAIL", label, name, detail))
    if not ok:
        fails.append((label, name))
    return ok


missing = [l for l in expected if l not in cases]
for l in missing:
    band(l, "present", False, "no RESULT line")

for label in expected:
    c = cases.get(label)
    if c is None:
        continue
    L, s, cap = c["L"], c["sMax"], c["cap"]
    w = warn.get(label, {"n": 0, "min_used": None, "max_used": 0, "limits": set()})
    print("INFO %s L=%d cap=%d sMin=%d sMax=%d plateau=%d max=%d released=%d afterRelease=%d plateau2=%d "
          "max2=%d drained=%d entries=%d batches=%d maxEntriesPerBatch=%d usedBeforeRelease=%d finalUsed=%d "
          "alive=%d warn=%d warnUsed=[%s,%s] warnLimits=%s" % (
              label, L, cap, c["sMin"], s, c["plateau"], c["max"], c["released"], c["afterRelease"],
              c["plateau2"], c["max2"], c["drainedBytes"], c["drainedEntries"], c["batches"],
              c["maxEntriesPerBatch"], c["usedBeforeRelease"], c["finalUsed"], c["aliveReaders"], w["n"],
              w["min_used"], w["max_used"], sorted(w["limits"])))
    acc_ok = band(label, "drainedBytes==plateau2", c["drainedBytes"] == c["plateau2"],
                  "%d vs %d" % (c["drainedBytes"], c["plateau2"]))
    acc_ok &= band(label, "finalUsed==0", c["finalUsed"] == 0, str(c["finalUsed"]))
    if not acc_ok:
        rows.add("accounting")
    if label in quota_labels:
        lo, hi = L, L + R * s
        for k in ("plateau", "plateau2", "max", "max2"):
            ok = band(label, "%s in [L, L+3s]" % k, lo <= c[k] <= hi, "%d in [%d, %d]" % (c[k], lo, hi))
            if not ok:
                if c[k] > hi:
                    rows.add("refuted-quota")
                elif k in ("plateau", "plateau2"):
                    rows.add("not-reached")
        band(label, "released>0", c["released"] > 0, str(c["released"]))
        band(label, "WARN lines > 0", w["n"] > 0, str(w["n"]))
        if w["n"] == 0:
            rows.add("not-reached")
    elif label in ctrl_labels:
        lo, hi = 6 * cap, 6 * cap + 6 * s
        for k in ("plateau", "plateau2", "max", "max2"):
            ok = band(label, "%s in [6cap, 6cap+6s]" % k, lo <= c[k] <= hi, "%d in [%d, %d]" % (c[k], lo, hi))
            if not ok:
                rows.add("control-failed")
        band(label, "batches==6", c["batches"] == 6, str(c["batches"])) or rows.add("control-failed")
        band(label, "WARN lines == 0", w["n"] == 0, str(w["n"])) or rows.add("control-failed")
    elif label == "BIG":
        for k in ("plateau", "plateau2", "max", "max2"):
            kk = c[k] / float(s) if s else -1
            ok = band(label, "%s = k*s, k in {1,2,3}" % k,
                      c["sMin"] == s and c[k] % s == 0 and 1 <= c[k] // s <= 3 and c[k] >= L,
                      "%d = %.3f s (s=%d)" % (c[k], kk, s))
            if not ok:
                rows.add("refuted-overshoot" if c[k] > 3 * s else "not-reached")
        band(label, "1 entry per drained batch", c["maxEntriesPerBatch"] == 1,
             str(c["maxEntriesPerBatch"])) or rows.add("refuted-overshoot")

if mode != "instcheck" and all(l in cases for l in ("L1M", "L4M", "L16M", "CTRL")):
    p = [cases[l]["plateau"] for l in ("L1M", "L4M", "L16M", "CTRL")]
    band("ALL", "plateau L1M<L4M<L16M<CTRL", p[0] < p[1] < p[2] < p[3], str(p))
elif mode == "instcheck" and all(l in cases for l in ("ICQ", "ICC")):
    band("ALL", "plateau ICQ<ICC", cases["ICQ"]["plateau"] < cases["ICC"]["plateau"],
         "%d < %d" % (cases["ICQ"]["plateau"], cases["ICC"]["plateau"]))

if "refuted-quota" in rows:
    row = "refuted-quota"
elif "refuted-overshoot" in rows:
    row = "refuted-overshoot"
elif missing:
    row = "incomplete"
elif "control-failed" in rows:
    row = "control-failed"
elif "accounting" in rows:
    row = "accounting"
elif "not-reached" in rows:
    row = "not-reached"
elif fails:
    row = "incomplete"
else:
    row = "confirmed"
print("BANDS failed=%d" % len(fails))
print("ROW %s" % row)
