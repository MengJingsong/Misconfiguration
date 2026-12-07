# hfile.block.cache.size — verification solution  <!-- file: cases/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`LruBlockCache.java:352`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L352): `if (this.size.get() > acceptableSize() && !evictionInProgress)` in `LruBlockCache#setMaxSize(long)` (not a helper unit) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. When the RegionServer's heap-memory tuner shrinks the on-heap block cache, this check starts an eviction right away. That eviction brings the cache's accounted heap size down to `hbase.lru.blockcache.min.factor` (0.95) × the new maximum. After that, `cacheBlock` keeps it at or below about 0.99 × new max, with a hard ceiling of 1.188 ×. The cap applies to an estimate of heap use, not to the measured heap. Evicted blocks stay in the heap while in-flight RPCs still reference them. |
| Ground | — |

File-name note: the limit-side operand at the check is written `acceptableSize()`. The parentheses are dropped in the file name. `[constraint]` is the key a user tunes to size this cache (see A1). The value passed to `setMaxSize` comes from that key through the tuner.

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hfile.block.cache.size`.
- **Kind:** configuration key (float). It is the fraction of the maximum heap given to the on-heap L1 block cache.
- **Declared:** [`HConstants.java:1064`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1064) (`HFILE_BLOCK_CACHE_SIZE_KEY`). Its Java default is `HFILE_BLOCK_CACHE_SIZE_DEFAULT = 0.4f` (`HConstants.java:1066`).
- **`hbase-default.xml` entry:** lines 1014–1021, value `0.4`. The Java default and the XML value agree, so 0.4 is the default at runtime. The XML value is loaded first and is what `conf.getFloat` returns.
- **Unit:** fraction of `MemoryUsage.getMax()` of the heap. In bytes, the cache maximum is `heapMax × fraction`.
- **Other sources of the limit** (the limit at the check is `acceptableSize() = floor(maxSize × acceptableFactor)`, `LruBlockCache.java:1156-1158`):
  - **`maxSize` at start-up.** Set by `MemorySizeUtil.getOnHeapCacheSize` (`MemorySizeUtil.java:304-329`) from `hfile.block.cache.size`. Two other keys take precedence when set: `hfile.block.cache.memory.size` (`HConstants.java:1071`, an absolute size; empty by default) and `hfile.onheap.block.cache.fixed.size` (`HConstants.java:1078`, default 0). That value is passed to `new LruBlockCache(cacheSize, …)` (`BlockCacheFactory.java:139,148`).
  - **`maxSize` at the target line.** Written by `setMaxSize(long)` (`LruBlockCache.java:350-351`). The only production caller is `HeapMemoryManager.HeapMemoryTunerChore#tune`, which calls `blockCache.setMaxSize(newBlockCacheSize)` (`HeapMemoryManager.java:404`). There `newBlockCacheSize = (long)(maxHeapSize × blockCacheSize)` (`:396`), and `blockCacheSize` is the tuner's result.
  - **Clamps on that result.** It is clamped to `[hfile.block.cache.size.min.range, hfile.block.cache.size.max.range]` (`HeapMemoryManager.java:53-54, 166-167, 369-379`). Both range keys default to the value of `hfile.block.cache.size`. The resize is skipped if memstore + block cache + 0.20 free heap > 100 % (`:381`, `HConstants.HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD = 0.2f`, `HConstants.java:1095`).
  - **`acceptableFactor`.** Read from `hbase.lru.blockcache.acceptable.factor` (`LruBlockCache.java:101-102`, default `0.99f` at `:134`, read at `:268`). It is not in `hbase-default.xml`. The constructor requires `minFactor` < `acceptableFactor` < 1 (`:309-314`).
  - **Eviction target.** `hbase.lru.blockcache.min.factor` (`:96`, default 0.95 at `:133`).
  - **Hard ceiling.** `hbase.lru.blockcache.hard.capacity.limit.factor` (`:107-108`, default 1.2 at `:141`).
