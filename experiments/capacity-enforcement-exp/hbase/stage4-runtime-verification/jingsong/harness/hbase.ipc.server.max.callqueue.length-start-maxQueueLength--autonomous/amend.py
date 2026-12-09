#!/usr/bin/env python3
"""Stage-4 order 45: reproduce case-amended.md (amendments A1-A6, 2026-12-08) from case-as-filed.md.
Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys

A1 = """
> **Stage-4 amendment A1 (2026-12-08, before the freeze; runbook B2a/B2e).** The filed `mvn -pl hbase-server -am install`
> would overwrite the shared `~/.m2` and is not run. The per-case copy is made with
> `copy-source.sh pc99:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-run1/src`
> (rel/2.6.7, git baseline) and the node's installed 2.6.7 artifacts are used. The probe is the harness file
> `TestFifoCallQueueLengthMemory.java` (package `org.apache.hadoop.hbase.ipc`, JUnit 5, `@Tag(RPCTests.TAG) @Tag(MediumTests.TAG)`),
> copied into the copy by `unit-run.sh precheck` (test-compile only). Run (`unit-run.sh run`, Maven online):
> `mvn -B -pl hbase-server test -Dtest=TestFifoCallQueueLengthMemory -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=3g`,
> three times (rep1-rep3, B2e step 4), each a fresh fork; no `-DargLine` (the module's `hbase-surefire.argLine` stays:
> `-Xmx3g -Xms1000m`, no GC flag = Parallel GC on JDK 8, `-Dio.netty.eventLoopThreads=3`); the fork's heap, GC and
> arguments are printed by the probe (`O45-JVM`). Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit
> code; the reports of each rep are copied before the next rep. Upstream `TestFifoRpcScheduler` runs once afterwards as a
> regression check (recorded only).
"""

A2 = """
> **Stage-4 amendment A2 (2026-12-08, before the freeze; workload and instruments B2b-B2e).**
> - **Arms, in order, one JVM per rep:** W (discarded warm-up, L = 10, the full B2c workload), then L = 4, L = default (key
>   **unset**, so `2 x 10 = 20` comes from `FifoRpcScheduler.java:49-50`), L = 100, C1 (L = 100000, uncapped control),
>   C2 (L = 100000 with `hbase.ipc.server.max.callqueue.size = 33554432`, positive control), Z (L = 0). Fixed in every arm:
>   `FifoRpcScheduler(conf, 2)`, `hbase.netty.rpcserver.allocator=heap`, byte cap 2 GiB (except C2), N = 150 echoes of
>   one shared `EchoRequestProto` (1,048,576 ASCII chars, serialized 1,048,580 B), pause 20000 ms, call timeout 120 s.
> - **Server mock:** Mockito `mock(Server.class, withSettings().stubOnly())` (no invocation recording), `getServerName()` =
>   `localhost,1,1`, `isAborted()` = false.
> - **Heap instrument (replaces B2d's `System.gc()` + `getHeapMemoryUsage().getUsed()`, which is TLAB/eden-granular,
>   orders 16 and 26):** live-heap class histogram of the fork itself, `jcmd <pid> GC.class_histogram` (JDK 8 jcmd), after
>   `System.runFinalization()` + `System.gc()` twice 200 ms apart; reading = histogram **`Total`**. BASE is taken per arm after
>   both pauses are running and before the flood (B2d), HOLD at flood-sent + 3 s; **held = Total(HOLD) - Total(BASE)**.
>   `[B`, `[C`, the Netty heap pool's chunk bytes and run bytes (`HeapByteBufAllocator.DEFAULT` delegate metric),
>   `callQueueSizeInBytes`, the server's `exceptions.callQueueTooBig` counter and a RELEASE histogram after every callback
>   has completed are **recorded only**.
> - **Counts at HOLD:** `queueSize`, `getGeneralQueueLength()`, `getActiveRpcHandlerCount()`; client callbacks by class:
>   `tooBigLen` = `CallQueueTooBigException` whose message has "too many items queued" (the length check,
>   `ServerRpcConnection.java:656-665`), `tooBigBytes` = message "max.callqueue.size too small" (the byte check,
>   `ServerRpcConnection.java:580-591`), `ok`, `other`, `pending`. `queueSize` and `active` are read again after the
>   histogram (validity: the pauses still hold both handlers). FINAL after every callback: the same client counts.
> - **L = 0 (Z):** `rpcServer.start()` (which calls `scheduler.start()`) must throw `IllegalArgumentException` from
>   `ArrayBlockingQueue.<init>` (entry line 63). This is the only observable effect of the entry line (section A3 step 6) and is
>   checked in every rep.
> - Every reading is one `O45-...` line in the surefire `-output.txt`; the frozen bands are applied by `analyze.py`
>   (amendment A3), not by JUnit assertions.
"""

A3 = """
> **Stage-4 amendment A3 (2026-12-08, before the freeze; predictions B2f and readings B2g as frozen bands).**
> **Retained copies counted from source.** An admitted echo holds its request frame, a `readRetainedSlice` of the
> connection's Netty cumulation buffer (`NettyRpcFrameDecoder.java:103`), until `call.cleanup()`
> (`NettyServerRpcConnection.java:86`, `CallRunner.java:86`); the parsed parameter aliases it (`ServerRpcConnection.java:412`,
> `NettyServerRpcConnection.java:87` wraps `buf.nioBuffer()` without a copy), and no queued echo runs inside the window, so
> no copy of the message exists on the server. The allocator `heap` is `HeapByteBufAllocator` = a `PooledByteBufAllocator`
> with `preferDirect=false` (`HeapByteBufAllocator.java`): the frame lives in a pooled run inside a `byte[]` chunk of
> **4 MiB** (Netty 4.1.131 in hbase-thirdparty 4.1.14: page 8 KiB, maxOrder 9; read from the fork in the instrument check,
> `O45-JVM ... nettyMaxOrder=9`), and the live histogram counts whole chunks. The cumulation grows by reallocation, so how
> many frames share a chunk depends on allocation order (the instrument check, 2 echoes below the limit: one new 4 MiB
> chunk, `poolRunB` = 2 MiB). Per admitted echo the pinned heap is therefore **at least the frame (~1 MiB, the filed
> c >= 1)** and **at most one whole 4 MiB chunk** (the filed `c < 3` is raised to `c <= 4`: a frame can sit alone in a
> chunk). Other retained objects per admitted call (ServerCall, CallRunner, header, parsed param, span, client Call and
> controller) are < 4 KiB. Rejected calls are answered and released before HOLD (and are counted only in FINAL);
> the client keeps one request copy, built before W, which is in every BASE.
> **Allowances:** -8 MiB for reuse of free space in up to two chunks already live at BASE, -2 MiB JVM noise; +8 MiB for up
> to two chunks held by a partly filled cumulation or read buffer, +4 MiB JVM noise; histogram resolution is exact per
> object (chunk granularity 4 MiB is inside the band). With `a` = admitted echoes:
>
> | Arm | L (effective) | a | queueSize | executor queue | active | client at HOLD (ok / tooBigLen / tooBigBytes / other / pending) | client FINAL ok | held live heap, median of 3 reps (MiB) |
> |---|---|---|---|---|---|---|---|---|
> | L=4 | 4 | 2 | 4 | 2 | 2 | 0 / 148 / 0 / 0 / 2 | 2 | [-8.0, 20.0] |
> | default | 20 (key unset) | 18 | 20 | 18 | 2 | 0 / 132 / 0 / 0 / 18 | 18 | [8.0, 84.1] |
> | L=100 | 100 | 98 | 100 | 98 | 2 | 0 / 52 / 0 / 0 / 98 | 98 | [88.0, 404.4] |
> | C1 (uncapped) | 100000 | 150 | 152 | 150 | 2 | 0 / 0 / 0 / 0 / 150 | 150 | [140.0, 612.6] |
> | C2 (32 MiB byte cap) | 100000 | 31 | 33 | 31 | 2 | 0 / 0 / 119 / 0 / 31 | 31 | [21.0, 136.1] |
>
> Band = `[1.0 x a - 10, 4.0 x a + 12 + 0.004 x a]` MiB. C2's `a = 31` follows from the byte check: a frame is
> 1,048,580 B + header > 1 MiB, so 31 frames + 2 pauses fit in 32 MiB and the 32nd does not. Counts must hold exactly in
> **every** rep; the memory band applies to the median of the three reps. Relations: held heap strictly increasing over
> L = 4, 20, 100, uncapped (medians).
> **Verdict mapping (`analyze.py`, in this order):** any validity check fails (setup line, pauses not holding both
> handlers, `queueSize` changed across the histogram, a reading missing or malformed, a rep missing) -> **Not confirmed
> (invalid setup)**; in a capped arm `queueSize > L`, `pending > L - 2` or an echo completed while both pauses run ->
> **Refuted (overshoot / bypass)**; median held heap at L = 4 >= half of C1's while C1 is inside its band -> **Refuted for
> memory** (filed B2g row 3); a C1 or C2 count or band fails -> **Not confirmed (control)**; capped counts differ without
> overshoot -> **Not confirmed (counts)**; a capped-arm memory band, the monotonic relation, or the Z check (L = 0 starts)
> fails -> **Partial — caps** (does not settle); all hold -> **Confirmed — caps**. Recorded only: W, `callQueueSizeInBytes`,
> `exceptions.callQueueTooBig`, `[B`/`[C`, pool metrics, RELEASE, `TestFifoRpcScheduler`.
"""

A4 = """
> **Stage-4 amendment A4 (2026-12-08, before the freeze; runbook B3a/B3c/B3e).** No build: the node's built 2.6.7
> distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, environment.md §3) is copied into the run folder
> (`cluster/hbase`); everything (data, logs, pids, gate file) stays under
> `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-run1/cluster/`. `start-hbase.sh`
> needs ssh to localhost, which fails on these nodes: ZooKeeper, master and RegionServer are started one by one with
> `hbase-daemon.sh --config`, from two conf dirs: `conf-master` (ZooKeeper + master: `HBASE_HEAPSIZE=1g`,
> `HBASE_OPTS=-XX:+UseParallelGC`, master keeps `SimpleRpcSchedulerFactory`) and `conf-rs` (the filed fixed part:
> `FifoRpcSchedulerFactory`, `hbase.regionserver.handler.count=8`, `hbase.netty.rpcserver.allocator=heap`,
> `hbase.ipc.server.max.callqueue.size=2147483648`, `hbase.balancer.period=3600000`, plus `test.gate.file`).
> `HBASE_OPTS=-XX:+UseParallelGC` is set explicitly because `bin/hbase` sets CMS on JDK 8 when it is unset. **RegionServer heap
> `-Xms6g -Xmx6g`** (filed 3g) because amendment A5 allows up to one 4 MiB chunk per held call: 640 x 4 MiB = 2.5 GiB would not fit
> the old generation of a 3 GiB Parallel-GC heap; NMT summary and a GC log are on. Every arm is a full restart on the same
> data dir. Setup (once): table `gate`, family `f`, `DisabledRegionSplitPolicy` (one region), coprocessor
> `o45.GateObserver` (holds the handler in `prePut` while the gate file exists, then `bypass()`, as filed; jar in `lib/`,
> compiled against `hbase --internal-classpath classpath`), `balance_switch false`. Client `o45.Flood` (the filed Flood,
> adapted from order 44's QFill): one `AsyncConnection`, `hbase.client.retries.number=0`, rpc/operation timeout 900 s,
> location fetched first, all Put objects built first (one shared 1 MiB value), then N puts issued without waiting;
> failures classified as in A2 (length check / byte check / other); `java -Xmx2g -XX:MaxDirectMemorySize=4g`.
> `CallQueueTooBigException` does not clear the client's location cache (`ClientExceptionsUtil.java:59-68`), so no meta lookup
> joins the RS queue. Each arm: sequential warm-up (20 x 1 KiB and 3 x 1 MiB puts, gate absent, all must succeed), 15 s,
> then the amendment A5 timeline with **N = 640 puts of 1,048,576 B** (as filed). Arms in order: A (L = 16), D (key unset: 8 x 10 =
> 80), B (L = 320), C1 (L = 100000), C2 (L = 100000, byte cap 67108864); then, **recorded only**, X (key unset, the
> allocator key removed: default pooled direct; filed step 9) and Z (L = 0, filed step 10).
"""

A5 = """
> **Stage-4 amendment A5 (2026-12-08, before the freeze; observables B3d, predictions B3f and readings B3g as frozen bands).**
> **Timeline per arm** (epoch marks in `marks.txt`): B0 memory reading; gate on; flood starts at t0; JMX `IPC`/`Server`
> beans sampled every 1 s for the whole arm (`jmxread.py`; values refresh about every 10 s, so the window starts late);
> window **t0+20 .. t0+90**; memory readings **P at t0+40** and **P2 at t0+70**; gate off at t0+90; DRAIN 15 s after the
> client exits (recorded only). Memory reading = RS `jcmd GC.run` twice, then live `GC.class_histogram`: **`[B` bytes**
> (`Total` is recorded only: every RS report clones the handler statuses and renders each running call's request as
> text, `TaskMonitor.getTasks` / `MonitoredRPCHandlerImpl`, a transient that order 44 saw in `[C`).
> **Held calls** = `numActiveHandler + numCallsInGeneralQueue` (`FifoRpcScheduler.getActiveRpcHandlerCount()` +
> executor queue length), every window sample. **Retained copies counted from source:** each held put pins its frame
> (Netty pooled heap: >= 1 MiB, <= one 4 MiB chunk per call, as in amendment A3; the instrument check below the limit held 3 running
> puts in one new chunk); each of the 8 **running** puts also holds a copy of its value, `ProtobufUtil.toPut` ->
> `qv.getValue().toByteArray()` (`ProtobufUtil.java:710, 721`): +8 x 1 MiB. **Allowances:** -12 MiB (reuse of free space in
> up to two chunks live at B0, and 4 MiB noise); +8 MiB (two chunks of partly filled cumulation/read buffers), +8 MiB (a
> transient copy of running values made by the status rendering or chores), +4 MiB noise. With n held calls:
>
> | Arm | L | held n (every window sample) | client last HOLD line, t >= 80 (ok / tooBigLen / tooBigBytes / other / pending) | client FINAL ok | Δ`[B` at P and at P2 (MiB) |
> |---|---|---|---|---|---|
> | A | 16 | 16 | 0 / 624 / 0 / 0 / 16 | 16 | [12, 92] |
> | D | 80 (key unset) | 80 | 0 / 560 / 0 / 0 / 80 | 80 | [76, 348] |
> | B | 320 | 320 | 0 / 320 / 0 / 0 / 320 | 320 | [316, 1308] |
> | C1 (uncapped) | 100000 | 640 | 0 / 0 / 0 / 0 / 640 | 640 | [636, 2588] |
> | C2 (64 MiB byte cap) | 100000 | 62-63 | 0 / 0 / 640 - n / 0 / n | n | [n - 4, 4n + 28] |
>
> Band = `[1.0 x n - 4, 4.0 x n + 28]` MiB (= n x [1, 4] MiB + 8 MiB copies + allowances). C2: a put frame is 1,048,715 B
> (instrument check, JMX `queueSize` 3,146,145 B for 3 puts), so 63 frames fit in 64 MiB and the 64th does not; 62 allows
> one small call in flight. Also: `numActiveHandler = 8` in every window sample; JMX max held over the gated period <= L in
> A, D, B; Δ`[B`(P) strictly increasing over A, D, B, C1.
> **Verdict mapping (`analyze.py`, in this order):** validity fails (config line `handlerCount=8; maxQueueLength=<L>`,
> `NettyRpcServer`, `HeapByteBufAllocator for buffer allocation`, `-Xmx6g` + Parallel GC, warm-ups, < 10 window samples,
> handlers not all held, a missing/malformed reading) -> **Not confirmed (invalid setup)**; JMX held > L at any time while
> gated, or a capped arm's client shows a put done or more than L pending while gated -> **Refuted (overshoot / bypass)**;
> Δ`[B`(P) of A >= half of C1's while C1 is inside its band -> **Refuted for memory**; C1 or C2 counts or band fail ->
> **Not confirmed (control)**; capped counts differ without overshoot -> **Not confirmed (counts)**; a capped-arm band or the
> monotonic relation fails -> **Partial — caps** (does not settle); all hold -> **Confirmed — caps**. Recorded only: JMX
> `queueSize` bytes, `exceptions.callQueueTooBig`, `Total`, `[C`, NMT, VmRSS, DRAIN, arms X and Z.
"""

A6 = """
> **Stage-4 amendment A6 (2026-12-08, before the freeze; validity and cleanup, B3e step 11 and B4).** Before each start:
> no java process and ports 2181/16000/16010/16020/16030 free, else the arm stops. After each arm the gate file is removed
> first, then `hbase master stop --shutDownCluster`, the RS and master pids are waited for (TERM/KILL after 180 s), then
> ZooKeeper. At the end: no java process and no listener on those ports; the run folder is trimmed (source copy,
> distribution copy, data dirs, `target/` deleted; logs, configurations and small readings kept). The node lock
> `/mydata/s4/NODE-LOCK` is held by the coordinator and not touched. The L = 0 edge (Z) and the default-allocator run (X)
> are recorded only (side observations, not needed by B1's claim); the unit tier checks L = 0 (amendments A2, A3).
"""

def main(src, dst):
    s = open(src).read()
    def ins(before, text):
        nonlocal s
        assert s.count(before) == 1, before
        s = s.replace(before, text.lstrip("\n") + "\n" + before)
    ins("**B2b. Knobs.**", A1)
    ins("**B2e. Procedure.**", A2)
    ins("**B2h. Controls.**", A3)
    ins("**B3b. Knobs.**", A4)
    ins("**B3h. Controls.**", A5)
    ins("## C. Sources read", A6)
    open(dst, "w").write(s)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
