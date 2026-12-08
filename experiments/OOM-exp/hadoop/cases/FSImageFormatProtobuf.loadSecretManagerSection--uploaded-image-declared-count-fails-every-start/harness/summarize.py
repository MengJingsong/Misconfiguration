"""U34 summary of every start (design §2.7-§2.8): reads runs/<run>/s*/ and runs/<run>/{run.log,atk/} on pc85 and prints one
TSV row per start: run, start, outcome, exit status, ms to exit/ready, MaxHeapSize, nofile, images planned, 'Failed to load
image' lines, fallback to G, first exception line, top frame in Hadoop code, 'Exiting with status', SHUTDOWN_MSG, GC events
before the end, Full GC count, dump size. Then per-run P3 status. Usage: summarize.py <runs dir>"""
import os, re, sys, glob
D = sys.argv[1]
def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""
print("\t".join("run start outcome exit ms heap nofile planned failedload fallbackG first_exception site exiting shutdown gc fullgc allocfail heapMB_at_exit dump".split()))
for r in sorted(os.listdir(D)):
    R = os.path.join(D, r)
    if not os.path.isdir(R) or r == "golden-check": continue
    for s in sorted(glob.glob(R + "/s*"), key=lambda x: (x.endswith("s-rec"), x)):
        if not os.path.isdir(s): continue
        out = rd(s + "/nn.out"); ex = rd(s + "/exit").split(); st = rd(s + "/start").strip()
        ready = rd(s + "/ready").split()
        outcome = "ready" if ready else ("exit" if ex else "?")
        t_end = int(ready[1]) if ready else (int(ex[1]) if len(ex) > 1 else 0)
        ms = t_end - int(st) if st and t_end else ""
        heap = (re.findall(r"MaxHeapSize=(\d+)", out) or [""])[0]
        lim = re.search(r"Max open files\s+(\d+)\s+(\d+)", rd(s + "/limits.txt"))
        planned = [m.split("/")[-1] for m in re.findall(r"Planning to load image: FSImageFile\(file=([^,]*)", out)]
        failed = len(re.findall(r"Failed to load image from", out))
        fbG = any(not p.startswith("fsimage_00000000000010") for p in planned[1:])
        m = re.search(r"^((?:java|org)\.[\w.$]*(?:Error|Exception)[^\n]*)", out, re.M)
        first = m.group(1)[:110] if m else ""
        site = ""
        if m:
            for fr in re.findall(r"^\s+at (org\.apache\.hadoop\.[^\n]*)", out[m.start():], re.M):
                if "Lists.newArrayList" in fr or "util.ExitUtil" in fr: continue
                site = fr.replace("org.apache.hadoop.hdfs.server.namenode.", "")[:90]; break
        exiting = (re.findall(r"Exiting with status (\d+)", out) or [""])[0]
        shut = "y" if "SHUTDOWN_MSG" in out else "n"
        gc = rd(s + "/gc.log")
        ngc = len(re.findall(r"\[(?:Full )?GC \(", gc)); nfull = len(re.findall(r"\[Full GC \(", gc)); nalloc = len(re.findall(r"Allocation Failure", gc))
        dd = re.search(r"size (\d+)", rd(s + "/dump-deleted.txt"))
        hu = re.findall(r"(?:PSYoungGen|ParOldGen)\s+total \d+K, used (\d+)K", gc)
        hmb = "%.0f" % (sum(map(int, hu[-2:])) / 1024) if len(hu) >= 2 else ""
        print("\t".join(map(str, [r, os.path.basename(s), outcome, ex[0].replace("exit=", "") if ex else "", ms, heap,
              lim.group(1) if lim else "", ",".join(p.replace("fsimage_", "") for p in planned), failed, "Y" if fbG else "n",
              first, site, exiting, shut, ngc, nfull, nalloc, hmb, dd.group(1) if dd else ""])))
print()
for r in sorted(os.listdir(D)):
    A = os.path.join(D, r, "atk", "attack.log")
    if os.path.exists(A):
        p3 = re.findall(r"P3 status: ([^;\n]*)", rd(A))
        print("%s\tP3\t%s" % (r, (p3[0] if p3 else "-")[:200]))
