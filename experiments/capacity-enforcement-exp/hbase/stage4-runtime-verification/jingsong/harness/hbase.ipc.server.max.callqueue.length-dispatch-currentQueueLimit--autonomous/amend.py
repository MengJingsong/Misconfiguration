#!/usr/bin/env python3
"""Stage-4 o52: write the audit amendments A1-A6 (2026-12-08) into a copy of the case file as filed.
Usage: amend.py <case-as-filed.md> <case-amended.md>. Each amendment is inserted next to the text it changes (just
before the named anchor line)."""
import sys

RUN = "/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-run1"

A1 = """> **Stage-4 amendment A1 (2026-12-08, runbook; B2a).** Build and run as follows instead of the build and `-DargLine`
> lines above. The source is the per-case copy made by `copy-source.sh pc75:%s/src` (never the shared
> tree). There is **no** `mvn install` (it would overwrite the node's shared `~/.m2` 2.6.7 artifacts, which already hold
> its full build). The test file (name, package and JUnit 5 tags as filed) is copied into that copy and run online with
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueLengthCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (harness `unit-run.sh run`), then upstream `TestSimpleRpcScheduler` the same way (the reference test of the case's section A5).
> **No `-DargLine`**: the module's `<argLine>${hbase-surefire.argLine} @{jacocoArgLine}</argLine>` (`pom.xml:785`) would be
> replaced whole; the default `-Xmx${surefire.Xmx}` = `-Xmx2200m -Xms1000m` (`pom.xml:728-743`) holds the largest arm
> (301 x 1 MiB). No GC flag: Parallel GC on JDK 8. The outcome is read from the surefire counts and the printed `O52-`
> lines, not from Maven's exit code. A reduced pre-freeze instrument run (`unit-run.sh instcheck`, environment
> `O52_MODE=instcheck`: D = 60, S = 64 KiB, L in {0, 3, unset, 20}, C at L = 5 x 3 repeats, PH at L = 20) checks the
> probe and `analyze.py` end to end before the freeze; it is not a reading of the claim.

""" % RUN

A2 = """> **Stage-4 amendment A2 (2026-12-08, instruments and procedure; B2b-B2e).** One ordered JUnit 5 `@Test` (JUnit 5 does
> not fix method order), harness `TestCallQueueLengthCap.java`, arms in this order: W (discarded warm-up: the U arm at
> L = 10), U at L = 0, 5, unset, 50, 100, 200, 300, C, O, DC, DCU, PH. Changes to the filed design:
> - **Tasks.** As filed, each task is a `CallRunner` subclass with `rpcServer = null` holding `final byte[] payload =
>   new byte[S]` (S = 1 MiB), whose `run()` waits on the release latch. Its `RpcCall` is a `java.lang.reflect.Proxy`
>   stub, not `mock(ServerCall.class)`, and the `PriorityFunction` is an anonymous class returning `NORMAL_QOS`, not a
>   Mockito mock: Mockito keeps every invocation's arguments reachable (lesson of order 2). The stub returns the filed
>   `mutate` header from `getHeader()`, S from `getSize()` and `Optional.empty()` from `getRequestUser()`
>   (`SimpleRpcScheduler.java:217-219` dereferences it). The test keeps no reference to accepted tasks (only the
>   scheduler does) and drops rejected tasks at once.
> - **Held handler, deterministic.** After `scheduler.start()` the arm waits until the single handler is parked on the
>   fast-path stack, dispatches task 1 (fast-path hand-over, `FastPathBalancedQueueRpcExecutor.java:70-71`), waits until
>   that task has started (the handler is then blocked in it), then dispatches tasks 2..400 from the one test thread.
>   After the readings the latch is released, the arm waits until every accepted task ran, and the scheduler is stopped.
> - **Readings per U arm:** accepted, rejected, index of the first refusal, accepts after a refusal, the executor's
>   `currentQueueLimit` / `queueHardLimit` / queue capacity / handler count / name (fields of `callExecutor`, read by
>   reflection; the `Instantiated ...` log line is in the surefire output), `getGeneralQueueLength()`, the filed queued
>   bytes (sum of `CallQueueInfo.getCallMethodSize("Call Queue", m)`), and the **live-heap histogram** `Total` of the test
>   JVM (`jcmd <pid> GC.class_histogram`, after `System.runFinalization()` + `System.gc()` twice) before the dispatch loop
>   and after it, instead of `MemoryMXBean.getUsed()` (TLAB-granular, orders 16 and 26). Every baseline is taken after the
>   discarded warm-up arm W (orders 7 and 26).
> - **C (concurrent variant):** at L = 50 the handler is held by one task first, then 8 threads each dispatch 100 tasks
>   (S = 0) after a `CyclicBarrier`; 20 repeats, a fresh scheduler each.
> - **O (online sub-case):** at L = 100: offer 150 (1 + 149) -> O1; `conf.setInt(key, 20)` +
>   `scheduler.onConfigurationChange(conf)`, offer 50 more -> O2; release, wait until the queue is empty and the handler
>   is idle, hold it with a new latch, offer 150 -> O3; `setInt(key, 400)` + `onConfigurationChange`, offer 50 -> O4.
>   The `Requested soft limit` WARN lines are taken from the surefire output.
> - **Controls (B2h).** DC: latch released before the arm (the handler never blocks), L = 100, 400 x 1 MiB **paced**
>   (each dispatch waits until the previous task ran), heap histogram before/after; an unpaced loop can outrun one free
>   handler and overflow the queue (order 43), so the unpaced DCU is recorded only. PH: the U arm at L = 100 with
>   S = 512 KiB.
> - Readings are printed as one `O52-...` line each and judged by `analyze.py unit` (A3), not by assertions.

"""

