# hfile.block.cache.size — verification solution  <!-- file: cases/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`LruAdaptiveBlockCache.java:443`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L443): `if (this.size.get() > acceptableSize() && !evictionInProgress)` in `setMaxSize(long)` (no helper method) |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive`. When the on-heap L1 cache (policy `AdaptiveLRU`) is shrunk at runtime by the HeapMemoryManager, this check starts an eviction at once that brings the cache's accounted heap down to `minFactor x` the new maximum (0.95 by default). The new maximum also governs later inserts (eviction above 0.99, refusal above 1.2 x 0.99). The heap the cache holds therefore follows the resized limit. The check is reached only when heap auto-tuning is on, which it is not by default. |
| Ground | — |

Name parts: `[constraint]` = `hfile.block.cache.size` (primary, user-tuned source of the cache maximum; the other sources are in A1); `[function]` = `setMaxSize` (the method that encloses the given if statement, which is also the enforcement point for the resize path); `[operand]` = `acceptableSize`, written at the check as the call `acceptableSize()` (parentheses dropped in the file name).

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hfile.block.cache.size`, a configuration key. It is the fraction of the maximum JVM heap given to the on-heap (L1) block cache.
- **Declared:** [`HConstants.java:1064`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1064) (`HFILE_BLOCK_CACHE_SIZE_KEY`). The Java default `HFILE_BLOCK_CACHE_SIZE_DEFAULT = 0.4f` is at `HConstants.java:1066`. `hbase-common/src/main/resources/hbase-default.xml:1015-1016` also gives `0.4`, so the two agree.
- **Unit:** a fraction of `MemoryMXBean.getHeapMemoryUsage().getMax()`, which is about `-Xmx`. The cache turns it into bytes.
- **How the value becomes `maxSize`:**
  - At startup: `MemorySizeUtil.getOnHeapCacheSize` (`hbase-server/.../io/util/MemorySizeUtil.java:304-329`) computes `heapMax x fraction`. `BlockCacheFactory.createFirstLevelCache` (`BlockCacheFactory.java:139`) passes that to `new LruAdaptiveBlockCache(cacheSize, blockSize, true, c)` (`BlockCacheFactory.java:153-154`).
  - At runtime: the value is changed only through `setMaxSize(long)` (`LruAdaptiveBlockCache.java:441-446`). The only production caller is `HeapMemoryManager.HeapMemoryTunerChore.tune()`: `blockCache.setMaxSize(newBlockCacheSize)` at `HeapMemoryManager.java:404`, with `newBlockCacheSize = (long) (maxHeapSize * blockCacheSize)` (`:396`). `CombinedBlockCache.setMaxSize` forwards to the L1 cache (`CombinedBlockCache.java:437-438`), and `HeapMemoryManager.toResizableBlockCache` picks the L1 cache (`HeapMemoryManager.java:123-129`).
- **Other sources of the limit at this check:**
  - `hfile.block.cache.memory.size` (`HConstants.java:1071`): an absolute byte size. When set, it takes precedence over the fraction (`MemorySizeUtil.java:272-283`, `hbase-default.xml:1023-1030`).
  - `hfile.block.cache.size.min.range` / `hfile.block.cache.size.max.range` (`HeapMemoryManager.java:53-54`): the bounds the tuner's new fraction is clamped to (`:369-379`). Both default to the initial fraction (`:166-167`).
  - `hbase.lru.blockcache.acceptable.factor` (`LruAdaptiveBlockCache.java:152-153`): Java default `0.99f` (`:183`), read at `:335`. It has no `hbase-default.xml` entry, so the Java default wins. `acceptableSize()` is `floor(maxSize * acceptableFactor)` (`:1301-1303`).
  - `hbase.lru.blockcache.min.factor` (`:147`): default `0.95f` (`:182`). It sets the eviction target `minSize()` (`:1305-1307`).
  - The constructor requires `minFactor < acceptableFactor < 1` (`:388-393`).
- **Which class is used:** `LruAdaptiveBlockCache` is used only with `hfile.block.cache.policy=AdaptiveLRU` (`BlockCacheFactory.java:50-51`, `:153`). The default is `LRU`, and `hbase-default.xml:1010-1012` does not list AdaptiveLRU, but the code accepts it.
- **Reachability of the check:** the resize path (and so line 443) runs only if the heap tuner is on. `HeapMemoryManager.doInit` turns tuning off when both the memstore range and the block-cache range collapse to their initial values (`HeapMemoryManager.java:159-164`, `:186-191`), and that is the default. Tuning is skipped while heap occupancy is at or above `hbase.heap.occupancy.low_water_mark` (default 0.95, `HConstants.java:1559-1561`; `HeapMemoryManager.java:289-316`). The tuner class is `hbase.regionserver.heapmemory.tuner.class` (`:62-63`, `:269-271`) and the period is `hbase.regionserver.heapmemory.tuner.period` (default 60 000 ms, `:59-61`).
- **How to set it:** all these keys go in `hbase-site.xml` on the RegionServer and are read at construction, so a change needs a RegionServer restart. No `update_config` path reaches them: neither `LruAdaptiveBlockCache` nor `HeapMemoryManager` is a `ConfigurationObserver`. The only online change of the maximum is the tuner's own `setMaxSize` call.
- **Reader:** the RegionServer (HMaster in 2.6 also extends HRegionServer, but it carries no tables by default and builds no block cache in that case).

**A2. What it caps.**

- **Resource:** RegionServer JVM heap held by cached HFile blocks (data, index, bloom, meta blocks). Every block cached here is on heap: `asReferencedHeapBlock` deep-clones shared or off-heap blocks onto the heap (`LruAdaptiveBlockCache.java:467-477`).
- **Quantity compared:** `size` (an `AtomicLong`).
  - It starts at a fixed `overhead` (`:408-409`), which comes from `calculateOverhead(maxSize, blockSize, concurrency)` (`:1201-1206`). The overhead is computed once from the constructor's `maxSize` and is not recomputed on `setMaxSize`.
  - Each insert adds `LruCachedBlock.heapSize()`, and each eviction subtracts it (`updateSizeMetrics`, `:593-602`).
  - `LruCachedBlock.heapSize()` is `align(key) + align(buf.heapSize()) + PER_BLOCK_OVERHEAD` (`LruCachedBlock.java:63`). For an `HFileBlock` this includes the buffer capacity (`HFileBlock.java:719-727`).
  - So the operand is an estimated heap footprint of the cached blocks, not a measured heap figure.
- **At line 443:** `size.get()` is compared with `acceptableSize() = floor(maxSize * acceptableFactor)` (`:1301-1303`), using the new `maxSize` set one line earlier (`:442`). The product `maxSize * acceptableFactor` is a `long * float` multiplication done in float, so precision is about 2^-24 of `maxSize` (64 B at 1 GiB).

**A3. Mechanism.**

1. The tuner chore (`HeapMemoryManager.java:276-317`) calls `tune()` (`:319-420`). The tuner returns a new block-cache fraction, which is clamped to the min/max range (`:369-379`). If memstore + block cache + minimum free heap fit within 100 % (`:381`, `:233-243`), the chore calls `blockCache.setMaxSize((long)(maxHeapSize * blockCacheSize))` (`:396`, `:404`).
2. `setMaxSize` stores the new maximum (`LruAdaptiveBlockCache.java:442`). Then it runs the check [`LruAdaptiveBlockCache.java:443`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L443): `if (this.size.get() > acceptableSize() && !evictionInProgress)`.
3. **True branch:** `runEviction()` (`:444`, `:723-729`).
   - With an eviction thread (always in the RegionServer, `BlockCacheFactory.java:154` passes `true`), `runEviction` only calls `EvictionThread.evict()`, which wakes the thread with `notifyAll` (`:1124-1128`). The thread runs `cache.evict()` (`:1034-1038`).
   - Without a thread (test constructor), `evict()` runs synchronously in the caller.
   - `evict()` (`:744-865`) takes `evictionLock` (or returns 0 if another eviction holds it, `:747-749`). It computes `bytesToFree = size - minSize()` with the new maximum (`:755-756`) and sorts blocks into single, multi and memory buckets (`:768-788`).
   - It then frees the least recently used blocks of each bucket's overflow (`:829-848`), or uses the in-memory-force path (`:791-828`). Freeing goes through `evictBlock(cb, true)`, which removes the map entry, subtracts the size and releases the buffer (`:691-717`).
   - Result: `size` ends at about `minFactor x newMax` (0.95 x by default). Bucket totals exclude the fixed `overhead`, so the end value can sit up to about `overhead` plus one block above `minSize()`.
4. **False branch:** nothing happens at once. Either the cache already fits under the new acceptable size, or an eviction is already in progress.
5. **The new maximum governs later inserts as well:**
   - `cacheBlock` refuses an insert when `size >= hardCapacityLimitFactor x acceptableSize()` (default 1.2, `:521-536`). It also starts an eviction when `newSize > acceptableSize()` (`:550-552`).
   - Specific to this class: the eviction thread wakes every 10 s even without a notify (`this.wait(1000 * 10)`, `:1028`) and calls `cache.evict()` (`:1038`). That trims `size` to `minSize()` whenever `size > minSize()`. So after a shrink, the cache reaches the new level within about 10 s even if line 443 did not fire.
   - The practical effect of line 443 is to make the shrink immediate (milliseconds), not delayed by up to 10 s.
6. **Bypasses and overshoot:**
   - (a) If `evictionInProgress` is true at the resize, the check is skipped. The running eviction uses the `minSize()` it read at its start, which may be the old one, so catch-up waits for the next insert above acceptable or the next 10 s wake.
   - (b) The eviction is asynchronous. Between `setMaxSize` and the end of `evict()`, `size` stays above the new maximum.
   - (c) An evicted block still referenced by an in-flight RPC (refCnt > 0) stays live on the heap until released, and every evicted object stays on the heap until the next GC. Real heap therefore lags the accounted `size`.
   - (d) `overhead` is not rescaled after a resize.
   - (e) Blocks with `heapSize() > hbase.lru.max.block.size` (16 MiB default) are never cached (`:505-515`).
   - (f) The adaptive "skip caching data blocks" feature (`:497-503`, `:1061-1110`) is off by default (`hbase.lru.cache.heavy.eviction.count.limit` = `Integer.MAX_VALUE`, `:205`). It only lowers usage further.

**A4. Other consumers.** Other RegionServer heap users outside this constraint:

- Memstores (bounded by `hbase.regionserver.global.memstore.size`).
- RPC request and response buffers and call queues; the `ByteBuffAllocator` pool (off-heap by default).
- Scanner result batches.
- HFile reader metadata loaded at open: root index, file info, bloom meta (outside the cache).
- The `BucketCache` L2 (off-heap or file; not configured here).
- MOB file cache, compaction buffers, WAL buffers.
- JVM metaspace, thread stacks, garbage awaiting collection.

The heap tuner moves heap between memstore and block cache, so a block-cache shrink normally comes with a memstore growth (not in the procedures below, which keep the memstore fraction fixed).

**A5. Evidence beyond the source.**

- HBASE-23887 (AdaptiveLRU), https://issues.apache.org/jira/browse/HBASE-23887. Cited in the class Javadoc (`LruAdaptiveBlockCache.java:136`) and at `:204`; not fetched.
- The existing unit test `TestLruAdaptiveBlockCache#testResizeBlockCache` (`hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveBlockCache.java:636-694`). It shrinks a synchronous cache to half and asserts one eviction run and 15 of 30 blocks evicted. It covers only the accounting, with blocks that hold no real payload.
- `TestHeapMemoryManager.CustomHeapMemoryTuner` (`hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java:857-878`) shows the pluggable-tuner pattern reused in B3.

