#!/usr/bin/env python3
"""Stage-4 o43: write the audit amendments A1-A7 (2026-12-08) into a copy of the case file as filed.
Usage: amend.py <case-as-filed.md> <case-amended.md>. Each amendment is inserted next to the text it changes (just
before the named anchor)."""
import sys

RUN = "/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit-run1"

A1 = """> **Stage-4 amendment A1 (2026-12-08, runbook; B2a).** Build and run as follows instead of the lines above. The source is
> the per-case copy made by `copy-source.sh pc99:%s/src` (never the shared tree). There is **no** `mvn install` (it
> would overwrite the node's shared `~/.m2` 2.6.7 artifacts, which already hold its full build). The test file is
> copied into that copy and run online with
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueHardLimit -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (harness `unit-run.sh`), then upstream `TestSimpleRpcScheduler` the same way (B2h reference test). **No `-DargLine`**:
> the module sets `<argLine>${hbase-surefire.argLine} …</argLine>` (`pom.xml:785`), so `-DargLine="-Xmx2g"` would replace
> the whole HBase argLine; the default `-Xmx${surefire.Xmx}` = `-Xmx2200m -Xms1000m` (`pom.xml:728-743`) already gives the
> ≥ 2 GiB the memory arms need (largest hold 400 × 1 MiB). No GC flag: Parallel GC on JDK 8. The outcome is read from the
> surefire counts (Tests run / Failures / Errors) and the printed `O43-` lines, not from Maven's exit code.

""" % RUN

A2 = """> **Stage-4 amendment A2 (2026-12-08, instruments; B2b-B2e).** The test is one ordered JUnit 5 `@Test` (JUnit 5 does not
> fix method order), harness `TestCallQueueHardLimit.java`, with these changes:
> - **Calls.** Each call is a `CallRunner` subclass (`ProbeCall`, same package, `rpcServer = null`, so the constructor adds
>   no call size) whose `RpcCall` is a `java.lang.reflect.Proxy` stub that **holds the payload** `byte[S]` and returns its
>   length from `getSize()`. No Mockito mock: Mockito records every invocation and keeps it reachable (lesson of order 2).
>   Count arms (N, H, R) use S = 0. The test keeps no reference to accepted calls (only the queue does) and drops
>   rejected calls at once.
> - **Executor:** `new BalancedQueueRpcExecutor("default.BQ", 1, "fifo", L, null, conf, null)`, factor 0, not started (as
>   filed). Hard-only: subclass `HardOnlyExecutor` sets `currentQueueLimit = Integer.MAX_VALUE` after `super(...)`. Every
>   arm prints the executor's name, queue count, `currentQueueLimit`, `queueHardLimit`, queue class and capacity
>   (`size() + remainingCapacity()`).
> - **D:** 400 for L ≤ 250, 550 for L = 400 (as filed). Race at L = 400: 16 × 35 = **560** (550 is not divisible by 16);
>   L ≤ 250: 16 × 25 = 400. Each of the 20 race repeats uses a fresh executor.
> - **Heap reading:** `System.runFinalization()` + `System.gc()` twice, then this JVM's `jcmd GC.class_histogram` (JDK 8
>   `jcmd`; live objects after a full GC), `Total` bytes. This replaces `MemoryMXBean…getUsed()` (TLAB- and
>   eden-granular, orders 16/26). H0 is taken after the executor is built and before the first dispatch; H1 after the last.
>   Resolution: exact bytes of live objects.
> - **Discarded warm-up arm W** (the memory arm at L = 10) runs first; every baseline is taken after it. After each memory
>   arm the queue is cleared so the next baseline is clean.
> - **Added arm MH** (memory, hard-only, L = 10): line 62 alone holds the payloads, so the memory capped by the target line
>   itself is measured (filed design measured memory only with both checks on).
> - **Controls are arms of the same test:** payload control P0 = memory arm at L = 400 with S = 0; drain control DR =
>   executor `start(0)` (one consuming handler), L = 10, 400 calls **paced** (each dispatch waits ≤ 1 s until the previous
>   call ran), so the queue never fills; DRU = the same unpaced (recorded only: whether a fast dispatcher can outrun one
>   no-op handler is timing, not the claim).
> - **Readings are printed** as `O43-<arm> key=value …` lines; the frozen bands (A3) are applied by `analyze.py`, not by
>   assertions (an assertion would stop the method at the first miss and lose the later arms).

"""

