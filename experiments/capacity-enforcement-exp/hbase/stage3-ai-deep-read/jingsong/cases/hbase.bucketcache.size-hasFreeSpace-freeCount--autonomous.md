# hbase.bucketcache.size — verification solution  <!-- file: cases/hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BucketAllocator.java:88`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java#L88): `return freeCount > 0;` in `Bucket.hasFreeSpace()`. It is consumed by the if statement `if (!b.hasFreeSpace()) freeBuckets.remove(b);` in `BucketSizeInfo.blockAllocated` ([`BucketAllocator.java:224`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java#L224)). The cache-wide limit is reached at `if (b == null) return -1;` in `BucketSizeInfo.allocateBlock` ([`BucketAllocator.java:213`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java#L213)), which becomes `CacheFullException` at [`BucketAllocator.java:467`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java#L467) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`. The per-bucket check `freeCount > 0` is what keeps allocations inside the `floor(size / bucketCapacity)` buckets cut from `hbase.bucketcache.size`, so the bytes written into the BucketCache backing store never go past `totalSize ≤ hbase.bucketcache.size` MiB. For `file:` that bounds the physical size of the sparse cache file. For `offheap` the whole size is allocated as direct memory at startup, so usage equals the size, set by preallocation rather than by this check. |
| Ground | — |