## B. Verification solution

**B1. Claim under test.** When the RegionServer's L1 `LruAdaptiveBlockCache` is shrunk from maximum `M` to `M' < M` through `setMaxSize`, then:

- if its accounted size `S` exceeds `0.99 x M'`, the check at line 443 starts an eviction at once (well under 1 s, not on the 10 s periodic cycle) that brings `S` to at most about `0.95 x M'` (plus `overhead` and one block);
- if `S <= 0.99 x M'`, no eviction is started by the resize;
- the heap actually retained by cached blocks falls by about the evicted bytes;
- further caching under load keeps `S <= 1.2 x 0.99 x M'` (and after each eviction about `0.95 x M'`).

The claim is wrong if a qualifying shrink leaves `S` above `0.99 x M'` (beyond one block and `overhead`), if the eviction waits for the periodic 10 s cycle, or if retained heap does not fall.

### B2. Unit tier

**B2a. Environment and build.**

- Linux host, JDK 8 (also valid on 11), Maven 3.5+, about 6 GB free local disk.
- Copy the tree to local disk, never building in the shared copy:
  ```
  rsync -a ~/hbase-2.6.7/ /mydata/s4u/hbase-2.6.7/
  cd /mydata/s4u/hbase-2.6.7
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- Put the new test at `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestAdaptiveLruSetMaxSizeCap.java`. It uses package `org.apache.hadoop.hbase.io.hfile`, so it can call the package-private `acceptableSize()`, `getOverhead()`, `isEvictionInProgress()` and `getEvictionThread()`.
- It is JUnit 5 like its neighbour: `@Tag(IOTests.TAG) @Tag(MediumTests.TAG)`. The Medium timeout is 6 min (`hbase-common/src/test/java/org/apache/hadoop/hbase/HBaseJupiterExtension.java:85-87`).
- JVM: the surefire default `-Xmx2200m -enableassertions` (`pom.xml:728`, `:739`). The test calls `System.gc()`, so do not add `-XX:+DisableExplicitGC`.

> **A1 (2026-12-08, stage 4; runbook only, B2f/B3f unchanged). Node, copies and build.** Run on node `pc99`
> under the node lock (`/mydata/s4/NODE-LOCK`, owner `jingsong-hbase-s4 o25`); everything under
> `R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-setMaxSize-acceptableSize-run1/`. JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64`,
> exported in every shell), Maven 3.6.3 online, `hadoop` off `PATH`. **No `mvn install` and no full build** (the filed
> commands would overwrite the shared `~/.m2` and the node's build): the source copy is made with
> `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/copy-source.sh pc99:$R/src`, the probe is copied to
> `$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestAdaptiveLruSetMaxSizeCap.java`, and it runs with
> `mvn -B -pl hbase-server test -Dtest=TestAdaptiveLruSetMaxSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> (the other modules resolve as 2.6.7 from `~/.m2`). Script: `harness/unit-run.sh precheck|run`. The surefire fork is
> `-Xmx2200m -Xms1000m`, Parallel GC on JDK 8 (no GC flag in `hbase-surefire.argLine`); the probe prints the JVM
> arguments and collector names (`ENV` line). Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit code.
> The cluster tier uses a copy of the node's built distribution (`cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 $R/cluster/hbase`,
> which has `lib/hbase-mapreduce-2.6.7-tests.jar`, so `hbase pe` is available); `/mydata/s4u` and `/mydata/s4c` are replaced by
> `$R/src` and `$R/cluster` (see A5).

**B2b. Knobs.**

- **Fixed:** `M0 = 64 MiB = 67,108,864` B as the initial `maxSize`; `blockSize = 65,536`.
- **Factors:** defaults from `HBaseConfiguration.create()`: min 0.95, acceptable 0.99, hard 1.2. Use the constructor `LruAdaptiveBlockCache(long, long, boolean, Configuration)` (`:330-348`).
- **Varied:** the argument `M'` of `setMaxSize`, as below. Test A uses a fresh cache per value; `F` is the accounted size after the fill (B2c) and `b` is one block's accounted heap (`LruCachedBlock.heapSize()`).
  - K0: `M' = M0`, no change (control).
  - K1: `M' = ceil(F / 0.99) + 2b`, just above the boundary (`acceptableSize(M') >= F`).
  - K2: `M' = floor(F / 0.99) - 2b`, just below the boundary (`F > acceptableSize(M')`).
  - K3: `M' = 0.5 x M0`.
  - K4: `M' = 0.25 x M0`.
  - K5: `M' = 0.05 x M0`.
  - K6: `M' = 2 x M0` (grow).
- **Why these values:** K1 and K2 bracket the exact comparison at line 443 with a 2-block margin. That margin is far above float rounding: about 8 B at 64 MiB.
- **Eviction thread:** Test A uses `evictionThread=false`, so `runEviction()` calls `evict()` synchronously and line 443 is the only trigger. Test B uses `evictionThread=true` (as in the RegionServer) to time the trigger against the 10 s periodic loop.

**B2c. Workload.**

- **Block item:** a test `Cacheable` named `HeapItem` with a real `byte[65536]` payload. It mirrors `CachedItem` in `TestLruAdaptiveBlockCache.java:880-925`, but holds real memory:
  - `heapSize()` returns `ClassSize.align(ClassSize.ARRAY + 65536) + ClassSize.align(ClassSize.OBJECT + ClassSize.REFERENCE)`;
  - `getBlockType()` returns `BlockType.DATA`;
  - `retain`/`release` use the interface defaults;
  - `getDeserializer()` returns `null` and `serialize` is empty.
- **Keys:** `new BlockCacheKey("f", i * 65536L)`, distinct per block. The test keeps no reference to items after `cacheBlock`.
- **Fill:** insert items until `getCurrentSize() >= 0.94 x M0`. That is about 963 blocks, since `b` is about 65.6 KB and `M0 / b` is about 1023. Check that `stats.getEvictionCount() == 0`.
  - Filling to 0.94 (below `minSize = 0.95 M0`) keeps the eviction thread's periodic `evict()` a no-op in Test B: its `bytesToFree <= 0` (`:756`, `:763-765`).
  - Record `F`, the block count `n` and `b` (computed as `(F - getOverhead()) / n`).
- **Arithmetic:**
  - K3: `0.99 x 32 MiB = 33.2 MB < F` (about 63.1 MB), so the check fires; `bytesToFree = F - 0.95 x 32 MiB`, about 31.2 MB.
  - K2: `F > floor(F/0.99 - 2b) x 0.99`, so it fires.
  - K1: `acceptableSize >= F + 1.98b`, so it does not fire.
- **Post-shrink load (K4):** insert another `2 x M0 / 65536 = 2048` fresh items, checking `getCurrentSize()` after each insert.

**B2d. Observables and instruments.**

- **Cache accessors**, read in-test right before and right after `setMaxSize`:
  - `getCurrentSize()`, which is the operand `size.get()`;
  - `acceptableSize()`, the limit operand;
  - `getMaxSize()`, `getBlockCount()`, `getOverhead()`;
  - `getStats().getEvictionCount()` (eviction runs) and `getStats().getEvictedCount()` (blocks).
- **Real heap**, K4 only: `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`. Read it after `System.gc()` three times with 200 ms sleeps, before and after `setMaxSize`.
- **Timing**, Test B: `System.nanoTime()` at the `setMaxSize` call. Poll `getCurrentSize()` every 5 ms until `<= minSize' + getOverhead() + b`, where `minSize' = floor(0.95 x M')`. Cap the wait at 15 s.
- **Not observable directly:** which code path started the eviction. In Test A only line 443 can, since no thread exists and no insert happens between `setMaxSize` and the reading. In Test B the path is inferred from timing.
- Print every reading as one `LOG.info` line per case, e.g. `CASE K3 F=.. Mp=.. acc=.. sizeAfter=.. evRuns=.. evicted=.. heapBefore=.. heapAfter=..`. Assert the predictions so a failure is explicit.

**B2e. Procedure.**

1. Write `TestAdaptiveLruSetMaxSizeCap.java` with:
   - `@Test caseA()`: loop over K0..K6, each with a fresh `new LruAdaptiveBlockCache(M0, 65536, false, HBaseConfiguration.create())`, fill, record, `setMaxSize(M')`, record. Run the K4 heap measurement and the K4 post-shrink load. Call `shutdown()` on each cache.
   - `@Test caseB()`: 5 trials with `evictionThread=true`. In each trial: new cache; wait until `getEvictionThread().isEnteringRun()`; fill; sleep a random 0–10 s, so the phase against the 10 s loop varies; `setMaxSize(M0/2)`; measure the delay to the target.
     - Then 5 control trials on fresh caches: `M'c = floor(F / 0.97)`, which gives `acceptable = 0.99 F/0.97 > F` (the check does not fire) and `minSize = 0.979 F < F` (the periodic evict will act). Measure the delay until `getCurrentSize() <= floor(0.95 M'c) + overhead + b`.
2. Run it:
   ```
   cd /mydata/s4u/hbase-2.6.7
   mvn -pl hbase-server test -Dtest=TestAdaptiveLruSetMaxSizeCap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false
   ```
3. Collect `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.io.hfile.TestAdaptiveLruSetMaxSizeCap-output.txt` and grep `CASE`.

> **A2 (2026-12-08, stage 4; runbook only, B2f unchanged). The probe as run** (`harness/TestAdaptiveLruSetMaxSizeCap.java`).
> - One class, `@Tag(IOTests) @Tag(MediumTests)`, two ordered tests: `caseA` (Test A) then `caseB` (Test B).
> - **Warm-up arm.** Before K0, `caseA` runs the whole K4 procedure once (tag `W1`: fill, heap reading, `setMaxSize(M0/4)`,
>   heap reading, post-shrink load); its readings are printed and **not banded**. Every heap reading is
>   `System.runFinalization(); System.gc(); sleep 200 ms` three times, then `MemoryMXBean` heap used.
> - **Readings, not assertions.** Each case prints one line (`ROW <K>`, `POST <K>`, `TB <arm><i>`) with every B2d accessor;
>   the frozen bands of A4 are applied by `harness/analyze.py unit` (checked on known-answer inputs before the freeze). The
>   test fails only on an unexpected exception.
> - **Shutdown.** `LruAdaptiveBlockCache.shutdown()` calls `this.evictionThread.shutdown()` without a null check
>   (`LruAdaptiveBlockCache.java:1343`), so it throws `NullPointerException` for a cache built with `evictionThread=false`
>   (all of Test A). The probe calls `clearCache()` and then `shutdown()` inside `try/catch (NullPointerException)` and
>   prints `SHUTDOWN_NPE` (the scheduled statistics pool is shut down before the NPE, so the cache becomes unreachable).
> - `M'` values: K1 `ceil(F/0.99) + 2b`, K2 `floor(F/0.99) - 2b`, K3 `M0/2`, K4 `M0/4`, K5 `(long)(0.05 x M0)` = 3,355,443,
>   K6 `2 x M0`, with `b = (F - getOverhead()) / n`.
> - **Test B phases are fixed, not random:** the sleep between the end of the fill and `setMaxSize` is 0.5, 2.5, 4.5, 6.5,
>   8.5 s in trials 1-5 of each arm (treatment `M0/2`, control `floor(F/0.97)`), so the control's expected delays
>   (about 9.5, 7.5, 5.5, 3.5, 1.5 s minus the fill time) cover the 10-s loop deterministically. Each trial prints its phase
>   since the eviction thread entered `run()`. Each cache is cleared and shut down after its trial.

**B2f. Predictions.** Here `F` is about 0.94 x 64 MiB (about 63.1 MB) and `b` is about 65.6 KB.

| Case | `M'` | Line 443 fires? | `evRuns` after | `sizeAfter` | Notes |
|---|---|---|---|---|---|
| K0 | 64 MiB | no (`F < 0.99 M0`) | 0 | `= F` | |
| K1 | `F/0.99 + 2b` | no | 0 | `= F` | |
| K2 | `F/0.99 - 2b` | yes | 1 | `<= 0.95 M' + overhead + b`, i.e. about `F - 0.04 F` (about 60.6 MB); `>= 0.95 M' - b` | evicted about 38–40 blocks |
| K3 | 32 MiB | yes | 1 | in `[31.88 MB - b, 31.88 MB + overhead + b]` | evicted about 480 blocks |
| K4 | 16 MiB | yes | 1 | about 15.94 MB (same band) | heap used falls by about 47 MB (within ±15 %), and by at least 0.6 x (`F - sizeAfter`) |
| K5 | 3.2 MiB | yes | 1 | about 3.19 MB | |
| K6 | 128 MiB | no | 0 | `= F` | |

- K4 post-shrink load: the maximum `getCurrentSize()` after any insert is `<= acceptableSize(16 MiB) + b` (about 16.68 MB). Every reading taken after an eviction is `<= 0.95 x 16 MiB + overhead + b`. The insert-refusal counter (`stats.failInsert`, visible as `getStats().getFailedInserts()`) stays 0, because sync eviction keeps `size` far below the 1.2 x hard limit.
- Test B, treatment: all 5 delays below 1 s (expected tens of milliseconds).
- Test B, control: delays spread over 0–10 s (mean about 5 s), and at least 3 of 5 exceed 1 s.
- `overhead`: for `M0 = 64 MiB`, the 1229 hash-map entries at about 40–48 B each plus fixed parts come to about 60 KB.

> **A3 (2026-12-08, stage 4; audit, before any reading). Every retained copy, the exact relations, float arithmetic and the
> noise allowances.** Nothing here changes the claim or a filed band; it states what the bands rest on.
> - **Float arithmetic.** `maxSize * acceptableFactor`, `maxSize * minFactor`, `(long)(maxHeapSize * blockCacheSize)`
>   (`HeapMemoryManager.java:396`) and `(long)(heapMax * cachePercentage)` (`MemorySizeUtil.java:327`) are `long x float`
>   products evaluated in float. With `H = 2^31` the cache maxima are therefore `M(0.4) = 858,993,472`, `M(0.3) = 644,245,120`,
>   `M(0.2) = 429,496,736`, `M(0.1) = 214,748,368` (not 858,993,459 / 644,245,094 / 429,496,729 / 214,748,364 as in B3f), and
>   `minS(t) = floor(M(t) x 0.95f)` = 816,043,776 / 612,032,832 / 408,021,888 / 204,010,944. B3f's "Each resize line must
>   report `t x H` exactly (floor)" means these float values. The bands use the same Java expressions (`analyze.py`).
> - **Unit, copies per cached block:** the `byte[65536]` (65,552 B), the `HeapItem`, the `BlockCacheKey`, the `LruCachedBlock`
>   and its `ConcurrentHashMap` node. `asReferencedHeapBlock` returns the same object (`buf.retain()`) for a non-`HFileBlock`
>   (`LruAdaptiveBlockCache.java:467-477`), so there is no second payload copy. `evict()` holds its victims in a local
>   `LruCachedBlockQueue` only while it runs. The test holds no item reference. So the real heap per evicted block equals the
>   accounted `b` within about 0.2 %; the filed ±15 % (about ±7 MB at K4) is the allowance for GC/JVM noise after the forced
>   GCs, taken after the warm-up arm (A2).
> - **Unit, exact source relations (recorded, not banded):** a single eviction frees whole blocks from the single-access bucket
>   until `freed >= bytesToFree = F - minSize'` (`:755-756`, `:839-848`, `:904-912`), so `evicted = ceil((F - minP)/b)` and
>   `sizeAfter = F - evicted x b`, which lies in `(minP - b, minP]`, inside the filed band. `getEvictionCount()` counts every
>   `evict()` call, including one that frees nothing (`stats.evict()` in `finally`, `:860`).
> - **Cluster, copies per cached block:** the on-heap deep clone made at insert (`HFileBlock.deepCloneOnHeap`, `:2214-2218`:
>   one `byte[]` of the block's limit plus `HFileBlock`, `SingleByteBuff`, `HeapByteBuffer`; the `HFileContext` is shared but
>   counted per block in `heapSize()`, `:719-727`), the `LruCachedBlock`, the `BlockCacheKey` and the map node. The pooled
>   direct buffer the block was read into goes back to the pool and is not kept by the cache. Index and bloom blocks are
>   cached the same way and are counted in `blockCacheCount`. With the clients stopped no RPC holds a block, so evicted blocks
>   are garbage at the next full GC. Root index and file info held by open readers are outside the cache and do not change
>   between steps. Allowance for RegionServer idle churn after two forced full GCs: the filed ±15 % of the predicted drop
>   (at least ±30 MB).
> - **Cluster, the 10-s loop.** The eviction thread logs the TRACE `eviction started` line at **every** wake, also with
>   nothing to free (negative `Attempting to free`), because the log comes before the `bytesToFree <= 0` return
>   (`:759-765`). The INFO `BlockCache evicted (MB)` line is printed only at a wake at least 10 s after the previous printed
>   one (`:1055`, `:1111`); a wake by `notifyAll` (line 443) prints none and restarts the 10-s wait. So the eviction started by
>   a resize is the first `eviction started` line after the `Setting block cache heap size` line with a **positive** amount,
>   and one that falls 9.9-10.5 s after the previous `eviction started` line cannot be told from the periodic wake
>   (ambiguous step).
> - **Cluster, JMX staleness.** Hadoop metrics JMX values are cached up to 10 s, so a plateau is read 25 s after the resize
>   line (A5); the TRACE `eviction completed; ... total=` line is the live value (2-decimal MiB, ±5.3 KB) and is recorded.
> - **Cluster, overhead and block allowances.** `OV` = 1 MiB for the cache's fixed `overhead` (about 0.6-0.7 MiB at
>   `M(0.4)`: 15,729 map entries plus fixed parts, `:1201-1206`); one cached data block `BC` = 70,000 B (64 KiB plus one
>   1.05 KB cell, header and object overhead).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| K2–K5: one eviction run, `sizeAfter` within the predicted band | Line 443 triggers and caps the operand at about 0.95 x `M'`: claim supported |
| K0, K1, K6: no eviction, `sizeAfter = F` | The check is exactly `size > 0.99 x M'`: boundary confirmed |
| K1 evicts | Boundary is not `acceptableSize()` as traced (claim about the boundary wrong) |
| K2–K5: `sizeAfter > 0.99 x M' + b` or no eviction run | The resize does not cap usage through this check: **claim refuted** |
| K4 heap drop < 0.6 x (F − sizeAfter) after GC | Accounting is capped but real heap is not freed (references kept elsewhere): claim refuted for real heap; check the test holds no item references |
| K4 post-shrink max > 1.2 x 0.99 x M' | The new maximum does not govern later inserts: claim refuted |
| Test B treatment ≤ 1 s in all trials; control spread 0–10 s | The immediate shrink is due to line 443, not the 10 s loop |
| Test B treatment delays similar to control | Line 443 does not take effect in threaded mode (e.g. `notifyAll` lost); cap holds only through the periodic loop: claim refuted in its "immediate" part |
| Fill evicts (`evRuns > 0` before resize) | Setup wrong (fill exceeded 0.99 x M0): not confirmed, redo with a lower fill |

