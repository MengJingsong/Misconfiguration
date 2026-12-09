#!/usr/bin/env python3
"""Stage-4 o54: write the audit amendments A1-A8 (2026-12-08) into case-amended.md, each placed right after the
subsection it changes. Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys
src, dst = sys.argv[1], sys.argv[2]
t = open(src).read()
A = {}
A["**B2a."] = """> **A1 (stage-4 audit, 2026-12-08) — reading of B1.** "Request size" in B1 is read as the bytes one queued request
> pins in the RegionServer, counted from source: the Netty frame is a `readRetainedSlice` of the decoder's cumulation
> buffer (`NettyRpcFrameDecoder.java:103`), which grows by powers of two (`calculateNewCapacity`, threshold 4 MiB), so a
> 1 MiB + ~0.2 KiB put frame pins one 2 MiB buffer (2,097,152 B; r = 2.0); the parsed request aliases it
> (`ServerRpcConnection.java:400-413`). The filed B3f "nettyDirectMemoryUsage − baseline ≈ (L+4)–2(L+4) MiB" already
> allows r ≤ 2. The bound tested is therefore memory ≤ numCallQueues × (L + running) × pinned bytes per request and
> moving with L. The claim, the knob and the conclusions are unchanged.

"""
A["**B2b."] = """> **A2 (stage-4 audit, 2026-12-08) — B2a runbook.** Replaces the build line: the source copy is made with
> `copy-source.sh pc99:<run>/src` (rel/2.6.7 from the repository, local disk); **no `mvn install`** (it would overwrite the
> shared `~/.m2`; all modules are already there as 2.6.7). The probe is copied to
> `hbase-server/src/test/java/org/apache/hadoop/hbase/ipc/TestO54CallQueueLength.java` (stage-4 harness) and run online:
> `mvn -B -pl hbase-server test -Dtest=TestO54CallQueueLength -Dhadoop.profile=3.0 -Dsurefire.Xmx=2g -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false` (no `-DargLine`: it would replace `${hbase-surefire.argLine}`), then the upstream
> `TestSimpleRpcScheduler` the same way as a regression reference (recorded only). Results are read from the surefire
> counts, not Maven's exit code. Script: `unit-run.sh` (precheck = test-compile; instcheck = reduced mode with values outside
> the design, `-Do54.mode=instcheck`; run).

"""
A["**B2f."] = """> **A3 (stage-4 audit, 2026-12-08) — B2c–B2e instruments and procedure.** (i) Heap is read TLAB-free with
> `jcmd <own pid> GC.class_histogram` (live objects after a full GC; `System.runFinalization()` + `System.gc()` twice
> first), `Total` bytes, instead of `MemoryMXBean…getUsed()` (TLAB/eden-granular; orders 16, 26). (ii) A discarded warm-up
> arm W (L0 = 100, 400 × 1 MiB, drained) runs first; every baseline is taken after it (order 7). (iii) Step 2 adds a
> reading after each drain (`clear()` + GC) against that step's baseline — the B2h drain control, now banded. (iv) Step 3
> uses one baseline (empty executor, before 3a) for every row a–g; 3g (drained, limit 0) is the step-3 drain control.
> (v) Step 4 dispatches `FatCall(0)` (a count-only race; a 1 MiB allocation per call would only slow the threads), with a
> fresh executor per repeat and a `CountDownLatch` start. (vi) The step-3d hard-limit refusal is read from the
> `RpcExecutor` WARN line in the surefire output (`Requested soft limit 400 exceeds queue hard limit/capacity 250`).
> Retained bytes per queued call, counted: `byte[1048576]` 1,048,592 B + `FatCall` 40 B + `LinkedBlockingQueue$Node` 24 B
> = **1,048,656 B**; nothing else is retained (null server: no size accounting; no Mockito).

