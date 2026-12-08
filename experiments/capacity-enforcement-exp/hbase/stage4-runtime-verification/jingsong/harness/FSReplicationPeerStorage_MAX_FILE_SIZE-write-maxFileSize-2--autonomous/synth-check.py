#!/usr/bin/env python3
"""Known-answer test of check-unit.py and check-cluster.py (A10), run before the freeze.
Writes synthetic readings that follow the frozen predictions exactly (-> expect Confirmed — caps, G held) and
variants that must give Refuted / Not confirmed / Partial. Formats copied from the real rows/readings of the
instrument-check arm X and the test classes. Usage: synth-check.py <harness-dir> <scratch-dir>"""
import os
import subprocess
import sys

HD, SD = sys.argv[1], sys.argv[2]
os.makedirs(SD, exist_ok=True)


def vl(v):
    n = 1
    while v >= 0x80:
        v >>= 7
        n += 1
    return n


def unit_rows(variant):
    rf = ["RF-ENV\tmaxHeap=2051014656\tgc=PS Scavenge;PS MarkSweep;\tfs=org.apache.hadoop.fs.LocalFileSystem\tnow=1796721450995\ttsVarint=6\tjava=1.8.0_514\tbase=/x"]
    stat = []
    for L, o in ((1024, 10), (1048576, 11), (16777216, 12)):
        for n, lab in ((L // 2, "L/2"), (L - o, "L-o"), (L - o + 1, "L-o+1"), (L, "L"), (L + 1, "L+1"), (2 * L, "2L")):
            on = 8 + vl(n)
            if n > L and not (variant == "ref" and L == 1024 and lab == "L+1"):
                rf.append(f"RF\tL={L}\tn={n}\tlabel={lab}\tfirstRead=null\twrite=IOException:Data size {n} is greater than max allowed size {L}\tnFiles=0\tmaxFile=-1\tprotoLen=-1\tfiles=\traw=\tread=null")
                continue
            size = n + 8 + on
            if variant == "partial" and L == 1048576 and lab == "L/2":
                size += 1
            rd = f"ok len={n}" if n + on <= L else f"IOException:Invalid file length {n + on}, either less than 0 or greater then max allowed size {L}"
            rf.append(f"RF\tL={L}\tn={n}\tlabel={lab}\tfirstRead=null\twrite=ok\tnFiles=1\tmaxFile={size}\tprotoLen={size - 8}\tfiles=f-0={size}\traw=.f-0.crc=12,f-0={size}\tread={rd}")
            stat.append(f"STAT hbase-client/target/test-data/u/rotate-cap-probe/rf-{L}-{n}/f-0 {size}")
    rf.append("RF-DONE")
    v = {1: 1048511, 2: 16776126, 3: 16778174, 4: 33554365, 5: 16777144}
    tg = {1: 1048576, 2: 16776192, 3: 16778240, 4: 33554432, 5: 16777210}
    fsz = {1: 1048595, 2: 16776212, 5: 16777230}
    pe = ["PEER-ENV\tmaxHeap=2051014656\tfs=org.apache.hadoop.fs.LocalFileSystem\troot=/x"]
    for i, lab in zip(range(1, 6), ("S1", "S2", "S3", "S4", "S5")):
        if i in fsz:
            pe.append(f"PEER\top=add\tid={i}\tlabel={lab}\ttarget={tg[i]}\tv={v[i]}\tL={tg[i]}\tresult=ok\trotateFiles=1\tmaxRotate={fsz[i]}\tprotoLen={fsz[i] - 8}\tfiles=disabled=0,peer_config-0={fsz[i]}\traw=.disabled.crc=8,disabled=0")
            stat.append(f"STAT hbase-replication/target/test-data/u/cap/peers/{i}/peer_config-0 {fsz[i]}")
        else:
            pe.append(f"PEER\top=add\tid={i}\tlabel={lab}\ttarget={tg[i]}\tv={v[i]}\tL={tg[i]}\tresult=ReplicationException:Could not add peer with id={i}, peerConfig=>x <- IOException:Data size {tg[i]} is greater than max allowed size 16777216 <- \trotateFiles=0\tmaxRotate=-1\tprotoLen=-1\tfiles=disabled=0\traw=.disabled.crc=8,disabled=0")
    pe.append("PEER\top=update\tid=1\tlabel=S3\ttarget=16778240\tv=16778174\tL=16778240\tresult=ReplicationException:There was a problem trying to save changes to the replication peer 1 <- IOException:Data size 16778240 is greater than max allowed size 16777216 <- \trotateFiles=1\tmaxRotate=1048595\tprotoLen=1048587\tfiles=disabled=0,peer_config-0=1048595\traw=")
    pe.append("PEER\top=list\tresult=ReplicationException:Cannot get the list of peers <- IOException:Invalid file length 16777222, either less than 0 or greater then max allowed size 16777216 <- ")
    pe.append(f"PEER\top=get\tid=1\tresult=ok padLen={v[1]} L=1048576\trotateFiles=1")
    pe.append(f"PEER\top=get\tid=2\tresult=ok padLen={v[2]} L=16776192\trotateFiles=1")
    pe.append("PEER\top=get\tid=3\tresult=ReplicationException:Replication peer config data shouldn't be empty, peerId=3 <- ")
    pe.append("PEER\top=get\tid=4\tresult=ReplicationException:Replication peer config data shouldn't be empty, peerId=4 <- ")
    pe.append("PEER\top=get\tid=5\tresult=ReplicationException:Error getting configuration for peer with id=5 <- IOException:Invalid file length 16777222, either less than 0 or greater then max allowed size 16777216 <- ")
    pe.append("PEER-DONE")
    if variant == "ref":
        rf.insert(14, "RF\tL=1024\tn=1025\tlabel=L+1\tfirstRead=null\twrite=ok\tnFiles=1\tmaxFile=1043\tprotoLen=1035\tfiles=f-0=1043\traw=\tread=x")
    d = os.path.join(SD, "unit-" + variant)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "rows-TestRotateFileCapProbe.txt"), "w").write("\n".join(rf) + "\n")
    open(os.path.join(d, "rows-TestFSPeerStorageCapProbe.txt"), "w").write("\n".join(pe) + "\n")
    open(os.path.join(d, "stat-rotate.txt"), "w").write("\n".join(sorted(stat)) + "\n")
    for cls in ("TestRotateFileCapProbe", "TestFSPeerStorageCapProbe"):
        pkg = "util" if "Rotate" in cls else "replication"
        open(os.path.join(d, f"mvn-{cls}.log"), "w").write(
            f"[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 3.1 s - in org.apache.hadoop.hbase.{pkg}.{cls}\n")
    return d


