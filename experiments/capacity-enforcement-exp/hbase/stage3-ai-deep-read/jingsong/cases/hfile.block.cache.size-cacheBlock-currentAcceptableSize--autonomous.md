# hfile.block.cache.size — verification solution  <!-- file: cases/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`LruAdaptiveBlockCache.java:550`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L550): `if (newSize > currentAcceptableSize && !evictionInProgress) { runEviction(); }` in `cacheBlock(BlockCacheKey, Cacheable, boolean)` |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The check at line 550 starts eviction down to `minSize` (0.95 x maxSize) whenever the accounted heap size of the on-heap AdaptiveLRU block cache passes `acceptableSize` = floor(maxSize x 0.99), maxSize = `hfile.block.cache.size` x max heap; the companion hard check at line 524 rejects inserts at 1.2 x acceptable, so cache heap is bounded at about 1.19 x maxSize transiently and at most 0.99 x maxSize at rest. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hfile.block.cache.size` (primary, the key a user tunes to size the L1 block cache).
- **Kind:** configuration key (fraction of max heap).
- **Declared:** `HConstants.HFILE_BLOCK_CACHE_SIZE_KEY` at
  [`HConstants.java:1064`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1064),
  default `HFILE_BLOCK_CACHE_SIZE_DEFAULT = 0.4f` at `HConstants.java:1066`;
  `hbase-default.xml:1014-1021` also says `0.4`. They agree, so there is no conflict.
- **Unit:** fraction of the JVM max heap (`MemoryMXBean.getHeapMemoryUsage().getMax()`, i.e. about `-Xmx`); the derived limit is in bytes.
- **Derivation of the limit operand `currentAcceptableSize`:**
  `MemorySizeUtil.getOnHeapCacheSize(conf)` (`MemorySizeUtil.java:304-329`) gives
  `maxSize = heapMax x hfile.block.cache.size` (`:327`). The other inputs to the operand are:
  - `hfile.block.cache.memory.size` (`HConstants.java:1071`, absolute bytes such as `200m`). If set, it
    takes precedence over the fraction (`MemorySizeUtil.java:274-277`, `:326-327`; `hbase-default.xml:1022-1029`).
  - `hfile.onheap.block.cache.fixed.size` (`HConstants.java:1078-1080`, default 0L). It overrides
    when it is positive and smaller than the fraction (`MemorySizeUtil.java:319-324`).
  - `hbase.lru.blockcache.acceptable.factor`, declared at
    [`LruAdaptiveBlockCache.java:152-153`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L152-L153).
    Its default is `DEFAULT_ACCEPTABLE_FACTOR = 0.99f` (`:183`), read at `:335`. It has no `hbase-default.xml` entry, so the Java default applies.
  - `hbase.lru.blockcache.min.factor` (`:147`, default 0.95 `:182`) sets the eviction target.
  - `hbase.lru.blockcache.hard.capacity.limit.factor` (`:158-159`, default 1.2 `:190`) sets the hard
    reject level.
  - The constructor enforces `min < acceptable < 1` (`:388-393`).
  - `acceptableSize() = floor(maxSize x acceptableFactor)` (`:1301-1303`).
- **Policy gate:** this class is used only when `hfile.block.cache.policy=AdaptiveLRU`
  (`BlockCacheFactory.java:50-51`, default `LRU`; `:153-154`). With the default policy the
  RegionServer uses `LruBlockCache`, not this class.
- **How to set:** `hbase-site.xml` on the RegionServer (the client is not involved). The value is read once,
  when the block cache is constructed at RegionServer start (`HRegionServer.java:691-696`), so a change needs a
  RegionServer restart. `LruAdaptiveBlockCache` is not a configuration observer, so `update_config` has no effect.
  `setMaxSize` (`LruAdaptiveBlockCache.java:441-446`) is called only by the `HeapMemoryManager` tuner
  (`HeapMemoryManager.java:404`). The tuner is off unless `hfile.block.cache.size.min.range/max.range` are set (`:166-167`).
- **Heap-split guard:** at startup, memstore % plus block cache % must be at most 100 - 20 % (min free heap)
  (`MemorySizeUtil.java:95-121`, `HConstants.java:1095`, called at `HRegionServer.java:637`).
  With the default memstore fraction 0.4, `hfile.block.cache.size` above 0.4 fails startup.
- **Reader:** the RegionServer, and HMaster only if it carries tables (`HRegionServer.java:691-696`).

**A2. What it caps.** RegionServer **JVM heap** held by the L1 block cache: cached HFile blocks
(data, index, bloom, meta). The compared quantity is `size`, an `AtomicLong` (`:241`) that starts at the
structure overhead (`:408-409`, `calculateOverhead` `:1201-1206`). It is increased by
`LruCachedBlock.heapSize()` on every insert (`updateSizeMetrics` `:593-604`) and decreased on every eviction
(`:701`). Per block, `heapSize()` = aligned key size + aligned `HFileBlock.heapSize()` (fixed overhead +
buffer capacity, `HFileBlock.java:719-727`) + `PER_BLOCK_OVERHEAD` (`LruCachedBlock.java:35-37`, `:62-63`).
Blocks are always held on heap: off-heap or shared blocks are deep-cloned onto heap before caching
(`asReferencedHeapBlock` `:467-477`, `:538`).

**A3. Mechanism.**

1. `cacheBlock` (`:491`) first drops some data blocks only when the adaptive feature has lowered
   `cacheDataBlockPercent` (`:497-502`). The feature is off by default: count limit `Integer.MAX_VALUE`, `:205`.
   It also drops blocks larger than `hbase.lru.max.block.size` (16 MB default, `:505-514`).
2. It reads `currentSize = size.get()` and computes `currentAcceptableSize = acceptableSize()` and
   `hardLimitSize = (long)(1.2 x acceptable)` (`:521-523`).
3. **Hard check** `:524`: `if (currentSize >= hardLimitSize)` counts a failed insert (`:525`),
   starts eviction if none is running, and **returns without caching**.
4. Otherwise it clones the block to heap if needed (`:538`), adds its heap size to `size` (`:540`) and puts it in
   the map (`:541`).
