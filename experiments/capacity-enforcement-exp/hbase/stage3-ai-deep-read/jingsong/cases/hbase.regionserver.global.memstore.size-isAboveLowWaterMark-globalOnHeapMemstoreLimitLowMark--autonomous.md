# hbase.regionserver.global.memstore.size — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size-isAboveLowWaterMark-globalOnHeapMemstoreLimitLowMark--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given: [`RegionServerAccounting.java:73`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L73-L74). This line is not an if statement. It is the constructor assignment `this.globalOnHeapMemstoreLimitLowMark = (long) (this.globalOnHeapMemstoreLimit * this.globalMemStoreLimitLowMarkPercent);`. The check that consumes this value, used here as the main enforcement point, is [`RegionServerAccounting.java:203`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L203) in `isAboveLowWaterMark()`: `} else if (getGlobalMemStoreHeapSize() >= globalOnHeapMemstoreLimitLowMark) {`. The limit-side operand is `globalOnHeapMemstoreLimitLowMark`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`, conditional on mode. With an off-heap memstore (`hbase.regionserver.offheap.global.memstore.size` > 0 and MSLAB on), the RegionServer's flusher starts flushing when the accounted on-heap memstore overhead reaches `lower.limit × global.memstore.size × maxHeap`, and it keeps flushing the largest region until the overhead is below that level. Usage therefore plateaus at a level that scales with the key. In the default on-heap mode, the value from line 73 is computed but never checked; the same key acts through the sibling check at line 195 instead. |
| Ground | — |