def cl_readings(variant):
    def snap(lab, files, alive="yes"):
        pn = sum(files.values()) if files is not None else "absent"
        mx = max([v for k, v in files.items() if "peer_config" in k], default=None) if files else None
        fl = ",".join(f"{k}={v}" for k, v in files.items()) + "," if files else ("absent" if files is None else "")
        return f"SNAP\t{lab}\t00:00:00\tpeersNoCrc={pn}\tpeersCrc=0\tmaxRotate={mx if mx is not None else ''}\tduPeers=1\tMasterDataDu=1\tMasterDataFiles=1\tmasterLog=1\tmasterAlive={alive}\tfiles={fl}"

    def client(k, mode, i, t, res):
        return [f"CLIENT\t{k}\tPAD\tid={i}\ttarget={t}\tv=1\tL={t}\tpredFile=0\tclusterKey=localhost:22181:/hbase-dummy-peer",
                f"CLIENT\t{k}\tRESULT\tmode={mode}\tid={i}\ttarget={t}\tms=1\t{res}"]

    def G(lab, kind, key, cap, n):
        return f"G\t{lab}\t{kind}\t{key}\t{cap}\t{n}"
    TO = "TIMEOUT java.util.concurrent.TimeoutException: The procedure 13 is still running <- "
    a = ["INIT\tstart\tok\t18s\tpid=1", "FLAGS\t-Xmx2g -XX:+UseConcMarkSweepGC ", snap("base", None)]
    f1 = {"1/disabled": 0, "1/peer_config-0": 1048595}
    f2 = {"2/disabled": 0, "2/peer_config-0": 16776212}
    a += client("add-1", "add", 1, 1048576, "OK") + [snap("A-1-post", dict(f1))]
    a += client("add-2", "add", 2, 16776192, "OK") + [snap("A-2-post", {**f1, **f2})]
    a += ["LIST\tA\tLISTPEER\tid=1\tenabled=false\tpadLen=1\tL=1048576", "LIST\tA\tLISTPEER\tid=2\tenabled=false\tpadLen=1\tL=16776192"]
    f3 = {"3/disabled": 0}
    f4 = {"4/disabled": 0}
    if variant == "ref":
        f4 = {"4/disabled": 0, "4/peer_config-0": 33554452}
    a += client("add-3", "add", 3, 16778240, TO) + [snap("B-3-post", {**f1, **f2, **f3})]
    a += [G("B-3-post", "datasize", "16778240", "16777216", 3), G("B-3-post", "storagefail", "AddPeerProcedure", "3", 3), G("B-3-post", "precheckfail", "-", "-", 0)]
    a += client("add-4", "add", 4, 33554432, TO) + [snap("B-4-post", {**f1, **f2, **f3, **f4})]
    a += [G("B-4-post", "datasize", "16778240", "16777216", 6), G("B-4-post", "datasize", "33554432", "16777216", 3), G("B-4-post", "storagefail", "AddPeerProcedure", "4", 3)]
    a += [snap("B-post120", {**f1, **f2, **f3, **f4})]
    a += [G("B-post120", "datasize", "16778240", "16777216", 10), G("B-post120", "datasize", "33554432", "16777216", 7),
          G("B-post120", "storagefail", "AddPeerProcedure", "3", 10), G("B-post120", "storagefail", "AddPeerProcedure", "4", 7), G("B-post120", "precheckfail", "-", "-", 0)]
    a += ["PROCS\tB\tPROC\tpid=9\tparent=-\tclass=AddPeerProcedure\tstate=SUCCESS", "PROCS\tB\tPROC\tpid=11\tparent=-\tclass=AddPeerProcedure\tstate=SUCCESS",
          "PROCS\tB\tPROC\tpid=13\tparent=-\tclass=AddPeerProcedure\tstate=WAITING_TIMEOUT", "PROCS\tB\tPROC\tpid=15\tparent=-\tclass=AddPeerProcedure\tstate=WAITING_TIMEOUT"]
    a += ["LIST\tB\tLISTPEER\tid=1\tenabled=false\tpadLen=1\tL=1048576", "LIST\tB\tLISTPEER\tid=2\tenabled=false\tpadLen=1\tL=16776192"]
    a += client("update-1", "update", 1, 16778240, TO) + [snap("C-post", {**f1, **f2, **f3, **f4})]
    a += [G("C-post", "storagefail", "UpdatePeerConfigProcedure", "1", 6), G("C-post", "datasize", "16778240", "16777216", 20)]
    a += ["PROCS\tC\tPROC\tpid=17\tparent=-\tclass=UpdatePeerConfigProcedure\tstate=WAITING_TIMEOUT"]
    a += ["LIST\tC\tLISTPEER\tid=1\tenabled=false\tpadLen=1\tL=1048576", "LIST\tC\tLISTPEER\tid=2\tenabled=false\tpadLen=1\tL=16776192"]
    a += [snap("D-pre", {**f1, **f2, **f3, **f4}), "STOP\tok\t1", snap("D-stopped", {**f1, **f2, **f3, **f4}, "no"), "INIT\tD-restart\tok\t20s\tpid=2"]
    g1 = {"1/disabled": 0, "1/peer_config-1": 1048595}
    g2 = {"2/disabled": 0, "2/peer_config-1": 16776212}
    a += [snap("D-post", {**g1, **g2, **f3, **f4})]
    a += [G("D-post", "storagefail", "AddPeerProcedure", "3", 4), G("D-post", "storagefail", "AddPeerProcedure", "4", 4),
          G("D-post", "storagefail", "UpdatePeerConfigProcedure", "1", 4), G("D-post", "datasize", "16778240", "16777216", 8), G("D-post", "datasize", "33554432", "16777216", 4)]
    a += ["LIST\tD\tLISTPEER\tid=1\tenabled=false\tpadLen=1\tL=1048576", "LIST\tD\tLISTPEER\tid=2\tenabled=false\tpadLen=1\tL=16776192", "STOP\tok\t2"]
    if variant == "notconf":
        a = [x for x in a if not x.startswith("G\tB-3-post\tdatasize")]
    e = ["INIT\tstart\tok\t18s\tpid=3", "FLAGS\t-Xmx2g", snap("base", None)]
    e += client("add-5", "add", 5, 16777210, TO) + [snap("E-post", {"5/disabled": 0, "5/peer_config-0": 16777230})]
    e += [G("E-post", "invalidlen", "16777222", "16777216", 500), G("E-post", "refresh", "5", "ADD_failed", 500)]
    e += ["STOP\tok\t3", snap("E-stopped", {"5/disabled": 0, "5/peer_config-0": 16777230}, "no"), "INIT\tE-restart\tfailed\t15s\tpid=4",
          snap("E-restart", {"5/disabled": 0, "5/peer_config-0": 16777230}), G("E-restart", "listfail", "-", "-", 2), G("E-restart", "initialized", "-", "-", 0), "STOP\tkilled\t4"]
    pa = os.path.join(SD, f"cAD-{variant}.txt")
    pe = os.path.join(SD, f"cE-{variant}.txt")
    open(pa, "w").write("\n".join(a) + "\n")
    open(pe, "w").write("\n".join(e) + "\n")
    return pa, pe