A3 = """> **Stage-4 amendment A3 (2026-12-08, prediction and readings; B2f, B2g, B2h). Frozen unit bands** (D = 400,
> S = 1 MiB = 1,048,576 B; one `byte[1048576]` is 1,048,592 B in a histogram; L_eff = 10 for unset):
> - **Retained copies counted from source.** Each accepted task holds its payload once (the task's own field; the queue
>   or the blocked handler references the task); the stub holds no payload; rejected tasks are unreferenced after
>   `dispatch` returns. So held payload = (L + 1) x S (L queued + 1 with the handler). Per-task objects (task, Proxy,
>   handler lambda, queue node) are about 150 B (0.05 MiB at 301 tasks). Allowance -2 MiB / +4 MiB on the histogram
>   (exact bytes; allowance for class loading, handler threads and their `MonitoredRPCHandler` status objects; the
>   pre-freeze instrument run read +1 KB per arm after its warm-up).
> - **U arms:** accepted = L + 1 (0 at L = 0), rejected = 400 - accepted, `getGeneralQueueLength()` = L (also after the
>   second histogram), first refusal at L + 2 (1 at L = 0), no accept after a refusal, queued bytes = L x S exactly;
>   executor `default.FPBQ.Fifo`, 1 queue, 1 handler, `currentQueueLimit` = L_eff, `queueHardLimit` = capacity =
>   max(L_eff, 250) (300 at L = 300, so 301 accepted there); heap delta in [accepted x 1,048,592 - 2 MiB,
>   accepted x 1,048,592 + 4 MiB]. The filed "≈ (L + 1) ± 3..15 MiB" column is replaced by this band.
> - **C:** in each of 20 repeats the 8 threads together are accepted exactly `getGeneralQueueLength()` tasks, a value in
>   [50, 57] (filed), accepted + rejected = 800.
> - **O:** O1 accepted 101, queue 100, limit 100; O2 accepted 0, queue 100 (no eviction), limit 20; O3 queue 0 after the
>   drain, accepted 21, queue 20; O4 accepted 0, queue 20, limit 20; exactly one WARN, `Requested soft limit 400 exceeds
>   queue hard limit/capacity 250`.
> - **Controls:** DC accepted 400, rejected 0, ran 400, queue 0 at the end, heap delta in [-2, +4] MiB. PH accepted 101,
>   queue 100, queued bytes 100 x 524,288, heap delta in [101 x 524,304 - 2 MiB, + 4 MiB], and PH / U(L = 100) heap ratio
>   in [0.45, 0.55].
> - **Verdict mapping (`analyze.py unit`).** Setup or validity miss (surefire failures in either class, a missing arm, a
>   wrong executor name/queue/handler count) -> **Not confirmed**. A queue above the limit the executor itself reports, an
>   accept after a refusal, a C queue above 57, or a task admitted after the online lowering to 20 (O2/O3) -> **Refuted**
>   (B2g row 2). A heap delta below half of the held payload while tasks are held -> **Not confirmed** (the payload is a
>   test field, so a flat heap is an instrument failure; replaces the filed row "memory claim wrong for this path"). Any
>   other miss (an exact count, the derived default other than 10 (B2g row 3), 300 not accepting 301 (row 4), O4 or the
>   WARN (row 5), a heap band, a control) -> **Partial** (does not settle). All met -> **Confirmed — caps** (B2g row 1).
>   Recorded only: W, DCU, the `[B` deltas.

"""