> **A4 (2026-12-08, stage 4; before any reading). Frozen unit bands and verdict words** (`analyze.py unit`; `b`, `ov`, `F`,
> `minP = floor(M' x 0.95f)`, `accP = floor(M' x 0.99f)` from each `ROW`). Claim-needed bands:
> - **Validity (else Not confirmed):** surefire `Tests run: 2, Failures: 0, Errors: 0`; both `DONE` lines; for every K:
>   no eviction, eviction run or failed insert during the fill, `F` in `[floor(0.94 M0), floor(0.94 M0) + b)`, `F - ov = n x b`.
> - **U-B1 (K0, K1, K6):** `F <= accP`, `evRuns = 0`, `evicted = 0`, `sizeAfter = F`, `getMaxSize() = M'`.
> - **U-B2 (K2-K5):** `F > accP`, `evRuns = 1`, `sizeAfter` in `[minP - b, minP + ov + b]`, `getMaxSize() = M'` (B2f's band
>   for each of K2-K5; K3's "31.88 MB" and K4/K5's "same band" are `minP`). The exact count of A3 is recorded.
> - **U-B4 (K4 heap):** heap drop in `[0.85, 1.15] x (F - sizeAfter)` and `>= 0.6 x (F - sizeAfter)` ("about 47 MB (±15 %)"
>   is `F - sizeAfter`).
> - **U-B5 (K4 post-shrink load):** max size after any insert `<= accP + b`; every reading after an insert that ran an
>   eviction `<= minP + ov + b`; `failIns = 0`; at least one eviction (the load went past the limit).
> - **U-B6 (Test B):** treatment: all 5 fire and reach the target in `< 1000 ms`; control: none fires, all 5 reach the
>   target within 10,500 ms (one 10-s wait plus allowance), and at least 3 of 5 take `> 1000 ms`.
> - **Verdict words.** All bands met → **Confirmed — caps** (B2g rows 1, 2 and the Test B treatment/control row). A B2g
>   refuting row → **Refuted**: K2-K5 with no eviction run or `sizeAfter > accP + b` (does not cap); K1 evicts (boundary);
>   K4 heap drop `< 0.6 x` freed (real heap); post-load max `> 1.2 x accP` (later inserts); at least 3 of 5 treatment delays
>   `> 1 s` (the "immediate" part; effect `caps` if that is the only refuting row, else `does not cap`). Any other band
>   missed → **Partial** (does not settle, tier rule). Setup invalid → **Not confirmed**.

