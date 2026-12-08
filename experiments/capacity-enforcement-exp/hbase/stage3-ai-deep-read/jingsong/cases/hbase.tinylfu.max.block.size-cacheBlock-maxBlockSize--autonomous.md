# hbase.tinylfu.max.block.size — verification solution  <!-- file: cases/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target: [`TinyLfuBlockCache.java:98`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L98) (`this.maxBlockSize = maxBlockSize;` in the constructor `TinyLfuBlockCache(long, long, long, Executor)`). That line is an assignment, not an if statement. The check that uses the stored value is [`TinyLfuBlockCache.java:187`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L187) (`if (value.heapSize() > maxBlockSize)` in `cacheBlock(BlockCacheKey, Cacheable)`). This file treats line 187 as the main enforcement point and names the case after it. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. Every insertion into the TinyLFU L1 block cache goes through the line-187 check. The check compares the block's own `heapSize()`, which is the same number Caffeine uses as the entry's weight. A block whose heap size is above `hbase.tinylfu.max.block.size` is never stored, so no on-heap cached block is larger than the limit. What it caps is the heap that the cache keeps per block. It does not cap the cache's total size (`hfile.block.cache.size` does that), and it does not cap the transient copy that the read path makes. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.tinylfu.max.block.size` (exact key, no placeholder).
- Kind: configuration key.
- Declaration: [`TinyLfuBlockCache.java:58`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L58) `private static final String MAX_BLOCK_SIZE = "hbase.tinylfu.max.block.size";`. Its default sits next to it at `TinyLfuBlockCache.java:59` `DEFAULT_MAX_BLOCK_SIZE = 16L * 1024L * 1024L`.
- Read at: `TinyLfuBlockCache.java:80`, `conf.getLong(MAX_BLOCK_SIZE, DEFAULT_MAX_BLOCK_SIZE)`. It is passed to the 4-argument constructor and stored at `TinyLfuBlockCache.java:98`.
- `hbase-default.xml` entry: none. The key is not in `hbase-common/src/main/resources/hbase-default.xml`; `grep -n tinylfu` finds nothing. The Java constant is therefore the only default.
- Unit: bytes, compared against `Cacheable.heapSize()`.
- Default: 16,777,216 B (16 MiB).
- Setting it and when it applies: set it in `hbase-site.xml` on the RegionServer. It is read only once, when the block cache is built: `BlockCacheFactory.createFirstLevelCache` → `new TinyLfuBlockCache(cacheSize, blockSize, ForkJoinPool.commonPool(), c)` (`BlockCacheFactory.java:151-152`), called from `HRegionServer` at startup (`HRegionServer.java:696`). The field is `final` (`TinyLfuBlockCache.java:64`), and no reconfiguration hook rebuilds the cache, so `update_config` has no effect. A change needs a RegionServer restart.
- Process that reads it: the RegionServer (or an HMaster that carries tables, `HRegionServer.java:691-696`). The key is used only when `hfile.block.cache.policy` = `TinyLFU` (`BlockCacheFactory.java:50-51,143,151`; default `LRU`, `hbase-default.xml` "hfile.block.cache.policy").
- Related constraints, not the subject of this case: the cache's total capacity `maximumSizeInBytes` comes from `hfile.block.cache.size` (default 0.4 of max heap) or `hfile.block.cache.memory.size` (`MemorySizeUtil.getOnHeapCacheSize`, `MemorySizeUtil.java:304-328`). It is used as Caffeine `maximumWeight` (`TinyLfuBlockCache.java:93`). The sibling keys `hbase.lru.max.block.size` (`LruBlockCache.java:147`, check at `LruBlockCache.java:396`) and the same key in `LruAdaptiveBlockCache.java:196,505` do the same job for the other L1 policies.

**A2. What it caps.**
- Resource: RegionServer JVM heap held by the TinyLFU L1 block cache.
- Compared quantity: `value.heapSize()` of the block offered for caching (`TinyLfuBlockCache.java:187`). For an `HFileBlock` this is `align(FIXED_OVERHEAD + fileContext.heapSize() + align(bufWithoutChecksum.capacity() + MULTI_BYTE_BUFFER_HEAP_SIZE))` (`HFileBlock.java:719-727`). That is the block's buffer capacity plus a few hundred bytes of object overhead.
- Effect: the limit is a per-entry admission ceiling. No single cached block can weigh more than `maxBlockSize`. Because of this, the cache's total heap is made only of blocks of at most that size. The total itself is bounded separately by `maximumWeight`.

**A3. Mechanism.**
1. Construction. `TinyLfuBlockCache(long, long, Executor, Configuration)` reads the key (`:78-82`). The 4-argument constructor builds a Caffeine cache with `maximumWeight(maximumSizeInBytes)` and weigher `min(value.heapSize(), Integer.MAX_VALUE)` (`:93-97`), then stores `this.maxBlockSize = maxBlockSize` (given target, `:98`).
2. Insertion. Both `cacheBlock` overloads end in `cacheBlock(BlockCacheKey, Cacheable)`: `:181-183` delegates to it, and the 4-argument default `BlockCache.cacheBlock(key, buf, inMemory, waitWhenCache)` delegates to `:181` (`BlockCache.java:51-54`). The check is [`TinyLfuBlockCache.java:187`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L187) `if (value.heapSize() > maxBlockSize)`.
   - True (block too large): `stats.failInsert()` is incremented (`:189`, `CacheStats.java:294-295`). Every 50th failure logs a WARN, "Trying to cache too large a block ... which is larger than ...". The log prints `DEFAULT_MAX_BLOCK_SIZE` instead of the configured `maxBlockSize` (`:190-192`), so the WARN always says `16,777,216` whatever the knob is. Nothing is put into the cache, and the block is released by the caller after use.
   - False (heapSize ≤ limit; equality is admitted): `asReferencedHeapBlock` either deep-clones a shared-memory/off-heap block onto the heap (`:215-220`, `HFileBlock.java:2214-2218`) or retains the block (`:223`). Then `cache.put(key, value)` (`:196`). The total is then bounded by Caffeine's weighted eviction against `maximumWeight`.
