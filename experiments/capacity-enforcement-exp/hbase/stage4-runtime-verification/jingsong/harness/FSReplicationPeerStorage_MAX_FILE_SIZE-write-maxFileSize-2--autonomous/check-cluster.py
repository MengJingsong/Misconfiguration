#!/usr/bin/env python3
"""Stage-4 order 19 cluster-tier checker: applies the frozen criteria C0-C5, GLOBAL and G (amendment A10) to
readings.txt of cluster runs AD and E (cluster-run.sh).
Usage: check-cluster.py <cAD/readings.txt> <cE/readings.txt>   (prints PASS/MISS/REF/INFO lines + VERDICT)"""
import re
import sys

out = []
counts = {"PASS": 0, "MISS": 0, "REF": 0}
miss = {}
CAPFILE = 16777236
PEERS_MAX_AD = 1048595 + 16776212  # B3f: du of peers/ (regular, non-crc files) in runs A-D
PRED = {"1": 1048595, "2": 16776212, "5": 16777230}


def item(c, ok, what, ref=False):
    tag = "PASS" if ok else ("REF" if ref else "MISS")
    counts[tag] += 1
    if not ok:
        miss.setdefault(c, []).append(what)
    out.append(f"{tag}\t{c}\t{what}")


def info(w):
    out.append(f"INFO\t{w}")


def load(path):
    R = {"SNAP": {}, "SNAPS": [], "CLIENT": {}, "G": {}, "LIST": {}, "PROCS": {}, "INIT": {}, "FLAGS": "", "STOP": []}
    try:
        lines = open(path, errors="replace").read().splitlines()
    except OSError:
        return R
    for line in lines:
        p = line.split("\t")
        t = p[0]
        if t == "SNAP":
            d = {"_label": p[1], "_time": p[2]}
            for f in p[3:]:
                if "=" in f:
                    k, v = f.split("=", 1)
                    d[k] = v
            files = {}
            for e in d.get("files", "").split(","):
                if "=" in e:
                    k, v = e.rsplit("=", 1)
                    files[k] = int(v)
            d["_files"] = files
            R["SNAP"][p[1]] = d
            R["SNAPS"].append(d)
        elif t == "CLIENT":
            kv = {"_kind": p[2]}
            for f in p[3:]:
                if "=" in f:
                    k, v = f.split("=", 1)
                    kv[k] = v
                else:
                    kv["_res"] = f
            if p[2] == "RESULT":
                kv["_res"] = p[-1]
            R["CLIENT"].setdefault(p[1], {})[p[2]] = kv
        elif t == "G" and len(p) >= 6:
            R["G"][(p[1], p[2], p[3], p[4])] = int(p[5])
        elif t == "LIST":
            R["LIST"].setdefault(p[1], []).append(p[2:])
        elif t == "PROCS":
            R["PROCS"].setdefault(p[1], []).append(p[2:])
        elif t == "INIT":
            R["INIT"][p[1]] = p[2]
        elif t == "FLAGS":
            R["FLAGS"] = line
        elif t == "STOP":
            R["STOP"].append(p[1])
    return R


def g(R, lab, kind, key="-", cap="-"):
    return R["G"].get((lab, kind, key, cap), 0)


def rotate(s, pid):
    return {k: v for k, v in s["_files"].items() if k.startswith(pid + "/peer_config-")}


def listed(R, lab):
    res = {}
    for f in R["LIST"].get(lab, []):
        if f and f[0] == "LISTPEER":
            kv = dict(x.split("=", 1) for x in f[1:] if "=" in x)
            res[kv.get("id")] = kv
    return res


def procs(R, lab):
    c = {}
    for f in R["PROCS"].get(lab, []):
        if f and f[0] == "PROC":
            kv = dict(x.split("=", 1) for x in f[1:] if "=" in x)
            c[(kv.get("class"), kv.get("state"))] = c.get((kv.get("class"), kv.get("state")), 0) + 1
    return c


AD = load(sys.argv[1])
E = load(sys.argv[2])
NOTDONE = ("WAITING_TIMEOUT", "RUNNABLE", "WAITING")

