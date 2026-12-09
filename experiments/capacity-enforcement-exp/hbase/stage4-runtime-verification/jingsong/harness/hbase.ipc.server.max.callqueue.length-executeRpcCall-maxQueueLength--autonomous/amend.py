#!/usr/bin/env python3
"""Stage-4 o44: write the audit amendments A1-A7 (2026-12-08) into a copy of the case file as filed.
Usage: amend.py <case-as-filed.md> <case-amended.md>. Each amendment is inserted next to the text it changes."""
import sys

R = "/mydata/jingsong-s4-hbase/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength-run1"

A1 = """
> **Stage-4 amendment A1 (2026-12-08, runbook; B2a).** Build and run as follows instead of the lines above. The source is
> the per-case copy made by `copy-source.sh pc72:%s/src` (never the shared tree); there is **no** `mvn install` (it
> would overwrite the shared `~/.m2` 2.6.7 artifacts, which already hold the node's full build). The test file
> (harness `TestFifoQueueLengthHeap.java`) is copied into that copy and run online with
> `mvn -B -pl hbase-server test -Dtest=TestFifoQueueLengthHeap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (harness `unit-run.sh`), then upstream `TestFifoRpcScheduler` the same way as a regression check (recorded only). The
> outcome is read from the surefire counts (Tests run / Failures / Errors) and the printed `O44-` lines, not from Maven's
> exit code. The fork uses the module default `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`, no GC flag: Parallel GC
> on JDK 8), as filed ("surefire's default").
""" % R

A2 = """
> **Stage-4 amendment A2 (2026-12-08, instruments and procedure; B2b-B2e).** One ordered JUnit 5 `@Test` (`testAll`;
> JUnit 5 does not fix method order), tags `RPCTests`, `SmallTests`, `RpcScheduler.Context` as an anonymous class (as in
> `TestFifoRpcScheduler`). Changes to the filed procedure:
> - **Heap reading.** `usedAfterGc()` (`MemoryMXBean…getUsed()` after `System.gc()`) is replaced by a TLAB-free reading:
>   `System.runFinalization()` + `System.gc()` twice, then this JVM's `jcmd GC.class_histogram` (JDK 8 `jcmd`, live
>   objects after a full GC), `Total` bytes (`[B` bytes recorded beside it). Resolution: exact bytes of live objects.
>   base = after `start()`, before the first dispatch; hold = 500 ms after the last attempt; release = after
>   `gate.countDown()` once `queueSize` is 0 (≤ 30 s), before `stop()`.
> - **Discarded warm-up arm W** (the same workload at L = 10) runs first; every baseline is taken after it.
> - **Arm order:** W, L = 1, 10, default (key unset), 50, 200, control 1000, then UC, then L = 0.
> - **Added arm UC (no-overshoot under concurrency):** L = 50, 16 threads × 25 attempts released by a barrier (400
>   attempts, 1 MiB payloads, handlers gated as in the U arms); after the threads join and 500 ms: accepted, rejected,
>   `queueSize`, executor queue, active. The largest `queueSize.get()` seen by any dispatcher is **recorded only**
>   (`getAndIncrement` makes the operand exceed L for an instant before a rejected call decrements it).
> - **L = 0 is recorded only** (side observation, not part of B1's claim): prediction kept (`start()` throws
>   `IllegalArgumentException`), reported in the results, not banded.
> - **No assertions** (an assertion would stop the method and lose the later arms): each arm prints one `O44-<arm>`
>   line; the frozen bands (A3) are applied by `analyze.py`, tested beforehand on known-answer inputs
>   (`known-answer.py`).
"""

