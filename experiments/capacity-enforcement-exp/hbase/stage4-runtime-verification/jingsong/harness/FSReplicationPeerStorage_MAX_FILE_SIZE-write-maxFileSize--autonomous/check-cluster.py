#!/usr/bin/env python3
"""Stage-4 order 17: apply the frozen cluster criteria (A10) to both arms.
Usage: check-cluster.py <run-dir>   (reads <run-dir>/c16/{readings.txt,cluster-run.out}, <run-dir>/c4/...)"""
import re, sys, os

RUN = sys.argv[1]
MiB = 1 << 20
res, ref = [], []


def item(c, ok, t):
    res.append((c, ok, t))


def parse(arm):
    d = {"pad": {}, "result": {}, "snap": {}, "grep": {}, "list": {}, "flags": "", "restart": "", "raw": ""}
    p = os.path.join(RUN, arm, "readings.txt")
    if not os.path.exists(p):
        return None
    cur = None
    for line in open(p, errors="replace"):
        line = line.rstrip("\n")
        f = line.split("\t")
        if line.startswith("PAD"):
            kv = dict(x.split("=", 1) for x in f[1:] if "=" in x); d["pad"][kv["peer"]] = kv; cur = None
        elif line.startswith("RESULT"):
            kv = dict(x.split("=", 1) for x in f[1:4]); kv["res"] = "\t".join(f[4:]); d["result"][kv["peer"]] = kv; cur = None
        elif line.startswith("SNAP"):
            kv = dict(x.split("=", 1) for x in f[3:] if "=" in x); kv["t"] = f[2]; d["snap"][f[1]] = kv; cur = None
        elif line.startswith("GREP"):
            cur = f[1]; d["grep"][cur] = []
        elif line.startswith("  LISTPEER-COUNT"):
            pass
        elif line.startswith("  LISTPEER"):
            d["list"].setdefault(cur or "?", []).append(f)
        elif line.startswith("  ") and cur is not None:
            d["grep"][cur].append(line.strip())
        elif line.startswith("HMASTER-FLAGS"):
            d["flags"] = line
        elif line.startswith("RESTART"):
            d["restart"] = line
    d["out"] = open(os.path.join(RUN, arm, "cluster-run.out"), errors="replace").read()
    return d


def gcount(lines, pat):
    n = 0
    for l in lines:
        m = re.match(r"(\d+) (.*)", l)
        if m and re.search(pat, m.group(2)):
            n += int(m.group(1))
    return n


def files(snap):
    out = {}
    v = snap.get("files", "")
    if v == "absent":
        return None
    for e in v.split(","):
        if "=" in e:
            k, s = e.rsplit("=", 1); out[k] = int(s)
    return out


ARMS = {"c16": (16777216, [("p1", 8388608, "ok"), ("p2", 16777204, "ok"), ("p4", 16777217, "rej"), ("p5", 33554432, "rej"), ("p3", 16777216, "gap")]),
        "c4": (4194304, [("q1", 2097152, "ok"), ("q2", 4194292, "ok"), ("q4", 4194305, "rej"), ("q5", 8388608, "rej")])}