A3 = """> **Stage-4 amendment A3 (2026-12-08, prediction and readings; B2f, B2g, B2h). Frozen unit bands** (cap = max(L, 250);
> one `byte[1048576]` is 1,048,592 B in a histogram):
> - **Setup (validity):** every arm's executor is `default.BQ.Fifo`, 1 queue, `LinkedBlockingQueue` of capacity = cap,
>   `queueHardLimit` = cap, `currentQueueLimit` = L (normal) or 2147483647 (hard-only); surefire: the probe 1 test and
>   `TestSimpleRpcScheduler` ≥ 1 test, 0 failures, 0 errors; the probe prints `O43-END`.
> - **N** (normal, T = 1): accepted = queue length = L, rejected = D − L, first refused dispatch = L + 1, no acceptance
>   after a refusal, `summaryBytes` = 0. **H** (hard-only, T = 1): the same with cap in place of L (L = 10 and 100: **250**).
>   These are the B2f table rows, unchanged.
> - **R** (T = 16, 20 repeats): L = 10: L ≤ accepted ≤ L + 15 = 25; L = 100: 100…115; L = 250: exactly 250; L = 400: exactly
>   400; in every repeat queue length = accepted and accepted + rejected = D (400; 560 at L = 400).
> - **M** (normal, S = 1 MiB, L ∈ {10, 100, 250, 400}): accepted = queue length = L, rejected = D − L, `summaryBytes` =
>   L × 1,048,576 exactly, heap rise H1 − H0 ∈ [L × 1,048,592 − 2 MiB, L × 1,048,592 + 4 MiB]. **MH** (hard-only, L = 10):
>   accepted 250, `summaryBytes` 250 MiB, heap rise in [250 × 1,048,592 − 2 MiB, + 4 MiB]. Retained copies counted from
>   source: the payload array once per accepted call (held by the stub, reached from the `CallRunner` in the queue);
>   per call ≈ 110 B of `ProbeCall`, proxy, handler and `LinkedBlockingQueue$Node` (≤ 0.05 MiB at 400 calls); rejected calls
>   unreachable; no second copy (nothing copies the payload). Allowance −2 MiB / +4 MiB: classes loaded and `jcmd`
>   attach objects after H0, logging buffers; the histogram itself is exact. This replaces the filed "± 10 %".
> - **P0** (payload control): accepted 400, `summaryBytes` 0, heap rise ∈ [−2 MiB, +4 MiB].
> - **DR** (drain control): accepted 400, rejected 0, ran 400, queue empty after the settle, no pacing timeout.
> - **Recorded only:** W, DRU, `bytesBDeltaB`, the per-repeat race distribution.
> - **Verdict mapping:** every band met → **Confirmed — caps** (B2g row 1 and row 5). A queue above cap in any arm, H
>   above cap, R above L at L ≥ 250 or above 250 at L < 250 → **Refuted** (B2g rows 2-4). A heap rise below 10 % of the
>   expected value while calls are held → **Not confirmed** (B2g row 6: harness). Any other missed band (count, memory,
>   control) → **Partial**, which does not settle the tier. A validity miss → **Not confirmed** (invalid setup).
> - Optional `deadline` queue variant: not run (B2b lists it as optional).

"""

