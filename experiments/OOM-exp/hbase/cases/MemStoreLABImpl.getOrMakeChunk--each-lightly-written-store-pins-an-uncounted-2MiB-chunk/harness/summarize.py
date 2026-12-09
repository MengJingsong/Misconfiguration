#!/usr/bin/env python3
"""Summarize one hbase:S8 run folder: write ACKs, sampler peaks (RSS, JMX K), victim service by phase, GC log
(full GCs, last pre-full-GC class histogram: OnheapChunk count, [B bytes, total), readings lines.
Usage: summarize.py <run folder>"""
import glob, json, os, re, sys

R = sys.argv[1]
runlog = open(os.path.join(R, "run.log")).read() if os.path.exists(os.path.join(R, "run.log")) else ""


def tval(key):
    m = re.search(key + r" t=(\d+)", runlog)
    return int(m.group(1)) if m else None


wstart, gone = tval("WRITE_START"), tval("RS_GONE")
opened = tval("REGIONS_OPEN")
print(f"run={os.path.basename(R)} regionsOpen={opened} writeStart={wstart} rsGone={gone}"
      + (f" goneAfterWriteStartS={(gone - wstart) / 1000:.1f}" if gone and wstart else ""))

# write log
acks = [l for l in open(os.path.join(R, "write.log")).read().splitlines()] if os.path.exists(
    os.path.join(R, "write.log")) else []
last_ack = [l for l in acks if " ACK " in l]
errs = [l for l in acks if " ERR " in l]
cell = [l for l in acks if "CELL" in l]
print("writer:", (cell[0].split(" ", 1)[1] if cell else "-"), "|", f"ACK lines={len(last_ack)}",
      "| last:", (last_ack[-1].split(" ", 1)[1] if last_ack else "-"), "|", "done" if any("WRITE_DONE" in l for l in acks)
      else "not done", "|", (errs[0][:200] if errs else ""))
if last_ack and wstart:
    t_first = int(last_ack[0].split()[0]); t_last = int(last_ack[-1].split()[0])
    print(f"writer: first ACK {(t_first - wstart) / 1000:.1f} s after start, last ACK {(t_last - wstart) / 1000:.1f} s")

# sampler
peak_rss, kmax, last_srv, alive_last = 0, {}, None, None
first_dead = None
for line in open(os.path.join(R, "sampler.jsonl")):
    try:
        r = json.loads(line)
    except Exception:  # noqa: BLE001
        continue
    if r.get("alive"):
        alive_last = r["t"]
        peak_rss = max(peak_rss, r.get("rssKB", 0))
    elif first_dead is None:
        first_dead = r["t"]
    s = r.get("srv")
    if s and "err" not in s:
        last_srv = s
        for k in ("memStoreHeapSize", "memStoreSize", "memStoreOffHeapSize", "flushQueueLength", "regionCount",
                  "storeCount", "storeFileCount", "blockCacheSize"):
            if s.get(k) is not None:
                kmax[k] = max(kmax.get(k, 0), s[k])
print(f"sampler: peakRSS={peak_rss / 1048576:.2f} GiB lastAlive={alive_last} firstDead={first_dead}")
print("sampler: max JMX", json.dumps(kmax))
print("sampler: last JMX", json.dumps(last_srv))

# victim
vf = os.path.join(R, "victim.log")
if os.path.exists(vf):
    ph = {"pre": [0, 0, []], "write": [0, 0, []], "after": [0, 0, []]}
    for l in open(vf):
        p = l.split()
        if len(p) < 3:
            continue
        t, lat = int(p[1]), int(p[2])
        k = "pre" if wstart and t < wstart else ("write" if not gone or t < gone else "after")
        ph[k][0 if p[0] == "OK" else 1] += 1
        if p[0] == "OK":
            ph[k][2].append(lat)
    for k, (ok, fail, lats) in ph.items():
        lats.sort()
        med = lats[len(lats) // 2] if lats else "-"
        mx = lats[-1] if lats else "-"
        print(f"victim {k}: ok={ok} fail={fail} medianMs={med} maxMs={mx}")

# GC log
for g in sorted(glob.glob(os.path.join(R, "logs", "gc-rs-*.log*"))):
    txt = open(g, errors="replace").read()
    if "UseConcMarkSweepGC" not in txt[:3000] and "CMS" not in txt:
        continue
    fulls = re.findall(r"\[Full GC \(([^)]*)\)", txt)
    cms = re.findall(r"\[CMS: (\d+)K->(\d+)K\((\d+)K\)", txt)
    print(f"gc {os.path.basename(g)}: size={len(txt)} fullGCs={len(fulls)} causes={sorted(set(fulls))} "
          f"concurrentModeFailures={txt.count('concurrent mode failure')}")
    if cms:
        print("gc: last CMS old-gen (before->after(cap) KiB):", cms[-3:])
    hs = txt.split(" num     #instances         #bytes  class name")
    print(f"gc: pre-full-GC histograms={len(hs) - 1}")
    if len(hs) > 1:
        def parse(h):
            chunk = byte = tot = None
            for l in h.splitlines():
                p = l.split()
                if len(p) >= 4 and p[-1] == "org.apache.hadoop.hbase.regionserver.OnheapChunk":
                    chunk = int(p[1])
                elif len(p) >= 4 and p[-1] == "[B":
                    byte = (int(p[1]), int(p[2]))
                elif p[:1] == ["Total"]:
                    tot = (int(p[1]), int(p[2])); break
            return chunk, byte, tot
        for idx in (1, len(hs) - 1):
            c, b, t = parse(hs[idx])
            share = f"{b[1] / t[1]:.1%}" if b and t else "-"
            print(f"gc: histogram #{idx}: OnheapChunk={c} [B={b} Total={t} [B share={share}")
    st = re.findall(r"Total time for which application threads were stopped: ([\d.]+) seconds", txt)
    print(f"gc: STW total={sum(map(float, st)):.1f} s over {len(st)} pauses")

for l in runlog.splitlines():
    if l.startswith(("BASE ", "STEP ", "POSTWRITE ", "FINAL ")):
        print(l[:400])