5. **The target check** at
   [`LruAdaptiveBlockCache.java:550`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L550):
   `if (newSize > currentAcceptableSize && !evictionInProgress) runEviction();`
   - **True:** `runEviction()` (`:723-729`) calls `evict()` inline when there is no eviction thread (tests only). In
     production it calls `EvictionThread.evict()` (`:1124-1128`), which does `notifyAll()` and returns at once.
     The insert that crossed the line stays cached.
   - **False:** below acceptable, or an eviction is already running. Nothing happens and the block stays.
6. `evict()` (`:744-865`) takes the lock with `tryLock` (`:747`; a concurrent call returns 0) and computes
   `bytesToFree = size - minSize()` (`:756`, minSize = 0.95 x maxSize at `:1305-1307`). It sorts blocks into
   single, multi and memory buckets and frees least-recently-used blocks per bucket (`:776-846`, `BlockBucket.free` `:904-921`).
   `evictBlock` removes the block from the map, subtracts its size and releases the buffer refcount (`:691-718`).
7. The eviction thread also wakes every 10 s on its own (`:1028`), so even a missed notification is followed by an
   eviction within 10 s.

**Overshoot paths:**

- Between notification and the eviction thread running, inserts continue up to the hard limit
  1.2 x 0.99 = 1.188 x maxSize. One more block per concurrent inserter can be added, because `currentSize` is read
  before the add (`:521`, `:540`) without a lock.
- `evictBlock` releases the buffer's refcount. A block still referenced by an in-flight RPC or scanner (retained at
  `getBlock` `:617-624`) stays live on heap after leaving the accounting until the reader releases it. Freed blocks
  then wait for GC.
- The accounting is an estimate (`ClassSize`). The map overhead is pre-charged for `1.2 x maxSize/blockSize`
  entries (`:1201-1206`), not the real entry count.

**Bypass (in the sense of lowering usage):** the adaptive heavy-eviction mode only skips caching (`:497-502`); it can
lower usage, never raise it.

**A4. Other consumers.** The following share the RegionServer heap but sit outside this constraint:

- memstores (`hbase.regionserver.global.memstore.size`, default 0.4);
- RPC call queue and request/response buffers;
- scanner `Result` buffers;
- the `ByteBuffAllocator` pool, which is off-heap or direct by default, so it does not count against heap;
- blocks pinned by in-flight readers after eviction;
- the MOB file cache;
- the L2 `BucketCache` if `hbase.bucketcache.ioengine` is set (heap or off-heap). It is a separate cache with its own
  size and is not configured here;
- all other RegionServer and HMaster objects.

With `LruBlockCache` (the default policy) the same keys feed a different class, which is not covered by this case.

**A5. Evidence beyond the source.**

- HBASE-23887 (https://issues.apache.org/jira/browse/HBASE-23887): the adaptive LRU feature. It is referenced in the
  class Javadoc (`:136`) and was not fetched.
- Existing unit test `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveBlockCache.java`.
  `testCacheEvictionSimple` (`:228-262`) asserts that after inserts past acceptable, heapSize < maxSize x acceptable,
  using `CachedItem`s that report sizes without holding memory (`:880-924`).
- No external documentation was relied on.

## B. Verification solution

**B1. Claim under test.** With `hfile.block.cache.policy=AdaptiveLRU`, the block cache's accounted size
(`size`, exposed as `blockCacheSize`) never exceeds 1.188 x maxSize (+ one block per concurrent inserter). After
inserts stop and the eviction thread has run, it is at most 0.99 x maxSize, where maxSize = `hfile.block.cache.size` x heapMax.
The RegionServer heap retained by the cache (post-full-GC used heap above baseline) follows this accounted size within
±15 %, and so scales linearly with `hfile.block.cache.size`. The claim is wrong if `blockCacheSize` or the retained
heap grows past these bounds, or does not scale with the key.

### B2. Unit tier

**B2a. Environment and build.**

- Linux, JDK 8, Maven 3.5+.
- Copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ /mydata/$USER-s4/hbase-src/`. Work only in that copy.
- Build: `cd /mydata/$USER-s4/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestAdaptiveLruAcceptableCap.java`.
  It must be in the same package, to reach the package-private `acceptableSize()`, `isEvictionInProgress()` and
  `LRU_HARD_CAPACITY_LIMIT_FACTOR_CONFIG_NAME`.
- JVM: the surefire fork with `-Dsurefire.Xmx=1g` (`pom.xml:725-743`). The test prints `heapMax` as the JVM reports it.

> **A1 (stage 4, 2026-12-08) — unit environment and build (replaces the three build bullets above and B2e step 2).**
> Node `pc99`, JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64`), Maven 3.6.3 online. The source copy is made with
> `copy-source.sh pc99:$R/src` (`$R=/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-run1`), not
> `rsync ~/hbase-2.6.7`; there is **no** `mvn install` (it would overwrite the shared `~/.m2` 2.6.7 artifacts; the node's
> `~/.m2` already holds the build). The test runs from the copy as
> `mvn -B -pl hbase-server test -Dtest=TestAdaptiveLruAcceptableCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=1g -DfailIfNoTests=false`
> (`unit-run.sh run`). Surefire's JVM options come from `hbase-surefire.argLine` (`pom.xml:739-743`): `-Xmx1g -Xms1000m`, no GC flag,
> so Parallel GC on JDK 8; the test prints the heap max and the GC names (`ENV` line). Pass/fail is read from the surefire
> counts, not Maven's exit code.

**B2b. Knobs.**

- **K1:** `hfile.block.cache.size` ∈ {0.05, 0.10, 0.20}. These give three distinct maxSizes (about 51/102/205 MiB at 1 GiB
  heap), small enough that 3 x maxSize of real blocks fits in 1 GiB.
- **K2** (at K1 = 0.10): `hbase.lru.blockcache.acceptable.factor` / `min.factor` ∈ {0.99/0.95 (default), 0.80/0.70}.
  This moves the operand of the check itself.
- All are set on the `Configuration` passed to the factory or constructor. Policy is `hfile.block.cache.policy=AdaptiveLRU`.

**B2c. Workload.** Single thread inserting distinct keys, `n = 3 x maxSize / 65536` blocks of 64 KiB (each accounts for
about 65.7 KB with key + `PER_BLOCK_OVERHEAD`). Total inserted is about 3.0 x maxSize, so `acceptableSize` (0.99 x) is passed
at about a third of the way, and repeatedly after that. There are three modes:

- **(S) sync:** `new LruAdaptiveBlockCache(m, 65536, false, conf)`, so eviction is inline at `:550`. The check is observed
  without thread timing.
