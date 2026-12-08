# hbase.bucketcache.writer.queuelength — verification solution  <!-- file: cases/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BucketCache.java:364`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L364) — `writerQueues.add(new ArrayBlockingQueue<>(writerQLen));` in the constructor `BucketCache(...)` (lines 328-393). This line is not an `if`: it sets the capacity of each writer queue. The check that capacity drives is `bq.offer(re)` and then `if (!successfulAddition)` in `cacheBlockWithWaitInternal`, [`BucketCache.java:617-629`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L617-L629). The file name keeps the method and operand you were given (`BucketCache`, `writerQLen`). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the key caps how many cache blocks can wait in RAM for the BucketCache writer threads. Each waiting entry pins a whole HFile block (about 64 KB by default), so the RAM staging area (`ramCache` plus the writer queues) is capped at `T·(2Q+1)` blocks plus one transient entry per concurrently caching thread. The cap counts blocks, not bytes, so the byte bound depends on block size. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.bucketcache.writer.queuelength`. It is a configuration key, declared as
  `BUCKET_CACHE_WRITER_QUEUE_KEY` in
  [`BlockCacheFactory.java:55`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java#L55).
- **Unit:** a count of `RAMQueueEntry` items (cache blocks) per writer queue. There is one queue per writer thread.
- **Default:** 64, from `DEFAULT_BUCKET_CACHE_WRITER_QUEUE` (`BlockCacheFactory.java:66`). It is read at
  `BlockCacheFactory.java:231` as `c.getInt(BUCKET_CACHE_WRITER_QUEUE_KEY, DEFAULT_BUCKET_CACHE_WRITER_QUEUE)`.
  - The key has **no entry** in `hbase-default.xml`, so the Java constant is the only default.
  - A second constant, `BucketCache.DEFAULT_WRITER_QUEUE_ITEMS = 64` (`BucketCache.java:157`), is used only by tests (for example `TestBucketCache.java:139`). It does not affect runtime.
- **Related key:** `hbase.bucketcache.writer.threads` (`BlockCacheFactory.java:53`, default 3 at `:65`). It sets the number of queues `T`, so the total cap is `T·Q`. It is named here as the secondary source.
- **Validation:** none. A value `<= 0` makes `ArrayBlockingQueue` throw `IllegalArgumentException` in the constructor, and the block cache, and so the RegionServer, fails to start. A very large value preallocates an `Object[Q]` per queue and is otherwise accepted.
- **How it is set:** `hbase-site.xml` on the RegionServer, or `-D` in tests.
  - It is read only when the block cache is created (`HRegionServer.java:696` → `BlockCacheFactory.createBlockCache` → `createBucketCache`, `BlockCacheFactory.java:124, 211-262`).
  - `BucketCache.onConfigurationChange` (`BucketCache.java:953-966`) does not re-read it. A change therefore **needs a RegionServer restart**; `update_config` has no effect.
- **Who reads it:** the RegionServer process. The HMaster reads it only if it carries tables (`HRegionServer.java:690-696`).
- **Precondition:** the key matters only when a BucketCache exists, that is when `hbase.bucketcache.ioengine` (`HConstants.java:1444`, empty by default at `hbase-default.xml:1044`) and `hbase.bucketcache.size` (`HConstants.java:1449`) are set.

**A2. What it caps.**
- **Resource:** RegionServer memory held by blocks that have been handed to the BucketCache but not yet written into its IOEngine.
- **Where that memory lives:** the block's `ByteBuff`.
  - Heap if the block was read with `ByteBuffAllocator.HEAP`, which is the case when `hbase.server.allocator.pool.enabled=false`, for meta blocks, or for small allocations.
  - Pooled off-heap buffers when the RPC ByteBuffAllocator pool is on (`HFileReaderImpl.java:1312-1329` keeps data blocks off the heap with a combined cache).
- **Quantity compared:** the number of entries in one writer queue, `ArrayBlockingQueue.count`, against its capacity `writerQLen`. The comparison happens inside `offer()`.
- **What one entry holds:** each entry is a `RAMQueueEntry` (`BucketCache.java:2113-2135`) that holds the `Cacheable` block. The same entry is also in `ramCache` (`RAMCache`, `BucketCache.java:2360-2400`) until the writer has written it.
- **Byte accounting:** `BucketCache.heapSize` (a `LongAdder`, read by `heapSize()` at `:1967`) adds `cachedItem.heapSize()` for each accepted entry (`:631`) and subtracts it on drain or evict (`:1534`, `:972`).

**A3. Mechanism.**
1. **Queue creation.** Construction ([`BucketCache.java:363-365`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L363-L365)) creates `writerThreadNum` bounded `ArrayBlockingQueue`s of capacity `writerQLen`. `instantiateWriterThreads` (`:452-459`) binds one `WriterThread` to each queue. Threads start at `:381` (non-persistent cache) or after persistence retrieval (`:416`).
2. **Producer path.** Callers are:
   - cache-on-read: `HFileReaderImpl.java:1438`, `:1453`;
   - cache-on-write: `HFileWriterImpl.java:594`;
   - `CombinedBlockCache.cacheBlock`, which routes non-meta blocks to L2.

   These reach `cacheBlockWithWait` (`BucketCache.java:567-583`) and then `cacheBlockWithWaitInternal` (`:589-633`), which does the following:
   - `:600` builds a `RAMQueueEntry`.
   - `:609` calls `ramCache.putIfAbsent`, which retains the block (`:2392-2400`).
   - `:612-613` picks a queue by `(hashCode & 0x7FFFFFFF) % T`.
   - **The check**, [`BucketCache.java:614-629`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L614-L629): `bq.offer(re)` (`:623`), or `bq.offer(re, queueAdditionWaitTime, ms)` (`:617`) when `wait` is true. `wait` is true only if `waitWhenCache && hbase.bucketcache.queue.addition.waittime > 0` (`:557`, default 0 at `:297`). Then `if (!successfulAddition)` (`:625`).
     - **Queue full:** the block is removed from `ramCache` again (`:627`, releasing its reference), `cacheStats.failInsert()` is counted (`:628`, exported as RegionServer metric `blockCacheFailedInsertionCount`, `MetricsRegionServerWrapperImpl.java:335`), and the block is simply **not cached**. Nothing blocks or throws, and the caller continues with its own reference.
     - **Room available:** `blockNumber` and `heapSize` are incremented (`:630-631`).
3. **Consumer path.** `WriterThread.run` (`:1339-1361`) loops on `getRAMQueueEntries` (`:1565-1573`): `receptacle.clear(); receptacle.add(q.take()); q.drainTo(receptacle)`. It then calls `doDrain` (`:1441-1556`), which:
   - writes each entry with `RAMQueueEntry.writeToCache` (`:2148-2199`, one `ioEngine.write(ByteBuff, …)` per block at `:2183`);
   - syncs (`:1506-1519`);
   - calls `putIntoBackingMap` (`:1527`);
   - **only then** removes the entry from `ramCache` (`:1533-1537`).
4. **Bound that results.** A drained batch leaves the queue but stays pinned in `ramCache` and in the thread's local `entries` list while the writer works. Meanwhile producers can refill the queue to `Q`.
   - `take()` frees one slot before `drainTo()`, so a batch is at most `Q+1`.
   - Per writer thread, pinned entries are at most `(Q+1) + Q = 2Q+1`.
   - In total: `ramCache` size ≤ `T·(2Q+1)` plus at most one transient entry per concurrently caching thread, between `putIfAbsent` (`:609`) and the failed-offer removal (`:627`).
   - In steady saturation with slow writers the expected value is about `2Q` per thread.
   - If writers keep up, the queues stay near empty and the cap never binds.
5. **Overshoot and bypass.**
   - **Count, not bytes.** The cap is on block count. One block can be far larger than `hbase.blockcache.minblocksize` or the column-family `BLOCKSIZE` (64 KB default): a single large cell produces one large block. The byte bound is therefore `T·(2Q+1)·max_block_bytes`.
   - **Hidden by eviction.** `evictBlock` / `removeFromRamCache` (`:860`, `:968-975`) can drop an entry from `ramCache` (and from `heapSize`) while its `RAMQueueEntry` is still in a queue or batch. The memory stays pinned by the queue (heap buffers stay reachable) while `heapSize` no longer counts it. The count bound still holds, because it is enforced on the queue and not on `ramCache`.
   - **Cache disabled.** When the cache is not enabled, for example during persistence retrieval or after IO errors, nothing is queued (`:569`, `:591`).
   - **No other way in.** There is no path that puts into `ramCache` without going through the bounded queue.

**A4. Other consumers.**
- The same block buffers are also referenced by the reading RPC or scanner that loaded them. That reference is independent of this cap and is released when the RPC finishes.
- The L1 `LruBlockCache` (meta blocks) and the BucketCache IOEngine itself are capped by `hfile.block.cache.size` and `hbase.bucketcache.size`.
- The `backingMap` / `blocksByHFile` index (heap, about 100+ bytes per cached block).
- The RPC `ByteBuffAllocator` pool, whose size is `hbase.server.allocator.max.buffer.count` (`ByteBuffAllocator.java:184-185`). With the pool enabled, pinned blocks consume pool buffers, and when the pool is empty further reads fall back to heap.
- Memstores, RPC queues and other RegionServer heap users.

**A5. Evidence beyond the source.**
- In-tree tests: `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketWriterThread.java` drives one writer queue manually, with a `MockBucketCache` that does not start writers. It is the pattern used in B2. `TestBucketCache.java:139` uses the default queue length.
- `CHANGES.md:8218`: HBASE-11551 ("BucketCache$WriterThread.run() doesn't handle exceptions correctly", https://issues.apache.org/jira/browse/HBASE-11551). It is background on the writer loop only.
- No external documentation of this key was relied on.

## B. Verification solution

**B1. Claim under test.**
With a BucketCache enabled and its writer threads slower than block producers, the number of blocks pinned in the BucketCache RAM staging area (`ramCache` plus writer queues) stays at most `T·(2Q+1)` plus the number of concurrently caching threads, where `Q = hbase.bucketcache.writer.queuelength` and `T = hbase.bucketcache.writer.threads`. That count, and the memory it retains, scales with `Q`. Any further blocks are rejected (`failedInserts` rises) instead of being held. The claim is wrong if the pinned count exceeds that bound, or if it does not change with `Q` while the writers are saturated.

### B2. Unit tier

**B2a. Environment and build.**
- **Machine:** Linux, JDK 8, Maven ≥ 3.5.
- **Build tree:** copy the tree to local disk first, never into the shared source:
  `rsync -a ~/hbase-2.6.7/ $BASE/src/`, where `$BASE` is a local-disk directory with ≥ 15 GB free, for example `/mydata/<user>-o36`.
- **Test source:** new file `$BASE/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketWriterQueueLengthCap.java`. It must be in the same package so it can reach package-private `writerQueues`, `writerThreads`, `ramCache.delegate`, `startWriterThreads()` and `putIntoBackingMap()`.
  - JUnit 5 (`org.junit.jupiter`), as the neighbouring tests use (the pom bans JUnit 4).
  - Tags `@Tag(IOTests.TAG) @Tag(SmallTests.TAG)`.
- **Build:**
  `cd $BASE/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- **Run:**
  `mvn -pl hbase-server test -Dtest=TestBucketWriterQueueLengthCap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`
- **JVM:** surefire's default `-Xmx2200m` (`pom.xml:728`). On JDK 8 the default direct-memory limit is that same value, which is enough for the 64 MB `offheap` engine used below.

> **A1 (2026-12-08, stage 4 audit; replaces the build and run commands of B2a).** Node `pc99`, JDK 8 `1.8.0_514`,
> Maven 3.6.3 online. Per-case source copy `copy-source.sh pc99:$B/src` with
> `$B=/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen-run1` (not `rsync ~/hbase-2.6.7`).
> **No `mvn install`** (the 2.6.7 artifacts are already in the shared `~/.m2`; a case copy must not overwrite them). The class is
> copied to the path named above and run with
> `mvn -B -pl hbase-server test -Dtest=TestBucketWriterQueueLengthCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
> by `harness/unit-run.sh run` (a `precheck` mode test-compiles only). JUnit 5 with `@TestMethodOrder` and plain loops over the
> values instead of `@ParameterizedTest`. The fork's JVM comes from `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`, no GC flag,
> so Parallel GC on JDK 8); the test logs `java.version`, max heap, collectors and arguments (`ENV` line). The test **records**
> every reading as an `O36|…` line (also written to `$O36_OUT`) and asserts only setup preconditions (cache enabled, writer
> reached the stall point); the frozen bands of A3 are evaluated by `harness/analyze.py`, which was checked on known-answer
> inputs before any reading (`run1/analyze-selftest.txt`). Surefire counts are read from the report, not Maven's exit code.

**B2b. Knobs.**
- `Q` (the `writerQLen` constructor argument, the same value `BlockCacheFactory` passes from the key): {1, 16, 64 (default), 1024}.
  - These span degenerate, small, default and large.
  - 1024 keeps the stalled case within 64 MB of engine (2·1024 blocks × 9 KB bucket ≈ 18 MB).
  - Control value: `Q = N+1`, larger than the number of offers.
- `T` (`writerThreadNum`): {1, 3 (default)}.
- `Q` and `T` are set as constructor arguments, the same path `BlockCacheFactory.java:258-260` uses at runtime. Optionally, one test also builds the cache through `BlockCacheFactory.createBlockCache(conf)` with `conf.setInt("hbase.bucketcache.writer.queuelength", Q)`, `hbase.bucketcache.ioengine=offheap`, `hbase.bucketcache.size=64`, and asserts `((BucketCache)((CombinedBlockCache)bc).getSecondLevelCache()).writerQueues.get(0).remainingCapacity() == Q`, to show the key reaches the queue.

**B2c. Workload.**
- **Blocks:** `CacheTestUtils.generateHFileBlocks(8192, 8)` makes 8 heap `HFileBlock`s. Their serialized length is 8192+13, which fits the 9 KB bucket.
- **Keys:** blocks are offered under distinct keys `new BlockCacheKey("f"+i, 0)` through `bc.cacheBlock(key, block)`, which is non-waiting.
- **Part 1 (writers never start):** subclass `NoWriterCache`, whose `startWriterThreads()` is a no-op, as `TestBucketWriterThread.MockBucketCache` does.
  - Offer `N = 4·T·Q + 100` blocks.
  - Arithmetic: `N` is well above `T·Q`, and with the hash spread every queue receives far more than `Q` offers. The per-queue assertion below catches the unlikely case where one does not.
- **Part 2 (writer stalled mid-drain), `T=1`:** subclass `StalledCache`.
  - Its `startWriterThreads()` runs only when a field `allowStart` is true. The field must have no initializer, so it is false during `super()`.
  - Its `putIntoBackingMap` counts down a latch `entered`, then waits on a latch `gate` before calling `super`.
  - Steps:
    1. Offer `Q` blocks while the writer is not started.
    2. Set `allowStart=true` and call `startWriterThreads()`. The writer `take()`s 1 and `drainTo`s `Q-1`, writes all `Q`, then blocks in `putIntoBackingMap` with all `Q` still in `ramCache`.
    3. Offer `3Q` more.
- **Part 3 (concurrent race), `T=3`, `Q=64`, `StalledCache`:**
  - 8 producer threads offer continuously for 5 s.
  - The gate is closed from the start, and writers start after 100 ms.
  - A sampler thread records `ramCache.delegate.size()` every 1 ms.
- **Part 4 (retained heap), Part 1 setup with `T=3`, `Q ∈ {16, 1024}`:**
  - Generate a **fresh** 8 KB block for each offer, offer it, and drop the test's reference.
  - Afterwards, `System.gc()` ×3 and read `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()` against a baseline taken right after construction.
  - `N = 4·3·1024+100 = 12,388` blocks → about 100 MB generated in total, which is fine in a 2.2 GB heap.

**B2d. Observables and instruments.** All are read directly in the test, after each phase:
- per-queue `bc.writerQueues.get(i).size()`, plus their sum;
- `bc.ramCache.delegate.size()` (pinned entries);
- `bc.heapSize()` (accounted bytes);
- `bc.getStats().getFailedInserts()`;
- `bc.getBlockCount()`;
- for Part 2 after the gate opens, `bc.getBackingMap().size()`;
- Part 3: the maximum of the sampled `ramCache` size;
- Part 4: the heap-used delta.

Not observable directly: the writer's local batch list. It is inferred as `ramCache.size − Σ queue sizes`.

**B2e. Procedure.**
1. Build as in B2a.
2. Write the test class with the following essentials (imports as in `TestBucketWriterThread`):
   ```java
   static final int BLK = 8192; static final long CAP = 64L << 20;
   static class NoWriterCache extends BucketCache {
     NoWriterCache(int t, int q) throws IOException {
       super("offheap", CAP, BLK, null, t, q, null, 60_000, HBaseConfiguration.create()); }
     @Override protected void startWriterThreads() { }
   }
   static class StalledCache extends BucketCache {
     volatile boolean allowStart;                 // no initializer
     volatile CountDownLatch gate, entered;
     StalledCache(int t, int q) throws IOException {
       super("offheap", CAP, BLK, null, t, q, null, 60_000, HBaseConfiguration.create()); }
     @Override protected void startWriterThreads() { if (allowStart) super.startWriterThreads(); }
     @Override protected void putIntoBackingMap(BlockCacheKey k, BucketEntry e) {
       entered.countDown();
       try { gate.await(); } catch (InterruptedException ie) { Thread.currentThread().interrupt(); }
       super.putIntoBackingMap(k, e);
     }
   }
   ```
   - **Part 1** is a `@ParameterizedTest` over `(T, Q)`:
     1. construct;
     2. `waitForCacheInitialization(10000)`;
     3. offer `N`;
     4. assert and log the observables;
     5. `shutdown()`.
   - **Part 2**, for `Q ∈ {16, 64, 1024}`:
     1. construct `StalledCache(1, Q)`;
     2. set `gate = new CountDownLatch(1)` and `entered = new CountDownLatch(1)`;
     3. offer `Q`;
     4. `allowStart = true; startWriterThreads();`
     5. `entered.await(10, SECONDS)`;
     6. record;
     7. offer `3Q`;
     8. record;
     9. `gate.countDown()`;
     10. poll until `ramCache` is empty (≤ 10 s);
     11. record;
     12. `shutdown()` in `finally`, after `gate.countDown()`.
   - **Part 3:** as described in B2c; in `finally`, `gate.countDown()` and then `shutdown()`.
   - **Part 4:** as described in B2c.
3. Run the test as in B2a and keep `hbase-server/target/surefire-reports/*TestBucketWriterQueueLengthCap*`.
4. Remove `$BASE/src` when done (see B4).

> **A2 (2026-12-08, stage 4 audit; procedure details of B2b-B2e, predictions unchanged except as A3 states).**
> - **U0 (the optional wiring check of B2b) is run:** `BlockCacheFactory.createBlockCache(conf)` with `hbase.bucketcache.ioengine=offheap`,
>   `hbase.bucketcache.size=64` and `hbase.bucketcache.writer.queuelength` = 16 / unset / 1024; record the number of writer queues
>   and each queue's `remainingCapacity()`.
> - **Part 1 control:** `T=1`, `N = 4·64+100 = 356` offers, `Q = N+1 = 357`. Part 1 arms offer the 8 generated blocks in rotation under
>   keys `"f"+i`. The per-queue split of the keys was computed from `BlockCacheKey.hashCode()` (`BlockCacheKey.java:125-127`) before the
>   run: every queue receives ≥ 4Q+33 offers for T=3 (e.g. 4,130/4,129/4,129 at Q=1024), so each queue can reach Q.
> - **Part 2:** a `prestart` record after the first Q offers (recorded only), then the records of B2e.
> - **Part 3:** `entered` has count T (3); writers start 100 ms after the 8 producers (keys `"p<id>_<n>"`); the sampler also records the
>   largest sum of queue sizes (recorded only).
> - **Part 4 instrument (replaces `getHeapMemoryUsage().getUsed()` after `System.gc()`×3):** that reading counts TLABs/eden the
>   reading thread holds (lessons of orders 16 and 26). Each reading is instead the live-object class histogram of the
>   `com.sun.management:type=DiagnosticCommand` MBean (`gcClassHistogram`, a full GC first), after `System.runFinalization()` +
>   `System.gc()` twice: its `Total` bytes and the instance counts of `BucketCache$RAMQueueEntry` and `HFileBlock`. Arms in order:
>   a **discarded warm-up arm** (Q=16), then Q=16, then Q=1024 (`T=3`, `N = 12Q+100`). Before each arm the test waits 2 s (the previous
>   cache's non-persistent `shutdown()` does not wait for its cleanup thread, `BucketCache.java:1846-1866, 1933-1944`); the baseline is
>   taken after construction and `waitForCacheInitialization`; the offers are made in a separate method that drops each fresh block.

**B2f. Predictions.** `H` = 65,536 + per-block overhead, the value of `block.heapSize()` for the generated block; read it once and use it.

| Part | Setting | Queue sizes | ramCache | failedInserts | heapSize |
|---|---|---|---|---|---|
| 1 | T=1, Q=1/16/64/1024 | each exactly Q | T·Q = 1/16/64/1024 | N − T·Q | T·Q·H |
| 1 | T=3, Q=1/16/64/1024 | each exactly Q | 3/48/192/3072 | N − 3Q | 3Q·H |
| 1 | control Q=N+1 (T=1) | N | N | 0 | N·H |
| 2 | after the writer stalls with the first batch | 0 | Q | 0 | Q·H |
| 2 | after +3Q offers | Q | 2Q (32/128/2048) | 2Q | 2Q·H |
| 2 | after the gate opens | 0 | 0 | 2Q | 0; backingMap = 2Q |
| 3 | T=3, Q=64, 8 producers | — | max sample ≤ 3·129 + 8 = 395, and ≥ 3·65 = 195 at saturation | > 0 | — |
| 4 | T=3, Q=16 vs 1024 | — | 48 vs 3072 | — | heap delta ≈ 0.4 MB vs ≈ 25 MB (± 5 MB GC noise) |

The claim is wrong if any `ramCache` size exceeds `T·(2Q+1)` plus the number of producers, if a queue size exceeds `Q`, or if `ramCache` keeps growing with offers while `failedInserts` stays 0 for `Q < N`.

> **A3 (2026-12-08, stage 4 audit; corrects and freezes the B2f predictions).**
> - **H** is the `heapSize()` of the generated **8,192-byte** block, read once by the test (the `U1|H=` line). The "65,536 + per-block
>   overhead" above is a slip: B2c generates 8 KB blocks, and the Part 4 row already uses 8 KB.
> - **Retained copies counted from source (Part 4).** Per accepted offer: the `RAMQueueEntry` (`BucketCache.java:600`); the
>   `ramCache` map node (`:609`, `RAMCache.putIfAbsent` only calls `retain()`, `:2392-2400`, no copy of the data); the queue slot
>   (the queue's array is allocated at construction, before the baseline); the `BlockCacheKey` and its `"g<i>"` string; the
>   `HFileBlock` with its `SingleByteBuff`, `HeapByteBuffer`, `RefCnt` and `HFileContext`; and the 8,192-byte array (8,208 B with its
>   header). `writeToCache` is never reached (no writer). A rejected offer is removed again (`:625-628`) and is garbage. So each retained
>   entry is in **[8,208, 10,240] B**. Noise allowance **±2 MiB**: the histogram counts live objects exactly; the allowance covers
>   objects JUnit, surefire and logging create between the two histograms and the last fresh block an interpreter frame may keep.
> - **Bucket capacity for Part 2 (source):** 64 MiB / (4 × 525,312 B) = 31 buckets (`BucketAllocator.java:295-347`); an 8,205-B
>   serialized block takes a 9,216-B item, 228 per bucket, so 2Q = 2,048 items need 9 buckets, available from the 17 completely free
>   buckets of the largest size (`:208-240`, `:472-478`); 18.9 MB used < 0.95 × 64 MiB, so no `freeSpace`.
> - **Frozen bands** (integer counters exact; evaluated by `harness/analyze.py unit`):
>   - U0: 3 queues, each `remainingCapacity` = 16 / 64 (unset) / 1024.
>   - Part 1, every arm (T ∈ {1, 3}, Q ∈ {1, 16, 64, 1024}, N = 4TQ+100): each queue size = Q; ramCache = T·Q; failedInserts = N − T·Q;
>     heapSize = T·Q·H. Control (T=1, Q=357, N=356): queue 356, ramCache 356, failedInserts 0, heapSize 356·H.
>   - Part 2 (Q ∈ {16, 64, 1024}): `entered` fired; stalled (Σqueue, ramCache, failedInserts, heapSize) = (0, Q, 0, Q·H); after +3Q
>     = (Q, 2Q, 2Q, 2Q·H); after the gate opens ramCache 0, failedInserts 2Q, heapSize 0, backingMap 2Q.
>   - Part 3: 195 ≤ max sampled ramCache ≤ 395; failedInserts > 0.
>   - Part 4 (Q16, Q1024; warm-up arm discarded): live `RAMQueueEntry` = 3Q; ramCache = 3Q; failedInserts = N − 3Q;
>     ΔTotal ∈ [3Q·8,208 − 2 MiB, 3Q·10,240 + 2 MiB] = **[−1,703,168, 2,588,672] B** at Q=16 and **[23,117,824, 33,554,432] B** at Q=1024.
>   - Recorded only: `blockCount`, Part 2 `prestart`, Part 3 `maxQsum`/final state, Part 4 `HFileBlock` counts and baselines, the `ENV` line.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Queue sizes = Q, ramCache = T·Q, failedInserts = N − T·Q (Part 1), and values scale with Q | The cap works as traced: the count is limited by `writerQLen` and the excess is rejected |
| Control Q = N+1 gives ramCache = N, failedInserts = 0 | Nothing else in the path caps the count. The queue length is the binding limit |
| Part 2 reaches 2Q (not Q) | Confirms the in-flight batch doubles the bound. The cap is `2Q+1` per thread, not `Q` |
| Part 3 max ≤ 395 | Bound holds under concurrency |
| Any ramCache > T·(2Q+1)+producers, or a queue > Q | **Claim refuted.** Something bypasses the queue cap |
| ramCache unchanged across Q values while failedInserts > 0 | **Claim refuted.** Another limit binds, not `writerQLen` |
| Part 4 heap delta does not scale (for example ≈ equal for Q=16 and Q=1024) | `heapSize` accounting does not reflect real retention. Check whether the blocks were dropped by the test, and repeat with a heap histogram (`jcmd <surefire pid> GC.class_histogram`) |
| Part 2 `entered` never fires | Writer did not start or the cache is not enabled. Not a result; fix the setup |

> **A4 (2026-12-08, stage 4 audit; verdict words for B2g, rows unchanged).** **Confirmed — caps:** every A3 band met.
> **Refuted:** a ramCache above T·(2Q+1) (Part 3: above 395), a queue above Q, ramCache growing with offers while failedInserts
> stays 0 for Q < N, or ramCache equal at Q=16 and Q=1024 with failedInserts > 0. **Partial:** the direction holds (counts capped and
> following Q, failedInserts > 0) but an A3 band is missed (for example the Part 4 heap delta; B2g's "repeat with a heap histogram"
> is already the A2 instrument). **Not confirmed:** failedInserts 0 everywhere (limit never reached). **Invalid:** the cache is not
> enabled, `entered` never fires, or a part is missing (B2g's last row).

**B2h. Controls.**
- `Q = N+1` shows the count follows the knob and not something else.
- `T` = 1 vs 3 shows the bound scales with the thread count as `T·Q`.
- Part 2 separates queue from batch by direct counting.
- Distinct keys rule out the `putIfAbsent` duplicate short-circuit at `:609`.
- The `Cacheable` is a real `HFileBlock`, so `heapSize()` is meaningful.
- `getFailedInserts()` confirms that rejection, not a silent drop elsewhere, explains the difference.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 12 GB free RAM, ≥ 4 cores, JDK 8, and ≥ 25 GB free on a local disk at `$BASE`.
- **Layout:** pseudo-distributed on the local filesystem. HBase-managed ZooKeeper, HMaster and one RegionServer run as separate JVMs, so the RegionServer can be measured alone.
- **Build** (from the B2a copy, or a fresh `rsync` to `$BASE/src`):
  ```
  cd $BASE/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $BASE   # the non-client *-bin tarball
  export HBASE_HOME=$BASE/hbase-2.6.7
  mkdir -p $BASE/data/{hbase,tmp,zk} $BASE/logs $BASE/pids $BASE/byteman
  ```
- **Slow-writer injector.** This is the only way found to make the writers slower than producers deterministically without changing HBase code. It uses Byteman, a JVM agent from Maven Central, attached to the RegionServer only.
  ```
  BM_VER=4.0.23   # any 4.0.x present on Maven Central
  curl -fSL -o $BASE/byteman/byteman.jar \
    https://repo1.maven.org/maven2/org/jboss/byteman/byteman/$BM_VER/byteman-$BM_VER.jar
  cat > $BASE/byteman/slow-writer.btm <<'EOF'
  RULE slow BucketCache offheap write
  CLASS org.apache.hadoop.hbase.io.hfile.bucket.ByteBufferIOEngine
  METHOD write(org.apache.hadoop.hbase.nio.ByteBuff, long)
  AT ENTRY
  IF true
  DO Thread.sleep(50L)
  ENDRULE
  EOF
  ```
  - `writeToCache` calls this overload once per block (`BucketCache.java:2183`), so each writer thread manages about 20 blocks/s and 3 threads about 60 blocks/s.
- **`$HBASE_HOME/conf/hbase-env.sh`** (append):
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_LOG_DIR=$BASE/logs HBASE_PID_DIR=$BASE/pids HBASE_MANAGES_ZK=true
  export HBASE_HEAPSIZE=1G
  export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:MaxDirectMemorySize=3g -XX:+UseG1GC \
    -javaagent:$BASE/byteman/byteman.jar=script:$BASE/byteman/slow-writer.btm \
    -Dorg.jboss.byteman.verbose=true"
  ```
  - The RegionServer gets 4 GB heap, enough for the Q=4096 prediction (about 1.6 GB pinned) plus memstores.
  - It gets 3 GB direct, enough for the 2 GB offheap engine.
  - For control C1, the `-javaagent …` and `-Dorg.jboss.byteman…` parts are removed.
- **`$HBASE_HOME/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$BASE/data/hbase`
  - `hbase.tmp.dir=$BASE/data/tmp`
  - `hbase.zookeeper.property.dataDir=$BASE/data/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.bucketcache.ioengine=offheap`
  - `hbase.bucketcache.size=2048` (MB)
  - `hbase.bucketcache.writer.threads=3`
  - `hbase.bucketcache.writer.queuelength=<Q>`
  - `hbase.server.allocator.pool.enabled=false`, so data blocks are on heap and pinned memory shows in heap measurements
  - `hbase.rs.cacheblocksonwrite=false`
  - `hbase.rs.prefetchblocksonopen=false`
  - `hbase.regionserver.handler.count=30`
  - Default ports: ZooKeeper 2181, master 16000/16010, RegionServer 16020/16030. Check with `ss -ltn`. If any port is taken, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free ones, and use those below.

> **A5 (2026-12-08, stage 4 audit; replaces the build, the hbase-env.sh edits and `start-hbase.sh` of B3a).** No build: the
> node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (2026-12-07, `-Dhadoop.profile=3.0`) is copied to
> `$B/cluster/hbase` (environment.md §4). `harness/cluster-run.sh` writes `$B/cluster/conf/hbase-site.xml` with exactly the B3a
> properties (`hbase.rootdir=file://$B/cluster/data/hbase` etc.) and exports, instead of editing `hbase-env.sh`:
> `HBASE_CONF_DIR`, `HBASE_LOG_DIR=<run dir>/logs`, `HBASE_PID_DIR`, `HBASE_MANAGES_ZK=true`, `HBASE_HEAPSIZE=1G`,
> **`HBASE_OPTS=-Djava.net.preferIPv4Stack=true`** (non-empty, because `bin/hbase:158-170` adds `-XX:+UseConcMarkSweepGC` on JDK 8
> when `HBASE_OPTS` is empty, which conflicts with the RegionServer's `-XX:+UseG1GC`), and
> `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:MaxDirectMemorySize=3g -XX:+UseG1GC -Xloggc:<run dir>/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"`
> plus, with the agent on, `-javaagent:$B/cluster/byteman/byteman.jar=script:$B/cluster/byteman/slow-writer.btm -Dorg.jboss.byteman.verbose=true`
> (the later `-Xmx4g` overrides `HBASE_HEAPSIZE`). Daemons are started with `hbase-daemon.sh start zookeeper|master|regionserver` and
> stopped with `hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid (ssh to localhost
> fails on these nodes, so `start-hbase.sh` cannot start a pseudo-distributed cluster). `jps` is replaced by the pid files and
> `ps`; `jcmd` is JDK 8's (`/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd`). Byteman 4.0.23 from Maven Central; the rule was parsed
> and type-checked against the distribution's jars (`org.jboss.byteman.check.TestScript`) and an instrument check (throw-away start,
> Q=8, agent on, no table) showed the `writerQLen=8` log line, Byteman's `inserting trigger into …ByteBufferIOEngine.write(…ByteBuff,long)`,
> `MaxHeapSize=4294967296`, `UseG1GC` and the `/conf` values, before the freeze (`run1/cluster/instcheck/`). Default ports
> 2181/16000/16010/16020/16030 were free.

**B3b. Knobs.**
- `hbase.bucketcache.writer.queuelength` = 16, 64 (default), 1024, 4096.
  - These cover below default, default and large.
  - At 4096, about 1.6 GB is pinned, still within the 4 GB heap. Larger values would OOM the RegionServer, which would be a different experiment.
- `T` stays at 3.
- Each value is set in `hbase-site.xml`, followed by a RegionServer restart (`hbase-daemon.sh restart regionserver`). The key is not reloadable online (A1). The restart also empties the non-persistent bucket cache, so every run starts cold.
- Second knob, as control: Byteman agent on or off.

**B3c. Workload.**
- **Load once** with the agent off (not needed during load, since cache-on-write is off):
  ```
  $HBASE_HOME/bin/hbase pe --nomapred --presplit=10 --valueSize=1000 --rows=400000 \
     --writeToWAL=false --blockSize=65536 sequentialWrite 10
  echo "flush 'TestTable'" | $HBASE_HOME/bin/hbase shell -n
  ```
  - 10 clients × 400,000 rows × about 1.1 KB is about 4.4 GB of HFiles, or about 67,000 data blocks of 64 KB.
  - Q=4096 needs 3·(2·4096+1) = 24,579 distinct uncached blocks to saturate, below 67,000, so the limit is reachable.
  - `--writeToWAL=false` plus the flush keeps disk at about 5 GB.
- **Read pressure per Q**, for 180 s:
  ```
  timeout 180 bash -c 'while true; do $HBASE_HOME/bin/hbase pe --nomapred --rows=400000 scan 10; done'
  ```
  - 10 concurrent scans read from the page cache and local disk. Each block miss calls `cacheBlock` (`HFileReaderImpl.java:1453`).
  - The expected producer rate is about 1,000 blocks/s or more, far above the 60 blocks/s the writers drain. So the queues fill within about 30 s even at Q=4096. At 60 blocks/s, at most about 11,000 blocks become cached in 180 s, leaving most blocks still misses.
  - The bucket cache (2 GB, about 97 KB buckets for these blocks, so about 20,000 blocks) does not fill. That keeps `freeSpace` out of the picture.

**B3d. Observables and instruments.** `RS_PID=$(jps | awk '/HRegionServer/{print $1}')`.
- **Pinned entries, primary.** Every 15 s during the window:
  `jcmd $RS_PID GC.class_histogram | grep -E 'BucketCache\$RAMQueueEntry$|io\.hfile\.HFileBlock$|^Total'`.
  - The instance count of `BucketCache$RAMQueueEntry` is the number of live pinned entries. Rejected ones are garbage and disappear in the forced full GC.
  - `Total` bytes is the live heap.
  - Each sample forces a full GC, about 1 s pause; that is accepted.
- **Live heap.** The histogram `Total`, compared with the same Q run with the agent off (control C1).
- **JMX**, every 15 s:
  `curl -s "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" | grep -E '"blockCacheFailedInsertionCount"|"l2CacheCount"|"blockCacheCount"'`.
- **Confirmation in logs:**
  - `$BASE/logs/*regionserver*.log` must contain `Started bucket cache; ioengine=offheap … writerThreadNum=3, writerQLen=<Q>` (`BucketCache.java:389-393`).
  - The `.out` file must show Byteman's rule-injection line.
- **Not directly observable:** queue vs batch split (only their sum, via the instance count); off-heap engine contents (not needed).

**B3e. Procedure.**
1. Build, unpack and configure (B3a). Write `hbase.bucketcache.writer.queuelength=64` and remove the agent from `HBASE_REGIONSERVER_OPTS`.
2. Start: `$HBASE_HOME/bin/start-hbase.sh`, then `jps` should show `HQuorumPeer`, `HMaster` and `HRegionServer`.
3. Load (B3c). Then `du -sh $BASE/data/hbase` should be about 4–5 GB.
4. For each `Q` in 16, 64, 1024, 4096, and for each agent setting (on, then off as control C1):
   1. Edit `hbase-site.xml` and `hbase-env.sh`.
   2. Run `$HBASE_HOME/bin/hbase-daemon.sh restart regionserver`.
   3. Wait until regions are online: `echo "status 'simple'" | hbase shell -n` shows 1 live server with about 12 regions.
   4. Check the `writerQLen=<Q>` log line and, if the agent is on, the Byteman line.
   5. Record one baseline histogram and JMX reading.
   6. Start the 180 s scan loop in the background.
   7. Sample every 15 s with `jcmd` and `curl` (12 samples).
   8. After the loop ends, sample once more.
5. **Positive check that the slow-down binds**, Q=64 with the agent on: within 30 s, `blockCacheFailedInsertionCount` must be rising.
6. Stop: `$HBASE_HOME/bin/stop-hbase.sh`. Then `jps` must show no HBase process. If one remains, use `hbase-daemon.sh stop regionserver|master|zookeeper` and, as a last resort, `kill <pid>`.
7. Clean up (B4).

> **A6 (2026-12-08, stage 4 audit; workload and procedure details of B3c-B3e, predictions unchanged).**
> - **Load:** the B3c command plus `--splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy` (one region per
>   presplit range throughout); after `flush`, `major_compact 'TestTable'`, then wait until the RegionServer's
>   `compactionQueueLength` is 0 and exactly 10 HFiles are on disk, three readings 10 s apart, so every run reads the same file set.
> - **Restart per run:** a full restart (ZooKeeper, master, RegionServer) from the same data instead of `restart regionserver`;
>   ready when the master log shows `Master has completed initialization` and the RegionServer's `regionCount` is 12 (10 + `hbase:meta`
>   + `hbase:namespace`), then 30 s settle. The non-persistent bucket cache starts empty in every run.
> - **Runs, in this order:** A64, A16, A1024, A4096 (agent on, Q = 64, 16, 1024, 4096), then C1-16, C1-64, C1-1024, C1-4096 (agent off).
> - **Samples:** S0 before the scan loop; S1-S12 at 15 s marks from the loop start (a late sample keeps its own time); S13 after the
>   loop ends. Each sample: `jcmd <RS pid> GC.class_histogram` (full GC; rows `BucketCache$RAMQueueEntry`, `HFileBlock`, `[B`, `Total`;
>   full histogram kept gzipped) and the RegionServer `/jmx` `Server` bean (`blockCacheFailedInsertionCount`, `blockCacheCount`,
>   `l2CacheCount`, `l2CacheHitCount`, `l2CacheMissCount`, `blockCacheSize`). The scan loop runs under `setsid timeout 180`; a PE JVM
>   left after it is killed before S13.
> - **Checks per run:** the `Started bucket cache … writerThreadNum=3, writerQLen=<Q>` log line; Byteman lines in the RegionServer
>   `.out`; `VM.flags`; the effective `/conf` values.

**B3f. Predictions.** Agent on, `T=3`, about 66 KB per block (`HFileBlock.heapSize` for a block of about 65.1 KB plus overhead), 10 producers. The steady-state value is the median of the samples from 60–180 s.

| Q | Bound T·(2Q+1)+10 | Expected steady RAMQueueEntry | Minimum at saturation (T·Q) | Extra live heap vs C1 | failedInsertionCount |
|---|---|---|---|---|---|
| 16 | 109 | ≈ 96 | 48 | ≈ 6 MB | rising |
| 64 | 397 | ≈ 384 | 192 | ≈ 25 MB | rising |
| 1024 | 6,157 | ≈ 6,144 | 3,072 | ≈ 400 MB | rising |
| 4096 | 24,589 | ≈ 24,576 | 12,288 | ≈ 1.6 GB | rising |

- **Relation:** the steady count is between `T·Q` and `T·(2Q+1)+10` for every Q, and the extra live heap is about count × 66 KB. Both grow roughly linearly with Q, about 256× from Q=16 to Q=4096.
- **Agent off (C1):** the count stays ≪ `T·Q` for Q ≥ 64 (expected ≤ tens), and `failedInsertionCount` grows slowly or not at all.
- **The claim is wrong if:**
  - any sample exceeds the bound column, or
  - the agent-on counts do not grow with Q, for example Q=4096 at about the same count as Q=64, while `failedInsertionCount` rises.

> **A7 (2026-12-08, stage 4 audit; corrects the transient term of the bound, counts retained copies).**
> - **Transient term.** `cacheBlock` runs in RegionServer RPC handler threads, not in the 10 client threads, and `hbase:meta`'s DATA
>   blocks also go to L2 (`CombinedBlockCache.java:71-79`). At most one transient `RAMQueueEntry` per handler (`BucketCache.java:609-627`),
>   so **P = 30 + 20 + 3 = 53** (`hbase.regionserver.handler.count`, metahandler and replication handler defaults,
>   `HConstants.java:1154-1172`). The bound column becomes **T·(2Q+1)+53 = 152 / 440 / 6,200 / 24,632** for Q = 16 / 64 / 1024 / 4096.
> - **Retained bytes per pinned entry (source).** With `hbase.server.allocator.pool.enabled=false` the allocator is the heap one, and a
>   data block is read into one array of `onDiskSizeWithHeader + hdrSize` (`HFileBlock.java:1699-1700, 1805`); `unpack` returns the same
>   block without compression; `getBlockForCaching` wraps the same `ByteBuff` (`BlockCacheUtil`, no copy) and `RAMCache.putIfAbsent`
>   only retains it. The writer's batch list and the queue hold the same `RAMQueueEntry` objects (`getRAMQueueEntries` clears the list
>   before the next `take()`, `:1565-1573`). PE rows are 26-byte keys with 1,000-byte values (≈ 1,052 B per cell), so a 64 KB block is
>   ≈ 63 cells, an array of ≈ 66.4 KB, plus ≈ 0.6 KB of objects: per entry **[64,000, 72,000] B**.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Count within [T·Q, T·(2Q+1)+10], heap delta ≈ count × 66 KB, both scale with Q, failed inserts rise | Claim confirmed: queue length caps pinned block memory in the real RegionServer |
| Count > T·(2Q+1)+10 at any sample | **Claim refuted.** Blocks are pinned outside the bounded queue |
| Agent on but count flat across Q (and failedInsertionCount rising) | **Claim refuted.** Another limit binds |
| Agent on, failedInsertionCount stays 0 and count ≪ T·Q | Writers were not slowed or producers too slow. Limit not reached, not confirmed. Check the Byteman log line and increase the scan concurrency (run two loops) |
| Count follows Q but heap delta does not | Blocks pinned are not on heap (allocator pool still on?). Check `hbase.server.allocator.pool.enabled=false` took effect; not a refutation of the count claim |
| RegionServer OOM at Q=4096 | Heap too small for the predicted 1.6 GB plus memstore. Rerun with `-Xmx6g`. This is consistent with the claim, since usage follows Q |

> **A8 (2026-12-08, stage 4 audit; freezes the B3f predictions as bands and gives B3g verdict words).**
> Evaluated by `harness/analyze.py cluster`. For each agent-on run, Q ∈ {16, 64, 1024, 4096}, T = 3, P = 53:
> - **C-a:** every sample S0-S13: live `RAMQueueEntry` count ≤ T·(2Q+1)+P.
> - **C-b:** median count over S4-S12 (scheduled 60-180 s) ∈ [T·Q, T·(2Q+1)+P] = [48, 152], [192, 440], [3,072, 6,200], [12,288, 24,632].
> - **C-c:** `blockCacheFailedInsertionCount`(S12) − (S1) > 0; at Q=64 also (S2) − (S0) > 0 (B3e step 5).
> - **C-d:** extra live heap E = median `Total`(S4-S12, agent on) − median `Total`(S4-S12, C1 at the same Q) ∈
>   [N·64,000 − 48 MiB, N·72,000 + 48 MiB], N = the C-b median. Instrument: the histogram of live objects after a full GC (exact).
>   Allowance 48 MiB for differences between the arms that are not pinned blocks: in-flight scan state (≤ 10 handlers × one ≈ 66 KB
>   block and one ≈ 32 KB response), `backingMap`/`blocksByHFile` entries for blocks written to the engine (C1 up to ≈ 20,000 × ≈ 250 B,
>   agent on ≤ ≈ 11,000), the queues' arrays (3 × Q references).
> - **Validity** (all runs): the RegionServer log shows `ioengine=offheap`, `writerThreadNum=3, writerQLen=<Q>`; agent-on runs show
>   Byteman's `inserting trigger into org.apache.hadoop.hbase.io.hfile.bucket.ByteBufferIOEngine.write`, C1 runs none; `/conf` shows
>   `hbase.server.allocator.pool.enabled = false`.
> - **Recorded only, not banded:** the C1 counts and failed inserts (B3f expects ≪ T·Q for Q ≥ 64; C1 is the heap baseline of C-d and
>   the slow-writer control, not a part of the claim), the "expected steady" column, `HFileBlock` and `[B` rows, cache counts, Byteman
>   execution counts, PE iterations, the GC log.
> - **Verdict words.** **Confirmed — caps:** C-a to C-d met for every Q and validity met. **Refuted:** a C-a miss (blocks pinned
>   outside the bounded queues), or the agent-on medians flat across Q (median at Q=4096 ≤ 2 × median at Q=64) while failed inserts rise.
>   **Not confirmed:** failed inserts never rise and every median is below T·Q (writers not slowed or producers too slow), or a run
>   OOMs. **Partial:** the direction holds (C-a met, medians rise with Q, failed inserts rise) but a C-b, C-c or C-d band is missed
>   (B3g's "count follows Q but heap delta does not" is this row once the allocator check holds). **Invalid:** a validity check fails.

**B3h. Controls.**
- **C1, agent off, same Q values:** shows that filling comes from writer slowness, not from Q alone, and gives the heap baseline.
- **Q sweep with the agent on:** the positive evidence that usage follows the knob.
- **Log line `writerQLen=<Q>`:** proves the key reached the constructor.
- **Restart per run:** cold cache and identical starting state.
- **Same dataset, scan loop and duration for every run.**
- **Live-object histograms after forced GC:** rule out garbage from rejected entries being counted.
- **`l2CacheCount` stays below the bucket cache capacity:** rules out `freeSpace`/eviction stalls as a cause.

**B4. Risks and cleanup.**
- **Disk:** about 5 GB HFiles plus a build of about 3 GB under `$BASE`. Everything goes under `$BASE` on local disk; nothing goes in the shared source tree or on shared storage.
- **Memory:** RegionServer 4 GB heap plus 3 GB direct, plus master and ZooKeeper 1 GB each. Check `free -g` first.
- **Ports:** 2181, 16000, 16010, 16020 and 16030 (B3a).
- **Unit tier:** surefire forks exit at the end. Check `jps` for leftover `surefirebooter` processes and kill them if any remain.
- **Cluster tier:** `stop-hbase.sh`, then `jps` shows none of `HMaster`, `HRegionServer` or `HQuorumPeer`. The Byteman agent lives only in the RegionServer JVM and leaves nothing behind.
- **Cleanup:** `rm -rf $BASE/data $BASE/logs $BASE/pids $BASE/byteman $BASE/hbase-2.6.7 $BASE/src` (keep the logs and readings you report first).

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileWriterImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/ByteBufferIOEngine.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/FileIOEngine.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/LocalHBaseCluster.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketWriterThread.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketCache.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/CacheTestUtils.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- conf/hbase-env.sh, bin/hbase
- pom.xml
- CHANGES.md, RELEASENOTES.md
- https://issues.apache.org/jira/browse/HBASE-11551 (cited from CHANGES.md; not fetched)

## D. Stage-4 feedback

**2026-12-08, stage 4 run 1 (node `pc99`), results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous.md).**
Design audited and amended (A1–A8 above, dated 2026-12-08), frozen at sha256
`db5cd33d6d075c498a95a34e7b8070476474fd23c3eb857ade00e4f57c4616e5` before any reading.

- **Unit tier: Confirmed — caps** (B2g rows 1–4; every A3 band met). Each writer queue held exactly Q, `ramCache` = T·Q with
  N − T·Q failed inserts (T ∈ {1, 3}, Q ∈ {1, 16, 64, 1024}); the control Q = N + 1 held all N; a writer stalled mid-drain
  doubled the pinned count to exactly 2Q; 8 racing producers reached at most 392 of the 395 bound; retained live heap
  +0.41 MB at Q = 16 vs +28.9 MB at Q = 1024 (48 vs 3,072 live `RAMQueueEntry`).
- **Cluster tier: Confirmed — caps** (B3g row 1; every A8 band met). With the Byteman slow writer, the RegionServer pinned
  96 / 384 / 6,144 / 24,576 `RAMQueueEntry` (= 2·T·Q) at Q = 16 / 64 / 1024 / 4096, never above T·(2Q+1)+53, while
  `blockCacheFailedInsertionCount` rose by 0.59–0.93 million per 180 s window; live heap +1.63 GB at Q = 4096 (≈ 66 KB per
  pinned block) against the agent-off control, which held ≈ 0 entries at every Q.
- **Effect on the constraint:** caps. **Outcome class: true positive** (estimate `positive`).
- Runbook defects (harness only, before any cluster reading; predictions unchanged): D1 the load wait looked for family
  `info` (PE writes `info0`); D2 the emergency stop mode did not set the pid dir. Recommendation for stage 3 (not applied
  to B1): the "concurrently caching threads" of B1 are RegionServer RPC handlers (53 by default), not client threads (A7).