> **Caveat carried into the claim.** Under an off-heap MSLAB, each cell's on-heap Java object
> (`NoTagByteBufferChunkKeyValue`, 32 bytes) is counted in the **off-heap** size, not the heap size
> (`Segment.java:346-377`, `ByteBufferKeyValue.java:263-268`). The compared quantity therefore
> undercounts the memstore's real heap by roughly 1.7×. The real heap still follows the knob,
> proportionally, but it sits above the configured fraction. Both tiers measure this.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.global.memstore.size`. Kind: configuration key, declared as
  `MemorySizeUtil.MEMSTORE_SIZE_KEY` at
  [`MemorySizeUtil.java:39`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L39).
  Its `hbase-default.xml` entry is `hbase-common/src/main/resources/hbase-default.xml:300-310`, where
  the value is intentionally empty.
- **Unit:** a fraction of the RegionServer's max heap.
- **Default:** 0.4, from `DEFAULT_MEMSTORE_SIZE` (`MemorySizeUtil.java:53`).
  - The XML value is empty, so the Java constant wins.
  - The deprecated `hbase.regionserver.global.memstore.upperLimit` is consulted first if it is set
    (`MemorySizeUtil.java:183-184`).
  - A value outside (0, 0.8] is replaced by 0.4 with a WARN (`:185-192`).
- **Other sources of the operand** (it is a product, `RegionServerAccounting.java:72-74`):
  1. `globalOnHeapMemstoreLimit = (long)(maxHeap × fraction)`, from
     `MemorySizeUtil.getOnheapGlobalMemStoreSize` (`MemorySizeUtil.java:259-267`).
     - `maxHeap` is `MemoryMXBean.getHeapMemoryUsage().getMax()` (`:79-87`, `:261-264`).
     - The fraction comes from `getGlobalMemStoreHeapPercent` (`:160-194`).
     - That method gives precedence to the absolute key `hbase.regionserver.global.memstore.memory.size`
       (bytes or "10m"-style; `MEMSTORE_MEMORY_SIZE_KEY`, `:40-41`, `:163-172`) when its value is in
       (0, 0.8] of `maxHeap`.
  2. `globalMemStoreLimitLowMarkPercent`, from `hbase.regionserver.global.memstore.size.lower.limit`
     (`MEMSTORE_SIZE_LOWER_LIMIT_KEY`, `MemorySizeUtil.java:44-45`). Default 0.95 (`:55`); values
     above 1.0 are clamped to 1.0 (`:205-209`).
     - In off-heap mode the constructor passes `honorOldConfig=false`
       (`RegionServerAccounting.java:59-60`), so the deprecated
       `hbase.regionserver.global.memstore.lowerLimit` is ignored (`MemorySizeUtil.java:212`).
  3. The check at line 203 is reached only when `memType == NON_HEAP`. That requires
     `hbase.regionserver.offheap.global.memstore.size` > 0 (MB, default 0;
     `MemorySizeUtil.java:50-51`, `:233-242`) **and** `hbase.hregion.memstore.mslab.enabled=true`
     (default true; `MemStoreLAB.java:50`, `:122-124`).
- **How it is set:** `hbase-site.xml` on the RegionServer.
  - It is read once, in `new RegionServerAccounting(conf)` (`HRegionServer.java:689`), so a change
    needs a **RegionServer restart**.
  - `RegionServerAccounting` has no `onConfigurationChange`, so `update_config` does not change it.
  - The only runtime change is `setGlobalMemStoreLimits` (`RegionServerAccounting.java:95-104`;
    off-heap branch `:100-103`). It is called by the HeapMemoryManager tuner
    (`MemStoreFlusher.java:835-837`). The tuner is off unless
    `hbase.regionserver.global.memstore.size.{min,max}.range` differ from the fraction
    (`HeapMemoryManager.java:131-198`).
- **Process:** the HRegionServer process. HMaster also constructs one, but it carries no user
  regions.

**A2. What it caps.**
- **Resource:** RegionServer JVM heap occupied by memstore bookkeeping when cell data lives off-heap.
- **Compared quantity:** `getGlobalMemStoreHeapSize()`, the `LongAdder` sum
  (`RegionServerAccounting.java:39`, `:125-127`). Regions add to it on every memstore insert
  (`HRegion.java:1343-1351` → `RegionServerAccounting.java:143-147`) and subtract from it after a
  flush commits (`HRegion.java:1358-1366`).
- **Per cell under an off-heap MSLAB:**
  - Heap size = the index entry only: `ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY`
    (`Segment.java:346-361`, `:380-384`, `MutableSegment.java:126-128`). With compressed oops this
    is align(24)+align(12) = **40 B** (`ClassSize.java:301-302`).
  - Off-heap size = `cell.heapSize()` = align(32) + serialized KeyValue length
    (`Segment.java:363-377`, `ByteBufferKeyValue.java:40-41`, `:263-268`).
- **Real heap per cell:** about 68 B (CSLM Node 24 + ½ Index 12 + the 32-B
  `NoTagByteBufferChunkKeyValue` object, created on heap by `MemStoreLABImpl.java:244-255`). This is
  ≈1.7× the accounted 40 B.

**A3. Mechanism.**
1. **Construction.** `RegionServerAccounting(conf)` computes:
   - `globalMemStoreLimit` (the off-heap MB×2^20 in off-heap mode) and `memType`
     (`RegionServerAccounting.java:56-58`; `MemorySizeUtil.java:232-252`).
   - The low-mark percent (`:59-60`).
   - `globalOnHeapMemstoreLimit` (`:72`) and the target value
     [`globalOnHeapMemstoreLimitLowMark`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L73-L74).
2. **Every client write RPC** (mutate, multi, checkAndMutate on a non-meta region) first calls
   `MemStoreFlusher.reclaimMemStoreMemory()` (`RSRpcServices.java:672`, `:1069`, `:1235`, `:3018`).
   - If `isAboveHighWaterMark()` is not NORMAL, the handler **blocks**
     (`MemStoreFlusher.java:713-777`).
     - In off-heap mode the high mark is `offHeap ≥ globalMemStoreLimit` (`RegionServerAccounting.java:174`)
       or `heap ≥ globalOnHeapMemstoreLimit` (`:178`).
     - The handler calls `wakeupFlushThread()` and waits on `blockSignal` in 5-s slices until
       NORMAL. The time is added to `updatesBlockedTime`.
   - Otherwise it calls `isAboveLowWaterMark()` (`MemStoreFlusher.java:780-783`); if that is not
     NORMAL it calls `wakeupFlushThread()`.
3. **The check.** `isAboveLowWaterMark()`, off-heap branch:
   - First `offHeap ≥ globalMemStoreLimitLowMark` → `ABOVE_OFFHEAP_LOWER_MARK` (`:199-202`).
   - Else
     [`RegionServerAccounting.java:203`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L203)
     `getGlobalMemStoreHeapSize() >= globalOnHeapMemstoreLimitLowMark` → `ABOVE_ONHEAP_LOWER_MARK`
     (`:203-206`).
   - Else NORMAL (`:209`).
4. **FlushHandler loop** (`MemStoreFlusher.java:316-345`). On a wake-up token or a poll timeout
   (`hbase.server.thread.wakefrequency`, 10 s), it calls `isAboveLowWaterMark()`. If the result is
   not NORMAL:
   - It calls `flushOneForGlobalPressure(type)`.
     - For `ABOVE_ONHEAP_*` this sorts regions by on-heap memstore size (`:150-160`).
     - It picks the largest flushable region, or the largest overall if that is more than 2× bigger
       (`:166-224`).
     - It logs `"Flush of region ... due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK"`
       (`:265-275`) and flushes the region synchronously (`:276`).
   - It then re-enqueues the wake token (`:340`).
   - It repeats, one region at a time, until the check returns NORMAL.
   - Outcome summary: above the mark → flush the largest region and re-check. Below it → no global
     flush.
5. **When the accounting drops.** The heap accounting goes down only after a flush commits
   (`decrMemStoreSize`). A region being flushed stays counted until its flush ends.
6. **Also used by `getFlushPressure()`** (`RegionServerAccounting.java:221-222`). That value feeds
   only `PressureAwareFlushThroughputController` (`throttle/PressureAwareFlushThroughputController.java:77`),
   and the default controller is `NoLimitThroughputController`
   (`FlushThroughputControllerFactory.java:37-38`).

**Bypasses and overshoot:**
- **On-heap mode.** In on-heap mode (the default), line 203 is never reached. The on-heap check is
  line 195 against `globalMemStoreLimitLowMark` (`:70-71`), which is computed from the same key.
  - Also, `setGlobalMemStoreLimits` updates only the HEAP fields in that mode (`:96-99`), so the
    line-73 value goes stale there, but it is unused.
- **Unaccounted real heap.** About 32 B per cell (the cell object) is accounted as off-heap, so the
  real memstore heap is ≈1.7× the operand (A2).
- **Check-then-act overshoot.** Up to `hbase.regionserver.handler.count` (30) concurrent batches can
  be admitted between the check and the insert.
- **During a flush.** Writes continue while a flush runs. If writers outpace flushes, the overhead
  rises to the high mark `globalOnHeapMemstoreLimit` and handlers block, so the low mark is the
  flush-start/drain level and the high mark is the hard stop.
- **Meta region.** Writes to `hbase:meta` skip `reclaimMemStoreMemory()` (`RSRpcServices.java:670-673`).

**A4. Other consumers.** Other users of the same heap that this constraint does not control:
- The on-heap block cache (`hfile.block.cache.size`, default 0.4).
- RPC request buffers and call queues.
- The on-heap copies of incoming cells before they are copied into the MSLAB (garbage afterwards).
- Scanner results, compaction readers/writers, WAL buffers, Netty.
- The cell objects counted as "off-heap" (A2).
- MSLAB chunks themselves are direct buffers, outside the Java heap, and are capped by the off-heap
  limit and `-XX:MaxDirectMemorySize`. The pool keeps up to the full off-heap size
  (`HRegionServer.java:1804-1823`) and allocates unpooled chunks beyond it
  (`ChunkCreator.java:177-207`).

**A5. Evidence beyond the source.**
- In-tree unit test
  `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java`
  (`testOffheapMemstoreLowerWaterMarkLimitsDueToHeapSize`, lines 100-110). It asserts that
  `ABOVE_ONHEAP_LOWER_MARK` is returned when the heap size equals `getGlobalOnHeapMemStoreLimit()`
  with a 1 GB off-heap memstore.
- It only exercises the classification, not flushing or memory. No external documents were relied on.

## B. Verification solution

**B1. Claim under test.**
- With an off-heap memstore whose off-heap limit is never reached, a sustained small-cell write load
  holds the RegionServer's accounted global memstore heap size (`memStoreHeapSize`) at a plateau
  between ≈0.85× and 1.0× of `globalOnHeapMemstoreLimit`:
  - flushes start at `lower.limit × f × maxHeap` and are all of type `ABOVE_ONHEAP_LOWER_MARK`;
  - the plateau scales linearly with `f = hbase.regionserver.global.memstore.size` and moves with
    `lower.limit`.
- The real heap retained by memstore cells scales the same way, at ≈1.7× the accounted value.
- **Wrong if:**
  - the plateau does not scale with `f`; or
  - the overhead climbs past the mark with no `ABOVE_ONHEAP_LOWER_MARK` flushes (only stalls at the
    high mark, or a stop at the off-heap mark); or
  - the real heap does not follow the accounted value.

### B2. Unit tier

**B2a. Environment and build.**
- **Source:** JDK 8, Maven ≥ 3.5, and a private copy of the tag on local disk
  (`rsync -a <shared source>/ $W/hbase-2.6.7/`). Never build in the shared tree.
- **Build:** `cd $W/hbase-2.6.7 && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- **Test source:** new file
  `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestOnHeapLowMarkOffheapMemstore.java`
  (same package, so package-private accessors are callable).
  - Annotations: JUnit 5 (`@Tag(RegionServerTests.TAG) @Tag(LargeTests.TAG)`), like the other tests
    in this package.