# ---------------- C0 validity (AD)
item("C0", AD["INIT"].get("start") == "ok", f"AD initialized at start ({AD['INIT'].get('start')})")
item("C0", "-Xmx2g" in AD["FLAGS"], f"AD HMaster heap flag: {AD['FLAGS'][6:]}")
s = AD["SNAP"].get("A-1-post", {})
item("C0", s.get("peersNoCrc", "absent") != "absent", "peers/ directory under the rootdir appears with peer 1 (storage = filesystem)")
for k, c in AD["CLIENT"].items():
    pad = c.get("PAD", {})
    item("C0", pad.get("L") == pad.get("target") and pad.get("L") is not None, f"{k}: payload L={pad.get('L')} == target {pad.get('target')}")
item("C0", all(s.get("masterAlive") == "yes" for s in AD["SNAPS"] if s["_label"] not in ("D-stopped",)),
     "master JVM alive at every AD sample except D-stopped")
item("C0", sum(v for (l, k, a, b), v in AD["G"].items() if k == "oom") == 0, "no OutOfMemoryError in AD master log")
# S1/S2 stored at all (B3g: otherwise setup fault)
for pid, k in (("1", "add-1"), ("2", "add-2")):
    r = AD["CLIENT"].get(k, {}).get("RESULT", {}).get("_res", "")
    item("C0", r == "OK", f"{k} client result {r[:80]}")
    item("C0", len(rotate(AD["SNAP"].get(f"A-{pid}-post", {"_files": {}}), pid)) == 1, f"peer {pid} has a rotate file after its add")
# the over-limit adds reached UPDATE_PEER_STORAGE with the line-163 message (B3g row 4: otherwise another limit)
item("C0", g(AD, "B-3-post", "datasize", "16778240", "16777216") >= 1, f"'Data size 16778240 ... 16777216' in master log after add 3 ({g(AD, 'B-3-post', 'datasize', '16778240', '16777216')})")
item("C0", g(AD, "B-4-post", "datasize", "33554432", "16777216") >= 1, f"'Data size 33554432 ... 16777216' in master log after add 4 ({g(AD, 'B-4-post', 'datasize', '33554432', '16777216')})")

# ---------------- C1 run A exact sizes and listing
s = AD["SNAP"].get("A-2-post", {"_files": {}})
for pid in ("1", "2"):
    rf = rotate(s, pid)
    item("C1", rf == {f"{pid}/peer_config-0": PRED[pid]}, f"A: peer {pid} rotate files {rf} == peer_config-0={PRED[pid]}")
    item("C1", s["_files"].get(f"{pid}/disabled") == 0, f"A: peer {pid} disabled=0 marker ({s['_files'].get(pid + '/disabled')})")
la = listed(AD, "A")
for pid, L in (("1", "1048576"), ("2", "16776192")):
    item("C1", la.get(pid, {}).get("L") == L and la.get(pid, {}).get("enabled") == "false", f"A: list shows peer {pid} L={la.get(pid, {}).get('L')} enabled={la.get(pid, {}).get('enabled')}")

# ---------------- C2 run B over the limit
for pid, k, L in (("3", "add-3", "16778240"), ("4", "add-4", "33554432")):
    r = AD["CLIENT"].get(k, {}).get("RESULT", {}).get("_res", "")
    item("C2", r.startswith("TIMEOUT"), f"{k} client result {r[:70]}", ref=(r == "OK"))
    for lab in (f"B-{pid}-post", "B-post120"):
        s = AD["SNAP"].get(lab, {"_files": {}})
        fs = {k2: v for k2, v in s["_files"].items() if k2.startswith(pid + "/")}
        item("C2", fs == {f"{pid}/disabled": 0}, f"{lab}: peer {pid} holds only disabled=0 ({fs})", ref=bool(rotate(s, pid)))
    a = g(AD, f"B-{pid}-post", "storagefail", "AddPeerProcedure", pid)
    b = g(AD, "B-post120", "storagefail", "AddPeerProcedure", pid)
    item("C2", a >= 1 and b > a, f"'AddPeerProcedure update peer storage for peer {pid} failed' {a} after the call -> {b} at +120 s (grows)")