A4 = """> **Stage-4 amendment A4 (2026-12-08, runbook; B3a, B3b).** Instead of the build and start lines above:
> - **No build.** The run uses a copy of the node's built distribution, `cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7
>   %s/cluster/hbase` (HBase 2.6.7, Hadoop 3 profile; `environment.md` §3-4); all run directories (`hbase.rootdir`,
>   `hbase.wal.dir`, `hbase.tmp.dir`, ZooKeeper data, logs, pids, gate file) are under `%s/cluster/` instead of
>   `/mydata/cq-s4/`.
> - **Start/stop:** `start-hbase.sh` needs ssh to localhost, which fails on these nodes: ZooKeeper, master and
>   RegionServer are started with `bin/hbase-daemon.sh --config <dir> start zookeeper|master|regionserver` and stopped with
>   `bin/hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit.
> - **Two conf dirs:** `conf-master` (ZooKeeper and HMaster: the common site keys, `HBASE_HEAPSIZE=1g`, G1) and `conf-rs`
>   (the RegionServer: the B3a keys). The case's keys (`handler.count=1` etc.) would otherwise also give the HMaster one
>   RPC handler (A1 says the HMaster uses the same scheduler). `conf-rs/hbase-site.xml`: the B3a common keys
>   (`hbase.cluster.distributed=true`, `hbase.unsafe.stream.capability.enforce=false`, `hbase.regionserver.handler.count=1`,
>   `hbase.netty.rpcserver.allocator=heap`, `hbase.ipc.server.max.callqueue.size` 1 GiB (32 MiB in the positive control),
>   `hbase.netty.worker.count=8`), plus L; the call-queue type and handler factor are left at their defaults (fifo, 0.1 →
>   1 queue), as filed. `conf-rs/hbase-env.sh`: `HBASE_HEAPSIZE=2g`, **`HBASE_OPTS=-XX:+UseG1GC`** (`bin/hbase` sets CMS
>   on JDK 8 when `HBASE_OPTS` is unset), `HBASE_REGIONSERVER_OPTS="-Xms2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary
>   -Xloggc:… -XX:+PrintGCDetails -XX:+PrintGCDateStamps"` (`-Xms2g` pins the heap size), `HBASE_MANAGES_ZK=true`,
>   `HBASE_CLASSPATH=<run>/cluster/cp/slowput.jar` (in both conf dirs: the master's table sanity check loads the
>   coprocessor class).
> - **Classpath:** the gate and the driver are compiled with `javac -source 8 -target 8 -cp "$(bin/hbase --internal-classpath classpath)"`;
>   the default `hbase classpath` is the shaded client classpath, against which a coprocessor does not compile. The
>   driver runs on `lib/client-facing-thirdparty/log4j*.jar` + its classes + the internal classpath, `-Xmx4g`.
> - **Values:** L ∈ {10, 100, 250, 400}: **L = 100 is added** so that the dose-response has four points; L = 10 is the
>   computed default for one handler (`(1 / 1) × 10`, `RpcExecutor.java:164-167`). One RegionServer restart per value.
> - **Table** (once, in a setup start; the data dir is kept across the restarts): `create 'cq', {NAME => 'f'},
>   {METADATA => {'SPLIT_POLICY' => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}}` (one region for
>   the whole run; the sum of admitted puts nears the 256 MiB split size), then the filed `alter … 'coprocessor' =>
>   '|SlowPutGate|1001|gate.file=<run>/cluster/gate'` and the warm `put` with the gate present.

""" % (RUN, RUN)

A5 = """> **Stage-4 amendment A5 (2026-12-08, instruments; B3c, B3d).**
> - **Gate** as filed (`SlowPutGate`, default package, holds `prePut` in 200 ms sleeps while the gate file is **absent**;
>   present = open). The gate file is created before every start and before every stop.
> - **Driver `CqFlood`** `<N> <C> <valueBytes> <rowPrefix> <holdSeconds> [maxOutstanding]`: C `AsyncConnection`s with
>   `hbase.client.retries.number=0`, `hbase.rpc.timeout` and `hbase.client.operation.timeout` 600 s; it fetches the region
>   location once per connection before the burst (meta lookups go to the priority executor), then issues N puts round-robin
>   without waiting. Every 5 s for `holdSeconds` it prints a counter line `CQ HOLD … done_ok rejected_tooBig tooBig_bytes
>   dropped other pending`; then it waits for all puts and prints `CQ FINAL`. Classification: `CallQueueTooBigException`
>   (or "Call queue is full") anywhere in the cause chain = tooBig, and **tooBig_bytes** if the message names
>   `max.callqueue.size` (the byte check, `ServerRpcConnection.java:581-590`). `CqFlood --selftest` checks the classifier
>   on seven hand-made exceptions before the freeze.
> - **Warm-up per start:** with the gate open, 20 × 1 KiB then 2 × 256 KiB puts, **sequential** (each waits for the
>   previous), all must succeed (a concurrent warm-up overflowed L = 10 in order 41).
> - **JMX** (`numCallsInGeneralQueue`, `queueSize`, `numActiveGeneralHandler`, `exceptions.callQueueTooBig`, `memStoreSize`)
>   is sampled **every 1 s** for the whole start (JMX values are cached ~10 s; a single sample can be stale).
> - **Memory:** `ΔM` = (live-heap histogram `Total` + NMT `Internal` committed) at a reading minus at the baseline, read
>   with JDK 8 `jcmd <rs-pid> GC.run` twice, `jcmd GC.class_histogram`, `jcmd VM.native_memory summary`. This replaces
>   `jmap -histo:live | head -20` and its `[B` line: with `allocator=heap` the socket reads are still pooled **direct**
>   buffers (`HeapByteBufAllocator.isDirectBufferPooled()` delegates to a pooled allocator; the first read buffer becomes
>   the cumulation), so `[B` alone can miss part of a frame, and `head` would cut the `Total` line. `[B`, VmRSS and the
>   NMT total are recorded only.

"""