- **How it is set:** in `hbase-site.xml` on the RegionServer. `hfile.block.cache.size` and the `hbase.lru.*` keys are read once, when the block cache is built at RegionServer start-up, so a change needs a restart. `setMaxSize` is never driven by `update_config`. The online path is the heap-memory tuner, which is enabled only when both memstore and block-cache min/max ranges are set and differ from the initial values (`HeapMemoryManager.java:159-191`). The tuner class is chosen with `hbase.regionserver.heapmemory.tuner.class` (`:62-63, 269-271`) and runs every `hbase.regionserver.heapmemory.tuner.period` ms (default 60 000, `:59-61`).
- **Which process reads it:** the RegionServer (`HRegionServer#startHeapMemoryManager`, `HRegionServer.java:1827-1832`). In 2.6 the HMaster is a subclass of HRegionServer (`HMaster.java:291`). In standalone mode the master's block cache would sit in the same JVM, so the cluster tier uses a separate RegionServer.

**A2. What it caps.**

- **Resource:** RegionServer JVM heap held by the L1 `LruBlockCache` (cached HFile data, index and bloom blocks).
- **Quantity compared at the check:** `size` (`AtomicLong`, `LruBlockCache.java:179`). It starts at a fixed structural `overhead` (`:326-327`). It grows by `LruCachedBlock.heapSize()` for each cached block: `align(key.heapSize) + align(buf.heapSize) + PER_BLOCK_OVERHEAD` (`LruCachedBlock.java:35-37, 62-63`), applied through `updateSizeMetrics` (`LruBlockCache.java:488-505`). This is a heap estimate, not a measured heap number.
- **Blocks are always on heap.** Blocks read into pooled off-heap buffers are deep-cloned onto the heap before caching (`asReferencedHeapBlock`, `:372-382`).

**A3. Mechanism.**

1. The tuner chore decides on a new block-cache fraction and calls `blockCache.setMaxSize(newBlockCacheSize)` (`HeapMemoryManager.java:396, 404`). With a `CombinedBlockCache`, the manager resizes only the L1 (`HeapMemoryManager.java:123-129`; `CombinedBlockCache.java:437-438`).
2. `setMaxSize` stores the new `maxSize` (`LruBlockCache.java:351`). Then **the check** [`LruBlockCache.java:352`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L352) compares the current accounted size with `acceptableSize() = floor(newMax × acceptableFactor)` (`:1156-1158`). It acts only if no eviction is already in progress.
3. **True branch:** `runEviction()` (`:353, 646-652`).
   - If there is no eviction thread, or it has stopped, `evict()` runs synchronously in the caller.
   - Otherwise the eviction thread is woken with `notifyAll` (`:975-979`) and runs `evict()` (`:969`).
   - `evict()` takes the eviction lock (`:668`) and sets `bytesToFree = size − minSize()`, where `minSize = floor(newMax × minFactor)` (`:675, 1160-1162`).
   - Blocks are spread over single/multi/memory buckets. LRU victims are freed per bucket, as much as the bucket's overflow or a fair share of the rest (`:686-768`, `BlockBucket.free` `:822-837`).
   - `evictBlock` removes each from the map, `release()`s its buffer, and subtracts its heap size (`:599-640`).
   - **Expected end state:** `size ≤ ~minSize(newMax) = 0.95 × newMax`.
4. **False branch** (size ≤ new acceptable size, or an eviction is already running): nothing happens here. The cache may stay anywhere up to `0.99 × newMax`.
5. **Other enforcement after the resize:**
   - Every `cacheBlock` compares against the new limits. It rejects the insert when `size ≥ hardCapacityLimitFactor × acceptableSize` (`:413-427`). After a successful insert it runs an eviction when `newSize > acceptableSize` (`:445-447`).
   - The eviction thread also wakes every 10 s by itself and calls `evict()` (`:958, 969`). That trims any excess over `minSize`, even if the check never fired.
6. **Bypasses and overshoots:**
   - If an eviction is in progress when `setMaxSize` runs, the check is skipped (`!evictionInProgress`). The running eviction computed `minSize()` from the old `maxSize` at `:675`, so the excess stays until the next insert or the 10-s wake-up.
   - `maxSize` is a plain, non-volatile `long` (`:211`). Other threads may briefly see the old value.
   - Concurrent inserts can push `size` past `acceptableSize`, up to `1.2 × 0.99 = 1.188 × newMax`, before an insert is rejected.
   - `overhead` is computed once from the initial `maxSize` (`:326`) and not recomputed. It is a few hundred KB to MB, negligible.
   - The accounting uses `heapSize()` estimates. An evicted block's bytes remain reachable while an RPC still holds a reference (`release()` only drops the cache's reference). Heap is returned only at the next GC.

