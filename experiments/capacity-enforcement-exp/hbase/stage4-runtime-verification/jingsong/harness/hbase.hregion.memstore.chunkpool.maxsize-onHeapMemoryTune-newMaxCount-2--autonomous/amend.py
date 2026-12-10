#!/usr/bin/env python3
"""Order 70: insert the audit amendments A1-A9 (2026-12-10, before any reading of run 1) into case-amended.md,
each right before the heading that follows the text it changes. Usage: amend.py <case-amended.md>"""
import sys

AM = {}
AM['**B2b. Knobs.**'] = """> **A1 (2026-12-10, stage-4 audit, before run 1) — B2a/B2e build and run.** No `mvn -am install` (it would put
> the case build into the shared `~/.m2`, which holds the node's 2.6.7 build) and no `rsync ~/hbase-2.6.7`: the probe
> is added to the per-case copy made by `copy-source.sh` (`$WORK` =
> `/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2-run1`, source in
> `$WORK/src`) and run with Maven online, JDK 8: `mvn -B -pl hbase-server test -Dtest=TestChunkPoolTuneRelease
> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1
> -Dsurefire.secondPartForkCount=1 -Dtune.out=<readings file>` (harness `unit-run.sh`). **No `-DargLine`** (it
> replaces `${hbase-surefire.argLine}`; lesson of order 43): the surefire JVM keeps the module default `-Xmx2200m
> -Xms1000m`, Parallel GC on JDK 8. G1 with 32 MiB regions was asked for only so that a 2 MiB chunk is not humongous;
> under Parallel GC a `byte[2097152]` is an ordinary object of 2 MiB + 16 B, so the per-chunk cost f stays ≈ 2 MiB.
> The probe prints its JVM arguments. Surefire counts are read, not Maven's exit code.

"""
AM['**B2f. Predictions**'] = """> **A2 (2026-12-10, stage-4 audit, before run 1) — B2a test class, B2c/B2d instruments.** The as-filed class is
> replaced by the harness file `TestChunkPoolTuneRelease.java` (same name, package, tags). Same knobs and workload: 2 MiB
> chunks, G = 400 MiB, poolSizePercentage 1.0, initial count 1.0, index percent 0 → 200 pre-allocated data chunks with
> ids 1..200 in FIFO order; M = 400/300/200/100/0 MiB (k = 200/150/100/50/0) on a fresh `ChunkCreator` each; the
> `clearChunkIds()` control; the in-use variant (50 drawn, M = 100 MiB, put back). Changes, none of which touches the
> claim, the knob values or the workload:
> - **One `@Test`, fixed order, discarded warm-up arm** W (G = 20 MiB, 10 chunks, tuned to 10 MiB) first (lesson of order
>   7); then M400, M300, M200, M100, M000, INUSE.
> - **No Mockito.** As filed, a `Mockito.mock(HeapMemoryManager)` keeps every invocation argument reachable (lesson of
>   order 2), here the pool and through it the whole creator. The heap-manager argument is `null` and the observer is
>   the data pool itself, read by reflection from `ChunkCreator.dataChunksPool` and called through
>   `HeapMemoryTuneObserver.onHeapMemoryTune(M, 0)` — the same object `HeapMemoryManager` would call
>   (`ChunkCreator.java:492-495`). The registration and the `HeapMemoryManager` path are exercised by the cluster tier.
> - **Heap read TLAB-free** (lessons of orders 16, 26). `MemoryMXBean` used after `System.gc()` counts TLAB/eden. Each
>   reading takes an in-process live class histogram (`DiagnosticCommand` gcRun, gcRunFinalization, gcRun,
>   gcClassHistogram — the `jcmd` commands of measure-lib `live-heap`, which attaches from outside and cannot read at the
>   probe's own points): live `OnheapChunk` instances (`chunks`) and the `Total` bytes (`totalDelta`), as deltas to the
>   arm's baseline taken before the arm's `ChunkCreator` exists. `WeakReference` counts (`alive`) are read right after
>   that histogram (two full GCs). Resolution: counts exact; Total exact for live objects.
> - **Every retained copy traced** (last Hadoop batch). A pool chunk is reachable from (a) `reclaimedChunks` while
>   queued, (b) `chunkIdMap` always (`ChunkCreator.java:267`), and nothing else in `ChunkCreator`; the trim loop discards
>   the polled reference (`:454-456`) and the queue node is unlinked. The probe holds no strong reference: the
>   `WeakReference` list is built by a helper whose local `Chunk` dies with it, the in-use variant's chunks stay local to
>   `draw()` (only ids are returned), and each arm's statistics executor (whose task holds the pool and, through the inner
>   class, the creator) is shut down and the maps cleared at the end of the arm. Bytes per chunk: `byte[2097152]` + 16 B,
>   its `HeapByteBuffer`, the `OnheapChunk`, its map node and boxed key (~260 B in all).
> - **No asserts.** The probe prints `TUNE`/`INUSE` lines; the frozen `analyze_unit.py` (A3/A4) judges them.

"""
AM['**B2g. Readings.**'] = """> **A3 (2026-12-10, stage-4 audit, before run 1) — B2f frozen bands** (`analyze_unit.py`; n = 200, k = M / 2 MiB,
> MiB = 1,048,576). Instrument resolution: counts exact; Total exact for live objects, allowance ±2 MiB for JVM-internal
> objects created between two readings, +4 MiB on the loaded side for the weak-reference lists and boxed ids.
> - U0 (S0, validity): maxCount = created = poolSize = mapped = alive = 200; chunks in [200, 201]; totalDelta in
>   [398, 404] MiB.
> - U1 (S1, the operand follows the limit): maxCount = k and poolSize = k.
> - U2 (S1): mapped = 200 and trimmedButMapped = 200 − k.
> - U3 (S1, claim): alive = 200 and chunks in [200, 201].
> - U4 (S1, claim): totalDelta(S1) − totalDelta(S0) in [−2, +2] MiB.
> - U5 (CTL, instrument control): alive = k, chunks in [k, k+1], totalDelta(CTL) − totalDelta(S1) in
>   [−(200 − k)·2 − 2, −(200 − k)·2 + 2] MiB.
> - I1 (INUSE, positive control: same decrease, the put-back path releases): maxCount 50, poolAfterTune 50,
>   poolAfterPutback 50, mapped 150, aliveInUse 0, aliveTrimmed 100, aliveKept 50, chunks in [150, 151], totalDelta in
>   [298, 304] MiB.

"""
AM['**B2h. Controls.**'] = """> **A4 (2026-12-10, stage-4 audit, before run 1) — B2g verdict mapping** (`analyze_unit.py`). **Confirmed — does not
> cap**: every band of A3 passes. **Refuted — caps**: U0, U1, U5's alive/chunks and I1's aliveInUse = 0 pass, and in
> every arm with k < 200 alive(S1) ≤ k + 1, chunks(S1) ≤ k + 1 and totalDelta(S1) − totalDelta(S0) ≤ −0.8·(200 − k)·2
> MiB. **Not confirmed**: anything else (a missing line, an NA or unparsable field, a control failing, a partial
> release). The rows of B2g map onto these: row 1/3 → Confirmed; row 2 → Refuted; rows 4–6 → Not confirmed.

"""
AM['**B3b. Knobs.**'] = """> **A5 (2026-12-10, stage-4 audit, before run 1) — B3a environment and build.** No source build of the cluster
> (`mvn clean install` would overwrite the shared `~/.m2`): each arm runs from a copy of the node's built distribution
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` in `$WORK/hbase` (environment.md §4). `StepDownTuner.java` (as filed, harness
> `tuner/o70/`) is compiled against `$HB/bin/hbase --internal-classpath classpath` and jarred into `$WORK/hbase/lib/`.
> Pseudo-distributed as filed, but every daemon is started with `hbase-daemon.sh --config <conf> start
> zookeeper|master|regionserver` (ssh to localhost fails on these nodes, so `start-hbase.sh` cannot start them) and
> stopped with `hbase master stop --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid.
> Ports 22181/26000/26010/26020/26030 (other work shares the node); `hbase.zookeeper.quorum=localhost`. All data, logs,
> pids, ZooKeeper and the trigger file are under the arm folder `$WORK/cluster/<phase>/<arm>/`. JVMs: `HBASE_OPTS=
> -XX:+UseG1GC -XX:G1HeapRegionSize=32m` is set explicitly for all daemons (with `HBASE_OPTS` unset `bin/hbase` adds
> CMS on JDK 8, which conflicts with G1); RegionServer `-Xms2g -Xmx2g` + GC log (Xms = Xmx keeps committed = max, so
> `HeapMemoryManager`'s occupancy used/committed is not inflated); master `-Xms1536m -Xmx1536m`; ZooKeeper
> `HBASE_HEAPSIZE=1g`. `hbase-site.xml` exactly as B3a (plus ports and quorum); `log4j2.properties` gets the
> `ChunkCreator` DEBUG logger. Every step of an arm is one script (`cluster-run.sh`), arms run one after another
> (`chain.sh`).

"""
AM['**B3d. Observables and instruments.**'] = """> **A6 (2026-12-10, stage-4 audit, before run 1) — B3b/B3c/B3e exact sequence.** Arms in this order, one fresh boot
> each: A (maxsize 1.0, no trigger), T30 (1.0, stepdown 0.30), T20 (1.0, 0.20), T10 (1.0, 0.10), C (0.25, no trigger).
> Per arm: start; wait `Master has completed initialization` (master log); record the RS pool and tuner lines;
> attach warm-up (`jvm.py direct`) and a discarded live histogram W; PE load 1 exactly as filed (`hbase pe --nomapred
> --presplit=4 --valueSize=1000 --rows=300000 randomWrite 1`); `flush 'TestTable'` through `hbase shell -n` (synchronous)
> + 15 s; wait for the next `data stats` DEBUG line (pre; at most 330 s); **S0**; stepdown arms: `touch` the trigger file
> and wait for `data max count for chunks decreased` in the RS log (≤ 120 s), A and C: 10 s; then 60 s; **S1**; wait for
> the next `data stats` line (post); PE load 2 (same command without `--presplit`); flush + 15 s; **S2**; stop. The
> optional heap dump is not taken (the clearChunkIds control of the unit tier attributes the root). Each step writes
> `MARK <name> <epoch> <RS log line count>`.

"""
AM['**B3e. Procedure**'] = """> **A7 (2026-12-10, stage-4 audit, before run 1) — B3d instruments and retained copies.** Primary reading at S0/S1/S2:
> measure-lib `jvm.py live-heap <RS pid> --classes OnheapChunk,LinkedBlockingQueue$Node,[B` (GC + finalization + class
> histogram; R = live `OnheapChunk` instances, exact; T = histogram Total, exact for live objects) instead of a bare
> `jcmd GC.class_histogram | grep` and `GC.heap_info` (TLAB-free; lessons 16/26). `LinkedBlockingQueue$Node` and `[B`
> are recorded only. M0 and k are taken from the RS's own log lines (`Allocating data MemStoreChunkPool ... max count
> M0, initial count M0`; `data max count for chunks decreased from M0 to k`), not re-derived from a heap max read later
> (lesson of order 66); 409 and 307/204/102 (B3b) are recorded beside them. Retained-copy trace for R: initial count 1.0
> creates all M0 pool chunks at start and `chunkCount` = M0 ≥ maxCount, so no further pool chunk is ever made
> (`ChunkCreator.java:337-343, :366-375`); PE's ~150 chunks of demand < M0 in A/T arms, so no on-demand chunk exists
> there; after a flush the user table holds no chunk; the RS's system tables (hbase:meta, hbase:namespace; master:store
> lives in the master JVM) hold c chunks in active segments — allowance **A = 10 chunks**; after a decrease an in-use
> system chunk that comes back while the queue is at maxCount is removed (`:391-397`), so R_S2 may be M0 − c; cells are
> 1 KB (< 256 KiB), so no jumbo chunk; the index pool is off. Heap allowance between S0 and S1 (60 s apart, idle RS):
> 32 MiB for RS background objects (metrics, store-file readers; the order-66 residual was 16–20 MiB) + A chunks × 2
> MiB (20 MiB, a system chunk returned and freed in the window) = ±52 MiB in all. In arm C on-demand chunks are made during the loads and freed at the flushes.

"""
AM['**B3g. Readings.**'] = """> **A8 (2026-12-10, stage-4 audit, before run 1) — B3f frozen bands** (`analyze_cluster.py`; A = 10, chunk 2 MiB):
> - C1 (every arm, validity): pool line with initial count = M0; `index poolSizePercentage is less than 0`;
>   `HeapMemoryManager: Starting, tuneOn=true`; S0/S1/S2 readings parse.
> - C2 (stepdown arms): exactly one `decreased from M0 to k` line, after the trigger mark; one `Setting block cache heap
>   size to X and memstore heap size to Y` line; |k − int(Y × maxsize / 2097152)| ≤ 1; no `increased` line. A and C: no
>   `max count for chunks` line.
> - C3 (stepdown, pool full before the trim): R_S0 in [M0, M0 + A].
> - C4 (stepdown, claim): R_S1 ≥ M0 − A. (Refuted-if: R_S1 ≤ k + 2A.)
> - C5 (stepdown, claim persists through load 2 + flush): R_S2 in [M0 − A, M0 + A].
> - C6 (stepdown, heap): T_S1 − T_S0 in [−52, +52] MiB.
> - C7 (stepdown, the check fired — disallow evidence): the first `data stats` line after the decrease shows `current
>   pool size` ≤ k and `created chunk count` = M0.
> - C8 (arm A): R_S0, R_S1, R_S2 in [M0 − A, M0 + A]; T_S1 − T_S0 in [−52, +52] MiB.
> - C9 (arm C, positive control): R_S0, R_S1, R_S2 in [M_C − A, M_C + A] (M_C = C's logged max count) and
>   T_S1(A) − T_S1(C) ≥ 0.8 × (M0_A − M_C) × 2 MiB.
> Recorded only (no band): the pre-trigger `data stats` pool size (c = M0 − pool size), `LinkedBlockingQueue$Node` and
> `[B` counts, the JMX heap, PE timings, flush lines.

"""
AM['**B3h. Controls.**'] = """> **A9 (2026-12-10, stage-4 audit, before run 1) — B3g verdict mapping** (`analyze_cluster.py`). **Confirmed — does
> not cap**: every band of A8 passes in every arm. **Refuted — caps**: C1 and C2 pass in every stepdown arm, C9 passes,
> and in every stepdown arm R_S1 ≤ k + 2A and T_S1 − T_S0 ≤ −0.8 × (M0 − k − 2A) × 2 MiB. **Not confirmed**: anything
> else (a missing arm, file or line, an NA reading, a control failing, a partial drop). The rows of B3g map onto these
> (row 1 → Confirmed, row 2 → Refuted, rows 3–6 → Not confirmed).

"""


def main():
    p = sys.argv[1]
    s = open(p).read()
    for head, text in AM.items():
        n = s.count(head)
        if n != 1:
            sys.exit('heading %r found %d times' % (head, n))
        s = s.replace(head, text + head)
    open(p, 'w').write(s)
    print('inserted', len(AM))


if __name__ == '__main__':
    main()
