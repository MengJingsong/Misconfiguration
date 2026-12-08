# hbase.bucketcache.acceptfactor — verification solution  <!-- file: cases/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BucketCache.java:1551`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L1551) — `if (used > acceptableSize())` at the end of `BucketCache.doDrain` (the method the BucketCache writer threads call for every batch). This is the main enforcement point. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — after each writer batch, if the allocator's used bytes exceed `floor(totalSize × acceptfactor)` the cache evicts blocks (LRU) until each bucket-size class is down to `minfactor` occupancy. So the bytes held in the BucketCache peak at about `acceptfactor × capacity`, plus at most one drain batch. For a file-backed IOEngine this also bounds the disk blocks the cache file takes up. This is a soft watermark below the hard size `hbase.bucketcache.size`. With the `offheap` engine the direct memory is allocated in full at startup, so process memory does not follow it (see A2/A4). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.bucketcache.acceptfactor` (configuration key, no placeholder).
- Kind: configuration key.
- First declared: [`BucketCache.java:130`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L130), `static final String ACCEPT_FACTOR_CONFIG_NAME = "hbase.bucketcache.acceptfactor"`.
- Default: Java constant `DEFAULT_ACCEPT_FACTOR = 0.95f` (BucketCache.java:148). The key has **no entry** in `hbase-common/src/main/resources/hbase-default.xml` (`grep acceptfactor` finds nothing), so the Java default always wins unless the key is set in `hbase-site.xml`.
- Read: `onConfigurationChange` at BucketCache.java:954 (`conf.getFloat(ACCEPT_FACTOR_CONFIG_NAME, DEFAULT_ACCEPT_FACTOR)`). The constructor calls it at BucketCache.java:346.
- Validated: by `sanityCheckConfigs` (BucketCache.java:427-432). The value must be in [0, 1] and must be ≥ `hbase.bucketcache.minfactor` (default 0.85, :145). A bad value throws `IllegalArgumentException` from the constructor, so the RegionServer fails to create its block cache.
- Unit: dimensionless fraction of the allocator's total size. The limit in bytes is `acceptableSize() = (long) Math.floor(bucketAllocator.getTotalSize() * acceptableFactor)` (BucketCache.java:1044-1049). The multiplication is long×float, so it is done in float precision.
- Related keys that make up the limit:
  - `hbase.bucketcache.size`: capacity in MB, `HConstants.BUCKET_CACHE_SIZE_KEY`, read by `MemorySizeUtil.getBucketCacheSize`, MemorySizeUtil.java:350-358.
  - `hbase.bucketcache.bucket.sizes`: BlockCacheFactory.java:233. The bucket sizes set `totalSize = floor(capacity / (4 × largest bucket size)) × (4 × largest bucket size)` (BucketAllocator.java:323-341).
  - `hbase.bucketcache.minfactor`: the level eviction goes down to (BucketCache.java:131, :955).
- How to set: in `hbase-site.xml` of the RegionServer, which is the process that owns the block cache (built in `BlockCacheFactory.createBucketCache`, BlockCacheFactory.java:211-264, only when `hbase.bucketcache.ioengine` is set). The key is also **online-changeable**: `update_config '<server>'` / `update_all_config` → `ConfigurationManager.registerObserver` propagates to children (ConfigurationManager.java:78-84). `HStore.registerChildren` registers the `CacheConfig` (HStore.java:2210), `CacheConfig.registerChildren` registers the block cache (CacheConfig.java:498), and `CombinedBlockCache.onConfigurationChange` (CombinedBlockCache.java:465-467) passes it on to `BucketCache.onConfigurationChange` (:953-967). The source comment at :936-940 credits HBASE-29249. A restart also works and is what the procedures below use, so that each run starts with a fresh cache file.

**A2. What it caps.**
- Resource: the bytes held in the L2 BucketCache, measured as the BucketAllocator's `usedSize` (BucketAllocator.java:321, :438-440). `usedSize` counts the *slot size* of the bucket-size class for every allocated block (`usedSize += bucketSizes[bsi.sizeIndex()]`, :468; decrement at :490).
- Quantity compared: `long used = bucketAllocator.getUsedSize()` (BucketCache.java:1550) against `acceptableSize()`.
- The same value is published as the RegionServer metric `l2CacheSize` (`BucketCache.getCurrentSize()` returns `bucketAllocator.getUsedSize()`, BucketCache.java:2000-2005; `MetricsRegionServerWrapperImpl.getL2CacheSize`, :355-357).
- How this maps to physical resources depends on the IOEngine (`getIOEngineFromName`, BucketCache.java:496-523):
  - `file:`/`files:` (`FileIOEngine`): a non-persistent cache deletes any old file (FileIOEngine.java:64-75), then creates the file with `RandomAccessFile.setLength(sizePerFile)` (:93-96), which gives a **sparse** file on ext4/xfs. Disk blocks are allocated only where `write()` puts data (:242-246), and freed slots are never punched out. So the cache file's allocated bytes (`du`, `stat %b`) equal the high-water mark of the region ever written. Because the allocator reuses buckets it already holds before taking untouched ones (see A3 step 6), that high-water mark follows the peak `usedSize`. **This physical resource (local disk) follows acceptfactor.**
  - `offheap` (`ByteBufferIOEngine`): `ByteBuffer.allocateDirect` for the whole capacity at construction (ByteBufferIOEngine.java:72, ByteBufferArray.java:55-82). The JDK zeroes direct buffers on allocation, so RSS and direct-memory use are ≈ `hbase.bucketcache.size` from startup, whatever acceptfactor is. In this case acceptfactor caps how much of the preallocated region holds cached data, not process memory.
  - `mmap:`/`pmem:`: file mappings. Touched pages behave like the file case. Not used below.

**A3. Mechanism.**
1. A data block read with block caching on goes to `CombinedBlockCache.cacheBlock`. Non-meta blocks go to L2 (CombinedBlockCache.java:71-78), then to `BucketCache.cacheBlockWithWait` → `cacheBlockWithWaitInternal` (BucketCache.java:567-630). That puts the block in the on-heap `ramCache` and offers it to one of `hbase.bucketcache.writer.threads` (default 3) queues of length `hbase.bucketcache.writer.queuelength` (default 64) (BlockCacheFactory.java:229-231). If the offer fails, the block is dropped (`failInsert`, :621-624).
2. Each `WriterThread.run` takes a batch with `getRAMQueueEntries` (take + `drainTo`, at most 64 entries) and calls `doDrain(entries, metaBuff)` (BucketCache.java:1339-1352, :1441).
3. For each entry, `RAMQueueEntry.writeToCache` calls `alloc.allocateBlock(len)` (BucketCache.java:2160). `len` = block bytes + 13 bytes metadata (`HFileBlock.getSerializedLength`, HFileBlock.java:1984-1988; `BLOCK_METADATA_SPACE`, :246). It then writes the bytes to the IOEngine at that offset.
   - `BucketAllocator.allocateBlock` (BucketAllocator.java:455-470) rounds up to a bucket-size class. It throws `CacheFullException` if that class has no free slot and no completely free bucket can be taken.
   - `doDrain` catches `CacheFullException` and calls `freeSpace("Full!")`, or sleeps 50 ms if a free is already running, then retries (BucketCache.java:1491-1497). **This is the hard limit at 100 % of `totalSize`, and it does not depend on acceptfactor.**