A6 = """> **Stage-4 amendment A6 (2026-12-08, procedure; B3e).** Per value one start (`cluster-run.sh cluster <name>`): write the
> two conf dirs; start; wait for 3 regions; validity (RS log `Instantiated default.FPBQ.Fifo … maxQueueLength=L,
> handlerCount=1`, `Using …HeapByteBufAllocator`, the RS `/conf` keys, the RS command line); warm-up; 15 s; start the 1-s
> sampler. Then the sub-runs in this order, each with the gate open and the general queue empty at its start:
> - **main** (every start): reading B0; `rm` gate; `CqFlood 700 1 262144 main- 180` in the background (t0); reading P at
>   t0 + 30 s, P2 at t0 + 90 s; `touch` gate at t0 + 180 s; wait for the driver to exit and the queue to reach 0.
> - **race** (L = 10 and 250 only): `rm` gate; `CqFlood 700 8 262144 R- 60`; reading at t0 + 45 s (recorded only); `touch`
>   gate at t0 + 60 s; wait.
> - **drain control** (L = 10 only, after race; A7): gate open; `CqFlood 700 1 262144 D- 0 10` (at most 10 puts in flight);
>   then **drainU** = the same with no in-flight limit (recorded only).
> - **online** (L = 400 only, after main): set L = 50 in `conf-rs/hbase-site.xml`, `update_config '<servername>'` (sent with
>   the gate open and the queue empty: `updateConfiguration` is a NORMAL-priority RPC and would otherwise join the same
>   general queue, order 41 defect D1), wait 15 s, then `rm` gate, `CqFlood 700 1 262144 on50- 90`, `touch` gate at
>   t0 + 90 s, wait. Then the same with L = 1000 (`on1000`). The RS log's "Reloading the configuration from disk." lines and
>   the `Requested soft limit` WARN are collected.
> - **Stop** (gate opened first), check no java process and no listener on 2181/16000/16010/16020/16030.
> - Controls PC and SC are starts of their own (A7). Order: L10, L100, L250, L400, PC, SC.

"""