"""
A["**B2h."] = """> **A4 (stage-4 audit, 2026-12-08) — B2f/B2g frozen bands and verdict mapping** (script `analyze_unit.py`).
> Counts exact as B2f: S1 3/100/250; S2 accepted = queueLen = min(400, L0), hard = max(L0, 250), first refusal at
> call L0 + 1; S3 a 100/100, b 0/100, c 20/20, d limit stays 20 and 0/20, e 220/240, f limit stays 240, g limit 0 and 0/0;
> S4 queueLen ∈ [50, 57] in all 20 repeats. Heap (every S2 and S3 row): Δ`Total` = queueLen × 1,048,656 B ± 16 MiB (the
> filed tolerance; covers surefire/JUnit/logging live objects between two readings, measured < 0.2 MiB in the instrument
> check). Drain rows: queueLen 0 and |Δ| ≤ 16 MiB. WARN line for 400: exactly 1. Not banded (recorded only): W, the
> `[B` and `FatCall` columns, `TestSimpleRpcScheduler`.
> **Verdict mapping.** Not confirmed (invalid) if the surefire counts are not 1/0/0/0, `O54-END` or an expected line is
> missing, or a 1 MiB row with ≥ 50 accepted calls retains < 50 % of its payload (the B2g "heap flat" row: test bug).
> Refuted — does not cap if a single-threaded count exceeds its limit, the step-3d guard fails (limit 400 or accepted > 0),
> an online change is not applied (limit after `resizeQueues(20/240/0)`, step e accepted < 220), the race exceeds 57, or
> a heap Δ exceeds queueLen × 1,048,656 B + 16 MiB. Partial — caps on any other miss (step 3b eviction — trace wrong, claim
> holds, B2g row 3; step f; a lower-side heap or drain miss; the WARN count). Confirmed — caps if every band holds.

