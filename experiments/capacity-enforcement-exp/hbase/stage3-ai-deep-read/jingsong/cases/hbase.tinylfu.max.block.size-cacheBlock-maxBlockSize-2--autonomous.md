# hbase.tinylfu.max.block.size — verification solution  <!-- file: cases/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`TinyLfuBlockCache.java:187`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L187) — `if (value.heapSize() > maxBlockSize)` in `TinyLfuBlockCache#cacheBlock(BlockCacheKey, Cacheable)`; this is also the main (only) enforcement point |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive` — the check is the only admission gate in front of the single `cache.put` of the on-heap TinyLFU L1 block cache, so a block whose estimated heap size exceeds `hbase.tinylfu.max.block.size` is never retained by the cache: the per-entry heap the cache holds is capped at the limit, and blocks above it add nothing to the cache's heap. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hbase.tinylfu.max.block.size` (exact key).
- **Kind:** configuration key (Hadoop `Configuration`), with a hard-coded default constant.
- **Declared:** as `private static final String MAX_BLOCK_SIZE = "hbase.tinylfu.max.block.size";` at
  [`TinyLfuBlockCache.java:58`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L58);
  default `DEFAULT_MAX_BLOCK_SIZE = 16L * 1024L * 1024L` at
  [`TinyLfuBlockCache.java:59`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L59).
- **`hbase-default.xml` entry:** none (the key does not appear in
  `hbase-common/src/main/resources/hbase-default.xml`; only `hfile.block.cache.policy` at
  `hbase-default.xml:1010-1013` mentions TinyLFU). So the Java default wins: 16,777,216 bytes.
- **Unit:** bytes (read with `conf.getLong`, no size-suffix parsing: write a plain number).
- **Read:** once, in the constructor `TinyLfuBlockCache(long, long, Executor, Configuration)`,
  `TinyLfuBlockCache.java:80`, stored in the final field `maxBlockSize` (`:64`, `:98`).
- **Who constructs it:** `BlockCacheFactory.createFirstLevelCache` (`BlockCacheFactory.java:138-158`)
  when `hfile.block.cache.policy` = `TinyLFU` (case-insensitive, `:151-152`; default policy is `LRU`,
  `:50-51`). Called from `HRegionServer` (`HRegionServer.java:694-697`) on every RegionServer (and on
  the HMaster only if it carries tables), and from the client-side `ClientSideRegionScanner`
  (`ClientSideRegionScanner.java:76`, snapshot scans in an application).
- **How to set:** `hbase-site.xml` of the RegionServer (or `-Dhbase.tinylfu.max.block.size=...` in
  `HBASE_REGIONSERVER_OPTS`). Together with `hfile.block.cache.policy=TinyLFU`. Not online: the value is
  copied into a final field at construction, `TinyLfuBlockCache` does not implement
  `ConfigurationObserver` (no `onConfigurationChange` in the class), and the cache is built once per
  server start; a change needs a RegionServer restart.
- **Related sources (not the primary):** `hfile.block.cache.size` (total L1 size, via
  `MemorySizeUtil.getOnHeapCacheSize`, `MemorySizeUtil.java:304-329`, passed as Caffeine
  `maximumWeight`, `TinyLfuBlockCache.java:93`); `hbase.blockcache.minblocksize` (only the
  `initialCapacity` hint, `BlockCacheFactory.java:144`, `TinyLfuBlockCache.java:97`). The column-family
  `BLOCKSIZE` attribute determines how large blocks become (checked to be within 1 KB..16 MB by
  `TableDescriptorChecker.java:176`).

**A2. What it caps.** RegionServer **JVM heap** held by the L1 block cache. The quantity compared is
`value.heapSize()` of the block being inserted — for an `HFileBlock`, `FIXED_OVERHEAD +
fileContext.heapSize() + align(bufWithoutChecksum.capacity() + MULTI_BYTE_BUFFER_HEAP_SIZE)`
(`HFileBlock.java:719-727`), i.e. roughly the unpacked block bytes plus a few hundred bytes of object
overhead. It is a **per-entry** cap: no single cached block may weigh more than the limit. The total
cache weight is capped separately by Caffeine's `maximumWeight` (`hfile.block.cache.size`).

**A3. Mechanism.**

1. A block is read on a cache miss in `HFileReaderImpl.readBlock` (`HFileReaderImpl.java:1413-1447`)
   and, if `cacheBlock && cacheOnRead`, handed to `BlockCache.cacheBlock(key, block, inMemory,
   cacheOnly)` (`:1440-1445`); the default 4-arg method forwards to the 3-arg one
   (`BlockCache.java:51-54`), which in `TinyLfuBlockCache` forwards to the 2-arg one
   (`TinyLfuBlockCache.java:181-183`). The same funnel is used by meta blocks (`HFileReaderImpl.java:1293-1295`),
   by cache-on-write in the writer, and by victim-cache promotion in `getBlock`
   (`TinyLfuBlockCache.java:168-172`). With a BucketCache L2, `CombinedBlockCache.cacheBlock` sends only
   meta/index/bloom blocks to the L1 (`CombinedBlockCache.java:71-77`).
