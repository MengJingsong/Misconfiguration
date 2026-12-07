# hfile.block.cache.size — verification solution  <!-- file: cases/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`LruBlockCache.java:445`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L445): `if (newSize > currentAcceptableSize && !evictionInProgress)` in `LruBlockCache.cacheBlock(BlockCacheKey, Cacheable, boolean)`; the companion hard-limit check at [`LruBlockCache.java:415`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L415) in the same method is treated as part of the same enforcement |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the check at line 445 compares the cache's accounted heap (`size`, which adds `heapSize()` of every cached on-heap block) against `maxSize × acceptable.factor`, with `maxSize = heapMax × hfile.block.cache.size`, and starts an eviction to `0.95 × maxSize` when it is crossed. A hard reject at `1.2 × acceptableSize` (line 415) bounds the overshoot while eviction is asynchronous, so the L1 block cache's heap is capped at about `1.19 × maxSize` plus a few in-flight blocks. |
| Ground | — |

> Link rule followed: the declaration (A1) and the if statement (Entry pointer, A3) are permalinks at `rel/2.6.7`.

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hfile.block.cache.size` (configuration key, a float fraction of the maximum heap).
- **Declared at:** [`HConstants.java:1064`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1064) (`HFILE_BLOCK_CACHE_SIZE_KEY = "hfile.block.cache.size"`). The Java default is `HFILE_BLOCK_CACHE_SIZE_DEFAULT = 0.4f` (`HConstants.java:1066`).
- **`hbase-default.xml`:** `hbase-common/src/main/resources/hbase-default.xml:1015-1021`, value `0.4` ("Percentage of maximum heap (-Xmx setting) to allocate to block cache"). The two defaults agree. `hbase-default.xml` is loaded into every `HBaseConfiguration`, so its value is what `conf.getFloat` returns when no site file overrides it.
- **Unit:** a fraction of `MemoryMXBean.getHeapMemoryUsage().getMax()` (in effect `-Xmx`). It becomes bytes in `MemorySizeUtil.getOnHeapCacheSize` (`hbase-server/.../io/util/MemorySizeUtil.java:304-329`), as `maxSize = (long)(heapMax * cachePercentage)` (line 327).
- **The limit is derived from several sources.** The operand at line 445 is `currentAcceptableSize = acceptableSize() = floor(maxSize × acceptableFactor)` (`LruBlockCache.java:413`, `1156-1158`). The parts are:
  - `maxSize`: from `hfile.block.cache.size` (primary, the one users tune). It is overridden by `hfile.block.cache.memory.size` (`HConstants.java:1071`, absolute bytes, takes precedence when set; `MemorySizeUtil.java:274-278, 326-327`) and by `hfile.onheap.block.cache.fixed.size` (`HConstants.java:1078-1080`, default 0; used if `0 < fixed/heapMax < percent`, `MemorySizeUtil.java:320-325`). At runtime the `HeapMemoryManager` tuner can change it through `setMaxSize` (`LruBlockCache.java:350`), but only if `hfile.block.cache.size.min.range` / `.max.range` differ from the percentage (`HeapMemoryManager.java:53-54`, tuner off otherwise, `HeapMemoryManager.java:186-191`). It is off by default.
  - `acceptableFactor`: `hbase.lru.blockcache.acceptable.factor` (`LruBlockCache.java:103-104`, default `DEFAULT_ACCEPTABLE_FACTOR = 0.99f` at line 134, read at line 269). It is not in `hbase-default.xml`, so the Java constant wins.
  - Related keys in the same check family: `hbase.lru.blockcache.min.factor` (line 98, default 0.95, the eviction target), `hbase.lru.blockcache.hard.capacity.limit.factor` (line 109-110, default 1.2, the reject threshold at line 415), `hbase.lru.max.block.size` (line 147-148, default 16 MiB, the per-block reject at line 396).
  - Constructor validation: `minFactor < acceptableFactor < 1` (lines 308-313), else `IllegalArgumentException`.
  - The RegionServer also validates `memstore% + blockcache% ≤ 100% − 20%` at startup (`MemorySizeUtil.java:100-121`, `HConstants.java:1095`; called at `HRegionServer.java:637`).
- **How to set it:** in `hbase-site.xml` of the RegionServer. A change needs a **RegionServer restart**: the cache is built once in `HRegionServer` (`HRegionServer.java:696`, `BlockCacheFactory.createBlockCache` → `createFirstLevelCache`, `BlockCacheFactory.java:138-148`). `LruBlockCache` does not override `onConfigurationChange` (`BlockCache.java:276` default is a no-op; `CacheConfig.onConfigurationChange`, `CacheConfig.java:485-493`, only re-reads cache-on-read/write flags), so `update_config` has no effect on it.
- **Who reads it:** the RegionServer (and the HMaster only if it carries tables, `HRegionServer.java:691-696`). Client-side readers such as `ClientSideRegionScanner` and tools also build caches but are out of scope.

**A2. What it caps.** It caps the **on-heap memory held by the L1 `LruBlockCache`** in the RegionServer JVM: cached HFile blocks (data, index, bloom, meta) plus per-entry bookkeeping.

The quantity compared is `size` (an `AtomicLong`). It starts at a fixed `overhead` estimate for the map (`LruBlockCache.java:326-327`, `calculateOverhead` at 1056-1060). For each cached block it adds `LruCachedBlock.heapSize() = align(cacheKey.heapSize()) + align(buf.heapSize()) + PER_BLOCK_OVERHEAD` (`LruCachedBlock.java:60-63`) on insert (`updateSizeMetrics`, lines 488-504) and subtracts it on eviction (line 621). For an `HFileBlock`, `heapSize()` includes the backing buffer's **capacity** (`HFileBlock.java:719-727`), so the accounting follows real bytes held.

The block is always made an on-heap block before caching: a shared-memory (possibly pooled off-heap) block is deep-cloned onto the heap (`asReferencedHeapBlock`, lines 371-381).

**A3. Mechanism.** The steps in `cacheBlock(BlockCacheKey, Cacheable, boolean)`, `LruBlockCache.java:395-447`:

1. A block whose `heapSize() > maxBlockSize` (16 MiB default) is not cached (line 396-406).
2. A key that is already cached and need not be replaced returns early (408-411).
3. `currentSize = size.get()`, `currentAcceptableSize = acceptableSize()`, `hardLimitSize = (long)(hardCapacityLimitFactor × currentAcceptableSize)` (412-414).
4. **Hard reject** ([line 415](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L415)): if `currentSize >= hardLimitSize`, the code counts `failInsert`, triggers eviction if none is in progress, and **does not cache** (415-427). The caller (`HFileReaderImpl.readBlock`, `HFileReaderImpl.java:1450-1459`) still returns the block to the reader, so the read succeeds uncached.
5. Otherwise the block is cloned or retained onto the heap, `size` is increased by its heap size (`updateSizeMetrics`, line 431), and the block is put in the map (432).
6. **The target check** ([`LruBlockCache.java:445`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L445)): `if (newSize > currentAcceptableSize && !evictionInProgress) runEviction();`.
   - **True:** `runEviction()` (646-652) wakes the `EvictionThread` (asynchronous, `evictionThread.evict()` → `notifyAll`, 975-979). If the eviction thread is disabled or stopped, it calls `evict()` synchronously in the caller.
   - **False:** nothing happens. Either the size is still ≤ acceptable, or an eviction is already running.
7. `evict()` (665-788):
   - It takes `evictionLock.tryLock()` (only one eviction at a time) and sets `evictionInProgress`.
   - `bytesToFree = size − minSize()`, where `minSize = floor(maxSize × minFactor)` (675, 1160-1162).
   - It buckets all entries by priority (single/multi/memory, bucket targets `maxSize × factor × minFactor`) and frees from the buckets that overflow, least-recently-used first (`BlockBucket.free`, 822-838). Each freed block goes through `evictBlock(cb, true)`, which removes it from the map, releases the buffer and subtracts its size (599-641).
8. The `EvictionThread` also wakes every 10 s by itself (`this.wait(1000 * 10)`, line 958) and calls `evict()` (969). So any size above `minSize` is pulled back to `minSize` within about 10 s even without a new trigger.

Bypasses and overshoots:

- **Asynchronous lag.** Between the trigger and the end of the eviction scan, inserts continue. They are bounded only by the hard limit at line 415: `1.2 × 0.99 × maxSize ≈ 1.188 × maxSize`.
- **Check-then-act race.** Lines 412-415 and 431 are not atomic. Up to *K* concurrent callers (RPC handlers, `hbase.regionserver.handler.count`, default 30, plus compaction/prefetch threads) can each add one block after reading a size just under the limit. The overshoot is ≤ *K* × block heap size (each ≤ `hbase.lru.max.block.size`).
- **`evictionInProgress` guard.** While an eviction runs, line 445 never re-triggers. A size that grows during a long scan is caught by the hard limit or by the 10 s periodic run.
- **Accounted size versus real heap.** Evicted blocks still referenced by an in-flight RPC (`retain` in `getBlock`, 516-531) stay reachable until released. Evicted blocks are garbage until the next GC. The process heap (`used`, not live) can therefore exceed `size` transiently. Live heap after a full GC should track `size`.
- **Map overhead.** `overhead` is a fixed estimate computed once from `maxSize/blockSize` (1056-1060). Real `ConcurrentHashMap` growth is not tracked, which is small (tens of bytes per entry).
- **`setMaxSize`.** It is used by the heap tuner and by `CombinedBlockCache.setMaxSize`. It changes `maxSize` and evicts if above acceptable (350-355).
- **Other policies.** With `hfile.block.cache.policy` = `TinyLFU` / `AdaptiveLRU` / `IndexOnlyLRU` (`BlockCacheFactory.java:143-157`), a different class enforces the limit. With a BucketCache configured (`CombinedBlockCache`, `BlockCacheFactory.java:124-130`), only index/bloom (meta) blocks go to this L1 cache (`CombinedBlockCache.java:71-78`).

**A4. Other consumers.** Other users of the RegionServer heap and memory, outside this constraint:

- Memstores, capped separately by `hbase.regionserver.global.memstore.size`.
- RPC request/response buffers and the `ByteBuffAllocator` pool (`hbase.server.allocator.*`), which is direct/off-heap by default.
- An L2 BucketCache (`hbase.bucketcache.*`; off-heap or file).
- `loadOnOpen` sections of every open HFile reader: trailer, file info, root index, bloom meta. These are held by the reader, not the cache.
- `MobFileCache`, scanner and result objects in flight, compaction buffers, WAL buffers, and JVM metaspace/threads.

**A5. Evidence beyond the source.**

- HBase Reference Guide, "Block Cache" → "LruBlockCache Usage" (https://hbase.apache.org/docs/architecture/regionserver): "number of region servers * heap size * hfile.block.cache.size * 0.99" and "The last value (99%) is the default acceptable loading factor in the LRU cache after which eviction is started"; default 0.4 = 40% of heap; the single/multi/in-memory priorities in "LruBlockCache Design". The page states no version. The text matches the 2.6.7 code (`DEFAULT_ACCEPTABLE_FACTOR = 0.99f`, `HFILE_BLOCK_CACHE_SIZE_DEFAULT = 0.4f`).
- Existing tests `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruBlockCache.java` (`testBackgroundEvictionThread`, `testCacheEvictionSimple`, `testMaxBlockSize`, `testResizeBlockCache`). They exercise the same path with synthetic `Cacheable`s and were used only as a pattern for building an on-heap `HFileBlock` (line 928-934).
- JIRA HBASE-22127, HBASE-22422 and HBASE-8547 are referenced in code comments only (heap clone, refCnt). They were not read and are not relied on.

## B. Verification solution

**B1. Claim under test.** In a RegionServer (or a JVM that builds the cache the same way) whose L1 is `LruBlockCache`, the cache's accounted size and the live heap it holds stay at or below `hard = 1.2 × floor(acceptable.factor × heapMax × hfile.block.cache.size)` (≈ 1.188 × maxSize at defaults) plus at most *K* blocks for *K* concurrent inserters. This holds however many bytes of blocks are offered.

After inserts stop for more than 10 s, the size is at or below `floor(min.factor × maxSize)`. The cap moves proportionally with `hfile.block.cache.size` and with `hbase.lru.blockcache.acceptable.factor`.

The claim is wrong if the size or live heap exceeds these bounds, or does not scale with the knob.

### B2. Unit tier

**B2a. Environment and build.**

- **Host and JDK:** Linux, JDK 8 (`java -version` 1.8), Maven ≥ 3.5.
- **Source copy:** copy the source to local disk; do not build in the shared tree:
  ```
  RUN=/mydata/$USER-lru-s4            # local disk, ≥ 20 GB free
  mkdir -p $RUN && rsync -a ~/hbase-2.6.7/ $RUN/src/
  cd $RUN/src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- **Test source:** create `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruCacheCapVerification.java`, with package `org.apache.hadoop.hbase.io.hfile` for package-private access. It uses JUnit 5 like the module's other tests. The code is in B2e.
