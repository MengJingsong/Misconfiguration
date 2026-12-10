#!/usr/bin/env python3
"""Order 68: insert the audit amendments A1-A9 (2026-12-10, before any reading of run 1) into case-amended.md, each
right before the heading that follows the text it changes. Usage: amend.py <case-amended.md>"""
import sys

R = '/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount-run1'
AM = {}
AM['**B2b. Knobs.**'] = """> **A1 (2026-12-10, stage-4 audit, before run 1) — B2a build and run.** No `mvn install` (the as-filed
> `-pl hbase-server -am install` would write the case build into the shared `~/.m2`, which already holds the node's
> 2.6.7 build). The probe is added to the per-case copy made by `copy-source.sh` (`""" + R + """/src`) and run with
> Maven online: `mvn -B -pl hbase-server test -Dtest=TestChunkPoolTuneMaxCount -Dhadoop.profile=3.0
> -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1
> -Dsurefire.secondPartForkCount=1 -Dcap.out=<readings file>` (harness `unit-run.sh`). The surefire JVM keeps the
> module default `${hbase-surefire.argLine}` (`-Xmx2200m -Xms1000m`, no GC flag: Parallel GC on JDK 8; the probe
> prints its JVM arguments); no `-DargLine`. Surefire counts (Tests run / Failures / Errors) are read, not Maven's
> exit code. Step 3 of B2e reads `Tests run: 1` (one test method runs all arms in order, A2).

"""
AM['**B2f. Predictions.**'] = """> **A2 (2026-12-10, stage-4 audit, before run 1) — B2c/B2d probe and instruments.** The sketch is implemented as the
> harness file `TestChunkPoolTuneMaxCount.java` (same package and tags, P = 0.0 / 0.25 / 0.5 / 1.0 (1.0 = default),
> chunk 256 KiB, global 64 MiB, index percent 0, initial 0, offheap false, no heap manager, D = 400, the sequence U0,
> U1, U2 (tune 128 MiB, line 444), U3, U4 (tune 32 MiB), U5a (tune 128 MiB, line 444 again), U5). Changes, none of
> which touches the claim:
> - **One test method, arms in order**, so a **discarded warm-up arm** `W` (P = 0.5, D = 40) runs first (lesson of
>   order 7). The P = 0 arm skips the observer call (no pool is registered, as in the RS).
> - **No probe-held chunk after a load.** The chunk list lives only inside `load()`, which takes the "loaded"
>   reading and returns the ids; `putbackChunks(ids)` runs after it returns. Each load gives two readings,
>   `Ux-loaded` (chunks held) and `Ux-flushed` (after putback); tune steps give one reading each.
> - **Real heap, TLAB-free** (orders 16, 26): `heapAfterGc()` (`MemoryMXBean` after `System.gc()`) is replaced by an
>   in-process live class histogram (`DiagnosticCommand` `gcRun`, `gcRunFinalization`, `gcRun`, `gcClassHistogram`,
>   the commands measure-lib `live-heap` runs; the library attaches from outside and cannot read at the probe's own
>   quiescent points). Read: live instances of exactly `org.apache.hadoop.hbase.regionserver.OnheapChunk` (`chunks`)
>   and the histogram `Total` (`totalDelta`), both as deltas to the arm baseline taken before the arm's creator is
>   built. Resolution: counts exact; Total exact to the byte for live objects.
> - **`created`** (`chunkCount`, the operand of `ChunkCreator.java:369`) is read by reflection on each reading.
> - **Every retained copy traced** (lesson of the last Hadoop batch): after `putbackChunks` a chunk is reachable only
>   from `reclaimedChunks` (idle pool chunks) and `chunkIdMap` (every pool chunk ever created and not dropped at
>   putback, **including the chunks the decrease polls out of the queue**, `ChunkCreator.java:452-457` vs 73, 267);
>   on-demand chunks and pool chunks that do not fit back are removed (`:397, 615`); `putbackChunks(Set)` keeps nothing
>   (`:594-622`). So live chunks = `mapped` at every reading (held chunks are mapped too). Bytes per chunk:
>   `byte[262144]` + 16 B header, `HeapByteBuffer`, `OnheapChunk` (40 B) with its `AtomicInteger`s, one `chunkIdMap`
>   node + `Integer`, one queue node: pre-freeze instcheck (D = 100) 262,399 B per retained chunk (255 B of objects).
> - **The B2f table is the output of `poolsim.unit_arm`** (harness `poolsim.py`, an exact model of `getChunk`,
>   `putbackChunks` and `onHeapMemoryTune` as traced in A3 of the case); every value of the filed table equals the
>   model's. The model also gives the readings the filed table leaves out (loaded `mapped`, `created` per stage).

"""
AM['**B2g. Readings.**'] = """> **A3 (2026-12-10, stage-4 audit, before run 1) — B2f frozen bands** (replace "approximately" and "±10 MiB";
> script `analyze_unit.py`, which takes every predicted value from `poolsim.unit_arm(P, D)`, both frozen with this
> file). At every one of the 10 readings of each arm P000 / P025 / P050 / P100 (CH = 262,144 B, MiB = 1,048,576 B):
> - **UA** (the knob reaches the check; line 444 writes it): `maxCount` == model (U0 = 256P; U2 and U5a = 512P; U4 =
>   128P; 0 at P = 0).
> - **UB** (the check's operand): `created` == model (U1 = 256P; U3 = min(D, 512P); U5 = 128 / 256 / 512).
> - **UC** (the disallow branch, loaded readings): `fromPool` == model and `held` == D, so D − fromPool chunks were
>   made on demand after `getChunk()` returned null.
> - **UD** (kept chunks): `mapped` == model and `poolSize` == model.
> - **UE** (real objects): live `OnheapChunk` delta in `[mapped, mapped + 1]` (+1: a stale interpreter slot).
> - **UF** (real heap): live Total delta in `[chunks·CH − 2 MiB, chunks·(CH + 1024 B) + 2 MiB]` (allowance: ≤ 1 KiB of
>   objects per chunk (255 B measured), plus probe/JUnit objects; the instcheck moved the Total by 2.9 KB at U0).
> Model values at D = 400 (U1 / U3 / U5 flushed `mapped`, U4 `mapped`, U5 `poolSize`): P = 0.25: 64 / 128 / 128, 128,
> 32; P = 0.5: 128 / 256 / 256, 256, 64; P = 1.0: 256 / 400 / 512, 400, 240; P = 0: 0 everywhere (as filed).

"""
AM['**B2h. Controls.**'] = """> **A4 (2026-12-10, stage-4 audit, before run 1) — B2g verdict mapping** (`analyze_unit.py`, first match wins):
> (1) any arm/stage missing, malformed or NA → **Not confirmed**; (2) P = 0 shows a pool (row 9) → **Not confirmed**
> (harness error); (3) main claim wrong (rows 2–4): for P > 0 U2 `maxCount` ≤ U0 `maxCount`; or U3 `created` > U2
> `maxCount` or U3 `poolSize` > `maxCount`; or, where the model predicts a difference, U3 flushed `poolSize` == U1's
> (P = 0.25, 0.5) or equal for P = 0.25 and 0.5 → **Refuted**; (4) secondary clause wrong (rows 5, 7): U4 `mapped` <
> U3 flushed `mapped` − 1, or, where the model predicts a smaller value, U5 flushed `poolSize` ≥ U3's → **Refuted
> (secondary clause)**, the main claim and the effect `caps` still standing; (5) UF fails (row 8) → **Not confirmed**;
> (6) any other band fails → **Not confirmed**; (7) all bands pass → **Confirmed — caps** (rows 1 and 6, control row 9).

"""
AM['**B3b. Knobs.**'] = """> **A5 (2026-12-10, stage-4 audit, before run 1) — B3a environment.** As filed the tier builds HBase from source
> with `mvn clean install` (shared `~/.m2`) and `assembly:single`; uses `$S4/conf/hbase-env.sh` with G1 and 2 GiB;
> and default ports. Replaced (environment.md §4, nothing about the claim changes):
> - The node's built distribution is copied into the run folder (`""" + R + """/hbase`); one arm folder per P under
>   `cluster/<phase>/<arm>/` holds conf, logs, pids, root, wal, tmp, zk. The site file is written by `cluster-run.sh`
>   with every key of the filed table (paths into the arm folder) plus ports 21891 / 16100 / 16110 / 16120 / 16130,
>   `hbase.hregion.memstore.chunkpool.initialsize=0.0`, `hbase.hregion.memstore.mslab.enabled=true`,
>   `hbase.hregion.compacting.memstore.type=NONE`, `hbase.hregion.memstore.flush.size=4294967296` (instead of 256 MiB:
>   no per-region flush inside a round of A6), `hbase.regionserver.maxlogs=256` and
>   `hbase.hstore.compactionThreshold=100` (no minor compaction during the readings; order 65 lesson).
> - Daemons start and stop with `hbase-daemon.sh` (ssh to localhost fails on the nodes); stop = `hbase master stop
>   --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit.
> - **RS heap 4 GiB, Parallel GC**: `HBASE_OPTS=-XX:+UseParallelGC` (setting `HBASE_OPTS` stops `bin/hbase` adding CMS),
>   `HBASE_REGIONSERVER_OPTS=-Xms4g -Xmx4g` + GC log; master, ZooKeeper and the PE client `HBASE_HEAPSIZE=1g`. The
>   filed G1 / 2 GiB is replaced because the RS heap max fixes every cap, and Parallel GC with -Xms = -Xmx gives a
>   constant max of 4,116,185,088 B (order 65, same nodes) from which A6 predicts the caps exactly; 4 GiB leaves room
>   for the A6 workload under the start memstore limit. `HeapMemoryManager` uses the same max
>   (`HeapMemoryManager.java:94-96, 400`).
> - The tuner `verif/FileHeapMemoryTuner.java` (harness `tuner/`) is compiled by `cluster-run.sh` against
>   `hbase --internal-classpath classpath` (the server classes; the default `hbase classpath` is the shaded client
>   one) and put on `HBASE_CLASSPATH`. Change to the filed sketch: it returns "no tuning" when the file's values equal
>   the current fractions, so each target is applied once (one `onHeapMemoryTune` call per change instead of one every
>   5 s), and it logs `VERIF-TUNER target …`.
> - `log4j2.properties` of the arm sets `org.apache.hadoop.hbase.regionserver.ChunkCreator` to TRACE at start (the
>   filed online DEBUG step is dropped): DEBUG gives the 300-s stats line, TRACE gives one `The chunk pool is full.
>   Reached maxCount= N. Creating chunk onheap.` line per on-demand chunk (`ChunkCreator.java:192-197`), the direct
>   record of the disallow branch.

"""
AM['**B3f. Predictions.**'] = """> **A6 (2026-12-10, stage-4 audit, before run 1) — B3b/B3c/B3e knobs, workload and procedure.**
> - **Knob values** P = 0.0 (control, no pool), 0.1, 0.25, 0.5, 1.0 (the default, `MemStoreLAB.java:64`): the filed
>   set {0.5, 0.25, 0} lacks the default and has two binding values only. One boot per P from empty data dirs, in
>   that order (a new arm folder per P replaces the `rm -rf`).
> - **Caps** (harness `caps.py`, Java float semantics of `ChunkCreator.java:95-97, 436, 482`,
>   `MemorySizeUtil.java:259-267`, `HeapMemoryManager.java:400`) from the RS heap max 4,116,185,088 B: memstore
>   0.25 → 1,029,046,272 B, 0.45 → 1,852,283,264 B; data-pool **N0 / N1 = 44 / 79, 110 / 198, 220 / 397, 441 / 794**
>   for P = 0.1, 0.25, 0.5, 1.0 (the filed 115/207 and 57/103 were for a 2 GiB G1 heap).
> - **Workload** (replaces the filed W1): one PE writer into one region, so the chunk count is exact:
>   `hbase pe --nomapred --rows=500000 --valueSize=1000 --autoFlush=false
>   --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1` (with WAL).
>   The filed W1 (1.6 M cells, 16 regions, 4 threads, ~1.7 GB) is larger than the start memstore limit, so flushes
>   would fire inside the round and the peak chunk demand would not be defined; this one stays below it:
>   500,000 × 1052 B = 526,000,000 B of cells (heap ≈ 0.58 GB < 0.95 × 1.03 GB) and **U = ceil(500000/1993) = 251**
>   chunks per round, above N1 at P = 0.1 and 0.25, between N0 and N1 at P = 0.5 (so the raised cap is
>   demand-bound there, the filed P = 1.0 unit column's case), below N0 at P = 1.0 (non-binding default).
> - **Procedure per boot** (`cluster-run.sh`, every step logged, `MARK <name> <epoch> <RS-log lines>` in `marks.txt`):
>   start; record the pool lines and `Starting, tuneOn=true`; RS heap max (measure-lib `jmx`); **discarded warm-up**
>   (PE 20,000 rows, same options, creates `TestTable`, then `flush 'TestTable'`); measure-lib `direct` once (JMX
>   attach warm-up); reading **B**; round **A** (PE 500,000 rows → reading **LA** → flush, wait for one more `Finished
>   flush of` line → 3 s → **FA**); **tune up** (`echo "0.45 0.20"` into the arm's `tuner-target`, wait for one more
>   `and memstore heap size to` RS line, ≤ 60 s, +1 s) → **T1**; round **C** (→ LC, FC); **tune down** (`"0.25 0.40"`)
>   → **T2**; **tune up again** (`"0.45 0.20"`) → **T3**; round **E** (→ LE, FE); stop; leftovers check. The filed
>   optional 5-min DEBUG wait is dropped (stats lines are recorded only).

> **A7 (2026-12-10, stage-4 audit, before run 1) — B3d instruments and the retained-copy count.**
> - **R_x** = live `OnheapChunk` instances in reading x, **T_x** = live Total bytes: measure-lib `live-heap <RS pid>
>   --classes org.apache.hadoop.hbase.regionserver.OnheapChunk` (GC + finalization + `GC.class_histogram`, TLAB-free;
>   counts exact). Replaces `GC.heap_info` (not TLAB-free) and the JMX memstore read (10-s cache; the `Finished flush`
>   line gives the exact flushed `dataSize` instead).
> - **Limits** from the RS log: `Allocating data MemStoreChunkPool … max count N`, `data max count for chunks
>   increased/decreased from X to Y` (line 442/444, 449), `… and memstore heap size to G` (`HeapMemoryManager.java:401`).
> - **Retained copies, traced:** a chunk stays reachable only through (a) `chunkIdMap` (every pool chunk ever created
>   and not dropped at putback, idle, in use or polled out by a decrease) and (b) the current chunk of a still-active
>   segment (system regions `hbase:meta`/`hbase:namespace`, ≤ 4 stores, and TestTable's new active segment). The WAL
>   holds the RPC cells, not MSLAB copies; flushing caches no block; PE opens no scanner (order 65 trace).
>   **S = 3** chunks of system stores taken from the pool at start (order 65: R_B = 3 at P = 0 and 14 = 3 + 11 at
>   P > 0), **W = 11** warm-up chunks (`ceil(20000/1993)`).
> - **Predicted readings** = `poolsim.cluster_arm(P, N0, N1, U)` (harness `poolsim.py`, the same exact model as A2,
>   with S and W). R at B / FA / T1 / FC / T2 / T3 / FE: P = 0: 3 everywhere; P = 0.1: 14 / 44 / 44 / 79 / 79 / 79 / 79;
>   P = 0.25: 14 / 110 / 110 / 198 / 198 / 198 / 198; P = 0.5: 14 / 220 / 220 / 254 / 254 / 254 / **285**; P = 1.0:
>   14 / 254 / 254 / 254 / 254 / 254 / 254. Loaded LA / LC / LE: 254 / 254 / 254 except LE = 286 (P = 0.1), 339
>   (P = 0.25), 285 (P = 0.5): the leaked chunks stay live beside the round's chunks. On-demand chunks (TRACE lines)
>   per round A / C / E: 210 / 175 / 207 (P = 0.1), 144 / 56 / 141 (0.25), 34 / 0 / 0 (0.5), 0 / 0 / 0 (1.0).
>   Two consequences of the traced code that the filed table did not show: at P = 0.5, R_FE = 285 > R_FC = 254, because
>   the re-raised cap lets `getChunk` create 31 new pool chunks while the 31 polled ones stay leaked; and the "no
>   regrowth" of the pool queue (filed E row) shows in round E as more on-demand chunks than round C (207 vs 175,
>   141 vs 56), since `R_FE` itself equals `R_FC` at binding P (pool + leaked = created).
> - **Allowance A = 6 chunks** for every count (≤ 4 system stores moving a chunk between pool and active segment at a
>   system flush, + 1 TestTable active segment, + 1 for U's rounding). **CH = 2,097,352 B** per kept chunk.

"""
AM['**B3g. Readings.**'] = """> **A8 (2026-12-10, stage-4 audit, before run 1) — B3f frozen bands** (replace the "≈" table and "±5 chunks", "±10%";
> script `analyze_cluster.py` with `caps.py` and `poolsim.py`, frozen with this file):
> - **C0** (knob and line 444): P > 0: start N within ±1 of N0; in the up1 / down / up2 tune windows exactly one
>   `data max count for chunks increased from N0 to N1` / `decreased from N1 to N0` / `increased from N0 to N1` line
>   (±1); P = 0: the `data poolSizePercentage is less than 0` line and no `data max count` line. Every P: exactly one
>   `and memstore heap size to G` line per tune window, G = 1,852,283,264 / 1,029,046,272 / 1,852,283,264 (±256 B).
> - **C1** (validity): exactly 4 `Finished flush` lines of TestTable per boot (warm-up, A, C, E), each round's
>   `dataSize` = 526,000,000 B ± 0.5 % (no flush inside a round).
> - **C2** (positive control, usage passes every cap): R_LA, R_LC, R_LE within model ± A.
> - **C3** (the cap and its tuning): R_B, R_FA, R_T1, R_FC, R_T2, R_T3, R_FE within model ± A.
> - **C4** (disallow branch): pool-full TRACE lines in round windows A (heap-B..flush-A), C (heap-T1..flush-C), E
>   (heap-T3..flush-E) within [max(0, model − A), model + A], each naming the round's maxCount (N0, N1, N1) ±1;
>   P = 0: none.
> - **C5** (real heap) at FA, T1, FC, T2, T3, FE: `(T_x − T_B) − (R_x − R_B)·CH` in [−16 MiB, +48 MiB] (block-cache
>   index/bloom blocks of up to 4 new HFiles, WAL and RPC objects, metrics; order 65 residuals ≤ 2.1 MiB).
> - **Recorded only:** stats lines, `VERIF-TUNER` lines, the index pool lines, loaded-point heap, heap-occupancy
>   alarm lines, flush heapSize, PE throughput.

"""
AM['**B3h. Controls.**'] = """> **A9 (2026-12-10, stage-4 audit, before run 1) — B3g verdict mapping** (`analyze_cluster.py`, first match wins):
> (1) any missing or unreadable reading (heap JSON, pool line, heap max, marks) → **Not confirmed**; (2) a tune window
> without its `memstore heap size to` line (row 2: tuner did not run, e.g. heap-occupancy alarm, case A3 (e)) →
> **Not confirmed** (runbook); (3) main claim wrong → **Refuted**: P > 0 with the tune applied but no `increased` line
> (line 444 not reached); where the model's R_FC − R_FA > 2A (P = 0.1, 0.25, 0.5), R_FC ≤ R_FA + A (row 3); R_FA > N0 +
> A, R_FC > N1 + A or R_FE > N1 + A (row 4); R_FA of P = 0.1, 0.25, 0.5 within A of each other (row 5);
> (4) secondary clause wrong → **Refuted (secondary clause)**, main claim and effect `caps` standing: where the model's
> leaked count at T2 > 2A, R_T2 < R_FC − A (row 7); where the model's E on-demand count exceeds C's by > 2A
> (P = 0.1, 0.25) and the TRACE lines pass C4 in rounds A and C, E's pool-full lines < model − A (the queue regrew: filed row 8's "DEBUG pool size", read on the
> TRACE lines); (5) C1 or C2 fails → **Not confirmed** (row 6: invalid run / limit not reached); (6) C5 fails →
> **Not confirmed**; (7) any other band fails → **Not confirmed**; (8) all bands pass at all five P → **Confirmed —
> caps** (rows 1 and 8, control row 9; P = 1.0 is the non-binding default, P = 0.5 the demand-bound raise).

"""


def main():
    p = sys.argv[1]
    s = open(p).read()
    for head, text in AM.items():
        assert s.count(head) == 1, head
        s = s.replace(head, text + head)
    open(p, 'w').write(s)


if __name__ == '__main__':
    main()
