# hbase.lru.max.block.size — verification solution  <!-- file: cases/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target: [`LruBlockCache.java:300`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L300). It is not an if statement: it is `this.maxBlockSize = maxBlockSize;` in the constructor `LruBlockCache(...)` (L296-299). The if statement that uses this field, and the main enforcement point used for this case, is [`LruBlockCache.java:396`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L396) `if (buf.heapSize() > maxBlockSize)` in `cacheBlock(BlockCacheKey, Cacheable, boolean)`. (The if statement right after the target line, L301-307, checks that the single/multi/memory bucket factors are non-negative and sum to 1. That is a consistency check on fractions of `maxSize` and caps nothing; see A3.) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: `hbase.lru.max.block.size` caps the heap size of any single block that the on-heap LRU block cache keeps. A block whose `heapSize()` is above it is refused at L396 before any on-heap copy is made, so that block's bytes are freed once the read finishes and never count toward the cache's resident heap. The key is a per-entry cap. The total cache size is capped by `hfile.block.cache.size`. |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag,
> `[`File.java:123`](https://github.com/apache/hbase/blob/rel/2.6.7/<full path under the repository root>#L123)`
> (a range is `#L123-L130`). Check that the line number is the line you mean. Other citations may
> stay plain `file:line`.

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.lru.max.block.size` (exact key, no placeholder).
- Kind: configuration key.
- First declared: [`LruBlockCache.java:147`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L147), `private static final String LRU_MAX_BLOCK_SIZE = "hbase.lru.max.block.size";`. Its default is on the next line: `DEFAULT_MAX_BLOCK_SIZE = 16L * 1024L * 1024L` (L148).
- `hbase-default.xml` has no entry for this key (grep finds none in `hbase-common/src/main/resources/hbase-default.xml` or in the reference guide sources), so the Java constant is the only default: **16 MiB = 16,777,216 bytes**.
- Unit: bytes. It is compared with `Cacheable.heapSize()`, the estimated heap footprint of the block. That is the buffer capacity plus object overhead (`HFileBlock.heapSize()`, HFileBlock.java:719-727), not the on-disk size.
- How it is read: `conf.getLong(LRU_MAX_BLOCK_SIZE, DEFAULT_MAX_BLOCK_SIZE)` in the `Configuration` constructor (LruBlockCache.java:275). That constructor passes it to the full constructor, which stores it in the final field `maxBlockSize` (L164, assigned at L300, the target line). The no-`Configuration` constructors (L249-254) always pass 16 MiB.
- How to set it: `hbase-site.xml` on the RegionServer. A `-D` option in `HBASE_REGIONSERVER_OPTS` would not work, because `Configuration` does not read JVM system properties.
- Restart needed: **yes, a RegionServer restart.** The field is `final`. `LruBlockCache` does not override `BlockCache.onConfigurationChange` (BlockCache.java:276-278 is a no-op default; there is no override in LruBlockCache.java). So `update_config` / `update_all_config` have no effect on it.
- Which process reads it: the RegionServer (`HRegionServer` → `BlockCacheFactory.createBlockCache` at HRegionServer.java:696 → `createFirstLevelCache` → `new LruBlockCache(cacheSize, blockSize, true, c)`, BlockCacheFactory.java:147-148), when `hfile.block.cache.policy` is `LRU` (the default, BlockCacheFactory.java:50-51) or `IndexOnlyLRU` (a subclass, L149-150).
- The same key with the same default is read separately by `LruAdaptiveBlockCache` (LruAdaptiveBlockCache.java:196, 341, check at 505). `TinyLfuBlockCache` uses its own key `hbase.tinylfu.max.block.size` (TinyLfuBlockCache.java:58).
- Related limits, not this constraint: the cache's total `maxSize` comes from `hfile.block.cache.size` (default 0.4 of max heap, `hbase-default.xml` L1015) or `hfile.block.cache.memory.size`, through `MemorySizeUtil.getOnHeapCacheSize` (MemorySizeUtil.java:304-329).

**A2. What it caps.**
- Resource: RegionServer **JVM heap** held by the L1 (on-heap) block cache.
- Quantity compared: `buf.heapSize()` of the block offered to `cacheBlock`, against `maxBlockSize`. A block that passes is stored as an `LruCachedBlock` and counted in `size` with `cb.heapSize()`, which is `buf.heapSize()` plus about 200-300 bytes of per-entry overhead (`updateSizeMetrics`, L488-489; `LruCachedBlock.PER_BLOCK_OVERHEAD`, LruCachedBlock.java:35-37).
- Net effect: no cached entry in this cache can hold more than about `maxBlockSize` bytes of block heap. A block above that size is never retained, so its bytes are released after the read.
- What it does not cap: the cache's total size, which is `maxSize` with the acceptable/hard-limit factors.

**A3. Mechanism.**
1. Construction: `hbase.lru.max.block.size` is read at L275 and stored at L300 (the given target).
2. Read path: on a block-cache miss, `HFileReaderImpl.readBlock` loads the block from the filesystem (HFileReaderImpl.java:1417-1418).
   - When the cache is not a `CombinedBlockCache` and caching is requested, the read buffer is allocated **on heap** (`shouldUseHeap`, HFileReaderImpl.java:1312-1329).
   - If `cacheBlock && cacheOnRead` (CF `BLOCKCACHE=true`, Scan/Get `cacheBlocks=true`), it calls `cache.cacheBlock(...)` (HFileReaderImpl.java:1448-1456). The 4-argument default goes to the 3-argument method (BlockCache.java:51-54).
3. **The check:** [`LruBlockCache.java:396`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java#L396) `if (buf.heapSize() > maxBlockSize)`.
   - **true (too large):** `stats.failInsert()` is incremented (CacheStats.java:294-296). Every 50th failure logs a WARN, `Trying to cache too large a block <hfile> @ <offset> is <n> which is larger than <max>` (L400-404). Then it `return`s. No `LruCachedBlock` is created, `size` is unchanged, and no heap copy is made (`asReferencedHeapBlock` at L428 is not reached). The reader still returns the block to the caller. When the RPC/scanner releases it, the buffer is garbage (or goes back to the allocator).
   - **false:** the block goes on to the duplicate check (L408-411), then to the hard-capacity check `currentSize >= hardCapacityLimitFactor * acceptableSize()` (L412-427, rejection also counted by `failInsert`). Then it is cloned or retained onto the heap (L428, L364-381), added to `size` (L431), put into the map (L432), and eviction is triggered if `newSize > acceptableSize()` (L445-447).
4. Equality passes: a block with `heapSize() == maxBlockSize` is cached (strict `>`).
5. Overshoot and bypass:
   - The hard-limit check looks at the size *before* the insert. One accepted block can push `size` above the hard limit by up to its own size, and that size is bounded by `maxBlockSize`. So `maxBlockSize` also bounds the per-insert overshoot of the total cap (times the number of concurrent inserters).
   - The block read itself always allocates the full block on heap (step 2) whether or not it is cached. That transient allocation is outside this constraint.
   - `CombinedBlockCache.cacheBlock` (CombinedBlockCache.java:71-79) sends only meta blocks (index/bloom) to the LRU L1. With a BucketCache configured, data blocks never reach L396; this key then governs only index/bloom blocks.
   - In-memory or `hbase.lru.rs.inmemoryforcemode` blocks go through the same L396 check.
6. When blocks this large occur:
   - Data blocks close when written bytes reach the CF `BLOCKSIZE` (HFileWriterImpl.java:362-377). The check comes before the next cell is appended, so a block holds `[BLOCKSIZE, BLOCKSIZE + one cell)`.
   - `BLOCKSIZE` is limited to 1 KiB..16 MiB by `TableDescriptorChecker` (TableDescriptorChecker.java:176-179).
   - So with defaults (64 KiB blocks) L396 rejects almost nothing. Blocks above 16 MiB need a large `BLOCKSIZE` plus large cells. A smaller `hbase.lru.max.block.size` rejects ordinary blocks.
7. The adjacent if at L301-307 throws `IllegalArgumentException` unless the single/multi/memory factors are non-negative and sum to 1. That validates a split of `maxSize` and has no memory/disk cap of its own. It was not chosen as the constraint because the given line assigns `maxBlockSize`.

**A4. Other consumers.** Heap in the same RegionServer outside this constraint:
- The total LRU cache, bounded by `hfile.block.cache.size` × heap and the acceptable (0.99), min (0.95) and hard-limit (1.2) factors.
- Memstores (`hbase.regionserver.global.memstore.size`) and the MSLAB chunk pool.
- Transient read buffers for blocks that are not cached (step 2 above).
- RPC call queue and response buffers, scanner results.
- The off-heap `ByteBuffAllocator` reservoir.
- A BucketCache, if configured (its own cap; data blocks bypass L396).
- The `LruBlockCache` structure overhead (`calculateOverhead`, L1056-1061; counted in `size` from the start, L326-327).

**A5. Evidence beyond the source.**
- HBASE-14793 "Allow limiting size of block into L1 block cache" (fix versions 0.98.17, 1.2.0, 1.3.0, 2.0.0). It introduced the 16 MB default and `hbase.lru.max.block.size` because "G1GC does really badly with long lived large objects": https://issues.apache.org/jira/browse/HBASE-14793
- HBASE-16287 (hard-capacity-limit factor, the L412-427 check): https://issues.apache.org/jira/browse/HBASE-16287
- HBASE-19153 (the "too big blocks" logging logic, resolved "Not A Bug"): https://issues.apache.org/jira/browse/HBASE-19153
- Existing unit test `TestLruBlockCache#testMaxBlockSize` (hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruBlockCache.java:604-636). It uses `maxBlockSize=1024` and shows that 10 blocks of 1029 bytes are not cached, 15 blocks of 600 bytes are, and `getFailedInserts()==10`. That test uses synthetic `CachedItem`s and the full constructor, not the configuration key.

