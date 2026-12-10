#!/usr/bin/env python3
"""Order 71: insert the stage-4 audit amendments A1-A9 (2026-12-10, before any reading of run 1) into case-amended.md,
each next to the text it changes. Usage: amend.py <case-as-filed.md> <case-amended.md>"""
import sys
src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()
P = '> **[A%d, stage-4 audit 2026-12-10]** '

def before(anchor, text):
    global s
    i = s.index(anchor)
    s = s[:i] + text.strip('\n') + '\n\n' + s[i:]

def after(anchor, text):
    global s
    i = s.index(anchor)
    j = s.index('\n', i) + 1
    s = s[:j] + '\n' + text.strip('\n') + '\n\n' + s[j:]

after('After `stopReplayingFromWAL`, one more cell gives F = 1 with S = 52,801,056.', P % 1 + (
"Source-reading correction (no reading involved). After `stopReplayingFromWAL` the active segment holds N·c = "
"52,800,000 B > T, so the next writer's check at CompactingMemStore.java:430 fails (`successAdd = false`), and the "
"branch at line 444 pushes the **over-T replay segment** to the pipeline (`tryFlushInMemoryAndCompactingAsync`); "
"`preUpdate` returns false and `doAddOrUpsert` (AbstractMemStore.java:138-153) retries the cell on the new, empty "
"active segment. So the prediction is **F = 1 with S = N·c = 52,800,000** (not 52,801,056) and **active = c = 1,056** "
"after the extra cell. The test's assertion `(N + 1) * c` is replaced by `N * c`, plus `assertEquals(c, active)` "
"(harness `TestInMemoryFlushThresholdProbe.java`, marked A1)."))

after('**B2a. Environment and build.**', P % 2 + (
"Runbook as run (2026-12-10): the source copy is made with the stage-4 `copy-source.sh` into "
"`/mydata/jingsong-s4-hbase/<stem>-run1/src` on the node; **no `mvn install`** from the copy (the node's `~/.m2` "
"already holds every `2.6.7` module from the node build, environment.md §3). The probe file is the harness copy "
"`TestInMemoryFlushThresholdProbe.java` (the B2a class with A1, A3, A4 marked). Run: `mvn -B -pl hbase-server test "
"-Dtest=TestInMemoryFlushThresholdProbe -Dhadoop.profile=3.0 -DfailIfNoTests=false "
"-Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1` "
"(`-PrunMediumTests` is not needed with `-Dtest`); the JVM options are the module's `hbase-surefire.argLine` "
"(no `-DargLine`). N is read from `-Dprobe.n` (default 50,000 = the frozen value; only the pre-freeze "
"instcheck uses a smaller N). Script: `harness/unit-run.sh`."))

after('**B2d. Observables and instruments.**', P % 3 + (
"Added outputs and assertions, no change to the claim: `thresholdSweep` also asserts T against the B2b table and "
"`maxActiveAfterPut = ⌊T/c⌋·c` (the B2f column); every `PROBE` line also prints `Sdist` (each distinct pushed S with "
"its count), `hpcMin`/`hpcMax` (heap per cell over every pushed segment) and N. Note: at the moment "
"`flushInMemory` records a segment, the last admitted cell is reserved (data size) but not yet in the cell set, so "
"`getCellsCount()` is n − 1 and the heap excludes that cell; heap per cell is computed on the same n − 1 cells.\n\n"
+ P % 4 + "Runbook defect found in the pre-freeze instcheck (2026-12-10): `createRegionAndWAL` failed in all three "
"tests with `StreamLacksCapabilityException: hflush` (the WAL is on the local filesystem). Fix, as B3a already does "
"for the cluster: the probe sets `hbase.unsafe.stream.capability.enforce=false` on its `Configuration`. The tests "
"use SKIP_WAL, so nothing measured depends on the WAL."))

after('**B2g. Readings.**', P % 9 + (
"Frozen bands and verdict mapping for both tiers: see **B5** (added at the end of section B)."))

