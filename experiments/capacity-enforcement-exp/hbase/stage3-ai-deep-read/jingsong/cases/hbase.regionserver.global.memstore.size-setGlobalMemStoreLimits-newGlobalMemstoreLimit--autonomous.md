# hbase.regionserver.global.memstore.size — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size-setGlobalMemStoreLimits-newGlobalMemstoreLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:97`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L97). This line is the assignment `this.globalMemStoreLimit = newGlobalMemstoreLimit;` in the on-heap branch of the `if (this.memType == MemoryType.HEAP)` statement at [`RegionServerAccounting.java:96-104`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L96-L104), inside `setGlobalMemStoreLimits` ("Called by the tuners"). The main enforcement point that reads the value written here is the high-water check in `isAboveHighWaterMark`: [`RegionServerAccounting.java:163`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L163). The file name uses the given method (`setGlobalMemStoreLimits`) and the limit-side value written at the given line (`newGlobalMemstoreLimit`). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. When the heap-memory tuner is enabled and the memstore is on-heap, line 97 replaces the RegionServer-wide memstore limit. The blocking check before every client mutation (`reclaimMemStoreMemory` → `isAboveHighWaterMark`, line 163) and the low-water flush trigger both compare the global memstore heap size against that field. So global memstore heap usage follows the tuned limit, up and down, with a small overshoot bounded by the in-flight batches. Caveat: the line is unreachable in a default deployment, because the tuner is off unless both memstore and block-cache min/max ranges are configured. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**

- **Name and kind.** The global memstore size limit, held at runtime in `RegionServerAccounting.globalMemStoreLimit` (field at `RegionServerAccounting.java:43`). Its primary user-facing source is the configuration key **`hbase.regionserver.global.memstore.size`**.
- **Declaration.** `MemorySizeUtil.MEMSTORE_SIZE_KEY` at [`MemorySizeUtil.java:39`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L39). The Java default is `DEFAULT_MEMSTORE_SIZE = 0.4f` (`MemorySizeUtil.java:53`).
- **Default and which value wins.** `hbase-default.xml` (`hbase-common/src/main/resources/hbase-default.xml:300-310`) has an **empty** value, on purpose, so that the deprecated `hbase.regionserver.global.memstore.upperLimit` (`MemorySizeUtil.java:42`) is honoured. At runtime `conf.getFloat(MEMSTORE_SIZE_KEY, conf.getFloat(MEMSTORE_SIZE_OLD_KEY, 0.4f))` (`MemorySizeUtil.java:183-184`) therefore resolves to the Java default 0.4. Values outside (0.0, 0.8] fall back to 0.4 (`MemorySizeUtil.java:185-192`).
- **Unit.** A fraction of the maximum JVM heap, `MemoryUsage.getMax()`, which follows `-Xmx`. It is converted to bytes as `(long)(max * fraction)` (`MemorySizeUtil.java:259-267`).
- **Other sources of the value:**
  - `hbase.regionserver.global.memstore.memory.size` (`MemorySizeUtil.java:40`) is an absolute byte size. If set and within (0, 0.8] of the heap, it overrides the fraction (`MemorySizeUtil.java:163-172`).
  - `hbase.regionserver.offheap.global.memstore.size` (`MemorySizeUtil.java:50`), in MB, when it is > 0 and MSLAB is enabled, switches the memstore to `MemoryType.NON_HEAP` (`MemorySizeUtil.java:232-251`). Then line 97 is **not** taken; the `else` branch at lines 101-103 adjusts the on-heap overhead limit instead.
  - **The value written at line 97 comes from the heap-memory tuner, not from the key directly.** It is computed as `newMemstoreSize = (long)(maxHeapSize * memstoreSize)` (`HeapMemoryManager.java:400`). Here `memstoreSize` is the `HeapMemoryTuner` result, clamped to [`hbase.regionserver.global.memstore.size.min.range`, `hbase.regionserver.global.memstore.size.max.range`] (`HeapMemoryManager.java:55-58, 360-368`).
  - Both range keys default to the current `hbase.regionserver.global.memstore.size` fraction (`HeapMemoryManager.java:137-140`). Neither range key is in `hbase-default.xml`.
  - The tuner class is `hbase.regionserver.heapmemory.tuner.class` (default `DefaultHeapMemoryTuner`, `HeapMemoryManager.java:62-63, 269-271`). Its period is `hbase.regionserver.heapmemory.tuner.period` (default 60 000 ms, `HeapMemoryManager.java:59-61`).