A7 = """> **Stage-4 amendment A7 (2026-12-08, prediction, readings and controls; B3f, B3g, B3h). Frozen cluster bands.** S =
> 262,144-byte value; a put request is S + δ bytes, δ ≈ 132 B (pre-freeze instrument check: 5 queued 1 KiB puts gave
> `queueSize` 5,780 = 5 × 1,156); admitted = plateau + 1 (the call held in the handler). Window = the 1-s JMX samples in
> [t0 + 30 s, t0 + 179 s) for main, [t0 + 20, t0 + 59) for race, [t0 + 30, t0 + 89) for online.
> - **Validity (every start):** the RS log line `Instantiated default.FPBQ.Fifo with queueClass=class
>   java.util.concurrent.LinkedBlockingQueue; numCallQueues=1, maxQueueLength=L, handlerCount=1`, the heap allocator line,
>   `-Xmx2g -Xms2g`, G1 and NMT on the RS command line, `hbase.netty.worker.count` 8 in `/conf`, warm-up 22/22 ok;
>   `numActiveGeneralHandler` = 1 in every window sample; for online two "Reloading the configuration from disk." lines.
> - **Main, L ∈ {10, 100, 250, 400} (C1-C4):** `numCallsInGeneralQueue` = L in every window sample and never above L from
>   t0; server `callQueueTooBig` rise (from the last sample before the gate closed) = 699 − L in every window sample (689 /
>   599 / 449 / 299); client in every `CQ HOLD` line of the window: rejected_tooBig = 699 − L, tooBig_bytes 0, pending =
>   L + 1, done_ok 0, other 0, dropped 0; `queueSize` ∈ [(L+1) × S, (L+1) × (S + 1,024)];
>   **ΔM(P − B0) ∈ [(L+1) × S × 1.0 − 16 MiB, (L+1) × S × 2.2 + 32 MiB]**.
>   Retained copies counted from source: each admitted call keeps its frame as a `readRetainedSlice` of the
>   `ByteToMessageDecoder` cumulation (`NettyRpcFrameDecoder.java:103`), released only by `callCleanup`; the cumulation is
>   grown to the next power of two (`calculateNewCapacity`) out of 4 MiB pooled heap chunks, so a 256 KiB + δ frame pins
>   a 512 KiB run (r ≈ 2.0, never below 1.0: the frame itself); the parsed `MutateRequest` aliases the frame
>   (`createCis` with `unsafeWrap` + `enableAliasing(true)`, `ServerRpcConnection.java:400-413`), so the value is **not**
>   copied; `ServerCall`, `CallRunner`, protobuf objects ≈ 2 KB per call (≤ 1 MiB at 401). Allowance −16 MiB / +32 MiB: 4 MiB
>   pooled heap-chunk granularity (a few partly used chunks), one 4 MiB pooled direct chunk (NMT `Internal` +4 MiB in the
>   pre-freeze check with 5 × 1 KiB), RS background objects; the histogram is exact. The filed "≈ 63 MiB (60-130)" and
>   "≈ 100 MiB (95-200)" ranges of live `byte[]` are replaced (their upper bound 2× the lower one sits exactly on r = 2.0).
> - **C5:** the least-squares slope of ΔM against L + 1 over the four values ∈ [0.25, 0.55] MiB per slot (r ∈ [1.0, 2.2] ×
>   S) and R² ≥ 0.95.
> - **Race (C = 8; 8 Netty workers):** L = 10: constant plateau with 10 ≤ plateau ≤ 17 (≤ L + 8 − 1), never above 250
>   (refutes) ; L = 250: plateau exactly 250, never above (refutes). Server and client rejections = 700 − (plateau + 1),
>   pending = plateau + 1.
> - **Online (L = 400 start):** `on50`: plateau 50 (never above 50), 649 rejected at server and client, 51 pending;
>   `on1000`: plateau stays 50 (above 400 refutes), 649 / 51; exactly one WARN, `Requested soft limit 1000 exceeds queue
>   hard limit/capacity 400. A region server restart is required to grow the underlying queue.`, and no other.
> - **Positive control PC** (L = 400, `max.callqueue.size` = 33,554,432): admitted = ⌊33,554,432 / (S + δ)⌋ = **127** for
>   δ ≤ 2,064 B, so plateau **126**, 573 rejected at server and client, all of them **tooBig_bytes** (the "is
>   hbase.ipc.server.max.callqueue.size too small?" message), `queueSize` ∈ [127 × S, 127 × (S + 1,024)], ΔM ∈ [127 × S −
>   16 MiB, 127 × S × 2.2 + 32 MiB]. (The filed "≈ 127" is the admitted count; the plateau is one less.)
> - **Size control SC** (L = 400, 1 KiB values): plateau 400, 299 rejected, 401 pending, `queueSize` ∈ [401 × 1,024,
>   401 × 2,048], ΔM ∈ [−16 MiB, 401 × 1,024 × 2.2 + 32 MiB] (against ≈ 100-200 MiB at L = 400 with 256 KiB).
> - **Drain control (redefined):** the filed "gate present from the start, no rejections, plateau ≈ 0" cannot be predicted
>   for 700 concurrent puts against one running handler (the queue limit then binds by arrival rate, not by the gate). The
>   control is: gate open, L = 10, at most 10 puts in flight → at most 9 queued: 700 ok, 0 rejected, 0 other, and
>   `numCallsInGeneralQueue` ≤ 9 in every sample from its start to its end. drainU (unlimited) is recorded only.
> - **Recorded only:** ΔM at P2 and in race/online, `[B`, VmRSS, NMT total, memstore, `CQ FINAL` counts after the gate
>   opens (expected L + 1 ok: a FIFO queue does not drop), the client's first exception messages.
> - **Verdict mapping:** every band met → **Confirmed — caps** (B3g row 1). A plateau above L in main, above 250 (L = 10)
>   or above 250 (L = 250) in race, above 50 in on50, or above 400 in on1000 → **Refuted** (B3g rows 2, 4, 5). A validity
>   miss → **Not confirmed (invalid run)** (B3g row "no rejections … workload did not reach the limit"). Any other missed
>   band (count, memory, slope, control) → **Partial**, which does not settle the tier.

"""

INS = [("**B2b. Knobs.**", A1), ("**B2f. Predictions.**", A2), ("### B3. Cluster tier", A3),
       ("**B3c. Workload.**", A4), ("**B3e. Procedure.**", A5), ("**B3f. Predictions.**", A6),
       ("**B4. Risks and cleanup.**", A7)]

if __name__ == "__main__":
    t = open(sys.argv[1]).read()
    for anchor, text in INS:
        assert t.count(anchor) == 1, anchor
        t = t.replace(anchor, text + anchor)
    t = t.replace("| Session / date | autonomous agent, 2026-12-07 |",
                  "| Session / date | autonomous agent, 2026-12-07; stage-4 audit amendments A1-A7, 2026-12-08 |")
    open(sys.argv[2], "w").write(t)
