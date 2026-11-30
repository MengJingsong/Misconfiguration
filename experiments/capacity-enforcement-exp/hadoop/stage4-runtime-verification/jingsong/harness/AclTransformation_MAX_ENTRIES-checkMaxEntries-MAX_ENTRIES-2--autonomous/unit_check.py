# Check every U1 reading against the frozen rule (B2f + amendment) and summarize U2/U2b/U3.
# Usage: unit_check.py <readings.txt>
import sys, re
bad, n = [], 0
summ = {}
for line in open(sys.argv[1]):
    m = re.match(r"READING U1 max=(\d+) scope=(\w+) op=(\w+) k=(\d+) spec=\d+ outcome=(\w+)(.*)", line)
    if not m: continue
    mx, sc, op, k, out, rest = int(m[1]), m[2], m[3], int(m[4]), m[5], m[6]
    n += 1
    size = k + 4
    key = (mx, sc, op); s = summ.setdefault(key, {"acc": [], "post": [], "pre": []})
    if size <= mx:
        exp = "accepted"
        ok = out == "accepted" and (" defaultSize=%d " % size if sc == "DEFAULT" else " accessSize=%d" % size) in rest + " "
        if out == "accepted": s["acc"].append(k)
    else:
        line_no = 328 if sc == "DEFAULT" else 324
        word = "default" if sc == "DEFAULT" else "access"
        if k <= mx:
            site, cnt = "from=AclTransformation.buildAndValidateAcl:292", size
        else:
            site, cnt = "AclTransformation$ValidatedAclSpec.<init>:464", k
        msg = "has %d %s entries, which exceeds maximum of %d." % (cnt, word, mx)
        # The throw statement spans lines 328-329 (324-325 for access); accept the javac line-table
        # entry of either line or the if (327/323) and report which one appeared (2026-11-25 rerun).
        lm = re.search(r"check=checkMaxEntries:(\d+)", rest)
        okline = lm is not None and int(lm.group(1)) in (range(327, 330) if sc == "DEFAULT" else range(323, 326))
        if lm: s.setdefault("lines", set()).add(int(lm.group(1)))
        ok = out == "rejected" and okline and site in rest and msg in rest
        if out == "rejected":
            (s["post"] if "buildAndValidateAcl" in rest else s["pre"]).append(k)
    if not ok: bad.append(line.strip())
print("U1 readings checked: %d, mismatches: %d" % (n, len(bad)))
for b in bad: print("MISMATCH", b)
for key in sorted(summ):
    s = summ[key]
    rng = lambda l: "%d-%d" % (min(l), max(l)) if l else "none"
    print("U1 MAX=%d scope=%s op=%s accepted k=%s; rejected post-check (buildAndValidateAcl:292) k=%s; rejected pre-check (ValidatedAclSpec.<init>:464) k=%s"
          % (key + (rng(s["acc"]), rng(s["post"]), rng(s["pre"]))) + " throwLines=%s" % sorted(s.get("lines", [])))
