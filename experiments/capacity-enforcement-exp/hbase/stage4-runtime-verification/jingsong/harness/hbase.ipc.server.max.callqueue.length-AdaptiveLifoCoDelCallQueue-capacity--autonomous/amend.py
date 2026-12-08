#!/usr/bin/env python3
"""Stage-4 o41: write the audit amendments A1-A7 (2026-12-08) into a copy of the case file as filed.
Usage: amend.py <case-as-filed.md> <case-amended.md>. Each amendment is inserted next to the text it changes."""
import sys

A1 = """
> **Stage-4 amendment A1 (2026-12-08, runbook; B2a).** Build and run as follows instead of the lines above. The source is
> the per-case copy made by `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity-run1/src`
> (never the shared tree); there is **no** `mvn install` (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which
> already hold the node's full build). The test file is copied into that copy and run online with
> `mvn -B -pl hbase-server test -Dtest=TestCodelQueueCapacityBound -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (harness `unit-run.sh`), then upstream `TestSimpleRpcScheduler` the same way as a regression check (recorded only). The
> outcome is read from the surefire counts (Tests run / Failures / Errors) and the printed `O41-` lines, not from Maven's
> exit code. The fork uses the module default `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`, no GC flag: Parallel GC on JDK 8).
"""

A2 = """
> **Stage-4 amendment A2 (2026-12-08, instruments; B2b-B2e).** The test is one ordered JUnit 5 `@Test` (method order is not
> fixed in JUnit 5), harness `TestCodelQueueCapacityBound.java`, with these changes:
> - **Calls.** Each call is a `CallRunner` subclass (`ProbeCall`, same package, `rpcServer = null` so the constructor adds
>   no call size) whose `RpcCall` is a `java.lang.reflect.Proxy` stub that **holds the payload** (`byte[]`), as a real
>   `ServerCall` holds its request frame. No Mockito mock: Mockito records every invocation and keeps it reachable. The
>   test keeps no reference to accepted calls (only the queue does) and drops rejected calls at once. `run()` of the first
>   call blocks on the release latch; `drop()` only counts.
> - **Deterministic hold.** The first call is dispatched alone and the test waits (≤ 10 s) until the handler has entered its
>   `run()` before dispatching the rest, so exactly one call is with the handler (fast path or queue) and every later call
>   meets the queue.
> - **Discarded warm-up arm W** (the U2 workload at L = 10, codel) runs first; every baseline is taken after it.
> - **U1 payload 1 KiB** (U1 is count-only; C = 1000 × 1 MiB would pin ≈ 1 GiB of the 2200m fork).
> - **Heap reading:** `System.runFinalization()` + `System.gc()` twice, then this JVM's `jcmd GC.class_histogram` (JDK 8
>   `jcmd`, live objects after a full GC): `Total` bytes and `[B` bytes. This replaces `MemoryMXBean…getUsed()` (TLAB- and
>   eden-granular, lessons of orders 16/26). U2/F baseline H0 is taken after the executor is started and **before** the
>   first (blocking) call; H1 at the plateau. Resolution: exact bytes of live objects.
> - **Controls are arms of the same test:** F = U2 with `callqueue.type=fifo` at all five L; UB = codel L = 10 with the
>   handler never blocked (600 calls, then ≤ 10 s settle).
> - **Readings are printed** as `O41-<arm> key=value …` lines; the frozen bands (A3) are applied by `analyze.py`, not by
>   assertions (an assertion would stop the method at the first miss and lose the later arms).
"""