a = g(AD, "B-3-post", "datasize", "16778240", "16777216"); b = g(AD, "B-post120", "datasize", "16778240", "16777216")
item("C2", b > a, f"'Data size 16778240' count grows {a} -> {b}")
a = g(AD, "B-4-post", "datasize", "33554432", "16777216"); b = g(AD, "B-post120", "datasize", "33554432", "16777216")
item("C2", b > a, f"'Data size 33554432' count grows {a} -> {b}")
item("C2", g(AD, "B-post120", "precheckfail") == 0, "no 'pre check is failed' (not rejected at PRE_PEER_MODIFICATION)")
lb = listed(AD, "B")
item("C2", set(lb) == {"1", "2"}, f"B: list shows peers {sorted(lb)} (pred 1, 2)", ref=bool({"3", "4"} & set(lb)))
pb = procs(AD, "B")
nd = sum(v for (c, st), v in pb.items() if c == "AddPeerProcedure" and st in NOTDONE)
item("C2", nd == 2, f"B: procs AddPeerProcedure not finished = {nd} (pred 2: peers 3, 4), all = {pb}")

# ---------------- C3 run C over-limit update
r = AD["CLIENT"].get("update-1", {}).get("RESULT", {}).get("_res", "")
item("C3", r.startswith("TIMEOUT"), f"update-1 client result {r[:70]}", ref=(r == "OK"))
s = AD["SNAP"].get("C-post", {"_files": {}})
rf = rotate(s, "1")
item("C3", rf == {"1/peer_config-0": PRED["1"]}, f"C: peer 1 rotate files {rf} (pred peer_config-0={PRED['1']})",
     ref=(any(v != PRED["1"] for v in rf.values()) or len(rf) != 1))
c = g(AD, "C-post", "storagefail", "UpdatePeerConfigProcedure", "1")
item("C3", c >= 1, f"'UpdatePeerConfigProcedure update peer storage for peer 1 failed' x{c}")
a = g(AD, "B-post120", "datasize", "16778240", "16777216"); b = g(AD, "C-post", "datasize", "16778240", "16777216")
item("C3", b > a, f"'Data size 16778240' count grows with the update {a} -> {b}")
lc = listed(AD, "C")
item("C3", lc.get("1", {}).get("L") == "1048576", f"C: list peer 1 L={lc.get('1', {}).get('L')} (still S1)", ref=(lc.get("1", {}).get("L") not in (None, "1048576")))
pc = procs(AD, "C")
nd = sum(v for (cl, st), v in pc.items() if cl == "UpdatePeerConfigProcedure" and st in NOTDONE)
item("C3", nd == 1, f"C: procs UpdatePeerConfigProcedure not finished = {nd} (pred 1)")

# ---------------- C4 run D restart
item("C4", AD["INIT"].get("D-restart") == "ok", f"D: master initialized after restart ({AD['INIT'].get('D-restart')})")
pre = AD["SNAP"].get("D-pre", {}); post = AD["SNAP"].get("D-post", {"_files": {}})
item("C4", pre.get("peersNoCrc") == post.get("peersNoCrc") and pre.get("peersNoCrc") is not None,
     f"D: peers/ regular-file bytes {pre.get('peersNoCrc')} before == {post.get('peersNoCrc')} after restart")
for pid in ("1", "2"):
    rf = rotate(post, pid)
    item("C4", len(rf) == 1 and list(rf.values())[0] == PRED[pid], f"D: peer {pid} one rotate file of {PRED[pid]} ({rf}; slot may flip, A9)",
         ref=(any(v > CAPFILE for v in rf.values())))
for pid in ("3", "4"):
    item("C4", not rotate(post, pid), f"D: peer {pid} no rotate file", ref=bool(rotate(post, pid)))
ld = listed(AD, "D")
item("C4", {k: v.get("L") for k, v in ld.items()} == {"1": "1048576", "2": "16776192"}, f"D: list {({k: v.get('L') for k, v in ld.items()})} (pred 1:S1, 2:S2)")
for cl, pid in (("AddPeerProcedure", "3"), ("AddPeerProcedure", "4"), ("UpdatePeerConfigProcedure", "1")):
    c = g(AD, "D-post", "storagefail", cl, pid)
    item("C4", c >= 1, f"D: after restart '{cl} update peer storage for peer {pid} failed' x{c} (resumed)")
