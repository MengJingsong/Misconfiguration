#!/usr/bin/env python3
"""Frozen band evaluator for case sizeLimit-getTargetState-sizeLimitInBytes--autonomous (o15), amendments A5 and A7.
Usage: analyze.py unit <unit-lines.txt>
       analyze.py cluster <cluster out dir>
Prints one line per band: BAND <id> <PASS|FAIL> <values>. Written before the freeze; not changed after it."""
import re
import sys
import os
import glob
import json

MIB = 1024 * 1024


def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))


def band(bid, ok, msg):
    print(f"BAND {bid} {'PASS' if ok else 'FAIL'} {msg}")
    return ok


def unit(path):
    lines = open(path).read().splitlines()
    allok = True
    overs = {}
    for lm in (2, 8, 32):
        tag = f"cap_{lm}m"
        L = lm * MIB
        res = [kv(l) for l in lines if l.startswith("RESULT ") and f" {tag} " in l]
        fin = [kv(l) for l in lines if l.startswith("FINAL ") and f" {tag} " in l]
        snap = [l for l in lines if l.startswith("SNAP ") and f" {tag} " in l]
        polls = [kv(l) for l in lines if l.startswith("POLL ") and f" {tag} " in l and "usage=" in l]
        rej = [l for l in lines if l.startswith("BATCH ") and f" {tag} " in l and " REJ " in l]
        posts = [l for l in lines if l.startswith("POST ") and f" {tag} " in l]
        if not res or not fin:
            allok &= band(f"{tag}", False, "missing RESULT/FINAL")
            continue
        r, f = res[0], fin[0]
        u = int(f["usage"]); h = int(f["hfile"]); cs = int(f["contentSummary"])
        acc = int(r["acceptedBytes"])
        allok &= band(f"U8 {tag}", any(f"limit={L} " in s for s in snap), f"snap={snap[:1]}")
        allok &= band(f"U1 {tag}", bool(rej) and "quota=true" in rej[0], f"rejectedAt={r['rejectedAt']} firstRej={rej[0][:200] if rej else '-'}")
        allok &= band(f"U2 {tag}", L < u <= L + 10 * MIB, f"usage_final={u} L={L} overshoot={u - L} ({(u - L) / MIB:.3f} MiB)")
        allok &= band(f"U3 {tag}", abs(u - h) <= 0.01 * h and h <= cs <= 1.01 * h, f"usage={u} hfile={h} contentSummary={cs} du={u - h}")
        allok &= band(f"U4 {tag}", acc <= h <= 1.03 * acc, f"accepted={acc} hfile={h} ratio={h / acc if acc else 0:.5f}")
        hb = r.get("hfileBeforeRej", "-")
        badpoll = [p for p in polls if p.get("inViolation") == "true" and int(p["usage"]) <= int(p["limit"])]
        allok &= band(f"U5 {tag}", hb != "-" and int(hb) > L and not badpoll,
                      f"hfileAtLastAccepted={hb} L={L} pollsInViolationWithUsage<=limit={len(badpoll)}")
        rejposts = [p for p in posts if " rejected " in p and "quota=true" in p]
        allok &= band(f"U6 {tag}", len(posts) == 3 and len(rejposts) == 3, f"post={len(rejposts)}/{len(posts)} rejected")
        overs[lm] = u - L
        # recorded only: first poll with usage > L vs first rejection
        fo = [p for p in polls if int(p["usage"]) > L]
        print(f"REC {tag} firstPollUsage>L_t={fo[0]['t'] if fo else '-'} firstRejT={r['firstRejT']} "
              f"delay={float(r['firstRejT']) - float(fo[0]['t']) if fo and r['firstRejT'] != '-' else '-'}")
    if len(overs) == 3:
        sp = max(overs.values()) - min(overs.values())
        allok &= band("U7", sp <= 5 * MIB, f"overshoots MiB={ {k: round(v / MIB, 3) for k, v in overs.items()} } spread={sp / MIB:.3f} MiB")
    # noFlush
    tag = "noflush_8m"; L = 8 * MIB
    r = [kv(l) for l in lines if l.startswith("RESULT ") and f" {tag} " in l]
    fl = [kv(l) for l in lines if l.startswith("FLUSH ") and f" {tag} " in l]
    fin = [kv(l) for l in lines if l.startswith("FINAL ") and f" {tag} " in l]
    polls = [kv(l) for l in lines if l.startswith("POLL ") and f" {tag} " in l and "usage=" in l]
    if r and fl and fin:
        r, fl, fin = r[0], fl[0], fin[0]
        ft = float(fl["t"])
        pre = [int(p["usage"]) for p in polls if float(p["t"]) < ft - 1.0]
        allok &= band("N1", int(r["preAccepted"]) == 32 and int(r["preRejectedAt"]) < 0 and (max(pre) if pre else 0) < MIB,
                      f"preAccepted={r['preAccepted']} preRejectedAt={r['preRejectedAt']} maxPollUsageBeforeFlush={max(pre) if pre else '-'} npolls={len(pre)}")
        post = [int(p["usage"]) for p in polls if float(p["t"]) >= ft]
        pa = int(r["postAccepted"])
        mx = max(post) if post else -1
        allok &= band("N2", 32 * MIB <= mx <= 1.03 * 32 * MIB + pa * MIB * 1.03, f"maxPollUsageAfterFlush={mx} postAccepted={pa} hfileAfterFlush={fl['hfile']}")
        allok &= band("N3", int(r["postRejectedAt"]) > 0, f"postRejectedAt={r['postRejectedAt']} postFirstRejT={r['postFirstRejT']} flushT={fl['t']}")
        allok &= band("N4", int(fin["hfile"]) >= 32 * MIB, f"hfileFinal={fin['hfile']} 4L={32 * MIB} usageFinal={fin['usage']}")
        if r["postFirstRejT"] != "-":
            print(f"REC noflush flush->firstRej={float(r['postFirstRejT']) - ft:.3f} s")
    else:
        allok &= band("N*", False, "missing noflush lines")
    # control
    r = [kv(l) for l in lines if l.startswith("RESULT ") and " ctl " in l]
    fin = [kv(l) for l in lines if l.startswith("FINAL ") and " ctl " in l]
    if r and fin:
        allok &= band("C1", int(r[0]["accepted"]) == 32 and int(r[0]["rejectedAt"]) < 0, f"accepted={r[0]['accepted']} rejectedAt={r[0]['rejectedAt']}")
        h = int(fin[0]["hfile"])
        allok &= band("C2", 32 * MIB <= h <= 1.03 * 32 * MIB, f"hfile={h} ({h / MIB:.3f} MiB)")
    else:
        allok &= band("C*", False, "missing ctl lines")
    # bulk load
    bl = [l for l in lines if l.startswith("BULK ")]
    def res(x):
        m = [l for l in bl if f" {x} " in l and "result=" in l]
        return m[0] if m else ""
    def after(x):
        m = [kv(l) for l in bl if f" {x} " in l and " after " in l]
        return int(m[0]["hfile"]) if m else -1
    a, b, c = res("A"), res("B"), res("C")
    allok &= band("BL1", "result=loaded" in a, a[:160])
    allok &= band("BL2", "result=failed quota=true" in b and after("B") == after("A"), f"{b[:220]} hfileAfterA={after('A')} hfileAfterB={after('B')}")
    allok &= band("BL3", "result=loaded" in c and after("C") > after("B"), f"{c[:160]} hfileAfterC={after('C')}")
    hf = [l for l in lines if l.startswith("HFILES ")]
    rs = [l for l in lines if l.startswith("RSSNAP ")]
    print("REC", hf[:1], rs)
    print("UNIT ALL BANDS", "PASS" if allok else "FAIL")