A3 = """
> **Stage-4 amendment A3 (2026-12-08, prediction and readings; B2f, B2g). Frozen unit bands** (S = 1,048,576-byte payload;
> one `byte[1048576]` is 1,048,592 B in a histogram):
> - **U1** (C ∈ {1, 10, 250, 1000}, softLimit 5): accepted = C, rejected = 50, first refused offer = C + 1, `size()` = C.
> - **U2** (codel, L ∈ {10, 50, 100, 200, 400}): accepted = L + 1, rejected = 599 − L, `getQueueLength()` = L, and the live
>   heap rise H1 − H0 (histogram `Total`) ∈ [(L+1) × 1,048,592 − 2 MiB, (L+1) × 1,048,592 + 4 MiB]. Retained copies counted
>   from source: the payload array once per accepted call (held by the stub, reached from the `CallRunner` in the deque or
>   in the handler); `LinkedBlockingDeque` nodes, `ProbeCall`, proxy and handler objects ≈ 150 B per call (≤ 0.06 MiB at
>   L = 400); rejected calls unreachable. Allowance −2 MiB / +4 MiB: logging and `jcmd` attach objects, classes loaded
>   after H0, histogram rounding (none: exact).
> - **F** (fifo control): accepted = L + 1, `getQueueLength()` = L for every L (heap recorded only).
> - **UB** (unblocked control): queue length after the settle = 0 and ran + dropped = accepted (heap and rejections recorded only).
> - **U3** (D = 16): L = 100: 100 ≤ final size ≤ 115 and maximum seen ≤ 115; L = 250 and L = 400: final size = maximum seen = L;
>   all L: no sample above `capacity`, and queued + rejected = 1,600.
> - **U4** from L = 100: initial queue 100 (hard limit 250); after resize to 200: limit 200, **100 of the 300 new calls
>   accepted and 200 rejected**, queue 200 (the filed "100 of the 300 new calls are rejected" contradicts its own 100 → 200
>   growth and the cluster row B3f "B: 200"; arithmetic fix, not reading-dependent); after resize to 400: limit stays 200,
>   0 accepted, 300 rejected, queue 200, one WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250`.
>   From L = 300: initial queue 300 (hard limit 300); after resize to 400: limit stays 300, 0 accepted, 300 rejected,
>   queue 300, one WARN `… capacity 300`.
> - **Verdict mapping:** every band above met (and `O41-HOLD … handlerEntered=true` for every held arm) → **Confirmed —
>   caps**. U1 accepts more than C, U2 queue > L or accepted > L + 1, U3 above `capacity`, or U4 limit above the hard limit
>   (queue > 250 from 100, > 300 from 300) → **Refuted** (B2g rows 2–4, 6). All count bands met but a U2 heap band missed
>   → **Partial — caps** (B2g row 7: memory link unclear at unit level; does not settle). A held arm whose handler never
>   entered, or accepted < L + 1 for every L → **Not confirmed (invalid setup)** (B2g row 8). Any other count miss (for
>   example a control band) → **Partial**.
"""

A4 = """
> **Stage-4 amendment A4 (2026-12-08, runbook; B3a, B3e).** Environment as run (harness `cluster-run.sh`):
> - **Distribution:** the node's built `/mydata/jingsong-s4-hbase/hbase-2.6.7` (same source, `-Dhadoop.profile=3.0`,
>   environment.md §3) copied to the run folder `…-run1/cluster/hbase`; no rebuild, no `mvn install`. `$R` is
>   `/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity-run1/cluster`.
> - **Classpath:** `bin/hbase classpath` gives the shaded *client* classpath, on which `GatePutObserver` does not compile.
>   Compile and run QFill with `hbase --config $R/conf-master --internal-classpath classpath`, log4j jars prepended.
> - **JVM options:** both conf dirs set `HBASE_OPTS=-XX:+UseG1GC` (when `HBASE_OPTS` is unset `bin/hbase` adds CMS on
>   JDK 8, which conflicts with the RS's G1); conf-master `HBASE_HEAPSIZE=1g` (stated, the shipped default is 30 GiB);
>   conf-rs as filed (`HBASE_HEAPSIZE=2g`, `-Xms2g -XX:+UseG1GC`) plus `-XX:NativeMemoryTracking=summary` and a GC log.
>   `HBASE_LOG_DIR`/`HBASE_PID_DIR` are exported by the script per arm (`$R/out/<arm>/`, `$R/pids`).
> - **Restart:** every arm is a **full** restart (ZooKeeper, master, RS via `hbase-daemon.sh --config …`; stop with
>   `hbase master stop --shutDownCluster`, then ZooKeeper, waiting on each JVM pid) on the same data dir, instead of
>   restarting only the RS; the per-arm `conf-rs` differs only in L and `max.callqueue.size`.
> - **Table:** created once with `DisabledRegionSplitPolicy` (one region whatever is written after a release) plus the gate
>   coprocessor as filed.
> - **QFill:** `-Xmx4g -XX:MaxDirectMemorySize=4g` (the 2 MiB size control sends 1.2 GiB); one shared random value array
>   for all puts (content is irrelevant; the client holds one copy); the region location is fetched once before the burst;
>   hold < 0 means sequential puts (warm-up only). `jps` checks are replaced by `ps -eo user,pid,comm | awk '$3=="java"'`.
"""