- **When line 97 runs at all.** Tuning is disabled if memstore min == max range, or block-cache min == max range (`HeapMemoryManager.java:159-164, 186-191`). With the defaults both pairs are equal, so the tuner chore never calls `tune()` (`HeapMemoryManager.java:314`) and line 97 never runs.
- **How it is set.** All keys go in `hbase-site.xml` on the RegionServer and are read once at startup: by `RegionServerAccounting(Configuration)` (`RegionServerAccounting.java:55-76`, created at `HRegionServer.java:689`) and by `HeapMemoryManager` (`HRegionServer.java:1827-1833`). A change needs a RegionServer restart. Neither class implements online configuration change, so `update_config` has no effect. While the RegionServer runs, the limit changes only through the tuner, which is the path through line 97.
- **Reader.** The RegionServer process (`HRegionServer`; in a mini cluster or standalone mode, the RS instance inside that JVM).

**A2. What it caps.** RegionServer **JVM heap** held by memstores of all regions on the server: active segments plus snapshots being flushed. The quantity compared is `RegionServerAccounting.getGlobalMemStoreHeapSize()` (`RegionServerAccounting.java:125-127`). It is a `LongAdder` of per-store heap deltas, covering cell data in MSLAB chunks or cell copies plus per-cell index overhead. It is incremented when cells are added (`RegionServerAccounting.java:143-147`) and decremented after a flush commits (`:149-153`).

- High-water mark: `globalMemStoreLimit`, the value written at line 97.
- Low-water mark: `globalMemStoreLimitLowMark = limit × lowMarkPercent`, recomputed at lines 98-99. `lowMarkPercent` is `hbase.regionserver.global.memstore.size.lower.limit`, default 0.95 (`MemorySizeUtil.java:44-55, 200-229`).

**A3. Mechanism.**

1. **Startup.** `RegionServerAccounting` sets `globalMemStoreLimit = (long)(maxHeap × 0.4)` and the low mark (`RegionServerAccounting.java:56-71`). The same `getMax()` is cached in `HeapMemoryManager.maxHeapSize` (`HeapMemoryManager.java:89-101`).
2. **Tuner chore.** Every `tuner.period` ms, `HeapMemoryTunerChore.chore()` samples heap occupancy as `used/committed`. If occupancy ≥ `hbase.heap.occupancy.low_water_mark` (default 0.95, `HConstants.java:1559-1561`), the chore goes into "alarming" and **skips tuning** (`HeapMemoryManager.java:276-317`).
3. **Tune step.** Otherwise `tune()` calls the tuner (`:351`) and clamps the result to the ranges (`:360-379`). It then rejects the result if memstore% + blockcache% + minFree% > 100 (`:381-388`; `minFree` defaults to `HConstants.HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD = 0.2`). If accepted, it resizes the block cache (`:404`) and calls `memStoreFlusher.setGlobalMemStoreLimit(newMemstoreSize)` (`:408`).
4. **Propagation.** `MemStoreFlusher.setGlobalMemStoreLimit` (`MemStoreFlusher.java:834-838`) calls `RegionServerAccounting.setGlobalMemStoreLimits` and then immediately `reclaimMemStoreMemory()`. In `setGlobalMemStoreLimits`, the branch [`if (this.memType == MemoryType.HEAP)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L96) is taken for an on-heap memstore. [Line 97](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L97) overwrites `globalMemStoreLimit`, and lines 98-99 recompute the low mark.
5. **Enforcement (blocking).** Before applying a mutation to a non-meta region, `RSRpcServices` calls `reclaimMemStoreMemory()`: in `mutate` (`RSRpcServices.java:3017-3019`), batch `doBatchOp` (`:1068-1070`), `checkAndMutate` (`:671-673`) and replay (`:1234-1236`). `reclaimMemStoreMemory` (`MemStoreFlusher.java:709-794`) evaluates [`if (getGlobalMemStoreHeapSize() >= globalMemStoreLimit)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L163) through `isAboveHighWaterMark()`.
   - **At or above the limit** (`ABOVE_ONHEAP_HIGHER_MARK`): the handler thread blocks on `blockSignal`, waking at least every 5 s. Each pass it wakes the flush thread and re-checks, until the size is below the limit or the server stops. It logs "Blocking updates: global memstore heapsize X is >= blocking Y" (`:727-730, 775-779`), and the blocked time is added to `updatesBlockedMsHighWater` (`:771-775`).
   - **Below the limit:** if the size is above the low mark, the flush thread is woken (`:782-786`) and the mutation proceeds.
6. **Enforcement (flushing).** `FlushHandler.run` polls. When `isAboveLowWaterMark()` (`RegionServerAccounting.java:191-210`, operand `globalMemStoreLimitLowMark`) is not NORMAL, it calls `flushOneForGlobalPressure`. That flushes the region with the largest on-heap memstore, skipping regions with too many store files unless the biggest is more than 2× the best flushable one (`MemStoreFlusher.java:155-290, 324-342`). It repeats while still above the low mark.
7. **Lowering the limit.** Because step 4 calls `reclaimMemStoreMemory()` on the tuner chore thread, the chore itself blocks until the memstore is below the new limit. Client handlers block from their next mutation onward.

**Bypass and overshoot paths:**