**A4. Other consumers.**

The same RegionServer heap also holds memstores (resized by the same tuner, `HeapMemoryManager.java:400, 408`), RPC call queues and request/response buffers, scanner results, and blocks being read but not yet cached. It also holds the bucket-cache index (if a BucketCache L2 is configured), the WAL and replication buffers, and JVM metadata.

A BucketCache L2 (`hbase.bucketcache.ioengine`) holds data off-heap or on file. `setMaxSize` does not touch it. The memstore chunk pool / `ByteBuffAllocator` pool (`hbase.server.allocator.*`) is off-heap by default and outside this constraint.

**A5. Evidence beyond the source.**

- `TestLruBlockCache#testResizeBlockCache` (`hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruBlockCache.java:638-690`): fills 30 blocks, calls `setMaxSize(0.5 × max)` with no eviction thread, and asserts one eviction run with 15 blocks evicted.
- `TestHeapMemoryManager` (`hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java`, e.g. `CustomHeapMemoryTuner` at :857-878): this pluggable-tuner pattern is reused in B3.
- HBASE-5349 "Automagically tweak global memstore and block cache sizes based on workload", https://issues.apache.org/jira/browse/HBASE-5349: Fixed in 0.99.0. Its release note says on-heap block cache and memstore sizes can be tuned automatically within a RegionServer's lifetime. It introduces `hfile.block.cache.size.min.range` / `max.range` and a pluggable `HeapMemoryTuner`.

## B. Verification solution

**B1. Claim under test.** Suppose the L1 `LruBlockCache`'s maximum is lowered from `M` to `r·M` while the cache holds `S > floor(0.99·r·M)`. Then the cache's accounted size drops to at most `0.95·r·M` plus one block, without any further insert. After that, while blocks keep being cached, it stays at or below `0.99·r·M` plus a few blocks, and never above `1.188·r·M`. If `S ≤ floor(0.99·r·M)`, the resize itself evicts nothing.

In the cluster tier, the RegionServer's live heap held by cached blocks falls by about `S − 0.95·r·M`.

### B2. Unit tier

**B2a. Environment and build.**