**B2h. Controls.**

- K0 and K6 (no shrink, or growth) and K1 (shrink that keeps `F` under acceptable) separate "a resize happened" from "the check fired".
- Test A has no eviction thread, so line 443 is the only possible trigger between the two readings.
- Test B's control trials (check not fired, periodic loop only) give the timing baseline that line 443 is compared against.
- The heap reading uses repeated `System.gc()` and holds no item references, so garbage and test-held objects do not mask the drop.
- Fresh cache per case: no state carries over.

### B3. Cluster tier

**B3a. Environment and build.**

- One Linux host, at least 6 GB RAM free and 10 GB free local disk at `/mydata/s4c` (check with `df -h /mydata`).
- Build from the copy:
  ```
  cd /mydata/s4u/hbase-2.6.7
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p /mydata/s4c && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/s4c
  export HBASE_HOME=/mydata/s4c/hbase-2.6.7
  ```
- Check `ls $HBASE_HOME/lib | grep -E 'hbase-mapreduce.*tests|hbase-server.*tests'` so that `hbase pe` is available. If it is absent, use the fallback workload in B3c.
- **Mode:** pseudo-distributed on the local filesystem. HMaster, one RegionServer and HQuorumPeer each run in their own JVM; no HDFS.
- **`conf/hbase-env.sh`:**
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_HEAPSIZE=1g
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"
  export HBASE_LOG_DIR=/mydata/s4c/logs
  export HBASE_PID_DIR=/mydata/s4c/pids
  export HBASE_MANAGES_ZK=true
  export HBASE_CLASSPATH=/mydata/s4c/tuner/s4tuner.jar
  ```
  The RegionServer's `-Xmx` comes after `HEAP_SETTINGS` in the java command line (`bin/hbase:870`, `:642`, `:897`), so it wins over `HBASE_HEAPSIZE`.
- **`conf/hbase-site.xml`:**

  | Key | Value | Why |
  |---|---|---|
  | `hbase.cluster.distributed` | `true` | |
  | `hbase.rootdir` | `file:///mydata/s4c/root` | |
  | `hbase.wal.dir` | `file:///mydata/s4c/wal` | |
  | `hbase.tmp.dir` | `/mydata/s4c/tmp` | |
  | `hbase.zookeeper.property.dataDir` | `/mydata/s4c/zk` | |
  | `hbase.unsafe.stream.capability.enforce` | `false` | local filesystem |
  | `hfile.block.cache.policy` | `AdaptiveLRU` | |
  | `hfile.block.cache.size` | `0.4` | the constraint; initial value |
  | `hfile.block.cache.size.min.range` | `0.1` | |
  | `hfile.block.cache.size.max.range` | `0.4` | |
  | `hbase.regionserver.global.memstore.size` | `0.4` | |
  | `hbase.regionserver.global.memstore.size.min.range` | `0.3` | turns tuning on, `HeapMemoryManager.java:159-164` |
  | `hbase.regionserver.global.memstore.size.max.range` | `0.4` | same as above |
  | `hbase.regionserver.heapmemory.tuner.period` | `5000` | |
  | `hbase.regionserver.heapmemory.tuner.class` | `s4.FileTargetTuner` | |
  | `s4.tuner.target.file` | `/mydata/s4c/bc-target` | |

  The limits check: 40 + 40 + 20 (minimum free heap, `HConstants.java:1095`) = 100, not > 100, so `HeapMemoryManager.java:193-196` and `:381` accept every step down from 0.4.