after('**B3a. Environment and build.**', P % 5 + (
"Runbook as run (2026-12-10): no rebuild. The node's distribution, built from the same tag with "
"`-Dhadoop.profile=3.0` (environment.md §3), is copied into the run folder (`$RUN/hbase`, environment.md §4). "
"`$RUN` = `/mydata/jingsong-s4-hbase/<stem>-run1/cluster/<phase>`; `hbase-site.xml` is the B3a file with literal "
"paths; the B3a log4j2 lines are appended to the run's copy of `conf/log4j2.properties`; instead of editing "
"`hbase-env.sh`, `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` and `HBASE_HEAPSIZE=4G` are exported (same "
"effect); `HBASE_OPTS` is left unset, so `bin/hbase` uses CMS on JDK 8. Standalone start/stop with "
"`start-hbase.sh`/`stop-hbase.sh --config`. Every DDL and load runs through `hbase shell -n <file>`; "
"`harness/regions.rb` lists each table's encoded region name (to select its log lines and /jmx key). "
"Script: `harness/cluster-run.sh` (one boot for all tables, the B3e order)."))

after('Read it after each load.', P % 6 + (
"The per-region `memStoreSize` is computed by `MetricsRegionWrapperImpl` every 45 s (MetricsRegionWrapperImpl.java:45, "
"80, 295-296: the sum of store **data** sizes) and /jmx values are cached ~10 s, so it is read **≥ 65 s after the "
"load ends** (B3e step 2.9), after step 2.5's `sleep 10`. Log windows: the T INFO line is taken from the lines "
"written by `create` (before L0); F and the flattened lines from L0 to the end of the `sleep 10` (L1); `t_pc`'s "
"`Finished flush of … <enc>` lines from L0 to the /jmx read. The flattened DEBUG line prints the CSLM segment "
"(`Segment.toString`, Segment.java:418-427) after `waitForUpdates`, so its `cellSize` is the pushed S of one "
"in-memory-flushed segment; segments merged without being flattened are not printed (counted only in F)."))

after('  - At least 3 `Finished flush` lines.', P % 7 + (
"Arithmetic correction (no reading involved): a disk flush is requested when the region's memstore **heap** "
"exceeds 16 MiB (HRegion.java:5225-5226), and each flush cycle also takes the batch in flight; 50,000 cells are "
"≈ 52.8 MB of data and ≈ 57–60 MB of heap, i.e. 2–3 cycles, so 3 is not guaranteed. Band: **≥ 2** `Finished flush` "
"lines for the `t_pc` region between L0 and the /jmx read (none = the positive control did not move). Flattened S "
"for `t_pc`: at least one = 2,097,216, every other one < T (a segment pushed by `snapshot()` at a disk flush has any "
"size below T, CompactingMemStore.java:197-221) and none > T + 1,056."))

after('4. **Optional WAL-replay bypass.**', P % 8 + (
"Run in run 1 (after `t_pc`), on a new `t_f001` (factor 0.01). The wait in step 4.3 is for the region's first "
"`Finished flush of … <enc>` line after the restart (≤ 600 s). Band (only if a `Replaying edits from …<enc>` line "
"exists): 0 `IN-MEMORY FLUSH` lines between it and the region's next `Finished flush`. No `Replaying edits` line → "
"\"not tested\" (B3g), which leaves the cluster verdict unchanged. The extra 100 cells of step 4.5 are recorded "
"only (100 < 1,272 cells per segment, so 0 in-memory flushes are expected). **Step 5 (heap dump) is not run**: there "
"is no Eclipse MAT on the nodes and the step is optional; the real heap of one active segment stays unmeasured "
"(gap named in results §1.1)."))