3. Callers on the read path: `HFileReaderImpl.readBlock` → `cache.cacheBlock(cacheKey, unpackedNoChecksum or compressed block, ...)` (`HFileReaderImpl.java:1438,1453`) when `cacheBlock && cacheOnRead`. Meta blocks are cached at `HFileReaderImpl.java:1295`. The victim-cache refill (`TinyLfuBlockCache.java:168-171`) also goes through `cacheBlock` and so through the check.
4. Bypasses and overshoot:
   - `cache.put` appears only at `:196`. The package-private `cache` field (`:69`) is reachable only from tests in the same package.
   - The check is on the incoming value's `heapSize()`. For a shared-memory block the stored object is a deep clone whose buffer capacity equals the source `limit()` (`HFileBlock.java:2216`). The clone's heap size is therefore ≤ the checked size, so this does not overshoot.
   - A rejected block still occupies heap while the read that produced it is in flight. The constraint governs retention only.
   - If the limit is set above `maximumWeight`, Caffeine may admit such an entry and then evict it at the next maintenance (a weight above the maximum cannot stay). The effective per-entry ceiling is then `min(maxBlockSize, maximumWeight)`. This comes from Caffeine's documented weighted-eviction behaviour and is not checked against the Caffeine 2.8.1 source (`pom.xml:578`).
5. When it can bind at all. A block holds at least one cell, and the writer closes a block only at a boundary check after cells are appended (`HFileWriterImpl.java:362-374`). So a block exceeds the family `BLOCKSIZE` (default 64 KiB, `HConstants.java:51`) when one cell is larger than that. With the default 16 MiB limit and `hbase.server.keyvalue.maxsize` = 10,485,760 (`hbase-default.xml`), uncompressed data blocks practically never reach the default limit. The knob only bites when it is lowered below the size of real blocks, or with large `BLOCKSIZE` families.
6. With a BucketCache configured (`CombinedBlockCache`), only meta blocks (index/bloom) go to L1 (`CombinedBlockCache.java:71-77`). Those are small, so the knob is practically inert in that layout. The test therefore uses TinyLFU alone (no `hbase.bucketcache.ioengine`).

**A4. Other consumers.**
- The heap is shared with memstores (`hbase.regionserver.global.memstore.size`), RPC buffers and call queues, scanner results, and the transient read copies of rejected blocks. None of these is governed by this key.
- The L1 cache's total size (`hfile.block.cache.size` / `hfile.block.cache.memory.size`) is a separate constraint.
- The off-heap `ByteBuffAllocator` pool (`hbase.server.allocator.*`) and any L2 BucketCache are outside this key.
- `TinyLfuBlockCache` also holds index and bloom blocks in a non-combined layout. These pass through the same check but are normally ≤ 128 KiB.

**A5. Evidence beyond the source.**
- The existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestTinyLfuBlockCache.java` `testMaxBlockSize` (lines ~168-190) inserts 10 items of 2×blockSize into a cache whose max block size is `blockSize`. It asserts `getBlockCount()==15` (only the small ones), that the large ones are absent, and `getFailedInserts()==10`. It uses the 4-argument constructor, so it does not exercise the configuration key.
- No JIRA or reference-guide page was consulted. The key is undocumented in `hbase-default.xml`.

## B. Verification solution

**B1. Claim under test.** With `hfile.block.cache.policy=TinyLFU`, a block whose `heapSize()` is greater than `hbase.tinylfu.max.block.size` is never retained in the L1 cache, and a block at or below it is retained. The claim has three parts:
- Lowering the key below the heap size of a table's data blocks stops those blocks from adding to the cache's size, block count and retained RegionServer heap.
- Each rejected offer adds one failed insertion.
- Raising the key above that size restores the caching (cache size and retained heap grow by about one block heap size per block read).

### B2. Unit tier

**B2a. Environment and build.**

> **A1 (2026-12-08, stage-4 audit; runbook only, B2f/B2g unchanged by it).** Environment and build on the stage-4 node:
> - Node `pc99`, JDK 8 `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`), Maven 3.6.3 online, `-Dhadoop.profile=3.0`.
> - Source copy: `copy-source.sh pc99:$B/src` (`$B=/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-run1`),
>   not `rsync ~/hbase-2.6.7`. **No `mvn install`** (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which the
>   node already holds from its full build): the test class is copied into the copy and run with
>   `mvn -B -pl hbase-server test -Dtest=TestTinyLfuMaxBlockSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
>   (harness `unit-run.sh precheck|run`). Pass/fail is read from the surefire counts, not Maven's exit code.
> - The class is tagged `@Tag(SmallTests.TAG)` (as the existing `TestTinyLfuBlockCache`, `:39`), not `MediumTests`: a
>   MediumTests class runs only in surefire's second execution. Surefire fork: `-Xmx2200m -Xms1000m`
>   (`hbase-surefire.argLine`, `pom.xml:728,739`), no GC flag (Parallel GC on JDK 8); the test prints its JVM arguments.
- JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk first, for example `rsync -a ~/hbase-2.6.7/ /mydata/<runner>/hbase-src/`, and work only in the copy.
- Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test: `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestTinyLfuMaxBlockSizeCap.java`, in package `org.apache.hadoop.hbase.io.hfile` so that it can call the package-private `cache.cache.cleanUp()`. Use JUnit 5 annotations like the existing `TestTinyLfuBlockCache` (`@Tag(IOTests.TAG)`, `@Tag(MediumTests.TAG)`, `org.junit.jupiter.api.Test`).
- The surefire default heap is `-Xmx2200m` (`pom.xml:728,739`), which is enough.