**Naming parts.** constraint = `hbase.bucketcache.size` (the size a user tunes; per-bucket capacity also
depends on `FEWEST_ITEMS_IN_BUCKET` and `hbase.bucketcache.bucket.sizes`, see A1); function = `hasFreeSpace`
(the method around the given line; the main cache-wide enforcement point is `BucketSizeInfo.allocateBlock` /
`BucketAllocator.allocateBlock`, lines 203–220 and 455–470); operand = `freeCount`. The check `freeCount > 0`
compares the bucket's remaining slots with the literal `0`. `freeCount` is the side that comes from the limit
(it starts at `itemCount = bucketCapacity / itemAllocationSize`), so it is named as the operand.

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.bucketcache.size`. Kind: configuration key.
- Declared as `HConstants.BUCKET_CACHE_SIZE_KEY` at
  [`HConstants.java:1449`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1449)
  ("When using bucket cache, it is the capacity in megabytes of the cache").
- `hbase-default.xml` entry: `hbase-common/src/main/resources/hbase-default.xml:1074-1077`. The value is empty,
  with the description "total capacity in megabytes of BucketCache. Default: 0.0".
- Unit: MiB, read as a float. `MemorySizeUtil.getBucketCacheSize`
  (`hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java:350-358`) reads
  `conf.getFloat(key, 0F)`, throws `IllegalArgumentException` if the value is < 1, and returns
  `(long)(value * 1024 * 1024)` bytes.
- Default: the Java default is `0F`, which means disabled. `hbase-default.xml` gives no value. The key is only
  read when `hbase.bucketcache.ioengine` is non-empty (`BlockCacheFactory.java:214-220`). The ioengine is empty
  by default (`hbase-default.xml:1044-1054`), so by default there is no BucketCache and the key does nothing.
  If ioengine is set and the size is not, the result is not determined here. Whether
  `Configuration.getFloat` on the empty XML value returns the 0 default or throws, either way the
  RegionServer fails to start. The solution always sets the key explicitly.
- How to set it: in `hbase-site.xml` on each RegionServer. It takes effect only at RegionServer start.
  `BucketCache.onConfigurationChange` (`BucketCache.java:954-961`) reloads only the accept/min/extra-free
  factors and the queue wait time, not the capacity. A change therefore needs a RegionServer restart.
- Which process reads it: each RegionServer, via `BlockCacheFactory.createBucketCache`
  (`BlockCacheFactory.java:211-265`), called from `HRegionServer` (`HRegionServer.java:691-696`). The HMaster
  does not build a block cache unless `hbase.balancer.tablesOnMaster=true`
  (`HRegionServer.java:691-692`; `LoadBalancer.java:205-207`).
- Other sources of the limit at the check:
  - `BucketAllocator.FEWEST_ITEMS_IN_BUCKET = 4`, a constant (`BucketAllocator.java:312`).
  - `hbase.bucketcache.bucket.sizes` (`BlockCacheFactory.BUCKET_CACHE_BUCKETS_KEY`,
    `BlockCacheFactory.java:60`; `hbase-default.xml:1079-1089`; values must be multiples of 256,
    `BlockCacheFactory.java:233-250`). When unset, `DEFAULT_BUCKET_SIZES` applies: 5 KiB, 9 KiB, …, 513 KiB,
    14 sizes (`BucketAllocator.java:295-298`).
  - From these: `bucketCapacity = 4 × max(bucketSizes)` (`BucketAllocator.java:327`), which is
    4 × 525 312 = 2 101 248 B with the defaults.
  - Each bucket's `freeCount` starts at `itemCount = bucketCapacity / itemAllocationSize`
    (`BucketAllocator.java:67-68`).
  - The number of buckets is `floor(size / bucketCapacity)` (`BucketAllocator.java:328`).

**A2. What it caps.** The bytes a RegionServer's L2 block cache (BucketCache) stores in its backing store
(the IOEngine). The resource depends on `hbase.bucketcache.ioengine`
(`BucketCache.getIOEngineFromName`, `BucketCache.java:496-521`):
- `offheap`: direct memory. `ByteBufferIOEngine` (`ByteBufferIOEngine.java:70-74`) allocates
  `roundUp(capacity, bufferSize)` with `ByteBuffer.allocateDirect` when the cache is built
  (`ByteBufferArray.java:55-58, 106-116`).
- `file:`/`files:`: local disk. `FileIOEngine` (`FileIOEngine.java:58-107`) deletes any old file (line 72) and
  calls `RandomAccessFile.setLength(sizePerFile)` (lines 94-96). That makes a file whose apparent size is the
  capacity. On Linux ext4/xfs the file is sparse, so its physical blocks grow only where offsets are written.
- `mmap:`/`pmem:`: a memory-mapped file. Out of scope here.

The quantity the check compares is the bucket's free slot count `freeCount`, against 0. Summed over buckets,
`usedSize = Σ usedCount × itemAllocationSize` (`BucketAllocator.java:468, 490`) can never exceed
`totalSize = buckets.length × bucketCapacity` (`BucketAllocator.java:341`). Every offset handed out is
`baseOffset + slot × itemAllocationSize` with `slot < itemCount` (`BucketAllocator.java:124`), so it lies in
`[0, totalSize)`.

**A3. Mechanism.**
1. Construction: `BucketCache` builds the IOEngine with `capacity` (`BucketCache.java:334`), then
   `new BucketAllocator(capacity, bucketSizes)` (`BucketCache.java:379`; or `:408`, `:1635`, `:1667` on the
   persistence paths).
   - The allocator cuts `buckets.length = floor(capacity / bucketCapacity)` buckets (`BucketAllocator.java:328`).
   - It refuses to start if there are fewer buckets than bucket sizes (`:329-331`). With the defaults that
     means a size below 14 × 2 101 248 B = 28.05 MiB. `BucketAllocatorException` is an `IOException`, so
     `BlockCacheFactory.java:260-262` turns it into a `RuntimeException` and the RegionServer does not start.
   - Bucket i < 14 is given size class i. All remaining buckets go to the largest class (`:336-340`).
     `totalSize = buckets.length × bucketCapacity` (`:341`) and is logged at INFO (`:343-346`).
2. Write path:
   - `cacheBlock` puts the block in `ramCache` and offers it to one of the writer queues
     (`BucketCache.java:609-632`).
   - The writer thread's `doDrain` calls `RAMQueueEntry.writeToCache` (`BucketCache.java:1472`), which calls
     `alloc.allocateBlock(len)` (`BucketCache.java:2160`). Only after that does it `ioEngine.write(…, offset)`
     (`:2177-2190`).
3. `BucketAllocator.allocateBlock` (`BucketAllocator.java:455-470`) rounds the length up to a size class
   (`:303-307`; too big → `BucketAllocatorException`, `:459-463`). It then calls
   `BucketSizeInfo.allocateBlock` (`:203-220`):
   - It uses the last bucket in `freeBuckets` (`:205-207`).
   - Otherwise it grabs a completely free bucket from any class (`:210-211`, `:472-478`). A class never gives
     up its last bucket (`:230-232`).
   - Otherwise it returns `-1` (`:213`).
4. The given check: after each allocation, `blockAllocated` runs
   [`if (!b.hasFreeSpace()) freeBuckets.remove(b);`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java#L224),
   with `hasFreeSpace()` being
   [`return freeCount > 0;`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java#L88).
   The two outcomes:
   - `freeCount > 0`: the bucket stays in `freeBuckets` and is reused next time.
   - `freeCount == 0`: the bucket leaves `freeBuckets`, so no further allocation can come from it (`allocate()`
     only asserts `freeCount > 0`, `:121`). It re-enters `freeBuckets` only when a block in it is freed
     (`:249-259`).

   Once every bucket of a class is full and no other class has a spare completely-free bucket, `:213` returns
   `-1`, and `:467` throws `CacheFullException`.
5. Reaction:
   - `doDrain` catches it (`BucketCache.java:1491-1497`), calls `freeSpace("Full!")` (or sleeps 50 ms if a
     free is in progress), and retries the same entry without advancing.
   - `freeSpace` (`:1139` ff.) frees, per class, `itemSize × (floor(totalCount × (1 − minFactor)) − freeCount)`
     × (1 + extraFreeFactor) bytes (`:1108-1130`, `:1162-1163`). The defaults are minFactor 0.85 and
     extraFreeFactor 0.10 (`:145-148`).
   - After each drain, `used > acceptableSize()` (0.95 × totalSize, `:1044-1049`) also triggers `freeSpace`
     (`:1550-1553`).

   The cache therefore evicts instead of growing. Freed slots are reused, so written offsets stay below
   `totalSize`.
6. Bypasses and overshoots:
   - The `offheap` engine reserves the full `roundUp(capacity, bufferSize)` at startup no matter what this check
     does. The overshoot is at most one buffer: 4 MiB, or capacity/16 for small caches.
   - `FileIOEngine` only warns when the filesystem's total space is below the requested size
     (`FileIOEngine.java:83-90`). `setLength` on a sparse-capable filesystem still succeeds, so the configured
     size, not free disk space, is the effective bound. If the disk fills, writes fail with an `IOException`,
     handled by `checkIOErrorIsTolerated` (`BucketCache.java:1498-1502`).
   - The file's apparent length is `capacity`, but writable offsets stop at `totalSize = floor(…)`, which is up to
     one `bucketCapacity` less.
   - Internal fragmentation: a block occupies a whole slot. Unused tail of a bucket: `bucketCapacity mod itemSize`.
     Both are inside `totalSize`.
   - The cap is not reached evenly. A class can use at most `N − (classes − 1)` buckets, because every other
     class keeps one (`:230-232`, `:336-340`). With uniform block sizes, actual use plateaus well below
     `totalSize`.

**A4. Other consumers.** Not controlled by this constraint:
- Heap: the `backingMap` (`ConcurrentHashMap` sized `capacity / blockSize`, `BucketCache.java:339-343, 370`)
  holds one `BucketEntry` per cached block.
- Heap: `ramCache` entries waiting in writer queues are bounded by `hbase.bucketcache.writer.threads` ×
  `hbase.bucketcache.writer.queuelength` (3 × 64 by default, `BlockCacheFactory.java:53-66, 229-231`;
  `BucketCache.java:364`), not by this size.
- The L1 `LruBlockCache` holds meta blocks only (`CombinedBlockCache.java:71-79`) and is sized by
  `hfile.block.cache.size`.
- Per-read copies of blocks taken out of the file engine.
- The OS page cache used by the cache file's writes.
- The persistence metadata file (`hbase.bucketcache.persistent.path`) when persistence is on.
- HFiles and WALs under `hbase.rootdir`.

**A5. Evidence beyond the source.**
- In-tree test `TestBucketCache#testBucketAllocator`
  (`hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketCache.java:193-230`): it fills
  the allocator until `CacheFullException` for every size and asserts `freeCount() == 0` per class. This matches
  the mechanism in A3.