- JDK 8, Maven 3.5+.
- Copy the tree to local disk, not the shared copy: `rsync -a ~/hbase-2.6.7/ /mydata/<run>/hbase-src/ && cd /mydata/<run>/hbase-src`.
- Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruSetMaxSizeCap.java` (JUnit 5, `@Tag(IOTests.TAG) @Tag(SmallTests.TAG)`, like `TestLruBlockCache`).
- The default surefire heap is enough: the cache is 100 MiB and blocks hold real `byte[]`. If needed, add `-DargLine="-Xmx1g"`.

**B2b. Knobs.**

- `M = 104_857_600` (100 MiB), passed to the 14-argument constructor (`LruBlockCache.java:296-299`). Other arguments:
  - `blockSize = 65_536`
  - `mapInitialSize = ceil(1.2·M/blockSize)`
  - `DEFAULT_LOAD_FACTOR`, `DEFAULT_CONCURRENCY_LEVEL`
  - `minFactor 0.95f`, `acceptableFactor 0.99f`
  - single/multi/memory `0.25f/0.50f/0.25f`
  - hard limit `1.2f`, `forceInMemory false`, `maxBlockSize 16 MiB`
- Varied knob: the resize ratio `r`, applied as `cache.setMaxSize((long)(r·M))`.
  - **Full cache:** `r ∈ {1.00, 0.98, 0.75, 0.50, 0.25, 0.10}`. 1.00 is the no-op control, 0.98 is just below the full level, and the rest are large shrinks.
  - **70 %-filled cache (boundary):** `r ∈ {0.71, 0.705}`. With `S≈0.70·M`, 0.71 gives `acceptable = 0.7029·M > S` (the check is false). 0.705 gives `0.69795·M < S` (the check is true).
- Eviction thread: `false` for the deterministic cases (synchronous `evict()` inside `setMaxSize`). `true` for one asynchronous case, `r = 0.50`.

**B2c. Workload.**

Use a `Cacheable` stub like `TestLruBlockCache.CachedItem` (`TestLruBlockCache.java:882-926`) that also holds `byte[size]`:

```java
static final class Blk implements Cacheable {
  final BlockCacheKey key; final byte[] data;
  Blk(long off, int size) { key = new BlockCacheKey("f", off); data = new byte[size]; }
  public long heapSize() { return ClassSize.align(data.length); }
  public int getSerializedLength() { return 0; }
  public CacheableDeserializer<Cacheable> getDeserializer() { return null; }
  public void serialize(ByteBuffer b, boolean m) { }
  public BlockType getBlockType() { return BlockType.DATA; }
}
```

**Fill (full):** insert 65 536-byte blocks while `cache.getCurrentSize() + nextBlockHeap ≤ cache.acceptableSize()`.

- `nextBlockHeap = LruCachedBlock.PER_BLOCK_OVERHEAD + ClassSize.align(key.heapSize()) + 65_536`, about 65.7 KB.
- That gives `S0 ∈ (0.99·M − 65.7 KB, 0.99·M]`, about 103.74–103.81 MB, roughly 1 578 blocks. No eviction occurs during the fill; assert `getStats().getEvictionCount() == 0`.

**Fill (70 %):** insert while `getCurrentSize() < 0.70·M`, which gives `S0 ∈ [0.70·M, 0.70·M + 65.7 KB)`.

**Shrink arithmetic** (`acc = floor(0.99·r·M)`, `min = floor(0.95·r·M)`, in MB of 10^6 bytes):

| r | acc | min | full S0≈103.8 → fires? | 70 % S0≈73.4 → fires? |
|---|---|---|---|---|
| 1.00 | 103.81 | 99.61 | no (S0 ≤ acc) | — |
| 0.98 | 101.73 | 97.62 | yes | — |
| 0.75 | 77.86 | 74.71 | yes | — |
| 0.50 | 51.90 | 49.81 | yes | — |
| 0.25 | 25.95 | 24.90 | yes | — |
| 0.10 | 10.38 | 9.96 | yes | — |
| 0.71 | — | — | — | no (acc 73.70 > S0, while min 70.73 < S0) |
| 0.705 | — | — | — | yes (acc 73.18 < S0 ≤ 73.47) |

The check's operand is driven past the new limit by the resize itself, not by inserting. No insert happens between the resize and the reading, so the check is the only trigger in the eviction-thread-disabled cases.

**B2d. Observables and instruments.** For each case, read through the public API immediately before and after `setMaxSize`:

- `getCurrentSize()` (the check's `size`, `:885-887`)
- `acceptableSize()` (`:1156`)
- `getMaxSize()`
- `getStats().getEvictionCount()` (eviction runs) and `getStats().getEvictedCount()` (blocks)
- `getBlockCount()`

Print one CSV line per case: `RESULT,case,r,M,S0,acc,min,S1,runsDelta,evictedBlocks,count0,count1`.

In the asynchronous case, poll `getCurrentSize()` every 10 ms for up to 15 s and record the time until `S ≤ min + 65.7 KB`.

Optional: live heap after `System.gc()` from `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`, before and after. This is only indicative, because the test drops its own references to the `Blk` objects after inserting them.

Not observable directly: `evictionInProgress` (package-private `isEvictionInProgress()` is visible from the same package; log it).

**B2e. Procedure.**

1. Write `TestLruSetMaxSizeCap` with:
   - `@Test` methods `fullCacheShrink()`, covering each full-cache `r` with a fresh cache and the eviction thread off;
   - `boundary()`, covering `r` = 0.71 and 0.705 with fresh 70 % caches. After the 0.71 resize, also insert nothing and re-read `S` after 1 s;
   - `asyncThread()`, with the eviction thread on and `r` = 0.50.
   
   Call `cache.shutdown()` at the end of each case.
2. Run: `mvn -pl hbase-server test -Dtest=TestLruSetMaxSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`.
3. Collect the `RESULT` lines from `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.io.hfile.TestLruSetMaxSizeCap-output.txt`.
4. Run the positive-control method `insertControl()`: a fresh cache of max `r·M` with `r = 0.50`, with 2 000 blocks inserted (131 MB > 0.5·M). Record the final `S`.

**B2f. Predictions.**

- **r = 1.00:** `S1 = S0`, `runsDelta = 0`, evicted 0.
- **r ∈ {0.98, 0.75, 0.50, 0.25, 0.10}:** `runsDelta = 1`, and `min − 65.7 KB < S1 ≤ min`. In MB: ≤ 97.62, ≤ 74.71, ≤ 49.81, ≤ 24.90, ≤ 9.96. Evicted blocks ≈ `ceil((S0 − min)/65.7 KB)`, about 94, 444, 822, 1 201 and 1 429, ±1.
  - Hence `S1 < acc(r)` always.
  - All blocks are single-priority, the multi and memory buckets are empty with negative overflow, and the single bucket is freed last with the whole `bytesToFree` (`:740-756`).
- **r = 0.71:** `S1 = S0` (about 73.4 MB, above `min` = 70.73 MB), `runsDelta = 0`. S is unchanged 1 s later.
- **r = 0.705:** `runsDelta = 1`, `S1 ≤ floor(0.95·0.705·M) = 70.23 MB`.
- **Async, r = 0.50:** `S ≤ 49.81 MB` within < 1 s. That is far less than the 10-s periodic wake-up, which shows the check's `notifyAll` triggered it.
- **Positive control:** final `S ≤ acc(0.5·M) = 51.90 MB`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Full-cache shrinks: `runsDelta = 1` and `S1 ≤ 0.95·r·M` | Claim holds: the check fires and eviction caps the accounted size at the new min |
| `r = 1.00` and `r = 0.71`: no eviction, S unchanged | The check is the gate: the resize alone evicts only when `S > 0.99·r·M` (expected) |
| Any full-cache shrink with `runsDelta = 0`, or `S1 > acc(r)` | **Claim wrong**: the resize does not cap the cache |
| `runsDelta = 1` but `min < S1 ≤ acc` | Partial: eviction ran but freed less than `bytesToFree` (bucket overflow limits). The cap holds at the acceptable level, not at min |
| Async case takes about 10 s | The check's trigger did not reach the thread; the periodic wake-up enforced the cap instead (the mechanism differs from the trace) |
| Positive control `S > 51.90 MB` | The test harness or accounting is broken; discard the run |

**B2h. Controls.**

- `r = 1.00` (a resize with no shrink) and `r = 0.71` (a shrink that stays under the new acceptable size) rule out "any `setMaxSize` call evicts".
- The insert-only control confirms the stub blocks are accounted as expected.
- With the eviction thread off and no inserts after the resize, nothing but the check at `:352` can start an eviction.
- Fresh caches per case avoid carry-over.

### B3. Cluster tier

**B3a. Environment and build.**

- **Host and daemons:** one Linux host with ≥ 8 GB free RAM and ≥ 15 GB free local disk at `/mydata/<run>`. Pseudo-distributed mode on the local filesystem: HBase-managed ZooKeeper, one HMaster, one RegionServer.
- **Build** from the local copy (B2a):
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/<run>/` → `HB=/mydata/<run>/hbase-2.6.7`.
- **Tuner jar.** It lets the tester set the block-cache fraction online, deterministically. It is the same pattern as `TestHeapMemoryManager.CustomHeapMemoryTuner`. Put it at `/mydata/<run>/tuner/verify/FileHeapMemoryTuner.java`:

```java
package verify;
import java.nio.file.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
public class FileHeapMemoryTuner implements HeapMemoryTuner {
  private Configuration conf; private String last = "";
  public Configuration getConf() { return conf; }
  public void setConf(Configuration c) { conf = c; }
  public TunerResult tune(TunerContext ctx) {
    try {
      String s = new String(Files.readAllBytes(Paths.get(conf.get("verify.tuner.file"))), "UTF-8").trim();
      if (s.isEmpty() || s.equals(last)) return new TunerResult(false);
      last = s;
      TunerResult r = new TunerResult(true);
      r.setBlockCacheSize(Float.parseFloat(s));
      r.setMemStoreSize(ctx.getCurMemStoreSize());   // memstore unchanged
      return r;
    } catch (Exception e) { return new TunerResult(false); }
  }
}
```

  Build it with `cd /mydata/<run>/tuner && javac -cp "$($HB/bin/hbase classpath)" verify/FileHeapMemoryTuner.java && jar cf verify-tuner.jar verify/*.class && cp verify-tuner.jar $HB/lib/`.
- **`$HB/conf/hbase-env.sh`:**
  - `export JAVA_HOME=<jdk8>`
  - `export HBASE_LOG_DIR=/mydata/<run>/logs`
  - `export HBASE_PID_DIR=/mydata/<run>/pids`
  - `export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"`
  - `export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseParallelGC"`. `-Xms` = `-Xmx` keeps committed = max, so heap occupancy is stable.
  - `export HBASE_MANAGES_ZK=true`
