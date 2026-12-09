# hbase.master.store.region.flush.size — verification solution  <!-- file: cases/hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`MasterRegionFlusherAndCompactor.java:245`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegionFlusherAndCompactor.java#L245), in `shouldFlush(long changes)`: `boolean flush = heapSize + offHeapSize >= flushSize \|\| changes > flushPerChanges;`. The line is the condition; the `if` that acts on it is `if (shouldFlush(changes))` at `MasterRegionFlusherAndCompactor.java:255` (in `onUpdate`) and `if (!shouldFlush(...))` at `:233` (in `flushLoop`). The line has two disjuncts; this case takes the memory one (`flushSize`). The other (`flushPerChanges`, key `hbase.master.store.region.flush.per.changes`) caps a count of edits and is held out of the way in both tiers. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the HMaster's local region (`master:store`, the procedure store) has no RegionServer flusher, so this check is its only size-triggered flush; when memstore heap+off-heap reaches `flushSize` it wakes the flush thread, and the same value, injected as `hbase.hregion.memstore.flush.size` into the region's configuration, also sets a hard write-blocking ceiling at 4 × `flushSize` (`HRegion.checkResources`). Memstore therefore stays at about `flushSize`, with an asynchronous overshoot bounded by 4 × `flushSize`. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.master.store.region.flush.size` (exact key, no placeholder).
- Kind: configuration key.
- Declared: [`MasterRegionFactory.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegionFactory.java#L59) (`private static final String FLUSH_SIZE_KEY = "hbase.master.store.region.flush.size";`). The default is `DEFAULT_FLUSH_SIZE = TableDescriptorBuilder.DEFAULT_MEMSTORE_FLUSH_SIZE` (`MasterRegionFactory.java:61`), which is `1024 * 1024 * 128L` = 134217728 bytes (`hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java:229`).
- `hbase-default.xml` entry: none. The key is not in `hbase-common/src/main/resources/hbase-default.xml`, so only the Java default applies. The general `hbase.hregion.memstore.flush.size` (hbase-default.xml:723, also 134217728) does **not** apply to the master region: `MasterRegion.create` overwrites that key in the region's private copy of the configuration with this key's value (`MasterRegion.java:454` → `MasterRegionFlusherAndCompactor.java:129`).
- Unit: bytes (a long).
- Read: once, in `MasterRegionFactory.create(Server)` at `MasterRegionFactory.java:120` (`conf.getLong(FLUSH_SIZE_KEY, DEFAULT_FLUSH_SIZE)`). It is called from `HMaster.finishActiveMasterInitialization` (`HMaster.java:991`), so the process that reads it is the **active HMaster**.
- How to set: `hbase-site.xml` on the master host. It is read once when the master becomes active, so a change needs an **HMaster restart**. `update_config` has no effect because no `ConfigurationObserver` re-reads it.
- Related sources, named for completeness:
  - `hbase.hregion.memstore.block.multiplier` (HConstants.java:473, default 4 at :479; hbase-default.xml:759). The master region inherits it from the base configuration (copied at `MasterRegion.java:451`), and it multiplies `flushSize` into the blocking ceiling.
  - `hbase.master.store.region.flush.per.changes` (`MasterRegionFactory.java:63`, default 1,000,000) is the other disjunct.
  - `hbase.master.store.region.flush.interval.ms` (`:67`, default 15 min) is a time-triggered flush.
  - `hbase.master.store.region.maxwals` (`:51`, default 10) triggers a flush when the WAL count is exceeded.
  - `hbase.master.store.region.compact.min` (`:72`, default 4).

**A2. What it caps.** The HMaster's **heap** (and off-heap, if off-heap memstore is configured) held by the memstore of the single master local region `master:store`. Its four families are `info`, `proc`, `rs` and `state` (`MasterRegionFactory.java:94-101`). The writers are the procedure store (`RegionProcedureStore`), the region-server list (`MasterRegionServerList`), `MasterStateStore` and `RegionStateStore`/`AssignmentManager` for the meta location. The compared quantity is `region.getMemStoreHeapSize() + region.getMemStoreOffHeapSize()`, the region's `memStoreSizing` (`HRegion.java:1411-1418`). That figure covers the active segments plus any snapshot still being flushed. As a side effect, the key also sizes the region's **disk** units: each flush writes one HFile per non-empty family of about one flush's worth of data under `<hbase.rootdir>/MasterData/data/master/store/<enc>/<cf>/`. The WAL roll size is also set to `flushSize` (`MasterRegionWALRoller.java:105-106`: block size `2 × flushSize`, roll multiplier 0.5).

**A3. Mechanism.**
1. Startup: `MasterRegionFactory.create` reads the key (`MasterRegionFactory.java:120`) and puts it in `MasterRegionParams` (`:124`). `MasterRegion.create` makes a new `Configuration` copy (`MasterRegion.java:451`) and calls `MasterRegionFlusherAndCompactor.setupConf` (`MasterRegion.java:454`). That method writes `hbase.hregion.memstore.flush.size = flushSize`, `hbase.regionserver.flush.per.changes = flushPerChanges` and the periodic interval into the copy (`MasterRegionFlusherAndCompactor.java:129-131`).
2. The region is opened with `rsServices = null` (`MasterRegion.java:321`, `:365`). `HRegion.setHTableSpecificConf` (`HRegion.java:929-943`) finds no table-level `MEMSTORE_FLUSHSIZE` on `TABLE_DESC`, so it takes `memstoreFlushSize = flushSize` from the injected key (`:936-939`) and `blockingMemStoreSize = flushSize × multiplier` (`:940-942`).
3. The flusher is constructed with the same `flushSize` (`MasterRegion.java:526-528`), and a daemon thread `master:store-Flusher` starts (`MasterRegionFlusherAndCompactor.java:116-118`).
4. Every write goes through `MasterRegion.update0` (`MasterRegion.java:160-188`). It calls `action.update(region)` (an `HRegion.put` or `mutateRowsWithLocks`), then `flusherAndCompactor.onUpdate()` (`:165`).
5. `onUpdate` (`MasterRegionFlusherAndCompactor.java:253-258`) increments the change counter and evaluates **the check** [`MasterRegionFlusherAndCompactor.java:245`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegionFlusherAndCompactor.java#L245) inside `if (shouldFlush(changes))` at `:255`.
   - **True** (`heap + offHeap >= flushSize`): `requestFlush()` (`:260-271`) sets `flushRequest` and signals `flushCond`. The writer is not delayed.
   - **False**: nothing happens. Memstore keeps growing until the next update crosses the limit, the periodic interval expires (`:195-198`), or the WAL roller asks for a flush because there are more than `maxwals` WALs (`MasterRegionWALRoller.java:85-90`).
6. The flush thread (`flushLoop`, `:189-240`) wakes up, resets the change counter (`:212`) and calls `region.flush(true)` (`:214`), which flushes all stores. A flush `IOException` aborts the master (`:216-219`). It may then schedule a compaction (`:221-229`). It clears `flushRequest` only if the check at `:233` (same `shouldFlush`) is now false; otherwise it flushes again right away.
7. Hard ceiling: before each mutation, `HRegion.checkResources` (called from `put` at `HRegion.java:3294` and from `batchMutate` at `:4592`; the latter covers `mutateRowsWithLocks`, `:7618`) throws `RegionTooBusyException` if `heap + offHeap > blockingMemStoreSize` (`HRegion.java:5113`). The master region is not a meta region, so the `isMetaRegion` exemption at `:5108` does not apply. Its `requestFlush()` is a no-op because `rsServices == null` (`HRegion.java:8619-8623`). `update0` catches the exception, calls `onUpdate()` again and retries with backoff, up to `hbase.master.region.update.max.retries` = 9 times (`MasterRegion.java:138-141`, `:167-180`). It then **aborts the master** (`:173-175`).

Overshoot and bypasses:
- (a) The check runs **after** the write (`MasterRegion.java:164-165`), and the flush is asynchronous. Until the flush commits, writes keep landing and the snapshot stays counted, so memstore can exceed `flushSize` by whatever is written during one flush. The bound is `4 × flushSize` plus one mutation, because `checkResources` compares the size before the write.
- (b) HRegion's own size-triggered flush requests (`requestFlushIfNeeded`, `HRegion.java:8613-8616`) do nothing here (`rsServices == null`), so `:245` is the **only** size trigger.
- (c) The comparison is `>=` here, while HRegion's `isFlushSize` uses `>` (`:5225-5227`). The difference is immaterial.
- (d) A single mutation larger than `flushSize` is not refused. Only `hbase.server.keyvalue.maxsize` (`HRegion.java:908`, default 10 MB) limits a cell.
- (e) `flushSize` is not validated (no `> 0` check in `MasterRegionFactory`). A value ≤ 0 makes every update request a flush. In HRegion, a value ≤ 0 is passed straight to `memstoreFlushSize`, because the `HConstants` `ConfigKey` validator applies only where keys are validated. This does not matter for the knob values used here.

**A4. Other consumers.**
- MSLAB chunks. Master region cells are copied into 2 MB MSLAB chunks (`MemStoreLAB.java:54`). The master initializes `ChunkCreator` (`HMaster.java:954`, `HRegionServer.java:1804-1824`), and the chunk pool may retain up to `globalMemStoreSize × 1.0` (`MemStoreLAB.java:64`) after a flush. Process heap therefore tracks the **high-water mark** of master-region memstore, rounded up to chunks per store, rather than falling back after each flush.
- The master region is not registered with `RegionServerAccounting`, so the global memstore limit `hbase.regionserver.global.memstore.size` does not cover it.
- Other master heap is outside this key's control:
  - procedure objects held in `ProcedureExecutor`
  - the block cache (`info` family is in-memory, `MasterRegionFactory.java:96`)
  - the WAL ring buffer (`hbase.master.store.ringbuffer.slot.count`)
  - RPC buffers, `AssignmentManager` region state maps
  - any regions the master itself carries (none by default)
- Disk outside this key's control: master WALs under `<hbase.wal.dir>/MasterData/WALs` (count capped by `maxwals`, roll size tied to `flushSize`); archived HFiles and WALs under `<rootdir>/archive` and `oldWALs` (suffixes `$-masterlocalhfile-$`, `$masterlocalwal$`), removed by the cleaners.

**A5. Evidence beyond the source.**
- `hbase-server/src/test/java/org/apache/hadoop/hbase/master/region/TestMasterRegionFlush.java`: `testTriggerFlushBySize` uses a mocked `HRegion` to check that a flush fires once heap+off-heap reaches 1 MB and not below it. It checks the trigger, not the size actually retained by a real region.
- `MasterRegionTestBase.java` builds a real `MasterRegion` on the local filesystem; this case reuses it.
- The class javadoc (`MasterRegionFlusherAndCompactor.java:47-58`) states the intent.
- `HRegion.java:5100-5105` documents the blocking behaviour.
- `hbase-default.xml:759-770` documents `hbase.hregion.memstore.block.multiplier`.
- No HBase reference guide section documents `hbase.master.store.region.*`; none relied on.

## B. Verification solution

**B1. Claim under test.** While the HMaster's local region receives writes, its memstore (heap + off-heap) is flushed each time it reaches `F = hbase.master.store.region.flush.size`. It is never more than `4·F` plus one mutation, and the number of flushes over a workload that writes `W` bytes of memstore is about `W/F`, between `W/(4F)` and `W/F + 1`. Lowering `F` lowers the peak retained memstore (and the master's heap high-water mark) roughly in proportion. Raising `F` above `W` lets memstore grow to `W` with no size-triggered flush.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5. Copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ /mydata/$USER/hbase-unit/` (any local directory of ≥ 20 GB). Never build in the shared copy.
- Build: `cd /mydata/$USER/hbase-unit && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/master/region/TestMasterRegionFlushSizeCap.java`, in the same package so it can reach the package-private fields `MasterRegion.region` (`MasterRegion.java:121`) and `flusherAndCompactor`.
- It extends `MasterRegionTestBase` (JUnit 5), which builds a real `MasterRegion` on the local filesystem under `htu.getDataTestDir()` (inside `hbase-server/target/test-data/`), with a mocked `Server`. The base class turns MSLAB off (`MasterRegionTestBase.java:83`), so the operand is exact cell accounting with no chunk rounding.
- Surefire JVM options: keep the module default heap; the largest run below holds ≤ 64 MB of memstore. Pass `-Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1` if the build forks more than one JVM.

> **A1 (2026-12-08, stage-4 audit, before run 1) — B2a build and run.** Do not run `mvn install` (the as-filed
> `-pl hbase-server -am install` would install the case build into the shared `~/.m2`). The test class is added to the
> per-case copy made by `copy-source.sh` (`/mydata/jingsong-s4-hbase/<stem>-run1/src`) and run with Maven online:
> `mvn -B -pl hbase-server test -Dtest=TestMasterRegionFlushSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1` (harness
> `unit-run.sh`). The surefire JVM keeps the module default `${hbase-surefire.argLine}` (`-Xmx2200m`, no GC flag: Parallel
> GC on JDK 8); no `-DargLine`. The class is tagged `MasterTests` + `MediumTests` (6-min timeout per test method from
> `HBaseJupiterExtension`), so each arm is its own test method (A2). Surefire counts (Tests run / Failures / Errors) are
> read, not Maven's exit code.

**B2b. Knobs.**
- `F` ∈ {1 MiB, 4 MiB, 16 MiB}: three points to show proportionality. Also `F` = 128 MiB (default) as the "cap above workload" control, since the workload writes about 70 MiB of heap.
- `F` is set through `configure(MasterRegionParams)` from the system property `cap.flushSize`. This is the same path as `MasterRegionFactory.java:120-124`, minus the `Configuration` lookup.
- Held fixed so that only the size disjunct can fire:
  - `flushPerChanges = 1_000_000_000` (the HRegion maximum, `HRegion.java:1561`)
  - `flushIntervalMs = 1 h`
  - `maxWals = 100000` (no WAL-count flush)
  - `rollPeriodMs = 1 h`
  - `compactMin = 100000` (no compaction, so one HFile per flush stays countable)
- Writer threads `T` ∈ {1, 8}, via `cap.threads`. `T = 8` probes the asynchronous overshoot.

**B2c. Workload.**
- `N` puts of one cell each into family `f1` (`CF1`), qualifier `q`, with a 1024-byte value and row key `String.format("t%02d-%010d", thread, i)`.
- Each put goes through `region.update(r -> r.put(put))`, the production `update0` path, including `onUpdate()`.
- Size: `cap.totalBytes` = 64 MiB of values, so `N = 65536` (split across `T` threads). Each cell holds about 1024 B of value, plus about 40 B of key and about 100 B of `KeyValue`/skip-list heap overhead, so the memstore heap written is `W` ≈ 65536 × ~1.17 KB ≈ 72–80 MiB.
- That is `W/F` ≈ 72 flushes at 1 MiB, 18 at 4 MiB and 4–5 at 16 MiB, and no size-triggered flush at 128 MiB (W < F).
- The exact `W` is measured, not assumed. It is the sum of the per-flush sizes plus the final memstore; see B2d.

**B2d. Observables and instruments.**
- (1) The operand `h = region.region.getMemStoreHeapSize() + region.region.getMemStoreOffHeapSize()`:
  - sampled by each writer right after every `update` returns, which is when `onUpdate` evaluates `:245`
  - sampled by a separate sampler thread every 1 ms (`ScheduledExecutorService`) to catch peaks while a flush is running
  - `max(h)` is kept in an `AtomicLong`, and the time series `(ms, h)` is written to `target/cap-F<F>-T<T>.csv`.
- (2) Flush count: `region.region.getStore(CF1).getStorefilesCount()` at the end. With compaction disabled, this equals the number of flushes that wrote `f1`.
- (3) Per-flush operand at flush start: the `HRegion` INFO line `Flushing <enc> 4/4 column families, dataSize=… heapSize=…` (`HRegion.java:2902`) and the line `Finished flush of dataSize ~… heapSize ~…` (`:3099`), both in the surefire output `hbase-server/target/surefire-reports/…-output.txt`.
- (4) `region.region.getBlockedRequestsCount()` (`HRegion.java:1436`): the number of `checkResources` rejections at `4F`.
- (5) `W` = the sum over flushes of `heapSize` from (3), plus the final `h`.
- Not observable directly: the moment the flush thread wakes up. Its effect is inferred from the drop in `h`.

**B2e. Procedure.**
1. Write the test class:
   ```java
   package org.apache.hadoop.hbase.master.region;
   // imports: MasterRegionTestBase deps, HRegion, Put, Bytes, java.util.concurrent.*
   public class TestMasterRegionFlushSizeCap extends MasterRegionTestBase {
     static final long F = Long.getLong("cap.flushSize", 1L << 20);
     @Override protected void configure(MasterRegionParams p) {
       p.flushSize(F).flushPerChanges(1_000_000_000L)
        .flushIntervalMs(TimeUnit.HOURS.toMillis(1)).compactMin(100_000)
        .maxWals(100_000).rollPeriodMs(TimeUnit.HOURS.toMillis(1));
     }
     @org.junit.jupiter.api.Test public void sweep() throws Exception {
       int T = Integer.getInteger("cap.threads", 1);
       long total = Long.getLong("cap.totalBytes", 64L << 20);
       int n = (int) (total / 1024 / T);
       HRegion r = region.region;
       AtomicLong max = new AtomicLong();
       // sampler: every 1 ms, h = r.getMemStoreHeapSize()+r.getMemStoreOffHeapSize();
       //          max.accumulateAndGet(h, Math::max); append (ms,h) to CSV
       // T writer threads: for i<n: Put p = new Put(row(t,i)).addColumn(CF1, QUALIFIER, val1k);
       //          region.update(x -> x.put(p)); sample h, update max
       // join writers; wait 2 s for an in-flight flush; stop sampler
       System.out.printf("CAP F=%d T=%d max=%d files=%d final=%d blocked=%d%n", F, T, max.get(),
         r.getStore(CF1).getStorefilesCount(), r.getMemStoreHeapSize() + r.getMemStoreOffHeapSize(),
         r.getBlockedRequestsCount());
     }
   }
   ```
2. For each `F` in `1048576 4194304 16777216 134217728` and each `T` in `1 8`, run:
   `mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestMasterRegionFlushSizeCap#sweep -Dcap.flushSize=$F -Dcap.threads=$T -DfailIfNoTests=false`.
   Then copy the surefire output and CSV to `/mydata/$USER/hbase-unit-results/F$F-T$T/`.
3. From each output, take the `CAP` line, `grep -c "Finished flush of"`, and the `heapSize=` values from the `Flushing` lines.
4. Repeat each configuration 3 times.

> **A2 (2026-12-08, stage-4 audit, before run 1) — B2b/B2e arms and repetitions.** All arms run in ONE surefire
> JVM, as five test methods in name order: `a1_F1M_T1`, `a2_F4M_T1`, `a3_F16M_T1`, `a4_F128M_T1`, `a5_F1M_T8`. Each
> method runs one discarded warm-up rep (4 MiB of values, same F and T; lesson of order 7) and then 3 measured reps
> of 64 MiB of values (N = 65536 cells; T = 8: 8 × 8192 plus the two cells of A3). Every rep builds a fresh
> `MasterRegion` (`tearDown()` + `setUp()`; `configure(MasterRegionParams)` reads the arm's F), so `F` reaches the
> region through the same params path as `MasterRegionFactory.java:120-124`. This replaces the per-configuration
> `mvn` runs with `-Dcap.flushSize`/`-Dcap.threads` (same values, same path). The fixed knobs of B2b are unchanged.
> `cap.totalBytes`, `cap.warmBytes` and `cap.reps` exist only for the pre-freeze instcheck (6 MiB, 1 MiB, 1 rep).

> **A3 (2026-12-08, stage-4 audit, before run 1; from the pre-freeze instcheck, no reading of run 1) — B2c/B2d
> operand accounting and instruments.**
> - The heap accounted per cell is not one constant: the first cell of every memstore segment adds a fixed overhead.
>   The probe measures per rep `h1` (h after the first put into the empty memstore) and `h2` (after the second) and
>   sets `c = h2 − h1` (heap of one cell) and `s = h1 − c` (once per segment). Instcheck: `c = 1152 B`, `s = 512 B`
>   (`h1 = 1664`). With every row key of the same length every cell has the same `c`, so `h` = (cells in memstore,
>   snapshot included) × c + s, and **W = N × c + s = 75,497,984 B ≈ 72.0 MiB** for N = 65536 (inside the as-filed
>   72–80 MiB; below F = 128 MiB, so that arm is the cap-above-workload control).
> - Per-flush heap (observable 3) = entries of each `f1` HFile (`HStoreFile.getReader().getEntries()`, files in
>   max-seq-id order; compaction is off, so one HFile per flush) × c + s. This is exact and in-process; the as-filed
>   `Flushing`/`Finished flush` log lines are kept as a recorded-only cross-check (`flush-lines.txt`; the `Flushing`
>   line prints 2-decimal MB).
> - `max(h)`, the flush count (`f1` HFiles), `blocked` and the final `h` (`hend`) as filed. The writer reads `h` after
>   every `update` returns (for T = 1 this sees every local maximum, since `h` rises only at a write); the 1 ms sampler
>   and its CSV as filed. Quiescence before the final readings: no flush requested (`flushRequest`, read by reflection)
>   and `h` unchanged for 300 ms (at most 60 s).
> - **Real heap (added, audit group A).** A live class histogram is taken in-process at the rep's baseline (fresh
>   region, before any write) and at quiescence: `DiagnosticCommand` `gcRun`, `gcRunFinalization`, `gcClassHistogram`,
>   i.e. the same `jcmd` commands that `measure-lib` `live-heap` runs (TLAB-free; the library attaches from outside
>   the JVM and cannot take a reading at the test's own quiescent point, so the in-process form is used). Read:
>   instances of exactly `org.apache.hadoop.hbase.KeyValue` (`kvDelta`, end − baseline) and the `Total` (recorded only).
>   With MSLAB off (base class) every memstore cell is the `Put`'s own `KeyValue` object
>   (`Segment.maybeCloneWithAllocator`, `Segment.java:157-160`), so `kvDelta` = cells still held = `(hend − s)/c`
>   (0 when `hend` = 0). Instcheck: equal in all 10 reps. Resolution: exact counts; allowance ±128 for `KeyValue`s
>   held outside the memstore (WAL ring-buffer slots, 16 in the base class).

**B2f. Predictions** (W ≈ 72–80 MiB, measured per run).

| F | T | max(h) | flushes (f1 HFiles) | per-flush heapSize at "Flushing" | blocked |
|---|---|---|---|---|---|
| 1 MiB | 1 | ≥ 1 MiB and ≤ 4 MiB + 1.2 KB; expected ≤ 2 MiB | between W/(4 MiB) ≈ 18 and W/1 MiB + 1 ≈ 81; expected ≈ 60–80 | ≥ 1 MiB − 1.2 KB, mostly within [1, 2) MiB | 0 expected |
| 1 MiB | 8 | ≤ 4 MiB + 8 × 1.2 KB (strict) | ≥ 18 | ≥ 1 MiB | may be > 0; all rejections at > 4 MiB |
| 4 MiB | 1 | ≥ 4 MiB, ≤ 16 MiB; expected ≤ 8 MiB | between ≈ 5 and ≈ 20; expected ≈ 15–20 | ≥ 4 MiB, mostly within [4, 8) MiB | 0 |
| 16 MiB | 1 | ≥ 16 MiB, ≤ 64 MiB; expected ≤ 32 MiB | between 1 and ≈ 5; expected 4–5 | ≥ 16 MiB | 0 |
| 128 MiB | 1 | ≈ W (72–80 MiB): grows linearly, no drop | 0 | none | 0 |

Relations:
- `max(h)` rises monotonically with `F`, and `max(h)/F` stays ≤ 4 for every `F` < W.
- Flush count × F is about `W`, within a factor of 4 below and never above `W + F`.

> **A4 (2026-12-08, stage-4 audit, before run 1) — B2f frozen bands** (the B2f table's "expected" values, the
> per-flush "mostly within [F, 2F)" and `blocked` become **recorded only**). Per rep, with `CEIL = 4F + T·c + 1024`
> (T writers can each pass `checkResources` at `h ≤ 4F`, `HRegion.java:5110`, and then add one cell; 1024 B covers `s`
> at a new segment's first cell). Script: `analyze_unit.py` (frozen with this file).
> - **U1** (W > F): `F ≤ max(h) ≤ CEIL`.
> - **U2** (W > F): `files ≥ 1` and `files ≥ ⌊(W − hend)/CEIL⌋`; for T = 1 also `files ≤ ⌊(W − hend)/F⌋ + 1`.
> - **U3** (W > F): every per-flush heap ≤ CEIL; for T = 1 at most one per-flush heap < F (A5); T = 8: sub-F
>   flushes recorded only.
> - **U4** (W > F, real heap): `hend < F` and `|kvDelta − (hend − s)/c| ≤ 128`.
> - **U5** (W ≤ F, the F = 128 MiB control): `files = 0`, `|max(h) − W| ≤ 1024`, `|hend − W| ≤ 1024`,
>   `|kvDelta − N| ≤ 128` (memstore and real heap grow to W, no drop).
> - **V** (every rep, validity): cell conservation `Σ entries + (hend − s)/c = N` exactly, one entry count per file.
> - **U7** (relation): mean `max(h)` over the reps rises strictly with F: F1M-T1 < F4M-T1 < F16M-T1 < F128M-T1.
> - Recorded only: `max(h)/F`, `blocked`, per-flush heap spread, the T = 8 sub-F flushes, `Total` heap delta, `writeMs`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| For every F < W, `max(h)` ≤ 4F + one mutation, flushes ≈ W/F, and every "Flushing" heapSize ≥ F | Claim confirmed: usage follows the constraint |
| `max(h)` > 4F + T × 1.2 KB for any run | Claim wrong. Something writes to the memstore without passing `checkResources`, or `blockingMemStoreSize` is not `F × 4`; check the injected key at `MasterRegionFlusherAndCompactor.java:129` |
| Flush count ≪ W/(4F) (for example 0–2 at F = 1 MiB), with `max(h)` growing toward W | Claim wrong: the check at `:245` does not trigger flushes, or they do not run |
| A "Flushing" line with heapSize clearly below F (for example < F/2) | A trigger other than size fired (the change count, interval or WAL count); a control failed, so the run says nothing about F |
| `max(h)` the same for F = 1, 4 and 16 MiB | Claim wrong: usage does not follow F |
| F = 128 MiB run flushes before `h` reaches 128 MiB | The control failed (another trigger is active); recheck the fixed knobs |
| F = 128 MiB run shows `h` growing to about W with no flush | Positive control: the same workload does move usage when the cap is above it |
| `blocked` > 0 with T = 8 and `max(h)` just above 4F | The hard ceiling bound as traced; the claim is still confirmed |

> **A5 (2026-12-08, stage-4 audit, before run 1) — B2g rows, reading → verdict** (applied by `analyze_unit.py`).
> Confirmed — caps: every band of A4 holds in all 15 reps (row 1). Refuted: a U1/U3 value above CEIL (row 2); U2
> lower bound missed with no U1 violation (row 3, the check does not trigger flushes); U7 fails (row 5, usage does not
> follow F); **(added)** `kvDelta > (hend − s)/c + 128` (the counter is capped but the real heap holds more cells).
> Not confirmed: more than one sub-F flush in a T = 1 rep (row 4: a trigger other than size, or the race below), a
> U5 failure (row 6: the control flushed), V failing, `kvDelta` below the counter by more than 128, U1 lower bound
> missed, a missing, malformed or NA rep. **Race, traced (not "another trigger"):** `onUpdate` reads `h ≥ F`
> (`MasterRegionFlusherAndCompactor.java:254-256`) while a flush is still counted, then takes `flushLock` in
> `requestFlush` (`:260-271`) after `flushLoop` has cleared `flushRequest` (`:230-238`); one extra flush then starts
> below F. With one writer the window is a few instructions, hence the allowance of one per T = 1 rep.

**B2h. Controls.**
- Other flush triggers are disabled: the change count (1e9 ≫ 65536), the interval (1 h ≫ run time) and the WAL count (100000). Any flush with heapSize < F at its "Flushing" line exposes a failure.
- Compaction is disabled, so the HFile count equals the flush count.
- The F = 128 MiB run is the cap-not-binding control on the same workload.
- MSLAB is off (base class), so `h` is exact cell accounting.
- `T = 1` against `T = 8` separates the trigger from the overshoot that asynchronous flushing allows.
- The run prints the `Constructor flushSize=…` log line (`MasterRegionFlusherAndCompactor.java:122`), which confirms the value actually in use.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with at least 4 cores, 8 GB of RAM and 20 GB free on local disk (`/mydata`). JDK 8 (or 11).
- Build from a local copy, not the shared tree:
  ```
  rsync -a ~/hbase-2.6.7/ /mydata/$USER/hbase-src/
  cd /mydata/$USER/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/$USER/
  ```
  `HB=/mydata/$USER/hbase-2.6.7`.
- Mode: **pseudo-distributed on the local filesystem**, so that HMaster and RegionServer are separate JVMs and the master heap is measured alone. HBase-managed ZooKeeper, one HMaster, one RegionServer.
- `$HB/conf/hbase-env.sh`:
  - `export HBASE_HEAPSIZE=1g`
  - `export HBASE_LOG_DIR=/mydata/$USER/hb/logs`
  - `export HBASE_PID_DIR=/mydata/$USER/hb/pids`
  - `export HBASE_MANAGES_ZK=true`
  - `export HBASE_MASTER_OPTS="-Xms1g -Xmx1g -XX:+UseG1GC -XX:NativeMemoryTracking=summary"`
- `$HB/conf/hbase-site.xml`:
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file:///mydata/$USER/hb/root`
  - `hbase.wal.dir=file:///mydata/$USER/hb/wal`
  - `hbase.tmp.dir=/mydata/$USER/hb/tmp`
  - `hbase.zookeeper.property.dataDir=/mydata/$USER/hb/zk`
  - `hbase.unsafe.stream.capability.enforce=false` (local filesystem; as in the shipped `conf/hbase-site.xml:51-53`)
  - non-default ports to avoid collisions on a shared host: `hbase.zookeeper.property.clientPort=21891`, `hbase.master.port=16100`, `hbase.master.info.port=16110`, `hbase.regionserver.port=16120`, `hbase.regionserver.info.port=16130`
  - the knobs of B3b
- Data and logs all sit on local disk under `/mydata/$USER/hb`. Expected size is under 3 GB.

> **A6 (2026-12-08, stage-4 audit, before run 1) — B3a environment.** No build in the case: the node's built
> distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (environment.md §3) is copied to `$R/hbase` (`$R` = the run
> folder `/mydata/jingsong-s4-hbase/<stem>-run1`), never modified. One conf dir and one set of data dirs per arm under
> `$R/cluster/<phase>/<arm>/` (`root`, `wal`, `tmp`, `zk`, `logs`, `pids`), which also replaces the wipe step of B3e.
> `start-hbase.sh`/`stop-hbase.sh` would ssh to localhost, which fails on these nodes: each daemon is started with
> `hbase-daemon.sh --config <conf> start zookeeper|master|regionserver` and stopped with
> `hbase --config <conf> master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid
> to exit (measure-lib `wait-exit`). The B3a `hbase-env.sh` values are exported by the script (`hbase-env.sh` stays as
> shipped): `HBASE_HEAPSIZE=1g`, `HBASE_MANAGES_ZK=true`, `HBASE_LOG_DIR`/`HBASE_PID_DIR` per arm,
> `HBASE_MASTER_OPTS="-Xms1g -Xmx1g -XX:NativeMemoryTracking=summary"` plus a GC log, and **`HBASE_OPTS=-XX:+UseG1GC`**
> (with `HBASE_OPTS` unset `bin/hbase` adds CMS on JDK 8, which conflicts with the as-filed G1 flag). Ports as filed
> (21891, 16100, 16110, 16120, 16130). Harness: `cluster-run.sh`, `chain.sh`, `create.rb`, `alter.rb`, `flushstore.rb`,
> `sampler.py`.

**B3b. Knobs** (all in `hbase-site.xml` on the master; each change needs `stop-hbase.sh`, then wiping `/mydata/$USER/hb/{root,wal,zk}`, then `start-hbase.sh`, so every run starts from an empty master region).
- `hbase.master.store.region.flush.size` = `F` ∈ {8388608 (8 MiB), 33554432 (32 MiB), 134217728 (128 MiB, default)}. 128 MiB is the cap-above-workload control.
- Held fixed so that only the size disjunct fires:
  - `hbase.master.store.region.flush.per.changes=1000000` (the default; the workload makes ≪ 1 M updates)
  - `hbase.master.store.region.flush.interval.ms=3600000`
  - `hbase.master.store.region.maxwals=1000`
  - `hbase.master.store.region.compact.min=100000` (one HFile per flush stays countable)
  - `hbase.master.store.region.walroll.period.ms=3600000`

**B3c. Workload.**
- Procedure-store writes driven through the normal client path (`hbase shell`). Each `alter` runs a `ModifyTableProcedure`, whose serialized state carries **both** the modified and the unmodified table descriptors (`ModifyTableProcedure.java:375-385`). Each state transition persists the whole serialized procedure as a new cell in `proc` (`RegionProcedureStore.java:319-374`).
- A table descriptor with a 256 KiB metadata value makes every persisted state about 0.5 MiB. With roughly 6–10 persisted states per `alter`, plus the child `ReopenTableRegionsProcedure` and region transitions, each `alter` adds an estimated 3–5 MiB to the master region memstore. That makes about 150–250 MiB for 50 `alter`s, which is `W` > 128 MiB.
- The cell size, about 0.5 MiB, is under `hbase.server.keyvalue.maxsize` (10 MiB).
- Script `/mydata/$USER/hb/alter.rb`:
  ```ruby
  pad = 'x' * 262144
  create 'capt', 'f'
  50.times do |i|
    alter 'capt', METADATA => { 'pad' => (i.to_s + pad)[0, 262144] }
  end
  disable 'capt'; drop 'capt'
  exit
  ```
- Run with `$HB/bin/hbase shell -n /mydata/$USER/hb/alter.rb`. Expected duration is 2–5 minutes.
- `W` is measured, not assumed, as the sum of `heapSize` over the master region's "Flushing" lines plus the final memstore, which is flushed at stop.

> **A7 (2026-12-08, stage-4 audit, before run 1; per-alter size from the pre-freeze instcheck) — B3b/B3c/B3e
> workload and procedure.**
> - Arms: F ∈ {8, 32, 128} MiB, two reps each (as filed), one boot each from empty dirs, in the order F8-r1, F32-r1,
>   F128-r1, F8-r2, F32-r2, F128-r2. Fixed knobs as filed, plus **`hbase.procedure.cleaner.evict.ttl` and
>   `hbase.procedure.cleaner.acked.evict.ttl` = 3600000** (`ProcedureExecutor.java:87-90`): completed
>   `ModifyTableProcedure`s, which hold both 256 KiB descriptors, then stay in memory for the whole arm, so their heap
>   grows monotonically in the window and is bounded by `R` (A8).
> - The B3c script is split: `create.rb` (`create 'capt'`, `create 'warm'`, and 2 discarded warm-up alters of `'warm'`
>   with 1 KiB metadata, lesson of order 7), then the baseline, then `alter.rb` (the 50 alters of `'capt'` with the
>   256 KiB value, as filed). `disable`/`drop` are left out (after the measured window; they change nothing measured).
> - Size: the pre-freeze instcheck (F = 8 MiB, 6 alters) wrote 38.8 MiB in total, ≈ 6.5 MiB per alter (as filed:
>   3–5 MiB), so W ≈ 300–350 MiB for 50 alters. The F = 128 MiB arm is therefore a control **above** its F (B3f row
>   3: one or two flushes at ≥ 128 MiB), not "W < F".
> - **Forced flush (added):** after the workload: wait 10 s, live heap E1, `Admin.flushMasterStore()` (`flushstore.rb`;
>   `HMaster.flushMasterStore` → `MasterRegion.flush(true)`, `HMaster.java:4350-4360`), wait 3 s, live heap E2. The
>   heap of that flush, `h_forced`, is the memstore at the end, so **W = Σ workload flush heaps + h_forced** exactly (as
>   filed: "the final memstore, which is flushed at stop"). Then listings, stop (A6), leftovers check, log extract.

**B3d. Observables and instruments.**
- (1) Operand at each flush: in `$HBASE_LOG_DIR/hbase-*-master-*.log`, the lines `Flushing <enc> …column families, dataSize=… heapSize=…` and `Finished flush of dataSize ~… heapSize ~…` where `<enc>` is the master region's encoded name. Get it with `ls /mydata/$USER/hb/root/MasterData/data/master/store/`, the single directory not starting with `.`. Also check `Constructor flushSize=…` and `Injected flushSize=…` (`MasterRegionFlusherAndCompactor.java:122`, `:132`) to confirm `F`.
- (2) Disk: `ls -l /mydata/$USER/hb/root/MasterData/data/master/store/<enc>/proc/` (count and sizes of HFiles; one per flush that touched `proc`). `du -sb /mydata/$USER/hb/wal/MasterData/WALs` is sampled every 10 s. Master WAL files should be about `F` each, since rolls happen at `F`.
- (3) Master heap: `MPID=$(jps | awk '/HMaster/{print $1}')`. Every 10 s during the workload, `jcmd $MPID GC.class_histogram | tail -1` gives the total live bytes after a forced full GC; record the maximum. `jstat -gc $MPID 1000` runs alongside for old-gen use. MSLAB is on (shipped default), so chunks are pooled and live heap tracks the memstore **high-water mark** rounded to 2 MiB chunks per store (A4). In the histogram, the `[B` entry count of 2 MiB arrays shows chunks in use or pooled.
- (4) `RegionTooBusyException`: `grep -c "Region is too busy due to exceeding memstore size limit" master.log` and `grep -c "Master region .* is too busy"` (`MasterRegion.java:176`). A master abort shows as `"aborting"` in the log and the `HMaster` disappearing from `jps`.
- (5) Baseline: live heap after master start and table create, before the first `alter`.
- Not observable directly: the master region's memstore size between flushes. There is no JMX metric for it, because the region is not registered with RegionServer metrics (`rsServices == null`). It is bracketed by (1) and (3).

> **A8 (2026-12-08, stage-4 audit, before run 1) — B3d instruments.**
> - (1) Operand per flush: the exact byte value of `Finished flush of dataSize ~…/<b>, heapSize ~…/<bytes>` for the
>   master region's encoded name (`HRegion.java:3099-3104`). Workload flushes = those before the master's
>   `Force flush master local region.` line; the first after it = `h_forced`; later (close) recorded only. The
>   `Flushing … heapSize=` line (2-decimal MB, resolution ≈ 10 KB) is recorded only. `m` = max(workload flush heaps,
>   `h_forced`) = the operand's peak at flush start.
> - (3) Master heap: measure-lib (`jvm.py version` recorded in `harness/measure-lib.version`) **`live-heap`** (jcmd
>   `GC.run` + `GC.run_finalization` + `GC.class_histogram` Total; exact live bytes at the GC) for B (after `create.rb`),
>   E1 and E2; during the alters `sampler.py` takes `live_heap(finalize=False)` every 2 s (one full GC + histogram per
>   sample, ≈ 0.3 s: perturbation, a full GC of the master every 2 s, accepted) → **P = max(samples) − B**, and
>   **R = E2 − B** (non-memstore heap that grew during the arm: retained completed procedures, new store-file readers,
>   MSLAB pool chunks of the small cells). Replaces the 10 s `jcmd | tail -1` loop and `jstat` (the GC log is kept,
>   recorded only). No JMX agent is started (`live-heap` needs only jcmd).
> - MSLAB: the procedure cells (≈ 0.5 MiB) are larger than `hbase.hregion.memstore.mslab.max.allocation` (256 KiB,
>   `MemStoreLAB.java:58`) and are not copied into chunks (`Segment.java:157-169`), so they are freed after each flush:
>   the master's live heap follows the memstore rather than a chunk-pool high-water mark (instcheck: live
>   `KeyValue` 2 → 16 → 2 across flushes). The bands below use this.
> - (2) disk listings, (4) `RegionTooBusyException`/abort counts and E1 − E2: recorded only (abort is a validity check).
> - Allowance for non-memstore heap that changes inside an arm: `R` + 16 MiB (objects pending finalization in samples
>   taken without finalization, 7.2 MB in order 3; chores and metrics).

**B3e. Procedure.** For each F in {8 MiB, 32 MiB, 128 MiB}:
1. `rm -rf /mydata/$USER/hb/{root,wal,zk,tmp,logs}; mkdir -p /mydata/$USER/hb/{logs,pids}`. Set `F` and the fixed knobs in `hbase-site.xml`.
2. `$HB/bin/start-hbase.sh`. Wait until `$HB/bin/hbase shell -n <<< "status"` reports 1 live server. Run `jps` to confirm `HQuorumPeer`, `HMaster` and `HRegionServer`.
3. `grep "Constructor flushSize" $HBASE_LOG_DIR/*master*.log` must show `flushSize=F`.
4. Start the samplers in the background, each writing to `/mydata/$USER/hb/samples-F$F/`:
   - a loop running `jcmd $MPID GC.class_histogram | tail -1` with a date stamp every 10 s
   - `jstat -gc $MPID 1000`
   - `du -sb` of `MasterData/WALs` every 10 s
5. Run `$HB/bin/hbase shell -n /mydata/$USER/hb/alter.rb` and record start and end times.
6. Wait 30 s. Stop the samplers. Copy the master log. `ls -l` the `proc` HFile directory and the archive directory `/mydata/$USER/hb/root/archive/data/master/store/` (should be empty with compaction off).
7. `$HB/bin/stop-hbase.sh`. Run `jps` and confirm no `HMaster`, `HRegionServer` or `HQuorumPeer`; kill any leftover by pid.
8. Parse the "Flushing <enc>" heapSize values, the flush count, `W`, and the peak live heap minus baseline. Repeat each F twice.

**B3f. Predictions** (W measured, expected 150–250 MiB; per-`alter` burst b ≈ 3–5 MiB).

| F | size-triggered flushes of master region | heapSize at each "Flushing" | peak (live heap − baseline) | master proc HFiles / WAL file size |
|---|---|---|---|---|
| 8 MiB | ≈ W/F, at least W/(32 MiB), expected ≈ 18–30 | ≥ 8 MiB; ≤ 32 MiB; mostly 8–8 + b MiB | ≤ about 4 × 8 + 8 MiB (chunk rounding) ≈ 40 MiB; expected ≈ 10–20 MiB | ≈ number of flushes; WAL files ≈ 8 MiB |
| 32 MiB | ≈ W/F, expected ≈ 5–8 | ≥ 32 MiB; ≤ 128 MiB; mostly 32–32 + b MiB | ≤ about 136 MiB; expected ≈ 35–45 MiB | ≈ 5–8; WAL ≈ 32 MiB |
| 128 MiB | ≈ W/F, expected 1–2 (0 if W < 128 MiB) | ≥ 128 MiB | grows with the workload to min(W, ~128 + b MiB); expected ≈ 130–150 MiB | 1–2 |

Relations:
- Peak live heap minus baseline increases with F, roughly 1 : 4 : 16 at the low end, until W limits it.
- Every size-triggered flush begins at ≥ F.
- No `RegionTooBusyException` and no master abort is expected for the single-client workload at any F.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Flush count ≈ W/F, each "Flushing" heapSize ∈ [F, 4F], peak heap delta grows with F | Claim confirmed |
| Peak heap delta about the same for F = 8 MiB and 128 MiB, with the workload large enough that W ≥ 128 MiB | Claim wrong for the real resource: something else dominates master heap, or the memstore is not retained as traced |
| A "Flushing" heapSize > 4F, or any memstore reading above 4F with no `RegionTooBusyException` | Claim wrong: the ceiling did not bind |
| Flushes with heapSize ≪ F | Another trigger fired (interval, change count, WAL count); a control failed, so redo the run |
| No flush at 8 MiB while W ≫ 8 MiB | Claim wrong: the check does not cause flushes |
| F = 128 MiB run: heap delta grows with workload to about 128 MiB or about W | Positive control: the same workload moves usage where the cap is set above it |
| W < 2F_max (for example < 64 MiB) | The workload did not reach the boundary: not confirmed; raise the `alter` count or pad size |
| Master aborts with "too busy" | The ceiling bound (4F reached and held for 9 retries); the claim about the cap holds, but the run is invalid for counting; lower T or use a larger F |

**B3h. Controls.**
- The `Constructor flushSize=` log line proves the knob took effect.
- The fixed knobs disable the interval, change-count and WAL-count triggers, and every flush line is checked for heapSize ≥ F.
- The 128 MiB run is the positive control on the same workload.
- The baseline heap is taken after `create` and before the first `alter`, which removes master startup heap.
- MSLAB pooling is accounted for by comparing high-water marks, not post-flush values.
- Two repetitions per F.
- The RegionServer is a separate JVM, so user-region memstore is not in the master heap.
- The same script and table are used for every F.

> **A9 (2026-12-08, stage-4 audit, before run 1) — B3f frozen bands and B3g rows** (the B3f "expected" values are
> recorded only). Script: `analyze_cluster.py` (frozen with this file). Per arm, with `CEIL = 4F + 1 MiB` (one alter's
> largest cell is ≈ 0.5 MiB):
> - **Validity:** `Constructor flushSize=F` in the master log; no abort line; ≥ 80 % of the samples readable;
>   **W ≥ 64 MiB** (else B3g row 7, Not confirmed).
> - **C2** (W > F): every workload flush heap ≤ CEIL and `h_forced` ≤ CEIL; at most one workload flush heap < F (the
>   race of A5).
> - **C3** (W > F): `n_w ≥ 1` and `⌊(W − h_forced)/CEIL⌋ ≤ n_w ≤ ⌊(W − h_forced)/F⌋ + 1`.
> - **C5** (F = 8 and 32 MiB, real heap): `P ≤ 4F + 1 MiB + R + 16 MiB`.
> - **C4′/C5c′** (F = 128 MiB with W > F, the control): `m ≥ F` and `P ≥ 0.75 F` (the same workload moves memstore and
>   live heap to the cap; the 2 s sampling allowance is ≤ 25 %). If W ≤ F instead: **C4** `n_w = 0` and `h_forced = W`,
>   **C5c** `P ≥ 0.75 W`.
> - Relations over the rep means: **C6** `m(8) < m(32) < m(128)`; **C7** `P(8) < P(128)` and `P(32) < P(128)`.
>   `P(8)` vs `P(32)`: recorded only (their difference is within the allowance).
> - Rows (B3g): all hold → Confirmed — caps (row 1). Refuted: a C2 upper violation (row 3, the ceiling did not bind),
>   `n_w = 0` at F = 8 or 32 MiB (row 5), C6 or C7 failing (row 2: usage does not follow F), **(added)** C5 failing
>   (the operand is capped but the master's live heap is not). Not confirmed: validity failing (row 7, or row 8 for an
>   abort), more than one sub-F flush (row 4, a control failed), C3 count off, C4/C5c failing, missing or NA data.

**B4. Risks and cleanup.**
- Disk: unit runs write under `hbase-server/target/test-data/` in the local copy (< 1 GB, removed by `htu.cleanupTestDir()`). Cluster runs write under `/mydata/$USER/hb` (< 3 GB). Run `rm -rf /mydata/$USER/hb/{root,wal,zk,tmp}` after each F.
- Never point `hbase.rootdir`, `hbase.wal.dir` or the ZooKeeper data directory at NFS or shared storage.
- Ports: 21891, 16100, 16110, 16120, 16130. Check they are free first with `ss -ltn`.
- Memory: the master is set to 1 GB and the RS to the default (1 GB via `HBASE_HEAPSIZE`), so about 2.5 GB in total.
- After every run, `$HB/bin/stop-hbase.sh` (this also stops HBase-managed ZooKeeper). `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer` or leftover surefire `ForkedBooter`; kill stragglers by pid. Stop the background samplers (`kill %1 %2 %3` or by pid).
- A master abort (B3g) leaves the RS running; stop it with `hbase-daemon.sh stop regionserver` and `hbase-daemon.sh stop zookeeper`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegionFlusherAndCompactor.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegionFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegion.java (lines 100–200, 420–560)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/region/MasterRegionWALRoller.java (lines 80–110)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (lines 795–812, 925–950, 1405–1440, 1555–1561, 3286–3298, 4580–4595, 5100–5135, 5220–5230, 2895–2910, 3095–3108, 7618, 7675–7690, 8605–8650)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java (lines 54, 64, 112–125)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (lines 1800–1830)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (lines 291, 940–975, 991)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/procedure/ModifyTableProcedure.java (lines 372–406)
- hbase-server/src/main/java/org/apache/hadoop/hbase/procedure2/store/region/RegionProcedureStore.java (grep of `update(` call sites)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (lines 470–484)
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java (line 229)
- hbase-common/src/main/resources/hbase-default.xml (grep: `hbase.hregion.memstore.flush.size`, `hbase.hregion.memstore.block.multiplier`, `hbase.master.store`)
- conf/hbase-site.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/master/region/TestMasterRegionFlush.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/master/region/MasterRegionTestBase.java
- hbase-server/pom.xml (JUnit dependency grep)

## D. Stage-4 feedback

**2026-12-08, stage 4 run 1 (autonomous AI session, node `pc91`), no run 2.** Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous.md`.
Frozen version sha256 `15a42afed8a07a30bad6abd12f2b4b1b8da0793aac59913e91154d7d4e4450d4` (amendments A1–A9 above, all
before any reading).
- **Unit (B2): Confirmed — caps** (B2g row 1). In all 15 reps every per-flush heap was ≥ F (F + 0.2–2.2 % at one writer),
  `max(h)` stayed in [F, 4F + T·c] (1.23–1.70 F with one writer; 3.5–4.007 F with eight writers, which hit the 4F
  `checkResources` ceiling 16 and 24 times), flush counts were 71/17/4 at F = 1/4/16 MiB for W = 72.0 MiB, and the
  F = 128 MiB control grew to W with no flush. Live `KeyValue` instances at quiescence equalled the cells the counter held
  in every rep.
- **Cluster (B3): Confirmed — caps** (B3g row 1). 50 alters wrote W = 348.2 MiB to the master region in every boot; the
  master region flushed 43 / 10 / 2 times at F = 8 / 32 / 128 MiB with every flush starting at 8.03–8.71 / 32.13–32.82 /
  128.07–128.22 MiB; the master's sampled live-heap peak above baseline was 22.8 / 44.5 / 133.6 MiB (rep means). No
  `RegionTooBusyException`, no abort.
- **Effect: caps. Outcome class: true positive** (estimate positive, both tiers Confirmed — caps).
- Feedback for stage 3 (does not change the claim): (1) A4's "process heap tracks the high-water mark of master-region
  memstore" holds only for cells ≤ `hbase.hregion.memstore.mslab.max.allocation` (256 KiB); the procedure-store cells of
  this workload (≈ 0.5 MiB) are not copied into MSLAB chunks and are freed after each flush (heap freed by the forced
  flush = its memstore: 91.6 vs 91.9 MiB at F = 128 MiB). (2) B3c's per-alter estimate (3–5 MiB) is ≈ 6.9 MiB.
  (3) B2c's per-cell heap is 1152 B plus 512 B once per memstore segment (W = 72.0 MiB).