- The `hbase-default.xml` descriptions of the three keys.
- The class Javadoc of `ByteBufferIOEngine` (`ByteBufferIOEngine.java:35-60`), which describes the 4 × 513 KiB
  bucket layout.

No external documents are relied on. That the cache file is sparse on the chosen filesystem is checked as a
control in the procedure (B3e step 4), not assumed.

## B. Verification solution

**B1. Claim under test.**
- For a RegionServer with `hbase.bucketcache.ioengine=file:<path>` and default bucket sizes, the physical bytes
  of the cache file never exceed `totalSize(K) = floor(K·2^20 / 2 101 248) × 2 101 248` B (< K MiB). This holds
  however much data is read through the cache.
- With a uniform ~62 KiB block workload, the physical bytes plateau at about
  `(N − 13) × 31 × 66 560` B, where `N = floor(K·2^20 / 2 101 248)`, and rise with K.
- With `offheap`, direct memory grows by `roundUp(K MiB, 4 MiB)` at startup and stays flat under load.

The claim is wrong if usage passes `totalSize(K)` or keeps growing with the workload while K is fixed.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5. Copy the tree to local disk first:
  `export W=/mydata/o35-unit; mkdir -p $W && rsync -a ~/hbase-2.6.7/ $W/src/`. Never build in the shared copy.