- **JVM:** the surefire fork, `-Xmx${surefire.Xmx}` (pom default 2200m, `pom.xml:728`, `:739`).
  - Pass `-Dsurefire.Xmx=2200m` explicitly.
  - Direct memory defaults to the max heap on JDK 8/11 (≈2.1 GB), which covers a 1024 MB off-heap
    memstore.
- **Run:** `mvn -pl hbase-server test -PrunLargeTests -Dtest=TestOnHeapLowMarkOffheapMemstore#<method> -Dhadoop.profile=3.0 -Dsurefire.Xmx=2200m`.
  - The default surefire group is SmallTests (`pom.xml:718`). Hence `-PrunLargeTests` (`pom.xml:4849-4856`).

**B2b. Knobs.**
- **Primary:** `hbase.regionserver.global.memstore.size` f ∈ {0.05, 0.10, 0.15}.
  - These are small enough that the mini-cluster's own heap use, about 2.1 GB, is not strained,
    and spaced to show linearity (1:2:3).
- **Secondary (isolates the low mark from the high mark):**
  `hbase.regionserver.global.memstore.size.lower.limit` ∈ {unset (0.95), 0.50} at f = 0.10.
- **Fixed, set on the `Configuration` from `TEST_UTIL.getConfiguration()` before
  `startMiniCluster(1)` (each value is a fresh cluster, i.e. a restart):**
  - `hbase.regionserver.offheap.global.memstore.size=1024` (MB)
  - `hbase.hregion.memstore.mslab.enabled=true`
  - `hbase.hregion.compacting.memstore.type=NONE`
  - `hbase.hregion.memstore.flush.size=8589934592` (no per-region size flush)
  - `hbase.regionserver.optionalcacheflushinterval=0` (no periodic flush; `HRegion.java:2640`)
  - `hbase.regionserver.flush.per.changes=1000000000` (max allowed, `HRegion.java:1561`)
  - `hbase.hstore.blockingStoreFiles=200`
  - `hbase.regionserver.maxlogs=1000`
  - min/max range keys unset (tuner off)

