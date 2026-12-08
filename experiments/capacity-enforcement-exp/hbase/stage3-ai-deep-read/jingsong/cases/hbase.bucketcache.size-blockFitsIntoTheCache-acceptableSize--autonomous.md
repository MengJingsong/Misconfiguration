# hbase.bucketcache.size — verification solution  <!-- file: cases/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BucketCache.java:2562`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L2562), `boolean result = (currentUsed + block.getOnDiskSizeWithHeader()) < acceptableSize();` in `BucketCache.blockFitsIntoTheCache(HFileBlock)`; its only caller is the prefetch loop in `HFilePreadReader` (`HFilePreadReader.java:108-116`) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the check stops prefetch-on-open once the BucketCache's allocated bytes (`BucketAllocator.usedSize`) reach `acceptableSize() = floor(totalSize × hbase.bucketcache.acceptfactor)`, where `totalSize` is derived from `hbase.bucketcache.size`. So bytes cached by prefetch stop at about that fraction of the configured size; overshoot is limited to the blocks still in the writer queues, and the allocator still holds the hard cap at `totalSize`. |
| Ground | — |
| Stage-4 amendments | A1–A6, 2026-12-08 (stage 4, order 40, node `pc99`): A1 under B2a, A2 under B2e, A3 under B2g, A4 under B3e, A5 under B3g; A6 (runbook defect after the freeze) under A2 |

Name parts: constraint `hbase.bucketcache.size` (the primary, user-tuned source of the limit; `hbase.bucketcache.acceptfactor` is the second source, see A1); function `blockFitsIntoTheCache` (the method that encloses the given if, which is also where prefetch is stopped); operand `acceptableSize` (the limit side, written `acceptableSize()` at the check).

## A. Constraint trace

**A1. The constraint.**
- **Limit at the check:** `acceptableSize()`, which is `(long) Math.floor(bucketAllocator.getTotalSize() * acceptableFactor)` (`BucketCache.java:1044-1049`). It comes from two configuration sources:
  1. **`hbase.bucketcache.size`** (primary). Configuration key, declared as `HConstants.BUCKET_CACHE_SIZE_KEY` at [`HConstants.java:1449`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1449). Its `hbase-default.xml` entry (`hbase-default.xml:1073-1077`) has an empty value and the description "total capacity in megabytes of BucketCache. Default: 0.0". **Unit:** MB, read as a float. `MemorySizeUtil.getBucketCacheSize` (`MemorySizeUtil.java:350-358`) reads it with Java default `0F`, throws if the value is `< 1`, and returns `value × 1024 × 1024` bytes. The empty XML value and the Java default agree: the bucket cache is off unless the key is set, and it is built only when `hbase.bucketcache.ioengine` is set (`BlockCacheFactory.java:211-224`). That byte count is the `capacity` passed to the `BucketCache` constructor (`BlockCacheFactory.java:257-259`, `BucketCache.java:355`). `BucketAllocator(capacity, bucketSizes)` (`BucketAllocator.java:323-341`) turns it into `totalSize = floor(capacity / bucketCapacity) × bucketCapacity`, where `bucketCapacity = 4 × largest bucket size` (`FEWEST_ITEMS_IN_BUCKET = 4`, `BucketAllocator.java:312, 327`). The bucket sizes come from `hbase.bucketcache.bucket.sizes` (`BlockCacheFactory.java:60`), otherwise the 14 defaults from 5 KiB to 513 KiB (`BucketAllocator.java:295-298`). **Set in:** `hbase-site.xml` on the RegionServer. **Change needs a restart**: it is read only when the cache is created.
  2. **`hbase.bucketcache.acceptfactor`** (second source). Configuration key, declared as `ACCEPT_FACTOR_CONFIG_NAME` at [`BucketCache.java:130`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L130). Its default is `DEFAULT_ACCEPT_FACTOR = 0.95f` at [`BucketCache.java:148`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L148). It has no `hbase-default.xml` entry, so the Java default wins. It is a dimensionless fraction, read in `onConfigurationChange` (`BucketCache.java:954`), and `sanityCheckConfigs` requires `0 ≤ acceptfactor ≤ 1` and `hbase.bucketcache.minfactor ≤ acceptfactor` (`BucketCache.java:427-432`; `minfactor` defaults to 0.85, `BucketCache.java:145`). **Set in:** `hbase-site.xml`. It can also be changed **online**: `BlockCache` is a `ConfigurationObserver` (`BlockCache.java:34`), it is registered by `CacheConfig.java:498`, and `CombinedBlockCache.onConfigurationChange` forwards to L2 (`CombinedBlockCache.java:465-468`). So `update_config '<server>'` in `hbase shell` applies it, and `minfactor` must change in the same update.
- **Process that reads both:** the RegionServer, which owns the `CombinedBlockCache` (L1 LRU on heap, L2 `BucketCache`) built by `BlockCacheFactory.createBlockCache`.
- **Arithmetic note:** `getTotalSize() * acceptableFactor` is a `long × float` product, so it is computed in `float`. `acceptableSize()` can therefore be off by a few bytes from the exact product. This does not matter at item granularity.

**A2. What it caps.**
- **Resource:** the BucketCache's storage, which is one of:
  - **off-heap memory** (`ioengine=offheap`: `ByteBufferIOEngine` allocates `capacity` bytes of direct `ByteBuffer`s up front, `ByteBufferIOEngine.java:71-74`, `ByteBufferArray.java:55-90`);
  - **local disk** (`ioengine=file:`/`files:`: `FileIOEngine` creates one file of length `capacity` with `RandomAccessFile.setLength`, `FileIOEngine.java:82-96`). This is a sparse file, so disk blocks are allocated only where cache data has been written;
  - an mmap'd or pmem file.
- **Quantity compared:** `BucketAllocator.usedSize`, read through `getUsedSize()` (`BucketCache.java:2561`). It is the sum of the **bucket item sizes** allocated to cached blocks: each allocation adds `bucketSizes[sizeIndex]`, the rounded-up slot size, not the block length (`BucketAllocator.java:468`, `:490`). To that the check adds the raw `onDiskSizeWithHeader` of the block just read, and compares the sum to `floor(totalSize × acceptfactor)`.
- **What is capped:** the amount of cache space filled by **prefetch-on-open**. The limit is `hbase.bucketcache.size`, reduced to whole buckets and scaled by `acceptfactor`.

