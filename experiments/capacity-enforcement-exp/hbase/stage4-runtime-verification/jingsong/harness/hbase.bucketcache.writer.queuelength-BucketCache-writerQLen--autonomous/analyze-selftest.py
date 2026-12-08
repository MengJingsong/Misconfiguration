#!/usr/bin/env python3
"""Known-answer check of analyze.py before any reading (lesson of order 15).
Builds synthetic unit and cluster inputs whose verdict is known, runs analyze.py on them and checks the verdict row.
usage: analyze-selftest.py <scratch-dir>"""
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
d = sys.argv[1]
os.makedirs(d, exist_ok=True)
H = 8448


def unit_file(path, break_heap=False, overflow=False):
    L = ["O36|1|ENV|java=1.8|maxHeap=1|gcs=x;|args=[]"]
    for k in ("16", "unset", "1024"):
        c = 64 if k == "unset" else int(k)
        L.append("O36|1|U0|key=%s|queues=3|remainingCapacity=%d,%d,%d" % (k, c, c, c))
    L.append("O36|1|U1|H=%d|serializedLength=8205" % H)
    for t in (1, 3):
        for q in (1, 16, 64, 1024):
            n = 4 * t * q + 100
            ram = t * q + (5 if overflow and q == 64 else 0)
            L.append("O36|1|U1|arm|T=%d|Q=%d|N=%d|queues=%s|qsum=%d|ram=%d|heapSize=%d|failed=%d|blockCount=%d|backingMap=0"
                     % (t, q, n, ",".join([str(q)] * t), t * q, ram, t * q * H, n - t * q, t * q))
    L.append("O36|1|U1|control|T=1|Q=357|N=356|queues=356|qsum=356|ram=356|heapSize=%d|failed=0|blockCount=356|backingMap=0" % (356 * H))
    for q in (16, 64, 1024):
        L.append("O36|1|U2|Q=%d|phase=prestart|queues=%d|qsum=%d|ram=%d|heapSize=%d|failed=0|blockCount=%d|backingMap=0" % (q, q, q, q, q * H, q))
        L.append("O36|1|U2|Q=%d|phase=stalled|entered=true|queues=0|qsum=0|ram=%d|heapSize=%d|failed=0|blockCount=%d|backingMap=0" % (q, q, q * H, q))
        L.append("O36|1|U2|Q=%d|phase=plus3Q|queues=%d|qsum=%d|ram=%d|heapSize=%d|failed=%d|blockCount=%d|backingMap=0" % (q, q, q, 2 * q, 2 * q * H, 2 * q, 2 * q))
        L.append("O36|1|U2|Q=%d|phase=gateopen|queues=0|qsum=0|ram=0|heapSize=0|failed=%d|blockCount=%d|backingMap=%d" % (q, 2 * q, 2 * q, 2 * q))
    L.append("O36|1|U3|T=3|Q=64|producers=8|offers=999|samples=10|maxRam=390|maxRamAfterStart=390|maxQsum=192|allWritersStalled=true|final|queues=64,64,64|qsum=192|ram=387|heapSize=1|failed=900|blockCount=1|backingMap=0")
    for arm, q in (("warmup16", 16), ("Q16", 16), ("Q1024", 1024)):
        n = 12 * q + 100
        dt = 3 * q * 8700 + (40 * (1 << 20) if break_heap and arm == "Q1024" else 0)
        L.append("O36|1|U4|arm=%s|T=3|Q=%d|N=%d|base_total=1|base_rqe=0|base_hfb=0|after_total=%d|after_rqe=%d|after_hfb=%d|after_rqeBytes=1|after_hfbBytes=1|dTotal=%d|queues=%d,%d,%d|qsum=%d|ram=%d|heapSize=1|failed=%d|blockCount=1|backingMap=0"
                 % (arm, q, n, dt + 1, 3 * q, 3 * q, dt, q, q, q, 3 * q, 3 * q, n - 3 * q))
    open(path, "w").write("\n".join(L) + "\n")


def cluster_dir(root, over=False, flat=False):
    hdr = "tag\tt_rel\tepoch\trqe\trqe_bytes\thfb\thfb_bytes\tB_count\tB_bytes\ttotal_count\ttotal_bytes\tfailed\tblockCacheCount\tl2CacheCount\tl2Hit\tl2Miss\tblockCacheSize\thist_secs"
    for q in (16, 64, 1024, 4096):
        for on in (True, False):
            lab = ("A%d" % q) if on else ("C1-%d" % q)
            rd = os.path.join(root, "run-" + lab)
            os.makedirs(rd, exist_ok=True)
            rows = [hdr]
            for k in range(14):
                c = (2 * 3 * q if not flat else 120) if on and k > 0 else (3 if k > 0 else 0)
                if over and on and q == 1024 and k == 7:
                    c = 3 * (2 * q + 1) + 54
                tot = 200 * (1 << 20) + (c * 66500 if on else 0)
                fl = k * 1000 if on else 0
                rows.append("\t".join(map(str, ["S%d" % k, 15 * k if k else -1, 1.0, c, c * 40, c, c * 100, 1, 1, 1, tot, fl, 0, 0, 0, 0, 0, 0.5])))
            open(os.path.join(rd, "samples.tsv"), "w").write("\n".join(rows) + "\n")
            open(os.path.join(rd, "check-writerQLen.txt"), "w").write(
                "x bucket.BucketCache: Started bucket cache; ioengine=offheap, capacity=2 GB, blockSize=64 KB, writerThreadNum=3, writerQLen=%d, persistencePath=null\n" % q)
            open(os.path.join(rd, "check-byteman.txt"), "w").write(
                "RuleTriggerMethodAdapter.injectTriggerPoint : inserting trigger into org.apache.hadoop.hbase.io.hfile.bucket.ByteBufferIOEngine.write(org.apache.hadoop.hbase.nio.ByteBuff,long) void for rule slow\n" if on else "byteman lines in .out: 0\n")
            open(os.path.join(rd, "conf-effective.txt"), "w").write("hbase.server.allocator.pool.enabled = false\n")


def run(args):
    out = subprocess.run([sys.executable, os.path.join(here, "analyze.py")] + args, capture_output=True, text=True).stdout
    return [l for l in out.splitlines() if "VERDICT ROW" in l][0]


cases = []
unit_file(os.path.join(d, "u-good.txt")); cases.append((["unit", os.path.join(d, "u-good.txt")], "Confirmed"))
unit_file(os.path.join(d, "u-heap.txt"), break_heap=True); cases.append((["unit", os.path.join(d, "u-heap.txt")], "Partial"))
unit_file(os.path.join(d, "u-over.txt"), overflow=True); cases.append((["unit", os.path.join(d, "u-over.txt")], "Partial"))
cluster_dir(os.path.join(d, "c-good")); cases.append((["cluster", os.path.join(d, "c-good")], "Confirmed"))
cluster_dir(os.path.join(d, "c-over"), over=True); cases.append((["cluster", os.path.join(d, "c-over")], "Refuted"))
cluster_dir(os.path.join(d, "c-flat"), flat=True); cases.append((["cluster", os.path.join(d, "c-flat")], "Refuted"))
ok = True
for a, exp in cases:
    v = run(a)
    good = exp in v
    ok &= good
    print("%s expected=%-10s got: %s" % ("OK  " if good else "FAIL", exp, v))
print("SELFTEST", "PASS" if ok else "FAIL")