**B2c. Workload.**
- **Table:** `t`, family `f`, split at `r1`…`r9` → 10 regions (`TEST_UTIL.createTable(TableName, byte[], byte[][])`,
  `HBaseTestingUtility.java:1871`).
- **Writers:** 8 threads. Each thread writes `Put`s of row `r<d><8-digit>` (10-byte row, first digit
  = target region), with 10 qualifiers `c0`..`c9`, value 1 byte, in `table.put(List<Put>)` batches
  of 100 rows (1,000 cells).
- **Total:** 1.6 M rows = **16 M cells** per run, keys spread evenly across the 10 regions.
- **Per-cell arithmetic:**
  - Key = 2+10+1+1+2+8+1 = 25 B, serialized = 4+4+25+1 = 34 B.
  - Off-heap per cell = align(32+34) = **72 B**; heap per cell = **40 B**.
- **With M = maxHeap (≈2100 MiB; read it in the test):**

  | f | Mark | Accounted heap | Cells needed | Off-heap at that point |
  |---|---|---|---|---|
  | 0.05 | low = 0.95·0.05·M | ≈ 99.8 MiB | ≈ 2.6 M | ≈ 188 MiB |
  | 0.10 | low | ≈ 199.5 MiB | ≈ 5.2 M | ≈ 376 MiB |
  | 0.15 | low | ≈ 299 MiB | ≈ 7.8 M | ≈ 564 MiB |
  | 0.10 | lower.limit 0.5 | ≈ 105 MiB | ≈ 2.75 M | ≈ 198 MiB |

  - The off-heap low mark is 0.95·1024 = 972.8 MiB, so it is never the binding mark under the claim.
  - 16 M cells is ≥ 2× the largest requirement, so every run crosses the mark several times.
- **Counterfactual:** if the line-203 check were dead, nothing would flush until either the off-heap
  mark (heap ≈ 972.8·40/72 ≈ 540 MiB, above every on-heap high mark here) or the on-heap high mark
  (block). That outcome is distinguishable (B2g).