**A3. Mechanism.**
1. **Prefetch starts.** A store file is opened with prefetch on: `hbase.rs.prefetchblocksonopen=true` or the column-family attribute `PREFETCH_BLOCKS_ON_OPEN`, and caching data on read is on (`CacheConfig.java:215-216, 385-387`). The `HFilePreadReader` constructor then submits a prefetch task to `PrefetchExecutor` (`HFilePreadReader.java:47-48`). The executor has 4 threads by default (`hbase.hfile.thread.prefetch`) and a start delay of `hbase.hfile.prefetch.delay`, 1000 ms by default with ±20% variation (`PrefetchExecutor.java:48-71`).
2. **The loop.** The task walks every block from offset 0 to `loadOnOpenDataOffset` (`HFilePreadReader.java:62, 72`). Blocks already in the backing map are skipped (`:81-92`). Every other block is read with `readBlock(..., cacheBlock=true, ..., cacheOnly=true)` (`:105-106`).
3. **The block is cached before the check.** In `HFileReaderImpl.readBlock` the block is cached right away (`HFileReaderImpl.java:1450-1458`). `CombinedBlockCache.cacheBlock` sends non-DATA-category blocks to L1 and DATA blocks to the BucketCache (`CombinedBlockCache.java:71-79`, `BlockCache.java:152-154`). `BucketCache.cacheBlockWithWaitInternal` puts the block in `ramCache` and offers it to one writer queue, waiting `hbase.bucketcache.queue.addition.waittime` ms (default 0, so no wait) when called from prefetch (`BucketCache.java:600-629`). **At this point `usedSize` has not changed**: it grows only when a writer thread drains the entry and `BucketAllocator.allocateBlock` reserves a slot (`BucketCache.java:1471-1472`, `BucketAllocator.java:456-469`).
4. **The check.** Unless the family is `IN_MEMORY` (`HFilePreadReader.java:108`), the loop calls `cache.blockFitsIntoTheCache(block)` (`:109`). `CombinedBlockCache` routes DATA blocks to the L2 BucketCache (`CombinedBlockCache.java:470-477`). L1 has no implementation, so its result is `Optional.empty()` and is treated as "fits" (`BlockCache.java:178-180`). In the BucketCache, the if statement [`BucketCache.java:2562`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L2562) evaluates `(currentUsed + block.getOnDiskSizeWithHeader()) < acceptableSize()`. If the cache is not initialized yet, the method returns `false` (`:2557-2559`).
   - **`true`:** prefetch continues with the next block (`HFilePreadReader.java:118-123`).
   - **`false`:** prefetch logs WARN "Interrupting prefetch for file … doesn't fit in the available cache space", sets `interrupted`, and stops (`:110-115`). `notifyFileCachingCompleted` is then skipped (`:131-134`), so the file never enters `fullyCachedFiles`, and the next open of the file prefetches again. The block read just before the stop is already queued and is still written.
5. **Steady state.** After every writer drain, `doDrain` calls `freeSpace` if `usedSize > acceptableSize()` (`BucketCache.java:1550-1553`). `freeSpace` frees each bucket-size class back to `(1 - minfactor)` free items, plus `extrafreefactor` (default 0.10) (`BucketCache.java:1110-1131, 1139-1168`). Independently, the allocator refuses to go past `totalSize`: `CacheFullException` (`BucketAllocator.java:467`) leads to `freeSpace("Full!")` and a retry (`BucketCache.java:1491-1497`).

**Overshoot and bypass paths:**
- **Queued blocks.** The check reads `usedSize` without the blocks that are queued or being drained. With `T` writer threads (default 3, `hbase.bucketcache.writer.threads`) and queue length `Q` (default 64, `hbase.bucketcache.writer.queuelength`), up to about `T × 2Q` blocks (a full queue plus a batch being drained, per thread) can land after the check last passed, and each concurrent prefetch thread adds one more. Because the last block before the stop is already queued, the final `usedSize` usually ends slightly **above** `acceptableSize`. That triggers exactly one `freeSpace` round, which pulls usage down to about `(1 - (1 - minfactor) × (1 + extrafreefactor))`, roughly 83% of the slots of that class.
- **`IN_MEMORY` families** skip the check entirely (`HFilePreadReader.java:108`).
- **Other cache paths never call the check:** normal reads with block caching, cache-on-write, and compaction caching. They are limited only by the `freeSpace` logic at `acceptableSize` and by the allocator's hard limit at `totalSize`.
- **Mixed units.** `usedSize` counts rounded-up item sizes, while the block side is the raw on-disk size. `usedSize` is also a plain `long`, read without synchronization (`BucketAllocator.java:321, 438-440`), so the check can see a slightly stale value.

**A4. Other consumers.**
- **Inside the bucket-cache storage:**
  - blocks cached by client reads and by cache-on-write (`hbase.rs.cacheblocksonwrite`, compaction cache-on-write);
  - blocks of other tables' store files, `hbase:meta` included (any DATA block read from it is cached in L2);
  - concurrent prefetch tasks on other files.
  All of these allocate from the same `BucketAllocator` and count toward `usedSize`.
- **Outside the bucket-cache storage:**
  - L1 `LruBlockCache` on the heap, which holds index and bloom blocks and is sized by `hfile.block.cache.size`;
  - `ramCache` entries waiting to be written, which take heap or direct memory and are counted in `heapSize` (`BucketCache.java:627`);
  - the on-heap `backingMap` with one `BucketEntry` per cached block;
  - RPC direct buffers;
  - for the offheap engine, the whole `capacity` of direct memory. It is committed at startup, because `ByteBuffer.allocateDirect` zero-fills it, so process memory equals `hbase.bucketcache.size` no matter how much of it `usedSize` covers.

**A5. Evidence beyond the source.**
- HBASE-28176 "PrefetchExecutor should stop once cache reaches capacity", fixed in 2.6.0 and 3.0.0-beta-1: https://issues.apache.org/jira/browse/HBASE-28176. It states the intent: interrupt prefetch once it reaches cache capacity, instead of evicting.
- Existing tests:
  - `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestPrefetchWithBucketCache.java:201-231` (`testPrefetchInterruptOnCapacity`) checks that prefetch on a 1 MB cache is interrupted and that the file is not fully cached;
  - `:233-250` (`testPrefetchDoesntInterruptInMemoryOnCapacity`) checks that an IN_MEMORY family is not interrupted.
  Neither measures where `usedSize` stops relative to `acceptableSize`.

## B. Verification solution

**B1. Claim under test.**
- With prefetch-on-open as the only thing filling the BucketCache, cached bytes (`usedSize`, the JMX metric `l2CacheSize`) stop at the first item count `n` with `n·I + b ≥ floor(totalSize × acceptfactor)`, plus at most the writer-queue lag. Here `I` is the item (bucket slot) size and `b` the block's on-disk size. `totalSize` is set by `hbase.bucketcache.size`.
- Usage therefore scales with both `hbase.bucketcache.size` and `acceptfactor`, never reaches `totalSize`, and the file is not marked fully cached.
- For the `file:` engine, the allocated disk blocks of the sparse cache file follow the same count.
- **The claim is wrong if** prefetch-only usage reaches `totalSize`, or reaches the whole file's block count, without the WARN "Interrupting prefetch"; or if the stop point does not move with `acceptfactor` or `hbase.bucketcache.size`.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5, on a copy of the tree on local disk: `rsync -a <shared source>/ /mydata/<you>/hbase-2.6.7-unit/`. Never build in the shared tree.
- Build once: `cd /mydata/<you>/hbase-2.6.7-unit && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestPrefetchCapacityBound.java`, in the copy only. It uses JUnit 5 annotations, as `TestPrefetchWithBucketCache` in the same package does.
- Run: `mvn -pl hbase-server test -Dtest=TestPrefetchCapacityBound -Dhadoop.profile=3.0`. Default surefire JVM options are enough; the cache files are sparse and at most 256 MB.