- **Tuner**, `/mydata/s4c/tuner/s4/FileTargetTuner.java`, a deterministic stand-in for the default tuner, following `TestHeapMemoryManager.CustomHeapMemoryTuner`:
  ```java
  package s4;
  import java.nio.file.*; import java.nio.charset.StandardCharsets;
  import org.apache.hadoop.conf.Configuration;
  import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
  import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
  import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
  public class FileTargetTuner implements HeapMemoryTuner {
    private Configuration conf;
    public void setConf(Configuration c) { conf = c; }
    public Configuration getConf() { return conf; }
    public TunerResult tune(TunerContext ctx) {
      try {
        float t = Float.parseFloat(new String(Files.readAllBytes(
          Paths.get(conf.get("s4.tuner.target.file"))), StandardCharsets.UTF_8).trim());
        if (Math.abs(t - ctx.getCurBlockCacheSize()) < 1e-4f) return new TunerResult(false);
        TunerResult r = new TunerResult(true);
        r.setBlockCacheSize(t); r.setMemStoreSize(ctx.getCurMemStoreSize());
        return r;
      } catch (Exception e) { return new TunerResult(false); }
    }
  }
  ```
  Build it with:
  ```
  cd /mydata/s4c/tuner
  javac -cp "$($HBASE_HOME/bin/hbase classpath)" s4/FileTargetTuner.java
  jar cf s4tuner.jar s4/*.class
  ```
  The tuner is loaded through Hadoop `ReflectionUtils` (no-arg constructor plus `setConf`; `HeapMemoryManager.java:38`, `:269-271`). It changes only *when* and *to what* `setMaxSize` is called. The default tuner's decision logic (`DefaultHeapMemoryTuner.java:126-233`, which ignores the first 60 periods and needs flush and eviction statistics) is not under test.