A5 = """
> **Stage-4 amendment A5 (2026-12-08, workload timing and observables; B3c-B3e).** Per arm, after the RS is up with 3
> regions (`hbase:meta`, `hbase:namespace`, `qtest`) and the config is checked (A7 validity): a **discarded warm-up** with
> the gate absent, **sequential** (20 × 1 KiB, then 2 × 1 MiB puts, all must succeed: the instrument check of 10:02 MST
> sent 20 concurrent warm-up puts and one got `CallQueueTooBigException` at L = 10, the one handler being slower than the
> burst); 15 s idle; baseline **B0**; `touch gate`; QFill at t0 (N = 600 unless stated, `holdSeconds` 120); readings **P**
> at t0 + 60 s and **P2** at t0 + 100 s; `rm gate` at t0 + 120 s; QFill exit; **DRAIN** 15 s later; stop.
> - **Memory reading (B0, P, P2, DRAIN):** `jcmd <rs> GC.run` twice, then `GC.class_histogram` (`Total` = live heap after a
>   full GC; `[B` recorded) and `VM.native_memory summary` (`Internal` committed); `VmRSS` recorded only. **ΔM = Δ`Total` +
>   Δ`Internal`.** Reason (source, not a reading): with `hbase.netty.rpcserver.allocator=heap`, HBase's
>   `HeapByteBufAllocator` (`HeapByteBufAllocator.java:33-53`) is a pooled allocator whose `isDirectBufferPooled()` is true,
>   so Netty's `ioBuffer()` (socket reads, and the first cumulation of a frame) returns **pooled direct** buffers; only
>   cumulation re-allocations through `alloc.buffer()` are heap. Netty (shaded 4.1.131) allocates direct chunks with
>   `Unsafe.allocateMemory`, which NMT counts under `Internal` on JDK 8. A `[B`-only reading would miss frames held
>   off-heap. Resolution: histogram exact bytes; NMT 1 KB.
> - **JMX** (`jmxread.py --loop 1`, every 1 s through the arm): `numCallsInGeneralQueue`, `queueSize`,
>   `numActiveGeneralHandler`, `exceptions.callQueueTooBig`, `numGeneralCallsDropped`, `numLifoModeSwitches`,
>   `memStoreSize`. Values are cached up to 10 s, so a band on a gauge uses every sample in its window, never one read.
> - **Windows:** main arms: count window [t0 + 30 s, gate off); client counters: every QFill HOLD line with epoch in that
>   window. Online arm: A at t0 (600, hold 330); `update_config` to 200 at ≈ t0 + 45; B at t0 + 90 (300); `update_config`
>   to 400 at ≈ t0 + 135; C at t0 + 180 (300); readings PA/PB/PC at t0 + 45/135/225; gate off at t0 + 335; windows A
>   [t0 + 30, update200), B [B start + 30, update400), C [C start + 30, gate off).
> - **Recorded only** (no band): `numGeneralCallsDropped`, `numLifoModeSwitches`, P2, DRAIN, `VmRSS`, `[B` alone, CoDel
>   drops after release, warm-up outcomes, the master and ZooKeeper JVMs.
"""

