#!/usr/bin/env python3
"""Order 65: insert the audit amendments A1-A9 (2026-12-08, before any reading of run 1) into case-amended.md,
each right before the heading that follows the text it changes. Usage: amend.py <case-amended.md>"""
import sys

AM = {}
AM['**B2b. Knobs.**'] = """> **A1 (2026-12-08, stage-4 audit, before run 1) — B2a build and run.** No `mvn install` (the as-filed
> `-pl hbase-server -am install` would put the case build into the shared `~/.m2`, and `~/.m2` already holds the
> node's 2.6.7 build). The probe is added to the per-case copy made by `copy-source.sh`
> (`/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount-run1/src`) and run with
> Maven online: `mvn -B -pl hbase-server test -Dtest=TestChunkPoolMaxSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1
> -Dcap.out=<readings file>` (harness `unit-run.sh`). The surefire JVM keeps the module default
> `${hbase-surefire.argLine}` (`-Xmx2200m -Xms1000m`, no GC flag: Parallel GC on JDK 8; pre-freeze check: the probe
> prints its JVM arguments); no `-DargLine`. `-PrunAllTests` is not needed (the class is `SmallTests`, first part).
> Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit code.

"""
AM['**B2f. Predictions.**'] = """> **A2 (2026-12-08, stage-4 audit, before run 1) — B2c/B2d probe and instruments.** The as-filed class is replaced
> by the harness file `TestChunkPoolMaxSizeCap.java` (same package, tags, knob values 0.0/0.1/0.5/1.0, `CHUNK` = 1 MiB,
> `GLOBAL` = 128 MiB, initial 0, no heap manager, index percent 0.1, K = 200, two rounds, the p = 1.0 tuner probe).
> Changes, none of which touches the claim:
> - **Warm-up arm** (lesson of order 7): arm `W` (p = 0.5, K = 20, one round) runs first and is discarded.
> - **No probe-held chunk after a round.** The chunk list of a round lives only inside `load()`, which takes the
>   "loaded" reading and returns the ids; `putbackChunks(ids)` runs after it returns (as filed, `held` and the loop
>   variable stayed in the test frame, where a dead local slot can keep a chunk reachable).
> - **Real heap, TLAB-free.** `MemoryMXBean.getUsed()` after `System.gc()` reads TLABs/eden of the reading thread
>   (+5 to +13 MiB in orders 16 and 26 and the measure-lib README), larger than the p = 0.1 effect (11 MiB). Each
>   reading instead takes an in-process live class histogram: `DiagnosticCommand` `gcRun`, `gcRunFinalization`,
>   `gcRun`, `gcClassHistogram` (the same `jcmd` commands that measure-lib `live-heap` runs; the library attaches from
>   outside the JVM and cannot read at the probe's own quiescent points, so the in-process form is used). Read:
>   instances of exactly `org.apache.hadoop.hbase.regionserver.OnheapChunk` (`chunks`, exact count of chunks still
>   reachable) and the histogram `Total` bytes (`totalDelta`), both as deltas to the arm's baseline, which is taken
>   before the arm's `ChunkCreator` is built. Resolution: counts exact; Total exact to the byte for live objects.
> - **Every retained copy traced** (lesson of the last Hadoop batch). After `putbackChunks` a chunk can be reachable
>   only from (a) `reclaimedChunks` (pool chunks, at most `maxCount`, `ChunkCreator.java:391-393`) and (b)
>   `chunkIdMap` (pool chunks stay mapped; a chunk that is not put back into the pool is removed,
>   `ChunkCreator.java:397, 615`); `putbackChunks(Set)` holds nothing (`ChunkCreator.java:594-622`), and the probe
>   holds only chunk ids. So the retained chunks after a flush are exactly the idle pool chunks. Bytes per chunk:
>   `byte[1048576]` (+16 B header), its `HeapByteBuffer`, the `OnheapChunk` (40 B) with two `AtomicInteger`s, one
>   `chunkIdMap` node + `Integer`, one queue node: pre-freeze instcheck (K = 40) 1,049,314 B per retained chunk
>   (1 MiB + 738 B), so the per-chunk object overhead is < 0.1 MiB even at 115 chunks.
> - `maxCount` per p is the float expression of `ChunkCreator.java:95-97, 482`: 11 / 57 / 115 as filed (confirmed by
>   the instcheck's `Allocating data MemStoreChunkPool ... max count` lines). The tuned-down line and the index pool
>   are **recorded only** (A3).

"""
AM['**B2g. Readings.**'] = """> **A3 (2026-12-08, stage-4 audit, before run 1) — B2f frozen bands** (replace the "≈" and ±10 MiB of the table;
> `m` = 0/11/57/115 for p = 0.0/0.1/0.5/1.0, `e = min(K, m)` = 0/11/57/115 at K = 200; MiB = 1,048,576 B; script
> `analyze_unit.py`, frozen with this file). Per arm, at every stage `loaded-r1`, `flushed-r1`, `loaded-r2`,
> `flushed-r2`:
> - **U0** (the knob reaches the check): `maxCount == m`.
> - **U1** (the check's operand, both rounds): `created == e` (never above `m`; round 2 creates nothing).
> - **U2** (the disallow branch fired, loaded stages): `fromPool == e` and `held == K`, i.e. `K − e` chunks
>   (200 / 189 / 143 / 85) were made on demand because `getChunk()` returned null at `created == maxCount`.
> - **U3** (retained chunk objects, flushed stages): `mapped == e`, `poolSize == e`, live `OnheapChunk` delta in
>   `[e, e + 1]` (+1 allows one chunk kept by a stale interpreter slot; none expected after A2).
> - **U4** (retained heap, flushed stages): live-heap Total delta in `[e·MiB − 2 MiB, e·MiB + 2 MiB]` (allowance:
>   per-chunk objects < 0.1 MiB at e = 115, plus probe/JUnit objects; the instcheck moved the Total by 1.5 KB
>   between baselines and flushed p = 0 readings).
> - **U5** (positive control, loaded stages): live `OnheapChunk` delta in `[K, K + 1]` and Total delta in
>   `[K·MiB − 2 MiB, K·MiB + 4 MiB]` at every p (usage passes every cap, p = 0 included).
> - **U6** (no growth over cycles): `chunks(flushed-r2) − chunks(flushed-r1)` in `[−1, 1]`.
> - **Recorded only:** the `TUNE` line (tuner-decrease probe: the A3 "tuner decrease leaks" bypass is outside B1's
>   claim), the index pool lines, absolute heap values, the warm-up arm.

> **A4 (2026-12-08, stage-4 audit, before run 1) — B2g verdict mapping** (`analyze_unit.py`). Any missing,
> malformed or `NA` CAP line → **Not confirmed**. `created > m`, or a flushed `mapped > e` or `chunks > e + 1`, or
> round-2 growth > 1 chunk → **Refuted** (B2g rows 2 and 4). Otherwise U5 fails → **Not confirmed** (row 6, limit not
> reached); U4 fails → **Not confirmed** (row 3, heap not explained by the pool); any other band fails →
> **Not confirmed**; all of U0–U6 pass at all four p → **Confirmed — caps** (row 1 with control row 5; row 7 is
> recorded only).

"""
AM['**B3b. Knobs.**'] = """> **A5 (2026-12-08, stage-4 audit, before run 1) — B3a environment and build.** No source build: each boot uses a
> copy of the node's built distribution (`environment.md` §4, `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied to
> `<run>/hbase`). Pseudo-distributed on the local filesystem with HBase-managed ZooKeeper, started with
> `hbase-daemon.sh start zookeeper|master|regionserver` and stopped with `hbase master stop --shutDownCluster` +
> `hbase-daemon.sh stop zookeeper` (`start-hbase.sh`/`stop-hbase.sh` ssh to localhost, which fails on these nodes),
> waiting for each JVM pid to exit (measure-lib `wait-exit`). Ports 21891/16100/16110/16120/16130 (not the defaults).
> JVM options as filed, plus **`HBASE_OPTS=-XX:+UseParallelGC`**: with `HBASE_OPTS` unset `bin/hbase:158-170` adds
> `-XX:+UseConcMarkSweepGC` on JDK 8, and the RS's `-XX:+UseParallelGC` would then conflict. So:
> `HBASE_HEAPSIZE=1g`, `HBASE_OPTS=-XX:+UseParallelGC`, `HBASE_REGIONSERVER_OPTS=-Xms4g -Xmx4g -Xloggc:…
> -XX:+PrintGCDetails -XX:+PrintGCDateStamps` (the RS's `-Xmx4g` follows `-Xmx1g` and wins; pre-freeze check: RS
> `MemoryMXBean` max 4,116,185,088 B). `hbase-site.xml` as filed (paths per boot) plus the ports and
> **`hbase.hstore.compactionThreshold=100`** (held fixed: the pre-freeze instcheck's third flush of `TestTable`
> requested a minor compaction, which would run during reading F2; compaction does not use MSLAB chunks). The `ChunkCreator`
> logger is set to **TRACE** (not DEBUG): it prints the DEBUG statistics line and also the TRACE line
> `The chunk pool is full. Reached maxCount= N. Creating chunk onheap.` (`ChunkCreator.java:194-196`), the direct
> record of the disallow branch. Harness `cluster-run.sh` (one boot per P), `chain.sh`, `flush.rb`.

"""
AM['**B3f. Predictions.**'] = """> **A6 (2026-12-08, stage-4 audit, before run 1) — B3c/B3e workload and procedure.** One boot per P from empty data
> dirs (a new arm folder per P replaces the `rm -rf` between values), in the order P = 0.0, 0.1, 0.5, 1.0. Per boot:
> 1. start (A5), wait for `Master has completed initialization`; record the pool lines (`Allocating data
>    MemStoreChunkPool … max count N` or `data poolSizePercentage is less than 0`) and the RS heap max.
> 2. **Discarded warm-up** (lesson of order 7): `hbase pe --nomapred --rows=20000 --valueSize=1000 --autoFlush=false
>    --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1` (creates
>    `TestTable`; `DisabledRegionSplitPolicy` pins the single region, lesson of orders 5–6), then `flush 'TestTable'`;
>    then one measure-lib `direct` call (starts the RS's local JMX agent before any baseline).
> 3. Baseline **B** = measure-lib `live-heap <RS> --classes org.apache.hadoop.hbase.regionserver.OnheapChunk`.
> 4. Round r = 1, 2: the B3c PE command with the same options as the warm-up and `--rows=800000` (overwrites the same
>    rows in round 2) → reading **L_r** (pre-flush) → `flush 'TestTable'` (`flush.rb`; the step waits until the RS
>    log has one more `Finished flush of` line) → 3 s → reading **F_r** (post-flush) → for P > 0, wait for the next
>    `data stats (chunk size=2097152)` line of the RS (printed every 300 s from RS start, `ChunkCreator.java:325,
>    345-348`; at most 340 s) instead of a fixed 5-min wait.
> 5. Stop (A5), check leftovers, keep the RS log (`rs.log.copy`) and `marks.txt` (RS-log line count at each step,
>    used to slice the log per round).
> Dropped as filed: `jstat` heap (replaced by the live-heap Total, TLAB-free) and the `memStoreSize` JMX read (10 s
> cached; replaced by the exact `Finished flush of dataSize` line of `TestTable`).

> **A7 (2026-12-08, stage-4 audit, before run 1) — B3d instruments and the retained-copy count.**
> - **R_x** = live `OnheapChunk` instances in reading x (exact); **T_x** = live-heap Total (exact live bytes after a
>   full GC; ~1 s per reading, never inside a timing window).
> - **U = 402** chunks per 800,000-row round: cell = 1052 B (as filed; `Finished flush of dataSize` of the instcheck
>   = rows × 1052 exactly), 1993 cells per 2 MiB chunk (4-B header), `ceil(800000/1993)`; one writer, one store
>   (`info0`), so at most 1 chunk of rounding.
> - **N(P)** from the pool line; predicted from the RS heap max 4,116,185,088 B (Parallel GC excludes one survivor
>   space): global = (long)(max × 0.4f) = 1,646,474,035 B, N = (int)(global × 0.9P / 2 MiB) = **70 / 353 / 706** for
>   P = 0.1 / 0.5 / 1.0 (inside the filed ranges). The cap binds at P = 0.1 and 0.5 (N < U), not at 1.0 (N > U + A).
> - **Retained copies after a flush, traced:** a chunk stays reachable only through (a) the pool (`reclaimedChunks`
>   + `chunkIdMap`: pool chunks, at most N in total, idle or in use), or (b) the current chunk of a memstore segment
>   that is still active (`MemStoreLABImpl.chunks`/`currChunk`). Nothing else keeps a chunk: the WAL entry holds
>   the RPC cells, not the MSLAB copies (WAL append precedes the memstore insert in `HRegion.doMiniBatchMutate`; the
>   copy is made in `Segment.maybeCloneWithAllocator`); flushing does not cache blocks (cache-on-write off); the
>   flush scanner is closed before `clearSnapshot`, so the snapshot's MSLAB refcount reaches 0 and
>   `recycleChunks → putbackChunks` runs (`MemStoreLABImpl.java:263-299`); PE opens no scanner. Active segments after
>   the flush: those of the system regions that were written since their last flush (`hbase:meta` info/table/
>   rep_barrier, `hbase:namespace` info: ≤ 4 stores, each with ≤ 1 chunk since their writes are far below 2 MiB) and
>   TestTable's new active segment (0; 1 if a late write). The warm-up's chunks are pool chunks (P > 0) and are reused
>   first in round 1. **Allowance A = 6 chunks** = 4 system stores + 1 TestTable active segment + 1 chunk of U's
>   rounding. Instcheck (P = 0.0, 200,000 rows): R_B = R_F1 = R_F2 = 3, R_L1 = R_L2 = U + 3 = 104.
> - **CH = 2,097,352 B** per retained chunk (2 MiB `byte[]` + 16 B + `HeapByteBuffer` + `OnheapChunk` + nodes,
>   rounded up to 200 B).
> - **Disallow evidence:** the TRACE pool-full lines in each round's write window (from reading B, resp. F1, to the
>   round's flush), each naming `maxCount= N`.

"""
AM['**B3g. Readings.**'] = """> **A8 (2026-12-08, stage-4 audit, before run 1) — B3f frozen bands** (replace the "≈" table; script
> `analyze_cluster.py`, frozen with this file; `binding` means P > 0 and N < U − 1):
> - **C0** (knob reaches the limit): P > 0: N within ±1 of the A7 prediction from the RS heap max (float rounding);
>   P = 0: the `data poolSizePercentage is less than 0` line and no data pool.
> - **C1** (validity: one memstore, no premature flush): exactly 3 `Finished flush` lines of `TestTable`'s region per
>   boot (warm-up, r1, r2), each round's `dataSize` = 800,000 × 1052 = 841,600,000 B ± 0.5 %.
> - **C2** (positive control, usage passes every cap): R_L1, R_L2 in `[U − 1, U + A]` = [401, 408] at every P.
> - **C3** (the cap): R_F1, R_F2 in `[min(N, U − 1), min(N, U + 1) + A]`: P = 0.0 [0, 6]; P = 0.1 [N, N + 6];
>   P = 0.5 [N, N + 6]; P = 1.0 [401, 409].
> - **C4** (no growth over cycles): R_F2 − R_F1 in `[−A, A]`.
> - **C5** (the check's operand, P > 0): in the first `data stats` line after each round's flush, `created` ≤ N, and
>   `created == N` when binding, else in `[U − 1, U + 1 + A]`.
> - **C6** (disallow branch, per round): binding: ≥ 1 pool-full TRACE line and every one names `maxCount= N`;
>   otherwise 0 such lines.
> - **C7** (real heap): `(T_Fr − T_B) − (R_Fr − R_B)·CH` in `[−16 MiB, +48 MiB]` for r = 1, 2 (allowance: block-cache
>   index/bloom blocks of the two new HFiles, WAL and RPC objects, metrics; the instcheck residuals were
>   +0.4 and +1.1 MiB at P = 0.0 and +0.5 and +1.5 MiB at P = 0.1).
> - **Recorded only:** pool-full line counts, `reused` and `current pool size` of the stats lines, pre-flush heap
>   T_L, the index pool lines, flush heapSize, PE throughput, the master's own pool.

> **A9 (2026-12-08, stage-4 audit, before run 1) — B3g verdict mapping** (`analyze_cluster.py`). Any missing or
> unreadable reading (heap JSON, pool line, stats line for P > 0, marks) → **Not confirmed**. R_F > N + A at a
> binding P (row 2), or a stats `created` > N (row 8), or R_F2 > R_F1 + A (row 4), or R_F1 of P = 0.1, 0.5, 1.0 within
> A of each other (row 3) → **Refuted**. Otherwise C1 or C2 fails → **Not confirmed** (row 6, invalid run / limit not
> reached); C7 fails → **Not confirmed** (heap not explained by retained chunks); any other band fails (C0, C3's low
> side, C5, C6) → **Not confirmed**; all bands pass at P = 0.0, 0.1, 0.5, 1.0 → **Confirmed — caps** (row 1 with
> control rows 5 and 7).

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