- **(A) async:** the production path, `BlockCacheFactory.createBlockCache(conf)` with the eviction thread. The hard limit
  `:524` comes into play.
- **(R) real heap:** async mode with real `HFileBlock`s holding 64 KiB `byte[]`s, to compare accounted size with retained heap.

**B2d. Observables and instruments.**

- After every `cacheBlock` return: `cache.getCurrentSize()` (the operand `size`), tracked as `maxSeen`.
- End values: `getCurrentSize()`, `getStats().getEvictionCount()`, `getStats().getFailedInserts()`, `getBlockCount()`.
- Mode R: post-GC used heap from `MemoryMXBean` (3 x `System.gc()` + 200 ms sleep), before cache creation and after the run.
- Not observable: the transient value of `newSize` between `:540` and the eviction in mode S. The check
  happens inside `cacheBlock`, so the after-return sample is at most acceptable.

**B2e. Procedure.**

1. Create the test file:

```java
package org.apache.hadoop.hbase.io.hfile;

import static org.apache.hadoop.hbase.io.ByteBuffAllocator.HEAP;

import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.io.util.MemorySizeUtil;
import org.apache.hadoop.hbase.nio.ByteBuff;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestAdaptiveLruAcceptableCap {
  static final int ITEM = 64 * 1024;

  /** Reports ITEM bytes to the cache, holds none. */
  static final class FakeBlock implements Cacheable {
    public long heapSize() { return ClassSize.align(ITEM); }
    public int getSerializedLength() { return 0; }
    public CacheableDeserializer<Cacheable> getDeserializer() { return null; }
    public void serialize(ByteBuffer d, boolean b) { }
    public BlockType getBlockType() { return BlockType.DATA; }
  }

  static HFileBlock realBlock() {
    byte[] arr = new byte[HConstants.HFILEBLOCK_HEADER_SIZE + ITEM];
    return new HFileBlock(BlockType.DATA, ITEM, ITEM, -1,
      ByteBuff.wrap(ByteBuffer.wrap(arr, 0, ITEM)), HFileBlock.FILL_HEADER, -1, 52, -1,
      new HFileContextBuilder().build(), HEAP);
  }

  static Configuration conf(String f, String acc, String min) {
    Configuration c = HBaseConfiguration.create();
    c.set(BlockCacheFactory.BLOCKCACHE_POLICY_KEY, "AdaptiveLRU");
    c.set(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, f);
    if (acc != null) {
      c.set("hbase.lru.blockcache.acceptable.factor", acc);
      c.set("hbase.lru.blockcache.min.factor", min);
    }
    return c;
  }

  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  void run(String label, Configuration c, char mode) throws Exception {
    long heapMax = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax();
    long m = MemorySizeUtil.getOnHeapCacheSize(c);
    long used0 = mode == 'R' ? usedAfterGc() : 0;
    LruAdaptiveBlockCache cache = mode == 'S'
      ? new LruAdaptiveBlockCache(m, ITEM, false, c)
      : (LruAdaptiveBlockCache) BlockCacheFactory.createBlockCache(c);
    long acc = cache.acceptableSize();
    long hard = (long) (c.getFloat(
      LruAdaptiveBlockCache.LRU_HARD_CAPACITY_LIMIT_FACTOR_CONFIG_NAME, 1.2f) * acc);
    long n = 3 * m / ITEM, maxSeen = 0;
    for (long i = 0; i < n; i++) {
      Cacheable b = mode == 'R' ? realBlock() : new FakeBlock();
      cache.cacheBlock(new BlockCacheKey("f-" + label, i * ITEM), b);
      maxSeen = Math.max(maxSeen, cache.getCurrentSize());
    }
    if (mode != 'S') { // let the eviction thread finish (it also self-wakes every 10 s)
      long deadline = System.currentTimeMillis() + 15000;
      while (System.currentTimeMillis() < deadline
        && (cache.isEvictionInProgress() || cache.getCurrentSize() > acc)) {
        Thread.sleep(100);
      }
    }
    long end = cache.getCurrentSize();
    long used1 = mode == 'R' ? usedAfterGc() : 0;
    System.out.println(String.format(
      "READING,%s,%c,heapMax=%d,m=%d,acc=%d,hard=%d,n=%d,maxSeen=%d,end=%d,"
        + "evictions=%d,failedInserts=%d,blocks=%d,heapDelta=%d",
      label, mode, heapMax, m, acc, hard, n, maxSeen, end,
      cache.getStats().getEvictionCount(), cache.getStats().getFailedInserts(),
      cache.getBlockCount(), used1 - used0));
    cache.shutdown();
  }

  @Test public void sync005() throws Exception { run("f0.05", conf("0.05", null, null), 'S'); }
  @Test public void sync010() throws Exception { run("f0.10", conf("0.10", null, null), 'S'); }
  @Test public void sync020() throws Exception { run("f0.20", conf("0.20", null, null), 'S'); }
  @Test public void syncAcc080() throws Exception { run("f0.10-acc0.80", conf("0.10", "0.80", "0.70"), 'S'); }
  @Test public void async005() throws Exception { run("f0.05", conf("0.05", null, null), 'A'); }
  @Test public void async010() throws Exception { run("f0.10", conf("0.10", null, null), 'A'); }
  @Test public void async020() throws Exception { run("f0.20", conf("0.20", null, null), 'A'); }
  @Test public void real010() throws Exception { run("f0.10", conf("0.10", null, null), 'R'); }
  @Test public void real020() throws Exception { run("f0.20", conf("0.20", null, null), 'R'); }
  @Test public void ctrlNoCap() throws Exception { // positive control, see B2h
    Configuration c = conf("0.20", null, null);
    long m = MemorySizeUtil.getOnHeapCacheSize(c);
    LruAdaptiveBlockCache cache = new LruAdaptiveBlockCache(m, ITEM, false, c);
    long n = m / 2 / ITEM; // half of maxSize: below acceptable
    for (long i = 0; i < n; i++) cache.cacheBlock(new BlockCacheKey("ctl", i * ITEM), new FakeBlock());
    System.out.println("READING,ctrl,S,m=" + m + ",size=" + cache.getCurrentSize()
      + ",evictions=" + cache.getStats().getEvictionCount() + ",blocks=" + cache.getBlockCount());
    cache.shutdown();
  }
}
```