- **`$HB/conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file:///mydata/<run>/hbase`
  - `hbase.wal.dir=file:///mydata/<run>/wal`
  - `hbase.tmp.dir=/mydata/<run>/tmp`
  - `hbase.zookeeper.property.dataDir=/mydata/<run>/zk`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hfile.block.cache.size=0.4`
  - `hfile.block.cache.size.min.range=0.05`, `hfile.block.cache.size.max.range=0.4`
  - `hbase.regionserver.global.memstore.size=0.4`, `hbase.regionserver.global.memstore.size.min.range=0.39`, `hbase.regionserver.global.memstore.size.max.range=0.4` (the memstore range must differ from its initial value or tuning stays off, `HeapMemoryManager.java:159-164`)
  - `hbase.regionserver.heapmemory.tuner.class=verify.FileHeapMemoryTuner`
  - `hbase.regionserver.heapmemory.tuner.period=5000`
  - `verify.tuner.file=/mydata/<run>/bc-target`
  - `hbase.heap.occupancy.low_water_mark=1.0`. Used/committed cannot exceed 1, so tuning is never paused by the alarm (`HeapMemoryManager.java:289-316`).
  
  Start-up checks pass: `MemorySizeUtil.validateRegionServerHeapMemoryAllocation` gives 40+40+20 = 100 ≤ 100. `checkHeapMemoryLimits` gives 40+5+20 and 39+40+20, both ≤ 100.

**B3b. Knobs.**

- The block-cache fraction `f`, written to `/mydata/<run>/bc-target`. It is applied online by the tuner within one period (5 s); no restart is needed.
- Sequence: `0.40` (no change: the tuner returns no-op while the file is empty or unchanged; first write `0.40` as the control), then `0.30`, `0.20`, `0.10`.
- Every step stays within the ranges and the 100 % rule. For example, 40 + 10 + 20 ≤ 100, and float truncation is fine.
- Separate positive-control run: restart with `hfile.block.cache.size=0.10` and no tuner keys. This is a static cap known to bind through `cacheBlock` (`LruBlockCache.java:445`).

**B3c. Workload.**

- `H` = RegionServer `heapMax`. It is read from the RS log line `Allocating BlockCache size=…` (`BlockCacheFactory.java:145`), which gives `M0 = 0.4·H`. Expect `H ≈ 3.8 GB` with ParallelGC (one survivor space is excluded from `getMax`), so `M0 ≈ 1.5 GB`.
- **Load:** `$HB/bin/hbase pe --nomapred --presplit=4 --rows=3000000 --valueSize=1000 sequentialWrite 1`. That is about 3.0 GB of values; about 3.3 GB of HFiles plus WAL on `/mydata`. Then `echo "flush 'TestTable'; major_compact 'TestTable'" | $HB/bin/hbase shell -n` and wait until compaction finishes (the RS UI shows no compactions queued).
- **Warm:** `$HB/bin/hbase pe --nomapred --rows=3000000 --caching=500 scan 1`. It scans the whole table with `cacheBlocks=true` (PE default, `PerformanceEvaluation.java:764`). Data (~3.3 GB) > `M0` (~1.5 GB), so the cache fills to `[0.95, 0.99]·M0` and churns.
- **Phase A, idle resize:** after the warm scan ends, write each `f` and wait 30 s with no client traffic.
- **Phase B, resize under load:** run the scan in a loop (`while :; do hbase pe … scan 1; done`, killed after the phase) and step `f` again: 0.40 → 0.30 → 0.20 → 0.10, 120 s per step.
- Duration: about 15 min of load, about 5 min of warm-up, about 10 min of steps.

**B3d. Observables and instruments.**

1. **JMX**, every 2 s: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`. Read `blockCacheSize`, `blockCacheFreeSize`, `blockCacheCount` and `blockCacheEvictionCount`. Derive the current max as `blockCacheSize + blockCacheFreeSize` (`getFreeSize = max − current`, `LruBlockCache.java:903-905`). Values can be stale by up to the metrics2 JMX cache period (about 10 s).
2. **RS log:** `grep "Setting block cache heap size to" $HBASE_LOG_DIR/*regionserver*.log` gives the exact `newBlockCacheSize` and the time `setMaxSize` was called (`HeapMemoryManager.java:401-404`). `Starting, tuneOn=true` confirms the tuner is active (`:202`).
3. **Live heap**, 20 s after each step (idle phase): `jcmd <rs-pid> GC.class_histogram > hist-<f>.txt`. This forces a full GC. Read the `[B` total bytes and the `org.apache.hadoop.hbase.io.hfile.HFileBlock` instance count. Also read `jcmd <rs-pid> GC.run; jstat -gc <rs-pid>` (OU = old-gen used).
4. **RS pid:** `cat /mydata/<run>/pids/hbase-*-regionserver.pid`.