- **Check-then-act gap.** The check is done once per RPC per region before the batch is applied (step 5), and the batch's own size is not included. Every handler that passes while just below the limit can add one full batch. Maximum overshoot ≈ concurrent handlers (`hbase.regionserver.handler.count`, default 30, `HConstants.java:1154`) × batch heap size.
- **Exemptions.** Meta-region writes are exempt (`RSRpcServices.java:3017`). So are internal writes that do not go through `RSRpcServices`, such as WAL replay at region open.
- **Visibility.** `globalMemStoreLimit` is a plain non-volatile `long` written by the chore thread (`RegionServerAccounting.java:43, 97`). Handler threads may see the new value late, with no bound in the JMM; in practice they see it within microseconds.
- **Ignored tuner results.** The tuner result is ignored while heap occupancy ≥ `hbase.heap.occupancy.low_water_mark` (step 2), or when the sum check fails (step 3). In both cases the limit stays at its previous value.
- **Accounting gaps.** Heap the accounting does not count is not capped: partially filled 2 MB MSLAB chunks, and chunks retained in the MSLAB chunk pool. The pool's max count starts from the *initial* global size × `hbase.hregion.memstore.chunkpool.maxsize` (default 1.0, `MemStoreLAB.java:62-65`; `ChunkCreator.java:468-497`), and the tuner observer later resizes it (`ChunkCreator.java:430-455`).

**A4. Other consumers.** Other users of the RegionServer heap that this limit does not control:

- The on-heap block cache, sized by `hfile.block.cache.size` and resized in the same tune step (`HeapMemoryManager.java:404`).
- RPC request/response buffers and the call queue (`hbase.ipc.server.max.callqueue.size`).
- Scanner results, the MSLAB chunk pool (above), WAL ring buffer and async WAL buffers, compaction readers and writers, and replication buffers.

Per-region limits also cap memstores independently:

- `hbase.hregion.memstore.flush.size` triggers a region flush (default 128 MB, `hbase-default.xml:723`).
- `flush.size × hbase.hregion.memstore.block.multiplier` (default 4) throws `RegionTooBusyException` (`HRegion.java:942, 5106-5126`).
- Flushes forced by the WAL count (`hbase.regionserver.maxlogs`, `AbstractFSWAL.java:149, 496`) and the periodic flusher (`hbase.regionserver.optionalcacheflushinterval`, default 1 h) also reduce memstore usage independently of this limit.

**A5. Evidence beyond the source.**