A4 = """> **Stage-4 amendment A4 (2026-12-08, runbook; B3a, B3b).** Instead of the build and start lines above (harness
> `cluster-run.sh`):
> - **Distribution.** A copy of the node's built 2.6.7 distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (the
>   `install` + `assembly:single` build of B3a, made once per node on 2026-12-07 with `-Dhadoop.profile=3.0`) into
>   `%s/cluster/hbase`; no `mvn clean install` from the case copy (it would overwrite the shared `~/.m2`).
> - **Daemons.** `hbase-daemon.sh --config <dir> start zookeeper|master|regionserver` (`start-hbase.sh` sshes to
>   localhost, which fails on these nodes); stop with `hbase master stop --shutDownCluster`, then the ZooKeeper daemon,
>   waiting for each JVM pid. Two conf dirs: `conf-master` (ZooKeeper + master, `HBASE_HEAPSIZE=1g`, G1) and `conf-rs`
>   (the filed B3a keys: `hbase.regionserver.handler.count=10`, `hbase.rpc.server.impl=...SimpleRpcServer`,
>   `hbase.server.allocator.pool.enabled=false`, `hbase.ipc.server.max.callqueue.size`, L), so the master keeps its own
>   defaults. Both confs and the data dirs (`rootdir`, `wal.dir`, `tmp.dir`, ZooKeeper `dataDir`) are under the run folder
>   and are rewritten at every start. RS: `HBASE_OPTS="-XX:+UseG1GC"` set explicitly (`bin/hbase` adds CMS on JDK 8 when
>   it is unset), `HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC -XX:NativeMemoryTracking=summary"` as filed, plus a
>   GC log.
> - **Gate instead of the 1-s sleep.** The coprocessor is `SlowPutGate` (harness `cq/SlowPutGate.java`): `prePut` waits
>   while a gate file is absent (closed), then calls `c.bypass()` as the filed `SleepObserver` does (no memstore or WAL
>   growth). Reason: with a 1-s sleep the 10 handlers turn the queue over 10 calls per second, so neither the plateau nor
>   the moment of a histogram is fixed, and the client's retries hide each rejection; with the gate closed all 10
>   handlers stay busy and the queue stays exactly at its plateau for the whole window. Compiled against
>   `hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client one) and put on the daemons'
>   `HBASE_CLASSPATH`. Table `cq`, family `f`, `DisabledRegionSplitPolicy`, coprocessor attribute
>   `|SlowPutGate|1001|gate.file=<run folder>/cluster/gate` (created once by `cluster-run.sh setup`).
> - **Starts** (one fresh RegionServer each): L10, L50, U100 (key unset: derived 10 x 10 = 100), L200 as filed; PC
>   (L = 200, `max.callqueue.size` = 52,428,800 as filed); SC (L unset, values 512 KiB: the filed second control). The
>   byte cap is 4 GiB (4,294,967,296) in every start but PC, as filed. The online run is on U100, the race sub-run and the
>   drain control on L10 (A6). The optional 50-thread and Netty variants are not run.

""" % RUN