A3 = """
> **Stage-4 amendment A3 (2026-12-08, predictions and readings; B2f, B2g). Frozen unit bands.** One `byte[1048576]` is
> 1,048,592 B in a histogram. Retained copies counted from source: each accepted task holds its payload once (the
> anonymous `CallRunner` subclass, reached from the `FifoCallRunner` wrapper in the `ArrayBlockingQueue` or from a
> handler's `Worker`); per task ≈ 100 B of objects (task, wrapper; the queue's array is allocated in `start()`, before
> base); a rejected task is unreachable once `dispatch` returns false (`FifoRpcScheduler.java:102-106`); each arm adds
> 2 handler threads and their `MonitoredRPCHandler` (`RpcServer.java:857-867`), a few KiB. Bands, per U arm with
> a = min(L, 400) (default L = 20):
> - **Counts (exact):** accepted = a, rejected = 400 − a, `queueSize` = a, executor queue = max(a − 2, 0), active =
>   min(a, 2), `queueSize` after release = 0; printed `maxQueueLength` = L (20 for default).
> - **Held heap** (hold − base, histogram `Total`) ∈ [a × 1,048,592 − 2 MiB, a × (1,048,592 + 256) + 4 MiB];
>   allowance −2 MiB / +4 MiB for the threads, statuses, logging and `jcmd` attach objects (no JVM/TLAB noise: the
>   reading counts live objects after a full GC). **Release** (release − base) ∈ [−3 MiB, +3 MiB].
> - **Slope** (least squares of held heap on accepted over the six U arms) ∈ [0.95, 1.05] MiB per call.
> - **UC:** accepted = 50, rejected = 350, `queueSize` = 50, executor queue = 48, active = 2.
> - **Verdict mapping:** every band met → **Confirmed — caps**. accepted > L or `queueSize` > L in any capped arm, or
>   UC accepted > 50 → **Refuted** (B2g row 2). Held heap of a capped arm ≥ 400 × 1,048,592 − 8 MiB while accepted = L
>   → **Refuted for memory** (B2g row 3). The control (L = 1000) held heap outside its band → **Not confirmed**
>   (instrument, B2g row 5). A printed `maxQueueLength` ≠ L or a missing/malformed line → **Not confirmed (invalid
>   setup)**. Any other band missed (a count short of a, a release or slope miss — B2g row 4 is the release miss) →
>   **Partial — caps** (does not settle).
"""

A4 = """
> **Stage-4 amendment A4 (2026-12-08, runbook and workload; B3a-B3c, B3e).** Environment as run (harness
> `cluster-run.sh`, `qtest/GateBypassObserver.java`, `qtest/QFill.java`, `jmxread.py`):
> - **Distribution:** the node's built `/mydata/jingsong-s4-hbase/hbase-2.6.7` (same source, `-Dhadoop.profile=3.0`,
>   environment.md §3) copied to `%s/cluster/hbase`; no rebuild, no `mvn install`, no assembly.
> - **Daemons:** pseudo-distributed on the local FS, started with `hbase-daemon.sh --config <dir> start
>   zookeeper|master|regionserver` (ssh to localhost fails on these nodes, so not `start-hbase.sh`), stopped with
>   `hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting on each JVM pid. **Two conf
>   dirs:** `conf-master` (ZooKeeper and master: `HBASE_HEAPSIZE=1g`, `HBASE_OPTS=-XX:+UseParallelGC`, no scheduler or
>   call-queue keys, so the master keeps its default `SimpleRpcScheduler` and does not read L; `hbase.catalogjanitor.interval`
>   and `hbase.balancer.period` = 3,600,000 ms so that no master chore sends an RPC to the gated RegionServer during an
>   arm) and `conf-rs` (the RegionServer keys of B3a as filed: `FifoRpcSchedulerFactory`, handler count 4, L,
>   `max.callqueue.size` 4 GiB (C2: 128 MiB), `SimpleRpcServer`, allocator pool off; `HBASE_HEAPSIZE=3g`,
>   `HBASE_OPTS=-XX:+UseParallelGC` (when `HBASE_OPTS` is unset `bin/hbase` adds CMS on JDK 8, which conflicts),
>   `HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseParallelGC -XX:NativeMemoryTracking=summary"` + a GC log). The
>   `hbase.master.rpc.scheduler.factory.class` line of B3a is not needed with two conf dirs.
> - **Restart:** every run (arm) is a full restart of the three daemons on the same data dir (B3b as filed).
> - **Table:** created once (`setup`) with `DisabledRegionSplitPolicy` (one region) and the coprocessor attached by
>   table attribute `|qtest.GateBypassObserver|1073741823|` (class in `lib/qtest-gate.jar` on the RS classpath).
>   Compile against `hbase --internal-classpath classpath` (the default `hbase classpath` is the shaded client one).
> - **Hold by a gate instead of a 500 ms sleep.** `GateBypassObserver.prePut` waits (50 ms polls) while the gate file
>   `%s/cluster/gate` exists, then calls `c.bypass()` as filed (no memstore/WAL growth). Reason (does not depend on any
>   reading): with a 500 ms sleep, 4 handlers and 128 retrying writers, held calls refill only after each completion
>   (every 125 ms) and rejected 4 MiB frames are being read and answered at every instant, so neither "held calls = L"
>   nor a heap reading at a histogram instant has an exact value to band; with a gate, H = 4 calls sit in `prePut` and
>   L − 4 in the `ArrayBlockingQueue` until the gate is removed, on the same path (`executeRpcCall`, line 103). The
>   throughput observable ("≈ 8 puts/s") is dropped with the sleep.
> - **Client:** `QFill` (one `AsyncConnection`; region location fetched before the burst; all N `Put`s of one shared
>   4 MiB value built before the burst, then N = 128 `AsyncTable.put` issued without waiting; `hbase.client.retries.number=0`
>   so every rejection is counted once, `hbase.rpc.timeout` = operation timeout = 900 s; counters every 5 s; classifies
>   a failure as tooBig when its cause chain holds `CallQueueTooBigException` or "Call queue is full", checked by
>   `QFill --selftest`). Client JVM `-Xmx4g -XX:MaxDirectMemorySize=4g`. N = 128 is the filed offered concurrency T.
>   The filed `QueueFiller` (128 synchronous writer threads with retries) is not used.
> - **Per arm:** boot; validity (A7); sequential discarded warm-up with the gate absent: 20 × 1 KiB and 3 × 4 MiB puts,
>   all must succeed; 15 s idle; then the A5 timeline.
""" % (R, R)