4. After the whole batch is written, synced and put into `backingMap` (:1504-1546), the check runs: [`BucketCache.java:1551`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L1551) `if (used > acceptableSize()) { freeSpace("Used=" + used + " > acceptable=" + acceptableSize()); }`.
   - True branch: eviction (step 5).
   - False branch: nothing happens, and the cache keeps filling.
5. `freeSpace` (BucketCache.java:1139-1318):
   - Single-flight: `freeSpaceLock.tryLock()`, so if another free is running it returns at once (:1144-1146).
   - `calculateBytesToFree` (:1109-1131) works per bucket-size class: `freeGoal = max(1, floor(totalCount_i × (1 − minFactor)))` slots, and it frees `itemSize × (freeGoal − freeCount)` where a class is short. **So acceptfactor is the trigger and minfactor is the level eviction goes down to.**
   - Blocks are then evicted, first orphans and cold files, then by LRU within the single/multi/memory priority groups (`BucketEntryGroup.free`, :2083-2100). Then comes a second pass with `extrafreefactor` if a class is still above threshold (:1283-1293), and then `freeEntireBuckets` (:1300).
   - Eviction releases the `BucketEntry`. The slot goes back to the allocator in `freeBucketEntry` → `bucketAllocator.freeBlock` (BucketCache.java:820-823) once the entry's reference count drops to 0. A block that an RPC is still reading is skipped (`evictBucketEntryIfNoRpcReferenced`, :929-934).
6. Slot reuse (why the disk high-water mark follows `used`):
   - `BucketSizeInfo.allocateBlock` uses one of the class's own buckets that has free space (`freeBuckets.lastKey()`) first. It takes a new completely free bucket from another class only when the class has none (BucketAllocator.java:203-219).
   - Freed slots put their bucket back into `freeBuckets` (:249-259).
   - So after the first eviction, new blocks go into slots that were already written, and untouched parts of the file are not written as long as `used` stays below the earlier peak.

Bypasses and overshoot:
- (a) The check runs only once per batch. Between checks `used` can rise by up to W × Q slots (W writer threads × Q queue length; defaults 3 × 64 = 192 slots ≈ 12.8 MB with 66 560-byte slots).
- (b) `freeSpace` returns at once if another free holds the lock.
- (c) RPC-referenced blocks cannot be evicted, and freeing is deferred until their reference count is 0.
- (d) `freeSpace` frees by per-class minFactor goals and returns early if every class already meets its goal (`bytesToFreeWithoutExtra <= 0`, :1151-1153). With several bucket-size classes and large per-bucket waste, global `used` can then stay above the acceptable size.
- (e) acceptfactor = 1.0 turns the check off in practice (`used` cannot exceed `totalSize`). The limit is then only the `CacheFullException` path.
- (f) Changing acceptfactor online does not release disk blocks already allocated in a file engine.

A second consumer of the same limit: `blockFitsIntoTheCache` (BucketCache.java:2557-2564) stops HFile prefetch once `used + block > acceptableSize()` (HFilePreadReader.java:109-115). Prefetch is off by default and not exercised below.

**A4. Other consumers.**
- Offheap engine: the direct memory for the whole capacity is allocated at startup (ByteBufferIOEngine.java:72, ByteBufferArray.java:55-82). Process memory follows `hbase.bucketcache.size`, not acceptfactor.
- `ramCache` (on-heap, blocks waiting for a writer). It is bounded by writer queues × queue length, not by acceptfactor (BucketCache.java:603-630).
- `backingMap` (on-heap, `ConcurrentHashMap` sized for `capacity/blockSize`, :370) and `blocksByHFile`. Both grow with the number of cached blocks, so they follow acceptfactor indirectly.
- L1 on-heap LRU cache for index/bloom/meta blocks (`hfile.block.cache.size`).
- Persistence file (`hbase.bucketcache.persistent.path`) when persistence is on.
- Internal fragmentation: `usedSize` counts the full slot size, so the bytes actually written are ≤ `used`. Per-bucket waste (`bucketCapacity % itemSize`) is never counted as used.
- Everything else in the RegionServer (memstores, WAL, HFiles on `hbase.rootdir`) is outside this constraint.