2. **The check:** [`TinyLfuBlockCache.java:187`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java#L187)
   `if (value.heapSize() > maxBlockSize)`.
   - **True (block too big):** `stats.failInsert()` is incremented (surfaced as RegionServer metric
     `blockCacheFailedInsertionCount`, `MetricsRegionServerWrapperImpl.java:335-336`,
     `MetricsRegionServerSource.java:357`); every 50th failure logs a WARN (`:189-193`). The block is not
     stored; the caller keeps its own reference and releases it after the RPC, so the block becomes
     garbage. Note: the WARN prints `DEFAULT_MAX_BLOCK_SIZE` (`:192`), not the configured
     `maxBlockSize` — it always says "larger than 16,777,216" whatever the knob is.
   - **False (block fits, `heapSize <= limit`, equality admitted):** the block is made an on-heap,
     retained block (`asReferencedHeapBlock`, `:195`, `:215-224`; an off-heap shared block is deep-cloned
     onto the heap) and `cache.put(key, value)` (`:196`), weighted by `heapSize()` (weigher `:95-96`).
3. `:196` is the only insertion into `cache` in the class (`grep` for `cache.put` / `asMap().put`); the
   `computeIfPresent` in `getBlock` (`:154`) never adds. So there is no bypass inside the class.
4. **Overshoot / gaps:** (a) `heapSize()` is an estimate (`ClassSize`), and the deep clone at `:219` may
   briefly double the bytes for one block; (b) the cap is per entry, not total — many admitted blocks
   are bounded only by `maximumWeight`; (c) the weigher truncates to `Integer.MAX_VALUE` (`:96`), relevant
   only for limits above 2 GiB; (d) a block admitted at the limit can still be evicted at once if
   the limit exceeds `maximumWeight` (Caffeine size eviction).
5. **Consequence of the 16 MiB default:** a column family with `BLOCKSIZE` = 16 MB (the largest
   `TableDescriptorChecker` accepts) closes a block only after at least 16,777,216 bytes are written
   (`HFileWriterImpl.java:362-377`), so every full data block plus header exceeds 16,777,216 and is
   rejected by the default limit.

**A4. Other consumers.** Of the same RegionServer heap, outside this constraint: memstores
(`hbase.regionserver.global.memstore.size`), the rejected block itself while the RPC holds it (the
reader's own buffer from `ByteBuffAllocator`), RPC call queues and response buffers, scanner results,
the L2 BucketCache if configured (off-heap or file; victim cache, `:309-316`), the MOB file cache,
index/bloom structures loaded on open (root index held by the reader, not by the cache), and the
Caffeine frequency sketch / hash table overhead (sized by `initialCapacity`, not weighed).

**A5. Evidence beyond the source.** In-tree test `TestTinyLfuBlockCache#testMaxBlockSize`
(`hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestTinyLfuBlockCache.java:165-189`)
inserts 10 blocks at 2x the limit and 15 at half and asserts 15 cached, 10 failed inserts — synthetic
`Cacheable`, not real HFile blocks, and not heap. The sibling `LruBlockCache` has the same pattern with
`hbase.lru.max.block.size` (`LruBlockCache.java:147-148`, `:396`). No external documentation was fetched;
the reference guide was not consulted for this key.

## B. Verification solution

**B1. Claim under test.** With `hfile.block.cache.policy=TinyLFU`, a block whose `heapSize()` exceeds
`hbase.tinylfu.max.block.size` is not retained by the L1 cache: when the limit is set below the data
block heap size, reading the whole table leaves the cache size, block count and RegionServer live heap
at baseline (and counts one failed insertion per data block read), while with the limit above the
block heap size the same reads leave about the data volume resident in the cache and in live heap.

### B2. Unit tier

**B2a. Environment and build.** JDK 8, Maven 3.5+. Copy the tree to local disk first:
`rsync -a ~/hbase-2.6.7/ $W/hbase-src/` where `$W` is a local scratch directory (e.g.
`/mydata/$USER-tlfu`, ≥ 10 GB free). Add one test class
`$W/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestTinyLfuMaxBlockSizeProbe.java`
(package `org.apache.hadoop.hbase.io.hfile`, so it can reach the package-private field `cache` and
`HFileReaderImpl`), JUnit 5 like `TestTinyLfuBlockCache`, annotated `@Tag(IOTests.TAG) @Tag(SmallTests.TAG)`
(the default surefire first part runs `SmallTests`, `pom.xml:718`). Build and run:

```
cd $W/hbase-src
mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
mvn -pl hbase-server test -Dtest=TestTinyLfuMaxBlockSizeProbe -Dhadoop.profile=3.0 -DfailIfNoTests=false
```

Surefire JVM default options are fine (the data is ≤ 64 MB).

> **A1 (stage-4 audit, 2026-12-08) — environment, build and commands, both tiers (replaces the build commands of B2a and
> B3a, the start/stop commands of B3e steps 2–5 and B4's `jps`; no prediction changes).** Node `pc75`, run folder
> `R=/mydata/jingsong-s4-hbase/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2-run1`, harness `../../../stage4-runtime-verification/jingsong/harness/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous/`.
> - **Unit:** the source copy is `copy-source.sh pc75:$R/src` (the pinned `rel/2.6.7`), with only the probe class added.
>   No `mvn install` (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which already hold every module): the run is
>   `mvn -B -pl hbase-server test -Dtest=TestTinyLfuMaxBlockSizeProbe -Dhadoop.profile=3.0 -DfailIfNoTests=false
>   -Dsurefire.failIfNoSpecifiedTests=false` (online), then the same for the upstream `TestTinyLfuBlockCache`, from
>   `unit-run.sh run`; B2e step 4's cleanup is part of it. Surefire fork JVM: `hbase-surefire.argLine` (`-Xmx2200m -Xms1000m`,
>   Parallel GC on JDK 8); the test prints its GC, heap max and arguments (`O34-ENV`).
> - **Cluster:** no build; the node's built distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, 2026-12-07) is copied to
>   `$R/cluster/hbase` and run with `HBASE_CONF_DIR=$R/cluster/conf`, logs and pids under `$R/cluster/`, data under
>   `$R/cluster/data` (local disk). `hbase-env.sh` as B3a (`HBASE_HEAPSIZE=1G`, `HBASE_MANAGES_ZK=true`,
>   `HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC"` plus a GC log) **and `HBASE_OPTS=-XX:+UseG1GC`** (with `HBASE_OPTS`
>   unset, `bin/hbase` adds CMS on JDK 8, which conflicts with the RegionServer's G1). `hbase-site.xml` as B3a, with
>   `hbase.zookeeper.quorum=localhost`, `hbase.wal.provider=filesystem` and the keys of A5. Daemons start with
>   `hbase-daemon.sh start zookeeper|master|regionserver` and stop with `hbase master stop --shutDownCluster` and
>   `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid (ssh to localhost fails on these nodes, so `start-hbase.sh` /
>   `stop-hbase.sh` do not work in this mode). Leftover check: `ps -eo user,pid,comm | awk '$3=="java"'` (not `jps`) and no
>   listener on 2181/16000/16010/16020/16030. `JAVA_HOME` = JDK 8, `hadoop` off `PATH`. All from `cluster-run.sh`.

**B2b. Knobs.** `L = hbase.tinylfu.max.block.size`, set on a fresh `Configuration`
(`HBaseConfiguration.create()`; `conf.setLong("hbase.tinylfu.max.block.size", L)`) before calling the
4-arg constructor `new TinyLfuBlockCache(maxSize, avgBlockSize, Runnable::run, conf)` (the constructor
that reads the key, `:78-82`). Values: `L ∈ {524288, 1048576, 4194304, unset (16777216)}` — below,
equal to and above the 1 MiB synthetic item, and the default. One cache instance per value.

**B2c. Workload.** Two parts, run per `L`.

- **Part 1 (synthetic, exact):** cache `maxSize = 67108864` (64 MiB), `avgBlockSize = 1048576`. A
  `Cacheable` stub like `TestTinyLfuBlockCache.CachedItem` (`heapSize()` returns `ClassSize.align(size)`,
  block type DATA). Insert 32 items of size 1,048,576 → 32 MiB < 64 MiB, so total-size eviction cannot
  occur. Then insert two boundary items of size exactly `L` and `L + 8` (aligned) under fresh keys.
- **Part 2 (real HFile blocks):** write one HFile on the local test filesystem
  (`HBaseTestingUtility#getDataTestDir`, `FileSystem.getLocal(conf)`) with
  `HFile.getWriterFactoryNoCache(conf).withPath(fs, p).withFileContext(new HFileContextBuilder()
  .withBlockSize(1048576).withCompression(Compression.Algorithm.NONE).build()).create()`, appending 200
  `KeyValue(row = "row%06d", family "f", qualifier "q", ts, value = 100,000 random bytes)` in row order,
  then `close()`. Each cell is ≈100,03x bytes; a block closes once ≥ 1,048,576 bytes are written
  (`HFileWriterImpl.java:369-370`), i.e. after 11 cells → 18 full data blocks of ≈1.10 MB and one last
  block of 2 cells (≈0.2 MB). Open it with
  `HFile.createReader(fs, p, new CacheConfig(conf, null, tlfu, ByteBuffAllocator.HEAP), true, conf)` where
  `tlfu` is a fresh 64 MiB `TinyLfuBlockCache` with the same `L`, and read every block like
  `TestHFile.testReaderCombinedCache` (`TestHFile.java:1170-1175`): `offset = 0; while (offset <
  reader.getTrailer().getLoadOnOpenDataOffset()) { b = reader.readBlock(offset, -1, true, true, false,
  true, null, null); record(b.getBlockType(), b.heapSize()); offset += b.getOnDiskSizeWithHeader();
  b.release(); }`. Then read the file a second time the same way.

**B2d. Observables and instruments.** In the test, after `tlfu.cache.cleanUp()` (forces Caffeine
maintenance; with `Runnable::run` it is synchronous anyway): `tlfu.getCurrentSize()` (Caffeine
`weightedSize`, the sum of admitted `heapSize()`), `tlfu.getBlockCount()`,
`tlfu.getStats().getFailedInserts()`, `tlfu.containsBlock(key)` for each item / block key
(`new BlockCacheKey(p.getName(), offset)`), `getStats().getHitCount()` after the second read, and the
recorded `heapSize()` of each DATA block. Print one line per `L`. Not observable here: actual JVM heap
(the cluster tier measures that).

**B2e. Procedure.**
1. Write the class with two `@Test` methods (`part1Synthetic`, `part2RealBlocks`), each looping over
   the four `L` values, constructing a new cache per value, and printing
   `L, currentSize, blockCount, failedInserts, admittedBoundaryL, admittedBoundaryLplus8` (part 1) and
   `L, dataBlocks, dataBlockHeapSizes(min/max), cachedDataBlocks, currentSize, failedInserts,
   hitsOnSecondRead` (part 2). Assertions may encode B2f; keep the printout regardless.
2. Run the Maven command in B2a; collect the printout from
   `hbase-server/target/surefire-reports/*TestTinyLfuMaxBlockSizeProbe-output.txt`.
3. Positive control (B2h) in the same class.
4. `rm -rf $W/hbase-src/hbase-server/target/test-data` afterwards.

> **A2 (stage-4 audit, 2026-12-08) — unit procedure and heap instrument (replaces B2e step 1's two `@Test` methods and adds a
> real-heap observable to B2d; the knobs and workload of B2b/B2c are unchanged).** `TestTinyLfuMaxBlockSizeProbe` has **one**
> `@Test` (`probe`), because JUnit 5 does not order methods. It runs, in this order: Part 1 for L = 524288, 1048576, 4194304,
> unset; the B2h positive control (maxSize 8 MiB, L 4 MiB); it writes the Part-2 HFile once (`row%06d`, family `f`, qualifier
> `q`, ts 1000, values from `new Random(34)`); then Part 2 for a **discarded warm-up arm** (L = 4 MiB, a fresh cache and reader)
> followed by L = 524288, 1048576, 4194304, unset. Each Part-2 arm: fresh 64 MiB cache (4-arg `Configuration` constructor,
> `Runnable::run`), `CacheConfig(conf, null, cache, ByteBuffAllocator.HEAP)`, reader opened; **H0**; read pass 1 (each block
> released right after its `heapSize()`, offset and type are recorded; no block reference kept); `cleanUp()`; **H1**; cache
> readings and `containsBlock` per offset; read pass 2; hits and failed inserts again. One `O34-P1` / `O34-PC` / `O34-P2` line
> per arm and one `O34-BLOCKS` line (type:offset:heapSize:cached per block).
> - **Heap instrument (added):** live heap = the `Total` of the JVM's own `jcmd <pid> GC.class_histogram` (live objects, a
>   forced full GC; JDK-8 `jcmd`), each preceded by 2 × (`System.runFinalization()`, `System.gc()`). It is TLAB-free
>   (`MemoryMXBean` used after `System.gc()` counts the reading thread's TLAB; orders 16, 26). dLive = H1 − H0, with the reader
>   open in both readings, so only what the first pass left reachable is counted. The `[B` row is recorded too.
> - The B2f relations are **not** asserted in the test; `analyze.py unit` applies them (A3) to the printed lines, so a miss
>   does not stop later arms. The test fails only on an exception. `analyze.py` was checked on synthetic known-answer inputs
>   before the freeze (pass, refute, not-confirmed and invalid inputs give the four verdicts, both tiers).

**B2f. Predictions.**

Part 1 (32 items of heapSize 1,048,576):

| L | admitted 1 MiB items | currentSize after 32 items | failedInserts after 32 | item = L | item = L+8 |
|---|---|---|---|---|---|
| 524,288 | 0 | 0 | 32 | admitted | rejected |
| 1,048,576 | 32 | 33,554,432 | 0 | admitted | rejected |
| 4,194,304 | 32 | 33,554,432 | 0 | admitted | rejected |
| unset (16,777,216) | 32 | 33,554,432 | 0 | admitted | rejected |

Part 2: every full DATA block has `heapSize` in (1,048,576, 1,200,000); the last ≈ 0.2 MB.

| L | full data blocks cached (of 18) | last block cached | currentSize (data part) | failedInserts after 1st read | data hits on 2nd read |
|---|---|---|---|---|---|
| 524,288 | 0 | yes | ≈ 0.2 MB (+ any small index block) | 18 | ≈ 1 (only the last block) |
| 1,048,576 | 0 | yes | ≈ 0.2 MB | 18 | ≈ 1 |
| 4,194,304 | 18 | yes | ≈ 20.0 MB (18 × ≈1.10 MB + 0.2 MB) | 0 | 19 |
| unset | 18 | yes | ≈ 20.0 MB | 0 | 19 |

The claim is wrong if, at `L` = 524,288 or 1,048,576, full data blocks are found in the cache or
`currentSize` grows by ≈ 20 MB; or if at 4 MiB they are rejected.

> **A3 (stage-4 audit, 2026-12-08) — unit bands, retained copies, allowances and verdict words (makes the "≈" values of
> B2f exact and adds the heap band; no B2g row changes meaning).**
> *Retained copies counted from source.* Part 2 reads with a heap allocator and no combined cache, so `readBlockData` reads
> into one heap buffer (`HFileReaderImpl.shouldUseHeap`, `:1312-1327`), `unpack` of an uncompressed block returns the same
> block, and `BlockCacheUtil.getBlockForCaching` (`BlockCacheUtil.java:276-293`) wraps **the same** buffer in a new
> `HFileBlock` with a cloned `HFileContext` and `shared = !hasArray()` = false; `cacheBlock` therefore retains that block
> (`asReferencedHeapBlock` → `retain()`, `TinyLfuBlockCache.java:215-224`), no deep clone. So each admitted block holds
> exactly **one** byte array of the buffer's capacity (header + data + checksums + the next block's header), which
> `heapSize()` counts (`HFileBlock.java:719-727`) together with the block object, its `ByteBuff` and `HFileContext`. Not
> counted: the `BlockCacheKey` (its name string is the reader's) and the Caffeine node and table slot, ≈ 150 B per entry
> (< 3 KB for 19 entries). A rejected block is released by the test and is garbage. Cache-wide structures (table pre-sized to
> ceil(1.2 × 64 MiB / 1 MiB) = 77, frequency sketch, buffers) exist before H0 or are < 64 KB. *Instrument allowance:*
> ±1 MiB on dLive (histogram reading after the warm-up arm; the order-32 readings agreed within 1 %). Part 1's items carry no
> bytes (an `int` field), so Part 1 is read on the operand only.
> *Bands* (`analyze.py unit`; kinds: V validity, R the "claim is wrong" rows of B2f/B2g, B band, C control):
> - Validity [V]: `O34-ENV` and `O34-DONE` lines; four P1 lines, one PC line, five P2 lines; per P2 arm 19 blocks, all
>   DATA, 18 full blocks with `heapSize` in (1,048,576, 1,200,000) and the last one < 524,288 (filed B2f); H0, H1 > 0.
> - Part 1, per L, exactly the filed table: admitted 1-MiB items 0 (L = 524,288) or 32 (else) — 32 admitted at L = 524,288 is
>   [R], fewer than 32 otherwise [B]; currentSize after 32 = 0 or 33,554,432 (> 0 at L = 524,288 is [R]); failedInserts 32 or 0
>   [B]; the item of `heapSize` = L admitted [B]; the item of L + 8 rejected [R].
> - Positive control [C]: currentSize ≤ 8,388,608 and blockCount ≤ 8.
> - Part 2, every L: currentSize = Σ `heapSize` of the blocks `containsBlock` finds (the weigher, `:95-96`) [B]; the last block
>   cached [B]; dLive ∈ [currentSize − 1 MiB, 1.02 × currentSize + 1 MiB] [B].
> - Part 2, L = 524,288 and 1,048,576: full data blocks cached 0 [R]; currentSize ≤ 524,288 (> 10,000,000 is [R]);
>   failedInserts after the first pass = 18 [B]; dLive ≥ 10,000,000 is [R] (the added B2g row below).
> - Part 2, L = 4,194,304 and unset: full data blocks cached 18 (fewer, with the last block cached, is [R]: "rejected at
>   4 MiB"; nothing cached at all is [B], the harness row); currentSize ∈ [18 × 1,048,577 + h_last, 18 × 1,199,999 + h_last]
>   [B]; failedInserts after the first pass 0 [B].
> - Recorded only (not needed by the claim): hits on the second pass (filed ≈ 1 / 19), failedInserts after the second pass,
>   blockCount, the `[B` delta.
> *Verdict words (both tiers):* any failed [R] → **Refuted — does not cap**; else any failed [V] → **Invalid**; else any
> failed [B] or [C] → **Not confirmed**; else **Confirmed — caps**.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| As in B2f: size/count flat and failedInserts = number of oversized blocks below the block size, ≈ 20 MB above | Mechanism works as traced; claim supported at the unit level |
| Oversized blocks present in the cache, or `currentSize` includes them, at `L` < block heapSize | Check bypassed or key not read; claim refuted |
| Nothing cached for any `L` (including 4 MiB) | Reads did not request caching (e.g. `cacheOnRead` false) or wrong cache wired; not confirmed — fix the harness |
| Item exactly `L` rejected | Comparison is not strict `>` as read at `:187`; trace wrong in detail |
| `L`-independent results equal to the default | The 3/4-arg constructor without `Configuration` was used; harness error |
| (A3) dLive ≥ 10 MB at L below the block heap size while currentSize stays ≤ 524,288 | Counter capped but the real heap grows: the blocks are held elsewhere; claim refuted at the unit level |

**B2h. Controls.** (1) Positive control for the instrument: same Part 1 with `maxSize = 8388608`
(8 MiB) and `L` = 4 MiB → `currentSize ≤ 8,388,608` and block count ≤ 8 after 32 inserts (the total cap
binds and is seen by the same instrument). (2) `L` varied with everything else fixed (same items, same
file) — only the knob explains a difference. (3) Equality boundary items isolate the comparison from
heap-size rounding. (4) Part 2 records the real `heapSize()` of each block, so a block that is smaller
than expected (e.g. compression slipped in) is visible rather than mistaken for admission.

### B3. Cluster tier

**B3a. Environment and build.** One Linux host, ≥ 8 GB RAM, ≥ 4 cores, JDK 8 (or 11).
Pseudo-distributed HBase on the **local filesystem** (separate HMaster, HRegionServer, HQuorumPeer
JVMs, so the RegionServer heap is measured alone). Build the distribution from the local copy:

```
cd $W/hbase-src
mvn clean install -DskipTests -Dhadoop.profile=3.0
mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $W && export HBASE_HOME=$W/hbase-2.6.7
```

`$HBASE_HOME/conf/hbase-env.sh` (append):
```
export HBASE_HEAPSIZE=1g
export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms4g -Xmx4g -XX:+UseG1GC"
export HBASE_LOG_DIR=$W/logs
export HBASE_PID_DIR=$W/pids
export HBASE_MANAGES_ZK=true
```
(`bin/hbase:897` puts `HBASE_OPTS`, which includes `HBASE_REGIONSERVER_OPTS` (`:642`), after the
`HBASE_HEAPSIZE` flag, so the RegionServer gets `-Xmx4g`.)

`$HBASE_HOME/conf/hbase-site.xml`:
```
hbase.cluster.distributed              = true
hbase.rootdir                          = file://$W/hbase-root
hbase.wal.dir                          = file://$W/hbase-wal
hbase.tmp.dir                          = $W/tmp
hbase.zookeeper.property.dataDir       = $W/zk
hbase.unsafe.stream.capability.enforce = false
hfile.block.cache.policy               = TinyLFU
hfile.block.cache.size                 = 0.4          (≈ 1.6 GB L1 at -Xmx4g)
hbase.tinylfu.max.block.size           = <knob, B3b>
```
No `hbase.bucketcache.ioengine` (so all blocks go to the L1). Leave the heap-memory tuner off (default),
so `setMaxSize` is not called. Disk use: ≈ 1 GB HFiles + ≈ 1 GB WAL + compaction temp ≈ 1 GB → reserve
5 GB on `$W`.

**B3b. Knobs.** `hbase.tinylfu.max.block.size` in `hbase-site.xml`, RegionServer restart per value
(not online, A1): **A** = 524288, **B** = 1048576, **C** = 4194304, **D** = unset (16 MiB default).
Data blocks are ≈ 1.10 MB (B3c), so A and B are below the block heap size, C and D above. Extra run
**E**: knob unset, table with `BLOCKSIZE` = 16777216 (A3 item 5: blocks ≈ 16.1 MB exceed the default).

**B3c. Workload.** Load once (with any knob value), then reuse the data:
```
$HBASE_HOME/bin/hbase pe --nomapred --rows=10000 --valueSize=100000 --blockSize=1048576 \
  --compress=NONE --blockEncoding=NONE --table=TLFU sequentialWrite 1
echo "flush 'TLFU'; major_compact 'TLFU'" | $HBASE_HOME/bin/hbase shell -n
```
10,000 rows × ≈ 100 KB = ≈ 1.0 GB of cells; at 11 cells per 1 MiB block ⇒ ≈ 910 data blocks of
≈ 1.10 MB heap each; total ≈ 1.0 GB < 1.6 GB L1, so with the knob above block size everything fits and
the total cap does not interfere. Wait until compaction finishes (`hbase shell`: `compaction_state 'TLFU'`
→ `NONE`) so one HFile remains (≈ 1.0 GB, no split at the default 10 GB `hbase.hregion.max.filesize`).
Read workload per knob value, after restart (empty cache): two full scans
```
$HBASE_HOME/bin/hbase pe --nomapred --rows=10000 --valueSize=100000 --caching=10 --table=TLFU scan 1
```
(PE `cacheBlocks` defaults to true, `PerformanceEvaluation.java:764`). For E, load a second table
`TLFU16` with `--blockSize=16777216` (≈ 62 blocks of ≈ 16.1 MB) and scan it instead. Duration: each scan
≈ 1 min.

**B3d. Observables and instruments.**
- RegionServer JMX `http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server`:
  `blockCacheSize`, `blockCacheCount`, `blockCacheFreeSize`, `blockCacheFailedInsertionCount`,
  `blockCacheHitCount`, `blockCacheMissCount`, `blockCacheExpressHitPercent` — read 15 s after each step
  (metrics wrapper refresh period ≈ 5 s).
- Actual heap held: RegionServer pid from `jps | awk '/HRegionServer/{print $1}'`; `jcmd <pid> GC.run`
  then `jcmd <pid> GC.heap_info` (used after full GC) and `jmap -histo:live <pid> | head -15` (bytes of
  `[B` and `java.nio.HeapByteBuffer` — cached on-heap blocks are `byte[]`-backed). Sample at: S0 after
  start and table open (before scan), S1 after scan 1, S2 after scan 2.
- RegionServer log `$W/logs/hbase-*-regionserver-*.log`: count `Trying to cache too large a block`.
- `du -sh $W/hbase-root/data/default/TLFU` to confirm the data volume.
- Not directly observable: which individual object retains which bytes (histogram is by class);
  inferred from the size delta and the JMX cache size together.

**B3e. Procedure.**
1. `df -h $W` (≥ 10 GB free); `free -g` (≥ 8 GB available); `jps` shows no HBase process.
2. Build and configure (B3a), knob C. `$HBASE_HOME/bin/start-hbase.sh`; wait for `status` in shell.
3. Load (B3c), flush, major-compact, wait for `NONE`. `$HBASE_HOME/bin/stop-hbase.sh`; `jps` clean.
4. For each knob value in A, B, C, D: set `hbase.tinylfu.max.block.size` (delete the property for D),
   `start-hbase.sh`, wait until the region of `TLFU` is open (`echo "scan 'hbase:meta'" | hbase shell -n`
   or the RS UI), take S0 (JMX + heap), run scan 1, take S1, run scan 2, take S2, grep the log,
   `stop-hbase.sh`, `jps` clean.
5. Run E: knob unset, `start-hbase.sh`, load `TLFU16` as in B3c with `--blockSize=16777216` and
   `--table=TLFU16`, flush, major-compact, restart, S0, scan, S1, scan, S2, stop.
6. Control runs (B3h), then cleanup (B4).

**B3f. Predictions.** Let `H0` = live heap after full GC at S0, `F0/C0/Z0` = JMX failed/count/size at S0
(expected ≈ 0 / tens / < 10 MB).

| Knob | blockCacheSize at S1 | blockCacheCount at S1 | failedInsertion S1−S0 | failedInsertion S2−S0 | live heap S1 − H0 | 2nd-scan data hit ratio |
|---|---|---|---|---|---|---|
| A 512 KiB | < 20 MB | < 50 | ≈ 910 (≥ 900) | ≈ 1820 | < 100 MB | ≈ 0 % |
| B 1 MiB | < 20 MB | < 50 | ≈ 910 | ≈ 1820 | < 100 MB | ≈ 0 % |
| C 4 MiB | 0.95–1.15 GB | ≈ 910–960 | ≈ 0 | ≈ 0 | 0.9–1.2 GB | ≥ 95 % |
| D unset (16 MiB) | same as C | same as C | ≈ 0 | ≈ 0 | same as C | ≥ 95 % |
| E unset, BLOCKSIZE 16 MiB | < 20 MB | < 20 | ≈ 62 | ≈ 124 | < 100 MB | ≈ 0 % |

Also: for A, B, E the log shows ≈ 1 WARN per 50 rejections, each ending "larger than 16,777,216"
(regardless of the knob — logging defect at `:192`). The claim is wrong if A or B shows the cache size or
live heap grow by ≈ 1 GB, or if C/D stay flat.

> **A4 (stage-4 audit, 2026-12-08) — cluster bands, arithmetic, retained copies and allowances (makes the "≈" values of the
> table above exact; no B3g row changes meaning).** *Arithmetic from source (corrects run E).* A PE cell is
> 4 + 4 + key (2 + 26-byte row + 1 + `info0` + `0` + 8 + 1 = 44) + 100,000 = 100,052 B, plus a memstore-ts vlong (1–9 B), no
> tags; a block closes once ≥ BLOCKSIZE is written (`HFileWriterImpl.java:362-377`). BLOCKSIZE 1 MiB → 11 cells per block,
> N = ceil(10,000 / 11) = **910** data blocks: 909 full blocks of `heapSize` ≈ 1.10 MB (> 1,048,576, so rejected at A and B) and
> one tail block of 1 cell (≈ 0.10 MB, admitted at every knob). BLOCKSIZE 16 MiB → 168 cells per block, N16 = ceil(10,000 / 168)
> = **60**: 59 full blocks of ≈ 16.81 MB (> 16,777,216, rejected at the default) and a tail block of 88 cells (≈ 8.8 MB,
> **admitted**; the filed "≈ 62 blocks" assumed no tail). N and N16 are read from the HFile trailers after the load
> (`dataIndexCount`, single-level index) and the bands use them; 910 and 60 are the expected values (validity).
> *Retained copies counted from source.* Without a combined cache the RegionServer reads a block to be cached into one heap
> buffer, and the cached block wraps that same buffer (A3; `CacheConfig.shouldCacheBlockOnRead`, `:284-295`): one byte array
> per cached block, counted by `heapSize()`. Not counted: `BlockCacheKey` + Caffeine node ≈ 150 B per entry (≈ 0.14 MB at
> N = 910). A rejected block is garbage after its RPC; the scanner is closed before every reading; read-only arms (memstore
> unchanged). hbase:meta / namespace blocks read by each new PE client are cached too (a few 64-KB blocks, present at S0).
> *Allowances:* the filed bands stand and cover JVM drift (≤ 18 MB seen in earlier HBase cases): A/B/E heap < 100 MB against an
> expected ≈ 0.1–8.8 MB; C/D [0.9, 1.2] GB against an expected ≈ 1.00 GB; the histogram is object bytes, not G1 regions
> (a 1.1-MB block is a humongous object in a 2-MB region; region occupancy is recorded only). GB here = 10^9 B. *Bands*
> (`analyze.py cluster`, kinds as A3; ΔF = JMX `blockCacheFailedInsertionCount` difference, size/count = `blockCacheSize` /
> `blockCacheCount`; heap L0/L1 = class-histogram Total at S0/S1, A5):
> - Validity per arm [V]: rs-status shows `TinyLfuBlockCache` and no other cache class; the `Allocating BlockCache` line; the
>   knob in the RegionServer's `/conf` equals the arm's value (absent for unset); JMX heap max 4,294,967,296 and ≥ 5 regions;
>   every PE scan finished 10,000 rows; the table has one HFile, unchanged before and after the arm; L0, L1, L2 present.
>   Load [V]: TLFU and TLFU16 single-level index, 10,000 cells in each of the three tables.
> - Control scan with `cacheBlocks=false` (every arm, A5) [C]: size grows < 20 MB and ΔF = 0.
> - **A, B:** size(S1) < 20 MB [B] (S1 − S0 ≥ 0.5 GB is [R]); count(S1) < 50 [B]; ΔF(S1 − S0) ∈ [N − 1, N + 9] and
>   ΔF(S2 − S0) ∈ [2(N − 1), 2(N − 1) + 20] [B] (the +9/+20 allow a block re-read when the scanner switches from pread to stream,
>   `hbase.storescanner.pread.max.bytes`); L1 − L0 < 100 MB [B] (≥ 0.5 GB is [R]: "JMX cache flat but live heap grows").
> - **C, D:** size(S1) ∈ [0.95, 1.15] GB [B]; count(S1) ∈ [N, N + 50] [B]; ΔF(S1 − S0) = ΔF(S2 − S0) = 0 [B];
>   L1 − L0 ∈ [0.9, 1.2] GB [B].
> - **E:** size(S1) < 20 MB [B] (S1 − S0 ≥ 0.5 GB is [R]); count(S1) < 20 [B]; ΔF(S1 − S0) ∈ [N16 − 1, N16 + 4],
>   ΔF(S2 − S0) ∈ [2(N16 − 1), 2(N16 − 1) + 10] [B]; L1 − L0 < 100 MB [B] (≥ 0.5 GB is [R]).
> - **SB** (B3h control 3, A5) [C]: size(S1) ∈ [0.95, 1.15] GB and ΔF(S1 − S0) = 0.
> - Recorded only (not needed by the claim): the second-scan hit ratio (filed ≈ 0 % / ≥ 95 %), the WARN lines and their text,
>   evictions, L2, G1 region occupancy, the 1-s samples.

> **A5 (stage-4 audit, 2026-12-08) — cluster workload and procedure (replaces B3c's load commands and B3e steps 3–6; the
> knob values, data volume and scans of B3b/B3c are unchanged).**
> - **Load once, three tables** (`cluster-run.sh load`, knob unset): `hbase pe --nomapred --table=<T> --rows=10000
>   --valueSize=100000 --blockSize=<B> --compress=NONE --blockEncoding=NONE
>   --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy sequentialWrite 1` for TLFU (B = 1048576),
>   TLFU16 (B = 16777216, run E) and TLFU64 (B = 65536, B3h control 3; each 100-KB cell is its own block). The split policy keeps
>   one region per table (the default policy splits the first region at 256 MiB, orders 5–6). Each table: `flush`,
>   `major_compact`, wait for `compaction_state` NONE and one HFile; then the trailers (`hbase hfile -m`) are recorded.
> - **Arms**, in order: A (TLFU, 524288), B (TLFU, 1048576), C (TLFU, 4194304), D (TLFU, unset), E (TLFU16, unset),
>   SB (TLFU64, 524288). Every arm is a full restart (ZooKeeper, master, RegionServer) with
>   `hbase.regionserver.compaction.enabled=false`, so the HFiles do not change during the reads. Per arm: wait for ≥ 5 regions;
>   record the RS command line, the `Allocating BlockCache` line, the cache class from `/rs-status` (`curl -sL`, a 302
>   redirect), the knob from `/conf`; reading `start`; a 1-s JMX sampler (recorded); **control scan** `pe --table=<T>
>   --rows=10000 --caching=10 --cacheBlocks=false scan 1` (B3h control 2 in every arm; it also warms the RegionServer and the
>   client path before the baseline, orders 2/7); idle 30 s (JMX values are cached up to 10 s); **S0** and heap **L0**; scan 1
>   (`pe --table=<T> --rows=10000 --caching=10 scan 1`); idle 30 s; **S1** and heap **L1**; scan 2; idle 30 s; **S2** and heap
>   **L2**; WARN lines and ERROR count from the RS log; stop; check no JVM or port is left.
> - **Heap reading** (replaces `GC.heap_info` and `jmap -histo:live | head`): JDK-8 `jcmd <rs pid> GC.run` twice, then
>   `jcmd <rs pid> GC.class_histogram` (live, full GC), its `Total` line kept; at S1 two histograms 5 s apart and the lower
>   Total is L1 (B3h control 5).
> - Run E's table is loaded with the others (not inside E), and B3h control 2 is the per-arm control scan rather than a
>   separate run. Cleanup per B4 at the end; the run folder is trimmed to logs and small readings.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| A, B flat (cache < 20 MB, heap Δ < 100 MB, failed ≈ blocks read); C, D ≈ 1 GB in cache and in heap | Claim supported: the knob decides whether blocks are retained, and live heap follows |
| A or B: cache size / live heap grows ≈ 1 GB | Claim refuted: blocks above the limit are retained |
| A or B: JMX cache flat but live heap grows ≈ 1 GB | Cache check works but heap is held elsewhere (A4); the knob does not govern the actual resource — record as refuted at cluster level |
| C, D also flat | Not confirmed: reads did not cache (cacheBlocks, wrong policy, BucketCache present); check `hfile.block.cache.policy` in the RS log line "Allocating BlockCache" and the RS UI block-cache tab |
| E flat while D fills | Confirms A3 item 5 (default rejects every full block of a 16 MB-BLOCKSIZE family) |
| C fills but then stays ≈ 1.6 GB with evictions | Total cap binding (data > L1); reduce rows — not about this knob |

**B3h. Controls.**
1. **Positive control (cache can fill on this workload):** run C itself — same data, same scans; it
   must move cache size and heap by ≈ 1 GB, otherwise A/B "flat" means nothing.
2. **Caching disabled control:** knob C with the scan run as `--cacheBlocks=false` → cache flat; shows
   the growth in C comes from the block cache, not from scanner buffers.
3. **Small-block control:** a table with default `BLOCKSIZE` 64 KB loaded the same way, knob A →
   cache fills ≈ 1 GB; shows knob A does not disable the cache in general, only blocks above it.
4. **Same data, restart per value:** every knob value starts with an empty cache and the same single
   HFile; the policy is confirmed from the RegionServer log (`Allocating BlockCache size=...`) and the RS
   UI `/rs-status` block-cache section showing `TinyLfuBlockCache`.
5. **GC noise:** compare live heap only after `GC.run`; repeat S1 twice and use the minimum.

**B4. Risks and cleanup.** Disk: ≈ 4–5 GB under `$W` (two tables in run E add ≈ 1 GB); all of
`hbase.rootdir`, `hbase.wal.dir`, `hbase.tmp.dir`, ZK data and logs under `$W` on local disk, nothing on
shared storage; the shared source tree is never built in (B2a copies it). Memory: RS 4 GB + master 1 GB +
ZK 1 GB + PE client ≤ 1 GB. Ports: 2181, 16000/16010, 16020/16030 must be free (check with
`ss -ltn`). Cleanup after each run: `$HBASE_HOME/bin/stop-hbase.sh` (stops the HBase-managed ZK too),
then `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `PerformanceEvaluation`, surefire
JVM; kill any left by pid. At the end `rm -rf $W/hbase-root $W/hbase-wal $W/tmp $W/zk $W/logs $W/pids`
and the unit-test `target/test-data`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileWriterImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFile.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheConfig.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheStats.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/client/ClientSideRegionScanner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestTinyLfuBlockCache.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestHFile.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- hbase-client/src/main/java/org/apache/hadoop/hbase/client/ColumnFamilyDescriptorBuilder.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/resources/hbase-default.xml
- conf/hbase-env.sh
- bin/hbase
- pom.xml

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (node `pc75`):** results in
[`../../../stage4-runtime-verification/jingsong/results/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md).
Audit amendments A1–A5 (dated above), frozen sha256 `ce85bf2e3f051cb0e7792f17e877a9a37d349f5faa1222fb1fa4d0b1ff0a3e87`
before any reading. **Unit: Confirmed — caps** (55/55 bands: at L = 512 KiB and 1 MiB none of the 18 real 1,100,992-B data
blocks was cached, 18 failed inserts, cache 200,480 B = the tail block, live heap +0.20 MB; at 4 MiB and the default all 19 cached,
20,018,336 B, live heap +20.02 MB; boundary item of `heapSize` = L admitted, L + 8 rejected). **Cluster: Confirmed — caps**
(38/38: knob 512 KiB / 1 MiB → `blockCacheSize` 0.11 MB, 910 failed insertions per 1-GB scan (909 blocks of 1,101,248 B + one
re-read at the pread→stream switch), post-GC heap +0.4 MB; 4 MiB / default → 1.001 GB cached, 0 failed, heap +1.001 GB; default
knob with BLOCKSIZE 16 MiB → 60 rejections per scan, only the 8.8-MB tail block cached; 64-KiB-block control at 512 KiB filled
1.005 GB). Effect: **caps**. Outcome class: **true positive**.
Corrections recorded in A4 (not a claim change): run E's file has 60 blocks, the last one (88 cells, ≈ 8.8 MB) under the
default and admitted (the filed "≈ 62 blocks" assumed no tail); the second-scan hit ratio and WARN counts are recorded, not
banded. Confirmed at runtime: the WARN at `TinyLfuBlockCache.java:192` prints `DEFAULT_MAX_BLOCK_SIZE` whatever the knob
("… is 1,101,248 which is larger than 16,777,216" at knob 524,288). Left for stage 3: B2a/B3a build commands (`mvn install`,
full build, `start-hbase.sh`) and the "≈" values of B2f/B3f (replaced by A1, A3, A4 here).