"""
A["**B3b."] = """> **A5 (stage-4 audit, 2026-12-08) — B3a runbook.** On pc99: the node's built distribution is copied into the run
> folder (`cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 <run>/cluster/hbase`; no new build); the coprocessor is compiled
> against `hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client one) and its jar put in
> the copy's `lib/` as filed. `start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails on these nodes: ZooKeeper,
> master and RegionServer are started with `hbase-daemon.sh --config <dir> start …` and stopped with `hbase master stop
> --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid. Two conf dirs: `conf-master` (common
> keys, `HBASE_MASTER_OPTS=-Xmx1g` as filed) and `conf-rs` (the filed keys + A7's allocator, `HBASE_REGIONSERVER_OPTS` as
> filed; `HBASE_OPTS` unset → CMS, the shipped default). Data: a fresh data dir per restart phase (replaces `truncate`;
> deleted after the phase). PE is the filed command plus `--splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy`
> (one region for the whole run: 8 MiB/s × 180 s would cross the 256 MiB first split of `SteppingSplitPolicy`), with
> `--config conf-master` and `HBASE_HEAPSIZE=3g`. A sequential warm-up per phase (the same PE command, 1 thread, 5 rows,
> below every limit) creates the table and warms the connection paths before the B0 reading. Script `cluster-run.sh`.

"""
A["**B3d."] = """> **A6 (stage-4 audit, 2026-12-08) — B3b/B3e online changes.** `updateConfiguration` has no `@QosPriority`
> (`RSRpcServices.java:3911-3916`), so the shell's `update_config` is a NORMAL_QOS call dispatched to the very general queue
> it is changing; with that queue at its limit it is refused with `CallQueueTooBigException` and competes with 300 PE
> threads for a free slot. The same RPC is therefore sent by `UpdateConf.java` (stage-4 harness) with the RPC header priority
> `ADMIN_QOS` = 100 (> `QOS_THRESHOLD` 10, `AnnotationReadingPriorityFunction.java:185-187`, `SimpleRpcScheduler.java:227`),
> which routes it to the priority executor; the server path is unchanged (`HRegionServer.updateConfiguration` →
> `resizeQueues`). Online phase ON, exact schedule from PE start t0 (PE runs 480 s): L = 200 at start; t0+90 s L = 20;
> t0+180 s L = 400; t0+270 s L = 240; each edits `conf-rs/hbase-site.xml` and then sends the RPC.

"""
A["**B3e."] = """> **A7 (stage-4 audit, 2026-12-08) — B3d instruments.** (i) `hbase.netty.rpcserver.allocator=unpooled` on the
> RegionServer: each frame is then one exact `Unsafe.allocateMemory` buffer, freed on release, and shows in NMT `Internal`
> committed (JDK 8) — the clean per-request instrument of order 51. With the default pooled allocator the frames sit in
> 4 MiB pool chunks (`nettyDirectMemoryUsage` counts whole chunks, freed chunks are kept), so a held 2 MiB buffer reads as
> 2–4 MiB. The count check is unchanged. `nettyDirectMemoryUsage` (pooled DEFAULT only) is recorded only. (ii) JMX is sampled
> every 1 s (values are refreshed at each ~10 s metrics snapshot; order 38); plateau = median over the window, max over
> the window. (iii) NMT `VM.native_memory summary` at B0 (idle, after the warm-up) and at fixed offsets (restart phases
> t0+120 s; ON t0+85, 175, 265, 460 s), each followed by `GC.class_histogram` (recorded only: `Total`, live
> `NettyServerCall`/`CallRunner` counts) and VmRSS (recorded only). (iv) The hard-limit refusal is read from the RS log WARN
> `Requested soft limit 400 exceeds queue hard limit/capacity 250`. Recorded only: the 60-s idle baseline, `numOpenConnections`,
> `numCallsInPriorityQueue`, memstore, NMT total, VmRSS, heap, PE output.

"""
A["**B3h."] = """> **A8 (stage-4 audit, 2026-12-08) — B3f/B3g frozen bands and verdict mapping** (script `analyze_cluster.py`).
> f = one put frame ∈ [1,048,576, 1,049,600] B; held = queued + running (4 handlers); each held frame pins 2 MiB of NMT
> Internal (A1, A7). Per window with limit L — restart phases D (key unset → 40), L10, L50, L200: [t0+60, t0+180);
> ON: S200 [60, 90), S20 [150, 180), S400 [195, 270), S240 [370, 470):
> **C1** median `numCallsInGeneralQueue` ∈ [L−2, L] (a handler may be between calls; 10-s snapshot);
> **C2** max ≤ L + 1 (one PE connection = one dispatching event-loop thread; +1 for any second connection, B1's overshoot);
> max taken over [t0, t0+190) (restart phases), [150,180), [195,270), [270,475) (ON);
> **C3** median `queueSize` ∈ [(L+2)·1,048,576, (L+5)·1,049,600] B;
> **C4** ΔI = NMT Internal(reading) − Internal(B0) ∈ [(L+1)·2 MiB − 4 MiB, (L+6)·2 MiB + 24 MiB]: −3 frames (queue at
> L−1, a handler between calls) and 4 MiB NMT/rounding; +2 frames (one cumulation being read, one refused frame awaiting
> its error response) and 24 MiB (the RS `ByteBuffAllocator` pool, ≤ 4 × 31 × 2 × 65 KiB = 15.7 MiB direct, allocated on
> first block reads during flush/compaction; one 4 MiB pooled Netty chunk of the RS's own RPC client; 4 MiB other native);
> **C5** `exceptions.callQueueTooBig` grows by ≥ 1 over the phase (the disallow branch; the byte cap cannot bind:
> (L+5)·f ≤ 246 MiB < 1 GiB).
> PC (L 200, byte cap 64 MiB; `ServerRpcConnection.java:581-590` admits while (held+1)·f ≤ 64 MiB → held ≤ 63, queued ≤ 59):
> C1 ∈ [56, 59], C2 ≤ 60, C3 ∈ [60·1,048,576, 67,108,864], C4 ∈ [116, 154] MiB, C5 ≥ 1.
> ON: exactly one WARN line for 400 (B3g row 5). The filed B3f "falls within ~25 s" and the "ratio ≈ 3.8" are covered by
> the per-L bands (recorded only).
> **Validity:** `Instantiated default.FPBQ.Fifo … numCallQueues=1, maxQueueLength=<L or 40>, handlerCount=4`; unpooled
> allocator line; `o54.SlowPutObserver loaded`; every UpdateConf `OK`; median `numActiveGeneralHandler` ≥ 3 per window
> (B3h: handlers busy); ≥ 20 valid samples per window (failed JMX reads dropped as missing); PE alive through the last window.
> **Verdict mapping.** Not confirmed if a validity item fails, or C1 is below its band while C5 fails (did not saturate,
> B3g row 3). Outside PC: C1 median > L, C2 max > L + 1, C4 above its band, or an ON segment not following (S20/S400
> median > 21, S240 median < 200) → Refuted — does not cap (B3g rows 2, 5). Any other miss (lower-side C1/C3/C4, C3 upper,
> C5, WARN, any PC band) → Partial — caps. All pass → Confirmed — caps.

"""
for anchor, text in A.items():
    i = t.index(anchor)
    t = t[:i] + text + t[i:]
open(dst, "w").write(t)