2. Run: `mvn -pl hbase-server test -Dtest=TestAdaptiveLruAcceptableCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=1g`.
3. Collect: `grep -h '^READING' hbase-server/target/surefire-reports/*TestAdaptiveLruAcceptableCap*-output.txt`
   (or the console if output is not redirected).

> **A2 (stage 4, 2026-12-08) — harness (B2e step 1).** The class above is run with the same knobs, arms, workload and
> observables, but as **one ordered `@Test`** (JUnit 5 does not run methods in declaration order): ENV line, a **discarded
> warm-up arm W** (mode R at f = 0.10; heap baselines are taken only after it, lessons of orders 2/7), then S 0.05/0.10/0.20,
> S acc 0.80/min 0.70, A 0.05/0.10/0.20, R 0.10/0.20, ctrl. Changes that do not move any prediction: `usedAfterGc()` also runs
> `System.runFinalization()` (order 3); `LruAdaptiveBlockCache.shutdown()` throws `NullPointerException` for a cache built
> without an eviction thread (`:1343`, every mode-S cache and ctrl; the filed class would error in those five tests), so it
> is caught and printed (`SHUTDOWN_NPE`); each READING line also prints `O`, `min` (via reflection on `minSize()`), `s` (the
> accounted step of the first insert), `afterLoop`, `evictedBlocks`, `pct` (= `getCacheDataBlockPercent()`), `used0/used1`;
> mode S prints a `SYNC` line counting, per insert, the crossings of `currentAcceptableSize` (`before + s > acc`), the
> returns where the size fell (the inline eviction), the post-eviction sizes and any return above acc; mode R prints a
> `RELEASE` line (heap freed when the cache is dropped, recorded only). The class is `TestAdaptiveLruAcceptableCap.java` in the
> stage-4 harness folder; `analyze.py` applies the bands of A3/A4 and was checked on known-answer inputs before any reading.

**B2f. Predictions.** Let `m` be the printed maxSize, `acc = floor(0.99 m)`, `min = floor(0.95 m)`, `s` about 65.7 KB.

| Run | maxSeen | end | evictions | other |
|---|---|---|---|---|
| S, f = 0.05/0.10/0.20 | ≤ acc, ≥ min | ∈ [min, acc] | about (3.0 − 0.99)/(0.04 + s/m) ≈ 48–50, nearly independent of f | failedInserts = 0; `m` ratio across f is 1 : 2 : 4 |
| S, acc 0.80 / min 0.70 | ≤ 0.80 m, ≥ 0.70 m | ∈ [0.70 m, 0.80 m] | about (3.0 − 0.80)/0.10 ≈ 22 | the operand, not just maxSize, moves the bound |
| A, f = 0.05/0.10/0.20 | ≤ hard + s = 1.188 m + 66 KB (and ≥ acc) | ≤ acc | ≥ 1 | failedInserts ≥ 0 (non-zero only if the thread lagged to the hard limit) |
| R, f = 0.10/0.20 | as A | ≤ acc | ≥ 1 | heapDelta within ±15 % of `end`; heapDelta(0.20)/heapDelta(0.10) ≈ 2 |
| ctrl | — | ≈ 0.5 m + overhead | 0 | blocks = n: below acceptable nothing is evicted |

> **A3 (stage 4, 2026-12-08) — exact unit bands, retained copies and allowances (amends B2f/B2g; derived from source before
> any reading).**
> - *Arithmetic as the code does it:* `m = (long)(heapMax x f)` in float (`MemorySizeUtil.java:327`); `acc` and `min` =
>   `(long)Math.floor(m x factor)` with a float product (`:1301-1307`); `hard = (long)(1.2f x acc)` in float (`:523`). The
>   bands use the printed `m`, `acc`, `min`, `hard`, `s`, `O` and check them against this arithmetic (validity).
> - *Mode S:* `evict()` frees whole blocks until `freed >= size - min` (`:756`, `BlockBucket.free` `:904-921`; with only
>   single-priority blocks the single bucket frees all of it), so every inline eviction leaves the size in **(min - s, min]**,
>   and **end ∈ (min - s, acc]** (the filed `[min, acc]` misses the low side by up to one block). maxSeen ≤ acc and ≥ min (as
>   filed). Every crossing of `currentAcceptableSize` runs exactly one `evict()` and nothing else does: crossings = evictions =
>   size drops (direct disallow evidence). The eviction count is the exact step simulation of these rules from the printed
>   `O, s, acc, min, n` (±1), in [45, 55] for 0.99/0.95 and [19, 25] for 0.80/0.70 (the filed "48–50" used 3.0 x m inserted;
>   `n x s` is ≈ 3.008 x m, giving ≈ 49–50); failedInserts = 0; `m` ratio 1 : 2 : 4 (±0.1 %); end and maxSeen 1 : 2 : 4 (±5 %;
>   the filed row had no tolerance).
> - *Mode A (and R):* one inserter reads `size` before adding (`:521`, `:540`) and only the eviction thread lowers it, so
>   **maxSeen ≤ hard − 1 + s**; end ≤ acc after the wait; evictions ≥ 1; failedInserts > 0 only if maxSeen ≥ hard (exact for
>   one inserter). The filed lower bound "maxSeen ≥ acc" is **not banded** (the eviction thread may run before the after-return
>   sample; it is not needed by the claim) and is recorded only.
> - *Mode R retained copies:* `realBlock()` is a base-class `HFileBlock`, whose `isSharedMem()` is `true` (`HFileBlock.java:733`),
>   so `asReferencedHeapBlock` deep-clones it (`:470-472`, `HFileBlock.deepCloneOnHeap` `:2214-2218`, copying `limit` = 65,536 B):
>   **one retained 65,536-B array per cached block** plus the clone's `HFileBlock`, `ByteBuff`, `ByteBuffer` and ref-count objects,
>   the per-block `HFileContext` (shared by original and clone), the key, the `LruCachedBlock` and the map node. The original
>   65,569-B array is garbage once `cacheBlock` returns; evicted clones are released (HEAP allocator) and garbage. `HFileBlock.heapSize()`
>   (`:719-727`) counts the fixed overhead, the context and the aligned buffer, so real ≈ accounted per block within ≈ 1 %; the
>   cache's own non-block heap (map table, `CacheStats`, thread objects) is < 0.2 MB. **Noise allowance:** heap = post-GC used
>   after `runFinalization` + 3 x GC, baselines only after warm-up W; the filed ±15 % (≥ 13 MB at f = 0.10) covers the fresh-JVM
>   baseline drift seen before (8–18 MB, orders 2/7) and GC noise. Bands: |heapDelta − end| ≤ 0.15 x end (heapDelta > 1.15 x end is
>   the filed refute row); heapDelta(0.20)/heapDelta(0.10) ∈ [1.7, 2.3] (the filed "≈ 2", ±15 %).
> - *ctrl:* size = O + n x s exactly (the filed "≈ 0.5 m + overhead"), evictions 0, blocks = n, size < acc.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| S: maxSeen ≤ acc for every f; eviction count about 49; A: maxSeen ≤ 1.188 m + s, end ≤ acc | the check bounds the operand as traced (claim holds at unit level) |
| maxSeen and end scale 1:2:4 with f; the acc-0.80 variant settles in [0.70 m, 0.80 m] | the limit follows both the key and the acceptable factor |
| S: maxSeen > acc, or A: maxSeen > 1.188 m + a few blocks, or end > acc after 15 s | **claim wrong**: the check does not bound `size` |
| R: heapDelta ≫ end (> 1.15x) | the accounting undercounts real heap; the cap does not govern actual heap |
| ctrl: evictions > 0 or size ≪ 0.5 m | the harness itself evicts or loses blocks; the other readings cannot be interpreted |