ran = {}
for arm, (C, cases) in ARMS.items():
    d = parse(arm)
    ran[arm] = d is not None
    if d is None:
        item("C0", False, "%s: no readings" % arm); continue
    m = re.search(r"initialized after (\d+)s", d["out"])
    item("C0", bool(m), "%s initialized %s" % (arm, m.group(0) if m else "NO"))
    jp = re.findall(r"^\s+(\d+)\s+\d+: ldc2_w.*long (\d+)l", d["out"], re.M)
    item("C0", bool(jp) and jp[0] == ("3", str(C)), "%s javap constant %s" % (arm, jp))
    item("C0", "-Xmx4G" in d["flags"], "%s %s" % (arm, d["flags"].strip()))
    base = d["snap"].get("base", {})
    first = cases[0][0]
    fpost = files(d["snap"].get(first + "-post", {})) or {}
    item("C0", base.get("peersNoCrc") == "absent" and (first + "/peer_config-0") in fpost,
         "%s peers/ at base=%s; after %s: %s" % (arm, base.get("peersNoCrc"), first, sorted(fpost.items())))
    for pid, L, kind in cases:
        pad = d["pad"].get(pid, {})
        item("C0", pad.get("L") == str(L), "%s %s PAD L=%s target=%d n=%s" % (arm, pid, pad.get("L"), L, pad.get("n")))
    written = {}
    for pid, L, kind in cases:
        r = d["result"].get(pid, {}).get("res", "?")
        post = d["snap"].get(pid + "-post", {})
        fp = files(post) or {}
        mine = {k.split("/", 1)[1]: v for k, v in fp.items() if k.startswith(pid + "/")}
        lst = [x for x in d["list"].get(pid, []) if x[1] == pid]
        if kind == "ok":
            ok = r == "OK" and mine == {"disabled": 0, "peer_config-0": L + 20}
            item("C1", ok, "%s %s L=%d RESULT=%s files=%s (pred peer_config-0=%d)" % (arm, pid, L, r[:120], mine, L + 20))
            item("C1", bool(lst) and lst[0][2] == "enabled=false" and lst[0][3] == "padLen=%s" % d["pad"][pid]["n"],
                 "%s %s listed %s" % (arm, pid, lst))
            written[pid] = L + 20
        elif kind == "rej":
            p60 = d["snap"].get(pid + "-post60", {})
            f60 = files(p60) or {}
            mine60 = {k.split("/", 1)[1]: v for k, v in f60.items() if k.startswith(pid + "/")}
            pre = d["snap"].get(pid + "-pre", {})
            g = d["grep"].get(pid, [])
            nds = gcount(g, r"^Data size %d is greater than max allowed size %d$" % (L, C))
            nret = gcount(g, r"^sleep=\d+ %s$" % pid)
            to = "TimeoutException" in r
            ok = to and mine == {"disabled": 0} and mine60 == {"disabled": 0} and pre.get("peersNoCrc") == p60.get("peersNoCrc") \
                and nds >= 1 and nret >= 3 and not lst
            item("C2", ok, "%s %s L=%d RESULT=%s | files post=%s post60=%s | peersNoCrc pre=%s post60=%s | 'Data size' lines=%d, retries=%d | listed=%s"
                 % (arm, pid, L, r[:140], mine, mine60, pre.get("peersNoCrc"), p60.get("peersNoCrc"), nds, nret, bool(lst)))
            grow = int(p60.get("nonPeerRoot", 0)) - int(pre.get("nonPeerRoot", 0))
            item("C3", grow >= L - MiB, "%s %s nonPeerRoot growth %d (>= L-1MiB = %d; %.2f L) MasterData %s->%s oldWALs %s->%s"
                 % (arm, pid, grow, L - MiB, grow / L, pre.get("MasterData"), p60.get("MasterData"), pre.get("oldWALs"), p60.get("oldWALs")))
            if any(k.startswith("peer_config") for k in list(mine) + list(mine60)):
                ref.append("%s %s peer_config written for L>C" % (arm, pid))
            if r == "OK":
                ref.append("%s %s add succeeded for L>C" % (arm, pid))
            if pre.get("peersNoCrc") != p60.get("peersNoCrc"):
                ref.append("%s %s peersNoCrc changed across retries %s -> %s" % (arm, pid, pre.get("peersNoCrc"), p60.get("peersNoCrc")))
            if nds == 0:
                item("C0", False, "%s %s: no 'Data size' line (failed before the storage step?)" % (arm, pid))
        else:  # gap
            g = d["grep"].get("p3-post20", d["grep"].get(pid, []))
            ninv = gcount(g, r"^Invalid file length 16777228, ")
            ok = mine.get("peer_config-0") == 16777236 and ninv >= 1 and (r == "OK" or "TimeoutException" in r)
            item("G", ok, "%s %s RESULT=%s files=%s 'Invalid file length 16777228' lines=%d" % (arm, pid, r[:140], mine, ninv))
            written[pid] = 16777236
    # C4 at every reading
    order = [c[0] for c in cases]
    for lab, sn in d["snap"].items():
        fs = files(sn)
        if fs is None:
            continue
        rot = {k: v for k, v in fs.items() if "/peer_config-" in k}
        mx = max(rot.values()) if rot else 0
        exp = sum(written[k.split("/")[0]] for k in rot if k.split("/")[0] in written)
        dis = [v for k, v in fs.items() if k.endswith("/disabled")]
        ok = mx <= C + 20 and int(sn["peersNoCrc"]) == exp and all(v == 0 for v in dis) and sum(rot.values()) == exp
        item("C4", ok, "%s %s maxRotate=%d (<= %d) peersNoCrc=%s (= written rotate files %d)" % (arm, lab, mx, C + 20, sn["peersNoCrc"], exp))
        if mx > C + 20:
            ref.append("%s %s rotate file %d > C+20" % (arm, lab, mx))
    if arm == "c16":
        rs = d["restart"]
        g = d["grep"].get("restart", [])
        ninv = gcount(g, r"^Invalid file length 16777228, ")
        item("G", "initialized=0" in rs and ninv >= 1, "restart: %s; 'Invalid file length 16777228' lines=%d; 'Cannot get the list of peers' lines=%d"
             % (rs.strip(), ninv, gcount(g, r"^Cannot get the list of peers")))

item("C5", all(ran.values()) and not [x for x in res if x[0] in ("C1", "C2") and not x[1]],
     "C1 and C2 hold in both arms (cut-off at 16777216 and at 4194304)")

for c, ok, t in res:
    print("%s %s %s" % ("PASS" if ok else "MISS", c, t))
for t in ref:
    print("REF", t)
miss = lambda cs: [x for x in res if x[0] in cs and not x[1]]
print("SUMMARY cluster criteria: %d checked, %d missed; refuting readings %d" % (len(res), len(miss(("C0", "C1", "C2", "C3", "C4", "C5", "G"))), len(ref)))
if ref:
    v = "Refuted — does not cap"
elif miss(("C0",)) or not all(ran.values()):
    v = "Not confirmed"
elif not miss(("C1", "C2", "C3", "C4", "C5")):
    v = "Confirmed — caps"
elif not miss(("C2", "C4")):
    v = "Partial — caps"
else:
    v = "Not confirmed"
print("VERDICT cluster (A10):", v, "| secondary claim G:", "held" if not miss(("G",)) else "refuted/missed")
