# hbase.lru.max.block.size — verification solution  <!-- file: cases/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given: [`LruAdaptiveBlockCache.java:380`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L380). That line is not an if statement. It is the assignment `this.maxBlockSize = maxBlockSize;` in the full constructor `LruAdaptiveBlockCache(...)`. The only check that reads the value set there, and the main enforcement point used for naming, is the if statement [`LruAdaptiveBlockCache.java:505`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L505) `if (buf.heapSize() > maxBlockSize)` in `cacheBlock(BlockCacheKey, Cacheable, boolean)`. The if statement right after the given line, [`:381-384`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L381-L384), is discussed in A3 as the other possible reading. |
| Pinned source | `rel/2.6.7` (the local copy's file matches the file at the tag on GitHub byte for byte) |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The size of each block is checked against `maxBlockSize` (line 505) before every insertion into the cache map (the only `map.put` is at line 541). So a block whose `heapSize()` is larger than `hbase.lru.max.block.size` is never kept in the on-heap AdaptiveLRU L1 cache. That caps the heap any one cached block holds, and the cache cannot grow with oversized blocks. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.lru.max.block.size`. It is a configuration key, declared as [`LruAdaptiveBlockCache.java:196`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L196) `private static final String LRU_MAX_BLOCK_SIZE = "hbase.lru.max.block.size";`. Its default is `DEFAULT_MAX_BLOCK_SIZE = 16L * 1024L * 1024L` at `LruAdaptiveBlockCache.java:197`.
- **Same key in another class:** `LruBlockCache.java:147-148` declares the same key string separately for the default `LRU` policy. That class has its own check at `LruBlockCache.java:396`, which is not the target here.
- **Unit and default:** bytes, compared against `Cacheable.heapSize()`. The default is 16 MiB = 16777216.
- **No `hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml` has no entry for the key. The Java default therefore always applies unless `hbase-site.xml` sets the key.
- **How it is read:**
  - `conf.getLong(LRU_MAX_BLOCK_SIZE, DEFAULT_MAX_BLOCK_SIZE)` at `LruAdaptiveBlockCache.java:341`, in the `Configuration` constructor (`:330-348`).
  - That value is passed as the `maxBlockSize` parameter and stored in the final field at line 380 (field declared at `:227`).
  - The constructors without a `Configuration` (`:314`, `:321`) always use 16 MiB.
- **When this class is used:**
  - Only when `hfile.block.cache.policy` = `AdaptiveLRU` (case-insensitive), via `BlockCacheFactory.java:153-154` → `new LruAdaptiveBlockCache(cacheSize, blockSize, true, c)`.
  - The default policy is `LRU` (`BlockCacheFactory.java:51`, `hbase-default.xml` `hfile.block.cache.policy` = `LRU`). That default creates `LruBlockCache` instead.
- **Where it is set:** `hbase-site.xml` on each RegionServer. It is read once, when the block cache is built in `HRegionServer` (`HRegionServer.java:696`).
  - The field is `final`, and the class does not implement `ConfigurationObserver`. A change therefore needs a RegionServer restart; `update_config` has no effect.
  - The HMaster builds no block cache unless it carries tables (`HRegionServer.java:691-696`).
  - `ClientSideRegionScanner.java:71-76` (snapshot or client-side scans) builds its own block cache with policy `IndexOnlyLRU`, so it never uses this class.

**A2. What it caps.**
- **Resource:** RegionServer JVM heap held by the L1 block cache.
- **What is compared:** `buf.heapSize()` of the one block being offered to the cache. For an `HFileBlock` that is `FIXED_OVERHEAD + fileContext.heapSize() + align(bufWithoutChecksum.capacity() + MULTI_BYTE_BUFFER_HEAP_SIZE)` (`HFileBlock.java:719-727`), compared with `maxBlockSize`.
- **What kind of limit it is:** a per-entry admission cap, not a cap on the cache total. The total is capped separately by `maxSize` (`hfile.block.cache.size` / `hfile.block.cache.memory.size`, through `acceptableSize()` and the hard limit at `:521-536`).
- **In practice:**
  - No cached entry holds more than `maxBlockSize` bytes of block (plus the key and `LruCachedBlock.PER_BLOCK_OVERHEAD`, which `updateSizeMetrics` adds at `:593-603`).
  - Reads of blocks larger than the cap add 0 bytes to the cache's retained heap.

**A3. Mechanism.**
1. `BlockCacheFactory.createFirstLevelCache` (`BlockCacheFactory.java:138-158`) builds `LruAdaptiveBlockCache(cacheSize, blockSize, true, conf)`. The constructor reads the key (`:341`) and stores it (`:380`).
2. A read that misses the cache loads the block from the filesystem (`HFileReaderImpl.java:1418`). It then calls `cache.cacheBlock(key, block, inMemory, cacheOnly)` (`HFileReaderImpl.java:1450-1458`, and `:1438` for the cache-compressed prefetch path). The cache-on-write path uses `HFileReaderImpl.java:1295`. The 4-argument default in `BlockCache.java:51-54` forwards to `cacheBlock(key, buf, inMemory)`.
3. In `cacheBlock` (`LruAdaptiveBlockCache.java:491-553`):
   - `:497-503`: the heavy-eviction data-block filter. It is only active when `cacheDataBlockPercent != 100`, which by default never happens: `hbase.lru.cache.heavy.eviction.count.limit` defaults to `Integer.MAX_VALUE` (`:205`).
   - **The check:** [`LruAdaptiveBlockCache.java:505`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L505) `if (buf.heapSize() > maxBlockSize)`.
     - **True** (block too big): `stats.failInsert()` increments the failed-insert counter (`CacheStats.java:294-296`). Every 50th such failure logs a WARN, "Trying to cache too large a block … which is larger than …" (`:509-513`). The method then returns without caching (`:514`). The caller still holds and uses the block for the current request; it is freed after the RPC.
     - **False:** the method goes on to the duplicate check (`:517-520`) and the hard total-capacity check (`:521-536`). It then makes the block heap-backed (`asReferencedHeapBlock`, `:538`, `:467-477`; a deep clone uses `limit()` (`HFileBlock.java:2214-2218`), so it is never larger than the checked capacity). Finally it builds `LruCachedBlock`, adds `cb.heapSize()` to `size` (`:540`) and calls `map.put` (`:541`).
4. **No bypass:** `map.put` at `:541` is the only insertion into `map` (`grep` finds no other `put`/`compute*` that inserts; `computeIfPresent` at `:617` only retains blocks that are already present). Every cached block therefore passed line 505.
5. **Boundary:** the comparison is strict, so a block with `heapSize() == maxBlockSize` is cached.
6. **Overshoot:** none per block. The accounted entry size is a little larger than the checked value because the key and per-block overhead are added. The check does not stop the block from being allocated for the read that loaded it.

**Other possible reading of the target (the if at `:381-384`).** It checks `singleFactor + multiFactor + memoryFactor != 1 || ... < 0` and throws `IllegalArgumentException` at construction. That is a validity check on how the cache is split between priorities, against the literal `1`. It changes only which priority bucket is evicted first; it does not bound memory or disk. If stage 1 meant that check (for example with a 0-based line number), the estimate for it would be `negative`, on the ground that it does not cap usage. This case file covers the statement actually on line 380, the `maxBlockSize` assignment, and its enforcement at line 505.

**A4. Other consumers.** The same heap is also used by things this key does not control:
- **Rejected blocks during the RPC:** each oversized block is allocated anyway for the read (on heap when only L1 caches, `HFileReaderImpl.java:1312-1330`) and lives until the RPC releases it.
- **Other block caches:** the L2 BucketCache, if configured (`BlockCacheFactory.java:211ff`; it has its own size limits); the `LruBlockCache` used by the default policy (its own copy of the key).
- **Other RegionServer heap:** memstores (`hbase.regionserver.global.memstore.size`), RPC buffers and call queues, scanner result buffers, and the cache map's own overhead (`calculateOverhead`, `:1201-1206`).
- **Total cache size:** capped by `maxSize` × `acceptableFactor` × `hardCapacityLimitFactor` (`:521-524`, `:1301-1303`), independent of this key.

**A5. Evidence beyond the source.**
- In-tree test `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveBlockCache.java:602-635` (`testMaxBlockSize`). With a limit of 1024 it caches 0 of 10 blocks of size 1029 and 15 of 15 blocks of size 600, and records 10 failed inserts. This agrees with the trace but is not a resource measurement.
- HBASE-23887 (https://issues.apache.org/jira/browse/HBASE-23887) is referenced in the class Javadoc as the origin of the adaptive class. It was not read; nothing here relies on it.

## B. Verification solution

**B1. Claim under test.** With `hfile.block.cache.policy=AdaptiveLRU`:
- No block whose `heapSize()` exceeds `hbase.lru.max.block.size` is kept in the L1 cache. Offering such a block leaves the cache's accounted size and retained heap unchanged and increments failed inserts by 1.
- Blocks at or below the limit are cached.
- So the heap that a workload of large blocks puts in the block cache follows the knob: about 0 when the knob is below the block size, and about the full block bytes when it is above.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven 3.5+.
- Copy the tree to local disk; never build in the shared copy:
  ```
  WORK=/mydata/o24-s4
  mkdir -p $WORK
  rsync -a ~/hbase-2.6.7/ $WORK/src/
  cd $WORK/src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- New test file: `$WORK/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveMaxBlockSizeCap.java` (code in B2e).
- JVM: the surefire default `-Xmx2200m` (`pom.xml:728`, `:739`) is enough.
- Run:
  ```
  mvn -pl hbase-server test -Dtest=TestLruAdaptiveMaxBlockSizeCap -Dhadoop.profile=3.0
  ```

> **Amendment A1 (stage-4 audit, 2026-12-08) — replaces the B2a build and run commands.** Node `pc75`. Source copy
> `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-run1/src` (the repository's `systems/hbase/source/`, `rel/2.6.7`); **no `mvn install`** (it would
> overwrite the shared `~/.m2`; the node's `~/.m2` already holds every `2.6.7` module). The test class is copied into the
> copy's `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/` and run online with
> `mvn -B -pl hbase-server test -Dtest=TestLruAdaptiveMaxBlockSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false` (harness `unit-run.sh precheck|run`). JVM: surefire's `hbase-surefire.argLine`
> (`-Xmx2200m -Xms1000m`, no GC flag → Parallel GC on JDK 8 `1.8.0_514`); the test prints max heap and GC names
> (`O24-ENV`). Pass/fail is read from the surefire counts (`Tests run: 1, Failures: 0, Errors: 0`), not Maven's exit code.
> Cleanup is the run-folder trim of the stage-4 worker rules, not `rm -rf $WORK/src` alone.

**B2b. Knobs.** `hbase.lru.max.block.size`, set with `conf.setLong(...)` on an `HBaseConfiguration` passed to the `Configuration` constructor `LruAdaptiveBlockCache(maxSize, blockSize, false, conf)`. That is the same path the RegionServer uses (`:330-348`).

Let `h` be the measured `heapSize()` of a test block with a 4 MiB payload (about 4 MiB + about 100 B). The knob values:

| Knob value | Why |
|---|---|
| unset (16 MiB default) | default behaviour |
| `h` | strict-inequality boundary: should cache |
| `h - 1` | just below: should reject |
| 1048576 (1 MiB) | well below |
| 8388608 (8 MiB) | well above |

The cache size is 512 MiB, so the total limit never binds: 40 × 4 MiB = 160 MiB is less than 0.99 × 512 MiB.

**B2c. Workload.**
- For each knob value, a fresh cache with `evictionThread=false` receives N = 40 `HFileBlock`s of type DATA. Each is built on heap like the existing test (`TestLruAdaptiveBlockCache.java:922-928`), with payload P = 4 194 304 B and distinct keys `("big", i*P)`.
- Then, as a positive control in the same cache, it receives 40 DATA blocks with a 64 KiB payload (keys `("small", i*65536)`). Their `heapSize()` is about 64 KiB, below every knob value.
- Arithmetic:
  - big: 40 × h ≈ 160 MiB offered;
  - small: 40 × ~64 KiB ≈ 2.5 MiB offered;
  - total < `acceptableSize()` = 0.99 × 512 MiB = 507 MiB.

  Neither the eviction path nor the hard limit (`:521-536`) runs. Only line 505 decides.

> **Amendment A2 (stage-4 audit, 2026-12-08) — B2c workload.** N = **50** big blocks per arm (was 40), so that a
> rejecting arm reaches `stats.failInsert() % 50 == 0` once and logs the line-509 WARN `Trying to cache too large a block
> … is <h> which is larger than <knob>`: direct evidence of the disallow branch naming both operands. 50 × 4 MiB =
> 200 MiB < `acceptableSize()` = 0.99 × 512 MiB = 506.9 MiB, so the hard limit (`:521-536`) and eviction still cannot run.
> The small-block control stays at 40 blocks. Two discarded warm-up arms (default and 1 MiB, 4 big blocks each) run first
> in the same JVM (A3).

**B2d. Observables and instruments.** All are read in-process after each phase:
- `h = block.heapSize()`, the usage-side operand of line 505, recorded for each block.
- `cache.getCurrentSize()`: accounted bytes, starting at `overhead` (`:409`).
- `cache.getBlockCount()`, `cache.getDataBlockCount()`.
- `cache.getStats().getFailedInserts()`.
- `cache.getBlock(key, true, false, false)` for each key, returning null or non-null.
- Retained heap: `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()` after dropping the test's own references and calling `System.gc()` three times. Taken before the inserts (`H0`) and after (`H1`).

What cannot be observed directly: the exact retained bytes per entry. The heap numbers are approximate, with roughly ±20 MiB of GC noise. The accounted `getCurrentSize()` is exact.

> **Amendment A3 (stage-4 audit, 2026-12-08) — retained copies counted from source, and instruments.**
> 1. *Copies on the measured path.* A test block is a plain `HFileBlock`, whose `isSharedMem()` is `true` by default
>    (`HFileBlock.java:733-735`; only `ExclusiveMemHFileBlock` returns false). So an **admitted** block is deep-cloned by
>    `asReferencedHeapBlock` (`:467-477`) into a new `byte[limit()]` (`HFileBlock.java:2214-2218`) = `byte[4,194,337]`
>    (33-byte header + 4 MiB), wrapped as an `ExclusiveMemHFileBlock` that shares the offered block's `HFileContext`; the
>    cache keeps the clone, the offered block becomes garbage. Retained per admitted block: one array of
>    4,194,360 B (with the 16-byte array header, 8-byte aligned) plus a few hundred bytes of objects (block, `SingleByteBuff`,
>    `ByteBuffer`, `RefCnt`, `HFileContext`, `LruCachedBlock`, `BlockCacheKey`, map node), i.e. ≈ `e` as defined in B2f.
>    The map's table (16,384 slots for `ceil(1.2 × 512 MiB / 64 KiB)` = 9,831 initial entries, 64 KiB) is allocated at the
>    first `put`, so only in admitting arms. A **rejected** block allocates its one array (offered block) and keeps nothing:
>    line 505 returns before any reference is stored; the counter increment allocates nothing.
>    Transient allocation (recorded, not banded): ≈ 2 block arrays per admitted block, 1 per rejected block
>    (`ThreadMXBean` thread-allocated bytes over the big phase, `allocBigB`).
> 2. *No stray reference in the test frame.* Each block is built and offered inside a separate method (`offer`), so no
>    big block stays reachable from `run()`'s frame after the loop (in the filed code the loop variable `b` could keep
>    the last block, 4 MiB, alive in an interpreted frame).
> 3. *Heap reading.* `System.runFinalization()` then three `System.gc()` (full collections under Parallel GC), then
>    `MemoryMXBean.getHeapMemoryUsage().getUsed()` immediately, with the test thread the only one working. Baselines are
>    taken after the two warm-up arms (A2) and inside each arm after its cache is built.
> 4. *Exact accounting.* The test prints `eBig` = `align(key.heapSize()) + align(h) + LruCachedBlock.PER_BLOCK_OVERHEAD`
>    (the `LruCachedBlock.heapSize()` formula, `LruCachedBlock.java:63`) and the same for the small blocks, so B2f's
>    `dSizeBig = N·e` is checked exactly. The `O24` line also gives data-block counts, the small-block failed-insert
>    delta and the small-block hits.
> 5. *Cache close.* `LruAdaptiveBlockCache.shutdown()` ends with `this.evictionThread.shutdown()` (`:1343`), which throws a
>    `NullPointerException` for a cache built with `evictionThread=false`; the test calls `clearCache()` and then
>    `shutdown()` inside a catch and records which happened (`O24-SHUTDOWN`). The stats thread pool is shut down before
>    that line, so each arm's cache becomes unreachable.
> The test class actually run is `harness/TestLruAdaptiveMaxBlockSizeCap.java` (the B2e class with these changes).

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
   import org.apache.hadoop.hbase.nio.ByteBuff;
   import org.apache.hadoop.hbase.testclassification.IOTests;
   import org.apache.hadoop.hbase.testclassification.SmallTests;
   import org.junit.jupiter.api.Tag;
   import org.junit.jupiter.api.Test;

   @Tag(IOTests.TAG)
   @Tag(SmallTests.TAG)
   public class TestLruAdaptiveMaxBlockSizeCap {
     static final long CACHE_MAX = 512L << 20;
     static final int BIG = 4 << 20, SMALL = 64 << 10, N = 40;

     static HFileBlock block(int payload) {
       byte[] a = new byte[HConstants.HFILEBLOCK_HEADER_SIZE + payload];
       return new HFileBlock(BlockType.DATA, payload, payload, -1,
         ByteBuff.wrap(ByteBuffer.wrap(a)), HFileBlock.FILL_HEADER, -1, 0, -1,
         new HFileContextBuilder().build(), HEAP);
     }

     static long heapAfterGc() {
       for (int i = 0; i < 3; i++) { System.gc(); }
       return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
     }

     void run(String label, Long knob) {
       Configuration conf = HBaseConfiguration.create();
       if (knob != null) conf.setLong("hbase.lru.max.block.size", knob);
       LruAdaptiveBlockCache c = new LruAdaptiveBlockCache(CACHE_MAX, 64 << 10, false, conf);
       long s0 = c.getCurrentSize(), h0 = heapAfterGc(), h = 0;
       for (int i = 0; i < N; i++) {
         HFileBlock b = block(BIG); h = b.heapSize();
         c.cacheBlock(new BlockCacheKey("big", (long) i * BIG), b);
       }
       long s1 = c.getCurrentSize(), n1 = c.getBlockCount(), f1 = c.getStats().getFailedInserts();
       long h1 = heapAfterGc();
       int hits = 0;
       for (int i = 0; i < N; i++) {
         Cacheable r = c.getBlock(new BlockCacheKey("big", (long) i * BIG), true, false, false);
         if (r != null) { hits++; r.release(); }
       }
       for (int i = 0; i < N; i++) c.cacheBlock(new BlockCacheKey("small", (long) i * SMALL), block(SMALL));
       long s2 = c.getCurrentSize(), n2 = c.getBlockCount();
       System.out.printf("O24 %s knob=%s h=%d dSizeBig=%d blocksBig=%d failed=%d hitsBig=%d dHeapMiB=%d dSizeSmall=%d blocksSmall=%d%n",
         label, knob, h, s1 - s0, n1, f1, hits, (h1 - h0) >> 20, s2 - s1, n2 - n1);
       c.shutdown();
     }

     @Test
     public void sweep() {
       long h = block(BIG).heapSize();
       run("default", null);
       run("eq", h);
       run("eqMinus1", h - 1);
       run("1MiB", 1L << 20);
       run("8MiB", 8L << 20);
     }
   }
   ```
   The test asserts nothing, so that it always records readings. Assertions can be added after the run.
2. Run the command in B2a and collect the `O24` lines from `hbase-server/target/surefire-reports/*TestLruAdaptiveMaxBlockSizeCap-output.txt`.
3. Clean up: `rm -rf $WORK/src` when stage 4 is done. No processes outlive surefire.

**B2f. Predictions.** Let `e = h + align(key.heapSize()) + LruCachedBlock.PER_BLOCK_OVERHEAD` (≈ h + ~150 B).

| Knob | dSizeBig | blocksBig | failed | hitsBig | dHeapMiB | dSizeSmall / blocksSmall |
|---|---|---|---|---|---|---|
| default (16 MiB) | exactly 40·e (≈ 160 MiB) | 40 | 0 | 40 | ≈ 160 (±20) | ≈ 40·(64 KiB+ε) / 40 |
| `h` | 40·e | 40 | 0 | 40 | ≈ 160 | same |
| `h-1` | 0 | 0 | 40 | 0 | ≈ 0 (±20) | same |
| 1 MiB | 0 | 0 | 40 | 0 | ≈ 0 | same |
| 8 MiB | 40·e | 40 | 0 | 40 | ≈ 160 | same |

The claim is wrong if any run with knob < h shows blocksBig > 0 or dSizeBig > 0, or dHeapMiB of about 160.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Table B2f matches | Confirmed: line 505 decides admission at `heapSize() > knob`, and retained heap follows the knob. |
| Knob < h but blocksBig > 0 or dSizeBig > 0 | Refuted: blocks above the cap are cached (some bypass of line 505). |
| Knob < h, blocksBig = 0, but dHeapMiB ≈ 160 | Accounting follows the knob but real heap does not (the cache keeps references elsewhere). Refutes the heap part of the claim. |
| Knob = h rejects, or h-1 caches | The boundary is not as traced (off by one, or a different operand from `heapSize()`). The trace needs amending. |
| Default/8 MiB runs also reject | The key is not read as traced, or `h` > 8 MiB. Check the printed `h`. Not confirmed. |
| Small blocks not cached in some run | Positive control failed: the cache is not accepting anything, so the run is invalid. |

> **Amendment A4 (stage-4 audit, 2026-12-08) — frozen unit bands and verdict words (B2f/B2g).** N = 50 (A2). Arms:
> `default` (unset), `eq` (= h), `8MiB` admit; `eqMinus1` (= h − 1), `1MiB` reject. Bands applied by `analyze.py unit`
> (known-answer checked before the freeze):
>
> | Kind | Band |
> |---|---|
> | valid | surefire `Tests run: 1, Failures: 0, Errors: 0`; all five arms printed; 4,194,304 < h < 4,195,328; `eq`/`eqMinus1` knobs = h / h − 1 |
> | claim | admitting arms: blocksBig = dataBlocksBig = 50, failed = 0, hitsBig = 50, dSizeBig = 50·eBig **exactly** |
> | claim | rejecting arms: blocksBig = dataBlocksBig = 0, dSizeBig = 0, hitsBig = 0, failed = 50, and exactly one WARN line naming `larger than <knob>` |
> | claim | retained heap: admitting arms dHeapB ∈ [50·eBig − 2 MiB, 50·eBig + 6 MiB]; rejecting arms dHeapB ∈ [−2 MiB, +6 MiB]; min(admitting) − max(rejecting) ≥ 150 MiB |
> | claim | control in every arm: 40 small blocks admitted (blocks = data = 40, failed +0, hits 40, dSizeSmall = 40·eSmall exactly) |
> | secondary | `allocBigB` (recorded); total WARN lines = 2 (one per rejecting arm); `O24-SHUTDOWN` outcome |
>
> Heap allowance: +6 MiB covers the 64 KiB map table, a WARN log event, and one stray block-sized array (4.0 MiB; none
> expected after A3 step 2); −2 MiB / +2 MiB covers small objects (JIT, class loading after the warm-up, the `O24` string
> formatting) at object granularity (the reading is taken right after a full GC, so it has no TLAB granularity).
>
> Verdict words for B2g: row 1 (all claim and valid bands met) → **Confirmed — caps**. Row 2 (a rejecting arm caches a
> big block) → **Refuted** (effect `does not cap`, or `caps only on some paths (bypass)` if only some are cached). Row 3
> (rejecting arm counters 0 but dHeapB ≥ 150 MiB) → **Refuted — does not cap** (heap). Row 4 (boundary: `eq` rejects or
> `eqMinus1` admits, while `1MiB` rejects and `default`/`8MiB` admit) → **Not confirmed** (trace to amend; effect caps).
> Row 5 (`default`/`8MiB` reject) → **Not confirmed**. Row 6 (small control fails) → **Invalid**. Added row 7: all
> counters exact and the order relation holds, but a heap band is missed → **Partial — caps** (does not settle the tier).

**B2h. Controls.**
- The small-block phase in the same cache instance shows the cache accepts inserts in every configuration.
- The `default`/`8MiB` runs show that the same big blocks are cached when the knob is above `h`.
- With `evictionThread=false` and a 512 MiB cache, neither eviction nor the hard limit runs. `failed` can only come from line 505, because the hard-limit path also calls `failInsert()` but cannot trigger here.
- Each run uses a new cache, so the runs do not affect each other.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host. Pseudo-distributed on the local filesystem, with three JVMs: HBase-managed ZooKeeper, HMaster, one RegionServer.
- **Disk:** `$WORK=/mydata/o24-s4` on local disk with ≥ 5 GB free (`df -h /mydata`). The data is about 0.5 GB of HFiles plus WAL plus compaction temp files.
- **Memory:** ≥ 4 GB RAM free.
- **Build** (from the copy in B2a, never the shared tree):
  ```
  cd $WORK/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK
  HB=$WORK/hbase-2.6.7
  ```
- **`$HB/conf/hbase-env.sh`** (append):
  ```
  export JAVA_HOME=<jdk8 or 11>
  export HBASE_HEAPSIZE=2g
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=$WORK/logs
  export HBASE_PID_DIR=$WORK/pids
  ```
- **`$HB/conf/hbase-site.xml`.** Non-default ports avoid other users on a shared node; check them first with `ss -ltn | egrep ':2(6000|6010|6020|6030|2181)'`.

  | Key | Value |
  |---|---|
  | `hbase.cluster.distributed` | `true` |
  | `hbase.rootdir` | `file://$WORK/data/hbase` |
  | `hbase.wal.dir` | `file://$WORK/data/wal` |
  | `hbase.tmp.dir` | `$WORK/tmp` |
  | `hbase.zookeeper.property.dataDir` | `$WORK/zk` |
  | `hbase.zookeeper.property.clientPort` | `22181` |
  | `hbase.master.port` | `26000` |
  | `hbase.master.info.port` | `26010` |
  | `hbase.regionserver.port` | `26020` |
  | `hbase.regionserver.info.port` | `26030` |
  | `hbase.unsafe.stream.capability.enforce` | `false` (local filesystem) |
  | `hfile.block.cache.policy` | `AdaptiveLRU` |
  | `hfile.block.cache.size` | `0.4` |
  | `hbase.lru.max.block.size` | the knob (B3b) |

  Notes on this configuration:
  - `$WORK` must be written as the literal absolute path in the XML.
  - Do not set `hbase.bucketcache.ioengine`. That keeps L1 as the only cache, so data blocks go to `LruAdaptiveBlockCache` rather than to an L2.
  - Memstore 0.4 + cache 0.4 ≤ 0.8 passes the heap check (`MemorySizeUtil.java:100-121`).

> **Amendment A5 (stage-4 audit, 2026-12-08) — replaces the B3a environment, build and start/stop.** Node `pc75`;
> `C=/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-run1/cluster`. **No build:** the distribution is a copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7`
> (built 2026-12-07, Hadoop 3.4.3 profile) at `$C/hbase`, its conf copied to `$C/conf` (`HBASE_CONF_DIR`), with
> `export HBASE_HEAPSIZE=2g` appended to the copied `hbase-env.sh` (every HBase JVM, the shell included, gets `-Xmx2g`;
> the shipped default on this node is 30 GiB); GC is `bin/hbase`'s default CMS on JDK 8; the RegionServer also gets
> `-Xloggc` (via `HBASE_REGIONSERVER_OPTS`). `hbase-site.xml` holds exactly the B3a keys with absolute paths under `$C`
> (`hbase.rootdir=file://$C/data/hbase`, `hbase.wal.dir=file://$C/data/wal`, `hbase.tmp.dir=$C/tmp`, ZK data `$C/zk`,
> ports 22181/26000/26010/26020/26030) plus the knob. SSH to localhost fails on the nodes, so `start-hbase.sh` and
> `stop-hbase.sh` are replaced by `hbase-daemon.sh start zookeeper|master|regionserver` and
> `hbase master stop --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit (TERM/KILL
> after 180 s). `jps` is replaced by `ps -eo user,pid,comm` and the pid files in `$C/pids`. Harness: `cluster-run.sh`
> (`precheck`, `instcheck`, `load`, `run A|B|C`), every step logged.

**B3b. Knobs.** `hbase.lru.max.block.size` in `hbase-site.xml`. Each change needs a RegionServer restart (B3e does a full `stop-hbase.sh`/`start-hbase.sh`). The data written once in `hbase.rootdir` stays across restarts.

| Run | Knob | Why |
|---|---|---|
| A | key absent → 16777216 | default |
| B | 8388608 | above the ~4.2 MB data blocks |
| C | 1048576 | below the data blocks of `t_big`, above those of `t_small` |

**B3c. Workload.** Through `hbase shell` (normal client path).
1. Create the tables:
   ```
   create 't_big',   {NAME=>'f', BLOCKSIZE=>'4194304', BLOCKCACHE=>'true', COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOOMFILTER=>'NONE'}
   create 't_small', {NAME=>'f', BLOCKSIZE=>'65536',   BLOCKCACHE=>'true', COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOOMFILTER=>'NONE'}
   ```
   4 MiB is within the 1K–16 MiB range allowed by `TableDescriptorChecker.java:176-180`.
2. Load the data once, from `$WORK/load.rb`:
   ```ruby
   v = 'x' * 102400
   (0...4000).each { |i| put 't_big', format('r%06d', i), 'f:q', v }
   w = 'y' * 10240
   (0...10000).each { |i| put 't_small', format('r%06d', i), 'f:q', w }
   flush 't_big'; flush 't_small'
   major_compact 't_big'; major_compact 't_small'
   ```
   Then poll `compaction_state 't_big'` and `compaction_state 't_small'` until both show `NONE`.

Block arithmetic (the writer finishes a block once ≥ BLOCKSIZE bytes are written, `HFileWriterImpl.java:362-370`):
- **`t_big`:** one cell ≈ 102 450 B. 40 cells = 4.098 MB < 4 194 304, and 41 cells = 4.200 MB ≥ 4 194 304, so a block ≈ 41 cells ≈ 4.2 MB (`heapSize` ≈ 4.0 MiB). That gives ≈ 98 data blocks, ≈ 410 MB ≈ 391 MiB in total.
- **`t_small`:** one cell ≈ 10 290 B. 7 cells per block ≈ 72 KB, ≈ 1429 data blocks, ≈ 103 MB ≈ 98 MiB in total.
- **Cache size:** `maxSize` ≈ 0.4 × JVM max heap ≈ 0.4 × ~1.9 GiB ≈ 760–800 MiB, read from `blockCacheFreeSize` + `blockCacheSize` at start. Its acceptable size ≈ 750 MiB is above 391 + 98 MiB, so neither eviction nor the hard limit runs in any run.

Per run:
```
count 't_small', INTERVAL=>2000, CACHE=>100, CACHE_BLOCKS=>true
count 't_big',   INTERVAL=>1000, CACHE=>100, CACHE_BLOCKS=>true
count 't_big',   INTERVAL=>1000, CACHE=>100, CACHE_BLOCKS=>true
```
`count` takes `CACHE_BLOCKS` (`count.rb:50-89`, `table.rb:321-326`). Each run lasts a few minutes.

> **Amendment A6 (stage-4 audit, 2026-12-08) — B3c tables and load.** Both tables are created with
> `{SPLIT_POLICY => 'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}`: with one region on one server
> the default `SteppingSplitPolicy` splits at 2 × 128 MiB = 256 MiB, and `t_big` holds ≈ 410 MB, so it would split during
> the load (lesson of orders 5–6). The load (B3c step 2, `load.rb`) is followed by waiting until each table has **one**
> HFile and `compaction_state` is `NONE` for both; the layout is recorded (`du -sb`, `ls`, `hbase hfile -m` trailer:
> `entryCount`, `dataIndexCount`), and the RegionServer's `regionCount` after the load is the count every run waits for
> before its baseline.

**B3d. Observables and instruments.**
- **RegionServer JMX:** `curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`. Read these fields (names from `MetricsRegionServerSource.java:323-357`):
  - `blockCacheSize`
  - `blockCacheCount`
  - `blockCacheDataBlockCount`
  - `blockCacheFailedInsertionCount`
  - `blockCacheFreeSize`
  - `blockCacheMissCount`
- **Per file:** `curl -s 'http://localhost:26030/rs-status?format=json&bcn=L1&bcv=file'` gives `count`, `countData`, `size` and `sizeData` for each cached HFile (`blockCacheView.jsp:49`, `BlockCacheUtil.java:128-140`). Map file names to tables with `ls -R $WORK/data/hbase/data/default/`.
- **Retained heap:** RS pid from `jps | grep HRegionServer`. Run `jcmd <pid> GC.run`, then `jstat -gc <pid>` (OU = old-gen used in KB) and `jcmd <pid> GC.heap_info`.
- **Policy check:** `jcmd <pid> Thread.print | grep -c 'LruAdaptiveBlockCache.EvictionThread'` must be 1 (`LruAdaptiveBlockCache.java:1013`). Also `grep LruAdaptiveBlockCacheStatsExecutor` (`:238`).
- **Log:** `grep -c 'Trying to cache too large a block' $WORK/logs/hbase-*-regionserver-*.log`.
- **Sampling:** the metrics refresh about every 5 s (wrapper period). Wait 15 s after each `count` before reading.

What cannot be observed directly: the heap of only the cached blocks. Old-gen-after-full-GC includes memstore (empty after flush, apart from new writes, of which there are none) and baseline objects. The differences between runs isolate the cache.

> **Amendment A7 (stage-4 audit, 2026-12-08) — B3d instruments (checked on an empty cluster before the freeze,
> `run1/cluster/instcheck.txt`).**
> - *Retained heap:* `jcmd <rs> GC.class_histogram` (JDK 8 `jcmd`) at M0, M1, M2, M3: a forced full GC, then live objects
>   only; the `[B` bytes are the banded quantity (cached blocks are `byte[]`), `Total` and `jstat -gc` OU are recorded.
>   (OU alone after `GC.run` under CMS can leave live objects in the young generation.)
> - *Metrics timing:* the RegionServer wrapper refreshes every 5 s and `/jmx` values are cached for 10 s, so each M is read
>   **35 s** after the `count` returns (was 15 s). Fields add `blockCacheHitCount`, `blockCacheEvictionCount`,
>   `regionCount`, `memStoreSize`.
> - *Policy check:* count thread-dump **header** lines `"….LruAdaptiveBlockCache.EvictionThread"` (must be 1); the filed
>   `grep -c 'LruAdaptiveBlockCache.EvictionThread'` also counts stack frames (`$` matches `.`) and read 4 in the
>   instrument check. The effective knob, policy and cache size are read from the RegionServer's `/conf` servlet.
> - *Cache capacity:* `blockCacheSize + blockCacheFreeSize` at M0 = `maxSize`; validity requires
>   0.99 × maxSize > 520 MiB and `blockCacheEvictionCount` unchanged M0→M3 (neither eviction nor the hard limit ran).
> - *Per-file view:* `/rs-status?…` redirects to `/regionserver.jsp` and drops the query; the working URL is
>   `/regionserver.jsp?format=json&bcn=L1&bcv=file`, but in 2.6.7 it prints `{}` per file (BlockCacheUtil's Gson excludes
>   private fields, and every field of `CachedBlockCountsPerFile` is private). It is recorded only and no row uses it.
> - *Readings per run* (B3e step 3): restart, wait for `regionCount` = the post-load count + 20 s, policy check, M0, count
>   `t_small`, M1, count `t_big`, M2, count `t_big`, M3, WARN grep, stop. Each `count` output must show 10000 / 4000 rows.

**B3e. Procedure.**
1. Do the build and configuration in B3a. Start: `$HB/bin/start-hbase.sh`. Wait until `echo status | $HB/bin/hbase shell -n` reports 1 live server.
2. Do the load in B3c, once (with the knob absent, i.e. run A's configuration). Wait for compaction to finish. Record `du -sh $WORK/data/hbase/data/default/t_*`: about 410 MB and about 103 MB.
3. For each run in the order A, B, C:
   1. Set the knob in `hbase-site.xml` (remove the property for A).
   2. Restart, so the cache starts empty: `$HB/bin/stop-hbase.sh`, check with `jps` that only `Jps` is left, then `$HB/bin/start-hbase.sh`. Wait for 1 live server and for the `t_big`/`t_small` regions to be open (`list_regions 't_big'`).
   3. Run the policy check (B3d).
   4. Take the baseline: JMX snapshot M0; `jcmd GC.run`; `jstat -gc` → OU0.
   5. Scan `t_small`, wait 15 s, take JMX snapshot M1 and the per-file JSON.
   6. Scan `t_big`, wait 15 s, take M2 and the per-file JSON. Then `jcmd GC.run` and `jstat -gc` → OU2.
   7. Scan `t_big` again, wait 15 s, take M3.
   8. Run the log grep.
4. Shut down: `$HB/bin/stop-hbase.sh`. `jps` must show no `HMaster`, `HRegionServer` or `HQuorumPeer`. If any are left: `$HB/bin/hbase-daemon.sh stop regionserver|master|zookeeper`, then `kill <pid>`.

**B3f. Predictions.** Δ means the difference between snapshots.

| Reading | Run A (16 MiB) | Run B (8 MiB) | Run C (1 MiB) |
|---|---|---|---|
| M1−M0 `blockCacheDataBlockCount` (`t_small`) | ≈ 1429 | ≈ 1429 | ≈ 1429 |
| M1−M0 `blockCacheSize` | ≈ 98–105 MiB | same | same |
| M2−M1 `blockCacheDataBlockCount` (`t_big`) | ≈ 98 | ≈ 98 | **0** |
| M2−M1 `blockCacheSize` | ≈ 390–400 MiB | same | **< 1 MiB** (index blocks only) |
| M2−M1 `blockCacheFailedInsertionCount` | 0 | 0 | **≈ 98** |
| M3−M2 `blockCacheFailedInsertionCount` | 0 | 0 | ≈ 98 again |
| M3−M2 `blockCacheMissCount` | ≈ 0 (hits) | ≈ 0 | ≈ 98 (re-read from disk) |
| Per-file JSON, `t_big` HFile `countData` | ≈ 98 | ≈ 98 | 0 (or file absent) |
| OU2 − OU0 | ≈ 490–510 MiB | same | ≈ 100 MiB (≈ 390 MiB below run A) |
| WARN "Trying to cache too large a block" lines | 0 | 0 | ≥ 1 (≈ 3 after both scans: logged at failed inserts 50, 100, 150) |

The claim is wrong if run C caches any `t_big` data block (Δ`blockCacheDataBlockCount` > 0 or Δ`blockCacheSize` ≥ 4 MiB at M2−M1), or if OU2−OU0 in run C is within 100 MiB of run A.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| B3f matches | Confirmed: the cap governs which blocks the real RegionServer's cache retains, and the cache's heap follows the knob. |
| Run C: `t_big` blocks cached (`countData` > 0, Δsize ≈ 390 MiB) | Refuted: the cap is not enforced on the real read path. |
| Run C: metrics show 0 cached, but OU2−OU0 ≈ run A | Accounting follows the knob, but retained heap does not. Refutes the memory part. |
| Run A/B: `t_big` not cached either | Positive control failed, or the policy is not `AdaptiveLRU` (check the threads), or blocks are larger than expected (check `sizeData`/`countData`). Not confirmed. |
| `t_small` not cached in any run | Caching on read is not working (`CACHE_BLOCKS`, CF `BLOCKCACHE`). Invalid run. |
| Run C `failedInsertion` stays 0 and nothing is cached | The blocks never reached `cacheBlock`. Not confirmed. |

> **Amendment A8 (stage-4 audit, 2026-12-08) — retained copies, block arithmetic, frozen cluster bands, verdict words
> (B3f/B3g).**
> - *Copies on the read path.* With only an L1 cache, `shouldUseHeap` is true when the block is to be cached
>   (`HFileReaderImpl.java:1312-1330`), so a data block is read into one heap `byte[onDiskSizeWithHeader + 33]` (the
>   extra 33 bytes are the next block's header). `getBlockForCaching` (`BlockCacheUtil.java:276-293`) wraps a
>   `duplicate()` of that same buffer; a heap buffer `hasArray()`, so the cached block is an `ExclusiveMemHFileBlock` and
>   `asReferencedHeapBlock` only `retain()`s it (no clone). Retained per cached block: that one array plus a few hundred
>   bytes; a rejected block's array is released with the RPC.
> - *Arithmetic (recomputed).* A `t_big` cell is a KeyValue of 4 + 4 + 21 (key: row `r000000`, `f`, `q`, ts, type) +
>   102,400 = 102,429 B, + 2 (tags length, HFile v3) + 1 (mvcc vlong) ≈ 102,432 B. 40 cells = 4,097,280 < 4,194,304 ≤
>   41 cells = 4,199,712, so 41 cells per block (robust for any cell size in 102,301–104,857 B): 97 blocks of 41 + 1 of 23
>   = **98 data blocks**, heapSize ≈ 4.2 MB (≈ 4.0 MiB; 2.36 MB for the last) — all > 1 MiB and < 8 MiB; total ≈ 409.9 MB
>   = **390.9 MiB** with headers and checksums. `t_small`: 10,272 B per cell, 7 per block, **1429 data blocks**,
>   ≈ 98.8 MiB accounted. Cache: ≈ 0.4 × max heap ≈ 790 MiB (`acceptable` ≈ 783 MiB > 391 + 99 MiB).
> - *Noise allowances.* Up to 2 `hbase:meta`/namespace data blocks may be cached during a window (client lookups); one
>   uncached `t_big` block (≤ 4.2 MB) may still be referenced at a reading; MSLAB chunks (2 MiB each) for system-table
>   writes; small RPC/metrics objects.
>
> | Kind | Run | Band |
> |---|---|---|
> | valid | A, B, C | 1 `LruAdaptiveBlockCache.EvictionThread`; `/conf`: policy `AdaptiveLRU`, knob absent / 8388608 / 1048576; counts 10000 / 4000 / 4000 rows; 0.99 × maxSize > 520 MiB; evictions M0→M3 = 0 |
> | claim | A, B, C | `t_small` (M1 − M0): Δ`blockCacheDataBlockCount` ∈ [1420, 1440], Δ`blockCacheSize` ∈ [94, 104] MiB, Δfailed = 0 |
> | claim | A, B | `t_big` (M2 − M1): Δdata blocks ∈ [96, 102], Δ`blockCacheSize` ∈ [380, 400] MiB, Δfailed = 0, 0 WARN lines |
> | claim | C | `t_big` (M2 − M1): Δdata blocks ∈ [0, 2], Δ`blockCacheSize` < 1 MiB, Δ`blockCacheFailedInsertionCount` ≥ 96, ≥ 1 WARN line |
> | claim | A, B | Δ`[B` live bytes (histogram M2 − M1) ∈ [375, 410] MiB |
> | claim | C | Δ`[B` live bytes (M2 − M1) ∈ [−12, +12] MiB; and min(A, B) − C ≥ 350 MiB |
> | secondary | all | M3 − M2 failed / miss / hit deltas, exact WARN count (≈ 3 in C: failed inserts 50, 100, 150), histogram `Total`, jstat OU, per-file view, `hbase hfile -m` block count |
>
> Verdict words for B3g: row 1 (all claim and valid bands met) → **Confirmed — caps**. Row 2 (run C caches `t_big`) →
> **Refuted — does not cap**. Row 3 (run C counters 0 but Δ`[B` within 100 MiB of run A) → **Refuted — does not cap**
> (memory). Row 4 (A/B do not cache `t_big`) → **Not confirmed**. Row 5 (`t_small` not cached) → **Invalid**. Row 6
> (C failed stays 0 and nothing cached) → **Not confirmed**. Added row 7: the direction holds (C rejects, A/B admit,
> heap difference ≥ 350 MiB) but a claim band is missed → **Partial — caps** (does not settle the tier).

**B3h. Controls.**
- `t_small` (blocks of about 72 KB, below every knob) in the same JVM and run shows the cache admits blocks in each configuration.
- Runs A and B show the same `t_big` scan does fill the cache (about 390 MiB) when the knob is above the block size. That is the positive control.
- A restart before every run gives an empty cache.
- The cache is large enough that neither eviction nor the hard capacity limit runs, so failed inserts can only come from line 505.
- The policy is confirmed by thread name.
- No writes happen during the measurements, so memstore stays near 0.

**B4. Risks and cleanup.**
- **Disk:** ≈ 1 GB under `$WORK` (HFiles, WAL, compaction temp files) plus about 3 GB for the source copy and the Maven build. `~/.m2` grows by about 2 GB. Use local disk only, never NFS or the shared repository.
- **Memory:** a 2 GB RS heap plus about 1 GB each for HMaster and ZooKeeper defaults. Under the default `HBASE_HEAPSIZE` the master also takes 2 GB, so plan for about 5 GB in total.
- **Ports:** 22181 and 26000–26030. Check they are free before starting, and change them if not.
- **Leftover processes:** after each run and at the end, `stop-hbase.sh` then `jps`. Kill any leftover `HMaster`/`HRegionServer`/`HQuorumPeer` started by this run, and only by pid from `$WORK/pids`.
- **Cleanup:** `rm -rf $WORK` once the results are filed. The unit tier leaves no processes; surefire forks exit.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java
- https://raw.githubusercontent.com/apache/hbase/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java (diffed against the local copy: identical)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java (grep: lines 147-148, 164, 262, 275, 299-300, 396-403)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCache.java (lines 51-54)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java (heapSize, isSharedMem, constructor, deepCloneOnHeap)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruCachedBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheStats.java (failInsert)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java (lines 1295, 1312-1330, 1400-1465)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileWriterImpl.java (checkBlockBoundary)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (lines 685-700, 873)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (line 335-336)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/http/RSStatusConstants.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (class declaration)
- hbase-server/src/main/java/org/apache/hadoop/hbase/client/ClientSideRegionScanner.java (lines 71-76)
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java (lines 165-190)
- hbase-server/src/main/resources/hbase-webapps/regionserver/blockCacheView.jsp, blockCacheLevel.jsp, regionserver.jsp
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveBlockCache.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
- hbase-common test SmallTests.java (TAG)
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options; not used)
- hbase-shell/src/main/ruby/hbase/table.rb, hbase-shell/src/main/ruby/shell/commands/count.rb
- pom.xml (surefire, JUnit versions)

## D. Stage-4 feedback

- **2026-12-08, stage 4 run 1 (node `pc75`, autonomous worker o24):** results in
  `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.md`.
  Audit amendments A1–A8 (2026-12-08) above; frozen sha256 `f301cb51886e9d2bbfa87829f223cf802c924ca53ae122268b246f1d50d57056`
  (as filed `8cd8f4beb0f231cd45329f07fbe886af727f8ca15416e7585ea25e47532c984e`).
- **Unit (B2): Confirmed — caps** (B2g row 1). h = 4,194,592: knob h, 8 MiB and the default cached 50/50 blocks, accounted
  exactly 50·e = 209,739,200 B, +200.06 MiB live heap; knob h − 1 and 1 MiB cached 0/50, 50 failed inserts and one
  `Trying to cache too large a block … larger than <knob>` WARN each, −0.02 MiB. Strict boundary as traced (section A, A3 item 5).
- **Cluster (B3): Confirmed — caps** (B3g row 1). 98 `t_big` data blocks of ≈ 4.2 MB: runs A (16 MiB) and B (8 MiB) cached
  98 blocks, 390.90 MiB accounted, +390.19 MiB live `byte[]`; run C (1 MiB) cached 0, 0 B, −0.28 MiB, 99 failed inserts per
  scan, 3 WARN lines. `t_small` (1429 blocks, 98.78 MiB) cached in every run.
- **Effect:** caps. **Outcome class: true positive** (estimate positive). No retry.
- Side findings (not about the claim): `shutdown()` NPE when `evictionThread=false` (`:1343`); the per-file block-cache JSON
  view prints `{}` (private fields excluded by `BlockCacheUtil`'s Gson); one block is read twice per scan (99 offers for 98
  blocks, the pread-to-stream switch).