A6 = """
> **Stage-4 amendment A6 (2026-12-08, frozen cluster bands; B3f, B3g).** S1 = request bytes of a 1 MiB put ∈
> [1,048,576, 1,049,600] (header + `MutateRequest` overhead measured at ≈ 135 B per 1 KiB put in the instrument check);
> S2 (2 MiB values) ∈ [2,097,152, 2,098,176].
> **Retained copies per queued request, counted from source before the freeze.** The frame is `readRetainedSlice` of the
> `ByteToMessageDecoder` cumulation (`NettyRpcFrameDecoder.java:103`); the param is parsed with aliasing
> (`ServerRpcConnection.java:400-413`), so a heap frame's value is not copied (a direct-backed frame may be copied once
> through `ByteInput`, ≤ 1 MiB for those few frames). The cumulation grows by `calculateNewCapacity` (next power of two up to
> 4 MiB), so a 1 MiB + ε frame sits in a 2 MiB buffer (a 2 MiB + ε frame in a 4 MiB one); while a slice is retained the
> buffer is neither compacted nor re-allocated (`refCnt() > 1`), and the next frame goes into its tail or into a new buffer
> (`expandCumulation`), so each queued frame keeps about one such buffer alive: r ≈ 2.0, never below 1.0 (its own bytes).
> Pooled chunks are 4 MiB (page 8 KiB, maxOrder 9). The filed r range **1.0-2.2** is kept. **Allowance:** −16 MiB (chunks
> the warm-up created and the burst reuses; baseline garbage freed later, lessons of orders 2/7), +32 MiB (one partly used
> chunk per pool kind, 2 × 4 MiB — the instrument check saw one new 4 MiB heap chunk for 5 small queued puts; per-call
> objects ≈ 2 KB × 401 ≈ 0.8 MiB; RS heap drift and NMT `Internal` noise over 60 s).
> - **C1 count:** `numCallsInGeneralQueue` = L in every sample of the window and ≤ L in every sample of the arm.
> - **C2 disallow:** server `exceptions.callQueueTooBig` (P − B0) = 599 − L; every client HOLD line in the window:
>   `rejected_tooBig` = 599 − L, `pending` = L + 1, `done_ok` = 0, `other` = 0.
> - **C3 bytes accounted:** `queueSize` at every sample in the window ∈ [(L+1) × S1min, (L+1) × S1max].
> - **C4 memory:** ΔM(P − B0) ∈ [(L+1) × 1.0 MiB − 16 MiB, (L+1) × 2.2 MiB + 32 MiB].
> - **C5 linearity:** least-squares slope of ΔM against (L + 1) over the five arms ∈ [1.0, 2.2] MiB per slot and R² ≥ 0.95.
> - **C6 memstore control:** `memStoreSize` in every window sample = its B0 value.
> - **Online (L 100 → 200 → 400, capacity 250):** O1 count = 100 in window A, 200 in B, 200 in C (never > 250); O2 client
>   rejections A = 499 (pending 101), B = 200 (pending 100), C = 300 (pending 0), server `callQueueTooBig` (PC − B0) = 999;
>   one WARN `Requested soft limit 400 exceeds queue hard limit/capacity 250`, none before update 400; O3 ΔM(PC) − ΔM(PB)
>   ≤ +24 MiB (300 more requests arrive, nothing more is held).
> - **Positive control PC** (L = 400, `max.callqueue.size` = 104,857,600): byte check `totalRequestSize + callQueueSizeInBytes
>   > max` (`ServerRpcConnection.java:581-590`) admits 99 calls of S1 > 1 MiB (1 running + **98 queued**): count = 98 in the
>   window, client `rejected_tooBig` = 501 (pending 99), server `callQueueTooBig` = 501, ΔM ∈ [99 × 1.0 MiB − 16 MiB,
>   99 × 2.2 MiB + 32 MiB].
> - **Size control SC** (L = 100, 2 MiB values): count = 100, client `rejected_tooBig` = 499 (pending 101), server 499,
>   `queueSize` ∈ [101 × S2min, 101 × S2max], ΔM ∈ [101 × 2.0 MiB − 16 MiB, 101 × 4.4 MiB + 32 MiB].
> - **Verdict mapping:** validity (A7) and C1-C6, O1-O3, PC and SC all met → **Confirmed — caps**. Count above L (D = 1) or
>   above capacity, rejections fewer than predicted, or an online plateau above 250 → **Refuted** (B3g rows 2, 4). Counts
>   met but ΔM above a C4/PC/SC upper bound, slope > 2.2, or O3 > 24 MiB → **Refuted for memory** (B3g row 3; effect: does
>   not cap the memory). Counts met and memory within the upper bounds, but a lower bound, R², C3, C6, or a control count
>   missed → **Partial — caps** (does not settle). Plateau < L for every L, gate not holding (`numActiveGeneralHandler` ≠ 1
>   in a window), `queueSize` near 1 GiB, or validity failed → **Not confirmed** (B3g rows 6, 7).
"""