A5 = """> **Stage-4 amendment A5 (2026-12-08, workload and instruments; B3c, B3d).**
> - **Driver instead of PE.** `CqFlood` (harness `cq/CqFlood.java`, the order-43 driver): one `AsyncConnection`
>   (`hbase.client.retries.number=0`, RPC and operation timeout 600 s), region location fetched once, then N = 400 puts
>   of one 1 MiB value (rows `<prefix>%%05d`, family `f`) issued without waiting: the filed 400 outstanding 1 MiB
>   mutates. With retries 0 every rejection is one client failure, classified as `tooBig` (count check, "too many items
>   queued ?"), `tooBig_bytes` ("max.callqueue.size too small?"), `dropped` or `other`; a counter line `CQ HOLD` every
>   5 s. PE is not used: its retries (15 with back-off) hide the rejections and can fail the run before a plateau, and
>   `hbase pe` would recreate the table. One connection means one SimpleRpcServer reader dispatches, so the main plateau
>   has no race overshoot; the race sub-run uses 8 connections.
> - **Warm-up** with the gate open at every start, sequential: 20 x 1 KiB and 2 x 1 MiB puts, all must succeed.
> - **JMX** `Hadoop:service=HBase,name=RegionServer,sub=IPC` and `sub=Server` sampled every 1 s (`jmxread.py`; values
>   are cached about 10 s, so windows start at t0 + 20 or 30 s); a sample whose read failed (all fields `NA`) is dropped.
> - **Memory instrument.** ΔM = Δ(live-histogram `[B` bytes) + Δ(NMT `Internal` committed), from B0 (gate open, idle,
>   just before the gate closes) to P (t0 + 30 s); `jcmd GC.run` twice, then `GC.class_histogram` (full GC) and
>   `VM.native_memory summary`. `[B` is the filed instrument and is immune to the RegionServer report, which renders
>   each running call's request as text (`char[]`) every 3 s (order 44); NMT `Internal` adds any direct buffer. Histogram
>   `Total`, `[C`, VmRSS and the P2 reading (t0 + 90 s) are recorded only.

"""