**A5. Evidence beyond the source.**
- `RELEASENOTES.md` in the tree, entry for [HBASE-18533](https://issues.apache.org/jira/browse/HBASE-18533) "Expose BucketCache values to be configured". It lists `hbase.bucketcache.acceptfactor` as "Acceptable size of cache (no evictions if size < acceptable)" and `hbase.bucketcache.minfactor` as "when evicting, evict until size < min".
- [HBASE-29249](https://issues.apache.org/jira/browse/HBASE-29249), cited in the source javadoc (BucketCache.java:936-940), made these keys dynamically configurable.
- Existing tests check only that the config is propagated and validated (`TestBucketCache.testValidBucketCacheConfigs` / `testInvalidAcceptFactorConfig`, TestBucketCache.java:539-575). No existing test measures occupancy against acceptfactor.

## B. Verification solution

**B1. Claim under test.** With every other setting fixed, the peak bytes held in the BucketCache (allocator `usedSize`, the `used` operand at BucketCache.java:1551, and `l2CacheSize`) rise from `floor(totalSize × acceptfactor)` to at most one drain batch above it, and stay below `totalSize` whenever acceptfactor < 1. With a file-backed IOEngine, the allocated disk bytes of the cache file follow the same peak (within about 3 % plus one bucket). The claim is wrong if:
- the peak at acceptfactor 0.30 is not clearly below the peak at 0.95 (it should be about 0.32× as large), or
- the file's allocated bytes are about the same across acceptfactor values while `hbase.bucketcache.size` moves them.

### B2. Unit tier

**B2a. Environment and build.**
- Linux host, JDK 8 (or 11), Maven ≥ 3.5.
- Copy the tree to local disk and work only there: `rsync -a ~/hbase-2.6.7/ /mydata/acf-s4/hbase-src/`. `/mydata` must be local ext4 or xfs (check with `df -T /mydata`) with ≥ 2 GB free.
- Build: `cd /mydata/acf-s4/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- New test file: `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestAcceptFactorProbe.java`. It must be in this package to see package-private `freeSpace` and `ramCache`.
- JVM options: surefire's default argLine (`-Xmx2200m`, pom.xml:728-743). Nothing extra is needed because the file engine uses no direct memory for the cache.

```java
package org.apache.hadoop.hbase.io.hfile.bucket;

import java.io.File;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils.HFileBlockPair;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG) @Tag(MediumTests.TAG)
public class TestAcceptFactorProbe {
  static final int SLOT = 66560;               // single bucket size (64K + 1K, multiple of 256)
  static final class ProbeCache extends BucketCache {
    final AtomicLong maxUsedAtCheck = new AtomicLong(), usedChecks = new AtomicLong(),
      fullCalls = new AtomicLong();
    ProbeCache(String eng, long cap, Configuration c) throws java.io.IOException {
      super(eng, cap, 65536, new int[] { SLOT }, 1 /*writer threads*/, 64 /*queue*/, null,
        60000, c);
    }
    @Override void freeSpace(String why) {     // called from doDrain:1552 and :1494
      if (why.startsWith("Used=")) {            // exact 'used' at the check
        long u = Long.parseLong(why.substring(5, why.indexOf(' ')));
        maxUsedAtCheck.accumulateAndGet(u, Math::max); usedChecks.incrementAndGet();
      } else if (why.startsWith("Full!")) { fullCalls.incrementAndGet(); }
      super.freeSpace(why);
    }
  }
  static long allocatedBytes(String f) throws Exception {   // st_blocks * 512
    Process p = new ProcessBuilder("stat", "-c", "%b %B", f).start();
    String[] s = new java.util.Scanner(p.getInputStream()).nextLine().trim().split(" ");
    p.waitFor(); return Long.parseLong(s[0]) * Long.parseLong(s[1]);
  }
  @Test public void probe() throws Exception {
    float af = Float.parseFloat(System.getenv().getOrDefault("PROBE_AF", "0.95"));
    float mf = Float.parseFloat(System.getenv().getOrDefault("PROBE_MF", "0.25"));
    long capMiB = Long.parseLong(System.getenv().getOrDefault("PROBE_CAP_MIB", "256"));
    String eng = System.getenv().getOrDefault("PROBE_ENGINE", "file");
    String dir = System.getenv().getOrDefault("PROBE_DIR", "/mydata/acf-s4/unit");
    new File(dir).mkdirs();
    String f = dir + "/probe.cache";
    Configuration c = HBaseConfiguration.create();
    c.setFloat("hbase.bucketcache.acceptfactor", af);
    c.setFloat("hbase.bucketcache.minfactor", mf);
    c.setLong("hbase.bucketcache.queue.addition.waittime", 30000); // no dropped inserts
    ProbeCache bc = new ProbeCache(eng.equals("file") ? "file:" + f : "offheap",
      capMiB * 1024 * 1024, c);
    long total = bc.getAllocator().getTotalSize();
    long nBlocks = 3 * total / SLOT;            // 3x the cache
    long maxSampled = 0;
    for (long i = 0; i < nBlocks; i += 32) {
      for (HFileBlockPair p : CacheTestUtils.generateHFileBlocks(65536, 32)) {
        bc.cacheBlock(p.getBlockName(), p.getBlock(), false, true);
      }
      maxSampled = Math.max(maxSampled, bc.getCurrentSize());
    }
    while (!bc.ramCache.isEmpty()) Thread.sleep(100);
    Thread.sleep(1000);
    long alloc = eng.equals("file") ? allocatedBytes(f) : -1;
    System.out.println("PROBE engine=" + eng + " af=" + af + " mf=" + mf + " capMiB=" + capMiB
      + " total=" + total + " acceptable=" + bc.acceptableSize() + " blocksOffered=" + nBlocks
      + " maxUsedAtCheck=" + bc.maxUsedAtCheck + " usedChecks=" + bc.usedChecks
      + " fullCalls=" + bc.fullCalls + " maxSampled=" + maxSampled
      + " finalUsed=" + bc.getCurrentSize() + " evictions=" + bc.getStats().getEvictionCount()
      + " evictedBlocks=" + bc.getStats().getEvictedCount()
      + " failedInserts=" + bc.getStats().getFailedInserts()
      + " allocFail=" + ((BucketCacheStats) bc.getStats()).getAllocationFailCount()
      + " fileAllocatedBytes=" + alloc + " fileApparent=" + new File(f).length());
    bc.shutdown();
    new File(f).delete();
  }
}
```

> **Amendment A1 (2026-12-08, stage-4 design audit, before any reading; B2a, B2e, B3a, B3e, B4 — environment and commands only, no prediction changed).**
> The filed commands would break the shared node set-up, so stage 4 runs them as follows on node `pc72`:
> - Every path `/mydata/acf-s4/...` becomes the per-case run folder `/mydata/jingsong-s4-hbase/hbase.bucketcache.acceptfactor-doDrain-acceptableSize-run1/` (source copy `src/`, unit scratch `unit/`, cluster `cluster/`, harness `harness/`).
> - Source: `copy-source.sh pc72:/mydata/jingsong-s4-hbase/hbase.bucketcache.acceptfactor-doDrain-acceptableSize-run1/src` (the repository's `systems/hbase/source/`, rel/2.6.7), not `rsync ~/hbase-2.6.7`.
> - **No `mvn install` and no full build** (it would overwrite the node's shared `~/.m2` 2.6.7 artifacts). Unit tier: the probe is copied into the source copy and run with `mvn -B -pl hbase-server test -Dtest=TestAcceptFactorProbe -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false` (online Maven; dependencies from `~/.m2`), one surefire run per arm; the filed `-Dsurefire.firstPartGroups=…` is dropped (not needed with `-Dtest`). Surefire JVM: `-Xmx2200m -Xms1000m -enableassertions`, Parallel GC (pom `hbase-surefire.argLine`), JDK 8 `1.8.0_514`.
> - Cluster tier: a copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7 against Hadoop 3.4.3, `-Dhadoop.profile=3.0`) at `/mydata/jingsong-s4-hbase/hbase.bucketcache.acceptfactor-doDrain-acceptableSize-run1/cluster/hbase`, conf in `/mydata/jingsong-s4-hbase/hbase.bucketcache.acceptfactor-doDrain-acceptableSize-run1/cluster/conf`. `start-hbase.sh`/`stop-hbase.sh` need ssh to localhost, which fails on these nodes: the daemons start with `hbase-daemon.sh start zookeeper|master|regionserver` and stop with `hbase master stop --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid to exit. `jps` checks become `ps -eo user,pid,comm | awk '$3=="java"'`. Readiness = "Master has completed initialization" in the master log plus the RegionServer's JMX `regionCount` (≥ 3 regions: hbase:meta, hbase:namespace, TestTable) instead of `status` in the shell.
> - Ports (no clash with other work on the node): ZooKeeper 2191, master 16101 (UI 16111), RegionServer 16121 (UI 16131).
> - `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64` is exported in every node shell; `hadoop` stays off `PATH`.
> - Cleanup (B4, B3e step 5): instead of `rm -rf` of the run folder, the run folder is **trimmed** (source copy, distribution copy, data, cache files and `target/` deleted; logs, conf, harness and readings kept) and nothing is left running.
> - The node lock `/mydata/s4/NODE-LOCK` is held for this case by the coordinator; every script checks it names `o39`.
> - Harness: `experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/harness/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous/` (`TestAcceptFactorProbe.java`, `unit-run.sh`, `cluster-run.sh`, `sample.py`, `analyze.py`, `known-answer/make.py`).


> **Amendment A2 (2026-12-08, stage-4 audit, before any reading; B2a, B2d, B2e — unit procedure).**
> - The probe is the filed class with these additions only (no change to the workload or the cache settings): `fileAllocatedT0`
>   (st_blocks × 512 of the cache file right after construction: the sparse-file check B2g row 3 asks for), `minUsedAtCheck`,
>   the probe's `serializedLength` of the generated blocks, a label, and the scratch directory from `PROBE_DIR`
>   (`<run folder>/unit/scratch`). It prints one `PROBE` line per arm.
> - **Arms (fixed order, one surefire JVM each):** U01 (0.95, 256), U02 (0.30, 256), U03 (0.60, 256), U04 (1.00, 256), U05 (0.95, 128),
>   then the reverse U06 (0.95, 128), U07 (1.00, 256), U08 (0.60, 256), U09 (0.30, 256), U10 (0.95, 256); then the B2e step-4 scope arm
>   U11 (`PROBE_ENGINE=offheap`, 0.30, 256), which is **run** (not optional) and banded on the operand only. `PROBE_MF=0.25` in every arm.
> - No warm-up arm: this design takes no heap reading (the observables are allocator counters, exact, and the file's st_blocks),
>   so the first-baseline noise of earlier cases does not apply.

**B2b. Knobs.**
- `PROBE_AF` (sets `hbase.bucketcache.acceptfactor` in the test's Configuration) ∈ {0.30, 0.60, 0.95 (default), 1.00}. These span the useful range, and 1.00 turns the soft check off so the hard capacity takes over.
- Fixed: `PROBE_MF` = 0.25. It has to be ≤ every acceptfactor tested (sanity check, :431), and it isolates acceptfactor.
- Fixed: capacity 256 MiB, a single bucket size of 66 560, 1 writer thread, queue 64.
- Control knob: `PROBE_CAP_MIB=128` with acceptfactor 0.95.
- Optional scope run: `PROBE_ENGINE=offheap` with acceptfactor 0.30 (the operand only; the file column is -1).

**B2c. Workload.**
- `generateHFileBlocks(65536, 32)` yields DATA blocks whose serialized length is 65 536 + 13 = 65 549 ≤ 66 560, so every block takes one slot.
- Capacity sizing: bucket capacity = 4 × 66 560 = 266 240 B. 256 MiB / 266 240 = 1008 buckets, so `totalSize` = 268 369 920 B = 4032 slots.
- The test offers 3 × 4032 = 12 096 distinct blocks, so it passes the acceptable size and the full capacity several times.
- Blocks are offered with `wait=true` and a 30 s addition wait, so none are dropped.

**B2d. Observables and instruments.**
- `maxUsedAtCheck`: the exact `used` operand each time the check at :1551 fires, taken from the `why` string through the `freeSpace` override.
- `usedChecks` and `fullCalls`: how often each eviction trigger fired.
- `maxSampled`: `getCurrentSize()` polled from the test thread after every 32 blocks. This is a lower bound.
- `acceptable`: `acceptableSize()`.
- `evictions` / `evictedBlocks`, `failedInserts`, `allocFail`.
- `fileAllocatedBytes`: `stat %b×%B` of the cache file at the end. Allocated blocks never shrink, so this is the high-water mark.
- Cannot be seen directly: `used` in the middle of a batch. Its maximum is the value at the check, because `used` only rises inside a batch with one writer thread.

**B2e. Procedure.**
1. Build as in B2a. Add the test file.
2. For each run `(AF, CAP)` in the order (0.95,256), (0.30,256), (0.60,256), (1.00,256), (0.95,128), and then once more in reverse order, run:
   `cd /mydata/acf-s4/hbase-src && PROBE_AF=$AF PROBE_CAP_MIB=$CAP PROBE_DIR=/mydata/acf-s4/unit mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestAcceptFactorProbe#probe -Dsurefire.firstPartGroups=org.apache.hadoop.hbase.testclassification.MediumTests 2>&1 | tee /mydata/acf-s4/unit-$AF-$CAP.log`
3. Pull out the result: `grep -h '^PROBE' hbase-server/target/surefire-reports/*TestAcceptFactorProbe*-output.txt /mydata/acf-s4/unit-*.log`.
4. Optional: `PROBE_ENGINE=offheap PROBE_AF=0.30` (needs no extra flags at 256 MiB if `-XX:MaxDirectMemorySize` is not limiting; otherwise add `-DargLine="-XX:MaxDirectMemorySize=512m"`).
5. `rm -rf /mydata/acf-s4/unit`.

**B2f. Predictions.** All rows are 256 MiB (`totalSize` 268 369 920 B, 4032 slots), with overshoot of at most 1 writer × 64 slots = 4 259 840 B.

| AF | acceptable (B) | maxUsedAtCheck (B) | usedChecks | fileAllocatedBytes |
|---|---|---|---|---|
| 0.30 | ≈ 80 510 976 | 80.54 M – 84.73 M (1210–1273 slots) | > 0 (several) | ≈ 80.7 M – 84.9 M (303–319 buckets × 266 240), ±3 % |
| 0.60 | ≈ 161 021 952 | 161.08 M – 165.27 M | > 0 | ≈ 161 M – 166 M |
| 0.95 | ≈ 254 951 424 | 254.99 M – 259.18 M | > 0 | ≈ 255 M – 260 M |
| 1.00 | 268 369 920 | 0 (check never fires) | 0, `fullCalls` > 0 | ≈ 268.4 M (all slots) |
| 0.95, 128 MiB | ≈ 127 475 712 | 127.53 M – 131.72 M | > 0 | ≈ 128 M – 132 M |

In every AF < 1 run:
- After each eviction, `used` falls to ≤ 1008 slots (67 092 480 B = 0.25 × total), so `finalUsed` ∈ [~67 M, acceptable + 4.3 M].
- `evictedBlocks` > 0.
- `allocFail` = 0 and `failedInserts` = 0.
- The ratio maxUsedAtCheck / acceptable lies in [1.0, 1.06] for 0.30, and is ≤ 1.02 for 0.95.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| maxUsedAtCheck within [acceptable, acceptable + 64 slots] for each AF < 1, scaling about 0.30 : 0.60 : 0.95, and fileAllocatedBytes following it | Claim confirmed at unit level |
| maxUsedAtCheck well above acceptable + 64 slots (for example ≥ 2× at AF 0.30) | Claim wrong: the check does not bound occupancy, or the overshoot analysis in A3 is wrong |
| fileAllocatedBytes ≈ capacity at AF 0.30 while maxUsedAtCheck ≈ 0.30 × total | Logical cap holds but disk does not follow it: allocator reuse (A3 step 6) is wrong, or the filesystem does not make sparse files (check `fileAllocatedBytes` right after construction) |
| usedChecks = 0 and maxSampled ≈ total at AF < 1 | Check never fires: the configuration did not apply (check the "Instantiating BucketCache with acceptableFactor" log line) |
| AF 1.00 does not reach 4032 slots, or 128 MiB does not halve the peak | Control failed: the workload does not fill the cache; result inconclusive |
| failedInserts or allocFail > 0 | Workload problem (dropped or too-large blocks); rerun with a longer wait |

> **Amendment A3 (2026-12-08, stage-4 audit, before any reading; B2b, B2f, B2g — frozen unit bands and verdict words).**
> *Copies and overshoot counted from source.* (1) A writer's batch is `take()` plus `drainTo()` (BucketCache.java:1565-1573): the
> `take()` frees one queue place before `drainTo`, so a batch holds up to **Q + 1 = 65** entries, not 64. The check runs once per batch
> (:1550-1553) and, with one writer thread, `used` only rises inside a batch, so the largest `used` at a firing check is
> `(floor(acceptable / 66,560) + 65) × 66,560` B. (2) Every generated block serialises to 65,549 B (65,536 + 13 B metadata) and takes
> exactly one 66,560-B slot; no other byte is written to the cache file (non-persistent `FileIOEngine` writes only at allocated
> offsets, FileIOEngine.java:58-100). (3) A bucket is 266,240 B = 65 pages of 4 KiB; its four slots start 66,560 B apart and each writes
> 65,549 B, so the gaps (1,011 B) are smaller than a page and a bucket whose four slots were written has all 65 pages allocated. Buckets
> are filled from the top (`freeBuckets.lastKey()`, slot `freeList[--freeCount]`), and a bucket freed by eviction is re-appended to
> `freeBuckets` and refilled before any untouched bucket (BucketAllocator.java:203-219, 249-259), so the file's physical bytes are the
> touched buckets × 266,240 B ≈ the peak `used`. (4) `acceptableSize()` is `(long) Math.floor(totalSize × acceptableFactor)` in float
> precision (:1044-1049); the exact values are below.
>
> | Arm(s) | capacity | AF | totalSize | acceptable | maxUsedAtCheck band [lo, hi] (slots) | fileAllocatedBytes band |
> |---|---|---|---|---|---|---|
> | U02, U09, U11 | 256 MiB | 0.30 | 268,369,920 | 80,510,976 | [80,537,600, 84,797,440] (1210–1274) | [78,121,472, 87,544,012] (file arms) |
> | U03, U08 | 256 MiB | 0.60 | 268,369,920 | 161,021,952 | [161,075,200, 165,335,040] (2420–2484) | [156,242,944, 170,360,627] |
> | U01, U10 | 256 MiB | 0.95 | 268,369,920 | 254,951,424 | [254,991,360, 259,251,200] (3831–3895) | [247,341,619, 267,162,828] |
> | U05, U06 | 128 MiB | 0.95 | 134,184,960 | 127,475,712 | [127,528,960, 131,788,800] (1916–1980) | [123,703,091, 135,808,000] |
> | U04, U07 | 256 MiB | 1.00 | 268,369,920 | 268,369,920 | check never fires: `usedChecks` = 0, `maxUsedAtCheck` = 0 | [0.97 × totalSize = 260,318,822, 268,435,456 + 65,536] |
>
> The physical band is `[0.97 × lo, 1.03 × ceil(hi_slots / 4) × 266,240 + 65,536]`: ±3 % as filed for page and partial-bucket effects,
> plus 64 KiB for ext4 extent blocks (order 35 measured + 4,096 B). Instrument resolution: allocator counters exact; st_blocks
> 512 B. Further frozen checks, every arm: surefire 1 run / 0 failures / 0 errors; the arm's settings and `total`, `acceptable` equal the
> table (this is the evidence that the AF applied); `blocksOffered` = 3 × slots; `serializedLength` ≤ 66,560; `failedInserts` = 0 and
> `allocFail` = 0; file arms `fileAllocatedT0` ≤ 65,536 and apparent = capacity. AF < 1 arms: `usedChecks` > 0 and `evictedBlocks` > 0
> (the disallow branch fired), `maxUsedAtCheck` in band, `maxSampled` ≤ hi. AF 1.00 arms: `fullCalls` > 0 and `evictedBlocks` > 0.
> **Recorded only** (not banded; side observations): `finalUsed` (the filed "[~67 M, acceptable + 4.3 M]": eviction counts 65,549 B per
> block against a goal in 66,560-B slots, so `used` after a free can sit a few slots below 1008), `minUsedAtCheck`, `fullCalls` at AF < 1,
> `evictions`, the ratio `maxUsedAtCheck / acceptable` (the filed [1.0, 1.06] and ≤ 1.02 are implied by the bands: ≤ 1.0532 at 0.30,
> ≤ 1.0169 at 0.95), `fileAllocatedBytes / maxUsedAtCheck`.
>
> *Unit verdict words* (the first that applies; `analyze.py unit`): **Invalid** — a validity check above fails (no PROBE line, settings or
> totals differ, non-sparse file, failed inserts or allocation failures). **Refuted — does not cap** — at AF < 1 `maxUsedAtCheck` or
> `maxSampled` above hi, or the check never fires while the cache fills past hi, or the file's physical bytes above the band and ≥ 0.9 ×
> totalSize (B2g row 3: disk does not follow). **Not confirmed** — the limit or a control was not reached (`usedChecks` or `evictedBlocks`
> = 0 at AF < 1 without the cache filling; AF 1.00 without `fullCalls` or with physical < 0.97 × totalSize). **Partial — caps** — any other
> banded check missed. **Confirmed — caps** — every check met: B2g row 1 (the peak follows 0.30 : 0.60 : 0.95, bounded by acceptable +
> one batch, physical bytes following), with both controls (AF 1.00 fills the cache; 128 MiB halves the peak) and the reverse-order repeat.

**B2h. Controls.**
- AF = 1.00 (no soft cap): the peak should be the hard capacity (`CacheFullException` path, :1491-1494). This shows the workload is large enough to fill the cache.
- 128 MiB at AF 0.95: a known cap (capacity) moves the peak, so the instrument responds.
- Same block generator, block count (3 × slots), writer count and minfactor in every run.
- `allocFail` = 0 shows that every block fits the single 66 560 slot class, so per-class effects cannot hide the result.
- Fresh file per run: the engine deletes the old file (FileIOEngine.java:64-75), and the test deletes it at the end as well.
- Runs are repeated in reverse order to rule out order effects.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, pseudo-distributed HBase on the **local filesystem**. Daemons: HMaster, one HRegionServer and an HBase-managed ZooKeeper (`HBASE_MANAGES_ZK=true`).
- RAM: ≥ 8 GB free. Disk: ≥ 8 GB free on local ext4/xfs `/mydata`.
- Build:
  - `cd /mydata/acf-s4/hbase-src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `mkdir -p /mydata/acf-s4/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/acf-s4/dist`
  - `HB=/mydata/acf-s4/dist/hbase-2.6.7`
- `$HB/conf/hbase-env.sh`:
  ```
  export JAVA_HOME=<jdk8>
  export HBASE_HEAPSIZE=2G
  export HBASE_LOG_DIR=/mydata/acf-s4/logs
  export HBASE_PID_DIR=/mydata/acf-s4/pids
  export HBASE_MANAGES_ZK=true
  # offheap scope run only:
  # export HBASE_OFFHEAPSIZE=1G
  ```
- `$HB/conf/hbase-site.xml`:
  ```xml
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file:///mydata/acf-s4/root</value></property>
  <property><name>hbase.wal.dir</name><value>file:///mydata/acf-s4/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>/mydata/acf-s4/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>/mydata/acf-s4/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.bucketcache.ioengine</name><value>file:/mydata/acf-s4/bc/bucket.cache</value></property>
  <property><name>hbase.bucketcache.size</name><value>512</value></property>
  <property><name>hbase.bucketcache.bucket.sizes</name><value>66560</value></property>
  <property><name>hbase.bucketcache.minfactor</name><value>0.25</value></property>
  <property><name>hbase.bucketcache.acceptfactor</name><value>AF</value></property>
  ```
  `mkdir -p /mydata/acf-s4/{bc,logs,pids,tmp,zk}`.
- `$HB/conf/log4j2.properties`: add `logger.bc.name = org.apache.hadoop.hbase.io.hfile.bucket.BucketCache` and `logger.bc.level = DEBUG`. This gives the "Free started because "Used=… > acceptable=…"" lines (BucketCache.java:1157-1161). It also logs one "Caching key=" line per block, so expect about 100 MB of logs per run.
- Ports 2181, 16000, 16010, 16020 and 16030 must be free (`ss -ltn`).

**B3b. Knobs.**
- `hbase.bucketcache.acceptfactor` in `hbase-site.xml` ∈ {0.95, 0.30, 0.60, 1.00}, run in that order and then repeated in reverse.
- Each change is applied with a full restart (`stop-hbase.sh; start-hbase.sh`). A restart recreates an empty sparse cache file, which `update_config` would not do.
- Control: `hbase.bucketcache.size=256` at AF 0.95.
- Optional scope run: `hbase.bucketcache.ioengine=offheap` with `HBASE_OFFHEAPSIZE=1G`, at AF 0.30 and AF 0.95.
- Fixed: minfactor 0.25 (≤ all AF), single bucket size 66560, 3 writer threads × 64 queue (defaults).

**B3c. Workload.**
1. Load once (the data persists across restarts): `$HB/bin/hbase pe --nomapred --rows=10000000 --valueSize=100 --compress=NONE --blockEncoding=NONE sequentialWrite 1`.
   - Each cell is about 26 B row + "info0"/"0" + 100 B value ≈ 150 B, so the table holds ≈ 1.5 GB of HFile data in ≈ 23 000 data blocks of 64 KB.
   - A 64 KB block that closes on a ~150 B cell serializes to ≤ 65 536 + 150 + 33 header + 13 meta < 66 560, so it fits the single slot class.
2. Then in `hbase shell`: `flush 'TestTable'`, `major_compact 'TestTable'`. Wait until the RS UI shows no compaction running.
3. Per run: `$HB/bin/hbase pe --nomapred --rows=10000000 scan 1`, twice. The scan has `cacheBlocks=true` (PE default) and reads every data block, ≈ 1.5 GB ≈ 2.9 × the 512 MiB cache per pass. Index and bloom blocks go to L1 (CombinedBlockCache.java:73-75).
4. Capacity arithmetic: 512 MiB / 266 240 = 2016 buckets, `totalSize` 536 739 840 B (8064 slots). Each pass offers about 23 000 blocks, so the acceptable size (≤ 510 MB) is passed and eviction fires several times per pass.
5. Duration: the load takes ~15–30 min once; each scan pass takes a few minutes.

**B3d. Observables and instruments.**
- `l2CacheSize` (= `used`), `l2CacheFreeSize`, `l2CacheCount`, `l2CacheEvictionCount` from `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`, sampled every 1 s.
- Cache file allocated and apparent bytes: `stat -c '%b %B %s' /mydata/acf-s4/bc/bucket.cache`, sampled every 1 s, plus `du -B1` at the end.
- Exact check-time `used` values: `grep -o 'Used=[0-9]*' $HBASE_LOG_DIR/hbase-*-regionserver-*.log | sort -t= -k2 -n | tail -1`.
- Startup lines to check: "Instantiating BucketCache with acceptableFactor: …" and "Cache totalSize=536739840, buckets=2016, bucket capacity=266240".
- RS logStats line every 5 min (allocationFailCount, failedBlockAdditions).
- Offheap scope run: `VmRSS` from `/proc/<RS pid>/status` and `java.nio:type=BufferPool,name=direct` `MemoryUsed` via `/jmx?qry=java.nio:type=BufferPool,name=direct`.
- Sampler script (`/mydata/acf-s4/sample.sh $AF`):
  ```bash
  while true; do
    j=$(curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' \
        | grep -E '"l2Cache(Size|FreeSize|Count|EvictionCount)"' | tr -d ' \n')
    s=$(stat -c '%b %B %s' /mydata/acf-s4/bc/bucket.cache 2>/dev/null)
    echo "$(date +%s) $j $s"; sleep 1
  done >> /mydata/acf-s4/samples-$1.txt
  ```
- Cannot be seen directly: `used` between 1 s samples. The DEBUG "Used=" lines give the exact values at each check, and peaks between checks are bounded by A3 (a).

**B3e. Procedure.**
1. Build and configure as in B3a with AF = 0.95. `$HB/bin/start-hbase.sh`, then wait for `hbase shell` `status` to show 1 live server.
2. Load the data (B3c step 1). Flush, major compact and wait.
3. For each knob value:
   1. Edit `hbase.bucketcache.acceptfactor` (and the size or engine for control runs).
   2. `$HB/bin/stop-hbase.sh` and confirm with `jps` that HMaster, HRegionServer and HQuorumPeer are gone.
   3. `$HB/bin/start-hbase.sh` and wait for the RS.
   4. Check the startup log lines and that the cache file's allocated bytes are ≈ 0 (apparent 536 870 912).
   5. Start `sample.sh $AF &`.
   6. Run the two scan passes.
   7. Stop the sampler and record the final `stat`/`du`, the max `l2CacheSize`, the max "Used=" and `l2CacheEvictionCount`.
4. Run order: AF 0.95, 0.30, 0.60, 1.00, then size 256 @ 0.95, then the offheap scope runs (AF 0.30 and 0.95; for these, record VmRSS and direct MemoryUsed after the scans), then the same four AF values again in reverse.
5. Finish: `$HB/bin/stop-hbase.sh`, `jps` shows nothing left, then `rm -rf /mydata/acf-s4`.

> **Amendment A4 (2026-12-08, stage-4 audit, before any reading; B3a, B3c, B3d, B3e — cluster procedure; claim and predictions unchanged).**
> - `hbase-site.xml` also sets `hbase.regionserver.region.split.policy=DisabledRegionSplitPolicy` (the ≈ 1.5 GB table would split at
>   256 MiB under the default SteppingSplitPolicy; one region, one HFile after the major compaction) and `hbase.wal.provider=filesystem`,
>   plus the ports of A1. `hbase-env.sh`: `HBASE_HEAPSIZE=2G` (as filed; all three JVMs, CMS on JDK 8), `HBASE_OFFHEAPSIZE=1G` in the offheap
>   arms only. log4j2: `org.apache.hadoop.hbase.io.hfile.bucket.BucketCache` at DEBUG (as filed).
> - Load (B3c step 1) as filed: `hbase pe --nomapred --rows=10000000 --valueSize=100 --compress=NONE --blockEncoding=NONE sequentialWrite 1`,
>   then `flush`, `major_compact`, wait for `compaction_state` NONE and for one store file (the discharger removes the compacted files after
>   ~2 min).
> - Scans (B3c step 3): `hbase pe --nomapred --rows=10000000 --caching=1000 scan 1`, **two passes per arm**. `--caching=1000` is added
>   for time only: at PE's default caching of 30 a pass is ≈ 333,000 RPCs (order 35 measured ≈ 1.5 ms per RPC, ≈ 8 min per pass, 22 passes);
>   the RegionServer reads and caches the same data blocks in the same order whatever the client's caching, so the traced path is unchanged.
> - Observables (B3d): `sample.py loop 1` (cache file st_blocks × 512 and size, RegionServer JMX `l2Cache*` from `sub=Server`, direct
>   BufferPool, VmRSS) every 1 s; RegionServer log lines per pass: `Free started because "Used=…` (count and the largest `Used=` value),
>   `Free started because "Full!"`, `Caching key=`, `into the cache writers queue` (dropped inserts), and the allocation-failure WARN
>   `Most recent failed allocation after …` (instead of the 5-min logStats line, which a ≈ 3-min arm would not reach); `stat` and `du -B1` of
>   the cache file at time 0 and after a 10-s idle at the end.
> - **Arm order (B3e step 4, fixed):** A95 (file, 512, 0.95), A30 (0.30), A60 (0.60), A100 (1.00), S256 (file, 256 MiB, 0.95), O30 (offheap,
>   512, 0.30), O95 (offheap, 512, 0.95), then the reverse A100r, A60r, A30r, A95r. Every arm is a full restart with a fresh conf, which
>   also recreates an empty sparse cache file (FileIOEngine.java:64-75; the script also deletes it).

**B3f. Predictions.** All rows are 512 MiB (`totalSize` 536 739 840 B), with overshoot of at most 3 × 64 slots = 12 779 520 B.

| Run | max "Used=" / max l2CacheSize (B) | cache file allocated bytes at end | l2CacheEvictionCount |
|---|---|---|---|
| AF 0.30 | 161.0 M – 173.8 M (acceptable ≈ 161 021 952) | ≈ 161 M – 175 M | > 0 |
| AF 0.60 | 322.0 M – 334.8 M | ≈ 322 M – 336 M | > 0 |
| AF 0.95 | 509.9 M – 522.6 M | ≈ 510 M – 524 M | > 0 |
| AF 1.00 | = 536 739 840 (no "Used=" lines, only "Full!" frees) | ≈ 536.7 M | > 0 |
| size 256, AF 0.95 | 255.0 M – 267.7 M | ≈ 255 M – 268 M | > 0 |
| offheap AF 0.30 vs 0.95 | as in the AF rows above | n/a | > 0 |

More predictions:
- For each AF < 1 run, after every eviction `l2CacheSize` drops to ≈ 134 M (0.25 × total), then climbs back to the AF row's band.
- The 1 s sampled maximum is ≤ the "Used=" maximum.
- The ratio of file allocated bytes to peak `used` is in [0.97, 1.03]; written bytes per slot are ≈ 65.7 K of 66.56 K, and 4 KB pages span slot boundaries.
- Offheap scope run: direct `MemoryUsed` ≈ 536 870 912 + a few MB in both runs (within 2 % of each other), and VmRSS does not differ by more than ~100 MB. This is expected (A2) and is not a refutation.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Peak `used` and file allocated bytes sit in each AF row's band and scale about 0.30 : 0.60 : 0.95 : 1.00 | Claim confirmed: acceptfactor caps BucketCache occupancy and the disk the file engine uses |
| Peak `used` at AF 0.30 ≥ ~200 MB, or about the same as at AF 0.95 | Claim wrong: the check does not bound occupancy in the real RS |
| `used` follows AF but file allocated bytes at AF 0.30 ≈ capacity | Disk does not follow (allocator reuse assumption wrong, or the FS is not sparse); claim refuted for disk, confirmed only for logical occupancy |
| AF 1.00 does not reach ≈ 536.7 MB, or size 256 does not halve the peak | Control did not move; workload too small or blocks not cached; not confirmed, rerun with more scan passes |
| `l2CacheEvictionCount` = 0 at AF < 1 | Cache never passed the acceptable size; not confirmed |
| allocationFailCount large or the startup line shows a different AF | Configuration or workload problem; rerun |
| Offheap: direct memory ≈ capacity at both AF values | Expected scope (preallocation); does not refute B1 |

> **Amendment A5 (2026-12-08, stage-4 audit, before any reading; B3f, B3g — frozen cluster bands and verdict words).**
> *Copies and overshoot counted from source.* (1) Three writers, each batch up to Q + 1 = 65 entries (A3): the allowance above the
> acceptable size is **3 × 65 = 195 slots** (12,979,200 B), not 192. With three writers a thread whose `freeSpace` `tryLock` fails
> returns without logging (:1144-1146), so the logged `Used=` values are a subset of the checks; the band applies to the largest logged
> value and to every sampled `l2CacheSize`. (2) Data blocks of ~150-B cells close just past 64 KiB and fit one 66,560-B slot (B3c);
> hbase:meta/namespace data blocks also take one slot each and are counted in `used`; index and bloom blocks go to L1. (3) The page
> arithmetic of A3 holds for blocks ≥ 65,549 B, so the file's physical bytes follow the touched buckets, i.e. the peak `used`; + 1 MiB
> allowance for extent blocks and short (meta) blocks. (4) Exact `acceptableSize()` values:
>
> | Arm(s) | capacity | AF | totalSize | acceptable | max logged `Used=` band [lo, hi] (slots) | final physical band (file arms) |
> |---|---|---|---|---|---|---|
> | A30, A30r, O30 | 512 MiB | 0.30 | 536,739,840 | 161,021,952 | [161,075,200, 173,987,840] (2420–2614) | [156,242,944, 180,393,164] |
> | A60, A60r | 512 MiB | 0.60 | 536,739,840 | 322,043,904 | [322,083,840, 334,996,480] (4839–5033) | [312,421,324, 346,300,620] |
> | A95, A95r, O95 | 512 MiB | 0.95 | 536,739,840 | 509,902,848 | [509,916,160, 522,828,800] (7661–7855) | [494,618,675, 539,630,796] |
> | S256 | 256 MiB | 0.95 | 268,369,920 | 254,951,424 | [254,991,360, 267,904,000] (3831–4025) | [247,341,619, 277,195,366] |
> | A100, A100r | 512 MiB | 1.00 | 536,739,840 | 536,739,840 | no `Used=` line; `Full!` lines > 0 | [0.97 × totalSize = 520,637,644, 536,870,912 + 1 MiB] |
>
> Physical band = `[0.97 × lo, 1.03 × ceil(hi_slots / 4) × 266,240 + 1 MiB]`. This **replaces** the filed ratio "file allocated / peak
> `used` ∈ [0.97, 1.03]" because the logged maximum can sit below the true peak by up to the 195-slot allowance (8 % of the peak at AF 0.30),
> which the ratio would misread; the ratio is recorded only. Every sampled `l2CacheSize` (1-s sampler of a metric the RegionServer
> refreshes every few seconds; JMX caches it) must be ≤ hi: it is an upper-bound check only, since 1-s samples cannot catch the peak.
> At AF 1.00, with a single bucket size every bucket is in the one class, so a `CacheFullException` (`Free started because "Full!"`) means
> every slot is used: `used` = totalSize at that moment (the filed "= 536,739,840"). Further frozen checks, every arm: the startup lines
> `Instantiating BucketCache with acceptableFactor: <AF>, minFactor: 0.25,` and `Cache totalSize=<totalSize>, buckets=<n>`; file arms
> time-0 physical ≤ 1 MiB and apparent = capacity; both scan passes finished; `Caching key=` lines > 0 in each pass. AF < 1 arms:
> `Used=` lines > 0 and `l2CacheEvictionCount` > 0 at the end (the disallow branch fired). AF 1.00 arms: `Full!` lines > 0, no `Used=`
> line, eviction count > 0, final physical in band.
> **Recorded only** (side observations, not banded): the trough of `l2CacheSize` after an eviction (filed ≈ 134 M), "1-s sampled max ≤
> `Used=` max", the ratio physical / max `Used=`, offheap direct `MemoryUsed` and VmRSS (B3f's offheap expectation; A2 of the case says it
> is not a refutation), dropped inserts, allocation-failure WARN lines, the number of store files, `Full!` lines at AF < 1.
>
> *Cluster verdict words* (first that applies; `analyze.py cluster`): **Invalid** — a startup line, the sparse time-0 file or a scan pass
> fails. **Refuted — does not cap** — at AF < 1 a logged `Used=` or a sampled `l2CacheSize` above hi, or no `Used=` line while the cache
> fills, or final physical above the band and ≥ 0.9 × totalSize (B3g row 3, disk does not follow). **Not confirmed** — no block cached in a
> pass, no `Used=` line or no eviction at AF < 1 without the cache filling, or an AF 1.00 control that does not fill (B3g rows 4, 5).
> **Partial — caps** — any other banded check missed. **Confirmed — caps** — every check met (B3g row 1).

**B3h. Controls.**
- AF 1.00 and size 256 show that the workload fills the cache and that the instruments follow a known cap.
- The same data, scan and restart procedure are used for every run. A fresh sparse cache file is checked at ≈ 0 allocated bytes on each start.
- The startup log line confirms the AF in effect.
- `allocationFailCount` ≈ 0 shows all data blocks fit the single slot class.
- Eviction counts > 0 show the cap comes from eviction, not from running out of data.
- The reverse-order repeat rules out drift.
- L1 (on-heap) holds the meta blocks and is not counted in `l2CacheSize`, so it does not mix in.

**B4. Risks and cleanup.**
- Disk: up to ~1.5 GB HFiles + ~1.6 GB WAL/oldWALs + 0.5 GB cache file + ~1 GB logs under `/mydata/acf-s4`. Everything must be on local disk, never NFS or a shared home. The unit tier writes ≤ 270 MB per run.
- Ports: 2181 and 16000-16030; check they are free before starting.
- Memory: RS 2 GB heap (+1 GB direct in the offheap run), Master ~1 GB, ZK ~0.2 GB.
- Shared tree: never build in `~/hbase-2.6.7` or the repository's source copy. Use `/mydata/acf-s4/hbase-src` only.
- Cleanup:
  - `$HB/bin/stop-hbase.sh`
  - if anything remains, `$HB/bin/hbase-daemon.sh stop regionserver|master|zookeeper`
  - `jps` must show no HMaster, HRegionServer, HQuorumPeer or surefire JVM
  - kill the sampler loop
  - `rm -rf /mydata/acf-s4`

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/FileIOEngine.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/ByteBufferIOEngine.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ByteBufferArray.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheConfig.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFilePreadReader.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/conf/ConfigurationManager.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-common/src/test/java/org/apache/hadoop/hbase/HBaseJupiterExtension.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketCache.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/CacheTestUtils.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- bin/hbase
- conf/hbase-env.sh
- conf/hbase-site.xml
- pom.xml
- RELEASENOTES.md (HBASE-18533 entry)
- https://issues.apache.org/jira/browse/HBASE-18533 (cited from RELEASENOTES.md, not fetched)
- https://issues.apache.org/jira/browse/HBASE-29249 (cited from the source javadoc, not fetched)

## D. Stage-4 feedback

**2026-12-08 — stage 4, run 1 (node `pc72`).** Results: [`../../../stage4-runtime-verification/jingsong/results/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous.md).
- Amendments A1–A5 (dated 2026-12-08, above, before any reading); frozen sha256 `a31542a3ac4802e9e2c385416ed66d3966f62f3da3f389d6862e860ff7a7d98e`.
- Unit tier (B2): **Confirmed — caps** (B2g row 1 with both controls and the reverse order; A3: 117/117 checks). maxUsedAtCheck 82.4–83.9 / 161.5–161.7 / 255.7 MB at AF 0.30 / 0.60 / 0.95 of a 268.4 MB cache, file allocated bytes = peak + 4–6 KiB; AF 1.00 filled 268.37 MB through `Full!` only; 128 MiB halved the peak.
- Cluster tier (B3): **Confirmed — caps** (B3g row 1 with the controls, the offheap arms and the reverse order; A5: 93/93 checks). Largest logged `Used=` 161.1 / 322.1 / 518.9 MB at 0.30 / 0.60 / 0.95 of 536.7 MB, cache file 161.8–162.0 / 323.2–323.4 / 510.8–527.4 MB; AF 1.00 filled every bucket; 256 MiB halved the peak.
- Effect on the constraint: **caps**. Outcome class: **true positive** (estimate positive).
- Owner call: at AF 0.95 the cache file (1,981 full buckets) implies a transient `used` of ≥ 527.42 MB, 264 slots over the acceptable size, beyond the one-batch-per-writer bound of B1 (195 slots with batches of Q + 1 = 65), while one writer was freeing and the others kept writing (bypass (b)); not banded, the cap holds (≤ 0.983 × totalSize).
- For stage 3 (not applied to the claim): a writer batch is up to Q + 1 = 65 entries (`take()` + `drainTo()`, BucketCache.java:1565-1573), so the B2f/B3f overshoot allowances are 4,326,400 / 12,979,200 B; B2a/B3a's `mvn install`, `start-hbase.sh`/`jps` commands do not run on the stage-4 nodes (A1).
