#!/usr/bin/env python3
"""Stage-4 order 19 unit-tier checker: applies the frozen criteria U0-U3, GLOBAL and G (amendment A5) to the
rows printed by TestRotateFileCapProbe / TestFSPeerStorageCapProbe and the stat listing of unit-run.sh.
Usage: check-unit.py <unit-dir>   (reads rows-*.txt, stat-rotate.txt, mvn-*.log; prints PASS/MISS/REF lines + VERDICT)"""
import os
import re
import sys

D = sys.argv[1]
out = []
counts = {"PASS": 0, "MISS": 0, "REF": 0}
crit_miss = {}


def item(crit, ok, what, ref=False):
    tag = "PASS" if ok else ("REF" if ref else "MISS")
    counts[tag] += 1
    if not ok:
        crit_miss.setdefault(crit, []).append(what)
    out.append(f"{tag}\t{crit}\t{what}")


def info(what):
    out.append(f"INFO\t{what}")


def rows(fname):
    p = os.path.join(D, fname)
    res = []
    if not os.path.exists(p):
        return res
    for line in open(p, encoding="utf-8", errors="replace"):
        line = line.rstrip("\n")
        if not line:
            continue
        parts = line.split("\t")
        r = {"_tag": parts[0]}
        for f in parts[1:]:
            if "=" in f:
                k, v = f.split("=", 1)
                r[k] = v
        res.append(r)
    return res


def varint_len(v):
    n = 1
    while v >= 0x80:
        v >>= 7
        n += 1
    return n


def files_map(s):
    m = {}
    for e in (s or "").split(","):
        if "=" in e:
            k, v = e.rsplit("=", 1)
            m[k] = int(v) if v.lstrip("-").isdigit() else v
    return m


# ---------------- U0 validity
for cls in ("TestRotateFileCapProbe", "TestFSPeerStorageCapProbe"):
    log = os.path.join(D, f"mvn-{cls}.log")
    txt = open(log, errors="replace").read() if os.path.exists(log) else ""
    m = re.search(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)[^\n]*in [\w.]*" + cls, txt)
    ok = bool(m) and m.group(1) == "1" and m.group(2) == "0" and m.group(3) == "0"
    item("U0", ok, f"surefire {cls}: {m.group(0)[:80] if m else 'no Tests run line'}")

rf = rows("rows-TestRotateFileCapProbe.txt")
pe = rows("rows-TestFSPeerStorageCapProbe.txt")
env = [r for r in rf if r["_tag"] == "RF-ENV"]
ts = int(env[0].get("tsVarint", "0")) if env else 0
item("U0", ts == 6, f"RF-ENV tsVarint={ts} (A3 assumes 6; B2g: otherwise predictions re-derived from the measured width)")
if env:
    info(f"RF-ENV maxHeap={env[0].get('maxHeap')} gc={env[0].get('gc')} fs={env[0].get('fs')} java={env[0].get('java')}")
rfr = [r for r in rf if r["_tag"] == "RF"]
item("U0", len(rfr) == 18 and any(r["_tag"] == "RF-DONE" for r in rf), f"18 RF rows + RF-DONE (got {len(rfr)})")
item("U0", all(r.get("firstRead") == "null" for r in rfr), "every RF firstRead=null (fresh dir)")
adds = [r for r in pe if r["_tag"] == "PEER" and r.get("op") == "add"]
upd = [r for r in pe if r["_tag"] == "PEER" and r.get("op") == "update"]
lst = [r for r in pe if r["_tag"] == "PEER" and r.get("op") == "list"]
gets = {r.get("id"): r for r in pe if r["_tag"] == "PEER" and r.get("op") == "get"}
item("U0", len(adds) == 5 and len(upd) == 1 and len(lst) == 1 and len(gets) == 5
     and any(r["_tag"] == "PEER-DONE" for r in pe), f"PEER rows: add {len(adds)}/5 update {len(upd)}/1 list {len(lst)}/1 get {len(gets)}/5 + PEER-DONE")
for r in adds + upd:
    item("U0", r.get("L") == r.get("target"), f"PEER {r.get('op')} {r.get('id')} {r.get('label')}: L={r.get('L')} == target={r.get('target')}")