- **Logging:** append to `conf/log4j2.properties`:
  ```
  logger.lruadaptive.name = org.apache.hadoop.hbase.io.hfile.LruAdaptiveBlockCache
  logger.lruadaptive.level = TRACE
  ```
  This shows the `Block cache LRU eviction started; Attempting to free X of total=Y` lines (`:758-761`).
- **Ports:** defaults 2181, 16000, 16010, 16020, 16030. Check them first with `ss -ltn`. If any is taken, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free values.

**B3b. Knobs.**

- **Block-cache fraction** written to `/mydata/s4c/bc-target`, applied online by the tuner within one period (5 s), no restart: 0.4 (start), then 0.3, 0.2, 0.1, then back to 0.4.
- Each step down is more than 4 % (`0.95 M > 0.99 M'` needs `M'/M < 0.9596`), so line 443 fires each time.
- **Positive control** (separate run, restart): `hfile.block.cache.size=0.1` from startup, `bc-target` = `0.1`, so the tuner does nothing. It shows the same workload is bounded by a cache sized 0.1 at construction.
- **Negative control:** in the main run, leave `bc-target` at 0.4 for 3 tuner periods after the fill. The expected result is no resize.

**B3c. Workload.**

- **Load**, about 1.6 GB of HFiles, twice the 0.4 cache (about 0.82 GB):
  ```
  $HBASE_HOME/bin/hbase pe --nomapred --rows=1500000 --valueSize=1000 --presplit=4 sequentialWrite 1
  echo "flush 'TestTable'" | $HBASE_HOME/bin/hbase shell -n
  ```
  Rows are about 1.05 KB as KeyValues, so 1.5 M rows make about 1.6 GB.
- **Fill**, full scan with block caching on (PE default `cacheBlocks=true`, `PerformanceEvaluation.java:764`):
  ```
  $HBASE_HOME/bin/hbase pe --nomapred --rows=1500000 scan 1
  ```
  1.6 GB of 64 KiB data blocks pass through a cache of about 819 MiB, so the cache reaches its acceptable level and stays between 0.95 and 0.99 of the maximum. Duration is a few minutes.
- **Post-shrink load:** the same scan at fraction 0.1.
- **Fallback** if PE is absent: `hbase ltt -write 10:1000:1 -num_keys 1500000 -tn TestTable` to load, then `-read 100:1` to read. The scan can also be done from `hbase shell` with `scan 'TestTable', {CACHE_BLOCKS => true}` piped to `/dev/null`.

**B3d. Observables and instruments.**

- **Accounted cache size** (the operand), from `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`, sampled every 1 s to CSV with a timestamp:
  - `blockCacheSize` (= `getCurrentSize()`, `MetricsRegionServerWrapperImpl.java:267-269`);
  - `blockCacheFreeSize` (= `maxSize - size`, `:272-274`). Their sum is the current `maxSize`.
  - `blockCacheCount`, `blockCacheEvictionCount`.
- `sub=Memory`: `blockCacheSize`, `tunerDoNothingCounter`, `aboveHeapOccupancyLowWaterMarkCounter`.
- **Resize and eviction events**, from the RegionServer log in `/mydata/s4c/logs/hbase-*-regionserver-*.log`:
  - the INFO line `Setting block cache heap size to <bytes>` (`HeapMemoryManager.java:401-402`);
  - the TRACE line `Block cache LRU eviction started; Attempting to free` with its millisecond timestamp;
  - the periodic INFO line `BlockCache evicted (MB):`, which marks the 10 s loop (`:1111-1114`).
- **Real heap**, taken at each plateau after `jcmd <rspid> GC.run`:
  - `jcmd <rspid> GC.heap_info` (heap used);
  - `jcmd <rspid> GC.class_histogram | grep -E 'LruCachedBlock|HFileBlock|\[B '` (the live count of `org.apache.hadoop.hbase.io.hfile.LruCachedBlock` instances, plus the byte-array total).
- `heapMax` from `jmx?qry=java.lang:type=Memory`, `HeapMemoryUsage.max`, used in the predictions.
- `rspid` = `jps | awk '/HRegionServer/{print $1}'`.
- **Not observable directly:** which caller started a given eviction. It is inferred from the time between the resize line and the next eviction-start line, against the 10 s cadence.

**B3e. Procedure.**

1. Prepare directories:
   ```
   mkdir -p /mydata/s4c/{root,wal,tmp,zk,logs,pids}
   echo 0.4 > /mydata/s4c/bc-target
   ```
   Then build the tuner jar (B3a) and start the cluster with `$HBASE_HOME/bin/start-hbase.sh`. `jps` should show HMaster, HRegionServer and HQuorumPeer.
2. Check the RegionServer log:
   - `Allocating BlockCache size=` is about 0.4 x heapMax;
   - `Starting, tuneOn=true`;
   - no `RuntimeException` about the heap configuration.
3. Start the sampler:
   ```
   while true; do date +%s.%N; curl -s '.../jmx?qry=...sub=Server' | grep -E '"blockCache(Size|FreeSize|Count|EvictionCount)"'; sleep 1; done > /mydata/s4c/samples.txt &
   ```
4. Load, then fill (B3c). Stop the clients and idle 30 s, so the periodic loop trims the cache to at most 0.95 x M.
5. Negative control: keep `bc-target` = 0.4 for 15 s (3 periods). Record the plateau. Run `jcmd GC.run`, then `GC.heap_info` and `GC.class_histogram` (plateau P0.4).
6. For t in 0.3, 0.2, 0.1:
   - run `jcmd <rspid> GC.run` first, so heap occupancy is below the 0.95 alarm;
   - `echo $t > /mydata/s4c/bc-target`;
   - wait 15 s;
   - record the resize line, the next eviction-start line and the samples;
   - run `jcmd GC.run`, then `GC.heap_info` and `GC.class_histogram` (plateau Pt).
7. At 0.1, run the scan again (post-shrink load) while sampling at 1 s. Then idle 15 s.
8. `echo 0.4 > bc-target`, wait 15 s (growth: no eviction expected). Optionally scan again to show the cache refills to about 0.95–0.99 x 0.4 heap.
9. Stop: kill the sampler, then:
   ```
   $HBASE_HOME/bin/stop-hbase.sh
   $HBASE_HOME/bin/hbase-daemon.sh stop zookeeper   # if HQuorumPeer remains
   jps                                              # no HMaster, HRegionServer or HQuorumPeer left
   ```
10. Positive control run:
    - `rm -rf /mydata/s4c/{root,wal,zk,tmp}/*`;
    - set `hfile.block.cache.size=0.1` and `bc-target` = 0.1;
    - repeat steps 1–4 and 9; record the plateau after the scan.