> **Amendment A1 (stage 4, 2026-12-08; B2a and B3a, environment and build — runbook only, B1/B2f/B3f unchanged).**
> Node `pc99`; everything under `/mydata/jingsong-s4-hbase/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize-run1/` (`$R`).
> - **Unit:** source copy with `copy-source.sh pc99:$R/src` (not `rsync` of a shared tree). **No `mvn install`** (it would
>   overwrite the node's shared `~/.m2` 2.6.7 artifacts): the probe is copied to
>   `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestPrefetchCapacityBound.java` in the copy and run with
>   `mvn -B -pl hbase-server test -Dtest=TestPrefetchCapacityBound -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false`
>   (online Maven 3.6.3, JDK 8 `1.8.0_514`, surefire defaults: `-Xmx2200m`, Parallel GC; heap is not a measured quantity here).
>   Scripted as `harness/unit-run.sh precheck|run`; surefire counts are read from the report, not Maven's exit code.
> - **Cluster:** no build. A copy of the node's built distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, HBase 2.6.7
>   against Hadoop 3.4.3) at `$R/cluster/hbase`, conf at `$R/cluster/conf`, root/WAL/ZK/tmp under `$R/cluster/`, cache file
>   `$R/cluster/bc/bucket.cache`. ZooKeeper, HMaster and HRegionServer started and stopped with `hbase-daemon.sh` (ssh to
>   localhost fails on these nodes; `jps`/`start-hbase.sh` not used), teardown waits for each JVM pid. Non-default ports
>   ZK 2191, master 16101/16111, RS 16121/16131. `hbase-env.sh`: `JAVA_HOME`, `HBASE_HEAPSIZE=2G`, `HBASE_MANAGES_ZK=true`
>   (CMS, as `bin/hbase` sets on JDK 8). Sparse check: `truncate -s 1G` + `du -B1` printed 0 before the freeze.
>   Scripted as `harness/cluster-run.sh precheck|load|arms`.

**B2b. Knobs.** All are set in the test's `Configuration`.

Fixed in every run:
- `hbase.bucketcache.ioengine=file:<test-data-dir>/<run>/bucket.cache`
- `hbase.bucketcache.bucket.sizes=73728`: one class, so `I = 73,728 B` and `bucketCapacity = 294,912 B`, which keeps the arithmetic exact.
- `hbase.rs.prefetchblocksonopen=true`
- `hbase.bucketcache.writer.threads=1`, `hbase.bucketcache.writer.queuelength=1`, `hbase.bucketcache.queue.addition.waittime=10000`. With these, prefetch waits for the single writer and no block is dropped, so the lag is at most 2 items.

Runs:

| Run | `hbase.bucketcache.size` (MB) | `acceptfactor` / `minfactor` | Why |
|---|---|---|---|
| U1 | 64 | 0.95 / 0.85 | default factor |
| U2 | 64 | 0.50 / 0.45 | factor moves, size fixed |
| U3 | 32 | 0.95 / 0.85 | size moves, factor fixed |
| C-fit | 256 | 0.95 / 0.85 | control: file fits under the limit |
| C-inmem | 64 | 0.95 / 0.85, IN_MEMORY family | control: check bypassed |

**B2c. Workload.**
- One HFile written with `HFile.getWriterFactory(conf, CacheConfig.DISABLED)`, block size 65,536, no MVCC or tags. It holds 130,000 KeyValues: row `String.format("row%012d", i)` (15 B), family `f`, qualifier `q`, ts 1, value of 1,000 zero bytes.
- Each KV serializes to 4 + 4 + 29 + 1000 = 1,037 B, so a block closes after 64 KVs: 66,368 B of data, plus a 33 B header, plus 5 × 4 B of checksums, giving `b ≈ 66,421 B`. The cached form is ≈ 66,414 B, which is ≤ 73,728, so every block fits one item.
- That gives ⌈130,000 / 64⌉ = **2,032 data blocks**, about 135 MB.
- The file is then opened with `HFile.createReader(fs, path, cacheConf, true, conf)`, which triggers prefetch.

Arithmetic (`A = floor(float(T) × float(f))`, `n_stop = ⌈(A − b) / I⌉`):

| Run | buckets | `T` (B) | items | `A` (B) | `A/I` | `n_stop` |
|---|---|---|---|---|---|---|
| U1 | 227 | 66,945,024 | 908 | 63,597,772 | 862.6 | 862 |
| U2 | 227 | 66,945,024 | 908 | 33,472,512 | 454.0 | 454 |
| U3 | 113 | 33,325,056 | 452 | 31,658,802 | 429.4 | 429 |
| C-fit | 910 | 268,369,920 | 3,640 | 254,951,424 | 3,458 | > 2,032, so no stop |

In every capped run, 2,032 blocks is far more than `n_stop`, so the limit is reached.

**B2d. Observables and instruments.** All are read in the test JVM from `BucketCache bc = BucketCache.getBucketCacheFromCacheConfig(cacheConf).get()`:
- `bc.getCurrentSize()`: equals `usedSize`, the check's left operand without the block.
- `bc.acceptableSize()`: the right operand.
- `bc.getCurrentSize() + bc.getFreeSize()`: `T`.
- `bc.getBlockCount()`.
- `bc.getStats().getEvictedCount()` (blocks evicted by `freeSpace`) and `getEvictionCount()` (number of `freeSpace` runs).
- `bc.getFullyCachedFiles().get().size()`.
- **HWM:** a sampler thread polls `getCurrentSize()` every 0.2 ms and keeps the maximum.
- **Inserted items:** `getBlockCount() + getEvictedCount()`, read after the drain has finished.
- **Data blocks in the file:** counted by walking the file with `readBlock(..., cacheBlock=false, ...)`.
- **Not directly observable:** the value of `currentUsed` at the exact moment of the failing check. It is inferred from the inserted-item count.

**B2e. Procedure.**
1. Copy the tree and build it (B2a).
2. Create the test file below.
3. Run it.
4. Collect the `RESULT` lines from `hbase-server/target/surefire-reports/*TestPrefetchCapacityBound-output.txt`, together with the WARN "Interrupting prefetch".