# ---------------- RotateFile rows: U1 (disallow), U2 (size follows n), G (read side)
FILED_O = {1024: 10, 1048576: 11, 16777216: 12}
largest = {}
for r in rfr:
    L = int(r["L"]); n = int(r["n"]); lab = r["label"]
    o_n = 2 + ts + varint_len(n)          # framing for this n (B2f o')
    oL = 2 + ts + varint_len(L)
    w = r.get("write", ""); nf = int(r.get("nFiles", "-9")); mx = int(r.get("maxFile", "-9"))
    if n > L:
        exp = f"IOException:Data size {n} is greater than max allowed size {L}"
        item("U1", w == exp, f"L={L} n={n} ({lab}) write threw '{w[:90]}'", ref=(w == "ok"))
        item("U1", nf == 0, f"L={L} n={n} no f-* file (nFiles={nf})", ref=(nf > 0))
        item("U1", r.get("read") == "null", f"L={L} n={n} read-back {r.get('read')}")
    else:
        pred = n + 8 + o_n
        item("U2", w == "ok", f"L={L} n={n} ({lab}) write {w[:60]}")
        item("U2", nf == 1 and files_map(r.get("files")).get("f-0") == pred,
             f"L={L} n={n} one file f-0 = {pred} (files={r.get('files')})")
        item("U2", int(r.get("protoLen", "-9")) == pred - 8, f"L={L} n={n} protoLen {r.get('protoLen')} == {pred - 8}")
        if ts == 6:
            item("U2", mx - 8 - n == (FILED_O[L] if lab != "L/2" else o_n),
                 f"L={L} n={n} measured o={mx - 8 - n} (filed {FILED_O[L] if lab != 'L/2' else o_n})")
        item("GLOBAL", mx <= L + oL + 8, f"L={L} n={n} file {mx} <= L+o+8 = {L + oL + 8}", ref=(mx > L + oL + 8))
        largest[L] = max(largest.get(L, -1), mx)
        # G: read side (secondary)
        rd = r.get("read", "")
        if n + o_n <= L:
            item("G", rd == f"ok len={n}", f"L={L} n={n} ({lab}) read-back '{rd[:80]}' (pred ok len={n})")
        else:
            exp = f"IOException:Invalid file length {n + o_n}, either less than 0 or greater then max allowed size {L}"
            item("G", rd == exp, f"L={L} n={n} ({lab}) read-back '{rd[:100]}' (pred Invalid file length {n + o_n})")
for L, mx in sorted(largest.items()):
    oL = 2 + ts + varint_len(L)
    item("U2", mx == L + oL + 8, f"largest file at L={L}: {mx} == L+o+8 = {L + oL + 8}")

# ---------------- FSReplicationPeerStorage rows: U3 (constant wired), G
C = 16777216
CAPFILE = C + 2 + ts + 4 + 8      # 16777236 with ts=6 (length varint 4 B near 16 MiB)
pred_file = {"S1": 1048576 + 8 + 2 + ts + 3, "S2": 16776192 + 8 + 2 + ts + 4, "S5": 16777210 + 8 + 2 + ts + 4}
byid = {r.get("id"): r for r in adds}
for r in adds:
    lab = r.get("label"); res = r.get("result", ""); fm = files_map(r.get("files"))
    if lab in pred_file:
        item("U3", res == "ok", f"add {lab} (L={r.get('L')}) result {res[:80]}")
        item("U3", r.get("rotateFiles") == "1" and fm.get("peer_config-0") == pred_file[lab] and fm.get("disabled") == 0,
             f"add {lab}: disabled=0 + one peer_config-0 = {pred_file[lab]} (files={r.get('files')})")
        mr = int(r.get("maxRotate", "-1"))
        item("GLOBAL", mr <= CAPFILE, f"add {lab}: peer_config {mr} <= {CAPFILE}", ref=(mr > CAPFILE))
    else:
        L = int(r.get("L"))
        okmsg = res.startswith(f"ReplicationException:Could not add peer with id={r.get('id')}") and \
            f"IOException:Data size {L} is greater than max allowed size {C}" in res
        item("U3", okmsg, f"add {lab} (L={L}) result '{res[:60]}...' has 'Data size {L} ... {C}'", ref=(res == "ok"))
        item("U3", r.get("rotateFiles") == "0" and fm == {"disabled": 0},
             f"add {lab}: peer dir holds only disabled=0 (files={r.get('files')})", ref=(r.get("rotateFiles") not in ("0", None)))
