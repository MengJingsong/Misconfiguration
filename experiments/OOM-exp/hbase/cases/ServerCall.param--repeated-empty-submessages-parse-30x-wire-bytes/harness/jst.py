#!/usr/bin/env python3
"""1-s jstack sampler for hbase:B4 (attribution, design §2.7). Usage: jst.py <pid> <outdir> <stopfile>.
Writes jst.jsonl (per sample: the threads whose stack contains ProtobufUtil.mergeFrom, with the top frame), keeps the
first full jstack that shows a parse (jstack-first-parse.txt) and the last two full jstacks (jstack-last-{0,1}.txt)."""
import json, os, re, subprocess, sys, time

pid, out, stop = sys.argv[1], sys.argv[2], sys.argv[3]
log = open(os.path.join(out, "jst.jsonl"), "a")
first = None
k = 0
while not os.path.exists(stop):
    t = time.time()
    try:
        s = subprocess.run(["jstack", pid], capture_output=True, text=True, timeout=8).stdout
    except subprocess.TimeoutExpired:
        log.write(json.dumps({"t": int(t * 1000), "err": "timeout"}) + "\n"); log.flush(); continue
    if not s.strip():
        try:
            os.kill(int(pid), 0)
        except OSError:
            log.write(json.dumps({"t": int(t * 1000), "gone": 1}) + "\n"); log.flush(); break
    blocks = s.split("\n\n")
    parsing = []
    for b in blocks:
        if "ProtobufUtil.mergeFrom" in b and "processRequest" in b:
            m = re.match(r'"([^"]+)"', b.strip())
            frames = re.findall(r"\tat (\S+)", b)
            parsing.append({"thread": m.group(1) if m else "?", "top": frames[0] if frames else "?",
                            "depth": len(frames)})
    log.write(json.dumps({"t": int(t * 1000), "nparse": len(parsing), "parse": parsing}) + "\n"); log.flush()
    if s.strip():
        open(os.path.join(out, f"jstack-last-{k % 2}.txt"), "w").write(f"# t={int(t*1000)}\n" + s)
        k += 1
        if parsing and first is None:
            first = 1
            open(os.path.join(out, "jstack-first-parse.txt"), "w").write(f"# t={int(t*1000)}\n" + s)
    time.sleep(max(0.0, 1.0 - (time.time() - t)))
