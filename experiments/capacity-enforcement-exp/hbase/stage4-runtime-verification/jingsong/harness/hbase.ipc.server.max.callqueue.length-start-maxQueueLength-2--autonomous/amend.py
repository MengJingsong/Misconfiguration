import sys
p = sys.argv[1]; s = open(p).read()
A = {}
A["**B2b. Knobs.**"] = """> **A1 (2026-12-08, stage-4 audit, before any reading) — B2a runbook.** Replaces the build and run lines above.
> (1) Source: a per-case copy made with `copy-source.sh pc72:/mydata/jingsong-s4-hbase/<stem-without-suffix>-run1/src`
> (the node's pinned 2.6.7 tree with a git baseline); never `mvn install` from it: the filed
> `mvn -pl hbase-server -am install` would overwrite the shared `~/.m2` artifacts. The node's `~/.m2` already holds
> every 2.6.7 module (environment.md §3). (2) Two probe classes instead of one, both in package
> `org.apache.hadoop.hbase.ipc`: `TestMasterFifoQueueCap` (U1, U2, L = 0; `@Tag(SmallTests.TAG)`, 3-min class timeout)
> and `TestMasterFifoQueueCapMini` (U3, two mini clusters; `@Tag(MediumTests.TAG)`, 6-min class timeout,
> `HBaseJupiterExtension`) — two mini-cluster starts do not fit a Small class. (3) Run each with online Maven:
> `mvn -B -pl hbase-server test -Dtest=<Class> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (no `-o`, no `-DargLine`, no fork-count override: the module default `hbase-surefire.argLine` gives `-Xmx2200m -Xms1000m`,
> Parallel GC on JDK 8), then upstream `TestFifoRpcScheduler` as a regression check; read surefire's counts, not Maven's
> exit code. Scripted in `unit-run.sh` (`precheck` = copy + test-compile; `run`).
"""
A["**B2e. Procedure.**"] = """> **A2 (2026-12-08, stage-4 audit, before any reading) — B2c/B2d instruments and the U3 client.**
> (1) *Tasks:* no Mockito. Each U1/U2 task is an anonymous subclass of `CallRunner` built with the package-private
> `new CallRunner(null, null)` (the null server skips `addCallSize`, `CallRunner.java:68`) that carries its method name and
> holds `byte[S]`; `Sched extends MasterFifoRpcScheduler` overrides only `getCallMethod` to read that name
> (`FifoRpcScheduler.java:249` would return null for a null call). A Mockito mock keeps its invocations reachable (order 2);
> `stubOnly()` would also do, but a plain subclass has no hidden references. (2) *Heap reading (U1):* the live-heap
> histogram `Total` of the test JVM (`jcmd <own pid> GC.class_histogram` after `System.runFinalization()` + `System.gc()`
> twice), taken after `start()` and before the first dispatch (base), 500 ms after the loop (hold) and after the release
> (release). This replaces `MemoryMXBean…getUsed()`, which counts TLAB/eden handed to the reading thread (orders 16, 26).
> The histogram is exact to the byte (resolution 1 B). (3) *Warm-up:* a discarded arm W (the U1 workload at L = 10) runs
> first; every baseline is taken after it (order 7). (4) *U3 client:* one `AsyncConnection`; `AsyncAdmin` built with
> `setMaxAttempts(1)` (no retry), rpc and operation timeout 600 s; the 40 `createTable` calls are issued without waiting
> instead of 40 threads on a synchronous `Connection`. Reason (source, not a reading): the synchronous client checks the
> master stub with `isMasterRunning` RPCs (`ConnectionImplementation.java:1489-1497`, `MasterServiceStubMaker`) under
> `masterLock`; those RPCs enter the same general queue, would occupy admitted slots and would serialize the threads behind
> the held handler. The async admin sends exactly one `CreateTable` RPC per call (`RawAsyncHBaseAdmin.java:628-660`,
> `AsyncConnectionImpl.java:286-317`, no `isMasterRunning`). With one attempt per call, every rejected call is rejected once.
> Outcomes are classified by the cause chain's class names and messages ("harness: refused" → held; "Call queue is full"
> or `CallQueueTooBigException` → tooBig; else other). (5) *U3 samples:* 10 s after the last call is issued, three samples
> 2 s apart; each also prints the client counters (pending = calls not yet completed).
"""
A["**B2h. Controls.**"] = """> **A3 (2026-12-08, stage-4 audit, before any reading) — B2f frozen bands and the B2g verdict mapping.** Replaces the
> approximate entries of the B2f table; every band is applied by `analyze.py unit` (known-answer tested, results §1).
> Retained copies counted from source for U1: per accepted task one `byte[1048576]` (1,048,592 B with its 16-B header) plus
> ≤ 256 B of objects (task, `FifoCallRunner`, the `ArrayBlockingQueue` slot); a rejected task is garbage at once (the test
> keeps no reference). Allowance −2 MiB / +4 MiB for the one handler thread and its status objects and jcmd/GC noise
> (histogram resolution 1 B).
> - **U1** (N = 100, L_eff ∈ {default → 10, 1, 5, 20, 60, 200}; a = min(100, L_eff)): `maxQueueLength` = L_eff (validity);
>   accepted = a, rejected = 100 − a, `queueSize` = a, executor queue = a − 1, active = 1, `queueSize` after release = 0
>   (exact); held = hold − base `Total` ∈ [a × 1,048,592 − 2 MiB, a × (1,048,592 + 256) + 4 MiB]; release = release − base
>   ∈ [−3, +3] MiB; slope of held vs accepted over the six arms ∈ [0.8, 1.2] MiB per call with R² ≥ 0.99. L = 200 is the
>   not-binding control (counts: control; heap: instrument).
> - **U2** exactly as filed: key unset (`Sched(conf, 4, 1)`: general cap 40, report queue capacity 10) → 11 returned at
>   the sample, dispatcher `WAITING` with `CallerRunsPolicy.rejectedExecution` in its stack, `rsReportQueueSize` = 12,
>   report queue 10, finally 30 accepted / 0 rejected; L = 5 → 5 accepted, 25 rejected, report queue 4,
>   `rsReportQueueSize` 5, dispatcher `TERMINATED` (never blocked).
> - **U3** (per sample, q = the sampled `queueSize`): q ∈ {L − 1, L}; `callQueueSizeInBytes` ∈ [q × 4 MiB,
>   q × (4 MiB + 4 KiB) + 64 KiB]; client pending = q; final outcomes held = q, tooBig = 40 − q, other = 0. The frame beyond
>   the 4 MiB value (header, table name, `PAD` key, family `f` with its default attributes) is < 4 KiB; 64 KiB is the filed
>   allowance for one background call.
> - **L = 0** is recorded only (`start()` is expected to throw `IllegalArgumentException`); it is not part of B1's claim.
> - **Mapping** (both tiers): a validity check fails (setting not as designed, a reading missing or malformed) → *Not
>   confirmed (invalid setup)*; any admitted count, `queueSize` or byte operand above L → *Refuted* (row 2 of B2g/B3g);
>   memory flat (U1: held ≥ 100 MiB − 8 MiB at a capped L) → *Refuted for memory* (row 3); the not-binding control's heap
>   band misses → *Not confirmed* (instrument); any other band misses → *Partial — caps* (does not settle); all pass →
>   *Confirmed — caps* (row 1 with the U2 and U3 rows).
"""
A["**B3b. Knobs.**"] = """> **A4 (2026-12-08, stage-4 audit, before any reading) — B3a runbook.** (1) No build: the node's built distribution
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` is copied into the run folder (`…-run1/cluster/hbase`, environment.md §4; the
> shared copy is never modified); the filed `mvn clean install` would overwrite the shared `~/.m2`. (2) Directories:
> `$RUN/cluster/{conf-master,conf-rs,data,out/<arm>,pids}`; `hbase.rootdir`, `hbase.wal.dir`, `hbase.tmp.dir` and the ZK
> data dir under `data/`. (3) `conf-master/hbase-env.sh` also sets `HBASE_OPTS="-XX:+UseG1GC"`: with `HBASE_OPTS` unset,
> `bin/hbase` adds `-XX:+UseConcMarkSweepGC` on JDK 8, which conflicts with `-XX:+UseG1GC` in `HBASE_MASTER_OPTS`.
> `HBASE_MASTER_OPTS` adds a GC log. `conf-rs` keeps the shipped `hbase-site.xml` keys plus the common ones, heap 1g.
> (4) `conf-master/hbase-site.xml` also pushes the master chores that are not needed out of the window
> (`hbase.catalogjanitor.interval` and `hbase.balancer.period` = 3,600,000 ms). (5) Harness: the coprocessor is
> `qtest.HoldCreateObserver` (package `qtest`, not `harness`), compiled with `javac -source 8 -target 8` against
> `bin/hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client classpath) and placed in
> the copy's `lib/qtest-hold.jar`; the client's classpath is the `log4j*` jars of `lib/client-facing-thirdparty`, the
> class dir, then the internal classpath. (6) Daemons start with `hbase-daemon.sh --config <dir> start
> zookeeper|master|regionserver` and stop with `hbase --config conf-master master stop --shutDownCluster`, then
> `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid (ssh to localhost fails on these nodes, so
> `start-hbase.sh` cannot be used); `HBASE_PID_DIR` and `HBASE_LOG_DIR` are exported on every path. (7) Every arm is a
> full restart on the same data dir (the filed master-only restart is equivalent; a full restart gives each arm the
> same state). Ready = master log "Master has completed initialization" and the RegionServer's `regionCount` ≥ 2
> (meta + namespace), then 5 s (replaces the shell `list` + 30 s). Scripted in `cluster-run.sh`.
"""
A["**B3d. Observables and instruments.**"] = """> **A5 (2026-12-08, stage-4 audit, before any reading) — B3c client.** `QueueFill <N> <S> <tag> <hold s>` uses one
> `AsyncConnection` and an `AsyncAdmin` with `setMaxAttempts(1)` (no retry) and rpc/operation timeouts of 900 s, and
> issues all N `createTable` calls without waiting (reason as A2 (4): the synchronous client's `isMasterRunning` checks
> enter the measured queue). So each call is offered once: the first-attempt counts are the counts, and the server's
> `exceptions.callQueueTooBig` rises by exactly the client's tooBig. Classification adds the message: "too many items
> queued" → `tooBigLen` (the length cap), "max.callqueue.size too small" → `tooBigSize` (the byte cap). The client prints
> a `QFILL HOLD` line every 5 s (pending = calls neither rejected nor completed), one `OUTCOME` line per call and
> `SUMMARY N S held tooBig other tooBigLen tooBigSize`. Its classifier is checked by `QueueFill --selftest` before the
> freeze. Client JVM `-Xmx4g -XX:MaxDirectMemorySize=4g`.
"""
A["**B3f. Predictions.**"] = """> **A6 (2026-12-08, stage-4 audit, before any reading) — B3d/B3e timeline and instruments.** Per arm, after the
> restart (A4): validity (A8); a **discarded warm-up** with the release file present (QueueFill 10 × 1 KiB and 3 × 8 MiB,
> sequential, every call refused at once), then 15 s; **B0** = live histogram of the master (`jcmd GC.run` twice, then
> `GC.class_histogram`), NMT summary, `jstat -gc`, VmRSS and one `/jmx` read; `rm release` (hold on) and QueueFill
> `80 8388608 <arm> 90` at t0; **P** at t0 + 40 s and **P2** at t0 + 70 s (same reading); `touch release` at t0 + 90 s;
> wait for the client to exit; **DRAIN** 30 s later. A sampler reads the master IPC bean every 1 s (JMX values are cached
> about 10 s, order 10-12); the window is t0 + 20 … t0 + 90 s. **Memory reading = the live-histogram `[B` bytes** (as filed
> in B3d; resolution 1 B), minus B0. The master does not run the RegionServer report loop (`HMaster.waitForMasterActive`
> loops until stop when tables are not on the master, `HMaster.java:713-721`), and `hbase.taskmonitor.rpc.warn.time` is 0,
> so no periodic text dump of running RPCs occurs (the order-44 transient). Histogram `Total`, NMT, VmRSS, `jstat` OU,
> `numActiveGeneralHandler` and `numOpenConnections` are recorded only. The held count is the client's pending count at
> t = 40 and 70 s. The optional step 10 (off-heap variant) is not run: B1's claim is decided by steps 1–9. Arms in order:
> A (L = 5), D (key unset → 10), B (20), C (60), C1 (200), C2 (200 + `max.callqueue.size` = 209,715,200).
> *Pre-freeze instrument check* (`cluster-run.sh instcheck`, L = 5, 3 held 8 MiB calls, below the limit): `[B` +32.08 MiB
> at P, 4 × 8 MiB (three frames at k ≈ 1.0 plus the running call's copy); JMX `numCallsInGeneralQueue` 2, `queueSize`
> 25,166,978 B (8,388,993 B per call); DRAIN +0.02 MiB. The frozen bands below are those derived from source; k stays the
> filed [1.0, 2.0].
"""
A["**B3h. Controls.**"] = """> **A7 (2026-12-08, stage-4 audit, before any reading) — B3f frozen bands and the B3g verdict mapping.** Replaces the
> approximate B3f entries; applied by `analyze.py cluster` (known-answer tested). S = 8,388,608 B; a = min(80, L_eff)
> (C2: a = 24 from the byte cap: 24 × S′ ≤ 200 MiB < 25 × S′ since S′ − S > 0). **Retained copies counted from source:**
> per admitted call (queued or running) one pinned cumulation buffer holding the frame (capacity between the frame and
> 2 × the frame: `NettyRpcFrameDecoder.java:103` `readRetainedSlice`; growth by `calculateNewCapacity`); the parameter
> aliases the frame (`ServerRpcConnection.java:400-412`, `enableAliasing`), so a queued call holds no second copy; the one
> running call also holds one `byte[S]` copy from `ProtobufUtil.toTableDescriptor` (`MasterRpcServices.java:706`; the
> descriptor's `Bytes` wrap it, no further copy before the hook); a rejected call's frame is released at once
> (`ServerCall.done()/cleanup()`); no RegionServer-report or task-monitor dump on the master (A6). Allowance −8 / +16 MiB
> per reading for Netty pool chunks (4 MiB each) created during the burst and histogram noise; frame overhead ε ≤ 4 KiB.
> - **Counts** (exact): client held = a, tooBig = 80 − a (`tooBigLen` for A–C1, `tooBigSize` = 56 and `tooBigLen` = 0 for
>   C2), other = 0; pending at t = 40 and 70 s = a with 0 completed and pending + rejected = 80; server
>   `exceptions.callQueueTooBig` (DRAIN − B0) = 80 − a; window maximum of `numCallsInGeneralQueue` ∈ [a − 1, a] (general
>   queue a − 1, plus at most one report call); window maximum of `/jmx queueSize` ∈ [a × S, a × (S + 4 KiB) + 64 KiB].
> - **Memory:** Δ`[B` at P and P2 ∈ [a × S + (S + 16) − 8 MiB, a × 2 × (S + 4 KiB) + (S + 16) + 16 MiB]; at DRAIN
>   ∈ [−8, +16] MiB. Over A, D, B, C, C1: slope of Δ`[B`(P) vs a ∈ [0.95 × S, 2.05 × (S + 4 KiB)] per call with R² ≥ 0.98
>   (the filed "same k within ±25 %"), and Δ(C)/Δ(A) ∈ [8, 13] (as filed).
> - **Refuted:** any count above L_eff in A–C (held, pending, queue length, byte operand) → *Refuted* (B3g row 2);
>   Δ(C) < 2 × Δ(A) or Δ(C1) ≤ Δ(C) → *Refuted for memory* (the filed "claim is wrong if" lines).
> - **Controls:** C1 and C2 count bands → control (a miss gives *Partial*); their memory bands → instrument (a miss gives
>   *Not confirmed*, B3g "Control does not cut admission … inconclusive").
> - Mapping otherwise as A3: validity → *Not confirmed (invalid setup)*; another band miss → *Partial — caps*; all pass →
>   *Confirmed — caps* (B3g row 1 with the default and control rows).
"""
A["## C. Sources read"] = """> **A8 (2026-12-08, stage-4 audit, before any reading) — B3e step 4 validity and B4 cleanup.** Each arm is valid only if:
> the master log shows `Using MasterFifoRpcScheduler as call queue; handlerCount=1; maxQueueLength=<L_eff>;` and `Using
> org.apache.hadoop.hbase.ipc.HeapByteBufAllocator for buffer allocation`; the master command line has `-Xmx3g`; the master
> `/conf` has `hbase.ipc.server.max.callqueue.size` = 209715200 in C2 and the key absent elsewhere; the warm-up's 13 calls
> were all refused by the hook; every MEM/SUMMARY line is numeric and the window has ≥ 10 numeric JMX samples. Cleanup:
> every stop path touches the release file first and waits for each JVM pid; afterwards no `java` process of the user and
> no listener on 2181/16000/16010/16020/16030; the run folder is trimmed (source copy, distribution copy, data dirs,
> `target/`, full histograms) to < 50 MB, keeping logs, conf, harness and small readings. The node lock is not touched.

"""
for anchor, text in A.items():
    assert s.count(anchor) == 1, anchor
    s = s.replace(anchor, text + "\n" + anchor, 1)
open(p, "w").write(s)