ok = True
for variant, exp in (("good", "Confirmed — caps"), ("ref", "Refuted — does not cap"), ("partial", "Partial")):
    d = unit_rows(variant)
    o = subprocess.run([sys.executable, os.path.join(HD, "check-unit.py"), d], capture_output=True, text=True).stdout
    v = [l for l in o.splitlines() if l.startswith(("VERDICT", "SECONDARY", "SUMMARY"))]
    good = f"VERDICT unit (A5): {exp}" in o and (variant != "good" or "SECONDARY G (mismatch window, A5): held" in o)
    ok &= good
    print(f"unit {variant}: expect {exp}: {'OK' if good else 'WRONG'} | " + " | ".join(v))
    if not good or variant == "good":
        print("\n".join(l for l in o.splitlines() if not l.startswith("PASS"))[:3000])
for variant, exp in (("good", "Confirmed — caps"), ("ref", "Refuted — does not cap"), ("notconf", "Not confirmed")):
    pa, pe = cl_readings(variant)
    o = subprocess.run([sys.executable, os.path.join(HD, "check-cluster.py"), pa, pe], capture_output=True, text=True).stdout
    v = [l for l in o.splitlines() if l.startswith(("VERDICT", "SECONDARY", "SUMMARY"))]
    good = f"VERDICT cluster (A10): {exp}" in o and (variant != "good" or "SECONDARY G (mismatch window, A10): held" in o)
    ok &= good
    print(f"cluster {variant}: expect {exp}: {'OK' if good else 'WRONG'} | " + " | ".join(v))
    if not good:
        print("\n".join(l for l in o.splitlines() if not l.startswith(("PASS", "INFO")))[:3000])
print("KNOWN-ANSWER TEST:", "ALL OK" if ok else "FAILED")