> **A4 (stage 4, 2026-12-08) — verdict words, unit tier.** Every band of A3 met → **Confirmed — caps**. A refute row of the table
> above → **Refuted**: S maxSeen > acc or a return above acc; S or A end > acc after 15 s; A maxSeen > hard + 3 x s; R heapDelta
> above 1.15 x end; no scaling with f (end or maxSeen ratio 0.20/0.05 < 2). The ctrl row → **Not confirmed** (the harness is
> uninterpretable). Any other band missed (eviction count, the (min − s) low edge, heapDelta < 0.85 x end, the ratio tolerances) →
> **Not confirmed**. A failed validity check (surefire not 1/0/0, missing lines, `m`/`acc`/`min`/`hard` not the code arithmetic,
> `pct` ≠ 100) → **Invalid**. `analyze.py unit` applies exactly this.

**B2h. Controls.**

- `ctrl` (half-full cache, no eviction) shows that inserts are retained when below the limit. A plateau in the
  other runs is therefore the cap, not a lost insert.
- Mode S removes thread timing. Mode A adds it.
- Fake blocks isolate the accounting. Real blocks tie it to heap.
- Distinct keys avoid the replace path (`:517-519`).
- The single inserter keeps the one-block-per-thread slack at one.

### B3. Cluster tier

**B3a. Environment and build.**

- **Host:** one Linux host, ≥ 8 GB free RAM, ≥ 15 GB free local disk at `$RUN=/mydata/$USER-s4/hfile-block-cache-size`
  (check with `df -h /mydata`). JDK 8 (or 11).