Not observable directly: whether eviction was triggered by the check or by the 10-s thread wake-up. Use timing: with the check, the drop starts at the log timestamp; without it, up to 10 s later. JMX staleness blurs this, so the unit tier is the authority on the trigger.

**B3e. Procedure.**

1. Build, configure and install the tuner jar (B3a). `mkdir -p /mydata/<run>/{hbase,wal,tmp,zk,logs,pids}`; `: > /mydata/<run>/bc-target`.
2. `$HB/bin/start-hbase.sh`. `jps` should show HMaster, HRegionServer and HQuorumPeer. Check `tuneOn=true` and note `M0` and `H` from the log.
3. Load, flush, major-compact, then the warm scan (B3c). Start the JMX sampler: `while :; do date +%s; curl -s …; sleep 2; done > jmx.log &`.
4. Record a baseline histogram (`hist-0.40-pre.txt`).
5. **Phase A:** write `0.40` → wait 30 s. Then write `0.30` → wait 30 s → histogram. Repeat for `0.20` and `0.10`.
6. Write `0.40` (the cache grows back to max 0.4·H only as blocks are re-read). Then run **Phase B** with the scan loop as in B3c.
7. Stop the loop and the sampler. Run `$HB/bin/stop-hbase.sh`, then `jps` (none of HMaster, HRegionServer or HQuorumPeer is left).
8. **Positive control:** set `hfile.block.cache.size=0.10` and remove the range and tuner keys. Run `start-hbase.sh`, then the warm scan only (the table persists in `/mydata/<run>/hbase`). Sample JMX for 5 min, take a histogram, `stop-hbase.sh`, `jps`.

**B3f. Predictions** (`H` and `M0` from step 2; `M(f) = f·H` is the logged `newBlockCacheSize`):