> **A5 (2026-12-08, stage 4; runbook only, B3f claim unchanged). Cluster runbook as run** (`harness/cluster-run.sh all`).
> - **Paths:** `$R/cluster/{hbase,conf,data,out,tuner,pids}`, target file `$R/cluster/bc-target`; data
>   (`hbase.rootdir`, `hbase.wal.dir`, `hbase.tmp.dir`, ZooKeeper data dir) under `$R/cluster/data`; logs under
>   `$R/cluster/out/{main,pc}`.
> - **Daemons:** `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost fails, so no `start-hbase.sh`); stop
>   with `hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid; no `jps`
>   (process checks with `ps -eo user,pid,comm | awk '$3=="java"'`); `jcmd` from JDK 8.
> - **hbase-env.sh** as B3a plus `HBASE_OPTS="-XX:+UseG1GC"`: with `HBASE_OPTS` unset, `bin/hbase:158-170` adds
>   `-XX:+UseConcMarkSweepGC` on JDK 8, which conflicts with the RegionServer's `-XX:+UseG1GC`. The RegionServer also gets a
>   GC log (`-Xloggc`, `-XX:+PrintGCDetails`). `HBASE_CLASSPATH` is the tuner jar.
> - **Tuner jar:** `javac -cp "$H/lib/*"` (B3a's `hbase classpath` returns only the shaded client, which lacks
>   `HeapMemoryTuner`).
> - **hbase-site.xml** as B3a plus: `hbase.wal.provider=filesystem` (local FS); `hbase.regionserver.region.split.policy=
>   org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy`, `hbase.regionserver.compaction.enabled=false` and
>   `hbase.hstore.blockingStoreFiles=200`, so no split or compaction changes the HFiles or the cache during the steps.
>   Default ports (free on `pc99`).
> - **log4j2:** B3a's TRACE logger for `LruAdaptiveBlockCache`, plus DEBUG for `HeapMemoryManager` (its `No changes made by
>   HeapMemoryTuner` line is the negative control's tuner evidence).
> - **Sampler:** `harness/jmxread.py --loop 1` (sub=Server `blockCacheSize/FreeSize/Count/EvictionCount`, sub=Memory
>   `tunerDoNothingCounter`, `aboveHeapOccupancyLowWaterMarkCounter`, `java.lang:type=Memory` heap max/used), one line per s.
> - **Sequence:** start; load (`pe --nomapred --rows=1500000 --valueSize=1000 --presplit=4 sequentialWrite 1`), flush; fill
>   (`pe --nomapred --rows=1500000 scan 1`); idle 30 s; negative control 15 s (target 0.4); P0.4 readings; for t in 0.3,
>   0.2, 0.1: `jcmd GC.run`, write t, wait for the resize line, **25 s** (JMX cache, A3), JMX reading, RS log lines since the
>   write, then `GC.run` twice, `GC.heap_info`, `GC.class_histogram` (full file kept; excerpt keeps the `Total` line); at
>   0.1 the same scan, idle 25 s, reading; growth to 0.4, 25 s, reading (the optional growth scan is not run); stop.
> - **Positive control (step 10):** the cluster is restarted on the **same loaded table** (no data wipe, no reload) with
>   `hfile.block.cache.size=0.1` and target 0.1; scan; idle 30 s; readings; stop. Same HFiles, same workload, cap set at
>   construction.

**B3f. Predictions.** Here `H` is `HeapMemoryUsage.max` (about 2,147,483,648 with G1 and `-Xmx2g`), `M(t) = t x H` and `ov` is about 0.7 MiB (the overhead for 0.4 x H / 64 KiB).

| Phase | `maxSize` (sum of size and free) | `blockCacheSize` plateau | Eviction start after the resize line | Heap used after GC (relative) | Live `LruCachedBlock` |
|---|---|---|---|---|---|
| P0.4 (after idle) | 858,993,459 | ≤ 0.95 M = 816.0 MB (+ov), ≥ 0.95 M − 1 block | none from a resize (no resize line) | baseline B0 | ≈ `blockCacheCount` (about 12.4 k) |
| 0.3 | 644,245,094 | ≤ 612.0 MB + ov | ≤ 1 s, and not aligned to the 10 s `BlockCache evicted` cadence; `Attempting to free` ≈ 816.0 − 612.0 = about 204 MB | B0 − about 204 MB (±15 %) | about 9.3 k |
| 0.2 | 429,496,729 | ≤ 408.0 MB + ov | ≤ 1 s; frees about 204 MB | B0 − about 408 MB | about 6.2 k |
| 0.1 | 214,748,364 | ≤ 204.0 MB + ov | ≤ 1 s; frees about 204 MB | B0 − about 612 MB | about 3.1 k |
| 0.1 with scan | 214,748,364 | samples ≤ 0.99 M + a few blocks = about 212.6 MB, never > 1.2 × 0.99 M = 255.1 MB | (cacheBlock path) | — | — |
| back to 0.4 | 858,993,459 | unchanged at once (no eviction); refills to 0.95–0.99 M only if scanned | none | — | — |
| Positive control (static 0.1) | 214,748,364 | after scan+idle ≤ 204.0 MB + ov | — | ≈ B0 − 612 MB | about 3.1 k |

Figures are decimal MB. If `H` differs, rescale by `H / 2^31`. Each resize line must report `t x H` exactly (floor). `blockCacheEvictionCount` rises by about the live-count drop at each step.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Each step: resize line, eviction start within 1 s, plateau ≤ 0.95 M' + ov | Line 443 enforces the new maximum at once: claim supported |
| Heap-after-GC and live `LruCachedBlock` fall by the predicted amounts | Real heap follows the resized limit: claim supported for the actual resource |
| Plateau stays above 0.99 M' + a few blocks for > 15 s after a resize line | The new maximum does not cap usage: **claim refuted** |
| Eviction only at the next `BlockCache evicted` tick (delay 1–10 s, aligned with the 10 s cadence) | The cap holds through the periodic loop but line 443 did not trigger: refutes the "immediate" part; check for `evictionInProgress` at the resize |
| `blockCacheSize` falls but heap after GC does not | Evicted blocks still referenced (RPC refCnt) or accounting is mismatched with real heap: claim refuted for real heap |
| 0.1 with scan: samples > 1.2 × 0.99 M' | The hard limit uses a stale maximum: claim refuted |
| No resize line / `tunerDoNothingCounter` only / `aboveHeapOccupancyLowWaterMarkCounter` rising | Tuner did not act (alarm or misconfiguration): not confirmed; GC and lower the load, then redo |
| Negative control (target 0.4) shows evictions beyond the periodic trim to 0.95 M | Something other than the resize shrinks the cache: controls fail |
| Positive control plateau ≈ the 0.1 step plateau | Same workload binds a cap set at construction to the same level: confirms that the resize level equals the static level |

> **A6 (2026-12-08, stage 4; before any reading). Frozen cluster bands and verdict words** (`analyze.py cluster`; `M(t)`,
> `minS(t)`, `acc(t) = floor(M(t) x 0.99f)` as in A3 from the RegionServer's `HeapMemoryUsage.max = H`; `OV`, `BC` as in A3).
> - **Validity (else Not confirmed):** `H = 2,147,483,648`; `Allocating BlockCache size=819.20 MB`, `Starting, tuneOn=true`,
>   size + free = `M(0.4)`; the fill reached the limit (a sample `>= minS(0.4)` during the fill and blocks evicted by P0.4);
>   every step has a `Setting block cache heap size` line (else the B3g "tuner did not act" row).
> - **Negative control (else controls fail → Not confirmed):** in the 15-s window no resize line, no positive eviction
>   start, at least 2 `No changes made` lines; P0.4 size in `[minS(0.4) - BC, minS(0.4) + OV]`, size + free = `M(0.4)`.
> - **Each step t = 0.3, 0.2, 0.1:** resize line value `= M(t)`; the first positive eviction start `<= 1000 ms` after the
>   resize line; plateau (JMX, 25 s) `<= minS(t) + OV` and size + free `= M(t)`; heap after GC: `B0 - B(t)` within
>   ±15 % of `0.95 x (M(0.4) - M(t))`; live `LruCachedBlock` count: `(L(t)/L(0.4)) / (minS(t)/minS(0.4))` in `[0.95, 1.05]`
>   and within `max(10, 1 %)` of JMX `blockCacheCount`. Timing over the steps: at least 2 unambiguous (A3) steps, all of
>   them `<= 1 s`.
> - **Post-shrink scan at 0.1:** the maximum of the 1-s samples in the scan window and of every `eviction started ...
>   total=` value `<= 1.2 x acc(0.1)` (B1's hard bound), with at least one positive eviction (load past the limit); after
>   25 s idle the size `<= minS(0.1) + OV`. Recorded: the maximum against `acc(0.1) + 16 BC` ("a few blocks"), refusals.
> - **Growth (else controls fail):** one resize line `= M(0.4)`, no positive eviction, size unchanged within `BC`.
> - **Positive control (else controls fail):** `Allocating BlockCache size=204.80 MB`, no resize line, a positive eviction
>   during the scan, plateau `<= minS(0.1) + OV` and within `OV + BC` of the main run's 0.1 plateau after its scan.
>   Recorded only: the positive control's heap after GC against `B0 - 612 MB` (different JVM).
> - **Verdict words.** All met → **Confirmed — caps**. A refuting B3g row → **Refuted**: a plateau above `acc(t) + 16 BC`
>   25 s after a resize (does not cap); an unambiguous step whose eviction starts `> 1 s` after the resize, or no positive
>   eviction after a resize line (the "immediate" part; effect `caps` if that is the only refuting row); heap drop `< 0.6 x`
>   predicted (real heap; does not cap); a scan sample `> 1.2 x acc(0.1)` (hard limit; does not cap). Validity or
>   controls failing → **Not confirmed**. Any other band missed → **Partial**.

**B3h. Controls.**

- The negative control (no change of target) and the growth step (0.1 → 0.4) show that the resize itself, not the workload or time, causes the drop.
- The positive control (static 0.1) shows the expected plateau for a cap known to bind.
- Clients are stopped during each step, so no RPC holds block references and no new blocks arrive.
- `jcmd GC.run` before each reading separates garbage from retained objects.
- The live `LruCachedBlock` count from the class histogram ties the heap drop to cached blocks.
- The 10 s `BlockCache evicted` cadence in the log separates line-443 evictions from periodic ones.
- No bucket cache is configured (`hbase.bucketcache.ioengine` unset, `BlockCacheFactory.java:214-217`), so `blockCacheSize` is the L1 cache alone.

**B4. Risks and cleanup.**

- **Unit tier:**
  - Builds only in `/mydata/s4u` (about 3–5 GB with `~/.m2`). The test JVM uses up to 2.2 GB of heap.
  - Remove the test class after use if the copy is reused.
  - Surefire forks exit at the end. Check `jps` for leftover `surefire` JVMs and kill them if the run is aborted.
- **Cluster tier:**
  - Disk is about 1.6 GB of HFiles, up to about 1.6 GB of WAL/oldWALs, and logs, all under `/mydata/s4c` (budget 6 GB; check with `du -sh /mydata/s4c`). Nothing goes on shared storage.
  - Memory is RegionServer 2 GB + Master 1 GB + ZooKeeper 1 GB + PE client (default heap): keep at least 6 GB free.
  - Ports as in B3a.
  - TRACE logging on one class can grow the log during the scan at 0.1 (insert refusals are logged at TRACE). The run is short, and logs stay under `/mydata/s4c/logs`.
  - At the end: `stop-hbase.sh`; `hbase-daemon.sh stop zookeeper` if needed; kill the sampler loop; `jps` must show no HMaster, HRegionServer, HQuorumPeer or PerformanceEvaluation. Then `rm -rf /mydata/s4c/{root,wal,tmp,zk}`, keeping the logs and samples for the results.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java (heapSize)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruCachedBlock.java (heapSize lines)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruCachedBlockQueue.java (constructor)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/Cacheable.java (default methods)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java (setMaxSize)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/ResizableBlockCache.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryTuner.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (startHeapMemoryManager)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (block cache getters)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (metric names)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsHeapMemoryManagerSource.java (metric names)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java (grep)
hbase-common/src/main/java/org/apache/hadoop/hbase/nio/HBaseReferenceCounted.java (grep)
hbase-common/src/main/resources/hbase-default.xml
hbase-common/src/test/java/org/apache/hadoop/hbase/HBaseJupiterExtension.java (timeouts)
hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveBlockCache.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java (CustomHeapMemoryTuner)
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (grep for options)
hbase-assembly/src/main/assembly/hadoop-three-compat.xml (grep)
bin/hbase
conf/log4j2.properties
pom.xml (surefire settings)
https://issues.apache.org/jira/browse/HBASE-23887 (cited from the source Javadoc; not fetched)

## D. Stage-4 feedback

**2026-12-08, stage 4 (Jingsong's share, node `pc99`, run 1, no run 2).** Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous.md`.
Audit amendments A1–A6 (above, dated 2026-12-08), frozen sha256 `ea0c59dbcf7a0e8dff3f24a654301d75cfb15bdc519f252c35dcac4e6301bc83`.