- Build:
  `cd $W/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `$W/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketCacheSizeBound.java`.
  It sits in package `org.apache.hadoop.hbase.io.hfile.bucket` so it can reach the package-private
  `BucketAllocator(long,int[])` constructor, `BucketCache.backingMap`, `BucketEntry.offset()`, and
  `TestBucketCache.waitUntilAllFlushedToBucket` (`TestBucketCache.java:259-263`). Use JUnit 5, like
  `TestFileIOEngine`: `@Tag(IOTests.TAG) @Tag(MediumTests.TAG)`.
- JVM: the default surefire fork is enough. Blocks are generated in batches of 100 (≈ 6.5 MB each).
- Scratch directory for cache files: `$W/scratch` on local disk, ext4 or xfs (`df -T $W/scratch`).

**B2b. Knobs.** The `capacity` passed to the allocator or cache stands in for `hbase.bucketcache.size × 2^20`
(BlockCacheFactory passes exactly that, `BlockCacheFactory.java:220, 257`).
- K ∈ {28, 32, 64, 128} MiB.
  - 28 is just under the 14-bucket minimum. It must fail at construction.
  - 32, 64 and 128 give N = 15, 31 and 63 buckets.
- U1b sets the bucket sizes to `{66560}` (bucketCapacity 266 240), which removes the reserved-class effect.
- U2 control: K = 512 MiB, where the cap does not bind for the U2 workload.

**B2c. Workload.**
- U1 (allocator alone): call `a.allocateBlock(65536)` repeatedly until `CacheFullException`.
  - 65 536 rounds up to the 66 560 class (index 7).
  - Each bucket holds `floor(2 101 248 / 66 560) = 31` slots.
  - Class 7 can hold at most `N − 13` buckets: its own one, plus every completely free bucket of class 13
    except the last; the other 12 classes keep their single bucket.
  - So the number of successful allocations is `31 × (N − 13)`: 62 (32 MiB), 558 (64 MiB), 1550 (128 MiB).
- U1b: `new BucketAllocator(K·2^20, new int[]{66560})` gives exactly `4 × N1` allocations, with
  `N1 = floor(K·2^20 / 266 240)`: 504, 1008, 2016. At the end `usedSize == totalSize`.
- U1c reuse: after full, free 10 random allocations (`freeBlock(off, 65536)`). Reallocate 10, which must succeed;
  the 11th must throw. The maximum `offset + 66560` must not change.
- U2 (BucketCache over a file engine):
  - `conf.setLong(BucketCache.QUEUE_ADDITION_WAIT_TIME, 10000)`, then
    `new BucketCache("file:" + $W/scratch/bc-K.data, K·2^20, 65536, null, 1, 64, null, 60000, conf)`.
  - Push `B = 3 × 31 × (N − 13)` distinct blocks, at least 186: 186 / 1674 / 4650 for 32 / 64 / 128 MiB.
    Generate them in batches of 100 with `CacheTestUtils.generateHFileBlocks(65536, 100)`
    (`CacheTestUtils.java:282`). Each serialises to 65 536 + 13 B (`HFileBlock.java:246-247, 1984-1990`),
    which is class 7.
  - Insert with `cache.cacheBlock(pair.getBlockName(), pair.getBlock(), false, true)`, which waits for queue
    space instead of dropping blocks.
  - Then call `TestBucketCache.waitUntilAllFlushedToBucket(cache)`.
  - B is three times the class's slot count, so the class fills and `CacheFullException` → `freeSpace` must
    fire at least twice.
  - Control: K = 512 MiB (N = 255, 242 buckets × 31 = 7502 slots) with B = 1674 blocks. All of them fit.
- U3 (offheap, optional): `new BucketCache("offheap", K·2^20, …)` for K = 64 and 128. Read the direct pool before
  and after construction, and after pushing B blocks.

**B2d. Observables and instruments.** All are printed from the test as one line per run, prefixed `O35U`:
- U1: count of successful allocations; `a.getTotalSize()`; `a.getUsedSize()`; `max(offset + a.sizeOfAllocation(offset))`;
  per bucket `b.freeCount()` and `b.hasFreeSpace()` via `a.getBuckets()` (`BucketAllocator.java:646`); the
  number of buckets with `!hasFreeSpace()`.
- U2:
  - `cache.getAllocator().getUsedSize()` (the check's operand summed).
  - `max(be.offset() + be.getLength())` over `cache.backingMap.values()`.
  - The cache file's physical bytes, from `stat -c '%b %B' <file>` run via `ProcessBuilder` (blocks × block size),
    and its apparent size, `new File(path).length()`.
  - `cache.getStats().getEvictionCount()`.
  - Sampled after each batch of 100 and at the end.
- U3: `ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)`, the pool named `direct`, `getMemoryUsed()`.
- Not directly observable: the moment each bucket leaves `freeBuckets`. The `!hasFreeSpace()` bucket count and
  `freeCount()` per bucket stand in for it.

**B2e. Procedure.**
1. Build (B2a). `mkdir -p $W/scratch`.
2. Write the test with four methods:
   - `allocatorDefaultSizes`: loop K ∈ {32, 64, 128}; U1 and U1c.
   - `allocatorSingleSize`: U1b.
   - `allocatorBelowMinimum`: K = 28; `assertThrows(BucketAllocatorException.class, …)`.
   - `fileCacheBound`: loop K ∈ {32, 64, 128, 512}; U2. Call `cache.shutdown()` and delete the file after each K.

   Optionally add `offheapPrealloc` for U3. Asserts encode only the hard bound (`maxEnd ≤ totalSize`,
   `physical ≤ totalSize`). The exact numbers are printed for the predictions table.
3. `cd $W/src && mvn -pl hbase-server test -Dtest=TestBucketCacheSizeBound -Dhadoop.profile=3.0 2>&1 | tee $W/unit.log`.
4. `grep O35U $W/unit.log` and fill in the readings.
5. `rm -rf $W/scratch/*`. Check that `jps` shows no surefire fork left.

**B2f. Predictions.** Stated before any run.

| Run | totalSize (B) | Successful allocs | maxEnd ≤ | usedSize at full | Physical bytes of file |
|---|---|---|---|---|---|
| U1 K=28 | — | constructor throws `BucketAllocatorException` ("must have room for at least 14 buckets") | | | |
| U1 K=32 (N=15) | 31 518 720 | 62 | 31 518 720 | 4 126 720 | — |
| U1 K=64 (N=31) | 65 138 688 | 558 | 65 138 688 | 37 140 480 | — |
| U1 K=128 (N=63) | 132 378 624 | 1550 | 132 378 624 | 103 168 000 | — |
| U1b K=32/64/128 | 33 546 240 / 67 092 480 / 134 184 960 | 504 / 1008 / 2016 | = totalSize | = totalSize | — |
| U2 K=32 | 31 518 720 | — | ≤ totalSize | ≤ 4 126 720 | ≈ 62 slots × 64–68 KiB: 4.0–4.4 MB; apparent 33 554 432 |
| U2 K=64 | 65 138 688 | — | ≤ totalSize | ≤ 37 140 480 | 36.5–38.9 MB; apparent 67 108 864 |
| U2 K=128 | 132 378 624 | — | ≤ totalSize | ≤ 103 168 000 | 101.6–108.0 MB; apparent 134 217 728 |
| U2 control K=512 | 536 868 864 | — | — | 1674 × 66 560 = 111 421 440 | 109.7–116.6 MB (all blocks fit; evictions 0) |
| U3 K=64 / 128 | — | — | — | — | direct pool +67 108 864 / +134 217 728 at construction, unchanged after B blocks |

- U1c: 10 reallocations succeed, the 11th throws, and maxEnd does not change.
- U2: physical bytes after batch k rise by about 6.5 MB per batch, until the class fills (after 62 / 558 / 1550
  blocks). Then they stay flat (±1 %) for the remaining batches, while `evictionCount` rises.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1 allocation counts equal 31·(N−13); maxEnd ≤ totalSize; all class-7 buckets have `freeCount()==0` at the exception | The check works as traced: a full bucket stops taking allocations and the cache-wide limit follows from N |
| U1 count > 31·(N−13), or maxEnd > totalSize | Claim wrong: offsets escape the buckets cut from the size |
| U1b count = 4·N1 and usedSize = totalSize | Exact bound when the reserved-class effect is removed |
| U2 physical bytes flat after the class fills, ≤ totalSize, while evictions rise | Disk use of the file engine follows the size (claim confirmed) |
| U2 physical bytes keep growing with B past the plateau, or exceed totalSize | Claim wrong |
| U2 control (512) physical bytes ≫ the 64 MiB plateau and ≈ B × 66 KiB | The workload can move usage when the cap does not bind (positive control valid) |
| U2 control does not exceed the 64 MiB plateau | Workload too small or blocks dropped; not confirmed. Raise B or check `failedBlockAdditions` |
| U2 physical bytes at start ≈ apparent size (not sparse) | Filesystem does not make sparse files. Disk use equals the size by preallocation; record the filesystem and rerun on ext4/xfs |
| U3 direct pool grows by ≈ K at construction and stays flat | Offheap usage is set by the size through preallocation |

**B2h. Controls.**
- K = 28 (below minimum) shows the constructor guard.
- U1b removes the 13-reserved-bucket effect, so the exact `4·N1` relation tests the arithmetic independently.
- The 512 MiB control shows the same blocks fill the disk past the small caps when the cap does not bind.
- The physical bytes at time 0 (≈ 0) rule out preallocation as the cause of the plateau.
- `cache.getStats().getFailedInserts()` must be 0 in U2 (wait mode), so a plateau is not caused by dropped
  inserts.
- Deleting the file between K values avoids carry-over. `FileIOEngine` also deletes it when persistence is off
  (`FileIOEngine.java:65-76`).

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with at least 4 cores, 8 GB RAM, and ≥ 6 GB free on a local ext4/xfs disk.
- Pseudo-distributed HBase on the local filesystem: HBase-managed ZooKeeper, one HMaster, one RegionServer,
  each in its own JVM.
- Build:
  ```
  export RUN=/mydata/o35-s4            # local disk; check: df -T $RUN
  mkdir -p $RUN && rsync -a ~/hbase-2.6.7/ $RUN/src/
  cd $RUN/src && mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-*-bin.tar.gz -C $RUN && ln -sfn $RUN/hbase-2.6.7 $RUN/hb
  mkdir -p $RUN/{data,tmp,zk,logs,pids,bc}
  ```
- `$RUN/hb/conf/hbase-env.sh` (append):
  ```
  export JAVA_HOME=<jdk8 or 11 home>
  export HBASE_HEAPSIZE=2G
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  # offheap variant only: export HBASE_OFFHEAPSIZE=1G     (bin/hbase:188-189 -> -XX:MaxDirectMemorySize)
  ```
  Write `$RUN` as a literal path in the file.
- `$RUN/hb/conf/hbase-site.xml`. The ports are moved away from the defaults so a shared node is not disturbed;
  check that they are free with `ss -ltn`.
  ```
  hbase.cluster.distributed               true
  hbase.rootdir                           file://$RUN/data/hbase
  hbase.wal.dir                           file://$RUN/data/wal
  hbase.tmp.dir                           $RUN/tmp
  hbase.zookeeper.property.dataDir        $RUN/zk
  hbase.zookeeper.property.clientPort     2191
  hbase.master.port / .info.port          16101 / 16111
  hbase.regionserver.port / .info.port    16121 / 16131
  hbase.unsafe.stream.capability.enforce  false
  hbase.bucketcache.ioengine              file:$RUN/bc/bucketcache.data
  hbase.bucketcache.size                  <K>
  ```
  `hbase.bucketcache.bucket.sizes` and the factors stay at their defaults.
- `$RUN/hb/conf/log4j2.properties` (append), to get the per-class allocator statistics from `logStats` every
  5 minutes (`BucketCache.java:154, 1037`; `BucketAllocator.java:650-688`):
  ```
  logger.o35.name = org.apache.hadoop.hbase.io.hfile.bucket.BucketAllocator
  logger.o35.level = DEBUG
  ```

**B3b. Knobs.** `hbase.bucketcache.size` K ∈ {64, 128, 256} MiB. These are all above the 28.05 MiB minimum and
all well below the ~530 MB table.
- Positive control: K = 1024 MiB (larger than the table).
- Baseline: ioengine unset (no BucketCache).

Each K is set in `hbase-site.xml` and needs a full restart (`stop-hbase.sh` / `start-hbase.sh`). It is not
online-changeable (A1).

Offheap variant: `hbase.bucketcache.ioengine=offheap`, K ∈ {64, 128, 256} with `HBASE_OFFHEAPSIZE=1G`, plus a
baseline with the ioengine unset.

**B3c. Workload.**
- Load once, with any K. PE (`hbase pe` → `org.apache.hadoop.hbase.PerformanceEvaluation`, `bin/hbase:700-701`):
  ```
  $RUN/hb/bin/hbase pe --nomapred --rows=500000 --valueSize=1000 --blockSize=61440 sequentialWrite 1
  echo "flush 'TestTable'; major_compact 'TestTable'" | $RUN/hb/bin/hbase shell -n
  # poll until: echo "compaction_state 'TestTable'" | hbase shell -n  ->  NONE
  ```
- Size arithmetic:
  - `--blockSize` sets the family block size (`PerformanceEvaluation.java:456, 2871`).
  - Cells are about 1.05 KB (26 B row, 1000 B value, `PerformanceEvaluation.java:146-147`), so a data block
    closes at about 61.5–62.6 KB.
  - Serialised with the 13 B metadata, that is > 58 368 and ≤ 66 560, so every data block falls in class 7
    (66 560 B).
  - 500 000 rows ≈ 0.53 GB, about 8 500 data blocks. That is at least 2× the largest capped K's class-7
    capacity (3 534 slots at 256 MiB) and fits within the control (15 438 slots at 1024 MiB).
- Per K: three full passes of `hbase pe --nomapred --rows=500000 scan 1`.
  - `ScanTest` sets `setCacheBlocks(opts.cacheBlocks)`, default true (`PerformanceEvaluation.java:764, 2128-2129`).
  - Data blocks go to L2 (`CombinedBlockCache.java:73-77`).
  - Three passes absorb blocks dropped when a writer queue is full: the default queue wait is 0,
    `BucketCache.java:296-297, 623`.
  - Each pass takes about 1 minute on local disk. Total about 5 minutes per K.

**B3d. Observables and instruments.** Sampled every 5 s by a shell loop into `$RUN/samples-K.tsv`, from RS
start until 30 s after the third pass:
- Cache file physical vs apparent bytes: `stat -c '%b %B %s' $RUN/bc/bucketcache.data` (physical = %b × %B).
  `du -B1 $RUN/bc/bucketcache.data` as a cross-check.
- RS metrics: `curl -s 'http://localhost:16131/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`,
  reading these fields (`MetricsRegionServerSource.java:409-414`; `MetricsRegionServerWrapperImpl.java:355-365`):
  - `l2CacheSize` = allocator `usedSize`
  - `l2CacheFreeSize` = `totalSize − usedSize`
  - `l2CacheCount`
  - `l2CacheEvictionCount`, if present
- RS log `$RUN/logs/hbase-*-regionserver-*.log`:
  - The INFO line `Cache totalSize=…, buckets=…, bucket capacity=…` (`BucketAllocator.java:343-346`).
  - `logStats` lines every 5 min, including `failedBlockAdditions`, `usedSize`, `evictions`, `blocksCount`.
  - DEBUG per-class statistics.
- Offheap variant:
  - `curl -s 'http://localhost:16131/jmx?qry=java.nio:type=BufferPool,name=direct'` (`MemoryUsed`).
  - `grep VmRSS /proc/<RS pid>/status`, with the RS pid from `$RUN/pids/hbase-*-regionserver.pid`.
- Table size: `du -sb $RUN/data/hbase/data/default/TestTable`.
- Not directly observable: per-bucket `freeCount`. Stand-ins are the DEBUG per-class statistics (`freeCount`,
  `usedCount`, `fullBuckets` per size) and `l2CacheSize`.

**B3e. Procedure.**
1. Build and configure (B3a). Check the ports are free. Set K=64 and `start-hbase.sh`. Wait until
   `echo status | hbase shell -n` shows 1 live server.
2. Load data (B3c). Record the table size, expected ≈ 0.50–0.56 GB.
3. For each K in 64, 128, 256, then 1024 (control):
   1. `$RUN/hb/bin/stop-hbase.sh`. Confirm with `jps` that HMaster, HRegionServer and HQuorumPeer are gone.
   2. Edit `hbase.bucketcache.size`. `start-hbase.sh`, and wait for 1 live server and for TestTable's region to
      be open (`echo "scan 'TestTable', {LIMIT=>1}" | hbase shell -n`).
4. Time 0, before any scan:
   - Record the `Cache totalSize=` log line and `stat` of the cache file.
   - Expected: apparent size = K·2^20, physical ≈ 0 (sparse control). The one-row shell scan above may have
     cached one block, ≤ 70 KB.
   - Start the 5 s sampler.
5. Run three `pe … scan 1` passes one after another. Keep sampling 30 s after the last pass, and wait for the
   next `logStats` line (≤ 5 min) to read the per-class DEBUG statistics. Stop the sampler.
6. Baseline: ioengine unset, one scan pass. There is no cache file, and `l2CacheSize` is 0 or absent.
7. Offheap variant: for K in 64, 128, 256 and the baseline, restart with `ioengine=offheap` and
   `HBASE_OFFHEAPSIZE=1G`. Record direct `MemoryUsed` and VmRSS at time 0 and after three scan passes.
8. Cleanup (B4).

**B3f. Predictions.** Stated before any run. N = floor(K·2^20 / 2 101 248); class-7 bound = (N−13) × 31 × 66 560.

| K (MiB) | N | totalSize (B) = l2CacheSize + l2CacheFreeSize | class-7 bound (B) | Max l2CacheSize | Final physical bytes of cache file | Evictions |
|---|---|---|---|---|---|---|
| 64 | 31 | 65 138 688 | 37 140 480 | ≤ 37 140 480 | 32.7–39.7 MB (0.88–1.07 × bound), ≤ totalSize | > 0 |
| 128 | 63 | 132 378 624 | 103 168 000 | ≤ 103 168 000 | 90.8–110.4 MB, ≤ totalSize | > 0 |
| 256 | 127 | 266 858 496 | 235 223 040 | ≤ 235 223 040 | 207–251.7 MB, ≤ totalSize | > 0 |
| 1024 (control) | 511 | 1 073 737 728 | 1 027 553 280 | ≈ data blocks × 66 560 ≈ 0.53–0.60 GB | ≈ data blocks × 62–68 KB ≈ 0.50–0.60 GB | 0 |

- Shape: physical bytes rise during pass 1, then stay flat for the capped K. Across passes 2–3 they change by
  less than 2 % of the bound, while `l2CacheEvictionCount` and the logged `evictions` rise.
- `l2CacheSize` oscillates between about 0.83 × and 1.0 × the class-7 bound. freeSpace frees
  15 % × 1.1 of the class's slots.
- In the 1024 control, physical bytes in passes 2–3 equal those after pass 1 (all hits).
- Apparent size stays K·2^20 throughout.
- Offheap: direct `MemoryUsed` − baseline = 67 108 864 / 134 217 728 / 268 435 456 at time 0, unchanged (±5 MB)
  after the scans. VmRSS − baseline ≥ 0.95 × K MiB at time 0.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Physical bytes plateau ≤ totalSize(K), at about the class-7 bound, and grow with K; control reaches ≈ table size | Claim confirmed: disk use of the file BucketCache follows `hbase.bucketcache.size` |
| Physical bytes > totalSize(K), or still rising in passes 2–3 for a capped K | Claim refuted |
| `l2CacheSize` > class-7 bound or > totalSize | Refuted (allocator escaped its buckets) |
| Control (1024) physical bytes ≤ the 256 MiB plateau | Positive control failed: the workload did not push usage. Not confirmed; check `failedBlockAdditions`, data size and `cacheBlocks` |
| Physical ≈ apparent at time 0 | Filesystem is not sparse: usage equals K by preallocation, and the check is not observable on disk. Rerun on ext4/xfs |
| DEBUG stats show data blocks in classes other than 66 560 | The block-size arithmetic was off. Recompute the bound with the observed classes; the totalSize bound still applies |
| Offheap direct `MemoryUsed` delta ≈ roundUp(K, 4 MiB) and flat | Off-heap usage is set by the key through preallocation |
| Offheap delta grows under scans beyond roundUp(K) | Refuted for offheap (direct memory not bounded by the key); check the RPC `ByteBuffAllocator` pool via the baseline |

**B3h. Controls.**
- The baseline with no BucketCache gives no cache file and the direct-memory baseline.
- The 1024 MiB control is the same workload with the cap not binding.
- The time-0 sparse check.
- Three passes, plus `failedBlockAdditions` from `logStats`, rule out a plateau caused by dropped inserts rather
  than the cap. `failedBlockAdditions` may be > 0 in pass 1, but the control must still exceed the capped
  plateaus.
- The data is major-compacted into one HFile before any measured run, and no writes happen during the
  measurement. That keeps compaction or flush from changing the block set.
- `cache-on-write` and `prefetch-on-open` stay at their default (off), so only reads fill the cache.
- The `Cache totalSize=` log line confirms N for each K.

**B4. Risks and cleanup.**
- Disk:
  - Table plus WAL is about 1.2 GB.
  - Cache file physical size at most K (≤ 1 GiB for the control).
  - Unit tier scratch at most 0.6 GB.
  - Build trees about 3–4 GB, including `~/.m2`.

  Everything goes under `/mydata/o35-*` on local disk, never shared storage.
- Memory: RS 2 GB heap, plus 1 GB direct for the offheap variant; Master 2 GB. Keep this under host RAM, or set
  `HBASE_MASTER_OPTS=-Xmx1g`.
- Ports 2191 and 16101–16131 are moved off the defaults. Check them first with `ss -ltn`.
- Cleanup:
  - `$RUN/hb/bin/stop-hbase.sh`. If anything is left, `hbase-daemon.sh stop regionserver|master|zookeeper`.
  - `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`, `PerformanceEvaluation` or surefire
    `ForkedBooter`. Kill any leftover by pid.
  - Delete `$RUN/bc/bucketcache.data`, `$RUN/data`, `$RUN/zk`, `$RUN/tmp` and `$W/scratch` once readings are
    saved.
  - The PE client is a foreground process and ends by itself. Check with `jps`.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocatorException.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/CacheFullException.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/ByteBufferIOEngine.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/FileIOEngine.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/FileMmapIOEngine.java (grep)
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ByteBufferArray.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFilePreadReader.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/LoadBalancer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/balancer/CacheAwareLoadBalancer.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketCache.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestFileIOEngine.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/CacheTestUtils.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- bin/hbase
- conf/hbase-env.sh, conf/log4j2.properties
- ~/writeup-hbase/playbook-autonomous.md, ~/writeup-hbase/_TEMPLATE-autonomous.md

## D. Stage-4 feedback

none yet