```java
package org.apache.hadoop.hbase.io.hfile;

import static org.junit.jupiter.api.Assertions.assertTrue;
import java.io.File;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.fs.HFileSystem;
import org.apache.hadoop.hbase.io.ByteBuffAllocator;
import org.apache.hadoop.hbase.io.hfile.bucket.BucketCache;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG) @Tag(MediumTests.TAG)
public class TestPrefetchCapacityBound {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final int ITEM = 73728, NUM_KVS = 130_000;

  @Test public void u1() throws Exception { run("u1", 64, 0.95f, 0.85f, false, 862); }
  @Test public void u2() throws Exception { run("u2", 64, 0.50f, 0.45f, false, 454); }
  @Test public void u3() throws Exception { run("u3", 32, 0.95f, 0.85f, false, 429); }
  @Test public void cFit() throws Exception { run("cfit", 256, 0.95f, 0.85f, false, -1); }
  @Test public void cInMem() throws Exception { run("cinmem", 64, 0.95f, 0.85f, true, -1); }

  private void run(String name, int mb, float accept, float min, boolean inMem, int nStop)
      throws Exception {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    File dir = new File(UTIL.getDataTestDir(name).toUri().getPath()); dir.mkdirs();
    conf.setBoolean(CacheConfig.PREFETCH_BLOCKS_ON_OPEN_KEY, true);
    conf.set(HConstants.BUCKET_CACHE_IOENGINE_KEY, "file:" + dir.getAbsolutePath() + "/bucket.cache");
    conf.setInt(HConstants.BUCKET_CACHE_SIZE_KEY, mb);
    conf.set(BlockCacheFactory.BUCKET_CACHE_BUCKETS_KEY, String.valueOf(ITEM));
    conf.setFloat("hbase.bucketcache.acceptfactor", accept);
    conf.setFloat("hbase.bucketcache.minfactor", min);
    conf.setInt(BlockCacheFactory.BUCKET_CACHE_WRITER_THREADS_KEY, 1);
    conf.setInt(BlockCacheFactory.BUCKET_CACHE_WRITER_QUEUE_KEY, 1);
    conf.setLong(BucketCache.QUEUE_ADDITION_WAIT_TIME, 10000);
    FileSystem fs = HFileSystem.get(conf);
    Path p = new Path(UTIL.getDataTestDir(name), "hfile");
    HFileContext ctx = new HFileContextBuilder().withBlockSize(65536)
      .withIncludesMvcc(false).withIncludesTags(false).build();
    byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q"), v = new byte[1000];
    try (HFile.Writer w = HFile.getWriterFactory(conf, CacheConfig.DISABLED)
        .withPath(fs, p).withFileContext(ctx).create()) {
      for (int i = 0; i < NUM_KVS; i++) {
        w.append(new KeyValue(Bytes.toBytes(String.format("row%012d", i)), f, q, 1L, v));
      }
    }
    BlockCache cache = BlockCacheFactory.createBlockCache(conf);
    CacheConfig cc = inMem
      ? new CacheConfig(conf, ColumnFamilyDescriptorBuilder.newBuilder(f).setInMemory(true).build(),
          cache, ByteBuffAllocator.HEAP)
      : new CacheConfig(conf, cache);
    BucketCache bc = BucketCache.getBucketCacheFromCacheConfig(cc).get();
    AtomicLong hwm = new AtomicLong(); AtomicBoolean stop = new AtomicBoolean();
    Thread s = new Thread(() -> { while (!stop.get()) {
      hwm.accumulateAndGet(bc.getCurrentSize(), Math::max); LockSupport.parkNanos(200_000); } });
    s.start();
    HFile.Reader r = HFile.createReader(fs, p, cc, true, conf);
    while (!r.prefetchComplete()) Thread.sleep(100);
    Thread.sleep(3000);                       // let the writer drain and any freeSpace finish
    stop.set(true); s.join();
    long dataBlocks = 0, off = 0;
    while (off < r.getTrailer().getLoadOnOpenDataOffset()) {
      HFileBlock blk = r.readBlock(off, -1, false, true, false, false, null, null);
      if (blk.getBlockType().isData()) dataBlocks++;
      off += blk.getOnDiskSizeWithHeader(); blk.release();
    }
    long T = bc.getCurrentSize() + bc.getFreeSize(), A = bc.acceptableSize();
    long inserted = bc.getBlockCount() + bc.getStats().getEvictedCount();
    System.out.printf("RESULT %s mb=%d accept=%.2f T=%d A=%d hwm=%d hwmItems=%d final=%d "
        + "inserted=%d dataBlocks=%d evictedBlocks=%d freeSpaceRuns=%d fullyCached=%d%n",
      name, mb, accept, T, A, hwm.get(), hwm.get() / ITEM, bc.getCurrentSize(), inserted,
      dataBlocks, bc.getStats().getEvictedCount(), bc.getStats().getEvictionCount(),
      bc.getFullyCachedFiles().get().size());
    r.close(false); cache.shutdown(); new File(dir, "bucket.cache").delete();
    if (nStop > 0) {
      assertTrue(inserted >= nStop && inserted <= nStop + 2, "inserted=" + inserted);
      assertTrue(hwm.get() <= A + 2L * ITEM && hwm.get() < T, "hwm=" + hwm.get());
      assertTrue(bc.getFullyCachedFiles().get().isEmpty());
    }
  }
}
```

5. Check that no surefire JVM is left (`jps`) and delete `hbase-server/target/test-data` when done.


> **Amendment A2 (stage 4, 2026-12-08; B2b–B2e, unit runbook — B1 unchanged).** The probe that runs is
> `harness/TestPrefetchCapacityBound.java` (the B2e class with these changes only):
> 1. **Fixed method order** (`@Order`) with a **discarded warm-up arm first** (same code path, 300 KVs = 5 blocks, 64 MB);
>    then U1, U2, U3, C-fit, C-inmem as in B2b.
> 2. **Real resource:** the cache file's physical bytes (`stat -c '%b %B %s'`, i.e. `st_blocks × 512`) right after the cache
>    is created (time 0) and after the drain wait, next to `usedSize`.
> 3. **Validity fields:** `failedInserts` (blocks dropped at the writer queue), `allocFail`, the data/other block counts of the
>    file walk, the first and last data block's `onDiskSizeWithHeader` (`b`) and cached serialized length.
> 4. **Waits:** prefetch completion bounded at 600 s; the drain wait is "at least 3 s and `blockCount + evictedCount` unchanged
>    for 2 s" (the filed fixed 3 s sleep, plus a stability condition).
> 5. **No banded assertion in the probe:** each arm prints one `O40U RESULT` line; the bands of A3 are judged by
>    `harness/analyze.py` (known-answer-tested before the freeze). The WARN "Interrupting prefetch" is counted per arm from
>    the surefire output by the arm's file path (`…/<arm>/hfile`).