for L in ("16778240", "33554432"):
    c = g(AD, "D-post", "datasize", L, "16777216")
    item("C4", c >= 1, f"D: after restart 'Data size {L} ... 16777216' x{c}")

# ---------------- GLOBAL (every AD sample)
for s in AD["SNAPS"]:
    if s.get("peersNoCrc", "absent") == "absent":
        continue
    mx = int(s.get("maxRotate")) if s.get("maxRotate", "none").isdigit() else 0
    item("GLOBAL", mx <= CAPFILE, f"{s['_label']}: max peer_config {mx} <= {CAPFILE}", ref=(mx > CAPFILE))
    pn = int(s["peersNoCrc"])
    item("GLOBAL", pn <= PEERS_MAX_AD, f"{s['_label']}: peers/ regular-file bytes {pn} <= {PEERS_MAX_AD}", ref=(pn > PEERS_MAX_AD))

# ---------------- C5 run E (fresh cluster): the S5 write itself (inside the cap)
item("C0", E["INIT"].get("start") == "ok", f"E initialized at start ({E['INIT'].get('start')})")
pad = E["CLIENT"].get("add-5", {}).get("PAD", {})
item("C0", pad.get("L") == "16777210", f"E: payload L={pad.get('L')} == 16777210")
s = E["SNAP"].get("E-post", {"_files": {}})
rf = rotate(s, "5")
item("C5", rf == {"5/peer_config-0": PRED["5"]}, f"E: peer 5 rotate files {rf} (pred peer_config-0={PRED['5']})", ref=any(v > CAPFILE for v in rf.values()))
for s2 in E["SNAPS"]:
    mx = int(s2.get("maxRotate")) if s2.get("maxRotate", "none").isdigit() else 0
    item("GLOBAL", mx <= CAPFILE, f"E {s2['_label']}: max peer_config {mx} <= {CAPFILE}", ref=(mx > CAPFILE))

# ---------------- G secondary (mismatch window, run E)
r = E["CLIENT"].get("add-5", {}).get("RESULT", {}).get("_res", "")
item("G", r.startswith("TIMEOUT") or r.startswith("EXC"), f"E: add-5 client {r[:90]}")
c = g(E, "E-post", "invalidlen", "16777222", "16777216")
item("G", c >= 1, f"E: 'Invalid file length 16777222 ... 16777216' x{c}")
item("G", E["INIT"].get("E-restart") in ("failed", "timeout"), f"E: restart INIT = {E['INIT'].get('E-restart')} (pred not initialized)")
c = g(E, "E-restart", "listfail")
item("G", c >= 1, f"E: restart 'Cannot get the list of peers' x{c}")
item("G", g(E, "E-restart", "initialized") == 0, "E: no 'Master has completed initialization' after restart")

# ---------------- INFO (A4/A8: not banded)
for R, nm in ((AD, "AD"), (E, "E")):
    for s in R["SNAPS"]:
        info(f"{nm} {s['_label']} {s['_time']}: MasterDataDu={s.get('MasterDataDu')} MasterDataFiles={s.get('MasterDataFiles')} duPeers={s.get('duPeers')} peersCrc={s.get('peersCrc')} masterLog={s.get('masterLog')}")
    for k, c in R["CLIENT"].items():
        info(f"{nm} {k}: ms={c.get('RESULT', {}).get('ms')}")
    info(f"{nm} STOP: {R['STOP']}")

for o in out:
    print(o)
print(f"SUMMARY\t{sum(counts.values())} items: PASS {counts['PASS']}, MISS {counts['MISS']}, REF {counts['REF']}")
print("SUMMARY\tmissed criteria: " + (", ".join(f"{k}({len(v)})" for k, v in miss.items()) or "none"))
if counts["REF"]:
    v = "Refuted — does not cap"
elif "C0" in miss:
    v = "Not confirmed"
elif any(k in miss for k in ("C1", "C2", "C3", "C4", "C5", "GLOBAL")):
    v = "Partial"
else:
    v = "Confirmed — caps"
print(f"VERDICT cluster (A10): {v}")
print(f"SECONDARY G (mismatch window, A10): {'held' if 'G' not in miss else 'missed ' + str(len(miss['G']))}")