A6 = """> **Stage-4 amendment A6 (2026-12-08, procedure, prediction, readings and controls; B3e-B3h). Frozen cluster bands.**
> S = 1 MiB (SC: 512 KiB); H = 10 handlers; t0 = flood start; s = one request frame = S + about 140 B.
> - **Procedure per start** (`cluster-run.sh cluster <start>`): write confs, start, wait for 3 regions, validity
>   readings (RS log `Instantiated default.FPBQ.Fifo ... numCallQueues=1, maxQueueLength=<L>, handlerCount=10`,
>   `Creating org.apache.hadoop.hbase.ipc.SimpleRpcServer`, `/conf` keys, RS command line), warm-up, 15 s, sampler on.
>   **main**: MEM B0, close the gate, flood 400 x S (1 connection, hold 120 s), MEM P at t0 + 30, P2 at t0 + 90, open the
>   gate at t0 + 120, wait for the driver and an empty queue. **race** (L10): the same with 8 connections, hold 60 s.
>   **online** (U100): edit `conf-rs` to L = 20, `update_config '<server>'` with the gate open and the queue empty (an
>   admin RPC would otherwise wait in the same queue, order 41), 15 s, flood 400 x S hold 60 s; then L = 400 the same way.
>   **drain** (L10): gate open, 400 x S with at most 10 in flight; then the same unpaced (drainU, recorded only).
> - **Retained copies counted from source.** Per admitted call (L queued + H running) one heap request frame of exactly
>   its length (SimpleRpcServer with the pool off: `SimpleServerRpcConnection.java:356-359`, `ByteBuffAllocator.java:162-199`;
>   a single put carries its value inside the protobuf, which aliases the frame, `ServerRpcConnection.java:400-413`), plus
>   one value copy per running handler (`ProtobufUtil.toPut` copies the value before `prePut`, order 44), and at most
>   4 KiB of non-`[B` objects per call. So ΔM ≈ (L + H) x s + H x S ≈ (L + 20) x S. The filed "≈ L + 10 MiB" misses the H
>   value copies. Allowance -8 MiB / +16 MiB: NMT `Internal` moves in KB but takes whole pooled chunks (a 4 MiB Netty
>   direct chunk on the RegionServer's own client side), and background `[B` (metrics, ZooKeeper, WAL roller) moves by a
>   few MiB.
> - **main bands** (every good 1-s sample in [t0 + 30, t0 + 119)): `numActiveGeneralHandler` = 10 (validity);
>   `numCallsInGeneralQueue` = L exactly and never above L in [t0, t0 + 120); server `callQueueTooBig` rise and client
>   `rejected_tooBig` = 400 - (L + 10), client pending = L + 10, `done_ok` 0, `other` 0, `tooBig_bytes` 0; `queueSize` in
>   [(L + 10) x S, (L + 10) x (S + 1024)]; ΔM in [(L + 20) x S - 8 MiB, (L + 20) x S + 16 MiB]: L10 [22, 46], L50 [62, 86],
>   U100 [112, 136], L200 [212, 236] MiB. Slope of ΔM against L (10, 50, 100, 200) in [0.8, 2.2] MiB per unit (filed)
>   with R² ≥ 0.95.
> - **PC** (L = 200, byte cap 52,428,800 B): the byte check admits k = floor(52,428,800 / s) = 49 calls for any
>   s in [S + 1, S + 1024] (`ServerRpcConnection.java:581-591`; `queueSize` counts queued + running), so plateau 39 (filed
>   "≈ 40"), 351 rejected at server and client, every one `tooBig_bytes`; `queueSize` in [49 S, 49 (S + 1024)]; ΔM in
>   [59 S - 8 MiB, 59 S + 16 MiB] = [51, 75] MiB (filed "≈ 50 MiB" misses the copies).
> - **SC** (L unset = 100, S = 512 KiB): plateau 100, 290 rejected, ΔM in [60 - 8, 60 + 16] MiB, and ΔM(SC) / ΔM(U100) in
>   [0.4, 0.6] (filed "≈ 55 MiB").
> - **race** (L10, 8 connections; at most 8 SimpleRpcServer readers dispatch at once, so overshoot <= 7): one constant
>   plateau q in [10, 17] in [t0 + 20, t0 + 59), server and client rejections = 400 - (q + 10).
> - **online** (U100): after L = 20, plateau 20 in [t0 + 20, t0 + 59), 370 rejected; after L = 400, exactly one WARN
>   `Requested soft limit 400 exceeds queue hard limit/capacity 250` and the plateau stays 20; two `Reloading the
>   configuration from disk` lines. (Replaces the filed "drains to <= 20 within 10 s": the gate holds every handler, so
>   the lowering is tested on the refill.)
> - **drain control** (L10): 400 ok, 0 rejected, `numCallsInGeneralQueue` <= 10 throughout.
> - **Verdict mapping (`analyze.py cluster`).** A validity miss (config line, SimpleRpcServer, pool off, command line,
>   warm-up, handlers held, reload lines, readings present) or a main plateau below L (B3g row 4, limit never reached)
>   -> **Not confirmed**. A main plateau above L + 9, a race plateau above 19, an online-20 plateau above 20 (B3g rows 3,
>   5) or a slope below 0.4 MiB per unit (memory flat, row 2) -> **Refuted**. A PC miss -> **Not confirmed** (row 6,
>   instrument). Any other miss (exact counts, `queueSize`, a ΔM band, the slope band, SC, drain, the WARN, online 400)
>   -> **Partial** (does not settle). All met -> **Confirmed — caps** (row 1). Recorded only: P2, `Total`, `[C`, VmRSS,
>   NMT total, `memStoreSize`, race and online ΔM, drainU, `bbaPoolAlloc`.

"""

INSERTS = [
    ("**B2b. Knobs.**", A1),
    ("**B2f. Predictions**", A2),
    ("### B3. Cluster tier", A3),
    ("**B3c. Workload.**", A4),
    ("**B3e. Procedure.**", A5),
    ("**B4. Risks and cleanup.**", A6),
]


def main():
    src, dst = sys.argv[1], sys.argv[2]
    lines = open(src).read().split("\n")
    out = []
    used = set()
    for l in lines:
        for anchor, text in INSERTS:
            if l.startswith(anchor) and anchor not in used:
                out.extend(text.rstrip("\n").split("\n"))
                out.append("")
                used.add(anchor)
        out.append(l)
    missing = [a for a, _ in INSERTS if a not in used]
    if missing:
        sys.exit("anchors not found: %s" % missing)
    open(dst, "w").write("\n".join(out))


if __name__ == "__main__":
    main()