A7 = """
> **Stage-4 amendment A7 (2026-12-08, validity checks; B3d).** Per arm before the warm-up: the RS log line
> `Instantiated default.FPBQ.Codel with queueClass=class org.apache.hadoop.hbase.ipc.AdaptiveLifoCoDelCallQueue; numCallQueues=1, maxQueueLength=<L>, handlerCount=1`,
> `Using org.apache.hadoop.hbase.ipc.HeapByteBufAllocator for buffer allocation`, the RS `/conf` values of the eight
> conf-rs keys, and the RS command line (`-Xmx2g -Xms2g -XX:+UseG1GC -XX:NativeMemoryTracking=summary`). In each window
> `numActiveGeneralHandler` = 1 (the gate holds the handler). A failed check makes the arm invalid (Not confirmed).
"""

A8 = """
> **Stage-4 amendment A8 (2026-12-08 12:55 EST, runbook defect D1 found in cluster attempt 1; B3b online sub-run, B3e
> step 5, B3f online row; the cluster tier restarts from its beginning).** As filed, step 5 sends `update_config` while the
> gate holds the only general handler and the queue is full. `RSRpcServices.updateConfiguration`
> (`RSRpcServices.java:3911-3921`) has no `@QosPriority`, so the admin RPC is `NORMAL_QOS` and is dispatched to the same
> general executor: with the queue full it is refused with `CallQueueTooBigException` (with the queue not full it would
> wait behind the gated handler), so the step cannot run as written; this follows from source and does not depend on a
> reading. **Fix:** each `update_config` is sent between fills, with the gate off and the queue drained (handler free).
> The online sub-run becomes three fills of 600 × 1 MiB, each held 60 s by the gate (readings at + 45 s, gate off at
> + 60 s): **A** at L = 100; then `conf-rs` L = 200 and `update_config`; **B**; then L = 400 and `update_config`; **C**.
> The claim and the count predictions are unchanged (plateau 100 → 200 → 200, one WARN `Requested soft limit 400 exceeds
> queue hard limit/capacity 250`); the client numbers follow mechanically from 600 per fill: **A 499 rejected / 101
> pending, B 399 / 201, C 399 / 201**; server `callQueueTooBig` cumulative 499 / 898 / 1297; validity adds "two
> `Reloading the configuration from disk.` lines in the RS log" (both updates applied); O3 unchanged
> (ΔM(PC) − ΔM(PB) ≤ +24 MiB). The other arms and every other band are unchanged. Instrument defect D2 fixed at the same
> time: `analyze.py` read the `QFILL HOLD_END` marker line as a counter line (it crashed on attempt 1's online data); it
> now reads only `QFILL HOLD|SENT|FINAL` counter lines (known-answer cases added). Attempt 1's readings are kept in the
> results file as a void attempt and are not used for the verdict.

"""

def insert_after(s, anchor, text):
    i = s.index(anchor)
    j = s.index("\n", i + len(anchor))
    # insert after the end of the paragraph/list that starts at anchor: find next blank line followed by '**' or '#'
    k = s.find("\n\n", i)
    return s[:k + 1] + text + s[k + 1:]

def insert_before(s, anchor, text):
    i = s.index(anchor)
    return s[:i] + text.lstrip("\n") + "\n" + s[i:]

s = open(sys.argv[1]).read()
s = insert_before(s, "**B2b. Knobs.**", A1)
s = insert_before(s, "**B2f. Predictions.**", A2)
s = insert_before(s, "**B2h. Controls.**", A3)
s = insert_before(s, "**B3b. Knobs.**", A4)
s = insert_before(s, "**B3f. Predictions**", A5 + "\n" + A7)
s = insert_before(s, "**B3h. Controls.**", A6)
if len(sys.argv) > 3 and sys.argv[3] == "--with-A8":
    s = insert_before(s, "**B3h. Controls.**", A8.rstrip("\n") + "\n")
open(sys.argv[2], "w").write(s)