- [HBASE-5349](https://issues.apache.org/jira/browse/HBASE-5349), "Automagically tweak global memstore and block cache sizes based on workload": fixed in 0.99.0. The release note says memstore heap size and on-heap block cache size "can be tuned automatically within the RS life time" with a pluggable `hbase.regionserver.heapmemory.tuner.class`. This is the origin of the tuner path that calls line 97.
- Existing tests: `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java` (e.g. `testPluggingInHeapMemoryTuner`, lines 513-545) uses a `MemstoreFlusherStub`, so it never runs the real `RegionServerAccounting.setGlobalMemStoreLimits` or the blocking path. `TestRegionServerAccounting.java` tests the water-mark checks only with the constructor-set limit. No existing test connects line 97 to actual memstore usage.

## B. Verification solution

**B1. Claim under test.** With the on-heap memstore and the heap-memory tuner enabled, the global memstore limit that the tuner writes through line 97 is the one enforced:

- RegionServer-wide memstore heap usage rises to about the new limit and does not exceed it by more than the in-flight-batch overshoot `O`, both when the tuner raises the limit above the startup value and when it lowers it.
- After a decrease below current usage, usage is driven down to the new limit within seconds.

The claim is wrong if usage stays governed by the startup limit (0.40 × heap) after a tuned change, or exceeds the tuned limit by more than `O`.

### B2. Unit tier

**B2a. Environment and build.**

- Linux host, JDK 8, Maven ≥ 3.5, at least 8 GB free RAM and 20 GB free local disk.
- Work in a private copy of the tag on local disk, never the shared tree: `rsync -a <source-copy>/ /mydata/<run>/hbase-src/`, then `cd /mydata/<run>/hbase-src`.
- Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Add a test class `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestO89TunedGlobalMemStoreLimit.java` (in the copy only). It is in package `org.apache.hadoop.hbase.regionserver` so it can call the package-private `getGlobalMemStoreLimit()`, `getGlobalMemStoreLimitLowMark()` and `getMemStoreFlusher().getUpdatesBlockedMsHighWater()`. Annotate it `@Tag(RegionServerTests.TAG) @Tag(LargeTests.TAG)` (JUnit 5, as `TestHeapMemoryManager`).
- JVM: run with `-Dsurefire.Xmx=3g`, which sets the surefire `-Xmx` (`pom.xml:725-743`), and add `-XX:+UseG1GC` through `-Dsurefire.jdk8.flags` or `argLine` if needed so that `getMax()` equals `-Xmx` (3 221 225 472 bytes). The test logs `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax()` as `maxHeap` and computes every expected value from that logged number.
- The test contains a nested tuner whose target is controlled by the test:

  ```java
  public static class FixedTargetTuner implements HeapMemoryTuner {
    static volatile float memstore = 0.40f, blockCache = 0.20f;
    private Configuration conf;
    public void setConf(Configuration c) { conf = c; }
    public Configuration getConf() { return conf; }
    public HeapMemoryManager.TunerResult tune(HeapMemoryManager.TunerContext ctx) {
      if (ctx.getCurMemStoreSize() == memstore && ctx.getCurBlockCacheSize() == blockCache)
        return new HeapMemoryManager.TunerResult(false);
      HeapMemoryManager.TunerResult r = new HeapMemoryManager.TunerResult(true);
      r.setMemStoreSize(memstore); r.setBlockCacheSize(blockCache); return r;
    }
  }
  ```

**B2b. Knobs.** All are set on the `HBaseTestingUtility` configuration before `startMiniCluster(1)`.

| Key | Value | Why |
|---|---|---|
| `hbase.regionserver.global.memstore.size` | 0.40 | startup limit L0 = 0.40 × maxHeap ≈ 1228.8 MiB; the reference the tuned limit must replace |
| `hbase.regionserver.global.memstore.size.min.range` / `.max.range` | 0.05 / 0.50 | enables tuning and allows targets below and above L0 |
| `hfile.block.cache.size` | 0.20 | keeps memstore + block cache + 0.20 ≤ 1.0 for every target |
| `hfile.block.cache.size.min.range` / `.max.range` | 0.10 / 0.25 | block-cache ranges must differ or tuning stays off (`HeapMemoryManager.java:186-191`) |
| `hbase.regionserver.heapmemory.tuner.class` | `...TestO89TunedGlobalMemStoreLimit$FixedTargetTuner` | deterministic target |
| `hbase.regionserver.heapmemory.tuner.period` | 500 | fast application |
| `hbase.heap.occupancy.low_water_mark` | 1.01 | the tuner is never paused by heap occupancy, so every target is applied; documented as a control |
| `hbase.hregion.memstore.flush.size` | 8589934592 (8 GiB) | per-region flush never triggers |
| `hbase.hregion.memstore.block.multiplier` | 100 | per-region blocking never triggers |
| `hbase.regionserver.maxlogs` | 1000 | no WAL-count flushes (writes also use `SKIP_WAL`) |
| `hbase.regionserver.optionalcacheflushinterval` | 0 | periodic flush off |
| `hbase.hstore.blockingStoreFiles` | 200 | global-pressure flushes are not starved by store-file count |
| `hbase.hregion.memstore.chunkpool.maxsize` | 0.0 | no chunk pool; not needed for the operand, kept equal to B3 |

Memstore targets F (block cache fixed at 0.20):

| F | Tuned limit L(F) = (long)(maxHeap × F) | Relation to L0 |
|---|---|---|
| 0.10 | ≈ 307.2 MiB | well below L0 |
| 0.25 | ≈ 768 MiB | below L0 |
| 0.45 | ≈ 1382.4 MiB | **above** L0 |

Then a step from 0.45 down to 0.10 while writes are running.

**B2c. Workload.**

- Table `o89`, one family `f`, pre-split into 8 regions at row prefixes `0`…`7`.
- 8 writer threads each loop over `Table.put(List<Put>)` with batches of 1000 Puts. Each Put has a 16-byte random row key with prefix `i % 8`, qualifier `q` and a 1024-byte random value, `Durability.SKIP_WAL`. One batch ≈ 1.05 MiB of data, about 1.2 MiB on heap with cell index overhead.
- In each phase, write 3 × L(F) of data: F=0.10 ≈ 0.9 GiB, 0.25 ≈ 2.25 GiB, 0.45 ≈ 4.05 GiB. Under a working cap the memstore therefore reaches the limit and blocks several times per phase. Under the startup limit L0 it would visibly exceed L(0.10) and L(0.25).
- Overshoot bound: 8 writers × ~1.2 MiB per batch, rounded up to **O = 16 MiB**.

**B2d. Observables and instruments.** A monitor thread samples every 50 ms, with `rs = UTIL.getMiniHBaseCluster().getRegionServer(0)` and `rsa = rs.getRegionServerAccounting()`. It writes CSV rows to `target/o89-unit.csv` with these fields:

- `t_ms`
- `F_target`
- `rsa.getGlobalMemStoreLimit()` (the field written at line 97)
- `rsa.getGlobalMemStoreLimitLowMark()`
- `rsa.getGlobalMemStoreHeapSize()` (the compared quantity)
- `rsa.isAboveHighWaterMark()`
- `rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum()`

Per phase it records the max and min of the heap size after the first time it reaches 0.9 × L(F). It also captures RS log lines matching `Setting block cache heap size to|Blocking updates|Flush of region .* due to global heap pressure` with a log4j2 test appender, or grep of `target/surefire-reports/*-output.txt`.

Not observable here: real heap per object, because master, DFS and the client share the JVM. That is the cluster tier's job.

**B2e. Procedure.**

1. Copy the tree and build (B2a). Write the test class.
2. Start `startMiniCluster(1)` with the B2b configuration. Assert `rsa.getGlobalMemStoreLimit() == (long)(maxHeap*0.40f)`, with the comparison computed through `MemorySizeUtil.getOnheapGlobalMemStoreSize(conf)`. Create table `o89`.
3. For F in [0.10, 0.25, 0.45]:
   1. Set `FixedTargetTuner.memstore = F`.
   2. Wait up to 10 s until `rsa.getGlobalMemStoreLimit() == (long)(maxHeap*F)` (same float arithmetic as `HeapMemoryManager.java:400`) and the low mark equals `(long)(limit*0.95f)`.
   3. Run the writers for 3 × L(F) data while the monitor samples.
   4. Then `UTIL.getAdmin().flush(TableName.valueOf("o89"))` and wait until the heap size is ≤ 32 MiB.
4. Step-down under load:
   1. Set F = 0.45 and wait for the limit.
   2. Start the writers with no byte target. When the heap size is ≥ 0.9 × L(0.45), record `t0` and set `FixedTargetTuner.memstore = 0.10`.
   3. Keep the writers running 60 s more, then stop them.
   4. Record `t1`, the first sample with heap size ≤ L(0.10) + O, and the max heap size after `t1`.
5. Positive-control method `testStaticLimitControl`, in a fresh mini cluster:
   - Configuration: `hbase.regionserver.global.memstore.size=0.25` and **no** range keys, so tuning is off and line 97 never runs.
   - Assert `rs.getHeapMemoryManager()` tuning is off: grep the log for `tuneOn=false` from `HeapMemoryManager.java:202`.
   - Run the same 3 × L(0.25) workload and record the same statistics.
6. `UTIL.shutdownMiniCluster()`.
7. Run with: `mvn -pl hbase-server test -Dtest=TestO89TunedGlobalMemStoreLimit -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -Dsurefire.failIfNoSpecifiedTests=false`.

**B2f. Predictions.** Here L = (long)(maxHeap × F) and O = 16 MiB.

| Phase | Limit after the change | Max heap size in phase | Reaches the limit? |
|---|---|---|---|
| F=0.10 | = L ≈ 307 MiB within 2 tuner periods (≤ 1 s) | ≤ L + O ≈ 323 MiB (far below L0 ≈ 1229 MiB) | ≥ 0.95 L |
| F=0.25 | = L ≈ 768 MiB | ≤ 784 MiB | ≥ 0.95 L |
| F=0.45 | = L ≈ 1382 MiB | between L0 = 1229 MiB and 1398 MiB, i.e. **above** the startup limit | ≥ 0.95 L |

- Across F=0.10 and F=0.25: `updatesBlockedMsHighWater` increases in each phase, and "Blocking updates … >= blocking <L(F)>" log lines name the tuned L, not L0.
- Step-down: `t1 − t0` ≤ 10 s, which covers one tuner period plus flushing about 1 GiB from memory to local MiniDFS. After `t1`, the max heap size is ≤ L(0.10) + O. A "Blocking updates" line naming ≈ 307 MiB appears after `t0`.
- Control (static 0.25): max heap size ≤ L(0.25) + O and ≥ 0.95 × L(0.25). That is the same envelope as tuned phase F=0.25.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Limit field equals L(F) after each change, and max heap size per phase lies in [0.95 L(F), L(F)+O] | claim supported: line 97 sets the enforced limit |
| F=0.45 phase max heap size > L0 (1229 MiB) | the raised tuned limit, not the startup limit, governs (strong discriminator) |
| F=0.10 or F=0.25 phase reaches ≈ L0 without blocking | **claim wrong**: line 97 is not enforced, and the startup limit governs |
| Max heap size > L(F) + O, repeatedly, for some F | **claim wrong** as stated: overshoot larger than in-flight batches (find out which path bypasses) |
| Limit field never changes | tuner not running: check `tuneOn=true` in the log, the range keys and `hbase.heap.occupancy.low_water_mark`; not a refutation |
| Heap size never reaches 0.9 L(F) | workload too small or per-region flushes interfering; not confirmed, so enlarge the workload |
| Step-down: heap size stays above L(0.10)+O for > 60 s | lowering is not enforced: claim wrong for decreases |
| Control fails to reach 0.95 L(0.25) | workload cannot saturate a known cap; the tuned results are inconclusive |

**B2h. Controls.**

- The static-limit control shows that the workload saturates a cap known to bind.
- The F=0.45 > L0 phase rules out "the startup limit happens to bind".
- Per-region flush and blocking, WAL-count flushes and periodic flushes are disabled (B2b), so global pressure is the only flush cause. Check that every flush log line in a phase says "due to global heap pressure".
- The block cache is idle (write-only workload), so tuning it to 0.20 has no effect on the memstore.
- The tuner target is set by the test, which removes `DefaultHeapMemoryTuner` heuristics as a confound.

### B3. Cluster tier

**B3a. Environment and build.**

- One Linux host with ≥ 12 GB free RAM and ≥ 50 GB free on local `/mydata`. JDK 8, or 11.
- Build a distribution in a local copy:

  ```
  cd /mydata/<run>/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/<run>/
  export HBASE_HOME=/mydata/<run>/hbase-2.6.7
  ```

- Pseudo-distributed, on the local filesystem: one HMaster, one HRegionServer, and the HBase-managed ZooKeeper, as separate JVMs.
- `conf/hbase-env.sh`:

  ```
  export JAVA_HOME=<jdk>
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=/mydata/<run>/logs
  export HBASE_PID_DIR=/mydata/<run>/pids
  export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
  export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC -Xlog:gc*:file=/mydata/<run>/logs/rs-gc.log"
  ```

  On JDK 8 use `-Xloggc:/mydata/<run>/logs/rs-gc.log -XX:+PrintGCDetails` instead of `-Xlog:gc*`. Also add `export HBASE_CLASSPATH=/mydata/<run>/o89-tuner.jar`.
- RS maxHeap = 4 294 967 296 bytes. Startup limit L0 = 0.40 × 4 GiB = 1638.4 MiB.
- `conf/hbase-site.xml`, storage and ZooKeeper:

  ```
  hbase.cluster.distributed                      true
  hbase.rootdir                                  file:///mydata/<run>/hbase-root
  hbase.tmp.dir                                  /mydata/<run>/tmp
  hbase.zookeeper.property.dataDir               /mydata/<run>/zk
  hbase.unsafe.stream.capability.enforce         false
  hbase.wal.provider                             filesystem
  ```

- `conf/hbase-site.xml`, the same memory and flush keys as B2b:

  ```
  hbase.regionserver.global.memstore.size                0.40
  hbase.regionserver.global.memstore.size.min.range      0.05
  hbase.regionserver.global.memstore.size.max.range      0.50
  hfile.block.cache.size                                 0.20
  hfile.block.cache.size.min.range                       0.10
  hfile.block.cache.size.max.range                       0.25
  hbase.regionserver.heapmemory.tuner.class              o89.FileTargetHeapMemoryTuner
  hbase.regionserver.heapmemory.tuner.period             1000
  o89.tuner.target.file                                  /mydata/<run>/tuner-target
  hbase.heap.occupancy.low_water_mark                    1.01
  hbase.hregion.memstore.flush.size                      8589934592
  hbase.hregion.memstore.block.multiplier                100
  hbase.regionserver.maxlogs                             1000
  hbase.regionserver.optionalcacheflushinterval          0
  hbase.hstore.blockingStoreFiles                        200
  hbase.hregion.memstore.chunkpool.maxsize               0.0
  ```

  Chunk pool off means retained heap reflects live memstore. Variant run: default 1.0, see B3h.
- Tuner jar. It has the same logic as `FixedTargetTuner` in B2a, but in `setConf` it reads the path from `o89.tuner.target.file`. Each `tune()` reads `"<memstore> <blockcache>"` from that file and returns `TunerResult(false)` if the file is missing or unparsable, or if the values equal the current ones. Build:

  ```
  javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d /mydata/<run>/tuner-classes FileTargetHeapMemoryTuner.java
  jar cf /mydata/<run>/o89-tuner.jar -C /mydata/<run>/tuner-classes .
  ```

  Source at `/mydata/<run>/tuner-src/o89/FileTargetHeapMemoryTuner.java`, outside the source tree.
- Ports: 2181, 16000, 16010, 16020 and 16030 must be free (`ss -ltn`). If one is taken, shift it with `hbase.zookeeper.property.clientPort`, `hbase.master.port`/`.info.port` or `hbase.regionserver.port`/`.info.port`.

**B3b. Knobs.**

- The tuned memstore fraction F is written to `/mydata/<run>/tuner-target` as `"F 0.20"` (block cache 0.20).
- It is applied online by the tuner within one period (1 s), with no restart. This is exactly the line-97 path.
- Values F = 0.10, 0.25, 0.45: L ≈ 409.6, 1024, 1843.2 MiB, against L0 = 1638.4 MiB. Then a step-down from 0.45 to 0.10 under load.
- Positive control: restart with tuning off (range keys and tuner class removed) and `hbase.regionserver.global.memstore.size=0.25`.

**B3c. Workload.** `hbase pe` (PerformanceEvaluation, client in its own JVM), random writes through `BufferedMutator` with a 2 MB buffer and SKIP_WAL:

```
$HBASE_HOME/bin/hbase pe --nomapred --presplit=8 --table=o89 --valueSize=1024 --writeToWAL=false --rows=<R> randomWrite 8
```

- About 1.2 KiB of heap per put. R is chosen so total data ≈ 3 × L:

  | F | R | Total data written |
  |---|---|---|
  | 0.10 | 150 000 | ≈ 1.3 GB |
  | 0.25 | 350 000 | ≈ 3.0 GB |
  | 0.45 | 600 000 | ≈ 5.2 GB |
  | step-down | 600 000 | ≈ 5.2 GB |

- Duration is a few minutes per phase on local disk.
- Drop the table between phases to bound disk use (`echo -e "disable 'o89'\ndrop 'o89'" | hbase shell -n`).
- Overshoot O ≈ 8 clients × 2 MB buffer × 1.3 heap factor ≈ 21 MiB, used as **O = 32 MiB**.

**B3d. Observables and instruments.**

- **Accounting.** RS `/jmx` at `http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Memory`: `memStoreOnHeapSize`, set from `RegionServerAccounting.getGlobalMemStoreHeapSize()` each tuner period (`HeapMemoryManager.java:341-345`), and `blockedFlushCount`/`unblockedFlushCount`. Also `...sub=Server`: `memStoreHeapSize`, `updatesBlockedTime`, `blockCacheSize`. Sample every 1 s with `curl` into a CSV.
- **Actual heap.**
  - `jcmd <rs-pid> GC.heap_info` every 5 s.
  - At each plateau: `jcmd <rs-pid> GC.run` followed by `jcmd <rs-pid> GC.heap_info`, giving retained heap R after a full GC. Take 3 samples, 20 s apart, while `memStoreOnHeapSize` ≥ 0.9 L.
  - Continuous GC log (`rs-gc.log`): post-GC heap occupancy.
  - Baseline B = retained heap after table creation with an empty memstore.
  - RS pid from `jps | grep HRegionServer`.
- **Limit in effect.** RS log `$HBASE_LOG_DIR/hbase-*-regionserver-*.log`:
  - "Setting block cache heap size to X and memstore heap size to Y" (`HeapMemoryManager.java:401-402`): Y = new limit.
  - "Blocking updates: global memstore heapsize A is >= blocking Y" (`MemStoreFlusher.java:789-793`): Y = `getGlobalMemStoreLimit()`, i.e. the line-97 value.
  - "Flush of region … due to global heap pressure".
- **Not directly observable.** The limit field itself (it is not exported to JMX: `MetricsRegionServerWrapperImpl.getMemStoreLimit` at `:252` is not emitted by `MetricsRegionServerSourceImpl`). Use the log lines.

**B3e. Procedure.**

1. Build, unpack, write the config, build the tuner jar (B3a). `mkdir -p /mydata/<run>/{logs,pids,tmp,zk,hbase-root}`. `df -h /mydata` must show ≥ 50 GB free.
2. `rm -f /mydata/<run>/tuner-target`, then `$HBASE_HOME/bin/start-hbase.sh`. Wait for `hbase shell` `status` to report 1 live server.
3. Check the RS log for `Starting, tuneOn=true` and for `globalMemStoreLimit=1.6 G` from `MemStoreFlusher.java:130-136`.
4. Create the pre-split table by running the pe command with `--rows=1000`. Then truncate it: `truncate_preserve 'o89'` in `hbase shell`. Record baseline B (`GC.run` + `GC.heap_info`).
5. Start the samplers (JMX curl loop, `jcmd GC.heap_info` loop) in the background, writing to `/mydata/<run>/samples/`.
6. For F in 0.10, 0.25, 0.45:
   1. `echo "F 0.20" > /mydata/<run>/tuner-target`. Wait until the RS log shows "memstore heap size to <(long)(4294967296×F)>".
   2. Run pe with R from B3c. During the run, take the 3 plateau samples of retained heap.
   3. After pe ends, flush (`flush 'o89'` in the shell), then drop and recreate the table as in step 4.
7. Step-down:
   1. Set F = 0.45 and start pe with R = 600 000 in the background.
   2. When `memStoreOnHeapSize` ≥ 1.66 GiB (0.9 × L(0.45)), `echo "0.10 0.20" > tuner-target` and record `t0`.
   3. Continue sampling for 60 s, then take 3 retained-heap samples. Let pe finish or kill it.
8. Positive control:
   1. `stop-hbase.sh`.
   2. Edit `hbase-site.xml`: remove the 4 range keys and the tuner class, and set `hbase.regionserver.global.memstore.size=0.25`.
   3. `start-hbase.sh`, check for `tuneOn=false`, then repeat step 6 for 0.25 only (no tuner file).
9. Clean up as in B4.

**B3f. Predictions.** B = baseline retained heap; R(F) = plateau retained heap.

| F | Limit (log "memstore heap size to") | Max `memStoreOnHeapSize` | R(F) − B |
|---|---|---|---|
| 0.10 | 429 496 729 B (≈ 409.6 MiB) | ≤ 409.6 + 32 MiB; ≥ 0.9 × 409.6 MiB | ∈ [0.8 L, L + 64 MiB] |
| 0.25 | ≈ 1024 MiB | ≤ 1056 MiB; ≥ 0.9 L | ∈ [0.8 L, L + 64 MiB] |
| 0.45 | ≈ 1843.2 MiB | ≤ 1875 MiB and **> L0 = 1638.4 MiB** | ∈ [0.8 L, L + 64 MiB] |

- "Blocking updates … >= blocking" lines in each phase name that phase's L (to 1 decimal place in human units), never 1.6 G.
- `updatesBlockedTime` increases in each phase.
- Ordering: R(0.10) < R(0.25) < R(0.45). The differences match ΔL (≈ 614 MiB and ≈ 819 MiB) within ±15 %.
- Step-down: within ≤ 15 s after `t0`, `memStoreOnHeapSize` ≤ 409.6 + 32 MiB and stays there for the remaining 60 s. R − B falls to ≤ L(0.10) + 64 MiB.
- Control (static 0.25): same envelope as tuned F=0.25. Max `memStoreOnHeapSize` ≤ 1056 MiB and ≥ 0.9 × 1024 MiB; R − B ∈ [0.8 × 1024, 1088] MiB.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Per F, memstore heap and retained heap plateau at about L(F), and log blocking values equal L(F) | claim supported: the line-97 value caps real memstore heap |
| F=0.45: memstore heap exceeds 1.64 GiB (L0) and stays ≤ L + O | the raised limit governs (discriminator) |
| F=0.10 or 0.25: memstore heap rises to ≈ 1.6 GiB, or blocking logs say 1.6 G | **claim wrong**: tuned limit not enforced |
| Memstore heap > L(F) + O repeatedly | **claim wrong** as stated: overshoot path beyond in-flight batches |
| `memStoreOnHeapSize` capped but R − B ≫ L + 64 MiB | accounting caps but real heap does not follow: the claim about actual heap is wrong (investigate MSLAB fragmentation or other retention) |
| Step-down: usage stays above L(0.10) + O for > 60 s | decreases are not enforced: claim wrong for decreases |
| Tuner never logs "Setting block cache heap size" | tuner not active (jar not on classpath, ranges, occupancy guard): not confirmed |
| Control does not reach 0.9 × L(0.25) | workload cannot saturate a known cap: inconclusive |

**B3h. Controls.**

- Static-limit restart (positive control) on the same workload.
- F=0.45 > L0 phase.
- Per-region, WAL-count and periodic flush triggers disabled; the WAL is skipped.
- The block cache is idle with writes only. Its `blockCacheSize` is read from JMX and subtracted if it is above 16 MiB.
- Chunk pool off, so retained heap is not inflated by pooled chunks. Optional variant with `hbase.hregion.memstore.chunkpool.maxsize=1.0`: expect R − B to stay high after a flush, because chunks are pooled up to the initial L0 sizing and resized by `onHeapMemoryTune`. That shows the pool, not the memstore limit, as the residual.
- The baseline is measured after a full GC with an empty memstore.
- The full GC before each retained-heap reading removes garbage as an explanation.

**B4. Risks and cleanup.**

- **Disk.** About 15-20 GB of HFiles plus compaction temp under `/mydata/<run>/hbase-root`; the unit tier writes to MiniDFS under `hbase-server/target/test-data` in the local copy. Watch `df -h /mydata` and stop if under 10 GB free.
- **Memory.** The 3 GB test JVM, or RS 4 GB + master 1 GB + ZooKeeper + pe client (~1 GB, `HBASE_PE_OPTS=-Xmx1g`): about 7 GB total.
- **No shared storage.** All dirs are under `/mydata/<run>`; nothing is added to the shared source tree.
- **Ports** as in B3a.
- **Leftover processes.** The step-down sets `hbase.heap.occupancy.low_water_mark=1.01`, which disables a protection. Use only on this test host.
- **Cleanup:**

  ```
  $HBASE_HOME/bin/stop-hbase.sh
  $HBASE_HOME/bin/hbase-daemon.sh stop zookeeper   # if still up
  pkill -f PerformanceEvaluation
  ```

  `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `PerformanceEvaluation` or surefire `ForkedBooter`. Then `rm -rf /mydata/<run>/{hbase-root,tmp,zk}`, keeping logs and samples.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryTuner.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (mutation call sites of reclaimMemStoreMemory)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (init order, startHeapMemoryManager)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (checkResources, blockingMemStoreSize)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsHeapMemoryManagerSource.java
hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options)
bin/hbase (pe command)
pom.xml (surefire Xmx, JUnit 5)
https://issues.apache.org/jira/browse/HBASE-5349

## D. Stage-4 feedback

none yet