if upd:
    r = upd[0]; res = r.get("result", ""); fm = files_map(r.get("files"))
    item("U3", "ReplicationException:There was a problem trying to save changes to the replication peer 1" in res
         and f"IOException:Data size 16778240 is greater than max allowed size {C}" in res,
         f"update 1 -> S3 result '{res[:70]}...'", ref=(res == "ok"))
    item("U3", r.get("rotateFiles") == "1" and fm.get("peer_config-0") == pred_file["S1"],
         f"after update peer 1 still one peer_config-0 = {pred_file['S1']} (files={r.get('files')})",
         ref=(int(r.get("maxRotate", "-1")) != pred_file["S1"] or r.get("rotateFiles") != "1"))
s1v = byid.get("1", {}).get("v")
g = gets.get("1", {}).get("result", "")
item("U3", g == f"ok padLen={s1v} L=1048576", f"get 1 '{g}' (pred ok padLen={s1v} L=1048576: still S1)",
     ref=(g.startswith("ok") and "L=1048576" not in g))
g = gets.get("2", {}).get("result", "")
item("U3", g == f"ok padLen={byid.get('2', {}).get('v')} L=16776192", f"get 2 '{g}'")
for i in ("3", "4"):
    g = gets.get(i, {}).get("result", "")
    item("U3", f"Replication peer config data shouldn't be empty, peerId={i}" in g, f"get {i} '{g[:90]}'", ref=g.startswith("ok"))
g = gets.get("5", {}).get("result", "")
item("G", "Error getting configuration for peer with id=5" in g and "Invalid file length 16777222," in g, f"get 5 '{g[:140]}'")
g = lst[0].get("result", "") if lst else ""
item("G", "Cannot get the list of peers" in g and "Invalid file length 16777222," in g, f"listPeerIds '{g[:140]}'")

# ---------------- GLOBAL: stat after the run (B2e step 5)
st = os.path.join(D, "stat-rotate.txt")
nstat = 0
for line in (open(st) if os.path.exists(st) else []):
    p = line.split()
    if len(p) != 3 or p[0] != "STAT":
        continue
    path, size = p[1], int(p[2]); nstat += 1
    m = re.search(r"/rf-(\d+)-(\d+)/f-\d$", path)
    if m:
        L, n = int(m.group(1)), int(m.group(2)); lim = L + 2 + ts + varint_len(L) + 8
        item("GLOBAL", n <= L and size <= lim, f"stat {path.split('test-data/')[-1]} {size} (n={n}, limit {lim})", ref=(n > L or size > lim))
        continue
    m = re.search(r"/peers/(\d)/peer_config-\d$", path)
    if m:
        pid = m.group(1)
        item("GLOBAL", pid not in ("3", "4") and size <= CAPFILE, f"stat peers/{pid}/{path.split('/')[-1]} {size} <= {CAPFILE}",
             ref=(pid in ("3", "4") or size > CAPFILE))
item("U0", nstat == 15, f"stat listed {nstat} rotate files (pred 12 f-0 + 3 peer_config-0)")

for o in out:
    print(o)
units = ("U0", "U1", "U2", "U3", "GLOBAL")
print(f"SUMMARY\t{counts['PASS'] + counts['MISS'] + counts['REF']} items: PASS {counts['PASS']}, MISS {counts['MISS']}, REF {counts['REF']}")
print("SUMMARY\tmissed criteria: " + (", ".join(f"{k}({len(v)})" for k, v in crit_miss.items()) or "none"))
if counts["REF"]:
    v = "Refuted — does not cap"
elif "U0" in crit_miss:
    v = "Not confirmed"
elif any(k in crit_miss for k in units):
    v = "Partial"
else:
    v = "Confirmed — caps"
print(f"VERDICT unit (A5): {v}")
print(f"SECONDARY G (mismatch window, A5): {'held' if 'G' not in crit_miss else 'missed ' + str(len(crit_miss['G']))}")
