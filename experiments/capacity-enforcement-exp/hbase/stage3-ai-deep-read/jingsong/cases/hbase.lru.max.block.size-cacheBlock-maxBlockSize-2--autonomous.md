# hbase.lru.max.block.size — verification solution  <!-- file: cases/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`LruAdaptiveBlockCache.java:505`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L505) — `if (buf.heapSize() > maxBlockSize)` in `LruAdaptiveBlockCache.cacheBlock(BlockCacheKey, Cacheable, boolean)` (not a helper unit) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — every insertion into the adaptive LRU L1 cache goes through this check, which drops a block whose heap size is over `hbase.lru.max.block.size` before it is put in the map. So the cache never holds a block buffer larger than the limit, and oversized blocks add no retained heap. The scope is narrow: the key caps the **heap of each cached block** (admission). The total cache heap is capped by `hfile.block.cache.size`. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.lru.max.block.size` (exact key, no placeholder).
- **Kind:** configuration key.
- **First declared:** [`LruAdaptiveBlockCache.java:196`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L196) as `private static final String LRU_MAX_BLOCK_SIZE = "hbase.lru.max.block.size";`. The default is `DEFAULT_MAX_BLOCK_SIZE = 16L * 1024L * 1024L` at `LruAdaptiveBlockCache.java:197`. `LruBlockCache.java:147` declares the same key string separately, and `LruBlockCache.java:275` reads it. The two classes share the key but are separate instances.
- **`*-default.xml` entry:** none. `hbase-common/src/main/resources/hbase-default.xml` has no `hbase.lru.max.block.size`. The Java constant is the only default: 16 MiB = 16,777,216 bytes.
- **Unit:** bytes. It is compared against `Cacheable.heapSize()`, an estimate of the block's heap footprint.
- **Read:** `conf.getLong(LRU_MAX_BLOCK_SIZE, DEFAULT_MAX_BLOCK_SIZE)` at `LruAdaptiveBlockCache.java:341`, in the `(long, long, boolean, Configuration)` constructor (`:330-348`). It is stored in the `final` field `maxBlockSize` at `:380` (field declared at `:227`).
- **How to set it:** `hbase-site.xml` on the RegionServer, or `-D` / `Configuration.setLong` for in-JVM use. The class has no `onConfigurationChange` and the field is `final`, so a change **needs a RegionServer restart**. `update_config` does not apply.
- **Who reads it:** only the process that builds an `LruAdaptiveBlockCache`, which needs `hfile.block.cache.policy=AdaptiveLRU` (`BlockCacheFactory.java:50`, `:153-154`; the default `LRU` at `:51` builds `LruBlockCache`). That means:
  - the HRegionServer (`HRegionServer.java:696`; also HMaster only when it carries tables, `:691-695`);
  - a client running `ClientSideRegionScanner` (snapshot scans, `ClientSideRegionScanner.java:76`).
- **Related sources** that decide which blocks reach the check:
  - the column-family `BLOCKSIZE` (target size of written data blocks);
  - `hbase.server.keyvalue.maxsize` (default 10,485,760, `hbase-default.xml:591`), which bounds a single cell and so how far a block can overshoot `BLOCKSIZE`.

**A2. What it caps.**
- **Resource:** RegionServer **heap** held by the L1 (on-heap) block cache. With the `AdaptiveLRU` policy, cached blocks are always heap blocks: off-heap/shared blocks are deep-cloned to heap at `:467-477`.
- **Compared quantity:** `buf.heapSize()` of the incoming block. For an `HFileBlock` that is `FIXED_OVERHEAD + fileContext.heapSize() + align(bufWithoutChecksum.capacity() + MULTI_BYTE_BUFFER_HEAP_SIZE)` (`HFileBlock.java:719-727`). In practice it is the uncompressed block payload plus a few hundred bytes.
- **Outcome:** any single block whose heapSize is over the limit is never retained by the cache. It is a per-entry admission cap, not a total cap.

**A3. Mechanism.**
1. **Insertion paths.** Every insertion goes through `cacheBlock(BlockCacheKey, Cacheable, boolean)` (`LruAdaptiveBlockCache.java:491`):
   - The 2-arg form delegates to it (`:585-587`).
   - The 4-arg `BlockCache.cacheBlock(..., waitWhenCache)` default delegates to the 3-arg form (`BlockCache.java:51-54`). `LruAdaptiveBlockCache` does not override it.
   - Promotion from a victim/L2 cache also calls it (`:638`).
   - The only `map.put` in the class is at `:541`.
2. **Read path that feeds it.**
   - On a cache miss, `HFileReaderImpl.readBlock` reads the block (`HFileReaderImpl.java:1418`). It reads into heap because the cache is not combined and caching is on (`shouldUseHeap`, `:1312-1326`).
   - It unpacks the block (`:1447`) and calls `cache.cacheBlock(cacheKey, …)` (`:1453`) when `cacheBlock && cacheOnRead`.
   - It then returns the block to the caller whether or not it was cached.