before('## C. Sources read', (
"""**B5. Frozen bands and verdict mapping** (**A9**, stage-4 audit 2026-12-10, added before any reading of run 1). Every band is on a quantity the claim needs; side observations are recorded only. Instruments and their resolution: unit — the probe's reads of HBase's own segment accounting (`getDataSize`, `getHeapSize`, `getCellsCount`, `getInmemoryFlushSize`), exact (1 B / 1 cell); cluster — the T INFO line (printed with 2 decimals of its unit: ±5,243 B at MB), the TRACE `IN-MEMORY FLUSH` line count (exact), the flattened DEBUG line's `cellSize` (exact bytes), /jmx `memStoreSize` (exact bytes, 45 s refresh, A6), `Finished flush of` line count (exact). No band is a JVM heap reading, so no JVM/instrument noise allowance is needed. Retained copies: the compared quantity is HBase's data-size counter, which counts each admitted cell once (`Cell.getSerializedSize`, 1,056 B), whatever the MSLAB copy or the RPC buffer; no other copy enters it.

Unit tier (`analyze_unit.py`), N = 50,000, c = 1,056, n = ⌊T/c⌋ + 1:

| Band | Reading | Pass if |
|---|---|---|
| U0 validity | every PROBE line, surefire counts | all 7 PROBE lines present, c = 1,056 and N = 50,000 on each, 3 tests ran |
| U1 T (×4) | `T=` of each sweep line | = 2,097,148 / 1,342,177 / 6,710,886 / 13,421,772 |
| U2 S and F (×4) | `Sdist` | exactly {n·c : ⌊N/n⌋} = {2,097,216: 25} / {1,343,232: 39} / {6,711,936: 7} / {13,422,816: 3} |
| U3 max active (×4) | `maxActiveAfterPut` | = (n − 1)·c = 2,096,160 / 1,342,176 / 6,710,880 / 13,421,760 |
| U4 heap per cell | `hpcMin`, `hpcMax` over the 4 sweep lines | max/min ≤ 1.02 |
| U5 concurrent | `concurrent` line | T = 1,342,177, every S in (1,342,177, 1,343,233], F = 39 ± 1 |
| U6 replay | `replay-on`, `replay-off+1` | on: F = 0, active = 52,800,000; off+1: F = 1, Sdist = {52,800,000: 1}, active = 1,056 (A1) |

Cluster tier (`analyze_cluster.py`), N = 50,000 per table:

| Band | Reading | Pass if |
|---|---|---|
| C1 T (t_def, t_f001, t_f005, t_f010) | last `Store=f, in-memory flush size threshold=` line in the create window | within ±0.005 of its printed unit of 2,097,148 / 1,342,177 / 6,710,886 / 13,421,772 |
| C2 F (same 4) | `IN-MEMORY FLUSH` lines, L0–L1 | 25 / 39 / 7 / 3, ± 1 |
| C3 S (same 4) | flattened `cellSize` values, L0–L1 | 1 ≤ count ≤ F, every one = 2,097,216 / 1,343,232 / 6,711,936 / 13,422,816 |
| C4 store total (t_none + the 4) | /jmx `memStoreSize` ≥ 65 s after the load | 52,800,000 ± 2 % |
| C5 t_none | its windows | 0 `IN-MEMORY FLUSH`, 0 flattened, no T line |
| C6 t_pc | its windows and /jmx | ≥ 2 `Finished flush` (A7), memStoreSize < 18,874,432, flattened S as in A7 |
| R replay (optional) | A8 | 0 `IN-MEMORY FLUSH` between `Replaying edits` and the next `Finished flush` of the region; not tested if no `Replaying edits` line |

Verdict mapping (each analyzer, applied in this order): (1) **Not confirmed** if the data are invalid or incomplete (U0 fails; a PROBE line, mark, region name, T INFO line of a BASIC table or /jmx reading is missing), F = 0 for a compacting store (B2g/B3g "store not a CompactingMemStore"), `t_none` shows in-memory or flattened lines, or `t_pc` shows no disk flush. (2) **Refuted** if any pushed/flattened S > T + c (any arm), if T or S does not move with the factor (U1 fails, or the four T or S values are not all distinct), or (cluster) a BASIC table's memStoreSize ≤ 2T and < N·c/2 (the store total tracks T, B3g). (3) **Confirmed — caps** if every band passes (R passes or is not tested). (4) Otherwise **Partial**, naming the failed bands (for example U6/R failing = B2g/B3g "bypass not as traced"). Partial and Not confirmed do not settle the tier (tier rule 2026-12-07)."""))

open(dst, 'w').write(s)
print('ok')
