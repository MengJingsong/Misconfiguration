#!/usr/bin/env python3
"""Stage-4 o55: insert the dated pre-freeze amendments A1-A8 into case-amended.md (copy of the case file as filed).
Each block is inserted right before the anchor line it amends. Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys
src, dst = sys.argv[1], sys.argv[2]
t = open(src).read()
RUNDIR = "/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes-run1"
B = {}
B["**B2b. Knobs.**"] = f"""> **[A1, stage 4, 2026-12-08, before any reading — B2a/B2e runbook]** Build and run commands as run on `pc89`:
> `$RUN = {RUNDIR}`; the source copy `$RUN/src` is made with `copy-source.sh pc89:$RUN/src` (environment.md §2), and
> **no `mvn install`** is run from it: the hbase-* `2.6.7` artifacts come from the node's setup build in `~/.m2`
> (`mvn install` from a case copy is forbidden). Each arm is
> `mvn -B -pl hbase-server test -Dtest=TestCallQueueSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dcq.cap=<cap> -Dcq.calls=64 -Dcq.value=4194304 -Dcq.arm=<arm>`
> (online Maven; `-PrunMediumTests` is not needed: `-Dtest` selects the class; checked in the pre-freeze runs, surefire
> `Tests run: 1`). The default surefire argLine is kept (`-Xmx2200m`; read inside the test: `xmx = maxDirect =
> 2 051 014 656 B`). Script: `harness/unit-run.sh` (`precheck`, then `arm <name> <cap>`); outputs `$RUN/unit/<arm>/`.
>
> **[A2, stage 4, 2026-12-08, before any reading — B2a test listing]** The probe that runs is
> `harness/TestCallQueueSizeCap.java`, the listing above with these changes (no change to the claim or the workload):
> (1) the observer holds only rows starting with `r` (the measured load); (2) a **discarded sequential warm-up** of 3 ×
> 4 MiB puts (rows `w0..w2`, not held, same `Connection`) runs before every baseline (orders 2, 7: a fresh JVM's first
> baseline is not clean); (3) a real-resource reading, `PooledByteBufAllocator.DEFAULT.pinnedDirectMemory()` of the shaded
> Netty that `NettyRpcServer` uses by default (`NettyRpcServer.java:313-316`), after the warm-up (`pin0`) and at the
> plateau (`pinPlateau`); (4) client rejections are split by message (`byteMsg`: "max.callqueue.size too small",
> `countMsg`: "too many items queued"), and `enteredAtPlateau` is read before the release; (5) the `CQRESULT` line is
> printed before the assertions; the frozen bands are applied by `harness/analyze_unit.py`, not by the assertions.

"""
B["**B2g. Readings.**"] = f"""> **[A3, stage 4, 2026-12-08, before any reading — B2d/B2f: the real resource and exact bands]**
> *Retained copies traced in the source (lesson: count every retained copy).* A request frame is
> `F = 4 + S` bytes on the wire, S = 4 194 304 + h. `NettyRpcFrameDecoder` (extends `ByteToMessageDecoder`) keeps the
> bytes in one cumulation buffer; the shaded Netty 4.1.131 `MERGE_CUMULATOR` grows it through
> `AbstractByteBufAllocator.calculateNewCapacity` (doubling up to the 4 MiB threshold, then 4 MiB steps), so a buffer
> that holds one whole frame has capacity **8 MiB**; `in.readRetainedSlice(S)` (`NettyRpcFrameDecoder.java:103`) pins
> that buffer until the call's `callCleanup` (`NettyServerRpcConnection.java:86`) releases it after the call ran
> (`CallRunner.java:156`). Two frames never share one buffer (2F > 8 MiB), and a shared cumulation is copied
> (`expandCumulation`) before the next frame grows in it, so each admitted call pins exactly one 8 MiB buffer. 8 MiB is
> above the pool's chunk size (4 MiB, `chunkSize` printed by the probe), so it is a *huge* allocation, exact-sized and
> counted exactly by `pinnedDirectMemory()`. Rejected frames are released once their error response is written
> (`ServerCall.done`), so none is held at the plateau. The param aliases that buffer (`cis.enableAliasing(true)`), so a
> queued call has no heap copy of the value; a *running* call does (`ProtobufUtil.toPut`, `ProtobufUtil.java:710`,
> `toByteArray()`): heap is not banded. The client in this JVM has sent everything at the plateau (its request buffers
> are released after the write), so it pins nothing.
> *Frozen bands per arm* (P = 8 MiB = 8 388 608 B; S = plateau/admitted; N = floor(L/S) when K·S > L, else N = K = 64):
> S in (4 194 304, 4 194 816]; `admitted == N`; `max <= L` (U1–U3); `plateau + S > L` (U1–U3); plateau in
> admitted × [4 194 304, 4 194 816]; `rejectedAtPlateau == cqtb == byteMsg == K − N`; `countMsg == 0`; `ok == N`;
> `other == 0`; `after == 0`; `enteredAtPlateau == min(4, N)`; **ΔPin = pinPlateau − pin0 in [N·P − 1 MiB, N·P + 1 MiB]**
> (allowance: live small buffers of either side, `pin0` was 5.6 KB in the pre-freeze runs; the instrument is exact
> to the byte for live buffers). Main series: ΔPin(U1) < ΔPin(U2) < ΔPin(U3) < ΔPin(U4) and ΔPin(U1) < 0.8·ΔPin(U4).
> Predicted ΔPin: U1 7·P = 56 MiB, U2 15·P = 120 MiB, U3 31·P = 248 MiB, U4 64·P = 512 MiB, i.e. ≈ 2.0 × S per held
> call (the held direct memory is ≈ 2 × L, not L). Recorded only: `dm0/dmPlateau` (`usedDirectMemory`, chunk-granular),
> `pinAfter`, `plateauAfterMs`, `q0`. Pre-freeze instrument check (not a reading of U1–U4): IC1 (L = 16 MiB, K = 8)
> and IC2 (L = 1 GiB, K = 8) gave 8.000 MiB per admitted call, 3 and 8 admitted (`run1/prefreeze/unit/`).

