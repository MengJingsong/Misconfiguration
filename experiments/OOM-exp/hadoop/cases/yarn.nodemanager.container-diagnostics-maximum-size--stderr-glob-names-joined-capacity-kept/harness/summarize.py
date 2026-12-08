#!/usr/bin/env python3
# B13: one JSON line per run folder (runs/<run>): arm, heap, files made, failure timeline from the NM log (launch-failed
# WARN -> RUNNING->RELAUNCHING/EXITED_WITH_FAILURE), handling times, first OOM (thread, type, top frames), NM exit, victim
# check, jstat peak OU and full GCs, dump readings (ContainerImpl count/capacity, FileStatus objects), files per dir.
import json, os, re, sys, datetime
def ts(line):
    m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d),(\d{3})", line)
    if not m: return None
    t = datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    return t.timestamp() + int(m.group(2)) / 1000
def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""
for R in sys.argv[1:]:
    o = {"run": os.path.basename(R)}
    rl = rd(f"{R}/run.log")
    m = re.search(r"ARM=(\S+) HEAP=(\S+) K=(\d+) N=(\d+) DS=(\d+) R=(\d+)", rl)
    if m: o.update(arm=m[1], heap=m[2], k=int(m[3]), N=int(m[4]), DS=int(m[5]), R=int(m[6]))
    o["hdir"] = (re.search(r" HD=(\S+)", rl) or [None, None])[1]
    o["nmextra"] = "pattern=stderr" if "stderr.pattern" in rl else ""
    o["made"] = re.findall(r"B13 MADE (\d+) ([\d.]+)", rl)
    o["maxheap"] = (re.search(r"MaxHeapSize=(\d+)", rl) or [None, None])[1]
    nm = rd(f"{R}/logs/nm.log").splitlines()
    fails, hand, first_oom = [], [], None
    for i, l in enumerate(nm):
        if "Container launch failed" in l: fails.append(ts(l))
        mm = re.search(r"Container (container_\S+) transitioned from RUNNING to (RELAUNCHING|EXITED_WITH_FAILURE)", l)
        if mm and not mm[1].endswith("_000001"): hand.append((ts(l), mm[1][-6:], mm[2]))
        if first_oom is None and "OutOfMemoryError" in l:
            prev = nm[i - 1] if i else ""
            frames = [x.strip() for x in nm[i + 1:i + 40] if x.strip().startswith("at org.apache")][:4]
            first_oom = {"line": l.strip()[:120], "context": prev[24:220], "t": ts(prev) or ts(l), "frames": frames}
    o["failures"] = len(fails); o["handled"] = len(hand)
    o["handled_by_container"] = {}
    for _, c, s in hand: o["handled_by_container"][c] = o["handled_by_container"].get(c, 0) + 1
    fq = sorted(f for f in fails if f)
    # handling time h: launch-failed WARN -> transition, paired in order (exact for k = 1; for k = 7 the stagger keeps
    # one failure in flight at a time unless windows overlap, so the pairing is approximate there)
    o["h_s"] = [round(b[0] - a, 1) for a, b in zip(fq, sorted(hand))]
    if first_oom:
        o["oom"] = first_oom
        if fq: o["oom_after_first_fail_s"] = round(first_oom["t"] - fq[0], 1) if first_oom["t"] else None
        o["oom_after_last_fail_s"] = round(first_oom["t"] - max(f for f in fq if f <= first_oom["t"]), 1) if fq and first_oom["t"] and any(f <= first_oom["t"] for f in fq) else None
        o["handled_before_oom"] = sum(1 for t, _, _ in hand if t < first_oom["t"])
    o["oom_lines"] = sum(1 for l in nm if "OutOfMemoryError" in l)
    o["oom_threads"] = sorted(set(re.findall(r"(?:thread |Thread\[)([^,\]]+?)(?:  \+|,)", "\n".join(l for l in nm if "Caught exception in thread" in l or "threw an Error" in l))))
    o["nm_exit"] = rd(f"{R}/nm.exit").strip()
    o["victim"] = (re.search(r"victim check rc=(\d+) in (\d+) ms: (.*)", rl) or [None])[0]
    o["victim_nm"] = (re.search(r"victim NM=(\S+)", rl) or [None, None])[1]
    o["stop"] = re.findall(r"stop: [^\n]*", rl)
    # jstat: peak OU (KB) and FGC
    ou, fgc = 0, 0
    for l in rd(f"{R}/jstat.log").splitlines():
        p = l.split()
        if len(p) >= 18 and p[0].replace(".", "").isdigit():  # Timestamp S0C S1C S0U S1U EC EU OC OU ... YGC YGCT FGC FGCT GCT
            ou = max(ou, float(p[8])); fgc = max(fgc, int(p[15]))
    o["peak_OU_MB"] = round(ou / 1024, 1); o["FGC"] = fgc
    da = rd(f"{R}/dump-analysis.txt")
    o["dump"] = {"ContainerImpl": re.findall(r"\[ (\d+), (\d+), (-?\d+) \]", da),
                 "FileStatus_objs": re.findall(r"DeprecatedRawLocalFileStatus', false\)\) ([\d.]+)", da),
                 "bigchar": (re.search(r"it.length >= 1000000'\), function.*?\) \[(.*?)\](?:\s|$)", da) or [None, None])[1],
                 "histo_top": re.findall(r"^  (\S+)\s+(\d+)\s+(\d+)$", da, re.M)[:5],
                 "dumps": rd(f"{R}/deleted-dumps.txt").strip()}
    for tag in ("base", "end", "after-victim"):
        mm = re.search(r"histo %s: \[C=(\d+) (\d+) Total=(\d+) (\d+)" % tag, rl)
        if mm: o["histo_" + tag + "_MB"] = round(int(mm[4]) / 1e6, 1)
    o["files"] = rd(f"{R}/files-count.txt").split()
    o["delete"] = (re.search(r"deleted the made files in (\d+) ms", rl) or [None, None])[1]
    print(json.dumps(o))
