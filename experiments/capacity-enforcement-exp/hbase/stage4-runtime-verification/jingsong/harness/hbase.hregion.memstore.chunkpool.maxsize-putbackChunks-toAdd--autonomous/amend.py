#!/usr/bin/env python3
"""Order 67: insert the audit amendments A1-A9 (2026-12-10, before any reading of run 1) into case-amended.md,
each right before the heading that follows the text it changes. Usage: amend.py <case-amended.md>"""
import sys

AM = {}
AM['**B2b. Knobs.**'] = """> **A1 (2026-12-10, stage-4 audit, before run 1) — B2a build and run.** No `mvn install` (the as-filed
> `-pl hbase-server -am install` would put the case build into the shared `~/.m2`, which already holds the node's
> 2.6.7 build) and no `rsync` of `~/hbase-2.6.7`: the probe is added to the per-case copy made by `copy-source.sh`
> (`/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd-run1/src`) and run with
> Maven online: `mvn -B -pl hbase-server test -Dtest=TestChunkPoolMaxSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1
> -Dcap.out=<readings file>` (harness `unit-run.sh`, mode `run`). The surefire JVM keeps the module default
> `${hbase-surefire.argLine}` (`-Xmx2200m -Xms1000m -enableassertions`, no GC flag: Parallel GC on JDK 8; the probe
> prints its JVM arguments); no `-DargLine`. Surefire counts (Tests run / Failures / Errors) are read, not Maven's
> exit code. `rm -rf $WORK` is replaced by the run-folder trim at the end (source copy and `target/` deleted).

"""
AM['**B2f. Predictions.**'] = """> **A2 (2026-12-10, stage-4 audit, before run 1) — B2c/B2d/B2e probe and instruments.** The as-filed class is
> replaced by the harness file `TestChunkPoolMaxSizeCap.java` (same package and tags; the knob values, chunk size
> 256 KiB, global 256 MiB, index percent 0, initial 0, the workloads n = 1536, the n = 200 control, p = 1.5, and the
> tune-down / no-tune pair with 1024 chunks and `onHeapMemoryTune(64 MiB, 0)` are as filed). Changes, none of which
> touches the claim or the predicted counts:
> - **One test method, fixed arm order** `W, P0000, P0125, P0500, P1000, C200, OOR, TUNE, NOTUNE`; arm `W`
>   (p = 0.5, n = 40) is a discarded warm-up (lesson of order 7). Each arm uses a fresh `ChunkCreator` and shuts its
>   pool's statistics executor down and clears its maps at the end.
> - **Tune call without Mockito.** As filed, a `mock(HeapMemoryManager)` captures the observer; a Mockito mock keeps
>   every invocation argument reachable (lesson of order 2), here the pool itself. The probe passes no heap manager
>   and calls the data pool's own `onHeapMemoryTune(64 MiB, 0)` (field `dataChunksPool`, read by reflection), the
>   same method `HeapMemoryManager` calls on its observers (`ChunkCreator.java:430-461`). A reading `tuned` is taken
>   after the call and before the put-back.
> - **No probe-held chunk after loading.** The chunk list lives only inside `load()`, which takes the `loaded`
>   reading and returns the ids; `putbackChunks(ids)` runs after it returns.
> - **Real heap, TLAB-free.** `MemoryMXBean.getUsed()` after `System.gc()` reads TLABs/eden of the reading thread
>   (+5 to +13 MiB in orders 16 and 26), larger than the ±8 MiB of the as-filed table. Each reading instead takes an
>   in-process live class histogram (`DiagnosticCommand` `gcRun`, `gcRunFinalization`, `gcRun`, `gcClassHistogram`:
>   the commands measure-lib `live-heap` runs; the library attaches from outside and cannot read at the probe's own
>   quiescent points). Read: live instances of `org.apache.hadoop.hbase.regionserver.OnheapChunk` (`chunks`, exact)
>   and the histogram `Total` (`totalDelta`, exact live bytes), both as deltas to the arm's baseline taken before the
>   arm's `ChunkCreator` is built. Heap readings are added to the tune arms (as filed "—").
> - **Every retained copy traced** (lesson of the last Hadoop batch). After `putbackChunks` a chunk is reachable only
>   from `reclaimedChunks` (`ChunkCreator.java:391-393`) and `chunkIdMap` (pool chunks stay mapped; a chunk that is
>   not pooled is removed, lines 397 and 615); `putbackChunks(Set)` keeps nothing (lines 594-622), the probe keeps only
>   ids, and `onHeapMemoryTune` trims only the idle queue (lines 452-457), which is empty at tune time. Bytes per
>   chunk: `byte[262144]` + 16 B header, its `HeapByteBuffer`, the `OnheapChunk` with two `AtomicInteger`s, one
>   `chunkIdMap` node + `Integer` and one queue node. Pre-freeze instcheck (n = 600): 262,363 B per retained chunk
>   (array + 219 B) at p = 0.5, 262,394 B per loaded chunk, p = 0 flushed +5.6 KB.
> - `rejected` = `fromPool − poolSize` after the put-back, as filed; `created` (the pool's `chunkCount`, read by
>   reflection) is added (the line-369 operand).

"""
AM['**B2g. Readings.**'] = """> **A3 (2026-12-10, stage-4 audit, before run 1) — B2f frozen bands** (replace the "≈" and ±8 MiB of the table;
> script `analyze_unit.py`, frozen with this file). `CHUNK` = 262,144 B, MiB = 1,048,576 B, `OV` = 1,024 B of objects
> allowed per chunk (instcheck: 219-250 B). Per arm `m` = 0 / 128 / 512 / 1024 / 1024 / 1024 / 1024 (P0000, P0125,
> P0500, P1000, C200, TUNE, NOTUNE), `n` from the line, `e = min(n, m)`, for TUNE after the tune `e = 256`.
> - **U0** (the knob reaches the check): `maxCount == m` at `loaded` and `flushed` (TUNE: 256 at `tuned`/`flushed`).
> - **U1** (line 369 and the on-demand path): at `loaded`, `created == fromPool == min(n, m)` and `held == n`.
> - **U2** (usage passes the cap: positive control): at `loaded`, live `OnheapChunk` delta in `[n, n+1]` and Total
>   delta in `[n·CHUNK − 2 MiB, n·(CHUNK+OV) + 4 MiB]`.
> - **U3** (retained chunk objects and the target check's operand): at `flushed`, `poolSize == e`, `mapped == e`, live
>   `OnheapChunk` delta in `[e, e+1]`, `rejected == fromPool − e` (0 at every fixed `maxCount`; 768 for TUNE).
> - **U4** (retained heap): at `flushed`, Total delta in `[e·CHUNK − 2 MiB, e·(CHUNK+OV) + 2 MiB]`.
> - **U5**: p = 1.5 throws `java.lang.IllegalArgumentException`.
> - **U6** (the tune-down reaches only line 392): at TUNE `tuned`, `maxCount == 256`, `poolSize == 0`, `mapped == 1024`.
> - **Recorded only:** the warm-up arm, absolute heap values, `chunksAbs`.

"""
AM['**B2h. Controls.**'] = """> **A4 (2026-12-10, stage-4 audit, before run 1) — B2g verdict mapping** (`analyze_unit.py`). Any missing or
> malformed CAP/OOR line → **Not confirmed**. `created > m`, or at `flushed` `poolSize`/`mapped` > `e` or live
> chunks > `e + 1` (row 2; for TUNE row 7, "line 392 does not enforce the tune-down"), or the flushed Total deltas of
> p = 0.125 / 0.5 / 1.0 within 16 MiB of each other (row 3) → **Refuted**. Otherwise U2 fails → **Not confirmed**
> (limit not reached); U4 fails → **Not confirmed** (row 9, heap not explained by the pool); any other band fails
> (including `rejected > 0` at a fixed `maxCount`, row 5) → **Not confirmed**; all of U0–U6 pass → **Confirmed —
> caps** (rows 1, 4, 6 with control row 8 and the p = 0 / no-tune controls of B2h).

"""
AM['**B3b. Knobs.**'] = """> **A5 (2026-12-10, stage-4 audit, before run 1) — B3a environment and build.** No source build: each boot uses a
> copy of the node's built distribution (`environment.md` §4, `/mydata/jingsong-s4-hbase/hbase-2.6.7` copied to
> `<run>/hbase`). One arm folder per boot under `<run>/cluster/<phase>/<arm>/` holds conf, logs, pids, root, WAL, ZK
> and tmp (replaces `$RUN/data`). Daemons as filed with `hbase-daemon.sh`; stop with `hbase master stop
> --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit (measure-lib `wait-exit`).
> Ports 21891/16100/16110/16120/16130 (not the defaults). JVM options as filed (`HBASE_HEAPSIZE=1G`, RS
> `-Xms2g -Xmx2g -XX:+UseG1GC`) plus **`HBASE_OPTS=-XX:+UseG1GC`** (with `HBASE_OPTS` unset `bin/hbase` adds
> `-XX:+UseConcMarkSweepGC` on JDK 8, which conflicts with G1) and an RS GC log. Pre-freeze check: RS
> `MemoryMXBean` max = 2,147,483,648 B (G1 reports the full `-Xmx`, as the file says). `hbase-site.xml` as filed plus
> the ports and two held-fixed keys: `hbase.hregion.compacting.memstore.type=NONE` (the default, stated) and
> `hbase.hstore.compactionThreshold=100` (no compaction inside the readings). The `ChunkCreator` logger is set to
> **TRACE** (not DEBUG): it prints the DEBUG statistics line and the TRACE line `The chunk pool is full. Reached
> maxCount= N. Creating chunk onheap.` (`ChunkCreator.java:194-196`), the direct record of `getChunk()` returning
> null at the cap. Harness `cluster-run.sh` (one boot per arm), `chain.sh`, `flush.rb`.

"""
AM['**B3f. Predictions.**'] = """> **A6 (2026-12-10, stage-4 audit, before run 1) — B3c/B3e workload and procedure.** Arms in the filed order:
> `P10` (P = 1.0), `P05`, `P025`, `P01`, `P00` (P = 0.0), `C01` (P = 0.1, small workload). Per arm, one boot from
> empty data dirs:
> 1. start (A5), wait for `Master has completed initialization`; record the pool lines and the RS heap max.
> 2. **Discarded warm-up** (lesson of order 7): the B3c command with the arm's `--rows` and `--valueSize=10` (creates
>    `ChunkPoolT` with the same 8 split points as the measured run: PE keeps an existing table with the same region
>    count, `PerformanceEvaluation.java:354-400`, so a warm-up with other `--rows` would leave other split points),
>    then `flush 'ChunkPoolT'`, then one measure-lib `direct` call (starts the RS's local JMX agent before any
>    baseline).
> 3. Reading **B** (replaces B0) = measure-lib `live-heap <RS> --classes org.apache.hadoop.hbase.regionserver.OnheapChunk`.
> 4. The B3c command (`--valueSize=1000`) → reading **L** (step 5's histogram) → `flush 'ChunkPoolT'` (`flush.rb`; the
>    step waits until the RS log has 8 more `Finished flush of` lines) → 3 s → reading **F** → 60 s → reading **F60**
>    (step 7's repeat) → for P > 0, wait for the next `data stats (chunk size=2097152)` line (at most 340 s; step 8).
> 5. Stop (A5), check leftovers, keep the RS log (`rs.log.copy`) and `marks.txt` (RS-log line count at each step).
> - **Control workload: `--rows=10000`** (not 12,500): at 12,500 rows per client each region gets 6,250 rows =
>   ceil(6250/1993) = 4 chunks, C' = 32, and with up to 4 system-region chunks the pool reaches M = 36, so the
>   "below the cap" control could read exactly M. At 10,000 rows C' = 8 × ceil(5000/1993) = 24.
> - Not run: the optional second round (step 9) and the `disable`/`drop` (the arm's data dir is discarded).
> - Dropped instruments: `jstat` (G1 used-heap includes garbage; replaced by the live-heap Total, TLAB-free) and the
>   `/jmx` `memStoreSize` poll (10 s cached; replaced by the exact `Finished flush of dataSize` lines).

> **A7 (2026-12-10, stage-4 audit, before run 1) — B3d instruments and the retained-copy count.**
> - **R_x** = live `OnheapChunk` instances in reading x (absolute, exact; not `− B0`: B holds the warm-up's idle pool
>   chunks, which the measured run reuses). **T_x** = live-heap Total (exact live bytes after a full GC).
> - **U** (replaces C) = chunks per measured run: 4 clients × rows, 8 regions with rows×4/8 rows each (split points
>   every rows×4/8, `PerformanceEvaluation.java:475-485`; client i writes rows i×rows…), cell = 1052 B
>   (26-B key, `info0:0`, 1000-B value), 1993 cells per 2 MiB chunk: U = 8 × ceil(62500/1993) = **256** for 125,000
>   rows (C' as filed 255-270), **24** for the 10,000-row control. One writer per region at a time.
> - **N(P)** from the pool line; predicted from the RS heap max 2,147,483,648 B: global = (long)(max × 0.4f),
>   N = (int)(global × (0.9f × P) / 2 MiB) = **368 / 184 / 92 / 36** for P = 1.0 / 0.5 / 0.25 / 0.1, as filed. The cap
>   binds at 0.5, 0.25 and 0.1 (N < U − 1), not at 1.0 or in the control.
> - **Retained copies after a flush, traced:** a chunk stays reachable only through (a) the pool (`reclaimedChunks` +
>   `chunkIdMap`: pool chunks, at most N in total, idle or in use) or (b) the current chunk of a still-active memstore
>   segment (`MemStoreLABImpl.chunks`/`currChunk`). Nothing else keeps one: the WAL is off (`--writeToWAL=false`);
>   cache-on-write is off; the flush scanner is closed before `clearSnapshot`, so the snapshot's MSLAB refcount reaches
>   0 and `recycleChunks → putbackChunks` runs (`MemStoreLABImpl.java:263-299`); PE opens no scanner. Active
>   segments after the flush: system regions written since their last flush (`hbase:meta` info/table/rep_barrier,
>   `hbase:namespace` info: ≤ 4 stores, ≤ 1 chunk each) and none of `ChunkPoolT` (no write after the flush). Pool
>   chunks held by those segments count against N (order 65). **Allowance A = 6 chunks** (4 system stores + 1
>   `ChunkPoolT` late segment + 1 rounding). Instcheck (P = 0.1, 25,000 rows, U = 56): R_B = 11, R_L = 59.
> - **CH = 2,097,352 B** per retained chunk (2 MiB array + 16 B + `HeapByteBuffer` + `OnheapChunk` + nodes,
>   rounded up to 200 B).
> - **Disallow evidence:** TRACE pool-full lines in the write window (reading B to the flush), each naming
>   `maxCount= N`.

"""
AM['**B3g. Readings.**'] = """> **A8 (2026-12-10, stage-4 audit, before run 1) — B3f frozen bands** (replace the "≈"/±2 table; script
> `analyze_cluster.py`, frozen with this file; `binding` = P > 0 and N < U − 1):
> - **C0** (knob reaches the limit): P > 0: N within ±1 of the A7 prediction from the RS heap max; P = 0: the line
>   `data poolSizePercentage is less than 0` and no data pool line.
> - **C1** (validity: memstore holds the whole load until the manual flush): no `Finished flush` line of a
>   `ChunkPoolT` region between readings B and L, and exactly 8 (one per region) between L and the flush mark, whose
>   `dataSize` values sum to 4 × rows × 1052 B ± 0.5 %.
> - **C2** (positive control, usage passes every cap): R_L in `[U − 1, U + A]` at every P (P = 0 included).
> - **C3** (the cap): R_F and R_F60 in `[min(N, U − 1), min(N, U + 1) + A]`: P10 [255, 263], P05 [184, 190],
>   P025 [92, 98], P01 [36, 42], P00 [0, 6], C01 [23, 31] (with N as predicted).
> - **C5** (the check's operand, P > 0): in the first `data stats` line after the flush, created Y ≤ N, Y == N when
>   binding, else Y in `[U − 1, U + 1 + A]`; current pool size X in `[Y − A, Y]` (pool chunks in use by system
>   segments are not idle).
> - **C6** (disallow branch): binding: ≥ 1 pool-full TRACE line in the write window and every one names
>   `maxCount= N`; otherwise 0 such lines.
> - **C7** (real heap): `(T_x − T_B) − (R_x − R_B)·CH` in `[−16 MiB, +48 MiB]` for x = F, F60 (allowance: index/bloom
>   blocks of 8 new HFiles, RPC and metrics objects; instcheck residuals in results §1).
> - **Recorded only:** pool-full line counts, `reused` of the stats line, pre-flush heap T_L, the index pool line,
>   flush `heapSize`, PE throughput, the master's own pool.

"""
AM['**B3h. Controls.**'] = """> **A9 (2026-12-10, stage-4 audit, before run 1) — B3g verdict mapping** (`analyze_cluster.py`). Any missing or
> unreadable reading (heap JSON, pool line, stats line for P > 0, marks) → **Not confirmed**. R_F or R_F60 > N + A at
> a binding P, or X > N or Y > N (row 2), or R_F of P05, P025 and P01 within A of each other (row 3) → **Refuted**.
> Otherwise C1 or C2 fails → **Not confirmed** (row 6, limit not reached / premature flush); C7 fails → **Not
> confirmed** (heap not explained by retained chunks); any other band fails → **Not confirmed**; all bands pass at
> all six arms → **Confirmed — caps** (row 1 with control rows 5 and 7).

"""


def main():
    p = sys.argv[1]
    t = open(p).read()
    for k, v in AM.items():
        assert t.count(k) == 1, k
        t = t.replace(k, v + k)
    open(p, 'w').write(t)


if __name__ == '__main__':
    main()