"""
B["**B2h. Controls.**"] = """> **[A4, stage 4, 2026-12-08, before any reading — B2g rows made exhaustive]** `harness/analyze_unit.py` applies A3's
> bands and maps them to these rows, in this order: a missing or malformed `CQRESULT` → **Not confirmed**; `other > 0`
> → **Not confirmed** (invalid run, the filed "timeouts invalid the run"); `max > L` → **Refuted**; `after != 0` →
> **Refuted** (drifting accounting); operand capped but ΔPin(U1) ≥ 0.8·ΔPin(U4) → **Refuted** at the resource level
> (counter capped, memory not); U4 rejects → **Not confirmed** (does not discriminate); admitted ≪ N by another
> limit → **Not confirmed**; every band PASS → **Confirmed — caps**; otherwise **Partial — caps** (a band missed; does
> not settle).

"""
B["**B3b. Knobs.**"] = """> **[A5, stage 4, 2026-12-08, before any reading — B3a load client]** `harness/cp/CqLoad.java` is the listing above
> with: the outcome classifier walks the whole cause chain (class names and messages; the sync `Table` wraps the
> rejection as `RetriesExhaustedException` → `CallQueueTooBigException` → `RemoteWithExtrasException`, seen in the
> pre-freeze unit run); an optional 5th argument is the row prefix (warm-up rows `w-…`); `PROGRESS`/`CQLOAD` lines carry
> the epoch in ms; the first message of each outcome class is printed once (`FIRST …`). `HoldPutObserver` is the listing
> with the HOLD default set to `$RUN/hold` (and `-Dcq.hold=$RUN/hold` on the RegionServer).