**B2d. Observables and instruments.**
- **Sampler thread, every 50 ms, from `HRegionServer rs = TEST_UTIL.getMiniHBaseCluster().getRegionServer(0)`:**
  - `rsa = rs.getRegionServerAccounting()`
  - `rsa.getGlobalMemStoreHeapSize()` (**the operand's usage side**)
  - `rsa.getGlobalMemStoreOffHeapSize()`, `rsa.getGlobalMemStoreDataSize()`
  - `rsa.isAboveLowWaterMark()`
  - `rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum()`
- **Logged once:**
  - `rsa.isOffheap()` (must be true)
  - `rsa.getGlobalOnHeapMemStoreLimit()` = L
  - L_low = `(long)(L × rsa.getGlobalMemStoreLimitLowMarkPercent())`, equal to the private field.
    Optionally read the field by reflection to confirm.
- **Flush types:** register a `FlushRequestListener` via
  `rs.getMemStoreFlusher().registerFlushRequestListener(...)` and count `FlushType` per flush.
  It is called once per flush with the type re-evaluated by `isAboveLowWaterMark()`
  (`MemStoreFlusher.java:628`, `:662-672`).
- **Optional real-heap reading:** at the plateau, run `System.gc()` twice, then
  `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`, and compare against a
  pre-load baseline. This reading is noisy in a shared mini-cluster JVM; the cluster tier is the
  authoritative real-heap measurement.
- **Not directly observable:** which flush was caused by line 203 rather than line 178. The
  listener type plus "not blocked" separates them.

**B2e. Procedure.**
1. Write the test. `@BeforeEach` creates a fresh `HBaseTestingUtility` and sets the knobs; then
   `startMiniCluster(1)`, create the table, and start the sampler.
2. One `@Test` method per knob value: `f005`, `f010`, `f015`, `f010_low050`, plus controls `onheapControl`
   and `bigCellControl` (B2h).
   - Each method writes 16 M cells, then keeps sampling for 20 s.
   - Each method prints a CSV line per sample to `target/o88-<method>.csv` with columns
     `t_ms,heap,offheap,data,lowType,blockedMs`, plus a summary line.
   - `@AfterEach` runs `shutdownMiniCluster()`.
3. Run each method separately (command in B2a), one JVM per value.
4. Plateau window = samples after the first flush of type `ABOVE_ONHEAP_LOWER_MARK`, up to the end
   of writes. Compute max, mean, p05 and p95 of `heap`, and divide each by L.

**B2f. Predictions.**

| Run | L (≈) | low mark | Predicted heap plateau | Max heap | Flush types | blockedMs |
|---|---|---|---|---|---|---|
| f=0.05 | 105 MiB | 99.8 MiB | p05..p95 within [0.85·L, 1.0·L] ≈ [89, 105] MiB | ≤ L + 2 MiB | all `ABOVE_ONHEAP_LOWER_MARK` (or `_HIGHER_` only if blocked); zero `ABOVE_OFFHEAP_*` | small, may be > 0 |
| f=0.10 | 210 MiB | 199.5 MiB | [0.85·L, 1.0·L] ≈ [178, 210] MiB | ≤ L + 2 MiB | same | small |
| f=0.15 | 315 MiB | 299 MiB | [0.85·L, 1.0·L] ≈ [268, 315] MiB | ≤ L + 2 MiB | same | small |
| f=0.10, lower.limit 0.5 | 210 MiB | 105 MiB | mean ≈ 0.45..0.55·L ≈ 95–115 MiB | well below L if flush keeps up | `ABOVE_ONHEAP_LOWER_MARK` | ≈ 0 |

- Mean plateau ratio across f = 1 : 2 : 3 (±15%).
- Off-heap stays at ≈1.8× heap (72/40) and below 972.8 MiB.
- **The claim is wrong if any of these happens:**
  - The plateau is the same across f.
  - The plateau sits at ≈540 MiB.
  - Heap rises to L with no `ABOVE_ONHEAP_LOWER_MARK` flushes and `blockedMs` grows to most of the
    run.
  - Lowering `lower.limit` does not lower the plateau.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Plateau ∝ f (1:2:3), inside [0.85L, L], flushes typed `ABOVE_ONHEAP_LOWER_MARK`, none `ABOVE_OFFHEAP_*` | Claim confirmed: line 203 governs the accounted on-heap overhead |
| lower.limit 0.5 run plateaus near 0.5·L, while 0.95 run plateaus near 0.95·L | The low mark (line 73 value) itself, not the high mark, sets the level |
| Heap climbs to L, stays there, `blockedMs` ≈ run time, no global-pressure flushes | Line 203 not effective; only the high mark acts (claim refuted) |
| Heap ≈ 540 MiB regardless of f, flush type `ABOVE_OFFHEAP_LOWER_MARK` | Off-heap mark binds instead; on-heap low mark not enforcing (claim refuted), or `isOffheap()` false |
| `isOffheap()` false | Setup wrong (MSLAB off or key unset): run invalid |
| Heap never reaches the low mark | Workload too small: not confirmed; raise cell count |
| Flush types are `NORMAL` with per-region reasons | Region-level flush interfered: check flush.size setting; run invalid |

**B2h. Controls.**
- **Positive control (`onheapControl`):** same workload, f=0.10, `offheap.global.memstore.size=0`.
  - Line 195 binds (a known cap); predicted plateau [0.85, 1.0]·0.10·M.
  - Per-cell heap is then ≈ align(40 + cell heapSize) ≈ 112 B, so the mark is reached with fewer
    cells.
  - This shows the workload and sampler see a binding global mark.
- **Discrimination control (`bigCellControl`):** f=0.15, value 4000 B, 300 k rows × 1 column
  (≈1.2 GB of off-heap data).
  - Off-heap per cell ≈ 4.1 KB vs heap 40 B, so the off-heap mark (972.8 MiB) binds first.
  - Flush types are `ABOVE_OFFHEAP_LOWER_MARK`; heap stays ≈ 10 MiB, far below the on-heap mark.
  - This shows the type counter and the operand discriminate.
- **Baseline:** 20 s of samples before writes (heap ≈ 0).
- **Confounders removed:**
  - The per-region, periodic, change-count and WAL-count flushes are disabled or raised (B2b).
  - The tuner is off.
  - Compacting memstore is off.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host, ≥ 8 GB RAM, ≥ 20 GB free local disk at `$S4` (for example
  `/mydata/<user>-s4/o88`), JDK 8.
- **Build** (in the private copy):
  `mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
  - Untar `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` into `$S4/hbase`.
- **Daemons:** pseudo-distributed on the local filesystem. One HBase-managed ZooKeeper, one HMaster
  and one RegionServer, each started with `bin/hbase-daemon.sh` (no ssh needed).
- **`$S4/hbase/conf/hbase-env.sh` (append):**
  ```
  export HBASE_LOG_DIR=$S4/logs  HBASE_PID_DIR=$S4/pids  HBASE_MANAGES_ZK=true
  export HBASE_MASTER_OPTS="-Xmx1g"
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC -XX:MaxDirectMemorySize=4g -XX:NativeMemoryTracking=summary"
  ```
  - `HBASE_OPTS` follows the heap settings on the java command line (`bin/hbase:870`, `:897`), so
    these `-Xmx` values win.
  - G1 makes `getMax()` equal to Xmx (M = 2048 MiB). Verify it from `/jmx`.
- **`$S4/hbase/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$S4/root`
  - `hbase.tmp.dir=$S4/tmp`
  - `hbase.zookeeper.property.dataDir=$S4/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.regionserver.offheap.global.memstore.size=3072`
  - `hbase.hregion.memstore.mslab.enabled=true`
  - `hbase.hregion.compacting.memstore.type=NONE`
  - `hbase.hregion.memstore.flush.size=8589934592`
  - `hbase.regionserver.optionalcacheflushinterval=0`
  - `hbase.regionserver.flush.per.changes=1000000000`
  - `hbase.hstore.blockingStoreFiles=200`
  - `hbase.regionserver.maxlogs=1000`
  - `hbase.regionserver.metrics.period=1000` (gauge refresh 1 s; default 5000, `HConstants.java:1300-1301`)
  - the knobs (B3b)
  - With f ≤ 0.4 and block cache 0.4, `validateRegionServerHeapMemoryAllocation` passes
    (`MemorySizeUtil.java:95-122`).

**B3b. Knobs.**
- `hbase.regionserver.global.memstore.size` f ∈ {0.1, 0.2, 0.4} (0.4 = default), lower.limit unset.
- One extra run at f=0.2 with `hbase.regionserver.global.memstore.size.lower.limit=0.5`.
- Set in `hbase-site.xml`. Each value needs a full restart: stop the RS and master, wipe `$S4/root`
  and `$S4/zk`, then start again. This keeps runs independent.

**B3c. Workload.**
- **Command:** `$S4/hbase/bin/hbase pe --nomapred --presplit=10 --columns=10 --valueSize=1 --writeToWAL=false --rows=1000000 randomWrite 4`
  - That is 4 client threads × 1 M rows × 10 cells = **40 M cells**.
  - Rows are 26 B, family `info0`, qualifiers `0`..`9` (`PerformanceEvaluation.java:143-147`, `:2854-2877`).
  - The WAL is skipped so that WAL disk and WAL-count flushes are out of the picture.
- **Per-cell arithmetic:**
  - Key = 2+26+1+5+1+8+1 = 44 B, serialized = 53 B.
  - Off-heap per cell = align(32+53) = **88 B**; heap per cell = **40 B**; real heap ≈ **68 B**.
- **With M = 2048 MiB:**

  | Run | L | Low mark | Cells to reach it | Off-heap then |
  |---|---|---|---|---|
  | f=0.1 | 204.8 MiB | 194.6 MiB | 5.1 M | 449 MiB |
  | f=0.2 | 409.6 MiB | 389.1 MiB | 10.2 M | 898 MiB |
  | f=0.4 | 819.2 MiB | 778.2 MiB | 20.4 M | 1.75 GiB |
  | f=0.2, lower.limit 0.5 | 409.6 MiB | 204.8 MiB | — | — |

  - The off-heap low mark is 0.95·3072 = 2918 MiB, never reached under the claim.
  - Without any global flush, 40 M cells would be 1526 MiB heap / 3357 MiB off-heap, so every run
    crosses its mark ≥ 2×.
- **Duration:** roughly 3–10 min per run, depending on host.

**B3d. Observables and instruments.**
- **`sample.sh` poller, every 1 s, appending CSV to `$S4/samples-<run>.csv`:**
  - `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`:
    `memStoreHeapSize`, `memStoreOffHeapSize`, `memStoreSize`, `updatesBlockedTime`,
    `flushQueueLength` (`MetricsRegionServerSource.java:227-231`, `:319`, `:443`;
    `MetricsRegionServerSourceImpl.java:514-518`).
    - `memStoreHeapSize` is the per-store sum of the same deltas the operand counts
      (`MetricsRegionServerWrapperImpl.java:961-964`).
  - `?qry=java.lang:type=Memory` → `HeapMemoryUsage.used` and `.max` (use `.max` as M).
  - `?qry=java.nio:type=BufferPool,name=direct` → `MemoryUsed` (MSLAB chunks).
- **RS log** `$S4/logs/hbase-*-regionserver-*.log`:
  - Count lines `due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK`, `..._OFFHEAP_...`
    and `Blocking updates:`.
  - Record the first and last timestamps.
  - Note that the flusher's startup log line prints the off-heap limit as `globalMemStoreLimit`, not
    the on-heap one.
- **Real heap, at the plateau (two snapshots per run, about 30 s apart while writing):**
  `jcmd <rs-pid> GC.class_histogram | egrep 'NoTagByteBufferChunkKeyValue|ConcurrentSkipListMap\$(Node|Index)'`.
  - This forces a full GC. Real memstore heap ≈ Σ bytes of those three classes.
  - Also run `jcmd <rs-pid> VM.native_memory summary` for the direct/"Other" region.
- **Not directly observable:** the private field's value. Compute L = f·M and L_low = 0.95·L from
  `/jmx` `HeapMemoryUsage.max`. On-heap memstore limits are not published as metrics
  (`getOnHeapMemStoreLimit` has no gauge).

**B3e. Procedure.**
1. Check that ports 2181, 16000, 16010, 16020 and 16030 are free (`ss -ltn`) and that `jps` shows
   no HBase processes.
2. For each run R in {f0.1, f0.2, f0.4, f0.2-low0.5, control-onheap, control-bigcell}:
   1. Edit `hbase-site.xml` for R. Run `rm -rf $S4/root $S4/zk $S4/tmp`.
   2. Start the daemons:
      `bin/hbase-daemon.sh start zookeeper; bin/hbase-daemon.sh start master; bin/hbase-daemon.sh start regionserver`.
      Wait until `echo status | bin/hbase shell -n` shows 1 live server.
   3. Record the startup `/jmx` values (`HeapMemoryUsage.max`, `memStoreHeapSize` ≈ 0). Start
      `sample.sh` in the background.
   4. Run the `pe` command (B3c). While it runs, take two `jcmd GC.class_histogram` snapshots once
      `memStoreHeapSize` first exceeds 0.8·L_low.
   5. After `pe` exits, keep sampling 30 s, stop `sample.sh`, and copy the RS log.
   6. Stop the daemons:
      `bin/hbase-daemon.sh stop regionserver; bin/hbase-daemon.sh stop master; bin/hbase-daemon.sh stop zookeeper`.
      Run `jps` and require no `HRegionServer`/`HMaster`/`HQuorumPeer`.
3. For each run, compute from the CSV, over the plateau window (first global-pressure flush → `pe`
   end): max, mean, p05 and p95 of `memStoreHeapSize`/L, the off-heap max, and the change in
   `updatesBlockedTime`. From the log, compute flush-type counts.

**B3f. Predictions.**

| Run | L | Plateau `memStoreHeapSize` (p05..p95) | Max | Flush types | Off-heap max | Real memstore heap (histogram) |
|---|---|---|---|---|---|---|
| f=0.1 | 204.8 MiB | ≈ 174–205 MiB | ≤ L + 2 MiB | only `ABOVE_ONHEAP_LOWER_MARK` (none OFFHEAP) | ≈ 1.8–2.2× heap, ≪ 2918 MiB | ≈ 1.7× accounted ≈ 300–350 MiB |
| f=0.2 | 409.6 MiB | ≈ 348–410 MiB | ≤ L + 2 MiB | same | ≈ 2.2× heap | ≈ 600–700 MiB |
| f=0.4 | 819.2 MiB | ≈ 696–820 MiB | ≤ L + 2 MiB | same | ≈ 1.6–1.8 GiB | ≈ 1.2–1.4 GiB (≈ 60–68 % of Xmx, above the nominal 40 %) |
| f=0.2, lower.limit 0.5 | 409.6 MiB | mean ≈ 0.45–0.55·L ≈ 185–225 MiB | < L if flushing keeps up | `ABOVE_ONHEAP_LOWER_MARK` | ≈ 2.2× heap | ≈ 1.7× accounted |

- The mean plateau scales 1 : 2 : 4 across f (±15%).
- Direct `MemoryUsed` tracks the off-heap column plus at most about 10 chunks × 2 MiB.
- **The claim is wrong if any of these happens:**
  - The plateaus do not scale with f.
  - Any run shows `ABOVE_OFFHEAP_*` flushes with heap far above its L_low.
  - The heap climbs to L and stays with `updatesBlockedTime` growing for most of the run and no
    `ABOVE_ONHEAP_LOWER_MARK` flushes.
  - The histogram bytes do not track the accounted value (for example flat across f).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Plateaus ∝ f, inside [0.85L, L], only `ABOVE_ONHEAP_LOWER_MARK` flushes | Confirmed: the key caps memstore heap overhead via line 203 |
| lower.limit 0.5 plateau ≈ half of the 0.95 plateau at the same f | The line-73 low mark, not the high mark, sets the level |
| Histogram real heap ≈ 1.7× accounted and ∝ f | Real heap follows the knob; the overshoot of the nominal fraction is quantified |
| Histogram real heap flat across f while accounted scales | Accounting does not govern real heap (claim refuted for the real resource) |
| Heap stuck at L with long `Blocking updates` and no global-pressure flushes | Low-mark check ineffective (refuted) |
| `ABOVE_OFFHEAP_LOWER_MARK` flushes at heap ≈ 1326 MiB, same for all f | Off-heap mark binding, on-heap low mark not enforced (refuted) |
| Startup `isOffheap` false (no direct `MemoryUsed`, log shows the "no relevance" WARN from `MemorySizeUtil.java:246-248`) | Setup invalid |
| RS OOM at f=0.4 | Consistent with the real-heap overshoot; record it, and rerun f=0.4 with `-Xmx3g` |

**B3h. Controls.**
- **Positive control (control-onheap):** f=0.2 with `offheap.global.memstore.size=0`.
  - The plateau is set by the known on-heap check at line 195: [0.85, 1.0]·0.2·M.
  - Flush type is `ABOVE_ONHEAP_LOWER_MARK`, and the direct `MemoryUsed` stays small.
  - This shows the same `pe` workload drives a binding memstore cap.
- **Discrimination control (control-bigcell):** f=0.4,
  `pe ... --columns=1 --valueSize=4000 --rows=200000 randomWrite 4` (≈3.2 GB of off-heap data).
  - The off-heap mark binds at ≈2918 MiB. Only `ABOVE_OFFHEAP_*` flushes; heap ≈ 30 MiB.
  - This shows the type and log counters discriminate.
- **Baseline:** 30 s idle sampling after startup.
- **Flush-reason audit:** no `NORMAL`/per-region flushes should appear except at shutdown.

**B4. Risks and cleanup.**
- **Disk:**
  - Unit tier: `hbase-server/target/test-data` in the private copy, ≤ 3 GB. Delete with
    `rm -rf hbase-server/target/test-data` after the runs.
  - Cluster tier: HFiles ≈ 2–3 GB per run plus compaction temporaries. `$S4` needs ≥ 20 GB; wipe
    `$S4/root` between runs and at the end.
  - Keep everything on local disk, never on shared storage.
- **Memory:**
  - The RS takes 2 GB heap + up to ≈2 GB direct (+ JVM overhead); the master 1 GB; ZK default.
    About 6 GB in total.
  - The surefire JVM takes 2.2 GB heap + direct.
  - Do not run both tiers at once.
- **Ports:** 2181, 16000, 16010, 16020, 16030 (cluster). The mini-cluster uses random ports.
- **Leftover processes:**
  - After every run, `hbase-daemon.sh stop` for regionserver, master and zookeeper, in that order.
  - Then `jps` must show no `HRegionServer`, `HMaster`, `HQuorumPeer` or surefire `ForkedBooter`.
    Kill leftovers by PID from `$S4/pids`.
  - Kill `sample.sh`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (setHTableSpecificConf, checkResources, isFlushSize, incMemStoreSize/decrMemStoreSize, flush-interval and flush-per-changes constants)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (accounting construction, initializeMemStoreChunkCreator)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (reclaimMemStoreMemory call sites)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java, CSLMImmutableSegment.java, CellArrayImmutableSegment.java, CellChunkImmutableSegment.java (indexEntrySize)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java, MemStoreLABImpl.java, ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ByteBufferChunkKeyValue.java, NoTagByteBufferChunkKeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java, NoTagsByteBufferKeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java, DefaultHeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (default type)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushRequestListener.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/throttle/FlushThroughputControllerFactory.java, PressureAwareFlushThroughputController.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (maxlogs)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java, MetricsHeapMemoryManagerSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (metrics period)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java, TestMemStoreFlusher.java, TestRSKilledWhenInitializing.java (boilerplate)
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java, MiniHBaseCluster.java (signatures)
- hbase-annotations/src/test/java/org/apache/hadoop/hbase/testclassification/LargeTests.java
- bin/hbase, conf/hbase-env.sh
- pom.xml (surefire argLine, test-group profiles)

## D. Stage-4 feedback

none yet