- **Build** in the local copy: `mvn clean install -DskipTests -Dhadoop.profile=3.0`, then
  `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`. Unpack
  `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `$RUN/hbase`. `pe` needs the test jars: use the `-client`
  tarball, or run `bin/hbase pe` from the built source tree, whose classpath includes `hbase-mapreduce` test classes
  when run from a dev tree.
- **Topology:** pseudo-distributed, local filesystem. HMaster, one RegionServer and HBase-managed ZooKeeper run as
  separate JVMs.
- **`$RUN/hbase/conf/hbase-env.sh`:**

  ```
  export HBASE_HEAPSIZE=1G
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"
  ```

  `HBASE_REGIONSERVER_OPTS` comes after `-Xmx` from `HBASE_HEAPSIZE` on the command line (`bin/hbase:642`, `:894-897`),
  so the RegionServer gets 2 GiB.
- **`$RUN/hbase/conf/hbase-site.xml`:**

  ```
  hbase.cluster.distributed=true
  hbase.rootdir=file://$RUN/root
  hbase.wal.dir=file://$RUN/wal
  hbase.tmp.dir=$RUN/tmp
  hbase.zookeeper.property.dataDir=$RUN/zk
  hbase.unsafe.stream.capability.enforce=false
  hfile.block.cache.policy=AdaptiveLRU
  hfile.block.cache.size=<knob>
  hbase.regionserver.global.memstore.size=0.4
  ```

  Leave `hbase.bucketcache.ioengine` unset, so there is only L1. Keep `hbase.rs.prefetchblocksonopen` and
  cache-on-write at their false defaults.

> **A1/A5 (stage 4, 2026-12-08) — cluster environment, build and pins (replaces B3a's build and start/stop commands).**
> No build: the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` is copied to `$R/cluster/hbase` (`hbase version`
> 2.6.7, 272 `lib/` entries incl. `hbase-mapreduce-2.6.7-tests.jar`, so `bin/hbase pe` works). Conf in `$R/cluster/conf`
> (`HBASE_CONF_DIR`), data in `$R/cluster/data/{root,wal,tmp,zk}`, logs per arm in `$R/cluster/out/<arm>/`. Daemons are started
> with `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost fails, so `start-hbase.sh` does not work in
> pseudo-distributed mode) and stopped with `hbase master stop --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for
> each JVM pid; `ps` replaces `jps`. `hbase-env.sh` as filed plus `HBASE_OPTS="-XX:+UseG1GC"` (without it `bin/hbase:158-170`
> adds `-XX:+UseConcMarkSweepGC` on JDK 8, which conflicts with the RegionServer's `-XX:+UseG1GC`) and a GC log for the
> RegionServer; the RegionServer still gets `-Xms2g -Xmx2g` (the later `-Xmx` wins). `hbase-site.xml` as filed (keys
> `hbase.rootdir`, `hbase.wal.dir`, `hbase.tmp.dir`, ZooKeeper dir, `AdaptiveLRU`, `hfile.block.cache.size=<knob>`, memstore 0.4,
> no `hbase.bucketcache.ioengine`) plus **pins that keep the HFiles identical between arms (A5):** `hbase.wal.provider=filesystem`,
> `hbase.regionserver.region.split.policy=DisabledRegionSplitPolicy` with the table created by `pe --presplit=4` (4 regions; a
> single 2.1 GB region would split under the default SteppingSplitPolicy), compactions enabled for the load and the filed major
> compaction, `hbase.regionserver.compaction.enabled=false` in the read arms; the store-file count and bytes are recorded before
> and after every arm. A log4j2 logger at TRACE for `org.apache.hadoop.hbase.io.hfile.LruAdaptiveBlockCache` records every
> `evict()` run ("eviction started; Attempting to free X of total=Y", `:758-760`): the direct evidence that `:550` started an
> eviction above acc.

**B3b. Knobs.**

- `hfile.block.cache.size` ∈ {0.10, 0.20, 0.40}. The 0.40 value is the default and the highest allowed with memstore 0.4
  (A1 heap-split guard). These give maxSize ≈ 205 / 410 / 819 MiB at 2 GiB heap.
- Each value needs `stop-hbase.sh`, an edit of `hbase-site.xml`, then `start-hbase.sh`. The restart also empties the cache.
- maxSize per run = `blockCacheSize + blockCacheFreeSize` from `/jmx` (`getFreeSize` = max − current,
  `LruAdaptiveBlockCache.java:977-979`). It is also in the RegionServer log: `Allocating BlockCache size=`.

**B3c. Workload.**

- **Data:** `bin/hbase pe --nomapred --rows=2000000 --valueSize=1000 sequentialWrite 1`, about 2.1 GB of cells in
  `TestTable` (one family, no compression), done once. Then in `hbase shell`: `flush 'TestTable'`, `major_compact 'TestTable'`;
  wait until `compaction_state 'TestTable'` is `NONE`.
  - HFile data ≈ 2.1 GB, which is more than 2.5 x the largest maxSize. With 64 KB blocks there are about 33k blocks.
- **Read:** two back-to-back full scans, each `bin/hbase pe --nomapred --rows=2000000 scan 1`
  (`cacheBlocks` defaults to true, `PerformanceEvaluation.java:764`). This puts about 2.1 GB through the cache per pass,
  which is 2.6–10x maxSize, so `:550` is crossed continually. Duration is a few minutes per pass.
- No writes during the read phase.

**B3d. Observables and instruments.**

- **RegionServer pid:** `jps | grep HRegionServer`.
- **Sampler**, every 1 s during reads, writing a CSV of timestamp, size, free, count, evictions, failed inserts and
  heap used:
  - `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`, extracting
    `blockCacheSize`, `blockCacheFreeSize`, `blockCacheCount`, `blockCacheEvictionCount` and
    `blockCacheFailedInsertionCount`. These read live from the cache (`MetricsRegionServerWrapperImpl.java:267-274`, `:335-337`).
  - `jstat -gc <pid>`, giving S0U+S1U+EU+OU in KB.
- **Retained heap:** `jcmd <pid> GC.run; sleep 2; jstat -gc <pid>` gives H = S0U+S1U+EU+OU.
  Take it at baseline (after restart, regions online, before reads) as H0 and B0 (= `blockCacheSize`), and after each
  pass, at rest (≥ 15 s after the scan ends), as H1 and B1.
- **Disk:** `du -sh $RUN/root/data/default/TestTable` once.
- Logs: `grep 'BlockCache evicted' $RUN/logs/*regionserver*.log`.
- **Not observable directly:** the instantaneous peak between two 1 s samples. Bound it with the hard-limit math and
  `blockCacheFailedInsertionCount`.

> **A3 (stage 4, 2026-12-08) — instruments (amends B3d).** JMX is read by `jmxread.py` (python, same bean and attributes as the
> curl above) every 1 s into `samples.txt`, and once per reading. JMX values are cached up to 10 s, so the rest readings B1/B2 are
> taken **25 s** after each scan (the filed 15 s is shorter than the 10-s cache plus the 10-s eviction wake). **Retained heap H**
> is the `Total` bytes of `jcmd <pid> GC.class_histogram` (JDK 8 `jcmd`), taken after two `jcmd GC.run`: the histogram forces a
> full GC and counts live objects only, so it is read at the GC itself with the workload quiesced (lesson of order 14); the filed
> `jstat -gc` S0U+S1U+EU+OU is recorded next to it but not banded (Eden refills during the 2-s sleep). H0/B0 are read after
> the regions are online and before the first scan; H1/H2 after B1/B2. The peak between samples is bounded with the TRACE totals:
> every eviction run logs the size it started from.

**B3e. Procedure.**

1. Prepare: `mkdir -p $RUN/{root,wal,tmp,zk,logs,pids}`. Write the config (B3a) with `hfile.block.cache.size=0.4`.
   Run `$RUN/hbase/bin/start-hbase.sh` and wait for `status` in `hbase shell` to show 1 live server.
2. Load the data (B3c) and flush/compact. Record `du`.
3. For f in 0.10, 0.20, 0.40:
   1. `stop-hbase.sh`; `jps` shows no HMaster, HRegionServer or HQuorumPeer.
   2. Set f in `hbase-site.xml`; `start-hbase.sh`.
   3. Wait for `TestTable` online (`is_enabled 'TestTable'`, and `scan 'TestTable', {LIMIT=>1}` returns).
   4. Baseline H0, B0, M (= size + free).
   5. Start the sampler in the background.
   6. Scan pass 1; wait 15 s; record H1/B1.
   7. Scan pass 2; wait 15 s; record H2/B2.
   8. Stop the sampler.
4. **Control C1** (at f = 0.40, fresh restart): scan with `--cacheBlocks=false`. Record as in step 3.
5. **Control C2** (at f = 0.40, fresh restart): `bin/hbase pe --nomapred --rows=300000 scan 1`, about 320 MB of data,
   below 0.99 x 819 MiB.
6. Tear down: `stop-hbase.sh`; `jps` must show none of HMaster, HRegionServer or HQuorumPeer, and no PE process.

> **A5 (stage 4, 2026-12-08) — procedure as run (amends B3e; `cluster-run.sh all`).** Load: start at f = 0.40,
> `pe --nomapred --rows=2000000 --valueSize=1000 --presplit=4 sequentialWrite 1`, `flush`, `major_compact`, poll
> `compaction_state` every 10 s until `NONE` **and** one HFile per region, record the store files and `du -sb`, stop. Then in
> this fixed order, each a full restart of all three daemons: F010 (0.10), F020 (0.20), F040 (0.40), C1 (0.40, `--cacheBlocks=false`),
> C2 (0.40, `--rows=300000`). Each arm: start; wait for 4 regions online + 10 s; JMX B0 (M = size + free); heap H0; sampler on;
> scan pass 1 (`pe --nomapred --rows=<rows> --cacheBlocks=<b> scan 1`); idle 25 s; JMX B1; RS-log extract of pass 1; heap H1;
> scan pass 2; idle 25 s; JMX B2; extract; heap H2; sampler off; stop; check no java process and no listener on
> 2181/16000/16010/16020/16030. C1 and C2 run two passes like step 3. No `jps`; the scans use PE's default caching (30).

**B3f. Predictions** (M = maxSize as read from /jmx, about f x 2048 MiB).

| f | M | max sampled blockCacheSize | B1, B2 at rest | evictions | H1 − H0 |
|---|---|---|---|---|---|
| 0.10 | about 205 MiB | ≤ 1.188 M ≈ 243 MiB | ∈ [0.95 M, 0.99 M] ≈ 195–203 MiB | > 0, growing each pass | within ±15 % of B1 − B0 |
| 0.20 | about 410 MiB | ≤ 487 MiB | ≈ 389–406 MiB | > 0 | within ±15 % of B1 − B0 |
| 0.40 | about 819 MiB | ≤ 973 MiB | ≈ 778–811 MiB | > 0 | within ±15 % of B1 − B0 |

- The plateau ratio across f is 1 : 2 : 4 (±5 %).
- `blockCacheFailedInsertionCount` may be > 0 only when the sampled size reached 1.188 M.
- C1: blockCacheSize ≈ B0 (only index/meta blocks); H1 − H0 ≈ 0 (±50 MiB).
- C2: blockCacheSize rises to about the scanned data volume (≈ 330–360 MiB including overhead), below 0.99 M, with
  evictions = 0.

> **A3 (stage 4, 2026-12-08) — exact cluster bands, retained copies and allowances (amends B3f; derived from source before any
> reading).** `M` = `blockCacheSize + blockCacheFreeSize` at B0 must equal `(long)(heapMax x f)` in float with heapMax =
> 2,147,483,648; `acc`, `min`, `hard` by the code arithmetic of the unit A3. *Copies per cached block:* one heap copy of the
> block (a deep clone of a pooled/shared buffer, `:470-472`, or the retained exclusive heap block, `:476`) plus its `HFileBlock`,
> `ByteBuff`, key, `LruCachedBlock` and map-node objects; leaf/intermediate index blocks are cached too (always, `HFileBlockIndex.java:309`)
> and counted in `size`; the accounting charges `HFileBlock.FIXED_OVERHEAD` + `fileContext.heapSize()` per block although a reader's
> `HFileContext` is shared (over-count ≈ 0.3 %); blocks evicted while an RPC holds them are freed when the RPC ends (scans are finished
> and the PE client has exited before every heap reading). **BC** = 70,000 B, the largest accounted size of one cached data block
> (64 KiB + one ≈ 1.06 KB cell + header/checksum + ≈ 400 B of objects). Bands:
> - **cap:** max(1-s samples, TRACE "eviction started … total=" values, B1, B2) ≤ **hard + 2·BC** (one scanner inserts
>   sequentially: one block past the read of `size`, plus one block for the 0.01-MB rounding of the TRACE value);
> - **at rest:** B1, B2 ∈ **[min − BC, acc]** — the 10-s self-wake `evict()` takes any size above min down to ≤ min, by whole
>   blocks (the filed [0.95 M, 0.99 M] corrected on the low edge by one block);
> - **disallow evidence:** evicted blocks grow B0 < B1 < B2, and in each pass ≥ 1 eviction run started from a total above acc;
> - **heap:** |(H1 − H0) − (B1 − B0)| ≤ 0.15 x (B1 − B0), and the same for pass 2 (B3g's "growing pass over pass"). The ±15 % is the
>   filed tolerance; it holds the fresh-JVM baseline drift seen before (≤ 18 MB, orders 2/7: ≤ 9 % of the smallest B1 − B0 ≈ 195 MiB),
>   RegionServer idle churn and the 0.3 % over-count;
> - **scaling:** B(0.20)/B(0.10) ∈ [1.9, 2.1], B(0.40)/B(0.10) ∈ [3.8, 4.2] for B1 and B2 (the filed ±5 %);
> - **C1:** B − B0 ≤ **8 MiB** (index blocks are still cached with `cacheBlocks=false`: ≈ 33k leaf entries ≈ 2–3 MB), |H − H0| ≤ 50 MiB
>   (filed), 0 evicted blocks;
> - **C2:** B1 − B0 ∈ [0.85, 1.15] x 0.15 x S_disk, with S_disk the store-file bytes after the major compaction (300,000 of the
>   2,000,000 equal-sized rows); B2 < acc; 0 evicted blocks. The filed "≈ 330–360 MiB" is replaced: it was not derived, and
>   ≈ 1,055 B per cell x 300,000 rows gives ≈ 305 MiB.
> - Failed insertions are recorded (with the TRACE reject lines), not banded: a refusal happens only at `size ≥ hard` by
>   construction of `:524`.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Plateau in [0.95 M, 0.99 M] at rest, ≤ 1.188 M sampled, scaling 1:2:4 with f; H1 − H0 tracks B1 − B0 | **claim holds**: the key caps the RegionServer heap held by the block cache |
| blockCacheSize sampled > 1.188 M + a few MiB, or > 0.99 M at rest after 15 s | **claim wrong**: the check and its eviction do not bound the accounted size |
| blockCacheSize bounded but H1 − H0 ≫ B1 − B0 (> 1.15x) or growing pass over pass | **claim wrong** for the actual resource: the accounting under-counts, or evicted blocks are retained |
| Plateau does not change with f | **claim wrong**: maxSize not derived from the key (check policy, `hfile.block.cache.memory.size`) |
| C2 plateau ≈ 0.99 M, or evictions > 0 | data volume, not the cap, sets the level; the main runs then do not show the cap binding |
| C1 grows like the main runs | the growth is not the block cache; another consumer explains the heap |

> **A4 (stage 4, 2026-12-08) — verdict words, cluster tier.** Every A3 band met, C1 and C2 met → **Confirmed — caps**. A refute
> row → **Refuted**: the cap band exceeded; B1/B2 above acc; H − H0 > 1.15 x (B − B0); no scaling (ratio 0.20/0.10 < 1.5 or
> 0.40/0.10 < 3.0). C1 or C2 missed → **Not confirmed** (control). Any other band missed (low edge, heap < 0.85 x, ratio tolerance,
> disallow evidence) → **Not confirmed**. A failed validity check (heap max ≠ 2 GiB, M ≠ the code arithmetic, the cache not
> `LruAdaptiveBlockCache`, a pass not 2,000,000 / 300,000 rows, regions ≠ 4, store files changed, one HFile per region not reached
> after the load) → **Invalid**. `analyze.py cluster` applies exactly this.

> **A6 (stage 4, 2026-12-08 07:23 EST, after cluster attempt 1's first arm; runbook defect, no prediction or conclusion row
> changed).** The validity item "regions ≠ 4" in A4 is read from the RegionServer's JMX `regionCount`, which also counts the two
> system regions this single RegionServer carries (`hbase:meta`, `hbase:namespace`; the master carries none). The item is
> therefore **"regionCount ≠ 6 (the 4 `TestTable` regions + 2 system regions)"**; the script already waits for ≥ 4 regions online.
> Nothing else changes. Per the protocol the cluster tier restarts from its beginning (load included) under the re-frozen file;
> attempt 1 is kept as `cluster-attempt1/` and is not the basis of the verdict.

**B3h. Controls.**

- C1 (`cacheBlocks=false`) separates block-cache heap from scanner/RPC heap.
- C2 (data smaller than the cap) shows the cache keeps everything when the cap does not bind, so a plateau in the main runs is the cap.
- There are no writes in the read phase, and the restart before each f keeps memstore and cache state comparable.
- Post-full-GC heap removes garbage.
- The same data and workload are used for every f.
- The policy is checked in the RegionServer log: the instance must be `LruAdaptiveBlockCache` (its stats line
  `totalSize=..., freeSize=...` every 5 min, and the `BlockCache evicted (MB)` line every 10 s).

**B4. Risks and cleanup.**

- **Disk:** about 2.1 GB HFiles + about 2.1 GB WAL (until archived) + compaction temp, all on `$RUN`. Do not
  use shared storage.
- **Memory:** about 4 GB in total, as follows:
  - RegionServer 2 GB;
  - HMaster and ZooKeeper 1 GB each;
  - PE client up to 1 GB.
- **Ports:** 16000/16010 (HMaster), 16020/16030 (RegionServer), 2181 (ZooKeeper). Check they are free (`ss -ltn`) and change
  `hbase.*.port` / `hbase.zookeeper.property.clientPort` in `hbase-site.xml` if not.
- **Leftover processes:** after each tier, `stop-hbase.sh`; then `jps` must list no HMaster, HRegionServer, HQuorumPeer,
  PerformanceEvaluation or surefire JVM. Kill any leftover by pid. Stop the sampler loop.
- **Cleanup:** `rm -rf $RUN` and the source copy's `target/` dirs when done.
- The unit tier allocates at most about 250 MiB of live blocks in a 1 GiB fork.

> **A1 (stage 4, 2026-12-08).** Run data of this case: `$R` = `/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-run1`
> on `pc99` (source copy, distribution copy, data, logs); `rm -rf $R` is replaced by trimming it to logs, conf, harness and readings
> after the run. One case per node under `/mydata/s4/NODE-LOCK` (held by the coordinator).

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruCachedBlock.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java (heapSize, constructor, deepCloneOnHeap)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/Cacheable.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheUtil.java (shouldReplaceExistingCacheBlock)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (block cache creation, heap validation)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (tuner keys, setMaxSize call)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (class declaration)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml
hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveBlockCache.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
conf/hbase-env.sh
conf/hbase-site.xml
bin/hbase
pom.xml (surefire Xmx / argLine)
https://issues.apache.org/jira/browse/HBASE-23887 (cited from source Javadoc; not fetched)

## D. Stage-4 feedback

**2026-12-08, stage 4 run 1 (node `pc99`, autonomous worker, order 28).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md).

- **Unit tier (B2): Confirmed — caps.** Synchronous mode: never above `acceptableSize` (21–43 KB below at 0.05/0.10/0.20 and at
  acceptable factor 0.80), every crossing started exactly one eviction down to ≤ `minSize` (49/50/51/22 runs, equal to the step
  simulation); eviction-thread mode ≤ the hard limit (1.185–1.189 m, failed inserts only there); real blocks: retained heap 0.989 /
  0.997 × the accounted size; ctrl exact.
- **Cluster tier (B3): Confirmed — caps.** `hfile.block.cache.size` 0.10/0.20/0.40 on a 2 GiB RegionServer: at rest 203,989,744 /
  407,975,224 / 815,978,760 B = 0.9499 M each (ratio 1 : 2.0000 : 4.0001), peaks 0.990 M (no refusal), retained heap (class-histogram
  total) 0.999–1.003 × the accounted growth, eviction runs started just above acc during every pass; C1 +1.7 MB, C2 319 MB with 0
  evictions.
- **Effect:** caps. **Outcome class: true positive** (estimate positive).
- **Amendments:** A1–A5 before the freeze (environment and build, harness as one ordered test with warm-up, exact float bands and
  low edges `min − s` / `min − BC`, retained copies (mode R deep-clones every base-class `HFileBlock`), verdict words, region/compaction
  pins and TRACE eviction lines); A6 after cluster attempt 1 (validity `regionCount` 6, not 4; tier restarted). Frozen sha256
  `2976b0e5f3639fd5ec17508789edce21339e64ee2bd275b95d35a799063d3b09` (A1–A5, unit) and
  `b07cd0e76b65f23ee199d66d38e2aab18a42c39cbc5f190590e8c40af616c229` (A1–A6, cluster).
- **For stage 3 (design, not the claim):** the filed B2a/B3a build (`mvn install`, `start-hbase.sh`, `jps`) does not run on these
  nodes; the filed class errors in its five thread-less tests (`shutdown()` NPE, `:1343`); B2f's end band `[min, acc]` and B3f's
  rest band `[0.95 M, 0.99 M]` miss the low side by up to one block (whole-block eviction; observed rest 0.9499 M); B2f's eviction
  count used 3.0 m instead of `n·s`; C2's "330–360 MiB" was not derived (observed 304.6 MiB, ≈ 305 predicted from cell size); the
  ratio rows had no tolerance. Observed beyond the claim: a fast inserter outruns the eviction thread to the hard limit, and the 10-s
  self-wake settles an idle cache at `minSize`, not `acceptableSize`.