**B2b. Knobs.** `hbase.tinylfu.max.block.size`, set with `conf.setLong(...)` on a `Configuration` passed to the `Configuration` constructor (`TinyLfuBlockCache.java:78`), so the key-reading line 80 is exercised. Use `Runnable::run` as the executor so that Caffeine maintenance is synchronous.
- Part U1 (synthetic boundary). K ∈ {524,288; 1,048,576; 2,097,152}. Items have heap size exactly K (admitted, since the test is strict `>`), K+8 (rejected; `CachedItem` aligns to 8), and 65,536 (always admitted).
- Part U2 (real HFile blocks):
  - K_default: key unset (16 MiB).
  - K_reject = H_min − 8.
  - K_admit = H_max.
  - K_low = 524,288.
  - H_min and H_max are the smallest and largest `getSize()` of the large-value DATA blocks, measured in the K_default run (the check's own operand).

**B2c. Workload.**

> **A2 (2026-12-08, stage-4 audit; runbook only).** Procedure details the filed text leaves open:
> - Each file is handled by one call: open the reader, scan fully twice (a new `getScanner(conf, true, true)` per pass,
>   `seekTo()` then `next()` until false, `close()` the scanner), then `reader.close(false)`. File A first, then file B.
>   `cache.cache.cleanUp()` after both files. Cells counted per pass (40 and 400 expected).
> - Cells use timestamp 1 (`new KeyValue(row, f, q, 1L, value)`), value bytes from `new Random(42)`.
> - The cache (`TinyLfuBlockCache(256 MiB, 65536, Runnable::run, conf)`) and `CacheConfig(conf, cache)` are built
>   **before** the arm's first heap reading, so the Caffeine map and stats objects are in the baseline.
> - **Two discarded warm-up arms** run first with the identical workload: `warmup-default` (key unset) and
>   `warmup-low` (524,288). No reading of theirs is used (lessons of orders 7 and 26: the first baseline of a fresh JVM
>   carries several MB that a later GC frees).
> - `u1Boundary()` and `u2RealBlocks()` stay separate methods; only U2 has heap readings and it carries its own warm-up.
- U1. Cache capacity `maximumSizeInBytes` = 64 MiB, `avgBlockSize` = 65,536. Insert 20 items of size K, then 20 of size K+8, then 20 of size 65,536, using a copy of the `CachedItem` helper from `TestTinyLfuBlockCache` (`:261-...`).
  - Admitted volume at K = 2 MiB: 20×2 MiB + 20×64 KiB = 41.25 MiB < 64 MiB, so no capacity eviction interferes.
- U2. Write two HFiles to `HBaseCommonTestingUtility.getDataTestDir()` on the local FS with `HFile.getWriterFactory(conf, CacheConfig.DISABLED).withPath(fs, p).withFileContext(new HFileContextBuilder().withBlockSize(65536).withCompression(Compression.Algorithm.NONE).build()).create()`:
  - File A: 40 `KeyValue`s, rows `r00000`..`r00039`, family `f`, qualifier `q`, value 1,048,576 random bytes. One cell exceeds the 64 KiB block size, so each DATA block holds exactly one cell (`HFileWriterImpl.java:362-374`). H ≈ 1,048,576 + key/length fields (~30 B) + 33 B header + object overhead (a few hundred B), so 1,048,576 < H < 1,052,672.
  - File B: 400 cells with 1,024-byte values, which gives about 7 DATA blocks of about 64-66 KiB.
  - For each K: build `TinyLfuBlockCache(256 MiB, 65536, Runnable::run, conf)` and `CacheConfig cc = new CacheConfig(conf, cache)`. Open each file with `HFile.createReader(fs, p, cc, true, conf)`, scan it fully with `getScanner(conf, true /*cacheBlocks*/, true /*pread*/)` (`seekTo()` then `next()` until false), and do this twice. Then call `close(false)` (no evict on close) and `cache.cache.cleanUp()`.
  - Admitted volume at K_admit: 40 × ~1.05 MB ≈ 42 MB plus ~0.5 MB, below 256 MiB.

**B2d. Observables and instruments.** Print lines like `READING part=<U1|U2> K=<k> name=value` to stdout, which goes to `target/surefire-reports/*-output.txt`.

> **A3 (2026-12-08, stage-4 audit; instrument and retained-copy audit, before any reading).**
> - Output lines start with `O33` (not `READING`): `O33 part=U1 K=…` and `O33 part=U2 arm=… knob=…`, each with every
>   observable as `name=value`; `analyze.py` applies the bands of A4 to them. The test asserts nothing.
> - **Retained heap instrument (replaces "`System.gc()` three times, then `getHeapMemoryUsage().getUsed()`").** That
>   reading counts TLABs/eden handed to the reading thread (order 26 read 13 MiB high). Use instead the JVM's own
>   `DiagnosticCommand gcClassHistogram` (a full, stop-the-world GC; `Total` bytes of live objects; exact to the byte),
>   after `System.runFinalization()` + `System.gc()` twice. Reading 1 (`heap0`): after the cache is built, before the
>   scans. Reading 2 (`heap1`): after both files' `close(false)` and `cleanUp()`, with `cache` still referenced.
>   `dHeap = heap1 − heap0`. The `[B` row is recorded too (secondary).
> - **Retained copies, counted from source.** The reader's block is allocated on heap, because the cache is not a
>   `CombinedBlockCache` (`HFileReaderImpl.java:1312-1327`, `shouldUseHeap` → `cacheBlock`); with `NONE` compression
>   `unpack` returns the same block (`HFileBlock.java:633-639`); `BlockCacheUtil.getBlockForCaching` wraps a duplicate of
>   the **same** buffer and marks it exclusive because the buffer has an array (`BlockCacheUtil.java:276-292`,
>   `withShared(!buff.hasArray())`); `asReferencedHeapBlock` then only `retain()`s it (`TinyLfuBlockCache.java:215-224`,
>   no deep clone). So a cached block holds **one** `byte[]` shared with the read, the stored object is the offered
>   object, and `CachedBlock.getSize()` = the line-187 operand = the Caffeine weight (`:96`). The scanner keeps every
>   block it read in `prevBlocks` until `close()` (transient; released before reading 2). A rejected block keeps no
>   reference after its scanner closes. Retained after an arm therefore = the cache's entries: file-A blocks (if
>   admitted), the 7 file-B blocks (every arm), and Caffeine node objects; the map table is allocated lazily at the
>   first `put` (every arm puts file-B blocks).
> - Recorded only (no band): `allocScans` (thread-allocated bytes of the scans, `ThreadMXBean`), the WARN lines
>   (`Trying to cache too large a block …`, logged at every 50th failure, so 1 per rejecting arm; its printed limit is
>   `DEFAULT_MAX_BLOCK_SIZE`, `:190-192`), `[B` deltas, `evictions`.
- `cache.getCurrentSize()`: the weighted size, i.e. the sum of admitted `heapSize()` values (`:127-129`).
- `cache.getBlockCount()`.
- `cache.getStats().getFailedInserts()`.
- Max, min and count of `CachedBlock.getSize()` over `cache.iterator()`, grouped by file name (A or B) and `getBlockType()`. This gives H_min and H_max for file A in the K_default run.
- Secondary: retained heap. Call `System.gc()` three times, then `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed()`, before the scans and after `close(false)`. Keep a strong reference to `cache` until the read.
- Cannot be observed directly: the transient copy of rejected blocks during the scan.