- **Unit (B2): Confirmed — caps.** K2–K5 each ran one eviction inside `setMaxSize` and left `sizeAfter = F - ceil((F - minP)/b) x b <= minP`
  exactly; K0, K1 (accP 63,244,224 >= F 63,114,016) and K6 evicted nothing; K4 heap after GC fell by 0.9989 x the evicted bytes;
  the 2048-insert post-shrink load stayed <= accP with 0 refusals; Test B treatment 5.1–5.2 ms vs control 1.4–9.5 s (the 10-s wake).
- **Cluster (B3): Confirmed — caps.** Tuner steps 0.4 -> 0.3 -> 0.2 -> 0.1 on a 2 GiB G1 RegionServer: eviction started 0–1 ms after each
  `Setting block cache heap size` line, plateaus <= 0.95 x M' (611.98 / 407.97 / 204.00 MB), heap after GC fell by 0.990–0.998 x
  0.95 x (M(0.4) - M') and live `LruCachedBlock` by the same ratio; a 1.5 M-row scan at 0.1 peaked at 212.7 MB (< 1.2 x acc 255.1 MB);
  negative control and growth evicted nothing; the static-0.1 positive control plateaued 59.6 KB from the shrunk cache.
- **Effect:** caps. **Outcome class:** true positive (estimate positive).
- **For stage 3 (not applied):** B3f's maxima are `long x float` products in float (644,245,120 for 0.3 of 2^31, not 644,245,094);
  the `BlockCache evicted (MB)` INFO line is printed only at a wake >= 10 s after the previous one, and a resize wake restarts the 10-s
  wait (A3). `shutdown()` of a cache with no eviction thread throws NPE (`:1343`; also `LruBlockCache.java:1198`).