> **Amendment A6 (stage 4, 2026-12-08 11:51 EST, after the freeze; runbook defect in the A2 probe — B1, A3 and A5
> unchanged, unit tier restarted).** Unit run 1, attempt 1 (09:49:46–09:50:19 MST) ended with 6 errors and no `O40U RESULT`
> line: the probe's file walk (A2 point 3) called `BlockCacheUtil.getBlockForCaching` on the block `readBlock` returned,
> which is already the cached form with `bytesPerChecksum = 0`, so `ChecksumUtil.numChunks` divided by zero
> (`ArithmeticException`, after each arm's prefetch, before its reading was printed). Fix: take the serialized length from
> that block itself (`getSerializedLength()`). No reading was printed or looked at; the unit tier restarts from its beginning.

**B2f. Predictions** (stated before any run).

| Run | inserted items | HWM (B) | final `usedSize` | `fullyCached` | WARN |
|---|---|---|---|---|---|
| U1 | 862–864 | 63,553,536–63,700,992 (94.9–95.2% of `T`) | = HWM if 862 items; otherwise one `freeSpace` run (`freeSpaceRuns = 1`) to about 760–775 items (≈ 0.84 T) | 0 | 1 |
| U2 | 454–456 | 33,472,512–33,619,968 (≈ 50% of `T`) | = HWM if 454 items, else one `freeSpace` | 0 | 1 |
| U3 | 429–431 | 31,629,312–31,776,768 (≈ 95% of `T`) | as U1 | 0 | 1 |
| C-fit | 2,032 | ≈ 2,032 × 73,728 = 149,815,296 | ≈ HWM, `evictedBlocks = 0` | 1 | none |
| C-inmem | 2,032 | ≈ `T`, above `A` | between ≈ 0.8 T and `A` | 0 | none, `evictedBlocks ≥ 1,124` |

- **Relations:** HWM(U2)/HWM(U1) ≈ 0.50/0.95 ≈ 0.53, and HWM(U3)/HWM(U1) ≈ 0.50, each within ±2 items.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U3 match the table (inserted within `n_stop` … `n_stop+2`, WARN once, not fully cached) | Claim holds at the unit level: the check stops prefetch at `acceptableSize`, which follows both knobs. |
| U1–U3 inserted ≈ 2,032, or HWM ≈ `T`, with no WARN | **Claim wrong**: the check does not stop prefetch. |
| U2 ≈ U1 | **Claim wrong** for `acceptfactor`: the factor does not govern the stop point. |
| U3 ≈ U1 | **Claim wrong** for `hbase.bucketcache.size` at this point. |
| Inserted > `n_stop + 2`, WARN present | The check works but the lag bound is wrong; record the overshoot in items. |
| C-fit does not cache all 2,032 blocks | The workload or `I` assumption is broken (e.g., blocks > 73,728 B and `allocationFailed`); the capped results cannot be interpreted. |
| C-inmem stops early with WARN | The IN_MEMORY bypass does not exist as traced (A3). |


> **Amendment A3 (stage 4, 2026-12-08; B2f/B2g — unit bands, verdict words; written from source before any reading).**
> **Every copy of the measured bytes, counted.** The cache file is written only by `RAMQueueEntry.writeToCache`
> (`BucketCache.java:2148-2190`): one contiguous write of the block buffer (header + data, no checksum: 33 + 66,368 B)
> plus 13 B of metadata at the end of its slot, so 66,414 B per slot → **17 pages = 69,632 B physical** per slot (slots are
> 18 pages, bucket bases 72 pages, all page-aligned). No persistence file and no 8-B cache-time prefix (no
> `persistent.path`). `ramCache` entries are heap, not in the file. Freed slots keep their pages (no hole punching), so the
> physical size counts **distinct slots ever written**. One ext4 extent per written slot (a 1-page hole after each):
> **allowance + 64 KiB** for extent-tree blocks (one 4 KiB leaf per 340 extents). Last data block: 16 KVs → 16,638 B → 5 pages.
>
> **Corrections from source (not from any reading).** (i) With one writer and queue length 1, `doDrain` calls
> `freeSpace` after **every** drain in which `usedSize > acceptableSize()` (`BucketCache.java:1550-1553`), so in **C-inmem**
> `usedSize` never exceeds `floor(A/I) + 1 = 863` items: its HWM is ≈ A + 1 item, **not ≈ T** as the B2f row says, and the
> final usage is "between ≈ 0.8 T and A" as filed. The C-inmem control therefore separates the check from `freeSpace` by
> **how many blocks prefetch inserts and evicts** (2,032 inserted, ≥ 1,124 evicted, no WARN), not by a higher HWM; its HWM is
> recorded only. (ii) In the capped arms, `freeSpace` runs once after the stop exactly when `inserted ≥ floor(A/I) + 1`
> (863 / 455 / 430); final `usedSize`, `evictedBlocks` and `freeSpaceRuns` are recorded only. (iii) Lag: the prefetch
> thread checks after a successful `offer`, i.e. after the writer took the previous block, so at the check `usedSize` covers
> between `k − 1` and `k + 1` of the `k + 1` blocks cached → inserted ∈ [n_stop, n_stop + 2] as filed. (iv) A plausible
> outcome the table lacks: if a `freeSpace` lowers `usedSize` before the prefetch thread's next check sees it, prefetch
> continues past the first crossing (WARN later, inserted > n_stop + 2): that is the "Inserted > n_stop + 2, WARN present" row.
>
> **Frozen unit bands** (`I = 73,728`, `P = 69,632`; `n_stop` = 862 / 454 / 429 for U1 / U2 / U3; T, A as B2c):
>
> | Check | U1, U2, U3 (each) | C-fit | C-inmem |
> |---|---|---|---|
> | validity | `T`, `A` equal B2c; data blocks = 2,032; 65,536 < cached serialized length ≤ 73,728; `failedInserts = 0`, `allocFail = 0`, no timeout; time-0 physical ≤ 4,096 B | same | same |
> | inserted (`blockCount + evictedCount`) | [n_stop, n_stop + 2] | = 2,032 | = 2,032 |
> | HWM `usedSize` (0.2-ms sampler) | [(n_stop − 1)·I, (n_stop + 2)·I] and < T (one item of sampler allowance below) | recorded | recorded (≈ 863·I expected) |
> | WARN "Interrupting prefetch" for the arm's file | = 1 | = 0 | = 0 |
> | `fullyCached` | = 0 | = 1 | recorded |
> | physical bytes after the drain | [(n_stop − 1)·P, (n_stop + 2)·P + 64 KiB] | [2,031·P + P_last, + 64 KiB], P_last = 4 KiB pages of the last block's serialized length (20,480 expected) | recorded |
> | `evictedBlocks` | recorded | = 0 | ≥ 1,124 |
>
> The relations of B2f follow from these bands (U2 and U3 stop at 454–456 and 429–431 items against U1's 862–864); no
> separate ratio band. **Unit verdict words:** **Confirmed — caps** if every validity, U1–U3 and control band is met.
> **Refuted — does not cap** if a capped arm has no WARN and inserted ≥ 2,030 (prefetch ran through the file), or U2 or U3
> inserted falls in U1's band [862, 864] (the knob does not move the stop point). **Partial — caps** if every capped arm has
> the WARN and stops short of the file and U2, U3 < U1, but a capped band is missed (e.g. the overshoot row). **Not
> confirmed** if a validity or control band is missed (C-fit not fully cached or with a WARN: the workload or `I` assumption is
> broken; C-inmem stopping with a WARN: the bypass is not as traced), or otherwise.

**B2h. Controls.**
- **C-fit** shows that the same prefetch moves usage all the way to the file size when the limit does not bind.
- **C-inmem** shows that the stop comes from this check and not from the allocator or `freeSpace`: with the check bypassed, usage goes past `A` and evictions occur.
- **Single bucket class** with an exact `I` removes rounding ambiguity.
- **One writer, queue length 1, blocking offer** removes dropped blocks (`failInsert`) and bounds the lag.
- **Fresh `BlockCache` per run, and `CacheConfig.DISABLED` for the writer**, so no blocks are cached on write.

### B3. Cluster tier

**B3a. Environment and build.** *(Amended A1, 2026-12-08: see the A1 note under B2a.)*
- **Host:** one Linux host with ≥ 8 GB RAM and ≥ 12 GB free on a local disk.
- **Work directory:** `W=/mydata/<you>/s4-bucketcache`, on local disk, never shared storage.
- **Build:** a distribution from a copy of the tree in `$W/src`:
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `$W/hbase`.
- **Run mode:** pseudo-distributed on the local filesystem. HQuorumPeer, HMaster and HRegionServer each run as their own JVM, started with `hbase-daemon.sh`, so no ssh is needed.
- **`conf/hbase-env.sh`:**
  - `export JAVA_HOME=<jdk8>`
  - `export HBASE_HEAPSIZE=2G`
  - `export HBASE_LOG_DIR=$W/logs`
  - `export HBASE_PID_DIR=$W/pids`
  - `export HBASE_MANAGES_ZK=true`
- **`conf/hbase-site.xml`:**
  - `hbase.cluster.distributed=true`
  - `hbase.rootdir=file://$W/root` (WALs live under it as well)
  - `hbase.tmp.dir=$W/tmp`
  - `hbase.zookeeper.property.dataDir=$W/zk`
  - `hbase.zookeeper.quorum=localhost`
  - `hbase.unsafe.stream.capability.enforce=false`
  - `hbase.bucketcache.ioengine=file:$W/bc/bucket.cache`
  - `hbase.bucketcache.bucket.sizes=73728`
  - `hbase.bucketcache.queue.addition.waittime=5000`, so prefetch blocks are not dropped
  - `hbase.bucketcache.size`, `hbase.bucketcache.acceptfactor`, `hbase.bucketcache.minfactor` per run (B3b)
  - leave `hbase.bucketcache.persistent.path` unset, so the cache file is deleted and recreated at each RS start (`FileIOEngine.java:65-75`)
- **Check that the disk is sparse-capable:** `truncate -s 1G $W/t && du -B1 $W/t` must print 0; then remove `$W/t`. ext4 and xfs qualify.

**B3b. Knobs.** Every run is applied by a RegionServer restart, which also gives a cold, empty cache.

| Run | `hbase.bucketcache.size` (MB) | `acceptfactor` / `minfactor` | Family | Why |
|---|---|---|---|---|
| R1 | 512 | 0.95 / 0.85 | prefetch | default factor |
| R2 | 1024 | 0.95 / 0.85 | prefetch | size doubled |
| R3 | 1024 | 0.50 / 0.45 | prefetch | factor halved |
| C1 | 2048 | 0.95 / 0.85 | prefetch | control: file fits |
| C2 | 512 | 0.95 / 0.85 | prefetch + `IN_MEMORY => 'true'` | control: check bypassed |
| O1 (optional) | 1024 | 0.95 and 0.50, two starts | `ioengine=offheap`, `HBASE_OFFHEAPSIZE=1200m` | off-heap footprint check |

**B3c. Workload.**
1. **Load once** with any cache settings. Write 1,500,000 rows with `bin/hbase pe --nomapred --rows=1500000 --valueSize=1000 sequentialWrite 1`. This creates `TestTable` with family `info0`: 64 KiB blocks, no compression, no encoding (`PerformanceEvaluation.java:746-749`).
2. In `hbase shell`:
   - `flush 'TestTable'`, then `major_compact 'TestTable'`;
   - wait until `compaction_state 'TestTable'` reports `NONE` and `ls $W/root/data/default/TestTable/*/info0/` shows exactly one HFile, about 1.6 GB;
   - `alter 'TestTable', {NAME => 'info0', PREFETCH_BLOCKS_ON_OPEN => 'true'}`. For C2, also set `IN_MEMORY => 'true'`, and set it back afterwards.
3. **Data blocks:** each KV is about 1,050 B, so a block holds about 63 KVs, its on-disk size is about 66.3 KB (well under 73,728 B), and the file has `D` ≈ 23,800 data blocks. Get the exact number from `bin/hbase hfile -m -f <file>`: entry count ÷ KVs per block, or file size ÷ average block size.
4. **Each run:** start the RegionServer. The region opens and, after ~1 s, prefetch reads the single 1.6 GB file. That is the whole workload; no client traffic is sent. Allow up to 10 minutes.

Arithmetic (`I = 73,728`, `bucketCapacity = 294,912`):

| Run | `T` (B) | items | `A` (B) | `A` items |
|---|---|---|---|---|
| R1 | 536,739,840 | 7,280 | 509,902,848 | 6,916 |
| R2 | 1,073,479,680 | 14,560 | 1,019,805,696 | 13,832 |
| R3 | 1,073,479,680 | 14,560 | 536,739,840 | 7,280 |
| C1 | 2,147,254,272 | 29,124 | 2,039,891,584 | 27,667, above `D` so no stop |

`D` ≈ 23,800 is above every capped `A`, so the limit is reachable in R1–R3 and C2.

**B3d. Observables and instruments.** Sample every 1 s, from RS start until 60 s after the WARN or until `l2CacheCount` is stable for 60 s:
- **RS metrics:** `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`, recording:
  - `l2CacheSize`: `BucketCache.getCurrentSize()` = `usedSize` (`MetricsRegionServerWrapperImpl.java:355-357`);
  - `l2CacheFreeSize` (`l2CacheSize + l2CacheFreeSize` gives `T`);
  - `l2CacheCount`;
  - `l2CacheEvictionCount`: blocks evicted (`:367-369`).
- **Disk, the actual resource:**
  - `du -B1 $W/bc/bucket.cache`: allocated bytes;
  - `stat -c %s $W/bc/bucket.cache`: apparent size, which should equal `size × 2^20`.
- **RS log** (`$W/logs/hbase-*-regionserver-*.log`):
  - `grep -c 'Interrupting prefetch'`;
  - the startup line `Cache totalSize=`, to confirm `T`.
- **O1 only:**
  - `curl -s 'http://localhost:16030/jmx?qry=java.nio:type=BufferPool,name=direct'` (`MemoryUsed`);
  - `grep VmRSS /proc/$(cat $W/pids/hbase-*-regionserver.pid)/status`.
- **Expected `du`:** each cached block of about 66.3 KB, written at a 4 KiB-aligned item offset, allocates 17 pages (69,632 B). So `du` ≈ 0.944 × `l2CacheSize`, for slots ever written.
- **Not observable from outside:** `acceptableSize()` itself; it is computed from `T` and the factor.

**B3e. Procedure.**
1. Build and unpack (B3a). Write `hbase-env.sh` and `hbase-site.xml`, with R1 values for the first start. `mkdir -p $W/{root,tmp,zk,bc,logs,pids}`.
2. Start: `bin/hbase-daemon.sh start zookeeper; bin/hbase-daemon.sh start master; bin/hbase-daemon.sh start regionserver`, then check with `jps`.
3. Load (B3c steps 1–2), then stop the RegionServer: `bin/hbase-daemon.sh stop regionserver`.
4. For each run R1, R2, R3, C1, C2:
   1. edit the three bucket-cache keys in `hbase-site.xml` (and `alter` for C2 before stopping);
   2. `bin/hbase-daemon.sh start regionserver`;
   3. start the sampler loop: a `while` loop with `curl`, `du`, `date`, appending to `$W/samples-<run>.tsv`;
   4. wait for the stop condition (B3d);
   5. save the log grep;
   6. `bin/hbase-daemon.sh stop regionserver`.
5. Optional O1: set `ioengine=offheap` and `HBASE_OFFHEAPSIZE=1200m`. Start the RS and read the direct `MemoryUsed` and `VmRSS` 5 s after the "Started bucket cache" log line (before prefetch has run) and again at the end. Do this once with acceptfactor 0.95 and once with 0.50.
6. Stop everything: `bin/hbase-daemon.sh stop regionserver; bin/hbase-daemon.sh stop master; bin/hbase-daemon.sh stop zookeeper`. `jps` must show no HMaster, HRegionServer or HQuorumPeer.


> **Amendment A4 (stage 4, 2026-12-08; B3b–B3e, cluster runbook — B1 unchanged).**
> 1. **Conf additions** (all arms): `hbase.regionserver.region.split.policy=DisabledRegionSplitPolicy` (the 1.6 GB table
>    would otherwise split at 256 MiB under `SteppingSplitPolicy`, and B3c needs one HFile), `hbase.wal.provider=filesystem`,
>    `hbase.wal.dir` under `$R/cluster/data`, the ports of A1. Logging as shipped (INFO): no DEBUG, so the prefetch thread's
>    timing is the shipped one.
> 2. **Restart per arm:** ZooKeeper, master and RegionServer are all stopped and started for every arm (a fresh, empty cache
>    file; the master restart does not touch the RS cache). Arm order: R1, R2, R3, C1, C2. **C2's `IN_MEMORY => 'true'` is set
>    at the end of C1 (after C1's readings), before the stop**, so C2's first open already has it. **O1 is not run** (optional;
>    not part of B1's claim; the offheap footprint was measured by order 35).
> 3. **Load (B3c):** PE as filed (`--rows=1500000 --valueSize=1000 sequentialWrite 1`, PE defaults: 64 KiB blocks, no
>    compression/encoding, ROW bloom), flush, `major_compact`, wait for `NONE` **and** one file in `info0/` (the discharger
>    removes the old files after ~2 min; up to 10 min), then **`D` = the number of `blockType=DATA` lines of
>    `hbase hfile -h -f <file>`** (exact; the inline bloom/leaf-index blocks go to L1, not to the BucketCache), then
>    `alter … PREFETCH_BLOCKS_ON_OPEN => 'true'`, stop. The alter's own prefetch (load phase) is not a reading.
> 4. **No client traffic in the arms:** readiness is "master initialized and RS JMX `regionCount` ≥ 3"
>    (meta, namespace, TestTable); no shell scan of TestTable (it would cache blocks outside prefetch, A4 of section A).
> 5. **Sampler** `harness/sample.py loop 1` from RS start: `stat` of the cache file (physical, apparent) and RS JMX
>    `l2CacheSize/FreeSize/Count/EvictionCount`, `blockCacheFailedInsertionCount`. JMX values are refreshed by the metrics
>    system about every 10 s (lesson of orders 10–12), so the HWM of `l2CacheSize` is coarse.
> 6. **Stop condition** (polled every 5 s): 60 s after the first "Interrupting prefetch" WARN, or `l2CacheCount +
>    l2CacheEvictionCount` unchanged for 60 s with ≥ 100 blocks, at most 20 min; then one more JMX refresh (11 s), the
>    final `stat`, the final JMX reading, the WARN lines and the `Cache totalSize=` line; stop.

**B3f. Predictions** (stated before any run). `B0` is the baseline `l2CacheCount` from `hbase:meta` and other system blocks before prefetch starts, expected < 20 items. `L` is the extra lag items from 3 writers, at most 384 and expected < 10.

| Run | `l2CacheCount` and HWM `l2CacheSize` | WARN | `l2CacheEvictionCount` | `du` |
|---|---|---|---|---|
| R1 | count ≈ 6,916 items (from `B0` to 6,916 + `L`); HWM ≈ 509.9 MB, never ≥ `T` = 536.7 MB | exactly 1 | 0, or one round that leaves ≈ 0.83 T (≈ 6,000 items) | ≈ 0.944 × 509.9 MB ≈ 481 MB; apparent size 536,870,912 |
| R2 | HWM ≈ 13,832 items ≈ 1,019.8 MB, never ≥ 1,073.5 MB | 1 | as R1 | ≈ 963 MB |
| R3 | HWM ≈ 7,280 items ≈ 536.7 MB | 1 | as R1 | ≈ 507 MB |
| C1 | count ≈ `D` + `B0` ≈ 23,800; size ≈ `D` × 73,728 ≈ 1.75 GB | none | 0 | ≈ 0.944 × 1.75 GB ≈ 1.65 GB |
| C2 | size climbs to `A`, then saw-tooths between ≈ 0.8 T and `A` until all `D` blocks are passed | none | ≥ `D` − 7,280 ≈ 16,500 | approaches ≈ 0.944 × `T` ≈ 507 MB, every slot written |
| O1 | — | — | — | direct `MemoryUsed` ≥ 1,073,741,824 at start for both factors; RSS rises by ≥ 1 GiB at start, independent of the factor; unchanged (±50 MB) by prefetch |

- **Relations:** HWM(R2)/HWM(R1) ≈ 2.0, and HWM(R3)/HWM(R2) ≈ 0.53. `du` follows the same ratios within 2%.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| R1–R3 HWM within `[A − 1 item, A + L items]`, WARN once, ratios as predicted | Claim confirmed: prefetch-driven cache usage, on disk for the file engine, follows `hbase.bucketcache.size × acceptfactor`. |
| R1–R3 count reaches ≈ `D`, or HWM reaches `T`, with evictions and no WARN | **Claim wrong**: the check does not stop prefetch in a real RS. |
| R3 ≈ R2 | **Claim wrong** for `acceptfactor`. |
| R2 ≈ R1 | **Claim wrong** for `hbase.bucketcache.size`. |
| `du` ≈ apparent size from the start | The engine does not create a sparse file on this filesystem, so disk use is fixed at `size` and the `du` readings say nothing about `acceptfactor`. Re-run on ext4 or xfs. |
| C1 not fully cached, or C1 count far below `D` | The workload is broken (blocks too large, prefetch not on): invalid run. |
| C2 stops with WARN | The bypass is not as traced. |
| O1 direct memory or RSS differs between 0.95 and 0.50 | Unexpected: offheap footprint is not fixed at `size`; record it. |
| O1 direct memory equal to `size` for both | Expected: for the offheap engine the memory footprint is set by `hbase.bucketcache.size` alone; `acceptfactor` only governs occupancy inside it. |


> **Amendment A5 (stage 4, 2026-12-08; B3f/B3g — cluster bands, verdict words; written from source before any reading).**
> **Lag `L`, from source.** Three writers, each with a 64-entry queue; a writer takes one entry plus everything queued
> (`getRAMQueueEntries`, ≤ 64) and allocates them one by one in `doDrain`. At the prefetch thread's failing check, the blocks
> it has cached but the allocator has not yet counted are at most 64 queued + 64 in the batch per writer: **L ≤ 384**. The
> filed "expected < 10" has no source basis (with fsync per batch and page-cache reads the queues can be full) and is
> dropped; the band uses 384. Because every TestTable block is ≤ 73,728 B and `A` is a whole number of items in R1–R3
> (`A/I` = 6,916 / 13,832 / 7,280), `n_stop = k = A/I`. `B0` (hbase:meta, hbase:namespace blocks in L2) ≤ 20 items, as filed.
> **Every copy, counted:** one slot per inserted block, 17 pages (69,632 B) for a full TestTable block (cached serialized
> length 65,536–73,728 B), fewer for B0 blocks; freed slots keep their pages; one extent per slot → **+ 1 MiB** allowance
> (≤ 24k extents ≈ 70 tree leaves, plus B0 slots). Index and bloom blocks go to L1 (heap), not to the file.
> **A plausible outcome the table lacks (source):** the prefetch thread reads `usedSize` only after a successful `offer`;
> when its queue is full, the `offer` returns only after that queue's writer finished `doDrain`, whose last step is
> `freeSpace` when `usedSize > acceptableSize()` (`BucketCache.java:1550-1553`). The check can therefore miss the crossing
> (it sees `usedSize` already lowered by `freeSpace`) and prefetch continues; it then stops at a later crossing (WARN, but
> inserted > k + L + B0) or never (no WARN, inserted ≈ D). Rows added below.
> **HWM of `l2CacheSize`:** recorded only (10-s JMX refresh; the peak after the stop lasts until one `freeSpace` run).
> Final `l2CacheSize`, eviction counts, `failedInsertions`, the WARN's block offset and the `du`/`l2CacheSize` ratio: recorded only.
>
> **Frozen cluster bands** (`P = 69,632`; `D` from A4.3; inserted = final `l2CacheCount + l2CacheEvictionCount`;
> physical = final `stat %b × %B` of the cache file):
>
> | Check | R1 (k = 6,916), R2 (13,832), R3 (7,280), each | C1 (2048 MB) | C2 (512 MB, IN_MEMORY) |
> |---|---|---|---|
> | validity | one HFile; 14,300 < D < 27,600 (so every capped `k + L + B0` < D < C1's `A/I`); `Cache totalSize=` = T of B3c; apparent size = K·2^20; a final JMX reading exists | same | same |
> | WARN "Interrupting prefetch" (TestTable file) | = 1 | = 0 | = 0 |
> | inserted | [k, k + 384 + 20] | [D, D + 20] | ≥ D |
> | evicted (`l2CacheEvictionCount`) | recorded | = 0 | ≥ D − 7,280 |
> | physical bytes | [(k − 20)·P, (k + 404)·P + 1 MiB] | [(D − 1)·P, (D + 20)·P + 1 MiB] | recorded |
>
> The B3f relations (R2 ≈ 2 × R1, R3 ≈ 0.53 × R2) follow from the per-arm bands. **Cluster verdict words:** **Confirmed —
> caps** if every validity, R1–R3 and control band is met. **Refuted — does not cap** if an R arm has no WARN and inserted
> ≥ D (the check never stopped prefetch; only `freeSpace` held usage), or R3's inserted falls in R2's band or R2's in R1's
> (the knob does not move the stop). **Partial — caps** if every R arm has the WARN, stops short of D, and R1 < R2, R3 < R2,
> but a band is missed (e.g. the late-stop row: inserted > k + 404 after more than one `freeSpace` round). **Not
> confirmed** if a validity or control band is missed, or otherwise.
>
> | Added row (B3g) | Meaning |
> |---|---|
> | R arm: WARN = 1 but inserted > k + 404 (several `freeSpace` rounds before the stop) | The check stops prefetch only at a later crossing (the race above): **Partial — caps**. Usage (`usedSize`) is still held near A by `freeSpace`, but by `freeSpace`, not by this check. |
> | R arm: no WARN, inserted ≈ D, evictions | **Refuted** (filed row "count reaches ≈ D … no WARN"), whether or not `l2CacheSize` stayed ≤ T. |

**B3h. Controls.**
- **C1** shows that the workload can fill the cache to the file size when no limit binds.
- **C2** shows that it is this check, not the allocator or `freeSpace`, that stops prefetch at `A`.
- **Restart per run** gives an empty cache, because the non-persistent `FileIOEngine` deletes the file at startup.
- **No client traffic, a single HFile and no other prefetching families** remove other consumers (A4); `B0` is measured before prefetch starts.
- **One bucket class (73,728)** makes `T`, `A` and the item counts exact.
- **The `Cache totalSize=` log line** confirms `T`.

**B4. Risks and cleanup.**
- **Disk:**
  - unit tier: under `target/test-data`, ≤ 1 GB, deleted afterwards;
  - cluster tier: `$W/root` ≈ 3.5 GB (HFile plus WAL, plus transient compaction output and archive), sparse cache file up to 2 GB, logs < 1 GB.
  All on local disk; check `df $W` before starting.
- **Shared storage:** no path points to shared storage.
- **Ports:** 2181, 16000/16010, 16020/16030 must be free. Check with `ss -ltn`, and do not run alongside another HBase on the host.
- **Memory:** three JVMs at 2 GB heap each, plus 1.2 GB direct for O1.
- **Cleanup:**
  - stop the RS, master and ZK with `hbase-daemon.sh stop`, and check `jps`;
  - kill any surefire JVM left by the unit tier;
  - `rm -rf $W/root $W/tmp $W/zk $W/bc` after copying `samples-*.tsv` and the logs;
  - never edit or build in the shared source tree.

## C. Sources read

- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/FileIOEngine.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/ByteBufferIOEngine.java`
- `hbase-common/src/main/java/org/apache/hadoop/hbase/util/ByteBufferArray.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFilePreadReader.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCache.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheConfig.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheStats.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/PrefetchExecutor.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java`
- `hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java`
- `hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java`
- `hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java`
- `hbase-common/src/main/resources/hbase-default.xml`
- `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ColumnFamilyDescriptorBuilder.java`
- `hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java`
- `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/TestPrefetchWithBucketCache.java`
- `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/RandomKeyValueUtil.java`
- `hbase-shell/src/main/ruby/shell/commands/update_config.rb`
- `conf/hbase-env.sh`, `conf/hbase-site.xml`, `bin/hbase`, `bin/` listing
- https://issues.apache.org/jira/browse/HBASE-28176

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (order 40, node `pc99`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous.md).
- **Unit: Confirmed — caps** (B2g row 1; A3 48/48 checks): prefetch inserted 863 / 455 / 430 blocks for n_stop 862 / 454 / 429
  (U1 / U2 / U3), one WARN each, not fully cached, cache-file physical 60.1 / 31.7 / 29.9 MB; C-fit cached all 2,032 blocks
  (fully cached, no WARN); C-inmem inserted all 2,032 and evicted 1,224 with no WARN.
- **Cluster: Confirmed — caps** (B3g row 1; A5 33/33 checks): WARN once and 6,919 / 13,946 / 7,284 blocks inserted for k = 6,916
  / 13,832 / 7,280 (R1 / R2 / R3), 481.6 / 970.6 / 507.0 MB on disk; C1 cached the whole file (23,814 = D + 4, no eviction);
  C2 (IN_MEMORY) inserted 23,813 and evicted 17,361 with no WARN.
- **Outcome class: true positive** (estimate positive, effect caps).
- **Amendments:** A1–A5 before the freeze (sha256 `8cf8cb10…a2b0`), A6 after it (runbook defect in the stage-4 probe, unit
  tier restarted; no reading involved).
- **For stage 3 (not applied to the claim):** B2f's C-inmem HWM "≈ T" is wrong by source — `doDrain` calls `freeSpace` at the
  same `acceptableSize()`, so with the check bypassed usage still peaks at ≈ A (measured 863 items, the same as U1); the bypass
  control differs in blocks inserted and evicted, not in peak usage. B3f's lag "expected < 10" has no source basis: R2 stopped
  110 items past k (writer queues 3 × 64). The traced race (A5: the check can read `usedSize` after a writer's `freeSpace`
  lowered it) was not observed. B2a/B3a's `mvn install` would overwrite a shared `~/.m2`.