**B2e. Procedure.**
1. Write `TestTinyLfuMaxBlockSizeCap` with methods `u1Boundary()` (loops over the three K values) and `u2RealBlocks()`. `u2RealBlocks()` runs K_default first, computes H_min and H_max, then runs K_reject, K_admit and K_low, each with a fresh cache and fresh readers.
2. `mvn -pl hbase-server test -Dtest=TestTinyLfuMaxBlockSizeCap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false`
3. `grep READING hbase-server/target/surefire-reports/*TestTinyLfuMaxBlockSizeCap*-output.txt`
4. Also run the existing `-Dtest=TestTinyLfuBlockCache` as a sanity check.

**B2f. Predictions.**

> **A4 (2026-12-08, stage-4 audit; bands made exact, each with its instrument resolution, before any reading).**
> The filed tables below stay; the frozen bands applied by `analyze.py` are:
>
> | Part | Band (claim unless marked validity) | Resolution / allowance |
> |---|---|---|
> | U1, each K | `blockCount` = 40, `failedInserts` = 20, `currentSize` = 20·K + 20·65,536 exactly, `maxEntry` = K, `presentK` = 20, `presentK8` = 0, `presentSmall` = 20 | exact counters (`Runnable::run`, `cleanUp()`) |
> | U2 validity | every measured arm: `cellsA` = 40,40 and `cellsB` = 400,400; `evictions` = 0; K_default: 40 file-A DATA blocks with 1,048,576 < `aMin` ≤ `aMax` < 1,052,672 | exact |
> | U2 K_default, K_admit | file-A DATA blocks cached = 40; `failed` = 0; `aMax` ≤ knob (K_admit) | exact |
> | U2 K_reject (H_min − 8), K_low (524,288) | file-A blocks cached = 0 (no group `A/…` of DATA type); `failed` = 80 (40 per scan × 2) | exact |
> | U2 every measured arm | file-B blocks cached = 7 (control); `currentSize` = sum of the cached entries' `getSize()` (all groups) exactly; non-file-A, non-file-B entries (`otherBlocks`) the same number in every measured arm | exact |
> | U2 every measured arm | `dHeap` ∈ [`currentSize` − 10,000,000, `currentSize` + 10,000,000] B — i.e. ≈ +42 MB (40·H + file B) under K_default/K_admit and ≈ 0.5 MB (file B only) under K_reject/K_low | histogram exact; ±10 MB (the filed allowance) for Caffeine nodes/table, reader and FileSystem objects, class loading |
>
> **B2g verdict rows (A4).** (1) Every band above holds → **Confirmed — caps**. (2) A file-A block is cached under
> K_reject or K_low, or an entry's `getSize()` exceeds its arm's knob (U1 `maxEntry` > K, `presentK8` > 0) → **Refuted**
> (bypass or overshoot). (3) Counters as predicted but `dHeap` of K_reject/K_low above its band by ≳ 30 MB (heap retained
> elsewhere) → **Refuted** at the resource level. (4) File-A blocks absent under K_default or K_admit (U1 `presentK` < 20)
> → the boundary or setup is off: **Not confirmed** (fix the setup). (5) Validity band missed (layout not 40 one-cell
> blocks, cells not read, evictions) → **Invalid run**. (6) Direction holds (rejecting arms cache 0 file-A blocks with
> failures, admitting arms cache 40) but another claim band misses → **Partial** (does not settle; tier rule 2026-12-07).

U1, for every K:

| Observable | Predicted value |
|---|---|
| `getBlockCount` | 40 |
| `getFailedInserts` | 20 |
| `getCurrentSize` | 20·K + 20·65,536 exactly |
| Max entry size | K |
| Items of size K+8 | none present (`getBlock` returns null for all 20) |

Specific totals:

| K | `getCurrentSize` |
|---|---|
| 524,288 | 11,796,480 |
| 1,048,576 | 22,282,240 |
| 2,097,152 | 43,253,760 |

U2, after two scans of each file. Here n_meta is the small number of index/bloom/meta blocks cached (the same in every run), and H_B is the heap size of a file-B block (~66 KB).

| Knob | File-A DATA blocks cached | File-A size cached | Failed inserts | File-B blocks cached | Retained heap delta |
|---|---|---|---|---|---|
| K_default | 40 | 40·H (1,048,576 < H < 1,052,672; ≈ 42 MB) | 0 | 7 | ≈ +42-43 MB (± 10 MB) |
| K_reject = H_min − 8 | 0 | 0 | 80 (40 per scan × 2 scans) | 7 | within ± 10 MB of 0 for file A |
| K_admit = H_max | 40 | same as K_default | 0 | 7 | same as K_default |
| K_low = 524,288 | 0 | 0 | 80 | 7 | ≈ 0 for file A |

In every run `getBlockCount` = (file-A blocks) + (file-B blocks) + n_meta.

What would refute the claim:
- Any file-A block present under K_reject or K_low.
- Max entry size > K.
- File-A blocks absent under K_admit, which would show the check is not `>`-strict or that something else is filtering.
- Failed inserts not equal to the number of rejected offers.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1 totals match `20·K + 20·65,536`, max entry = K, 20 failures | The check admits ≤ K and rejects > K as traced. Claim supported. |
| U2: file-A blocks absent and failures = 80 under K_reject/K_low, present under K_default/K_admit | The key read from `Configuration` governs which real HFile blocks are retained. Claim supported. |
| U2 retained-heap delta is ≈ 0 under K_reject and ≈ +42 MB under K_admit | Retained heap follows the per-block cap. Supports the claim at the resource level, as far as `System.gc()` noise allows. |
| A file-A block is present with `getSize() > K` | Claim wrong: there is a bypass or overshoot. |
| File-A blocks are absent under K_admit too | Something else blocks caching (`cacheOnRead`, wrong reader setup). The run does not confirm the claim; fix the setup. |
| H_min ≤ 1,048,576 or file A has ≠ 40 DATA blocks | The workload's block layout is not as designed. Re-check `withBlockSize`, compression and encoding. |