## B. Verification solution

**B1. Claim under test.**
- With the on-heap LRU block cache (`hfile.block.cache.policy=LRU`, no BucketCache), a block whose `heapSize()` exceeds `hbase.lru.max.block.size` is never held by the cache.
- Hence the cache's resident heap (`blockCacheSize`, and live heap after full GC) does not grow by such blocks, while blocks at or below the value are cached normally.
- Lowering the value below the workload's block heap size cuts the retained cache heap for that workload to about zero. Raising it above restores it.
- The claim is wrong if a block with `heapSize() > hbase.lru.max.block.size` appears in the cache, or if cache size / live heap grow by about the scanned data size while the value is below the block heap size.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk first; never build in the shared copy: `rsync -a ~/hbase-2.6.7/ $RUN/src/`, with `RUN` a local-disk directory such as `/mydata/<run>/`.
- Build: `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file (in the copy only): `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruMaxBlockSizeCap.java`.
  - JUnit 5, like `TestLruBlockCache`: `@Tag(IOTests.TAG) @Tag(SmallTests.TAG)`, `org.junit.jupiter.api.Test`.
- Run: `mvn -pl hbase-server test -Dtest=TestLruMaxBlockSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false`. Default surefire JVM options are enough (largest test footprint is about 200 MiB of byte arrays). If the fork heap is smaller, add `-Dsurefire.Xmx=2g` (or `-DargLine=-Xmx2g`).

**B2b. Knobs.**
- `hbase.lru.max.block.size`, set in a fresh `Configuration conf = HBaseConfiguration.create()` with `conf.setLong("hbase.lru.max.block.size", K)`. The cache is built with `new LruBlockCache(256L<<20, 64*1024, false, conf)`, the `Configuration` constructor L262-276, so the key-reading path at L275 is exercised.
- Values of K:
  - **unset** (default, 16,777,216);
  - **1,048,576** (1 MiB);
  - **4,194,304** (4 MiB);
  - **67,108,864** (64 MiB, positive control: cap lifted above every test block).
- These values sit between the payload sizes below, so each moves the accept/reject boundary.
- Eviction thread off (`false`), so evictions only happen inline and are counted.

**B2c. Workload.**
- For each K, a fresh cache. Insert 2 blocks each of payload size P ∈ {512 KiB, 2 MiB, 4 MiB − 4096, 4 MiB + 4096, 8 MiB, 15 MiB, 17 MiB, 32 MiB}: 16 blocks, distinct keys `BlockCacheKey("f"+P, i)`.
- Each block is a real `HFileBlock`, built as in `TestLruBlockCache.testMultiThreadGetAndEvictBlockInternal` (TestLruBlockCache.java ~L943-948):

  ```java
  byte[] arr = new byte[HConstants.HFILEBLOCK_HEADER_SIZE + P];
  HFileBlock b = new HFileBlock(BlockType.DATA, P, P, -1,
      ByteBuff.wrap(ByteBuffer.wrap(arr)), HFileBlock.FILL_HEADER, -1, 52, -1,
      new HFileContextBuilder().build(), ByteBuffAllocator.HEAP);
  ```

- Sum of all payloads ≈ 2 × 82.5 MiB = 165 MiB. That is below `acceptableSize = floor(256 MiB × 0.99) ≈ 253.4 MiB`, so neither eviction nor the hard-limit check (≈ 304 MiB) interferes. Only L396 decides.
- Part 2, overshoot bound:
  - Cache `maxSize = 8 MiB`, K unset (16 MiB), eviction thread off.
  - Insert one 12 MiB block into the empty cache, then repeat with K = 4 MiB.
  - Shows that K also bounds how far one insert can push `size` past the hard limit (8 × 0.99 × 1.2 ≈ 9.5 MiB).

**B2d. Observables and instruments.** For each insert, recorded in the test and printed as a CSV line `K,P,heapSize,accepted,sizeBefore,sizeAfter,failedInserts,blockCount,evictedCount`:
- `h = b.heapSize()` (the operand);
- `cache.getCurrentSize()` before and after;
- `cache.getStats().getFailedInserts()`;
- `cache.getBlockCount()`;
- `cache.getStats().getEvictedCount()`;
- whether `cache.getBlock(key,false,false,false) != null`. Release the returned block with `.release()` to keep refCnt sane.

After all inserts:
- `max(cb.getSize())` over `cache.iterator()` (CachedBlock size = buffer heapSize, L1100-1102);
- `cache.getCurrentSize() - cache.getOverhead()`.

What is not observed: real JVM heap. This tier checks the mechanism and the operand only. Heap is measured in B3.

**B2e. Procedure.**
1. `rsync -a ~/hbase-2.6.7/ $RUN/src/` and write the test file (B2c/B2d) into the copy.
2. `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0 2>&1 | tee $RUN/build-unit.log`.
3. `mvn -pl hbase-server test -Dtest=TestLruMaxBlockSizeCap -Dhadoop.profile=3.0 2>&1 | tee $RUN/unit.log`.
4. Collect the CSV lines from `hbase-server/target/surefire-reports/*TestLruMaxBlockSizeCap-output.txt`.
5. Also add assertions encoding B2f, so the run fails on a contradiction:
   - `accepted == (h <= K)`;
   - `sizeAfter - sizeBefore == (accepted ? h + keyOverhead : 0)`, with `keyOverhead` in [100, 500] bytes;
   - `failedInserts == count(h > K)`.
6. `cd $RUN/src && mvn -pl hbase-server clean` afterwards, or `rm -rf $RUN/src`, if disk is tight.

**B2f. Predictions.** Each `h` is P + 33 (header) + a few hundred bytes of overhead, so h > P and h < P + 1 KiB.

| K | Accepted payloads (2 blocks each) | Accepted blocks | `failedInserts` | Retained size − overhead | Largest retained entry |
|---|---|---|---|---|---|
| 1 MiB | 512 KiB | 2 | 14 | ≈ 1.0 MiB | ≈ 512 KiB |
| 4 MiB | 512 KiB, 2 MiB, 4 MiB − 4096 (h ≈ 4,190,550 < 4,194,304) | 6 | 10 | ≈ 13 MiB | ≈ 4 MiB − 4 KiB |
| unset (16 MiB) | 512 KiB, 2 MiB, 4 MiB ± 4 KiB, 8 MiB, 15 MiB | 12 | 4 (17 MiB, 32 MiB) | ≈ 2 × 33.5 = 67 MiB | ≈ 15 MiB |
| 64 MiB (control) | all | 16 | 0 | ≈ 165 MiB | ≈ 32 MiB |

- In every row the largest retained entry is ≤ K, and `evictedCount == 0`.
- Part 2:
  - K = 16 MiB: the 12 MiB block is accepted. `sizeAfter` ≈ 12 MiB is above the 9.5 MiB hard limit. Inline eviction then evicts it, so `evictedCount` +1 and `failedInserts` 0.
  - K = 4 MiB: it is rejected, so `failedInserts` +1, `sizeAfter == sizeBefore`, `evictedCount` 0.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Accepted set exactly `{h ≤ K}` for every K, size deltas 0 for rejected blocks, largest entry ≤ K | Claim supported at the mechanism level |
| Any block with `h > K` retrievable via `getBlock`, or `size` grows on its insert | Claim wrong: the key does not gate admission |
| Unset-K row behaves as if K ≠ 16 MiB (for example 17 MiB blocks accepted) | Default is not 16 MiB at runtime; A1 wrong |
| Changing K via `conf` changes nothing, but the full constructor with K does | Key not read on this path (L275); A1 wrong |
| 64 MiB control accepts nothing large | Test harness broken (blocks not admitted for another reason), not a confirmation |
| Rejections show up but `failedInserts` stays 0 | Counters wrong; use `getBlock` results as truth |
| Part 2: 12 MiB block accepted under K = 4 MiB | Claim wrong |

**B2h. Controls.**
- Total payload is well under the acceptable size, so eviction and the hard limit are ruled out as causes of rejection. `evictedCount` must stay 0 in part 1.
- The 64 MiB row shows that large blocks are admitted when only the key changes.
- Payloads just under and just over 4 MiB bracket the boundary, so a rounding or unit mismatch (for example on-disk size vs heap size) would show up as a misplaced boundary.
- Fresh cache per K. Distinct keys, so the duplicate-block path (L408-411) is never taken.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 8 GiB RAM, ≥ 10 GiB free local disk under `$RUN` (for example `/mydata/<run>`), JDK 8 (or 11).
- Build from a local copy: `rsync -a ~/hbase-2.6.7/ $RUN/src/`, then `cd $RUN/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`.
- `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN && ln -s $RUN/hbase-2.6.7 $RUN/hbase`.
- Pseudo-distributed on the local filesystem, three JVMs: HQuorumPeer (ZooKeeper, managed), HMaster, HRegionServer. This keeps the RegionServer heap separate for measurement.
- `$RUN/hbase/conf/hbase-env.sh` (append):

  ```
  export JAVA_HOME=<jdk8 home>
  export HBASE_HEAPSIZE=1g
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms1g -Xmx1g -XX:+UseG1GC"
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  ```

- `$RUN/hbase/conf/hbase-site.xml`:

  | key | value |
  |---|---|
  | `hbase.cluster.distributed` | `true` |
  | `hbase.rootdir` | `file://$RUN/data/hbase` (literal expanded path) |
  | `hbase.tmp.dir` | `$RUN/data/tmp` |
  | `hbase.zookeeper.property.dataDir` | `$RUN/data/zk` |
  | `hbase.unsafe.stream.capability.enforce` | `false` (local FS has no hflush/hsync capability) |
  | `hbase.wal.provider` | `filesystem` (asyncfs needs HDFS) |
  | `hfile.block.cache.size` | `0.4` (explicit; default) |
  | `hfile.block.cache.policy` | `LRU` (explicit; default) |
  | `hbase.hregion.majorcompaction` | `0` (no periodic major compaction during runs) |
  | `hbase.lru.max.block.size` | the knob (B3b); omit for the default run |

- Do not set `hbase.bucketcache.ioengine`. Without it there is no BucketCache, so data blocks go to the LRU (A3 step 5).
- Data and logs total under 1 GiB.

**B3b. Knobs.** `hbase.lru.max.block.size` in `hbase-site.xml`. Each change needs a full stop/start (A1). The restart also empties the cache, so each run starts cold. Values:
- **R1:** `4194304` (= CF `BLOCKSIZE`). Every full data block has heapSize ≥ 4 MiB + header + overhead > K, so it is rejected. Only the shorter tail block passes.
- **R2:** `4718592` (4.5 MiB). Above every block's heapSize (< 4 MiB + one 100 KiB cell + ~1 KiB), so all are accepted.
- **R3:** unset (default 16 MiB). All accepted. Baseline default behaviour.
- **PC (positive control for the instruments, a known binding cap):** `hbase.lru.max.block.size` unset and `hfile.block.cache.size=0.1`. Cache ≈ 102 MiB, smaller than the ~200 MiB scanned, so the total cap must bind.

**B3c. Workload.**
1. Table: `create 't_mbs', {NAME => 'f', BLOCKSIZE => '4194304', COMPRESSION => 'NONE', DATA_BLOCK_ENCODING => 'NONE', BLOOMFILTER => 'NONE', BLOCKCACHE => 'true'}`. One region; pre-split is not needed.
2. Load once (run before R1, data persists across restarts), in `hbase shell`:

   ```ruby
   v = 'x' * 102400; (0...2000).each { |i| put 't_mbs', format('r%05d', i), 'f:q', v }
   flush 't_mbs'
   major_compact 't_mbs'
   ```

   Then poll `compaction_state 't_mbs'` until `NONE`.
3. Size arithmetic:
   - 2000 × (102,400 B value + ~40 B key) ≈ 195.4 MiB of cells.
   - Each data block holds ≥ 4,194,304 B and < 4,194,304 + 102,440 B (HFileWriterImpl.java:362-377), so 41 rows ≈ 4.20 MB per block.
   - That gives ≈ 48 full blocks of heapSize ≈ 4.0–4.1 MiB plus one tail block (< 4 MiB).
   - Total ≈ 196–200 MiB, below the RS cache's acceptable size (0.99 × 0.4 × ~1024 MiB ≈ 405 MiB), so the total cap does not bind in R1–R3.
   - Confirm the block layout once with `$RUN/hbase/bin/hbase hfile -m -h -f <path of the single HFile under $RUN/data/hbase/data/default/t_mbs/*/f/>`. It prints the per-block headers (`onDiskSizeWithoutHeader`) and the trailer `dataIndexCount`.
4. Read workload, per run, twice: `scan 't_mbs', {CACHE_BLOCKS => true, FILTER => "KeyOnlyFilter()"}`.
   - `CACHE_BLOCKS` defaults to true in the shell (hbase-shell/src/main/ruby/hbase/table.rb:517-518).
   - `KeyOnlyFilter` keeps the RPC payload small while every data block is still read.
   - Duration about 1 minute per run.

**B3d. Observables and instruments.** RegionServer pid: `RS=$(jps | awk '/HRegionServer/{print $1}')`.
- Cache metrics, from `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`:
  - `blockCacheSize` (= `LruBlockCache.getCurrentSize()`, MetricsRegionServerWrapperImpl.java:267-268);
  - `blockCacheCount`, `blockCacheDataBlockCount`, `blockCacheFailedInsertionCount`;
  - `blockCacheMissCount`, `blockCacheHitCount`, `blockCacheEvictionCount`;
  - `blockCacheFreeSize`.

  Metric names: MetricsRegionServerSource.java:321-357. The wrapper refreshes periodically (`hbase.regionserver.metrics.period`, default 5 s), so wait 10 s before each sample.
- Actual heap retained:
  - `jmap -histo:live $RS | head -12`: forces a full GC and reports live bytes per class. Record the `[B` (byte[]) row and the `Total` line.
  - Also `jcmd $RS GC.run; sleep 2; jstat -gc $RS`: record `OU` (old gen used) + `EU`.
  - Each sample is taken after a forced full GC, so only retained objects count.
- Log: `grep -c "Trying to cache too large a block" $RUN/logs/hbase-*-regionserver-*.log` (logged once per 50 rejections, L400).
- Sampling points per run: S0 after start + region online (baseline), S1 after scan 1, S2 after scan 2.
- Not directly observable: which individual block was rejected (only counts), and the transient allocation of rejected blocks during the scan (freed before the sample).

**B3e. Procedure.**
1. Build and unpack (B3a). Write `hbase-env.sh` and `hbase-site.xml` without the knob. `mkdir -p $RUN/{data,logs,pids}`.
2. `$RUN/hbase/bin/start-hbase.sh`. Wait until `echo status | $RUN/hbase/bin/hbase shell -n` shows 1 live server. Create and load the table (B3c steps 1-2). Record the HFile layout (B3c step 3).
3. `$RUN/hbase/bin/stop-hbase.sh`. Check `jps` shows no HMaster/HRegionServer/HQuorumPeer (if one is left, `hbase-daemon.sh stop <role>`).
4. For each run in R1, R2, R3, PC:
   1. Set the knob(s) in `hbase-site.xml` (remove the key for R3/PC; set `hfile.block.cache.size=0.1` only for PC, back to 0.4 afterwards).
   2. `start-hbase.sh`. Wait for `t_mbs` to be online (`is_enabled 't_mbs'`, then a 1-row `get` that does not touch every block). Wait 30 s.
   3. Check the RS log line `Allocating BlockCache size=` (BlockCacheFactory.java:145) to confirm the cache size.
   4. Sample S0 (jmx, `jmap -histo:live`, `jstat`).
   5. Scan 1, wait 10 s, sample S1. Scan 2, wait 10 s, sample S2.
   6. Copy the RS log excerpt to `$RUN/results/<run>/`. `stop-hbase.sh`, then check with `jps`.
5. Tabulate Δ = S1 − S0 and S2 − S0 for `blockCacheSize`, `blockCacheDataBlockCount`, `blockCacheFailedInsertionCount`, `blockCacheHitCount`, `[B` live bytes and old-gen used.

**B3f. Predictions.** Let N ≈ 48 (full blocks, from the `hbase hfile` output) and D ≈ 196–200 MiB (total data block heap).

| Run | Δ`blockCacheSize` (S1, S2) | Δ`blockCacheDataBlockCount` | Δ`FailedInsertionCount` S1 / S2 | Δ hits on scan 2 | Δ live `[B` (S2) |
|---|---|---|---|---|---|
| R1 (K = 4 MiB) | ≤ 4.2 MiB (tail block + index) | ≤ 1 (+ index) | ≈ N / ≈ 2N; ≥ 1 WARN line after the 50th failure | ≈ 1 (tail only); misses ≈ N | < 30 MiB |
| R2 (K = 4.5 MiB) | ≈ D (190–205 MiB) at both S1 and S2 | ≈ N + 1 | 0 / 0 | ≈ N + 1 | ≈ D ± 15% |
| R3 (default) | same as R2 | same as R2 | same as R2 | same as R2 | same as R2 |
| PC (0.1 heap cache) | ≤ hard limit ≈ 1.2 × 0.99 × ~102 MiB ≈ 121 MiB, typically ≈ 97–101 MiB after eviction | < N | rejections only if the hard limit is hit | partial (scan resistance) | ≈ 100–120 MiB |

In addition:
- `blockCacheEvictionCount` > 0 in PC.
- The R1 vs R2 difference in Δ live `[B` should be ≥ 150 MiB.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| R1 cache and live heap stay near baseline with failed insertions ≈ N per scan, while R2/R3 grow by ≈ D | Claim confirmed: the key caps which blocks occupy heap, and lowering it removes their retained heap |
| R1 `blockCacheSize` or live `[B` grows by ≈ D (≥ 150 MiB) | Claim wrong: blocks larger than K are retained |
| R2 behaves like R1 (no growth, failed insertions ≈ N) | Either the block heapSize is above 4.5 MiB (check the `hbase hfile -h` sizes; B3c arithmetic wrong) or the comparison is on a different quantity. Not a confirmation until resolved |
| R3 does not grow | Caching is not happening at all (CF `BLOCKCACHE`, scan cacheBlocks, BucketCache accidentally configured). Experiment invalid |
| PC plateaus near ~100 MiB with evictions > 0 | Instruments see a binding cap. Without this, a flat R1 is not interpretable |
| `blockCacheSize` flat in R1 but live `[B` grows by ≈ D | Metric and heap disagree; the cache-size accounting is not the whole story. Claim not confirmed for actual heap |
| The `Allocating BlockCache size=` log shows a CombinedBlockCache/BucketCache | Data blocks bypass L396 (A3 step 5). Rerun without BucketCache |

**B3h. Controls.**
- Same data, same HFile (one major-compacted file), same scans, same heap in every run. Only the knob changes.
- A restart before each run guarantees a cold cache, and S0 is taken per run.
- R1/R2 bracket the measured block heap size tightly (4 MiB vs 4.5 MiB), so an effect from anything unrelated to the block size would not flip between them.
- PC checks that the instruments register a cache bound.
- `KeyOnlyFilter` limits RPC buffer noise.
- Forced full GC before each heap sample removes transient read buffers. Memstore is empty after the flush, and the restart clears the MSLAB pool.
- `hbase:meta` blocks are included in S0 and are small (KiB).

**B4. Risks and cleanup.**
- Disk: unit tier ~3 GiB build in `$RUN/src` (plus `~/.m2`). Cluster tier ~3 GiB build + < 1 GiB data/logs, all under `$RUN` on local disk. Nothing goes to shared storage or the shared source tree.
- Memory: unit test ≤ ~2 GiB; cluster ZK + master + RS ≈ 3 GiB of heap.
- Ports: 2181 (ZK), 16000/16010 (master), 16020/16030 (RS). Check they are free before starting (`ss -ltnp | grep -E ':(2181|1600[0-9]|1601[0-9]|1602[0-9]|1603[0-9])'`). If they are in use, set `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`, `hbase.zookeeper.property.clientPort` to free ports.
- Leftovers:
  - After each run: `$RUN/hbase/bin/stop-hbase.sh`, then `jps`. Kill any remaining HMaster/HRegionServer/HQuorumPeer with `$RUN/hbase/bin/hbase-daemon.sh stop <master|regionserver|zookeeper>`, as a last resort `kill <pid>`.
  - The surefire fork exits on its own; check `jps` for `surefirebooter`.
  - Final: `rm -rf $RUN/data $RUN/src/hbase-server/target` (keep `$RUN/results` and logs).

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/FirstLevelBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/IndexOnlyLruBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruAdaptiveBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/TinyLfuBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruCachedBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileWriterImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFilePrettyPrinter.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheStats.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheConfig.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALFactory.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestLruBlockCache.java
- hbase-shell/src/main/ruby/hbase/table.rb
- hbase-common/src/main/resources/hbase-default.xml
- pom.xml, hbase-server/pom.xml (JUnit 5 version)
- https://issues.apache.org/jira/browse/HBASE-14793
- https://issues.apache.org/jira/browse/HBASE-16287 (search result summary)
- https://issues.apache.org/jira/browse/HBASE-19153 (search result summary)

## D. Stage-4 feedback

none yet