- **Before shrink:** `blockCacheSize ∈ [0.95, 0.99]·M0`, about 1.43–1.50 GB.
- **Phase A, `f = 0.40` (control):** no `Setting block cache heap size` line is logged (unchanged file → no-op; even if logged, size is not > 0.99·M0). `blockCacheSize` and `blockCacheEvictionCount` are unchanged.
- **Phase A, `f = 0.30 / 0.20 / 0.10`:** within one JMX refresh of the log line, `blockCacheSize ≤ 0.95·M(f) + 64 KB`, i.e. ≤ about 1.08 / 0.72 / 0.36 GB at H = 3.8 GB. `blockCacheEvictionCount` rises. `blockCacheFreeSize + blockCacheSize = M(f)`.
- **Phase A, live heap:** `[B` bytes in the histogram drop by about the evicted amount (`S_before − 0.95·M(f)`), about 0.4 / 0.36 / 0.36 GB per step, ±10 %. The `HFileBlock` count falls in proportion to `blockCacheCount`.
- **Phase B:** at every sample, `blockCacheSize ≤ 0.99·M(f) + 64 KB × (scan handlers)` and never above `1.188·M(f)`.
- **Positive control:** `blockCacheSize ≤ 0.99·0.10·H` (about 0.38 GB), steady.
- **What would show the claim wrong:**
  - after a logged resize to `M(f)`, `blockCacheSize` stays above `0.99·M(f)` for more than 20 s while idle;
  - under load, any sample above `1.188·M(f)`;
  - live `[B` bytes not falling after a large shrink, beyond what in-flight RPCs can hold. When idle, that is ≈ 0.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Size drops to ≤ 0.95·M(f) right after each logged resize; heap `[B` drops by about the evicted bytes | Claim holds: the resize caps both the accounting and the real heap |
| Drop happens, but only about 10 s after the log line | The cap holds, but through the eviction thread's periodic wake-up, not the check's trigger (cross-check with the unit tier's async case) |
| Accounting drops but the `[B` bytes do not | The cap governs accounting only. Something else holds the evicted blocks (references); investigate before concluding |
| Size stays > 0.99·M(f) while idle for > 20 s, or exceeds 1.188·M(f) under load | **Claim wrong** |
| No `Setting block cache heap size` line after writing f | The resize was never issued (tuner off, range clamp, the 100 % rule, or the occupancy alarm). Not a test of the claim; fix the setup |
| Positive control not ≤ 0.99·0.10·H | Instruments or configuration are wrong; discard the run |

**B3h. Controls.**

- The `f = 0.40` step: the same path with no shrink.
- The static `hfile.block.cache.size=0.10` run: a cap known to bind, the same workload and instruments.
- The idle phase removes the `cacheBlock`-triggered evictions, so only the resize (and the 10-s wake-up) can evict.
- `-Xms` = `-Xmx` with a full GC before each histogram removes heap-sizing and garbage noise.
- A single RegionServer separate from the master means there is only one L1 cache in the measured JVM.
- No BucketCache is configured (`hbase.bucketcache.ioengine` unset), so all cached blocks are in the L1.

**B4. Risks and cleanup.**

- **Disk:** about 3.3 GB of HFiles plus WAL and about 3 GB of compaction temporaries, all under `/mydata/<run>`. Check `df -h /mydata` (need ≥ 15 GB). Nothing goes on shared storage; the build is in `/mydata/<run>/hbase-src`, not the shared tree.
- **Memory:** RS 4 GB + master 1 GB + ZK + PE client (default heap) ≈ 6.5 GB.
- **Ports:** 2181, 16000/16010, 16020/16030. Check they are free (`ss -ltn`) before starting.
- **Cleanup:**
  1. Kill the scan loop and the JMX sampler (`pkill -f PerformanceEvaluation`; `kill %1`).
  2. `$HB/bin/stop-hbase.sh`, then `jps`. If anything is left: `$HB/bin/hbase-daemon.sh stop regionserver|master|zookeeper`, then `kill <pid>`.
  3. The unit tier leaves no process after surefire exits; check `jps` for stray `surefirebooter` processes.
  4. Remove `/mydata/<run>/{hbase,wal,tmp,zk}` when done. Keep logs, `jmx.log` and the histograms for the results file.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruCachedBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/Cacheable.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/ResizableBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java (grep only)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (startHeapMemoryManager)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (block cache getters)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (class declaration)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsHeapMemoryManagerSource.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruBlockCache.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options)
- bin/hbase, conf/hbase-env.sh, conf/hbase-site.xml, pom.xml (surefire settings)
- https://issues.apache.org/jira/browse/HBASE-5349

## D. Stage-4 feedback

none yet
