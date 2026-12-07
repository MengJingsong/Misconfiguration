# B10 per-run summary (one block per run). Usage: python3 -I summarize.py <runs dir> [run ...]
import os, re, sys, glob
base = sys.argv[1]
runs = sys.argv[2:] or sorted(os.listdir(base), key=lambda r: os.path.getmtime(os.path.join(base, r)))

def rd(p):
    try: return open(p, errors="replace").read()
    except OSError: return ""

for run in runs:
    R = os.path.join(base, run)
    rl = rd(R + "/run.log"); fl = rd(R + "/fetch.log"); ep = rd(R + "/endpoint.txt")
    m = re.search(r"ARM=(\S+) HEAP=(\S+) MODE=(\S+)", rl)
    arm, heap, mode = m.groups() if m else ("?", "?", "?")
    mh = re.search(r"MaxHeapSize=(\d+)", rl)
    F = [l.split(" | ", 1) for l in fl.splitlines() if l.startswith("F ")]
    st = {}
    oom = cks = big = 0; lat = []
    for head, *body in F:
        f = head.split(); b = body[0] if body else ""
        st[f[4]] = st.get(f[4], 0) + 1
        if "Java heap space" in b or "GC overhead" in b: oom += 1
        if "Checksum" in b: cks += 1
        if "larger than the cache" in b or "in flight exceed" in b: big += 1
        if f[5] != "0": lat.append(int(f[7]) - int(f[5]))
    print(f"== {run}  arm={arm} heap={heap} (MaxHeapSize={mh.group(1) if mh else '?'}) mode={mode}")
    print(f"   fetches={len(F)} status={st} heapOOM-500={oom} checksum-500={cks} I1-refused={big} latency_ms max={max(lat) if lat else '-'}")
    for k in ("BURST RESULT", "REPLAY RESULT", "WPHASE E done", "WPHASE eviction", "WPHASE fill done"):
        for l in fl.splitlines():
            if k in l: print("   " + l.split(" ", 1)[1][:220])
    ends = [l for l in fl.splitlines() if " END K=" in l]
    if ends: print("   model at end: " + ends[-1].split(" ", 1)[1])
    for l in rl.splitlines():
        if re.search(r"histo |victim job|NM alive|victim NM=|kill step|submit rc|planted:", l): print("   " + l.split(" ", 2)[2][:230])
    ne = rd(R + "/nm.exit").strip()
    print(f"   nm.exit: {ne or '(none: NM did not exit by itself)'}")
    for l in ep.splitlines():
        if re.search(r"FATAL|Halting|Error in dispatcher|Exiting|threw an Error", l): print("   EP " + l[:230])
    # OOM sites in the NM log
    nl = rd(R + "/logs/nm.log")
    sites = {}
    lines = nl.splitlines()
    for i, l in enumerate(lines):
        if "OutOfMemoryError" in l:
            nxt = next((x.strip() for x in lines[i + 1:i + 6] if "org.apache" in x), "")
            key = l.strip()[:90] + " @ " + nxt[:110]
            sites[key] = sites.get(key, 0) + 1
    for k, v in sorted(sites.items(), key=lambda x: -x[1])[:6]: print(f"   OOM x{v}: {k}")
    # probe
    pr = [l.split() for l in rd(R + "/probe.log").splitlines() if " nm " in l]
    if pr:
        ok = sum(1 for p in pr if p[2] == "200")
        print(f"   NM web probe: {ok}/{len(pr)} ok ({100.0*ok/len(pr):.1f} %)")
    rm = [l.split()[2] for l in rd(R + "/probe.log").splitlines() if " rm " in l and len(l.split()) > 2]
    if rm: print(f"   RM node states seen: {sorted(set(rm))}")
    # jstat peak used heap (KiB): S0U S1U EU OU
    js = [l.split() for l in rd(R + "/jstat.log").splitlines() if l.strip() and l.split()[0][0].isdigit()]
    if js:
        used = [sum(float(x) for x in (j[3], j[4], j[6], j[8])) for j in js if len(j) > 8]
        print(f"   jstat peak used {max(used)/1024:.0f} MiB; last {used[-1]/1024:.0f} MiB; FGC last {js[-1][14] if len(js[-1])>14 else '?'}")
    # GC stop share per 60 s window
    gc = rd(R + "/gc-nm.log")
    ev = []
    for l in gc.splitlines():
        mm = re.search(r"^(\S+): (\d+\.\d+): Total time for which application threads were stopped: (\d+\.\d+) seconds", l)
        if mm: ev.append((float(mm.group(2)), float(mm.group(3))))
    if ev:
        best = 0.0
        for i in range(len(ev)):
            t0 = ev[i][0] - ev[i][1]; s = 0.0
            for t, d in ev[i:]:
                if t - d > t0 + 60: break
                s += min(d, t0 + 60 - (t - d))
            best = max(best, s / 60)
        print(f"   GC stop share, worst 60 s window: {100*best:.1f} %   (full GCs: {gc.count('Full GC')})")
    rs = [l.split() for l in rd(R + "/rss.log").splitlines() if len(l.split()) >= 3]
    if rs:
        try: print(f"   VmHWM {max(int(x[2]) for x in rs)/1048576:.2f} GiB")
        except ValueError: pass
