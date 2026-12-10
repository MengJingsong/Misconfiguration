#!/usr/bin/env python3
"""Order 66: insert the audit amendments A1-A9 (2026-12-09, before any reading of run 1) into case-amended.md,
each right before the heading that follows the text it changes. Usage: amend.py <case-amended.md>"""
import sys

AM = {}
AM['**B2b. Knobs.**'] = """> **A1 (2026-12-09, stage-4 audit, before run 1) — B2a build and run.** No `mvn install` (the as-filed
> `mvn -pl hbase-server -am install` would put the case build into the shared `~/.m2`, which already holds the node's
> 2.6.7 build) and no `rsync` of `~/hbase-2.6.7`: the probe is added to the per-case copy made by `copy-source.sh`
> (`/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount-run1/src`, `$WORK` below is
> that run folder) and run with Maven online: `mvn -B -pl hbase-server test -Dtest=TestChunkPoolMaxCountCap
> -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1
> -Dsurefire.secondPartForkCount=1 -Dcap.out=<readings file>` (harness `unit-run.sh`). JDK 8
> (`/usr/lib/jvm/java-8-openjdk-amd64`). The surefire JVM keeps the module default `${hbase-surefire.argLine}`
> (`-Xmx2200m -Xms1000m`, no GC flag: Parallel GC on JDK 8; the probe prints its JVM arguments); no `-DargLine`.
> Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit code.

"""
AM['**B2f. Predictions.**'] = """> **A2 (2026-12-09, stage-4 audit, before run 1) — B2c/B2d/B2e probe and instruments.** The as-filed class is
> replaced by the harness file `TestChunkPoolMaxCountCap.java` (same name, package and tags; same knobs: chunk 1 MiB,
> G = 64 MiB, initial 0, no heap manager, index percent 0, N = 100 chunks per round, p = 0.0/0.25/0.5/1.0 on a fresh
> `ChunkCreator` each, two rounds; same two methods `directPoolCap` and `mslabPathCap`, run in that order). Changes,
> none of which touches the claim or the workload:
> - **Warm-up arm** (lesson of order 7): arm `W` (p = 0.5, 10 chunks, one round) runs first and is discarded.
> - **Real heap, TLAB-free** (lessons of orders 16 and 26). `Runtime.totalMemory() - freeMemory()` after
>   `System.gc()` counts the reading thread's TLAB/eden (+5 to +13 MiB in orders 16 and 26 and the measure-lib README),
>   the size of the effect at p = 0.25 (16 MiB). Each reading instead takes an in-process live class histogram:
>   `DiagnosticCommand` `gcRun`, `gcRunFinalization`, `gcRun`, `gcClassHistogram` (the `jcmd` commands measure-lib
>   `live-heap` runs; the library attaches from outside the JVM and cannot read at the probe's own quiescent points).
>   Read: live instances of exactly `org.apache.hadoop.hbase.regionserver.OnheapChunk` (`chunks`) and the histogram
>   `Total` bytes (`totalDelta`), as deltas to the arm's baseline, taken before the arm's `ChunkCreator` exists.
>   Resolution: counts exact; Total exact to the byte for live objects. `heldMiB`/`retainedMiB` of B2d become
>   `totalDelta` at the loaded and flushed readings.
> - **Every retained copy traced** (last Hadoop batch). After `putbackChunks` a chunk is reachable only from (a)
>   `reclaimedChunks` (pool chunks, at most `maxCount`, `ChunkCreator.java:390-393`) and (b) `chunkIdMap` (pool
>   chunks stay mapped; a chunk not taken back into the pool is removed, `ChunkCreator.java:397`, `:611-616`);
>   `putbackChunks(Set)` keeps nothing (`:594-622`). As filed, `held` and the loop variable `ch` stayed in the test
>   frame; the probe now keeps the chunk list inside `load()`, which takes the loaded reading and returns only the ids.
>   In `mslabPathCap` a closed `MemStoreLABImpl` still references its current chunk (`currChunk` is never cleared,
>   `MemStoreLABImpl.java:73`, `:263-299`), so the probe drops the `labs` list before the closed reading; the test
>   frame still holds `conf` (a `Configuration` with its loaded resources, ~0.6 MiB) and `kv`. Bytes per chunk:
>   `byte[1048576]` + 16 B header, its `HeapByteBuffer`, the 40-B `OnheapChunk`, its map entry (~230 B in all).
> - **No asserts in the probe.** The as-filed `assertEquals` calls would stop the method at the first mismatch and lose
>   the remaining arms; the probe prints `CAP`/`MSLAB` lines and the frozen `analyze_unit.py` (A3/A4) judges them.
> - Each arm's pool statistics executor is shut down and its maps cleared at the end of the arm.

"""
AM['**B2g. Readings.**'] = """> **A3 (2026-12-09, stage-4 audit, before run 1) — B2f frozen bands.** The "≈ 100" and "± 4" of B2f become the
> bands below (`analyze_unit.py`), with m = 0/16/32/64 for p = 0.0/0.25/0.5/1.0 (`ChunkCreator.java:95-97`, `:482`),
> e = min(N, m), N = 100, MiB = 1,048,576. Instrument resolution: counts exact; Total exact for live objects;
> allowance ±2 MiB on Total for JVM-internal objects created between two readings (class loading, the test frame's
> `conf`); +4 MiB on the loaded side for the round's `ArrayList`/`HashSet` of 100 entries and their boxed ids.
> - U0: `maxCount == m` on every line; U1: `created == e` at loaded-r1, flushed-r1, loaded-r2, flushed-r2.
> - U2 (loaded): `fromPool == e` and `held == N` (N − e chunks made on demand: the disallow branch fired).
> - U3 (flushed): `mapped == e`, `poolSize == e`, live `OnheapChunk` delta in [e, e+1].
> - U4 (flushed): Total delta in [e − 2, e + 2] MiB. U5 (loaded, positive control): chunks in [N, N+1], Total delta in
>   [N − 2, N + 4] MiB. U6: flushed-r2 chunks − flushed-r1 chunks in [−1, 1].
> - M1 (`mslabPathCap` live): maxCount 16, `created == 16`, `mapped == N`, chunks in [N, N+1], no `null` copy.
> - M2 (closed): `created == 16`, `poolSize == 16`, `mapped == 16`, chunks in [16, 17]. M3: Total delta in [14, 18] MiB.

"""
AM['**B2h. Controls.**'] = """> **A4 (2026-12-09, stage-4 audit, before run 1) — B2g verdict mapping.** Any missing, malformed or NA reading →
> **Not confirmed**. `created > m`, a flushed `mapped > e` or chunks > e + 1 (retention follows demand), round-2
> growth > 1, `mslabPathCap` created > 16 or closed chunks > 17 → **Refuted** (B2g rows 2, 3, 6). Else U5 or M1 fails
> → Not confirmed (usage did not pass the limit). Else U4 or M3 fails → Not confirmed (B2g row 4: pool chunks not
> holding the predicted heap). Else any other band fails → Not confirmed. All pass → **Confirmed — caps** (B2g row 1,
> with row 5: loaded heap ≈ 100 MiB at every p).

"""
AM['**B3b. Knobs.**'] = """> **A5 (2026-12-09, stage-4 audit, before run 1) — B3a environment.** No source build and no `mvn install`: each
> boot uses a copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` in the run folder
> (environment.md §4), with a per-P conf dir `$WORK/cluster/<phase>/<arm>/conf` (harness `cluster-run.sh`). Standalone
> as filed, started with `hbase-daemon.sh --config <conf> start master` (what `start-hbase.sh` runs in standalone
> mode) and stopped with `hbase master stop --shutDownCluster` (pre-freeze instcheck: plain `master stop` refuses in
> 2.6.7) and a wait for the JVM pid to exit (not the pid file). `HBASE_HEAPSIZE=2g` and
> `HBASE_OPTS="-XX:+UseParallelGC"` as filed, plus a GC log. Non-default ports 21891 (ZooKeeper), 16100/16110
> (master), 16120/16130 (RegionServer) because other work shares the node; data, WAL, ZooKeeper and logs under the arm
> folder. The `ChunkCreator` logger is set to **TRACE** (includes DEBUG): each chunk made past the cap logs `The chunk
> pool is full. Reached maxCount= N. Creating chunk onheap.` (`ChunkCreator.java:193-197`), the direct evidence that
> the disallow branch fired. Added `hbase.hstore.compactionThreshold=100`: the 12 warm-up regions get three flushes
> (warm-up, round 1, round 2) and the default threshold 3 would start a minor compaction inside the post-flush
> reading. `hbase:meta`-touching steps (`disable`/`drop` of step 11) are dropped: the arm folder is deleted instead.

"""
AM['**B3d. Observables and instruments.**'] = """> **A6 (2026-12-09, stage-4 audit, before run 1) — B3c/B3e workload and reading points.** Values P = 0.0, 0.05,
> 0.1, 0.2, 1.0 and the workload (120 HexStringSplit regions, `put.rb` 1200 puts of 100-B values, 9–11 rows per region,
> checked by computing the split points) are unchanged. Exact steps per P (`cluster-run.sh`): start; wait for `Master
> has completed initialization`; record the pool line; `create.rb` creates `t` as filed and lists its regions through
> `Admin.getRegions` (`t-regions.txt`); **warm-up** (lesson of order 7): `warm.rb` puts one row into each of regions
> 0–11, then `flush 't'` (discarded); first measure-lib attach (`jvm.py direct`, starts the JMX agent); reading **B**;
> for r = 1, 2: `put.rb` → reading **L_r** → `flush.rb` (`flush 't'`), complete when the shell returns and the log
> holds ≥ 120 more `Finished flush` lines, + 3 s → reading **F_r** → (P > 0) wait for the next `data stats` line
> (≤ 340 s; it fires every 300 s from pool creation, `ChunkCreator.java:325`, `:347-348`). Then stop. The fixed
> "wait for the first stats line, record s0" of step 5 is dropped: the amended bands use absolute chunk counts, not
> s0. Every step writes `MARK <name> <epoch> <log line count>` to `marks.txt`; the analyzer slices the log by them.

"""
AM['**B3f. Predictions.**'] = """> **A7 (2026-12-09, stage-4 audit, before run 1) — B3d instruments and the retained-copy trace.** Real resource:
> measure-lib `live-heap <pid> --classes org.apache.hadoop.hbase.regionserver.OnheapChunk` (forced full GC, class
> histogram, TLAB-free) gives R = live `OnheapChunk` instances (an exact count of MSLAB chunks reachable, each
> pinning a 2 MiB `byte[]`) and T = histogram Total bytes. It replaces the `[B` row (all byte arrays mixed) and
> `jstat`. Operand: the `data stats` line's `created chunk count` (Y). Limit: the startup pool line (N). With the RS
> heap max of 2,000,158,720 B and 2,000,683,008 B read in the two pre-freeze instcheck boots (`MemoryMXBean`; it moves
> by < 1 MB per boot, so C0 uses each boot's own value), N = (int)((long)(max × 0.4) × 0.9P / 2 MiB) = 17, 34, 68, 343
> for P = 0.05, 0.1, 0.2, 1.0 (B3b's ≈ 17/35/70/350); U = 120 chunks per round.
> **Retained-copy trace.** After a flush a chunk stays reachable only from (a) the pool (`reclaimedChunks`,
> `chunkIdMap`: pool chunks, at most N), (b) the current chunk of an active segment's `MemStoreLABImpl` — after the
> flush only the system stores can have one (`t`'s new active segments get a chunk only on a write,
> `MemStoreLABImpl.java:319-341`): `hbase:meta` info/table/rep_barrier, `hbase:namespace` info, `master:store`
> info/proc/rs/state (8 stores, `FSTableDescriptors.java:145-180`, `MasterRegionFactory.java:88-101`) — and (c) a
> snapshot segment whose flush is in progress or that a scanner holds (no reads in the workload; a system flush in
> progress at a reading). So R_F = (pool chunks ever created) + (non-pool chunks of system segments); allowance
> **A = 10** chunks (8 system stores + 2 snapshot segments). Pre-freeze instcheck: P = 0: R_B = R_F = 6, R_L = 126;
> P = 0.05: R_B = R_F = 17 = N, R_L = 126, stats `created` 17, 109 pool-full lines per round.
> **Heap allowance.** T_F − T_B also holds the objects of the 120 (240) new store files per round (readers, block
> index, file info) and RPC/WAL buffers; pre-freeze instcheck: +16.5 / +19.0 MiB after rounds 1 / 2 at P = 0 and
> +16.5 / +19.6 MiB at P = 0.05, with no change in the chunk count (R_F = R_B). Band C7 is [−16, +48] MiB around (R_F − R_B) × 2,097,352 B: the hidden retention it must
> catch is a multiple of 2 MiB × tens of chunks.

"""
AM['**B3g. Readings.**'] = """> **A8 (2026-12-09, stage-4 audit, before run 1) — B3f frozen bands** (`analyze_cluster.py`; binding = P > 0 and
> N < U, i.e. P = 0.05, 0.1, 0.2; P = 1.0 is the non-binding control, P = 0 the no-pool control):
> - C0 (knob reached the limit): P > 0: N == (int)((long)(max × 0.4) × 0.9P / 2 MiB) ± 1 from the heap max read at
>   boot; P = 0: `data poolSizePercentage is less than 0` and no data pool line.
> - C1 (validity): `t` has 120 regions; in each round's flush window all 120 log a `Finished flush`; no region of `t`
>   flushes outside the warm-up and round flush windows; no `compaction requested=true`.
> - C2 (positive control, usage passes every cap): R_L1, R_L2 in [U, U + A] = [120, 130].
> - C3 (cap): R_F1, R_F2 in [min(N, U), min(N, U) + A]. C4 (no growth): R_F2 − R_F1 in [−A, A].
> - C5 (operand, P > 0): the stats line after each round: binding Y == N; non-binding Y ≤ N and Y in [U, U + A].
> - C6 (disallow branch): pool-full TRACE lines in each round's write window (reading B → flush-r1, F1 → flush-r2):
>   binding ≥ 1, all `maxCount= N`; otherwise 0.
> - C7 (real heap): (T_Fr − T_B) − (R_Fr − R_B) × 2,097,352 B in [−16, +48] MiB.
> - Recorded only (no band): the number of pool-full lines, stats pool size and reused count, R_B, the GC log.

"""
AM['**B3h. Controls.**'] = """> **A9 (2026-12-09, stage-4 audit, before run 1) — B3g verdict mapping.** Any missing or NA reading (no pool line,
> a heap reading or stats line missing) → **Not confirmed**. R_F > N + A at a binding P, or Y > N, or R_F2 > R_F1 + A,
> or R_F1 of the four P > 0 arms within A of each other (flat) → **Refuted** (B3g rows 2–4). Else C1 or C2 fails → Not
> confirmed (invalid run, or the workload did not reach demand: B3g row 6). Else C7 fails → Not confirmed (heap not
> explained by the retained chunks). Else any other band fails (C0, C3 low side, C5, C6) → Not confirmed. All bands
> pass at all five P → **Confirmed — caps** (B3g row 1, with control rows 5 and 7 of B3g: loaded usage the same at
> every P; P = 0 retains nothing beyond the system segments). "B2 − B0 ≈ 2 MiB × (N_P − s0)" of B3f is read as
> R_F ≈ N (absolute chunk count) with the heap check C7.

"""


def main():
    p = sys.argv[1]
    s = open(p).read()
    for anchor, text in AM.items():
        assert s.count(anchor) == 1, anchor
        s = s.replace(anchor, text + anchor)
    open(p, 'w').write(s)


if __name__ == '__main__':
    main()