def parse_read(log, T):
    for l in open(log):
        if f"READ final {T} " in l:
            return kv(l)
    return None


def cluster(od):
    log = os.path.join(od, "cluster-run-run.log")
    allok = True
    overs = {}
    master = ""
    for f in ("master-5s.log.full", "master-default.log.full"):
        p = os.path.join(od, f)
        if os.path.exists(p):
            master = open(p, errors="replace").read()
    def check(T, L, maxmb, quota=True, bound=48 * MIB, ids=("K1", "K2", "K3", "K4", "K5", "K6")):
        nonlocal allok
        w = open(os.path.join(od, f"w-{T}.log")).read() if os.path.exists(os.path.join(od, f"w-{T}.log")) else ""
        rd = parse_read(log, T)
        if rd is None:
            allok &= band(f"{T}", False, "no READ line")
            return None
        H = int(rd["H"]); du = int(rd["du_table"])
        if not quota:
            m = re.search(r"DONE accepted_mb=(\d+)", w)
            allok &= band("KC1", m is not None and int(m.group(1)) == maxmb and not re.search(r"REJECTED at batch \d+", w),
                      f"{m.group(0) if m else '-'} rejectedLine={bool(re.search(r'REJECTED at batch [0-9]+', w))}")  # post-run parse fix: the shell echoes the script source, which contains the word REJECTED
            allok &= band("KC2", maxmb * MIB <= H <= 1.03 * maxmb * MIB, f"H={H} ({H / MIB:.3f} MiB)")
            return H
        rej = re.search(r"REJECTED at batch (\d+): (.*)", w)
        allok &= band(f"{ids[0]} {T}", rej is not None and "Puts are disallowed due to a space quota" in rej.group(2), f"{rej.group(0)[:200] if rej else 'no REJECTED'}")
        allok &= band(f"{ids[1]} {T}", L < H <= L + bound, f"H={H} L={L} overshoot={H - L} ({(H - L) / MIB:.3f} MiB) bound={bound / MIB:.0f} MiB")
        if "K3" in ids:
            allok &= band(f"K3 {T}", H <= du <= 1.01 * H, f"du={du} H={H} ratio={du / H:.5f} crc={rd['crc']}")
        jl = [l for l in open(log) if f"JMX final {T} " in l]
        ju = None
        if jl:
            # A9: the tag is "tag.tableSpaceQuotaOverview" = "[{table=T, usage=N, limit=M}]" (not JSON)
            m = re.search(r'table=(?:default:)?' + re.escape(T) + r', usage=(\d+)', jl[0])
            ju = int(m.group(1)) if m else None
        so = open(os.path.join(od, f"shell-final-{T}.out")).read() if os.path.exists(os.path.join(od, f"shell-final-{T}.out")) else ""
        sm = re.search(r"^\s*" + re.escape(T) + r"\s+(\d+)\s+(\d+)\s+(\w+)", so, re.M)
        su = int(sm.group(1)) if sm else None
        if "K4" in ids:
            allok &= band(f"K4 {T}", ju is not None and su is not None and abs(ju - H) <= 0.02 * H and abs(su - H) <= 0.02 * H,
                          f"jmxUsage={ju} shellUsage={su} H={H}")
        else:
            print(f"REC {T} jmxUsage={ju} shellUsage={su} H={H}")
        put_rej = "Puts are disallowed due to a space quota" in so
        allok &= band(f"{ids[4] if len(ids) > 4 else 'K5'} {T}", put_rej, "post-run put rejected" if put_rej else "post-run put NOT rejected")
        if "K6" in ids:
            # Master decision: TRACE "Processing default:T with current=..., target=SpaceQuotaSnapshot[policy=...inViolation=true..., use=X/Y]"
            mv = [l for l in master.splitlines() if "moved into violation" in l and T in l]
            last_using = None
            bad = []
            first_true = None
            n = 0
            for l in master.splitlines():
                if "region space use reports" in l:
                    last_using = l
                elif "Processing " + T + " with current=" in l and "target=" in l:
                    tgt = l.split("target=")[1]
                    inv = "inViolation=true" in tgt
                    m = re.search(r"NAME => '" + re.escape(T) + r",[^}]*\}=(\d+)", last_using or "")
                    ssum = int(m.group(1)) if m else None
                    n += 1
                    if ssum is None or (inv and not ssum > L) or (not inv and ssum > L):
                        bad.append((l[:160], ssum))
                    if inv and first_true is None:
                        first_true = (l[:260], ssum)
            print(f"REC K6 {T} movedIntoViolation={mv[0][:200] if mv else '-'}")
            print(f"REC K6 {T} firstTargetInViolation={first_true} chores={n} inconsistent={len(bad)} {bad[:2]}")
            allok &= band(f"K6 {T}", bool(mv) and first_true is not None and first_true[1] is not None and first_true[1] > L and not bad,
                          f"first violating chore sum={first_true[1] if first_true else '-'} L={L} chores={n} inconsistent={len(bad)}")
        return H

    o = {}
    for T, lm, mx in (("qcap_64m", 64, 192), ("qcap_256m", 256, 768), ("qcap_1g", 1024, 3072)):
        H = check(T, lm * MIB, mx)
        if H is not None:
            o[T] = H - lm * MIB
    check("qctl", None, 768, quota=False)
    Ht = check("qtime_256m", 256 * MIB, 1024, bound=400 * MIB, ids=("KT1", "KT3", "-", "-", "KT4"))
    if Ht is not None and "qcap_256m" in o:
        allok &= band("KT2", Ht - 256 * MIB > o["qcap_256m"], f"overshoot default={(Ht - 256 * MIB) / MIB:.3f} MiB vs 5s={o['qcap_256m'] / MIB:.3f} MiB")
    print("REC overshoots MiB", {k: round(v / MIB, 3) for k, v in o.items()})
    print("CLUSTER ALL BANDS", "PASS" if allok else "FAIL")


if __name__ == "__main__":
    {"unit": unit, "cluster": cluster}[sys.argv[1]](sys.argv[2])