- **JVM:** the surefire fork with `-Xmx2200m` (the pom's `surefire.Xmx` default, `pom.xml:728`). Pass `-Dsurefire.Xmx=2200m` explicitly.
- **Measurement scope:** the test reads `heapMax` from `MemoryMXBean` at runtime and states every prediction relative to it.

**B2b. Knobs.**

| Run | Knob | Values | Why | How set |
|---|---|---|---|---|
| U1 | `hfile.block.cache.size` (f) | 0.05, 0.10, 0.20 | 1:2:4 ratio shows proportionality; largest cap ≈ 0.24 × heap (hard) leaves room for garbage | `conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, f)` before `BlockCacheFactory.createBlockCache(conf)` |
| U2 | `hbase.lru.blockcache.acceptable.factor` (a), with `min.factor = a − 0.04` | 0.50, 0.75, 0.99 (f = 0.10) | isolates the line-445 operand from `maxSize`; min must be < a | `conf.setFloat(...)`; cache built with eviction thread **off** (`new LruBlockCache(maxSize, 65536, false, conf)`) so eviction runs synchronously inside `cacheBlock` and the bound is exact |
| U3 | concurrency *K* | 16 inserting threads, f = 0.10, defaults | measures the race overshoot over the hard limit | thread count in the test |

**B2c. Workload.**

- **Blocks:** real on-heap `HFileBlock`s of `DATA` type with a 64 KiB payload, constructed as in `TestLruBlockCache.java:928-934` (allocator `HEAP`).
- **Distinct keys:** every block gets its own `BlockCacheKey(name, offset)`, so the duplicate check at 408-411 never applies.
- **Per-block cost:** `cacheBlock` deep-clones the block (`HFileBlock.isSharedMem()` is `true` for the base class, `HFileBlock.java:733`). Each cached block therefore costs b ≈ 64 KiB + a few hundred bytes. The test measures b as the `size` delta after the first insert.
- **Volume:** each run inserts blocks until the cumulative offered heap reaches **3 × maxSize**. With heapMax ≈ 2.2 GiB, that is ≈ 0.35 / 0.69 / 1.38 GB offered for f = 0.05 / 0.10 / 0.20, against hard limits of ≈ 0.137 / 0.274 / 0.548 GB. Every run therefore crosses acceptable, and the hard limit too unless eviction keeps up, by a factor ≥ 2.5.
- **Below-limit control (in U1):** first insert only 0.5 × maxSize and record that no eviction has happened.

**B2d. Observables and instruments.**

- `c.getCurrentSize()` (the operand `size`, the left side of line 445), read after every `cacheBlock` call. A sampler thread also reads it in a tight loop to catch the in-call peak.
- `c.acceptableSize()` (the right side), `c.getMaxSize()`.
- `c.getStats().getEvictionCount()` (eviction runs), `getEvictedCount()`, `getFailedInserts()` (hard-limit rejects plus too-large rejects).
- Live heap: `System.gc()` ×3, then `MemoryMXBean.getHeapMemoryUsage().getUsed()`, before cache creation (base) and after settling. This is approximate: `System.gc()` is a request, and Parallel/G1 young garbage may remain. It is therefore compared with a tolerance.
- Not directly observable: the exact moment `evict()` starts. It is inferred from `evictionCount` and the size drop.

**B2e. Procedure.**

1. Write the test file:

```java
package org.apache.hadoop.hbase.io.hfile;

import static org.apache.hadoop.hbase.io.ByteBuffAllocator.HEAP;

import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.io.util.MemorySizeUtil;
import org.apache.hadoop.hbase.nio.ByteBuff;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(MediumTests.TAG)
public class TestLruCacheCapVerification {
  static final int PAYLOAD = 64 * 1024;

  static HFileBlock block() {
    byte[] arr = new byte[HConstants.HFILEBLOCK_HEADER_SIZE + PAYLOAD];
    return new HFileBlock(BlockType.DATA, PAYLOAD, PAYLOAD, -1,
      ByteBuff.wrap(ByteBuffer.wrap(arr, 0, PAYLOAD)), HFileBlock.FILL_HEADER, -1, 52, -1,
      new HFileContextBuilder().build(), HEAP);
  }

  static long liveHeap() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static void r(String fmt, Object... a) { System.out.println("READING " + String.format(fmt, a)); }

  /** Insert until cumulative offered heap >= factor*maxSize; returns {peakAfterCall, b, inserted}. */
  static long[] fill(LruBlockCache c, String tag, double factor, boolean assertAcceptable) {
    long m = c.getMaxSize(), a = c.acceptableSize(), peak = 0, b = -1, offered = 0; int i = 0;
    while (offered < factor * m) {
      long before = c.getCurrentSize();
      c.cacheBlock(new BlockCacheKey(tag, (long) i * PAYLOAD), block());
      long after = c.getCurrentSize();
      if (b < 0) b = after - before;
      peak = Math.max(peak, after); offered += b; i++;
      if (assertAcceptable && after > a) {
        r("%s VIOLATION after-call size %d > acceptable %d at i=%d", tag, after, a, i);
      }
    }
    return new long[] { peak, b, i };
  }

  @Test
  public void u1CacheSizeKnob() throws Exception {
    for (String fs : System.getProperty("u1.fractions", "0.05,0.10,0.20").split(",")) {
      float f = Float.parseFloat(fs);
      Configuration conf = HBaseConfiguration.create();
      conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, f);
      long heapMax = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax();
      long base = liveHeap();
      LruBlockCache c = (LruBlockCache) BlockCacheFactory.createBlockCache(conf);
      long m = c.getMaxSize(), a = c.acceptableSize(), hard = (long) (1.2f * a);
      AtomicBoolean stop = new AtomicBoolean(); AtomicLong sampled = new AtomicLong();
      Thread s = new Thread(() -> { while (!stop.get()) sampled.accumulateAndGet(c.getCurrentSize(), Math::max); });
      s.setDaemon(true); s.start();
      long[] half = fill(c, "u1ctl-" + fs, 0.5, false);
      r("U1 f=%s CONTROL halfFill size=%d evictions=%d", fs, c.getCurrentSize(), c.getStats().getEvictionCount());
      long[] res = fill(c, "u1-" + fs, 3.0, false);
      long atEnd = c.getCurrentSize();
      Thread.sleep(12_000);                        // > EvictionThread 10 s periodic wait
      stop.set(true); s.join();
      long settled = c.getCurrentSize();
      long live = liveHeap() - base;
      r("U1 f=%s heapMax=%d maxSize=%d acceptable=%d hard=%d b=%d inserted=%d peakAfterCall=%d "
        + "peakSampled=%d atEnd=%d settled=%d liveDelta=%d evictions=%d evicted=%d failedInserts=%d",
        fs, heapMax, m, a, hard, res[1], half[2] + res[2], Math.max(half[0], res[0]), sampled.get(),
        atEnd, settled, live, c.getStats().getEvictionCount(), c.getStats().getEvictedCount(),
        c.getStats().getFailedInserts());
      c.shutdown(); c.clearCache();
    }
  }

  @Test
  public void u2AcceptableFactorKnob() throws Exception {
    for (String as : System.getProperty("u2.factors", "0.50,0.75,0.99").split(",")) {
      float af = Float.parseFloat(as);
      Configuration conf = HBaseConfiguration.create();
      conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, 0.10f);
      conf.setFloat("hbase.lru.blockcache.acceptable.factor", af);
      conf.setFloat("hbase.lru.blockcache.min.factor", af - 0.04f);
      long m = MemorySizeUtil.getOnHeapCacheSize(conf);
      LruBlockCache c = new LruBlockCache(m, PAYLOAD, false, conf); // eviction thread off -> sync
      long[] res = fill(c, "u2-" + as, 3.0, true);
      r("U2 a=%s maxSize=%d acceptable=%d min=%d b=%d peakAfterCall=%d final=%d evictions=%d failedInserts=%d",
        as, m, c.acceptableSize(), (long) Math.floor(m * (af - 0.04f)), res[1], res[0],
        c.getCurrentSize(), c.getStats().getEvictionCount(), c.getStats().getFailedInserts());
      c.shutdown(); c.clearCache();
    }
  }

  @Test
  public void u3Concurrency() throws Exception {
    int k = Integer.getInteger("u3.threads", 16);
    Configuration conf = HBaseConfiguration.create();
    conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, 0.10f);
    LruBlockCache c = (LruBlockCache) BlockCacheFactory.createBlockCache(conf);
    long m = c.getMaxSize(), a = c.acceptableSize(), hard = (long) (1.2f * a);
    AtomicLong peak = new AtomicLong(); AtomicInteger next = new AtomicInteger();
    long blocksToOffer = 3 * m / PAYLOAD;
    List<Thread> ts = new ArrayList<>();
    for (int t = 0; t < k; t++) {
      Thread th = new Thread(() -> {
        int i;
        while ((i = next.getAndIncrement()) < blocksToOffer) {
          c.cacheBlock(new BlockCacheKey("u3", (long) i * PAYLOAD), block());
          peak.accumulateAndGet(c.getCurrentSize(), Math::max);
        }
      });
      ts.add(th); th.start();
    }
    for (Thread th : ts) th.join();
    Thread.sleep(12_000);
    r("U3 k=%d maxSize=%d acceptable=%d hard=%d peak=%d settled=%d failedInserts=%d evictions=%d",
      k, m, a, hard, peak.get(), c.getCurrentSize(), c.getStats().getFailedInserts(),
      c.getStats().getEvictionCount());
    c.shutdown(); c.clearCache();
  }

  /** Instrument control: the same blocks held outside any cache move live heap by ~their size. */
  @Test
  public void u0InstrumentControl() throws Exception {
    long base = liveHeap();
    List<HFileBlock> hold = new ArrayList<>();
    long target = 200L * 1024 * 1024; long held = 0;
    while (held < target) { HFileBlock blk = HFileBlock.deepCloneOnHeap(block()); hold.add(blk); held += blk.heapSize(); }
    long live = liveHeap() - base;
    r("U0 heldHeapSize=%d liveDelta=%d blocks=%d", held, live, hold.size());
    hold.clear();
  }
}
```

   If a getter name differs (e.g. `CacheStats.getFailedInserts`), check `hbase-server/.../io/hfile/CacheStats.java` and use the equivalent counter. The test only prints; it asserts nothing, so a refuting reading is still printed.

2. Run:
   ```
   cd $RUN/src
   mvn -pl hbase-server test -PrunMediumTests -Dhadoop.profile=3.0 -Dsurefire.Xmx=2200m \
     -Dtest=TestLruCacheCapVerification -DfailIfNoTests=false 2>&1 | tee $RUN/u.log
   grep -h READING $RUN/u.log hbase-server/target/surefire-reports/*TestLruCacheCapVerification*-output.txt
   ```
3. Repeat the whole run 3 times (U3 is timing-dependent) and record all `READING` lines.

**B2f. Predictions** (stated before any run). Let H = printed `heapMax` (≈ 2.2 GiB; slightly less under ParallelGC), M = `maxSize`, A = `acceptable`, b = per-block heap (≈ 65.9 KB).

- **U1 `maxSize`:** M = (long)(H × f) for every f, so M(0.10)/M(0.05) = 2.00 ± 0.01 and M(0.20)/M(0.05) = 4.00 ± 0.01. A = floor(0.99 M), hard = 1.188 M. For H = 2306867200 B, M ≈ 115.3 / 230.7 / 461.4 MB.
- **U1 control:** after the 0.5 × M fill, `evictions = 0` and size ≈ 0.5 M + overhead (overhead ≈ M × 1.2 / 65536 × ~48 B ≈ 0.09% of M).
- **U1 main fill:** `peakAfterCall` and `peakSampled` ≤ hard + b (single inserter). `evictions ≥ 1`, `evicted ≥ (3 M − 0.95 M) / b` blocks (≈ 2.05 M/b), and inserted ≈ 3.5 M/b. `settled` ≤ floor(0.95 M) (periodic run) and ≥ 0.95 M − 3b. `liveDelta` ≈ settled within ±(10% + 16 MB). Proportionality: settled(f) / settled(0.05) ≈ 2 and 4 (±2%).
- **U2** (synchronous eviction): every after-call size ≤ A (no `VIOLATION` line). `peakAfterCall` ≤ A for each a. `final` ≤ A. `failedInserts = 0`, because the hard limit 1.2 A is never reached in sync mode. A(0.50)/A(0.99) ≈ 0.505, A(0.75)/A(0.99) ≈ 0.758. Peak scales the same way, within ±b.
- **U3:** peak ≤ hard + 16 b (≈ hard + 1.05 MB) and settled ≤ 0.95 M. `failedInserts` may be > 0, because the hard reject is exercised.
- **U0:** liveDelta ≈ held (200 MiB) ± 10%. This shows the heap instrument resolves the scale of interest.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1 peaks ≤ 1.188 M + b, settled ≤ 0.95 M, liveDelta ≈ settled, ratios 1:2:4 | claim confirmed at the operand and live-heap level |
| U2 no `VIOLATION`, peak tracks A for a = 0.5/0.75/0.99 | line 445's operand is what bounds the size (with sync eviction) |
| any U1 peak > hard + b, or U3 peak > hard + K·b | the hard limit leaks (non-atomic overshoot larger than traced). Claim refuted as stated |
| U1 settled > 0.95 M after 12 s idle | periodic eviction does not pull back. Claim partly refuted (the cap is the hard limit only) |
| U2 `VIOLATION` printed | sync eviction does not reach below A. Claim refuted for line 445 |
| liveDelta ≫ settled (> settled + 10% + 16 MB) | accounting undercounts real heap. The operand caps but memory does not follow it |
| M not proportional to f | `maxSize` derivation differs from `MemorySizeUtil.java:327` |
| U1 control shows evictions > 0 at 0.5 M | eviction triggered below acceptable. Mechanism misread |
| U0 liveDelta far from 200 MiB | heap instrument unreliable; liveDelta rows inconclusive |

**B2h. Controls.**

- U0 validates the live-heap instrument.
- The U1 half-fill shows the operand follows inserted bytes when the cap does not bind, so a flat size later is due to the cap, not to blocks not being cached.
- U2 with the eviction thread off removes asynchronous timing.
- U3 separates race overshoot from the single-threaded bound.
- `clearCache()` and `shutdown()` between U1 iterations, plus the per-iteration `base`, keep runs independent.
- Distinct keys rule out the duplicate-key early return.
- 64 KiB < 16 MiB rules out the `maxBlockSize` reject, so `failedInserts` counts only hard-limit rejects.

### B3. Cluster tier

**B3a. Environment and build.**

- **Host:** one Linux host with ≥ 8 GB RAM and ≥ 25 GB free local disk at `$RUN` (e.g. `/mydata/$USER-lru-s4`), JDK 8 (or 11).
- **Daemons:** pseudo-distributed, `hbase.cluster.distributed=true`, on the local filesystem. One HMaster, one RegionServer, and an HBase-managed ZooKeeper (`HQuorumPeer`), each its own JVM.
- **Build** (from the local copy made in B2a):
  ```
  cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  export HBASE_HOME=$RUN/hbase-2.6.7
  ls $HBASE_HOME/lib | grep -E 'hbase-mapreduce-2.6.7-tests.jar'   # needed by `hbase pe`
  # if missing: export HBASE_CLASSPATH=$RUN/src/hbase-mapreduce/target/hbase-mapreduce-2.6.7-tests.jar:$RUN/src/hbase-common/target/hbase-common-2.6.7-tests.jar
  ```
- **`$HBASE_HOME/conf/hbase-env.sh`** (appended):
  ```
  export JAVA_HOME=<jdk8 home>
  export HBASE_HEAPSIZE=1G                               # master, ZK, pe client
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms2g -Xmx2g -XX:+UseG1GC"
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  ```
  The RS `-Xmx2g` wins over `HBASE_HEAPSIZE`: `bin/hbase:894-897` puts `$HEAP_SETTINGS` before `$HBASE_OPTS`, and the last `-Xmx` wins. G1 reports `getMax() = Xmx = 2147483648`, so H is exact.
- **`$HBASE_HOME/conf/hbase-site.xml`:**
  ```xml
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file://RUN/hbase</value></property>   <!-- RUN = absolute $RUN -->
  <property><name>hbase.wal.dir</name><value>file://RUN/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>RUN/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>RUN/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hfile.block.cache.size</name><value>F</value></property>        <!-- knob -->
  <property><name>hbase.rs.cacheblocksonwrite</name><value>false</value></property>
  <property><name>hbase.rs.prefetchblocksonopen</name><value>false</value></property>
  <property><name>hbase.regionserver.global.memstore.size</name><value>0.4</value></property>
  ```
  There is no `hbase.bucketcache.ioengine`, so L1 = `LruBlockCache` holds data blocks (`BlockCacheFactory.java:124-130`). `hfile.block.cache.policy` stays at its default `LRU`.
- **Ports:** if any of 16000/16010/16020/16030/2181 is in use on the shared host, set `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port` and `hbase.zookeeper.property.clientPort` to free ports. Use the RS info port below.

**B3b. Knobs.**

| Run | Setting (RS `hbase-site.xml`, RS restart required) | maxSize M (H = 2147483648) | acceptable A | min | hard 1.2 A |
|---|---|---|---|---|---|
| C1 | `hfile.block.cache.size=0.1` | 214.7 MB | 212.6 MB | 204.0 MB | 255.1 MB |
| C2 | `hfile.block.cache.size=0.2` | 429.5 MB | 425.2 MB | 408.0 MB | 510.2 MB |
| C3 | `hfile.block.cache.size=0.4` (default) | 859.0 MB | 850.4 MB | 816.0 MB | 1020.5 MB |
| C4 | `0.4` + `hbase.lru.blockcache.acceptable.factor=0.5`, `hbase.lru.blockcache.min.factor=0.45` | 859.0 MB | 429.5 MB | 386.5 MB | 515.4 MB |

The values are float products and are exact to about 0.1 MB. Read the real M from the RS log line `Allocating BlockCache size=` (`BlockCacheFactory.java:145`) or from `blockCacheFreeSize + blockCacheSize`.

- **Why these values:** C1–C3 give a 1:2:4 cap ratio with memstore + block cache ≤ 80% (the startup validation passes). C4 changes only line 445's operand at a fixed `maxSize`: compare C4 with C3 and C2.
- **How to apply:** change the value, then `hbase-daemon.sh restart regionserver`. Each knob is applied at RS start only, so `update_config` is not used.

**B3c. Workload.**

1. **Load once** (any knob, before C1):
   ```
   $HBASE_HOME/bin/hbase pe --nomapred --presplit=8 --rows=1000000 --valueSize=1000 sequentialWrite 3
   echo -e "flush 'TestTable'\nmajor_compact 'TestTable'" | $HBASE_HOME/bin/hbase shell -n
   ```
   This writes 3,000,000 rows × (1000 B value + ~30 B key/qualifier) ≈ 3.1 GB of uncompressed, unencoded data: about 3.3 GB of HFiles in 64 KiB blocks, ≈ 50,000 data blocks. The data on disk is ≥ 3.2 × the largest hard limit (1.02 GB), so a full read offers ≥ 3 × any cap. Wait until `du -sh $RUN/hbase/data/default/TestTable` is stable and compactions are finished (RS UI, "Compaction Queue" = 0).
2. **Per knob value:** restart the RS, wait for the 8 regions to open, then:
   - (a) **Scan pass** (every block offered once, all single-priority): `$HBASE_HOME/bin/hbase pe --nomapred --rows=3000000 --cacheBlocks=true scan 1`. This takes ~2–5 min.
   - (b) **Random-read pass** (mixed single/multi priority, concurrent handlers): `$HBASE_HOME/bin/hbase pe --nomapred --rows=375000 --cacheBlocks=true randomRead 8`. That is 3,000,000 gets over the 3,000,000-row key space (`totalRows = 8 × 375000`) and touches ≈ all 50k blocks. It takes ~5–15 min.
   - (c) **Idle** 60 s.
3. **Below-cap control (C3 only, before 2a):** `hbase pe --nomapred --rows=500000 --cacheBlocks=true scan 1`. This reads ~0.55 GB of blocks, below A = 850 MB, so the cache should grow to ≈ 0.55 GB with zero evictions.

**B3d. Observables and instruments.** RS pid: `RS=$(jps | awk '/HRegionServer/{print $1}')`.

- **Cache operand, from JMX, every 5 s** (the metrics period is 5 s by default):
  ```
  curl -s "http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" \
   | python3 -c 'import sys,json;b=json.load(sys.stdin)["beans"][0];print(*[b[k] for k in ["blockCacheSize","blockCacheFreeSize","blockCacheCount","blockCacheEvictionCount","blockCacheFailedInsertionCount","blockCacheHitCount","blockCacheMissCount"]])'
  ```
  `blockCacheSize` is `LruBlockCache.getCurrentSize()` (`MetricsRegionServerWrapperImpl.java:267-269`), the line-445 left operand. Log it with a timestamp to `$RUN/c<N>-jmx.tsv`.
- **Live RS heap** at three points: before the workload, at the end of (a), and at the end of (b)+(c). At each point run:
  ```
  jcmd $RS GC.run; sleep 3; jstat -gc $RS | awk 'NR==2{print ($3+$4+$6+$8)*1024}'   # S0U+S1U+EU+OU bytes
  ```
  A G1 explicit full GC leaves live objects only. Also sample `jstat -gc $RS 5000` throughout to see the non-live peak.
- **Histogram cross-check** at the end of (c): `jcmd $RS GC.class_histogram | head -25` (forces a full GC). Record the `byte[]` bytes and the `HFileBlock`/`ExclusiveMemHFileBlock` instance counts, and compare with `blockCacheCount`.
- **RS log:** the `Allocating BlockCache size=` line and the `LruBlockCacheStats` lines every 5 min (`LruBlockCache.java:1017-1036`, `totalSize=… usedSize=… evictions=…`).
- **Not directly observable:** the instant of each `evict()` and per-call peaks between 5 s samples. The 5 s sampling can miss a transient peak, which the unit tier covers. The non-live heap is dominated by GC timing and is not compared with the cap.

**B3e. Procedure.**

1. Configure as in B3a with `hfile.block.cache.size=0.1`. Run `mkdir -p $RUN/{hbase,wal,tmp,zk,logs,pids}`, then `$HBASE_HOME/bin/start-hbase.sh`. Check `jps` shows `HMaster`, `HRegionServer` and `HQuorumPeer`.
2. Load the data (B3c step 1). Record `du -sb $RUN/hbase $RUN/wal`.
3. For each knob row C1, C2, C3, C4, in order:
   1. Edit `hbase-site.xml`, then `$HBASE_HOME/bin/hbase-daemon.sh restart regionserver`. Wait until `echo "status 'simple'" | hbase shell -n` shows 1 live server and the RS UI shows 8 + system regions online.
   2. Start the JMX sampler in the background (`while :; do date +%s; curl …; sleep 5; done > $RUN/cN-jmx.tsv &`) and `jstat -gc $RS 5000 > $RUN/cN-jstat.txt &`.
   3. Take the live-heap baseline L0 (GC.run + jstat) and record `blockCacheSize` S0.
   4. (C3 only) run the below-cap control scan, record the JMX values and the live heap, then restart the RS (step 3.1) to start C3 empty.
   5. Run the scan pass. Then record the live heap L1, and the max `blockCacheSize` over the samples.
   6. Run the random-read pass, idle 60 s, then record the live heap L2, the final `blockCacheSize` S2, the histogram, and the counters.
   7. Stop the samplers (`kill %1 %2`).
4. Run `$HBASE_HOME/bin/stop-hbase.sh` (this also stops HBase-managed ZK). Check with `jps` that no `HMaster`/`HRegionServer`/`HQuorumPeer` is left, and `kill` any leftover by pid.

**B3f. Predictions** (before any run), with M, A, min, hard from B3b.

- **Log line:** `Allocating BlockCache size=` shows 204.8 MiB / 409.6 MiB / 819.2 MiB for C1/C2/C3 (and C4).
- **Max sampled `blockCacheSize`** during (a) and (b): ≤ hard + 30 × 66 KB (≈ +2 MB, the handler race) for every run. Expected bounds: C1 ≤ 257 MB, C2 ≤ 512 MB, C3 ≤ 1023 MB, C4 ≤ 517 MB. It typically stays near A to hard (≥ 0.95 M) once filled.
- **`blockCacheEvictionCount`:** > 0 in every run. `blockCacheFailedInsertionCount` ≥ 0 (> 0 indicates the hard reject was exercised).
- **S2** (after 60 s idle): ≤ min (C1 ≤ 204.0, C2 ≤ 408.0, C3 ≤ 816.0, C4 ≤ 386.5 MB) and ≥ min − 1 MB.
- **Live-heap growth L2 − L0:** ≈ S2 − S0, within ±(10% + 30 MB). That is ≈ 0.20 / 0.40 / 0.80 / 0.38 GB for C1/C2/C3/C4. The ratios across C1:C2:C3 are ≈ 1:2:4, and the C4 growth is ≈ 0.47 × C3's.
- **Below-cap control (C3):** `blockCacheSize` ≈ 0.55–0.6 GB with `blockCacheEvictionCount` = 0, and live heap growth ≈ the same.
- **No `OutOfMemoryError`** in `$RUN/logs/*regionserver*.log`/`.out`.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| max `blockCacheSize` ≤ hard + 2 MB, S2 ≤ min, live growth ≈ S2 − S0, scales 1:2:4 with f and down with acceptable.factor (C4) | claim confirmed: the constraint caps the real heap the block cache holds |
| max `blockCacheSize` > hard + 2 MB in any run | the hard reject or the line-445 trigger does not bound the cache under real load. Refuted |
| S2 > min after 60 s idle | periodic eviction does not pull back. Only the hard limit holds |
| live growth L2 − L0 ≫ S2 − S0 (excess > 10% + 30 MB) and the histogram shows more `HFileBlock`s than `blockCacheCount` | real heap does not follow the accounted size (e.g. evicted blocks pinned). The cap holds on paper only. Refuted for memory |
| C4 ≈ C3 (no drop) | `hbase.lru.blockcache.acceptable.factor` not read or not the operand. Refuted for line 445 |
| below-cap control shows the cache not growing | workload does not cache blocks. Every other row is inconclusive; check `--cacheBlocks`, `hbase.block.data.cacheonread` |
| no evictions in C1–C3 | the limit was never reached (data too small or not read). Inconclusive |

**B3h. Controls.**

- The below-cap scan (C3) shows the workload drives usage when no cap binds.
- C4 versus C3 changes only the line-445 operand at a fixed `maxSize`.
- The same data set and HFiles are used for all runs (major compacted once, no writes afterwards), so memstore heap stays ≈ 0 during reads. This is verified by the JMX `memStoreSize` in the same bean, which should be ≈ 0.
- A restart per run starts each run with an empty cache.
- Live heap is measured after an explicit full GC, to exclude garbage.
- The histogram cross-check ties live `byte[]` and `HFileBlock` objects to `blockCacheCount`.
- No BucketCache, prefetch or cache-on-write is configured, so this cache is the only block cache.

**B4. Risks and cleanup.**

- **Disk:** ≈ 3.3 GB HFiles + ≈ 3.5 GB WAL (before archival/cleanup) + compaction temp ≈ 3.3 GB, plus the build (~5 GB `~/.m2` and target dirs). Reserve ≥ 25 GB on `$RUN` (local disk, never NFS/shared). Check with `df -h $RUN` before starting.
- **Memory:** the RS uses 2 GB heap plus ~0.5 GB of direct memory and metaspace. Master 1 GB, ZK 1 GB, pe client 1 GB. That is ≈ 6 GB total. The unit test fork uses 2.2 GB.
- **Ports:** see B3a. Change them if they are in use.
- **Shared tree:** nothing is written to `~/hbase-2.6.7` or any shared repository. All builds and data are under `$RUN`.
- **Leftovers:**
  - Run `stop-hbase.sh`, then `jps`. Kill any `HMaster`, `HRegionServer`, `HQuorumPeer` or `PerformanceEvaluation` process by pid.
  - Kill the background `curl`/`jstat` loops.
  - The surefire fork exits with Maven. Check `jps` for `surefirebooter`.
- **Cleanup:** after the results are copied, `rm -rf $RUN/hbase $RUN/wal $RUN/tmp $RUN/zk`. Keep `$RUN/logs`, `*.tsv`, `u.log` and the surefire reports.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCache.java (default `cacheBlock`, `onConfigurationChange`)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheConfig.java (`onConfigurationChange`)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java (`cacheBlock`, `setMaxSize`)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java (`heapSize`, `isSharedMem`, `deepCloneOnHeap`, constructor)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruCachedBlock.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java (`readBlock` caching, lines 1270-1460)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/Cacheable.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (lines 637, 685-700)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (lines 265-275)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml
hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruBlockCache.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
bin/hbase
conf/hbase-env.sh
conf/hbase-site.xml
pom.xml (surefire properties and profiles, JUnit version)
https://hbase.apache.org/docs/architecture/regionserver (Block Cache → LruBlockCache Usage / Design)
https://hbase.apache.org/book.html (searched; the Block Cache section was not reached in the fetched portion)

## D. Stage-4 feedback

none yet