A5 = """
> **Stage-4 amendment A5 (2026-12-08, observables and timeline; B3d, B3e).** Per arm, t0 = start of the QFill JVM:
> - **B0** before the gate is created; gate on; QFill started at t0 (burst ≈ t0 + 3 s); **P** at t0 + 40 s; **P2** at
>   t0 + 70 s; gate removed at t0 + 90 s; the held calls then run (bypass) and QFill exits; **DRAIN** 15 s after it
>   exits (replaces "30 s after the load").
> - **Memory reading** at B0, P, P2, DRAIN: `jcmd <RS pid> GC.run` twice, then `GC.class_histogram` (a full GC; live
>   objects only); the reading is the histogram **`Total`** (all live heap objects), ΔM = reading − B0. `[B` bytes,
>   NMT `Internal`/total and `VmRSS` are **recorded only** (the request frames and the value copies are heap `byte[]`
>   with the pool off; NMT and RSS do not shrink).
> - **JMX** (`jmxread.py`, every 1 s from before B0 to after DRAIN): `numCallsInGeneralQueue`, `numActiveHandler`,
>   `queueSize` (bytes), `exceptions.callQueueTooBig`, `numOpenConnections`, `memStoreSize`, `regionCount`,
>   `ByteBuffAllocatorHeapAllocationBytes`, `ByteBuffAllocatorPoolAllocationBytes`. Held calls = `numCallsInGeneralQueue`
>   + `numActiveHandler`. **Window** = samples in [t0 + 20 s, t0 + 90 s) (JMX values can be cached ≤ 10 s; the burst
>   ends a few seconds after t0). JMX `queueSize` bytes, `numOpenConnections`, `memStoreSize` are recorded only.
> - **Client:** the last QFILL counter line before t0 + 90 s (gate on) and the FINAL line.
> - **Server rejection counter:** `exceptions.callQueueTooBig` at DRAIN minus at B0.
> - **Arms (B3b):** A (L = 16), D (key removed: 4 × 10 = 40), B (48), C (96), C1 (1000, cap not binding), C2 (1000 and
>   `max.callqueue.size` = 134,217,728). Order A, D, B, C, C1, C2. The optional NettyRpcServer run of B3h is not done.
"""