3. **Filter before the check.** The heavy-eviction filter (`:497-503`) can skip data blocks first, but only when `cacheDataBlockPercent != 100`. That value changes only after `heavyEvictionCountLimit` eviction periods (`:1088`, `:1101`), and the default limit is `Integer.MAX_VALUE` (`:205`). So it is inactive by default and is left at default in both tiers.
4. **The check:** [`LruAdaptiveBlockCache.java:505`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java#L505) `if (buf.heapSize() > maxBlockSize)`.
   - **True (block too large):**
     - `stats.failInsert()` increments the failed-insert counter (`:509`). Its return value also gates a WARN log, emitted once every 50 failures (`:509-513`).
     - The method returns (`:514`) before `asReferencedHeapBlock` (`:538`), so there is no `retain()` and no clone.
     - The block is not put in the map. Size counters are untouched. The caller's reference is the only one, so the block becomes garbage once the RPC releases it.
   - **False (within the limit):** the method continues:
     - the existing-block check (`:517-520`);
     - the hard-capacity check (`:521-536`), a different constraint (`hbase.lru.blockcache.hard.capacity.limit.factor`);
     - heap cloning (`:538`);
     - wrapping in `LruCachedBlock` (`:539`);
     - size accounting (`:540`, `updateSizeMetrics` `:593-603`);
     - `map.put` (`:541`);
     - eviction if over the acceptable size (`:550-552`).
   - The comparison is strict `>`, so a block with heapSize exactly equal to the limit is admitted.
5. **Overshoot and bypass.**
   - **Accounting overshoot:** the accounted size of an admitted entry is `align(key.heapSize()) + align(buf.heapSize()) + PER_BLOCK_OVERHEAD` (`LruCachedBlock.java:62-63`). An entry can therefore be accounted at up to about a hundred bytes over the limit.
   - **Cloned blocks:** for a shared-memory block, the cached object is a deep clone sized by `limit()` (`HFileBlock.java:2214-2218`). The check uses the original's `capacity()` ≥ `limit()`, so the retained clone is never larger than what was checked.
   - **No bypass** of the check exists inside this class.
   - **Transient heap is not capped:** the rejected block itself was already allocated by the read path and stays live for the duration of the request.

**A4. Other consumers.**
- **Same L1 heap:**
  - the total cache size `hfile.block.cache.size` (0.4 of heap, `MemorySizeUtil.getOnHeapCacheSize`, `MemorySizeUtil.java:304-329`);
  - the eviction thresholds `hbase.lru.blockcache.acceptable.factor` / `min.factor`;
  - the hard limit `hbase.lru.blockcache.hard.capacity.limit.factor`.
- **Same RegionServer heap:**
  - memstores (`hbase.regionserver.global.memstore.size`);
  - RPC buffers and call queues;
  - scanner results;
  - the transient copies of blocks being read, including rejected oversized ones;
  - the HFile reader's load-on-open data (root index, file info, bloom meta), held by the reader rather than the cache.
- **Off-heap:** a BucketCache L2 (`hbase.bucketcache.*`) if configured. With a combined cache, data blocks go to L2 and L1 mostly gets index/meta blocks. Both tiers therefore configure no BucketCache.

**A5. Evidence beyond the source.**
- In-tree test `TestLruAdaptiveBlockCache.testMaxBlockSize` (`hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveBlockCache.java:601-634`):
  - limit 1024 with ten 1029-byte items: all rejected, `getFailedInserts()==10`;
  - fifteen 600-byte items: all admitted.
- The class Javadoc links HBASE-23887 (https://issues.apache.org/jira/browse/HBASE-23887) for the adaptive feature. Not read; nothing here relies on it.
- No external documentation was needed. The key is absent from `hbase-default.xml`, so the reference guide's default-configuration appendix does not list it.

## B. Verification solution

**B1. Claim under test.** With `hfile.block.cache.policy=AdaptiveLRU`, the L1 block cache never retains a block whose `heapSize()` is over `hbase.lru.max.block.size`. Consequences:
- When every data block of a table is larger than the limit, reading the whole table adds no data blocks and no data-block bytes to the cache. RegionServer live heap does not grow by the table's size, and failed insertions grow by the number of block reads.
- With a limit above the block size, the same reads grow the cache, and live heap, by about the table's data size.

### B2. Unit tier

**B2a. Environment and build.**
- **Setup:**
  - JDK 8, Maven 3.5+.
  - Copy the tree to local disk: `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/` (never build in the shared copy).
  - `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- **New test file:** `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveMaxBlockSizeCap.java`, in the copy only.
  - It uses JUnit 5 like its neighbours: `org.junit.jupiter.api.Test`, `@Tag(IOTests.TAG) @Tag(SmallTests.TAG)`.
  - Package `org.apache.hadoop.hbase.io.hfile` gives access to package-private members.
- **Run:** `mvn -pl hbase-server test -Dtest=TestLruAdaptiveMaxBlockSizeCap -Dhadoop.profile=3.0`.
- **JVM:** the surefire defaults of the module. The test needs < 300 MiB heap. If the heap read-out in B2d part 2 is wanted, add `-DargLine="-Xmx1g"`. The test files go under `HBaseCommonTestingUtility`'s data dir (`target/test-data`) on local disk.

> **[Stage-4 amendment A1, 2026-12-08, audit of order 26 before the freeze]** **Environment and commands (B2a, B2e steps 1, 3, 4).** Node `pc75`, JDK 8 (`/usr/lib/jvm/java-8-openjdk-amd64`), Maven 3.6.3 online. No `mvn install` (it would overwrite the shared `~/.m2` 2.6.7 artifacts): the source is copied with `copy-source.sh pc75:$B/src` (`$B=/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2-run1`), the test class is copied into `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/`, and the run is `mvn -B -pl hbase-server test -Dtest=TestLruAdaptiveMaxBlockSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`, resolving the other modules from `~/.m2`. The surefire JVM is the module default (`hbase-surefire.argLine`: `-Xmx2200m -Xms1000m`, no GC flag, so Parallel GC on JDK 8); the test logs its max heap and collectors (`MAXBLK ENV`). Results are read from the surefire report counts, not Maven's exit code. Scripted in `unit-run.sh` (precheck = test-compile only; run).


**B2b. Knobs.** `hbase.lru.max.block.size`, set with `conf.setLong("hbase.lru.max.block.size", M)` on a fresh `HBaseConfiguration.create()`. Every cache is built with the Configuration constructor `new LruAdaptiveBlockCache(maxSize, blockSize, false, conf)` (`:330`), so the key is read exactly as in the RegionServer (`:341`).

| Part | Values of M | Why |
|---|---|---|
| 1 (synthetic, exact boundary) | `1048576` (1 MiB), and `Long.MAX_VALUE` as control | Item sizes are placed on both sides of M |
| 2 (real HFile blocks) | unset (default 16 MiB), `4194304` (= the file's BLOCKSIZE), `4259840` (BLOCKSIZE + 64 KiB), `1048576` | Below all data blocks, equal to the target block size (full blocks are just over it), just above all, and the default |

Fixed settings:
- `maxSize` = 256 MiB, so total capacity, eviction and the hard limit never interfere.
- `blockSize` arg = 64 KiB (used only for map sizing).
- Eviction thread off (`false`).

**B2c. Workload.**
- **Part 1.** A test `Cacheable` class `SizedItem(String name, long heapSize)`, modelled on `CachedItem` in `TestLruAdaptiveBlockCache.java:880-923`:
  - `heapSize()` returns the given value (a multiple of 8);
  - `getBlockType()` returns `BlockType.DATA`;
  - `retain()` is the interface default.

  With M = 1,048,576, insert via `cache.cacheBlock(key_i, item_i)` four items of heapSize:
  - `M−8 = 1,048,568`
  - `M = 1,048,576`
  - `M+8 = 1,048,584`
  - `2M = 2,097,152`

  Then 200 items of `M+8`: their sum (~200 MiB) is below the 256 MiB maxSize, so only this check can keep them out. Repeat the same sequence with M = `Long.MAX_VALUE`.
- **Part 2.** Write one HFile with:
  - `HFile.getWriterFactory(conf, new CacheConfig(conf))` (no block cache, so no cache-on-write);
  - `HFileContextBuilder().withBlockSize(4194304).withCompression(Compression.Algorithm.NONE).withIncludesTags(false)`;
  - path `new Path(util.getDataTestDir(), "maxblk.hfile")` on the local FS.

  Append `N = 16,384` `KeyValue`s, in this order:
  - row `String.format("%010d", i)`;
  - family `f`, qualifier `q`;
  - a 1,000-byte random value.

  Size arithmetic:
  - Each KeyValue serialises to about 4+4+(2+10+1+1+1+8+1)+1000 = 1,032 bytes.
  - The writer ends a block once ≥ 4,194,304 bytes are written, checked before each append (`HFileWriterImpl.java:362-376`, `:786-787`).
  - Each full data block holds ⌈4,194,304/1,032⌉ = 4,065 cells, i.e. 4,195,080 bytes of payload.
  - The file has 4 full blocks (16,260 cells) plus a tail block of 124 cells (~128 KB). Total data ≈ 16.9 MB.
  - Every full block's heapSize is above 4,194,304 and below 4,259,840. The tail block is below 1 MiB.

  For each knob value:
  1. Build a new cache and `new CacheConfig(conf, cache)` (heap allocator).
  2. `HFile.createReader(fs, path, cacheConf, true, conf)`.
  3. `HFileScanner s = reader.getScanner(conf, true /*cacheBlocks*/, true /*pread*/)`.
  4. `s.seekTo()`, then loop on `s.next()` to the end. Close `s`.
  5. Repeat the full scan once more (second pass).
  6. Close the reader, then `cache.shutdown()`.

**B2d. Observables and instruments.**
- **Check operand:**
  - Part 1: the item's own heapSize is known.
  - Part 2: record each data block's `heapSize()` from a reference pass with M = `Long.MAX_VALUE`. Iterate `cache.iterator()` (`CachedBlock.getSize()`, `getBlockType()`, `getOffset()`), and subtract `LruCachedBlock.PER_BLOCK_OVERHEAD + align(key.heapSize())` to get the block's own heapSize. Alternatively, read each block with `reader.readBlock(offset, -1, false, true, false, false, null, null).heapSize()`, iterating offsets via `getNextBlockOnDiskSize`. Log the list.
- **Outcome counters after each pass:**
  - `cache.getBlockCount()`;
  - `cache.getDataBlockCount()`;
  - `cache.getCurrentDataSize()`;
  - `cache.getCurrentSize()` minus `cache.getOverhead()` (package-private, `:735`);
  - `cache.getStats().getFailedInserts()`;
  - per-key presence via `cache.containsBlock(key)` / `getBlock(key, true, false, false)` (release any returned block).
- **Optional heap read-out (part 2):** `MemoryMXBean.getHeapMemoryUsage().getUsed()` after `System.gc()` three times with a 200 ms sleep, sampled before the first scan and after the second scan.
- **Cannot be observed directly:** the transient heap of rejected blocks. They are garbage once the scanner moves on.

> **[Stage-4 amendment A2, 2026-12-08, audit of order 26 before the freeze]** **Test as built (B2c, B2d, B2e step 2).** (a) The three methods run in the B2e order (`@TestMethodOrder(OrderAnnotation)`). They log every B2d observable on `MAXBLK` lines and **assert nothing**; `analyze.py` applies the B2f bands of A3, so one missed band cannot hide the readings after it. (b) The HFile is written once in `@BeforeAll` under `HBaseCommonTestingUtility.getDataTestDir()` (local FS, `target/test-data`), values from `new Random(26)`. (c) The block heapSizes come from the reference pass (`M = Long.MAX_VALUE`): for each cached DATA entry, `getBlock(key, false, false, false).heapSize()` and the entry's `CachedBlock.getSize()`, logged as `P2BLOCK`. (d) The heap read-out of B2d is **required**, not optional: `MemoryMXBean` used heap right after `System.runFinalization()` and 3 × `System.gc()` 200 ms apart, taken after the reader is open and before pass 1, and again after pass 2's scanner is closed (reader still open, so its load-on-open data is in both). (e) `testRealBlocksKnobs` first runs one **discarded warm-up arm** (same workload, knob unset), because a fresh JVM's first baseline carries several MB freed later (stage-4 lessons, orders 2, 7). (f) Each scan runs in its own method, so no block stays reachable from the arm's frame; the reader is closed with `close(false)` (no evict-on-close). (g) `cache.shutdown()` throws a `NullPointerException` for a cache built with `evictionThread=false` (`LruAdaptiveBlockCache.java:1343` dereferences the null `evictionThread`); B2c step 6 catches and logs it after `clearCache()`. (h) Per pass, `ThreadMXBean` allocated bytes, cache misses and hits are logged (secondary). Part 1 also logs `containsBlock` for each of the 200 extra items.
> 
> **Retained copies on the measured path (audit, counted before the freeze).** With no BucketCache the reader allocates each block on heap (`shouldUseHeap`, `HFileReaderImpl.java:1312-1330`); `BlockCacheUtil.getBlockForCaching` (`:276-293`) wraps the same buffer (`withShared(!buff.hasArray())` → exclusive), and `asReferencedHeapBlock` (`LruAdaptiveBlockCache.java:467-477`) only retains it, so an admitted block keeps **one** array of capacity ≈ payload + 33 (header) + checksum bytes + 33 (next header) plus a few hundred bytes of objects. A rejected block returns at `:514` and is dropped when the scanner moves on (a heap block is not added to `prevBlocks`; `close()` releases `curBlock`). The map table (`ConcurrentHashMap`, allocated at the first put; ≤ 64 KiB) appears in every arm because the tail block is admitted in every arm. Cell size in the file: 4+4+24+1000 = 1,032 B plus a 1-byte mvcc vlong (`HFileContextBuilder` default `includesMvcc=true`, `NoneEncoder.java:54-57`) = 1,033 B, so a full block holds 4,061 cells (payload 4,195,013 B) and the tail 140 cells (≈ 144.6 KB); this changes no prediction (full-block H stays in (4,194,304, 4,259,840), tail < 1 MiB).


**B2e. Procedure.**
1. Copy the tree and build `hbase-server` with dependencies (B2a).
2. Write `TestLruAdaptiveMaxBlockSizeCap` with three methods. Each method logs every observable in B2d at INFO with a fixed prefix `MAXBLK`, and asserts the B2f predictions.
   - `testBoundarySynthetic()` (part 1, both M values);
   - `testRealBlocksReference()` (part 2 with `Long.MAX_VALUE`, logs block heap sizes);
   - `testRealBlocksKnobs()` (part 2 over the four knob values).
3. `mvn -pl hbase-server test -Dtest=TestLruAdaptiveMaxBlockSizeCap -Dhadoop.profile=3.0`.
4. Collect `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.io.hfile.TestLruAdaptiveMaxBlockSizeCap-output.txt` and `grep MAXBLK`.

**B2f. Predictions.**

*Part 1, M = 1,048,576:*

| Item | Prediction |
|---|---|
| `M−8` | Cached |
| `M` | Cached (strict `>` at `:505`) |
| `M+8` | Not cached |
| `2M` | Not cached |

Then:
- `getFailedInserts() == 2` after the four items, and `== 202` after the 200 extra items.
- `getBlockCount() == 2` at the end.
- `getCurrentSize() − getOverhead()` equals the sum of the two admitted `LruCachedBlock` sizes: about 2,097,144 plus two × (PER_BLOCK_OVERHEAD + key) ≈ 2.1 MB. It does not move by more than 0 bytes over the 200 rejected inserts.

*Part 1, M = `Long.MAX_VALUE` (control):*
- All 204 items are cached and `getFailedInserts() == 0`.
- `getCurrentSize() − getOverhead()` ≈ 2,097,144 + 1,048,584 + 2,097,152 + 200×1,048,584 ≈ 215 MB (~205 MiB) plus per-entry overhead. This is below the 256 MiB × 0.99 acceptable size, so nothing is evicted.

*Part 2 (5 data blocks: B1–B4 full, each heapSize H ∈ (4,194,304, 4,259,840); B5 tail, H ≈ 128 KB):*

| M | Data blocks cached | `getCurrentDataSize()` | `getFailedInserts()` after pass 1 / pass 2 |
|---|---|---|---|
| unset (16 MiB) | 5 | ≈ 16.9 MB (Σ H + 5×entry overhead) | 0 / 0 |
| 4,259,840 | 5 | same as above | 0 / 0 |
| 4,194,304 | 1 (tail only) | ≈ 128 KB | 4 / 8 |
| 1,048,576 | 1 (tail only) | ≈ 128 KB | 4 / 8 |

Pass 2 adds no new failures in the admitted rows (all hits). In the rejected rows each full block is re-read and re-rejected, so failures grow by 4 per pass.

*Optional heap:* used heap after pass 2 minus before pass 1 is ≈ +17 MB (± 4 MB) for the admitting rows. It is ≈ 0 (± 4 MB) for M = 1 MiB.

*Wrong claim:* the claim is wrong if any of the following happens:
- any block with heapSize > M is found in the cache;
- `getCurrentDataSize()` grows by more than one tail block under M = 1 MiB;
- the failure count does not rise by one per rejected full-block read.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Part 1 matches exactly (2 admitted, failures 2 → 202, size flat over the 200 rejections) | Check works as traced, including the `>` boundary |
| `M`-sized item rejected | Comparison is `>=`, not `>`: trace wrong at the boundary, claim's direction still holds |
| Any `M+8` item cached under M = 1 MiB | Claim refuted: the limit does not gate admission |
| Part 2 full blocks absent and size flat under M ≤ 4 MiB, present and size ≈ 16.9 MB under M ≥ 4,259,840 | Claim confirmed on real HFile blocks |
| Full blocks cached under M = 4,194,304 | Block heapSize is not above BLOCKSIZE as computed: re-check the logged H values. If H ≤ M, the result is consistent; if H > M, the claim is refuted |
| Nothing cached even under M = `Long.MAX_VALUE` / default | Workload not reaching `cacheBlock` (cacheBlocks flag, `cacheDataOnRead`, wrong cache instance): the test did not confirm anything |

> **[Stage-4 amendment A3, 2026-12-08, audit of order 26 before the freeze]** **Frozen bands and verdict words (B2f, B2g).** Every check below is evaluated by `analyze.py`; CLAIM checks bear on B1, VALID checks on validity and the positive control.
> - *Part 1* exactly as B2f: under M = 1 MiB, `M−8` and `M` cached, `M+8` and `2M` not; `getFailedInserts()` 2 after four items and 202 after 204; `getBlockCount()` 2; `getCurrentSize() − getOverhead()` equal (exactly) to the two admitted entries' `align(key) + align(h) + PER_BLOCK_OVERHEAD`, unchanged (Δ = 0) over the 200 rejected inserts, none of which is cached. Control (`Long.MAX_VALUE`, VALID): all 204 cached, 0 failures, size = all 204 entries exactly. Both: evictions 0, `getCacheDataBlockPercent()` 100 (VALID).
> - *Part 2*, with H_i the reference block heapSizes (VALID: 5 blocks, 4 with H in (4,194,304, 4,259,840) and one < 1 MiB) and E_i their entry sizes: for each knob M, data blocks cached after pass 1 and pass 2 = #{H_i ≤ M}; `getCurrentDataSize()` = Σ E_i over H_i ≤ M exactly; failed inserts = #{H_i > M} after pass 1 and twice that after pass 2; no cached block has heapSize > M; 16,384 cells per pass (VALID). This is B2f's table (5/5/1/1 blocks; 0/0, 0/0, 4/8, 4/8 failures).
> - *Heap* (MemoryMXBean, A2 (d)): each arm's Δheap within ±4 MB (10^6 B) of Σ H_i over the admitted blocks (B2f: ≈ +17 MB for the default and 4,259,840 arms; for the rejecting arms ≈ the tail, ≈ 0.15 MB). Allowance: the ±4 MB of B2f covers the map table (≤ 64 KiB), logging and class-loading objects (the warm-up arm absorbs first-use growth), and GC accounting; full GCs leave eden empty, so TLAB granularity does not apply.
> - *Rows (verdict words added):* row 1 + row 4 → **Confirmed — caps**. Row 2 (`M`-sized item rejected, all else met) → **Confirmed — caps** with the boundary recorded as stage-3 feedback (B1 says nothing about equality). Row 3, and row 5 when H > M → **Refuted** (does not cap). Row 6 → **Not confirmed (Invalid run)**. New **row 7**: a rejecting arm (4,194,304 or 1 MiB) whose Δheap is ≥ 8 MB above its admitted blocks while the counters are flat → **Refuted (memory: the counter is capped but the real resource grows)**. New **row 8**: B1's direction holds (no block over M cached, failures per rejected read) but another frozen band above is missed → **Partial** (does not settle the tier).


**B2h. Controls.**
- The `Long.MAX_VALUE` / default runs use the same items and scans and show caching does happen: the positive control.
- `maxSize` 256 MiB is far above every admitted total, so neither the hard-capacity check (`:521-536`) nor eviction can explain a rejection. Check `getStats().getEvictionCount() == 0`.
- The eviction thread is disabled, so the heavy-eviction filter stays at 100% (assert `getCacheDataBlockPercent() == 100`).
- The cache is built through the Configuration constructor, so the key string itself is exercised. A misspelt key would show up as default behaviour at M = 1 MiB.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 8 GB free RAM and ≥ 10 GB free local disk. `RUN` is a local-disk directory, e.g. `/local/$USER/maxblk`; check `df -hT $RUN` shows ext4/xfs, not NFS.
- **Build** (in a local copy, not the shared tree):
  ```
  rsync -a ~/hbase-2.6.7/ $RUN/src/ && cd $RUN/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  export HBASE_HOME=$RUN/hbase-2.6.7
  ```
  `hbase pe` needs the test jars, so `hbase pe` must find `hbase-mapreduce-*-tests.jar`. If the bin tarball does not include it, add `$RUN/src/hbase-mapreduce/target/hbase-mapreduce-2.6.7-tests.jar` and `hbase-server-2.6.7-tests.jar` to `HBASE_CLASSPATH` in `hbase-env.sh`.
- **Mode:** pseudo-distributed on the local filesystem. Daemons:
  - HQuorumPeer (HBase-managed ZooKeeper);
  - HMaster (does not carry tables, so it has no block cache: `HRegionServer.java:691-695`);
  - one HRegionServer, which is the measured process.
- **`$HBASE_HOME/conf/hbase-env.sh`:**
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_MANAGES_ZK=true
  export HBASE_HEAPSIZE=1g
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms2g -Xmx2g -XX:+UseG1GC"
  ```
- **`$HBASE_HOME/conf/hbase-site.xml`:**

  | key | value |
  |---|---|
  | `hbase.cluster.distributed` | `true` |
  | `hbase.rootdir` | `file://$RUN/root` |
  | `hbase.wal.dir` | `file://$RUN/wal` |
  | `hbase.tmp.dir` | `$RUN/tmp` |
  | `hbase.zookeeper.quorum` | `localhost` |
  | `hbase.zookeeper.property.dataDir` | `$RUN/zk` |
  | `hbase.unsafe.stream.capability.enforce` | `false` (local FS) |
  | `hfile.block.cache.policy` | `AdaptiveLRU` |
  | `hfile.block.cache.size` | `0.4` (default; cache ≈ 819 MiB of a 2 GiB heap) |
  | `hbase.lru.max.block.size` | the knob (B3b) |

  Leave unset (all at default):
  - `hbase.bucketcache.ioengine` (no L2, so data blocks go to L1);
  - `hbase.rs.cacheblocksonwrite` and `hbase.rs.prefetchblocksonopen` (both false);
  - `hbase.lru.cache.heavy.eviction.count.limit` (`Integer.MAX_VALUE`, so the `:497` filter is off).
- **Ports:** 2181, 16000, 16010, 16020, 16030 must be free (`ss -ltn`). If not, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port` to free ones, and use those below.

> **[Stage-4 amendment A4, 2026-12-08, audit of order 26 before the freeze]** **Environment (B3a, B3b, B3e).** Node `pc75` (40 cores, 125 GiB), `RUN=$B/cluster` on local ext4 `/mydata` (`df -hT` checked). **No build:** the node's distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07 from the same pinned source with `-Dhadoop.profile=3.0`; `lib/` holds `hbase-mapreduce-2.6.7-tests.jar` and `hbase-server-2.6.7-tests.jar`, so `hbase pe` runs without extra classpath) is copied to `$RUN/hbase-2.6.7`; the shared copy is never modified. **Start/stop:** `start-hbase.sh`/`stop-hbase.sh` need ssh to localhost, which fails on these nodes, so each daemon is started with `hbase-daemon.sh start zookeeper|master|regionserver` and stopped with `hbase master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit; `jps` is the JDK 8 one. **`hbase-env.sh`** as filed plus `JAVA_HOME`, with one fix: `bin/hbase:158-170` adds `-XX:+UseConcMarkSweepGC` when `HBASE_OPTS` is empty, and JDK 8 refuses to start with that and the file's `-XX:+UseG1GC` ("Conflicting collector combinations", checked on `pc75`), so `HBASE_OPTS="-XX:+UseG1GC"` is set (all HBase JVMs use G1; the RegionServer keeps `-Xms2g -Xmx2g -XX:+UseG1GC`). `HBASE_LOG_DIR` is one subfolder per run. Ports: the defaults 2181/16000/16010/16020/16030 were free and are used. `hbase-site.xml` exactly as B3a. Scripted in `cluster-run.sh` (`precheck`, `instcheck`, `load`, `run R16|R4p|R4|R1`).


**B3b. Knobs.** Set `hbase.lru.max.block.size` in `hbase-site.xml`. Each change needs a full restart (`stop-hbase.sh`, edit, `start-hbase.sh`). The restart also empties the cache, which gives every run a cold start.

| Run | Value | Why |
|---|---|---|
| R16 | key absent (default 16 MiB) | Positive control: all 4 MiB blocks admitted |
| R4+ | `4259840` | Just above the full-block heapSize: admitted |
| R4 | `4194304` | Equal to BLOCKSIZE: full blocks (payload ≥ BLOCKSIZE) rejected, tail admitted |
| R1 | `1048576` | Well below: all data blocks of table T4M rejected; table T64K's blocks admitted |

**B3c. Workload.** Two tables, written once and then read in every run.

```
PEOPTS="--nomapred --rows=300000 --valueSize=1000 --bloomFilter=NONE --compress=NONE --blockEncoding=NONE --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy"
$HBASE_HOME/bin/hbase pe $PEOPTS --table=T4M  --blockSize=4194304 sequentialWrite 1
$HBASE_HOME/bin/hbase pe $PEOPTS --table=T64K --blockSize=65536   sequentialWrite 1
echo "flush 'T4M'; flush 'T64K'; major_compact 'T4M'; major_compact 'T64K'" | $HBASE_HOME/bin/hbase shell -n
# poll until both are NONE:
echo "compaction_state 'T4M'; compaction_state 'T64K'" | $HBASE_HOME/bin/hbase shell -n
```

Arithmetic:
- **Cell size:** PE row key 26 bytes, family `info0`, qualifier `0`. Each cell is about 4+4+(2+26+1+5+1+8+1)+1000 = 1,052 bytes, so data ≈ 300,000 × 1,052 ≈ 316 MB (≈ 301 MiB) per table.
- **T4M blocks:** ⌈4,194,304/1,052⌉ = 3,988 cells per full block (≈ 4.195 MB payload). That gives 75 full blocks plus a tail of 900 cells (≈ 0.95 MB). Use the logged block sizes to correct these numbers.
- **T64K blocks:** about 63 cells per block, ≈ 4,762 blocks of ≈ 66 KB.
- **Capacity:** one table's data (≈ 316 MB) is far below the cache's acceptable size (≈ 0.99 × 819 MiB ≈ 811 MiB), so eviction does not interfere. Both tables together (≈ 632 MB) still fit.
- `DisabledRegionSplitPolicy` keeps one region per table. Without it, the stepping policy could split at 256 MB.
- **Block sizes:** read them with `$HBASE_HOME/bin/hbase hfile -h -f file://$RUN/root/data/default/T4M/<region>/info0/<hfile>` (block headers, `uncompressedSizeWithoutHeader`).

> **[Stage-4 amendment A5, 2026-12-08, audit of order 26 before the freeze]** **Workload arithmetic and load steps (B3c, B3e step 3).** PE's cell is 4+4+(2+26+1+5+1+8+1)+1000 = 1,052 B plus the store file's 1-byte mvcc vlong when it is kept (a flushed file holds it: 1,053 B per cell in the instrument check's 64 KiB blocks, 63 cells = 66,339 B per block). So a full T4M block holds 3,984–3,987 cells (payload ≈ 4,195,2xx B), there are 75 full blocks, and the tail holds 975–1,200 cells (1,025,700–1,263,600 B). **The tail can be on either side of 1 MiB**, so R1's tail prediction is decided by the block listing (A7), as B3f's R1 row already allows. Load: PE `sequentialWrite` with `--blockSize` creates each table (`DisabledRegionSplitPolicy`, family `info0`); then flush and major-compact both, polling until each table has **one** HFile and `compaction_state` is `NONE` (≤ 15 min). Layout recorded with `hbase hfile -m -h -f file://<hfile>`: `dataIndexCount`, and per DATA block header `fileOffset`, `uncompressedSizeWithoutHeader` (the payload P_i); D = `du -sb $RUN/root/data/default/T4M` (and D64 for T64K).


Read workload per run, after the restart:
```
$HBASE_HOME/bin/hbase pe $PEOPTS --table=T4M  --caching=100 scan 1      # full scan, cacheBlocks=true (default)
$HBASE_HOME/bin/hbase pe $PEOPTS --table=T4M  --caching=100 scan 1      # second pass
$HBASE_HOME/bin/hbase pe $PEOPTS --table=T64K --caching=100 scan 1      # control table (R1 and R16 only)
```
Each scan takes about 1–3 minutes.

**B3d. Observables and instruments.** Sampled before the first scan (after the region is online and ≥ 15 s idle), after each scan (wait 15 s for the metrics refresh), and once more 60 s later.

- **RS metrics:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`. Record:
  - `blockCacheSize` (= `getCurrentSize`, `MetricsRegionServerWrapperImpl.java:267`);
  - `blockCacheCount`;
  - `blockCacheDataBlockCount`;
  - `blockCacheFailedInsertionCount` (= `CacheStats.getFailedInserts`, `:335-336`);
  - `blockCacheHitCount`;
  - `blockCacheMissCount`;
  - `blockCacheEvictionCount`.
- **Live heap:** `RS=$(jps | awk '/HRegionServer/{print $1}')`, then `jcmd $RS GC.class_histogram | head -12` (forces a full GC). Record the total bytes of `[B` (byte arrays back heap blocks) and the total line. Also take `jcmd $RS GC.heap_info` right after it.
- **Policy confirmation:**
  - `jstack $RS | grep -c LruAdaptiveBlockCacheStatsExecutor` must be ≥ 1 (thread name from `LruAdaptiveBlockCache.java:238`);
  - `grep "Allocating BlockCache size=" $RUN/logs/*regionserver*.log`.
- **Rejection log:** `grep -c "Trying to cache too large a block" $RUN/logs/*regionserver*.log` (one WARN per 50 failures, `:509-513`).
- **Disk:** `du -sb $RUN/root/data/default/T4M` gives the table size D.
- **Cannot be observed directly:** the per-block heapSize used at `:505`. Infer it from `uncompressedSizeWithoutHeader` + 33-byte header + a few hundred bytes of object overhead. Also not visible: the transient heap of rejected blocks in flight.

> **[Stage-4 amendment A6, 2026-12-08, audit of order 26 before the freeze]** **Sampling (B3d).** After each scan wait **35 s**, not 15 s: the RegionServer metrics wrapper refreshes every 5 s and JMX values are cached for 10 s (stage-4 lessons, orders 10–12). The baseline M0 is taken after the regions are open plus 20 s idle and the policy check; M1, M2 (and M3 after T64K in R16/R1) after the scans; Mlast 60 s after the last post-scan sample. **Live heap:** `jcmd <rs> GC.run_finalization`, then `jcmd <rs> GC.class_histogram` (forces a full GC) saved **whole** (never cut with `head`; the `Total` line is kept), then `GC.heap_info`; the reading is the `[B` bytes (and `Total`). **Policy:** `jstack | grep -c LruAdaptiveBlockCacheStatsExecutor` ≥ 1, plus thread headers (one `LruAdaptiveBlockCache.EvictionThread`, no `LruBlockCache.EvictionThread`), the `Allocating BlockCache size=` line, and the RegionServer's `/conf` servlet showing `hfile.block.cache.policy=AdaptiveLRU` and the run's `hbase.lru.max.block.size` (absent in R16). PE scans log `Finished … for 300000 rows`.


**B3e. Procedure.**
1. Build and unpack (B3a). Write `hbase-env.sh` and `hbase-site.xml` with the knob absent (R16). Create the `$RUN` subdirectories.
2. `$HBASE_HOME/bin/start-hbase.sh`. `jps` should show HQuorumPeer, HMaster and HRegionServer. Wait until `echo status | hbase shell -n` reports 1 live server.
3. Write both tables, flush, and major-compact (B3c). Confirm one HFile per table. Record D from `du -sb` and the block headers from `hbase hfile -h`.
4. For each run in the order R16, R4+, R4, R1:
   1. `$HBASE_HOME/bin/stop-hbase.sh`; `jps` must show no HBase process.
   2. Set the knob in `hbase-site.xml`.
   3. `start-hbase.sh` and wait for the regions to be online.
   4. Baseline sample (B3d).
   5. Scan T4M; sample. Scan T4M again; sample.
   6. In R16 and R1 only: scan T64K; sample.
   7. Save the samples to `$RUN/results/<run>.txt`.
5. `stop-hbase.sh`. Check `jps` shows no HMaster, HRegionServer or HQuorumPeer. If any remain, `$HBASE_HOME/bin/hbase-daemon.sh stop <daemon>`, then `kill <pid>` as a last resort.

**B3f. Predictions.** Notation:
- Δ = value after a scan minus the run's baseline.
- N = number of T4M data blocks (≈ 76: 75 full plus a tail).
- D ≈ 316 MB.

| Run | T4M scan 1: Δ`blockCacheDataBlockCount` | Δ`blockCacheSize` | Δ`blockCacheFailedInsertionCount` | Δ live `[B` bytes | T4M scan 2 |
|---|---|---|---|---|---|
| R16 (16 MiB) | ≈ N (76) | ≈ D (300–330 MB) | 0 | ≈ +D (±15%) | Hits ≈ N, Δfailed 0, size unchanged |
| R4+ (4,259,840) | ≈ N | ≈ D | 0 | ≈ +D | same as R16 |
| R4 (4,194,304) | 1 (tail) | ≤ 1 MB | ≈ 75 (≥ 75) | < +32 MB | Δfailed another ≈ 75, size unchanged |
| R1 (1,048,576) | 1 (the ≈ 0.95 MB tail is below 1 MiB; 0 if the real tail is above 1 MiB per `hbase hfile -h`) | ≤ 1 MB | ≈ 75 (76 if the tail is rejected) | < +32 MB | Δfailed another ≈ 75 |

T64K control:
- In R1: Δ`blockCacheDataBlockCount` ≈ 4,762, Δ`blockCacheSize` ≈ D, Δfailed 0.
- In R16: the same.

The "rejection" WARN line count grows by about ⌈failures/50⌉ in R4 and R1. It does not grow in R16 or R4+.

*Wrong claim:* the claim is wrong if R1 or R4 shows either of these after a T4M scan:
- `blockCacheDataBlockCount` > 1;
- `blockCacheSize` or live heap growing by more than about 2 blocks' worth (≈ 8 MB) above the run-to-run noise measured between baseline and the 60 s sample.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| R1/R4: T4M scan leaves count and size flat, failures +≈75 per scan, heap flat; R16/R4+: count +76, size and heap +≈D | Claim confirmed: the limit governs which blocks are retained on heap |
| R1/R4: T4M data blocks appear in the cache, or heap grows ≈ D | Claim refuted: blocks over the limit are retained |
| R4 admits full blocks | Real block heapSize ≤ 4,194,304, contrary to the arithmetic. Check the `hbase hfile -h` sizes; the claim stands only if heapSize ≤ M |
| R16 also shows no growth | Positive control failed. Check the policy (stats thread missing means `LruBlockCache`), `BLOCKCACHE` on the family, or cacheBlocks on the scan. Nothing confirmed |
| R1: T64K grows by ≈ D while T4M did not | The limit is per block, not a general suppression of caching (control passes) |
| Evictions > 0 in any run | Capacity interfered; reduce rows or raise heap and repeat |

> **[Stage-4 amendment A7, 2026-12-08, audit of order 26 before the freeze]** **Frozen bands and verdict words (B3f, B3g).** With P_i the T4M payloads (A5), a T4M block is predicted **admitted** in a run with knob M if P_i ≤ M − 2,048 (H adds the 33-byte header, ≤ 1,028 checksum bytes, the 33-byte next header and a few hundred bytes of objects) and **rejected** if P_i ≥ M (then H > M); a block in between is ambiguous and makes the run invalid (none is expected: full blocks P ≈ 4.195 MB, tail 1.03–1.26 MB). N_a, N_r = admitted / rejected counts; S_a = Σ P_i over admitted blocks. Per run, CLAIM checks (`analyze.py`):
> - T4M scan 1 (M1 − M0): Δ`blockCacheDataBlockCount` = N_a exactly (R16/R4+: all 76; R4: the tail; R1: the tail or 0 per the listing). If N_r = 0: Δ`blockCacheSize` ∈ [0.95 D, 1.05 D], Δfailed = 0, Δ live `[B` ∈ [0.85 D, 1.15 D] (B3f's ±15 %). If N_r > 0: Δ`blockCacheSize` ≤ 1.01 S_a + 1 MiB; Δfailed ∈ [N_r, N_r + 2] (one block per scan may be read twice at the store scanner's pread-to-stream switch; stage-4 lesson, order 9); Δ live `[B` ≤ S_a + 8 MiB (B3f's "2 blocks' worth"; it covers startup garbage, meta blocks and one block still referenced).
> - T4M scan 2 (M2 − M1): Δ data blocks 0 and |Δ size| ≤ 1 MiB; Δfailed 0 if N_r = 0, else ∈ [N_r, N_r + 2]; if N_r > 0 also live `[B` (M2 − M0) ≤ S_a + 8 MiB.
> - WARN lines `Trying to cache too large a block` in the run's RegionServer log = ⌊F/50⌋, F = `blockCacheFailedInsertionCount` at Mlast (0 in R16/R4+).
> - VALID: policy and knob in effect (A6); evictions 0 at every sample; every PE scan finished 300,000 rows; T64K control (R16, R1; M3 − M2): Δ data blocks = T64K's block count exactly, Δ size ∈ [0.95 D64, 1.05 D64], Δfailed 0. The 60 s sample is recorded as noise (secondary).
> - *Rows (verdict words added):* row 1 with row 5 → **Confirmed — caps**. Row 2 (R1/R4 cache a T4M block with P ≥ M, or live `[B` ≥ S_a + 32 MB: B3f's "< +32 MB" bound) → **Refuted** (does not cap). Row 3 resolves by the listing: a full block admitted at R4 has P ≥ M, so it is row 2. Row 4 → **Not confirmed** (positive control failed). Row 5 failing (T64K not cached in R1) → **Not confirmed**. Row 6 → **Invalid** (Not confirmed). New **row 7**: B1's direction holds (no block with P ≥ M cached; failures as predicted) but another band above is missed, including live `[B` in (S_a + 8 MiB, S_a + 32 MB) → **Partial** (does not settle the tier).


**B3h. Controls.**
- **Same data, same scan, cold cache in each run:** only the knob differs between runs. R16 and R4+ are the positive control, showing the workload does fill the cache.
- **T64K in R1:** the same knob with small blocks still caches, isolating per-block size as the cause.
- **Policy confirmed** by the `LruAdaptiveBlockCacheStatsExecutor` thread. `LruBlockCache` reads the same key, so without this check a pass could be credited to the wrong class.
- **No evictions** (`blockCacheEvictionCount` Δ = 0) and total data below the acceptable size, so the capacity limits cannot explain an empty cache.
- **No other writers:** the client is idle during sampling, and no writes happen after the compaction. The heavy-eviction filter is at default, so it is inactive.

**B4. Risks and cleanup.**
- **Disk:**
  - Unit tier: the source copy plus build is about 3–5 GB in `$WORK`; test data is about 20 MB in `target/test-data`.
  - Cluster tier: the source copy and build are about 5 GB; data is about 0.7 GB of HFiles plus up to about 1 GB of WAL, all under `$RUN`.
  - No shared storage is used. Delete with `rm -rf $RUN` / `$WORK` after copying the results out.
- **Memory:** RS 2 GiB, plus master and ZooKeeper at about 1 GiB each, plus the PE client (default heap). Keep at least 8 GB free.
- **Ports:** see B3a.
- **Processes:** at the end, `stop-hbase.sh`, then `jps` must list no `HMaster`, `HRegionServer`, `HQuorumPeer` or `PerformanceEvaluation`. Surefire forks exit on their own; check `jps` for `surefirebooter` leftovers and kill them if found.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java (key declaration, read, check: grep only)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java (grep only; separate key `hbase.tinylfu.max.block.size`)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCache.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/Cacheable.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruCachedBlock.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileWriterImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheConfig.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheStats.java (grep only)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFilePrettyPrinter.java (options)
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/client/ClientSideRegionScanner.java (grep only)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruAdaptiveBlockCache.java
hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestHFile.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
hbase-client/src/main/java/org/apache/hadoop/hbase/client/ColumnFamilyDescriptorBuilder.java (grep only)
hbase-common/src/main/resources/hbase-default.xml
conf/hbase-env.sh, conf/hbase-site.xml
bin/hbase

## D. Stage-4 feedback

**2026-12-08 (stage 4, run 1, node `pc75`).** Results: [`../../../stage4-runtime-verification/jingsong/results/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md).
Audit amendments A1–A7 (dated 2026-12-08, above); frozen sha256 `d15d446d85e95acbf918b646b63c43107d65ae4760ec921b2d5200c2dbca672c`.
- **Unit tier: Partial — caps** (B2g row 8). Part 1 exact at M = 1 MiB: items of M−8 and M cached, M+8 and 2M refused, failed
  inserts 2 → 202, 4 WARN lines, no size growth over the 200 refused inserts. Part 2: blocks of heapSize 4,196,416 cached at the
  default and 4,259,840, refused at 4,194,304 and 1 MiB (only the 145,032 B tail kept, failures 4/8). The one band missed: the
  default arm's MemoryMXBean heap delta read 30,596,088 B against [12,930,696, 20,930,696], while the identical 4,259,840 arm
  read 16,967,832 B. A diagnostic live histogram afterwards showed +16,964,560 B for that arm; the cause is taken to be the
  reading thread's TLAB counted as used heap after `System.gc()` (A2's allowance text said TLAB granularity did not apply).
- **Cluster tier: Confirmed — caps** (B3g rows 1 + 5). T4M (76 blocks of 4.19 MB + a 1.39 MB tail): at 1 MiB no block cached and
  77 failed inserts per scan; at 4,194,304 only the tail cached; at the default and 4,259,840 all 76 cached (316,138,088 B,
  live `[B` +300–316 MB); T64K cached in full at 1 MiB; evictions 0.
- **Outcome class: undetermined** (a Partial unit tier does not settle the effect; tier rule of 2026-12-07). Owner call: accept
  the unit miss as an instrument artefact, which would make it a true positive; else retry with a TLAB-free heap reading.
- **For stage 3:** A1's scope note is wrong: `ClientSideRegionScanner` forces `IndexOnlyLRU` (`ClientSideRegionScanner.java:71`),
  so client-side region scans do not build this cache. B1 should say "retained" heap: a refused block is still read and
  allocated on every access (34 MB per rejecting unit pass; 77 misses per cluster scan). On JDK 8, `-XX:+UseG1GC` in
  `HBASE_REGIONSERVER_OPTS` needs `HBASE_OPTS` set (A4), and `start-hbase.sh` needs ssh to localhost.