**B2h. Controls.**
- K_default and K_admit are the positive controls: the same scan does fill the cache.
- File B (small blocks) is cached in every run, which shows that the cache and reader setup work when file A is rejected.
- K_reject and K_admit bracket the measured operand within 8 bytes, which ties the switch to this comparison and not to capacity eviction (capacity 256 MiB ≫ 42 MB).
- `Runnable::run` plus `cleanUp()` removes Caffeine's asynchronous lag.
- A fresh cache per K removes carry-over.

### B3. Cluster tier

**B3a. Environment and build.**

> **A5 (2026-12-08, stage-4 audit; runbook only, B3f/B3g unchanged by it).**
> - No build: copy the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` to `$B/cluster/hbase`
>   (environment.md §4). `$RUN` = `$B/cluster`; data under `$B/cluster/data` (`hbase.rootdir=file://$B/cluster/data/root`,
>   `hbase.wal.dir=file://$B/cluster/data/wal`), ZooKeeper data `$B/cluster/zk`, `hbase.tmp.dir=$B/cluster/tmp`, logs per run.
> - `conf/hbase-env.sh` (shipped, all comments) gets `HBASE_HEAPSIZE=1g` and `HBASE_MANAGES_ZK=true`;
>   `HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -Xloggc:<logdir>/rs-gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps"` is
>   exported by the harness. `HBASE_OPTS` unset, so `bin/hbase` selects CMS on JDK 8. The harness checks
>   `MaxHeapSize=2147483648` and the GC in `VM.flags`.
> - All other `hbase-site.xml` settings as filed (ports 22181/26000/26010/26020/26030, TinyLFU, 0.4, prefetch and
>   cache-on-write false, no `hbase.bucketcache.ioengine`).
> - Start: `hbase-daemon.sh start zookeeper|master|regionserver` (ssh to localhost fails on these nodes; no `jps`, the
>   harness uses pid files and `ps`). Ready = `Master has completed initialization` in the master log, then the RS `/jmx`
>   `regionCount` equal to the count recorded after the load.
> - **Each knob value gets a full restart of all three daemons** (`hbase master stop --shutDownCluster`, wait for the RS and
>   master pids to exit, `hbase-daemon.sh stop zookeeper`), not an RS-only restart: the master carries no tables and builds
>   no block cache (`HRegionServer.java:691-696`), and a full restart avoids an RS-only restart's region reassignment
>   path. The cache starts empty either way. Then 30 s settle before S0.
> - Workload script `wl.rb` as filed, plus one `wrote_rows=<n>` line after a write. Harness: `cluster-run.sh
>   precheck|instcheck|load|run <C1|C2|C3|C4|C1b>`.
- One Linux host with ≥ 8 GB RAM and ≥ 5 GB free local disk under `$RUN=/mydata/<runner>/tinylfu-maxblock` (local disk, not NFS). JDK 8 or 11.
- Build in the local copy:
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - Unpack the `*-bin.tar.gz` from `hbase-assembly/target/` into `$RUN/hbase`.
- Pseudo-distributed on the local filesystem, three daemons started individually (no ssh needed): HQuorumPeer, HMaster and one HRegionServer.
- `$RUN/hbase/conf/hbase-env.sh`:
  - `export JAVA_HOME=<jdk>`
  - `export HBASE_HEAPSIZE=1g`
  - `export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g"` (applied after `$HEAP_SETTINGS`, `bin/hbase:642,870,897`, so the later `-Xmx2g` wins for the RS)
  - `export HBASE_LOG_DIR=$RUN/logs`
  - `export HBASE_PID_DIR=$RUN/pids`
  - `export HBASE_MANAGES_ZK=true`
- `$RUN/hbase/conf/hbase-site.xml`:
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$RUN/root`
  - `hbase.wal.dir=file://$RUN/wal`
  - `hbase.tmp.dir=$RUN/tmp`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.zookeeper.property.dataDir=$RUN/zk`
  - `hbase.zookeeper.property.clientPort=22181`
  - `hbase.master.port=26000`, `hbase.master.info.port=26010`, `hbase.regionserver.port=26020`, `hbase.regionserver.info.port=26030` (offset ports to avoid other users; check with `ss -ltn` first)
  - `hbase.unsafe.stream.capability.enforce=false` (local FS WAL)
  - `hfile.block.cache.policy=TinyLFU`
  - `hfile.block.cache.size=0.4` (default; ≈ 0.4 × ~2 GiB ≈ 800 MiB cache)
  - `hbase.rs.prefetchblocksonopen=false`, `hbase.rs.cacheblocksonwrite=false` (defaults, stated explicitly)
  - no `hbase.bucketcache.ioengine`, so the layout is not combined (see A3.6)
  - plus the knob (B3b).

**B3b. Knobs.** `hbase.tinylfu.max.block.size` in `hbase-site.xml`. Changing it needs a RegionServer restart (A1); `update_config` is not used. Values:
- C1: unset (16 MiB default). Positive control.
- C2: `1048576` (1 MiB). Just below the ~1.049 MB heap size of a one-cell 1 MiB block, so it should reject.
- C3: `1114112` (1 MiB + 64 KiB). Just above, so it should admit.
- C4: `524288`. Well below; also tests that small blocks are still admitted.

**B3c. Workload.** All workload traffic goes through the Java client API, driven from `hbase shell -n` scripts. Tables are created once, before C1:

> **A6 (2026-12-08, stage-4 audit; runbook only).** Both tables are created with
> `{SPLIT_POLICY=>'org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy'}`: `capt` holds ≈ 315 MB, above the
> 256 MiB first split size of the default SteppingSplitPolicy (orders 5–6), and a split would leave two regions and two
> HFiles. The load waits until each table has exactly one HFile and `compaction_state` is `NONE` for both (max 900 s), then
> records `hbase hfile -m` (expected `entryCount` 300 / 3000, `dataIndexCount` 300 / 750). The filed `create` commands set
> no `BLOOMFILTER`, so the column-family default `ROW` applies; its bloom chunk is read and cached by the gets (part of
> "index/bloom blocks").
- `create 'capt', {NAME=>'f', BLOCKSIZE=>65536, COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOCKCACHE=>true}`
- `create 'capt_small', {NAME=>'f', BLOCKSIZE=>65536, COMPRESSION=>'NONE', DATA_BLOCK_ENCODING=>'NONE', BLOCKCACHE=>true}`

`$RUN/wl.rb` is one script with `MODE` (`write` or `read`), `T` (table), `N` (rows) and `VS` (value size) from the environment:

```ruby
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.client.Get
java_import org.apache.hadoop.hbase.util.Bytes
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
t = conn.getTable(TableName.valueOf(ENV['T']))
n = ENV['N'].to_i; vs = ENV['VS'].to_i
fam = Bytes.toBytes('f'); q = Bytes.toBytes('q')
if ENV['MODE'] == 'write'
  v = Java::byte[vs].new; java.util.Random.new(42).nextBytes(v)
  n.times { |i| pu = Put.new(Bytes.toBytes('r%05d' % i)); pu.addColumn(fam, q, v); t.put(pu) }