"""
B["**B3f. Predictions**"] = f"""> **[A6, stage 4, 2026-12-08, before any reading — B3a/B3e runbook]** As run (`harness/cluster-run.sh`, on `pc89`):
> no `mvn clean install`/assembly from the case copy (forbidden); the node's built distribution is copied per case to
> `$RUN/hbase` (environment.md §4). One conf dir `$RUN/cluster/conf` per B3a (ports 2281/16100/16110/16120/16130,
> `*.period=1`, `HBASE_HEAPSIZE=2g`, `HBASE_OFFHEAPSIZE=3g`, NMT summary), plus `hbase.master.handler.count=30` (the
> 4-handler setting is meant for the RegionServer) and a GC log. The `HoldPutObserver` class is put in `$RUN/hbase/lib`
> and attached as `'|HoldPutObserver|1001|'` (no per-region jar class loader); the table is created with
> `DisabledRegionSplitPolicy` (one region; up to 384 MiB is written after the release). Each arm: wipe data, start ZK,
> master, RS; create the table; a **discarded warm-up** `CqLoad cq 8 1 4194304 w` without hold (8 ok expected; 8·S
> fits under every arm's L); 10 s; JMX sampler every 1 s; `MEM B0` (2 × `GC.run`, live histogram, NMT summary,
> VmRSS); hold on; `CqLoad cq 8 12 4194304 r` at t0; `MEM P` at t0 + 45 s; hold off at t0 + 60 s; wait for CqLoad;
> 15 s; `MEM DRAIN`; drop the table; stop RS, master, ZK; wipe. The `VM.native_memory baseline`/`summary.diff` of B3e is
> replaced by the two summaries B0 and P (same quantity). Pre-freeze instcheck arms IC (L = 48 MiB, 8 × 2) and ICN
> (L = 2 GiB, 8 × 2) and ICC (L = 2 GiB, `max.callqueue.length` = 8, 8 × 2) exercised every band once
> (`run1/prefreeze/cluster/`; a first IC at L = 32 MiB is kept as `IC-attempt1-L32MiB`: its warm-up of 8 concurrent
> 4 MiB puts did not fit under 32 MiB, so IC was moved to 48 MiB; the main arms' smallest L is 64 MiB).

"""
B["**B3g. Readings.**"] = """> **[A7, stage 4, 2026-12-08, before any reading — B3d/B3f exact bands and the real-resource instrument]**
> The ΔD instrument is **NMT `Internal` committed** of the RegionServer (Netty's no-cleaner direct buffers are
> `Unsafe.allocateMemory`, NMT `Internal` on JDK 8; KB resolution): ΔD = Internal(P) − Internal(B0). `nettyDirectMemoryUsage`
> (chunk-granular `usedDirectMemory`) is recorded only. Retained copies, from the source as in A3: each admitted call
> pins one 8 MiB cumulation buffer (huge allocation, exact); rejected frames are released after the error response;
> the 4 running puts also hold a heap copy of the value (`ProtobufUtil.toPut`) and the RS report dumps running tasks
> to text (order 44): heap is **recorded only** (the filed "Heap shows no comparable step" is not a band).
> admitted = `numCallsInGeneralQueue + numActiveGeneralHandler` at the plateau (last numeric JMX sample in
> [t0 + 30 s, hold off); NA samples skipped). **Frozen bands per arm** (K = 96, SLO = 4 194 304, SHI = 4 194 816):
> every arm: queueSize plateau in admitted × [SLO, SHI]; client `ok == admitted`, `other == 0`; queueSize after the
> drain `== 0`; **ΔD in [admitted·8 MiB − 8 MiB, admitted·8 MiB + 64 MiB]** (allowance: −8 MiB for pooled chunks freed
> against B0; +64 MiB for up to two new 4 MiB pool chunks in each of the 8 event-loop arenas). C1–C3 (byte cap):
> N = floor(L/SHI) = 15 / 31 / 63, admitted in [N, N + 7] (race, A3 a), max queueSize over the hold ≤ L + 7·SHI, client
> `byteCap == K − admitted`, `countCap == 0`. C4: admitted == 96, `byteCap == countCap == 0`. C5: admitted in
> [12, 19], `byteCap == 0`, `countCap == K − admitted`. Relations: ΔD(C1) < ΔD(C2) < ΔD(C3) < ΔD(C4) and ΔD(C1) <
> 0.8·ΔD(C4). Predicted ΔD with no race: C1 120 MiB, C2 248 MiB, C3 504 MiB, C4 768 MiB, C5 96 MiB (≈ 2.0 × S per held
> call). Recorded only: heap (live histogram Total, `[B`), VmRSS, `nettyDirectMemoryUsage`, the `exceptions.callQueueTooBig`
> metric delta (it counts both caps), plateau stability, ΔD per admitted call as a multiple of S (B3g row 4 note when
> > 2.5).

"""
B["**B3h. Controls.**"] = """> **[A8, stage 4, 2026-12-08, before any reading — B3g rows made exhaustive]** `harness/analyze_cluster.py` applies A7's
> bands and maps them, in this order: a missing or failed reading → **Not confirmed**; config not as set or warm-up
> not 8 ok → **Not confirmed** (invalid arm); `other > 0` → **Not confirmed** (interference); C5 admitted outside
> [12, 19] → **Not confirmed** (instruments/setup wrong); in C1–C3 max queueSize > L + 7·S or no byte-cap rejection →
> **Refuted**; ΔD(C1) ≥ 0.8·ΔD(C4) → **Refuted** (counter capped, memory not); ΔD(C4) ≤ ΔD(C3) → **Not confirmed**
> (does not discriminate); every band PASS → **Confirmed — caps**; otherwise **Partial — caps** (does not settle).

"""
for anchor, block in B.items():
    i = t.find("\n" + anchor)
    assert i >= 0 and t.count("\n" + anchor) == 1, anchor
    t = t[:i + 1] + block + t[i + 1:]
open(dst, "w").write(t)
print("amended:", len(B), "blocks")