A6 = """
> **Stage-4 amendment A6 (2026-12-08, predictions and readings; B3f, B3g). Frozen cluster bands.**
> **Retained copies, counted before the freeze.** The filed bands count one request buffer per held call. Two more facts
> from source: (i) `AsyncTable.put` sends the value inside the protobuf `MutateRequest` (`RawAsyncTableImpl.java:288-294`
> → `RequestConverter.buildMutateRequest`, `RequestConverter.java:313-320`), not in a cell block; the server parses it
> with aliasing on (`ServerRpcConnection.java:400-413`), so a **queued** call holds exactly its frame
> (`SimpleServerRpcConnection.java:377-380`, `ByteBuffAllocator.java:306-312`: one heap `byte[dataLength]`);
> (ii) a **running** call (in a handler) has also passed `ProtobufUtil.toPut` (`RSRpcServices.java:3087`), which copies
> the value out of the aliased `ByteString` (`qv.getValue().toByteArray()`, `ProtobufUtil.java:710/722`), so each of the
> H = 4 handlers holds **one more `byte[4194304]`** while it waits in `prePut`. Fact (ii) was missed by this audit and
> found in the pre-freeze instrument check (`run1/prefreeze/instcheck/`: 3 gated puts, below the limit, ΔM = 25.47 MB = six
> 4 MiB arrays); it is a source fact, not a tuned value. No other copy: the `Put`'s cells are SHALLOW_COPY wrappers;
> bypass keeps the cell out of memstore/WAL; rejected frames are released after their error response.
> - Frame of one put: dataLength = 4,194,304 + ε, ε ∈ [64, 512] B (header, region specifier, mutation fields); in a
>   histogram 16 + dataLength. Value copy: 4,194,320 B. Per-call objects ≤ 4 KiB (call, param, runners, `Put`).
> - **held** = L for A–D (`queueSize` counts queued + running, line 102-113), 128 = N for C1, **31** for C2
>   (byte cap: accept iff frame + `callQueueSizeInBytes` ≤ 134,217,728, `ServerRpcConnection.java:581-591`, and the sum
>   counts running calls until they finish, `CallRunner.java:63-71, 145-149, 186-189`; 31 × (4 MiB + ε) ≤ 128 MiB < 32 × (4 MiB + ε)).
>   running = min(held, 4) = 4 in every arm.
> - **K1 client** (last line with the gate on): `rejected_tooBig` = 128 − held, `pending` = held, `done_ok` = 0,
>   `other` = `dropped` = 0; FINAL: `done_ok` = held, `pending` = 0.
> - **K2 JMX held calls** in the window: every sample ≤ held and the maximum = held; for A–D no sample of the arm above L.
> - **K3 server** `callQueueTooBig` increase B0 → DRAIN ≥ 128 − held (the disallow branch fired; master traffic could only add).
> - **M1 ΔM** at P and at P2 ∈ [held × (4,194,320 + 64) + 4 × 4,194,320 − 8 MiB,
>   held × (4,194,320 + 512 + 4,096) + 4 × 4,194,320 + 16 MiB]: A 72.0–96.1, D 168.0–192.2, B 200.0–224.2,
>   C 392.0–416.4, C1 520.0–544.6, C2 132.0–156.1 MiB. Allowance −8 / +16 MiB: the client's connection and RPC
>   objects, threads, logging, metrics (the pre-freeze check saw +0.3 MB besides the arrays); the reading itself counts
>   live objects after a full GC (no TLAB or GC-timing noise).
> - **M2 release:** ΔM at DRAIN ∈ [−16, +16] MiB (as filed).
> - **M3 slope:** least squares of ΔM(P) on held over A, D, B, C, C1 ∈ [0.95, 1.05] × 4 MiB per call (filed "S' ± 5 %%");
>   the intercept (≈ 16 MiB, the four value copies) is recorded.
> - **C2 message:** the client's first rejection carries "is hbase.ipc.server.max.callqueue.size too small?".
> - **Validity (A7)** per arm.
> - **Verdict mapping:** every band met → **Confirmed — caps** (B3g row 1; the bound is L × frame + H × value).
>   A–D: a JMX sample of held calls > L or client `pending` > L → **Refuted** (row 2). ΔM(P) of A, B and C all at or
>   above C1's lower band (≈ 520 MiB) → **Refuted for memory** (row 3). Slope > 1.05 × 4 MiB with counts met → per-call
>   memory larger than predicted (row 4) → **Partial — caps**. Validity failed → **Not confirmed (invalid setup)**
>   (row 7, redo). C1 or C2 memory band missed → **Not confirmed** (positive control failed, row 6). Any other band
>   missed (including counts short of held, row 5) → **Partial — caps** (does not settle).
"""

A7 = """
> **Stage-4 amendment A7 (2026-12-08, validity and cleanup; B3e steps 1-5, 12, B4).** Validity per arm (from the RS):
> log line `Using FifoRpcScheduler as user call queue; handlerCount=4; maxQueueLength=<L>` (L = 40 for D), log line
> `Creating org.apache.hadoop.hbase.ipc.SimpleRpcServer`, `/conf` showing `hbase.server.allocator.pool.enabled=false`,
> the RS command line with `-Xmx3g` and `UseParallelGC`, `ByteBuffAllocatorPoolAllocationBytes` = 0 in every sample,
> `numActiveHandler` = 4 in the window, both warm-up clients exit 0. Ports 2181/16000/16010/16020/16030 must be free
> and no java process present before each start (else the arm stops). Cleanup at the end: no java process and no
> listener; the run folder is trimmed (source copy, distribution copy, data dirs and `target/` deleted; logs,
> configurations and readings kept). The node lock `/mydata/s4/NODE-LOCK` is held by the coordinator and not touched.
"""


def main(src, dst):
    t = open(src).read()

    def before(anchor, text):
        nonlocal t
        i = t.index(anchor)
        t = t[:i] + text.lstrip("\n") + "\n" + t[i:]

    before("**B2b. Knobs.**", A1)
    before("**B2f. Predictions.**", A2)
    before("**B2h. Controls.**", A3)
    before("**B3d. Observables and instruments.**", A4)
    before("**B3f. Predictions**", A5)
    before("**B3h. Controls.**", A6)
    before("## C. Sources read", A7)
    open(dst, "w").write(t)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