else
  got = 0
  n.times { |i| g = Get.new(Bytes.toBytes('r%05d' % i)); g.setCacheBlocks(true); got += t.get(g).getValue(fam, q).length }
  puts "read_bytes=#{got}"
end
t.close; conn.close
exit
```

Loads:
- Load once: `MODE=write T=capt N=300 VS=1048576`, giving 300 MiB of 1 MiB cells, each one cell per block. Then `MODE=write T=capt_small N=3000 VS=16384`, giving ~47 MiB with about 4 cells per ~66 KB block, about 750 blocks.
- Then `flush` both tables and `major_compact` both, and wait until `hbase shell` `compaction_state 'capt'` reports `NONE`. Result: one HFile each, and no cached blocks, because compaction does not cache on read and cache-on-write is off.
- Arithmetic: the 1 MiB cell is below `hbase.client.keyvalue.maxsize`/`hbase.server.keyvalue.maxsize` = 10 MiB. Admitted data volume is 300 × ~1.049 MB ≈ 315 MB plus ~50 MB for small blocks ≈ 365 MB, below ≈ 800 MiB cache capacity. Capacity eviction therefore cannot be what makes blocks absent.

Read passes per knob value, after a restart:
- R1: `MODE=read T=capt N=300 VS=0`
- R2: R1 repeated
- R3: `MODE=read T=capt_small N=3000 VS=0`

Each pass takes a few seconds to a minute.

**B3d. Observables and instruments.**

> **A7 (2026-12-08, stage-4 audit; instruments, before any reading).**
> - Wait **35 s** (not 15 s) after each read pass before the JMX read: the JMX servlet caches bean values for 10 s and
>   the wrapper refreshes failed inserts every 5 s (lessons of orders 10–12). `blockCacheDataMissCount` and
>   `blockCacheHitCount` are read with the filed attributes.
> - **Retained heap** = `jcmd <RSPID> GC.class_histogram` `Total` bytes (the histogram forces a full GC; TLAB-free, exact
>   to the byte), taken right after each JMX read (S0–S3). This replaces `GC.run` + `HeapMemoryUsage.used`, which under
>   CMS counts eden/TLAB space. The `[B` row and `jstat -gc` are recorded (secondary).
> - Policy and knob check per run: one `TinyLfuBlockCacheStatsExecutor` thread and no `LruBlockCache`/`LruAdaptiveBlockCache`
>   eviction thread or `BucketCacheWriter` thread in `jcmd Thread.print`; `/conf` servlet shows
>   `hfile.block.cache.policy=TinyLFU`, `hfile.block.cache.size=0.4`, the run's knob (or absent) from `hbase-site.xml`, and
>   no `hbase.bucketcache.ioengine`; the RS log's `Allocating BlockCache size=…` line.
> - The WARN count and its printed limit are **recorded only** (expected `floor(F/50)` lines for F failed inserts since the
>   RS start, each ending `larger than 16,777,216`). R2 hits recorded only.
> - Instrument check before the freeze: a cluster with knob 2,097,152 and a throw-away table `ic` (3 rows × 1000 B through
>   `wl.rb`), no table of this case (`cluster-run.sh instcheck`).
- `RSPID=$(cat $RUN/pids/hbase-*-regionserver.pid)`.
- `curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'` → `blockCacheSize` (= `getCurrentSize`, `MetricsRegionServerWrapperImpl.java:267-268`), `blockCacheCount`, `blockCacheFailedInsertionCount` (`MetricsRegionServerWrapperImpl.java:335-336`, `MetricsRegionServerSource.java:357`). Size and count are read live from the cache (`MetricsRegionServerWrapperImpl.java:242-268`); other wrapper values refresh every `hbase.regionserver.metrics.period` (default 5000 ms, `HConstants.java:1300-1301`, `MetricsRegionServerWrapperImpl.java:104-109`), so wait 15 s before each read.
- Retained heap: `jcmd $RSPID GC.run`, wait 5 s, then `curl -s 'http://localhost:26030/jmx?qry=java.lang:type=Memory'` → `HeapMemoryUsage.used`. Cross-check with `jcmd $RSPID GC.heap_info`.
- `grep -c 'Trying to cache too large a block' $RUN/logs/*regionserver*.log` (expect one line per 50 failures; the printed limit is always 16,777,216, a logging bug, A3.2).
- Optional: `jcmd $RSPID GC.class_histogram | grep -E 'HFileBlock|byte\[\]'` for the count of retained `ExclusiveMemHFileBlock`/`HFileBlock` instances.
- Cannot be observed directly: per-block heap size. B2 measures it. The transient heap of rejected reads disappears after GC.
- Sample at four points: S0 after restart and region open (wait until `status 'simple'` shows the regions online, plus 30 s), S1 after R1, S2 after R2, S3 after R3.

**B3e. Procedure.**
1. Check ports `22181 26000 26010 26020 26030` are free (`ss -ltn`); `mkdir -p $RUN/{root,wal,tmp,zk,logs,pids}`; `df -h $RUN` ≥ 5 GB free.
2. Write the configuration from B3a, with the C1 knob value (unset).
3. Start the daemons: `cd $RUN/hbase; bin/hbase-daemon.sh start zookeeper; bin/hbase-daemon.sh start master; bin/hbase-daemon.sh start regionserver`. Check with `jps` (HQuorumPeer, HMaster, HRegionServer) and in the RS log, which should show `Allocating BlockCache size=...` (`BlockCacheFactory.java:145`).
4. Create the tables and load them (B3c), then flush, major-compact and wait.
5. Restart so the cache starts empty: `bin/hbase-daemon.sh stop regionserver; bin/hbase-daemon.sh start regionserver`. Wait until the regions are online, then take S0.
6. Run R1 and take S1, R2 and take S2, R3 and take S3. Each `read` should print `read_bytes=314572800` for `capt` and `49152000` for `capt_small`.
7. For C2, C3 and C4 in turn: stop the RS, set `hbase.tinylfu.max.block.size` in `hbase-site.xml`, start the RS, then repeat steps 5-6. The data stays; there is no reload.
8. Finish with C1 again (unset) to show the positive control is reproducible.
9. Tear down: `bin/hbase-daemon.sh stop regionserver; bin/hbase-daemon.sh stop master; bin/hbase-daemon.sh stop zookeeper`, then `jps` must show none of the three. `rm -rf $RUN/{root,wal,tmp,zk}` when done.

**B3f. Predictions.** Δ means the change from S0 to the given sample. Let H ≈ 1.049 MB (B2 gives the exact value) and H_s ≈ 66 KB.

> **A8 (2026-12-08, stage-4 audit; source count of offers per get, retained copies, exact bands, before any reading).**
> - **Offers per get.** A single-row `Get` with no column list uses the wildcard tracker, which returns `INCLUDE` for the
>   first version (`ScanWildcardColumnTracker.java:135-146`); `StoreScanner` then calls `heap.next()`
>   (`StoreScanner.java:711-716`), which positions the store file scanner on the next cell. With one cell per block that
>   cell is in the **next** block, so `readNextDataBlock` reads it and offers it to the cache (cacheBlocks = true); the
>   next loop sees a new row and returns `DONE` for the Get (`:725-733`). So a pass of 300 gets reads 300 + 299 = 599 data
>   blocks of `capt`. Under C1/C3 each block misses once (the next get hits the block the previous get cached); under
>   C2/C4 every read misses and is refused: **599 failed inserts per pass, 1,198 over R1+R2**, not the filed 600. The band
>   below allows 1 to 2 offers per get.
> - **Retained copies.** As in the unit tier (A3): with only L1 the read block is on heap, `getBlockForCaching` shares its
>   array and the cache retains it, so a cached block is one `byte[]` (≈ H) plus a few hundred bytes of objects; a refused
>   block's array is garbage once the RPC completes. Memstore is empty after the load (no writes during runs).
>
> | Observable (bands applied by `analyze.py`) | C1, C3, C1b (admit) | C2, C4 (reject) | Resolution / allowance |
> |---|---|---|---|
> | Δ`blockCacheCount` S0→S1 | [300, 310] | [0, 10] | exact; ≤ 10 index/bloom/meta blocks |
> | Δ`blockCacheSize` S0→S1 | [314,572,800, 316,000,000] (filed) | < 1,000,000 (filed) | exact accounting |
> | Δ`blockCacheFailedInsertionCount` S0→S2 | 0 | [598, 1,200], and ∈ [Δ`blockCacheDataMissCount` − 5, Δ`blockCacheDataMissCount`] | exact counters; ≤ 5 small data-block misses of `hbase:meta` |
> | Δ heap (histogram `Total`) S0→S2 | [275,000,000, 355,000,000] (≈ +315 MB ± 40 MB, filed) | [−40,000,000, +40,000,000] (filed) | histogram exact; ±40 MB (filed) for RPC/metrics/client-connection objects |
> | Δ`blockCacheCount` S2→S3 (`capt_small`, control) | [750, 760] | [750, 760] | exact; ≤ 10 bloom/index blocks |
> | Δ`blockCacheSize` S2→S3 (control) | [45,000,000, 55,000,000] (≈ 750 · 66 KB) | same | H_s ≈ 66 KB from source arithmetic (4 cells of 16,415 B per block) |
> | validity, every run | `read_bytes` = 314,572,800 (R1, R2) and 49,152,000 (R3); `blockCacheEvictionCount` S3 = 0; policy/knob check of A7; regions = the post-load count | same | exact |
>
> **B3g verdict rows (A8).** (1) Every band holds in all five runs → **Confirmed — caps**. (2) Under C2 or C4,
> Δ`blockCacheSize` S0→S1 ≥ 100 MB, or Δ`blockCacheCount` S0→S1 ≥ 100 → **Refuted** (blocks above the cap retained).
> (3) C2/C4 cache size flat but Δ heap S0→S2 ≥ +250 MB → **Refuted** at the resource level (heap retained elsewhere).
> (4) C2/C4 Δfailed S0→S2 = 0 → **Refuted** (no disallow). (5) C1, C3 or C1b do not cache `capt` (Δcount S0→S1 < 100) →
> positive control failed: **Not confirmed**. (6) A validity band missed → **Invalid run**. (7) Direction holds (C2/C4
> cache no `capt` block and fail inserts, C1/C3/C1b cache ≈ 300) but another claim band misses → **Partial** (does not
> settle; tier rule 2026-12-07).

| Knob | Δ`blockCacheCount` S0→S1 | Δ`blockCacheSize` S0→S1 | Δ`blockCacheFailedInsertionCount` S0→S2 | Δ heap-after-GC S0→S2 | Δ`blockCacheSize` S2→S3 (small table) |
|---|---|---|---|---|---|
| C1 (16 MiB) | +300 (+ a few index/bloom) | +300·H ≈ +315 MB (between 314.6 and 316 MB) | 0 | ≈ +315 MB (± 40 MB) | ≈ +750·H_s ≈ +50 MB |
| C2 (1,048,576) | + only index/bloom blocks (< 10) | < +1 MB | +600 (300 per pass) | within ± 40 MB of 0 | ≈ +50 MB |
| C3 (1,114,112) | +300 | ≈ +315 MB | 0 | ≈ +315 MB | ≈ +50 MB |
| C4 (524,288) | as C2 | < +1 MB | +600 | ≈ 0 | ≈ +50 MB |

Further predictions:
- RS-log WARN count: 12 new lines per C2/C4 run (failures 50, 100, …, 600), and 0 for C1/C3. Every line ends with `larger than 16,777,216`.
- Under C1/C3, R2 is served from the cache: hits rise and failures do not. Under C2/C4 every R2 get misses again.

What would refute the claim:
- Under C2 or C4, `blockCacheSize` or heap-after-GC grows by ≳ 100 MB on R1/R2.
- `blockCacheFailedInsertionCount` stays flat under C2/C4.
- Under C3, the big blocks are not cached even though capacity is free. That would mean something other than this key is excluding them; check by comparing with B2's H.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| C2/C4 cache size and retained heap flat for `capt`, failures +600; C1/C3 both grow ≈ 315 MB | The key governs the RegionServer heap retained per block. Claim confirmed. |
| C2/C4 also cache `capt_small` (≈ +50 MB) | The cache works and only blocks above the cap are excluded. Supports the claim. |
| C2/C4 `blockCacheSize` grows by ≈ 315 MB | Claim refuted: blocks above the cap were retained. |
| C2/C4 `blockCacheSize` flat but heap-after-GC grows ≈ 315 MB | The per-block check works but heap is retained elsewhere (for example the read path holding block references). The claim about retained heap is refuted; inspect `GC.class_histogram`. |
| C1/C3 do not grow either | Positive control failed: no caching on this path (layout combined, `BLOCKCACHE` off, gets not reaching blocks). Not confirmed; fix the setup. |
| `read_bytes` differs from expected | Workload incomplete; discard the run. |

**B3h. Controls.**
- C1 and C3 are positive controls with the identical workload. C1 is repeated at the end.
- C3 versus C2 differ by 64 KiB around the measured block size, which isolates the comparison at `TinyLfuBlockCache.java:187` from capacity eviction (≈ 800 MiB capacity ≫ 315 MB).
- `capt_small` shows that cache admission works under every knob value.
- No BucketCache, so data blocks go to L1.
- An RS restart per value gives an empty cache and a fresh knob.
- A full GC before each heap reading removes the transient read copies and the memstore (empty after the flush).
- Failed-insert counts tie the rejections to this check, because `failInsert()` in TinyLFU is called only at `:189`.

**B4. Risks and cleanup.**
- Unit tier: the build and HFiles stay in the local copy's `target/`; remove the copy afterwards. No daemons are started.
- Cluster tier:
  - About 300 MiB WAL plus about 3 × 350 MiB HFiles (flushes, compaction output, archive) is ≈ 1.5 GB under `$RUN`. All of it is on local disk; nothing is on shared storage.
  - RS heap 2 GiB, plus master and ZK at 1 GiB each.
  - Ports 22181 and 26000-26030 must be free.
  - Stop all three daemons with `hbase-daemon.sh stop`, verify `jps` shows no HQuorumPeer, HMaster or HRegionServer, and `rm -rf $RUN`.
  - Kill a stray `hbase shell` JVM if a script was interrupted.

## C. Sources read

- `~/writeup-hbase/playbook-autonomous.md`
- `~/writeup-hbase/_TEMPLATE-autonomous.md`
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCache.java (lines 51-54)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java (lines 147, 275-300, 395-482)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java (grep: 196, 505)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java (127-140, 719-735, 2214-2218)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java (1295, 1305-1335, 1420-1470)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileWriterImpl.java (362-374)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFile.java (signatures 405-560)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheConfig.java (41-90, 179-212)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java (66-83)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheStats.java (81, 294-295, 474)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java (304-329)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (688-700)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (124-140, 242-268, 335-336)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (323-359)
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestTinyLfuBlockCache.java
- hbase-common/src/main/resources/hbase-default.xml (hfile.block.cache.policy, hfile.block.cache.size, hfile.block.cache.memory.size, hbase.client/server.keyvalue.maxsize, ports)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (51, 1071)
- hbase-shell/src/main/ruby/hbase/table.rb (321-346, 517-518)
- hbase-shell/src/main/ruby/jar-bootstrap.rb (69, 107, 133)
- bin/hbase (184-188, 642, 870, 897)
- pom.xml (578, 725-748, 1215-1218)

## D. Stage-4 feedback

**2026-12-08, stage 4 run 1 (autonomous AI session, node `pc99`).** Results:
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.md`.
Audit amendments A1–A8 above (frozen sha256 `60d0fcff703719f4b7021ea2984f69fe6f1b199a74097d88edcc87283c5b3137`, 09:48:40 EST).
- **Unit (B2): Confirmed — caps** (B2g row 1). A one-cell 1 MiB HFile block has heapSize H = 1,049,232; at knob H and the
  16 MiB default all 40 such blocks were cached (40·H exactly, +40.47 MiB live heap), at H − 8 and 524,288 none
  (80 failed inserts = 2 scans × 40, +0.44 MiB = file B only). U1 exact at all three K.
- **Cluster (B3): Partial** (B3g row 7). C1/C3/C1b cached 301 blocks (300 × 1,049,256 + a 904 B bloom chunk = 314,777,704 B)
  and +295.5–295.8 MiB live heap; C2/C4 cached none of `capt` (Δsize 904 B, −4.3 MiB) with 1,198 failed inserts and 23 WARN
  lines each; `capt_small` cached 751 blocks in every run. The frozen clause tying failed inserts to
  `blockCacheDataMissCount` missed (1,198 vs 600): a get's next-block lookup carries no block type and is counted only in
  `blockCacheMissCount` (Δ 1,199). Owner call recorded in the results file.
- **Effect: caps. Outcome class: weak true positive** (unit tier alone; Partial does not settle). Retry row proposed (attempt 2:
  tie the refusal count to `blockCacheMissCount`).
- For stage 3: the filed "+600 (300 per pass)" failed inserts counted one block read per get; a single-row Get reads its own
  block and the next one (`StoreScanner.java:711-716`), 599 per pass, which run 1 observed exactly. The WARN prints
  16,777,216 whatever the knob (confirmed at runtime).
