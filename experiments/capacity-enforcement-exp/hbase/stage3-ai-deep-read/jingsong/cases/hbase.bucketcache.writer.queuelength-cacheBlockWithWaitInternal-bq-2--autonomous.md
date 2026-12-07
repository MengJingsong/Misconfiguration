# hbase.bucketcache.writer.queuelength — verification solution  <!-- file: cases/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BucketCache.java:623`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L623) — `successfulAddition = bq.offer(re);` in `cacheBlockWithWaitInternal`. Line 623 is the non-blocking bounded offer itself (the capacity comparison happens inside `ArrayBlockingQueue.offer`); the if statement that acts on its result is the next one, [`BucketCache.java:625`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L625) `if (!successfulAddition)`. Name parts: function `cacheBlockWithWaitInternal`; limit-side operand `bq` (the bounded writer queue whose capacity is the limit; `successfulAddition` at :625 is only the result flag). |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — the writer-queue length bounds how many not-yet-written blocks the BucketCache's RAM staging area (`ramCache`) pins in memory: a block is kept only if `bq.offer` succeeds, otherwise it is removed and released at once, so pinned block memory is at most about `threads × (2 × queuelength + 1)` blocks (plus a few in-flight callers), and grows with the key. |
| Ground | — |

> Scope note: the cap is a **count of blocks**, not bytes. Bytes pinned = count × block size, so
> it bounds memory only together with the column-family block size. It binds only when the writer
> threads lag behind the readers that insert blocks; when they keep up, the queues stay nearly
> empty whatever the key says.

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.bucketcache.writer.queuelength` (configuration key). Declared as
  `BUCKET_CACHE_WRITER_QUEUE_KEY` at
  [`BlockCacheFactory.java:55`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java#L55).
- `hbase-default.xml` entry: **none** (the key is not in
  `hbase-common/src/main/resources/hbase-default.xml`; only `hbase.bucketcache.ioengine`, `.size`,
  `.bucket.sizes` are). So the Java default wins: `DEFAULT_BUCKET_CACHE_WRITER_QUEUE = 64`
  (`BlockCacheFactory.java:66`). `BucketCache.DEFAULT_WRITER_QUEUE_ITEMS = 64`
  (`BucketCache.java:157`) is the same value and is used only by tests.
- Unit: number of entries (blocks) per writer queue. There is one queue per writer thread.
- Read once: `BlockCacheFactory.createBucketCache` does
  `c.getInt(BUCKET_CACHE_WRITER_QUEUE_KEY, DEFAULT_BUCKET_CACHE_WRITER_QUEUE)` (`BlockCacheFactory.java:231`)
  and passes it to the `BucketCache` constructor as `writerQLen` (`BlockCacheFactory.java:257-259`),
  which builds `new ArrayBlockingQueue<>(writerQLen)` per writer (`BucketCache.java:363-365`).
- Set in `hbase-site.xml` of the RegionServer (or the HMaster if it hosts regions). Not in
  `onConfigurationChange` (`BucketCache.java:953-966` re-reads only factors, wait time, persist
  interval, chunk size), so a change **needs a RegionServer restart**. A value ≤ 0 makes
  `ArrayBlockingQueue` throw `IllegalArgumentException` at startup.
- Only applies when the BucketCache exists, i.e. `hbase.bucketcache.ioengine` is set and
  `hbase.bucketcache.size` ≥ 1 MB (`BlockCacheFactory.java:211-221`, `MemorySizeUtil.java:350-358`).
- Co-sources of the bound (named here, not the primary): `hbase.bucketcache.writer.threads`
  (`BUCKET_CACHE_WRITER_THREADS_KEY`, `BlockCacheFactory.java:53`, default 3 at :65) gives the
  number of queues; `hbase.bucketcache.queue.addition.waittime` (`BucketCache.java:296`, default 0)
  picks the timed offer at :617 instead of :623 for prefetch/compaction-path inserts only.
- Process: the RegionServer JVM (BucketCache lives in the RS block cache).

**A2. What it caps.**
Daemon memory pinned by blocks that are waiting to be written into the BucketCache: each staged
block (`RAMQueueEntry` → `Cacheable`/`HFileBlock` with its `ByteBuff`) is held in `ramCache` with
an extra reference count until a writer thread has written it. With the default
`ByteBuffAllocator` pool enabled, data-block buffers on a combined cache come from the pooled
direct buffers (`HFileReaderImpl.java:1312-1330`, `ByteBuffAllocator.java:306-350`), falling back to
heap when the pool is exhausted or for small remainders; with the pool disabled they are heap
`byte[]`. So the resource is RS heap and/or off-heap (direct) memory.
The quantity compared against the limit: the number of entries in the selected writer queue
`bq` versus its capacity `writerQLen` (inside `ArrayBlockingQueue.offer`).

**A3. Mechanism.**
1. A cache miss on a data block in `HFileReaderImpl.readBlock` calls `cache.cacheBlock(...)`
   (`HFileReaderImpl.java:1438`, `:1453`); `CombinedBlockCache.cacheBlock` routes non-meta blocks
   to the L2 BucketCache (`CombinedBlockCache.java:71-79`). Flush/compaction cache-on-write also
   calls it (`HFileWriterImpl.java:594`).
2. `BucketCache.cacheBlock` → `cacheBlockWithWait(..., wait)` where `wait` is false for client
   reads and also for prefetch/compaction when `hbase.bucketcache.queue.addition.waittime` = 0
   (`BucketCache.java:533-558`). Existing keys are skipped (`:570-581`).
3. `cacheBlockWithWaitInternal` first puts the entry into `ramCache` with `putIfAbsent`
   (`BucketCache.java:609`), which **retains** the block's buffer (`RAMCache.putIfAbsent`,
   `BucketCache.java:2390-2398`).
4. It picks a queue by key hash, `queueNum = hash % writerQueues.size()` (`:612-613`), and offers:
   non-blocking at
   [`BucketCache.java:623`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L623)
   (`bq.offer(re)`), or timed at `:617` when `wait`. `ArrayBlockingQueue.offer` returns false when
   the queue already holds `capacity` = `writerQLen` elements.
5. The check
   [`BucketCache.java:625`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L625-L632):
   - **queue full** (`!successfulAddition`): `ramCache.remove(cacheKey)` (`:627`) releases the
     extra reference (`RAMCache.remove`, `:2412-2419`), and `cacheStats.failInsert()` (`:628`). The
     block is not cached; its buffer is freed when the reading RPC releases it.
   - **accepted**: `blockNumber.increment()` and `heapSize.add(cachedItem.heapSize())` (`:630-631`);
     the block stays pinned in `ramCache` and in the queue.
6. Each `WriterThread` loops `getRAMQueueEntries` → `doDrain` (`BucketCache.java:1339-1361`).
   `getRAMQueueEntries` does `q.take()` then `q.drainTo(receptacle)` (`:1565-1573`), moving up to
   about `writerQLen + 1` entries out of the queue into a local batch. Those entries **stay in
   `ramCache`** while `doDrain` writes them into the IOEngine, calls `ioEngine.sync()` (for
   `file:` this is `FileChannel.force(true)`, `FileIOEngine.java:209-220`), and only then removes
   them from `ramCache` (`BucketCache.java:1531-1537`).
7. Overshoot: while a writer holds a batch, its queue can refill to `writerQLen`. So per writer the
   pinned set is ≤ batch (≤ Q+1) + queue (≤ Q); in total
   **`ramCache` ≤ T·(2Q+1) + C**, where T = writer threads, Q = queue length, C = callers currently
   between `putIfAbsent` (:609) and the remove at :627 (at most the number of concurrently caching
   threads: RPC handlers, prefetch, compaction/flush threads; with `wait` the timed offer keeps
   them there up to `queueAdditionWaitTime`).
8. `doDrain` can hold its batch for an unbounded time (retry loop on `CacheFullException` with
   `freeSpace`/`sleep(50)`, `:1489-1496`; slow `sync`), but that does not raise the count.
9. Bytes are not capped: an entry is as large as its block (CF `BLOCKSIZE`, or one huge cell), so
   the byte bound is `T·(2Q+1)·maxBlockBytes`.

**A4. Other consumers.**
Outside this key's control: the BucketCache's own storage (`hbase.bucketcache.size`, off-heap for
`offheap`, a file for `file:`); `backingMap` `BucketEntry` objects on heap per cached block; the L1
`LruBlockCache` (`hfile.block.cache.size`) for index/bloom blocks; the `ByteBuffAllocator` pool
(`hbase.server.allocator.*`) whose buffers are also held by in-flight RPCs; blocks pinned by RPC
references to cache hits (`RAMCache.get` retains, `BucketCache.java:2375-2384`); memstores, RPC
queues, scanner results.

**A5. Evidence beyond the source.**
- `CHANGES.md` lists HBASE-11678 "BucketCache ramCache fills heap after running a few hours"
  (https://issues.apache.org/jira/browse/HBASE-11678): the staging map is a known heap consumer.
  Title only; issue not read.
- Code comment cites HBASE-20789 (heap-size accounting on replace), `BucketCache.java:602-608`.
- Existing test `TestBucketWriterThread` (overrides `startWriterThreads()` to stop writers and
  drives `doDrain` manually) shows the test hooks used in B2.
- JDK `ArrayBlockingQueue.offer(E)` contract (returns false when full) and `jdb`'s
  `suspend`/`resume` commands: standard JDK documentation
  (https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ArrayBlockingQueue.html,
  https://docs.oracle.com/javase/8/docs/technotes/tools/unix/jdb.html); relied on from general
  knowledge, not fetched this session.

## B. Verification solution

**B1. Claim under test.**
With the BucketCache writers unable to keep up, the number of blocks (and therefore the memory)
pinned by the BucketCache RAM staging area stops growing at `T × Q` blocks when no batch is in
flight (≤ `T × (2Q+1)` with batches in flight), where Q = `hbase.bucketcache.writer.queuelength`;
further inserts fail (`failedInsertions` grows) instead of pinning more memory. The claim is wrong
if pinned blocks exceed that bound, or if they do not scale with Q.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5. Copy the tree to local disk first, never build in the shared copy:
  `rsync -a ~/hbase-2.6.7/ /mydata/wq-unit/hbase-2.6.7/ && cd /mydata/wq-unit/hbase-2.6.7`
- Build: `mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- New test file in the copy:
  `hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestWriterQueueCap.java`
  (same package as `BucketCache`, so package-private `ramCache`, `writerQueues`, `doDrain`,
  `getRAMQueueEntries` are reachable). JVM options: the module default surefire argLine
  (`-Xmx2200m`, `pom.xml:728-743`); no change needed.

```java
package org.apache.hadoop.hbase.io.hfile.bucket;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils.HFileBlockPair;
import org.apache.hadoop.hbase.io.hfile.HFileBlock;
import org.apache.hadoop.hbase.io.hfile.bucket.BucketCache.RAMQueueEntry;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestWriterQueueCap {
  static final int BLK = 64 * 1024;
  static final int EXTRA = 1000;

  /** BucketCache whose writer threads never start: queues never drain. */
  static class NoWriterBucketCache extends BucketCache {
    NoWriterBucketCache(int t, int q) throws IOException {
      super("offheap", 64L * 1024 * 1024, BLK, null, t, q, null, 60000,
        HBaseConfiguration.create());
    }
    @Override
    protected void startWriterThreads() {
    }
  }

  static long usedHeapAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }
  static boolean allFull(BucketCache bc) {
    for (java.util.concurrent.BlockingQueue<RAMQueueEntry> q : bc.writerQueues) {
      if (q.remainingCapacity() > 0) return false;
    }
    return true;
  }
  static long queued(BucketCache bc) {
    long s = 0;
    for (java.util.concurrent.BlockingQueue<RAMQueueEntry> q : bc.writerQueues) s += q.size();
    return s;
  }
  /** Insert fresh 64 KiB blocks (not kept by the test) until all queues are full, then EXTRA more. */
  static long[] fill(BucketCache bc, int t, int q) {
    long attempts = 0, perBlockHeap = -1;
    while (!allFull(bc) && attempts < 100L * t * q + 10000) {
      HFileBlockPair p = CacheTestUtils.generateHFileBlocks(BLK, 1)[0];
      if (perBlockHeap < 0) perBlockHeap = p.getBlock().heapSize();
      bc.cacheBlock(p.getBlockName(), p.getBlock());
      attempts++;
    }
    for (int i = 0; i < EXTRA; i++) {
      HFileBlockPair p = CacheTestUtils.generateHFileBlocks(BLK, 1)[0];
      bc.cacheBlock(p.getBlockName(), p.getBlock());
      attempts++;
    }
    return new long[] { attempts, perBlockHeap };
  }

  void runU1(int t, int q) throws Exception {
    NoWriterBucketCache bc = new NoWriterBucketCache(t, q);
    try {
      assertTrue(bc.waitForCacheInitialization(10000));
      long base = usedHeapAfterGc();
      long[] r = fill(bc, t, q);
      long retained = usedHeapAfterGc() - base;
      long pending = bc.ramCache.delegate.size();
      System.out.printf("READING U1 t=%d q=%d attempts=%d queued=%d ramCache=%d blockCount=%d "
        + "heapSize=%d perBlockHeap=%d failedInserts=%d retainedHeapDelta=%d%n", t, q, r[0],
        queued(bc), pending, bc.getBlockCount(), bc.heapSize(), r[1],
        bc.getStats().getFailedInserts(), retained);
      assertEquals((long) t * q, queued(bc));
      assertEquals((long) t * q, pending);
      assertEquals(r[0] - (long) t * q, bc.getStats().getFailedInserts());
      assertEquals((long) t * q * r[1], bc.heapSize());
    } finally {
      bc.shutdown();
    }
  }

  @Test public void u1_t3_q1() throws Exception { runU1(3, 1); }
  @Test public void u1_t3_q16() throws Exception { runU1(3, 16); }
  @Test public void u1_t3_q64() throws Exception { runU1(3, 64); }
  @Test public void u1_t3_q256() throws Exception { runU1(3, 256); }
  @Test public void u1_t1_q64() throws Exception { runU1(1, 64); }

  /** One batch "in flight" in a writer: pinned blocks reach 2Q, and fall back to Q after drain. */
  @Test
  public void u2_batchInFlight() throws Exception {
    int t = 1, q = 64;
    NoWriterBucketCache bc = new NoWriterBucketCache(t, q);
    try {
      assertTrue(bc.waitForCacheInitialization(10000));
      long base = usedHeapAfterGc();
      fill(bc, t, q);
      List<RAMQueueEntry> batch =
        BucketCache.getRAMQueueEntries(bc.writerQueues.get(0), new ArrayList<>());
      long afterTake = bc.ramCache.delegate.size();
      fill(bc, t, q);
      long peak = bc.ramCache.delegate.size();
      long retainedPeak = usedHeapAfterGc() - base;
      bc.doDrain(batch, ByteBuffer.allocate(HFileBlock.BLOCK_METADATA_SPACE));
      long afterDrain = bc.ramCache.delegate.size();
      long retainedAfter = usedHeapAfterGc() - base;
      System.out.printf("READING U2 q=%d batch=%d ramAfterTake=%d ramPeak=%d ramAfterDrain=%d "
        + "backingMap=%d retainedPeak=%d retainedAfterDrain=%d%n", q, batch.size(), afterTake,
        peak, afterDrain, bc.getBackingMap().size(), retainedPeak, retainedAfter);
      assertEquals(q, batch.size());
      assertEquals(2L * q, peak);
      assertEquals((long) q, afterDrain);
      assertEquals(q, bc.getBackingMap().size());
    } finally {
      bc.shutdown();
    }
  }
}
```

**B2b. Knobs.**
`writerQLen` (= the value `hbase.bucketcache.writer.queuelength` delivers) ∈ {1, 16, 64 (default),
256} with T = 3 (default writer threads); plus T = 1, Q = 64 to show the bound is per queue × T.
Set through the `BucketCache` constructor, exactly as `BlockCacheFactory.java:257-259` does.
1 is the smallest legal value; 256 gives a pinned set (≈ 48 MiB) large enough to see in the heap.

**B2c. Workload.**
Fresh 64 KiB heap blocks with unique random keys (`CacheTestUtils.generateHFileBlocks(65536, 1)`),
inserted with `cacheBlock(key, block)` → `wait = false` → the offer at :623. Writers never start,
so nothing drains. The loop inserts until every queue is full (each queue receives ≈ attempts/T
keys by hash), then 1000 more; so the limit T·Q is reached and passed by ≥ 1000 inserts. The test
keeps no reference to the blocks, so only the cache can keep them alive. U2: fill Q=64, take a batch
the way a writer does (`getRAMQueueEntries`), refill, then `doDrain` the batch into the off-heap
engine (64 MiB, 64 blocks × 65 KiB bucket = ~4.2 MiB, fits).

**B2d. Observables and instruments.**
Operand side: `Σ writerQueues[i].size()` (accepted entries), `ramCache.delegate.size()` (pinned
entries), `getBlockCount()`, `heapSize()` (Σ accepted `cachedItem.heapSize()`),
`getStats().getFailedInserts()`. Memory: heap used after 3× `System.gc()` from
`MemoryMXBean`, delta from just after construction. One reading per scenario, printed as a
`READING` line in the surefire output. Not directly observable: which exact keys hashed to which
queue (not needed).

**B2e. Procedure.**
1. `rsync` and build as in B2a; create the test file.
2. `cd /mydata/wq-unit/hbase-2.6.7 && mvn -pl hbase-server test -Dtest=TestWriterQueueCap -Dhadoop.profile=3.0 -Dsurefire.failIfNoSpecifiedTests=false 2>&1 | tee /mydata/wq-unit/run.log`
3. `grep READING hbase-server/target/surefire-reports/*TestWriterQueueCap*-output.txt /mydata/wq-unit/run.log`
4. Record per scenario the values in B2f.

**B2f. Predictions.** (perBlockHeap ≈ 65 536 + a few hundred bytes of object overhead; call it h)

| Scenario | queued = ramCache = blockCount | heapSize() | failedInserts | retainedHeapDelta |
|---|---|---|---|---|
| T=3, Q=1 | 3 | 3h | attempts − 3 | ≈ 0.2 MiB (below GC noise) |
| T=3, Q=16 | 48 | 48h | attempts − 48 | ≈ 3 MiB |
| T=3, Q=64 | 192 | 192h | attempts − 192 | ≈ 12 MiB |
| T=3, Q=256 | 768 | 768h | attempts − 768 | ≈ 48 MiB (±5) |
| T=1, Q=64 | 64 | 64h | attempts − 64 | ≈ 4 MiB |
| U2 (T=1, Q=64) | batch 64; after take 64; peak 128; after drain 64; backingMap 64 | — | — | peak ≈ 8 MiB, after drain ≈ 4 MiB |

Relation: pinned count = T·Q exactly, independent of attempts; retained heap ∝ T·Q.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| ramCache = queued = T·Q for each Q, failedInserts = attempts − T·Q | the cap holds at the check as traced (claim supported) |
| retainedHeapDelta scales ≈ 4× from Q=64 to Q=256 and ≈ T·Q·h | the cap governs real heap pinned by staged blocks |
| ramCache > T·Q with writers not running | cap not enforced; claim wrong |
| ramCache < T·Q while some queue still has remainingCapacity after the loop | workload did not reach the limit (fill bug), not a refutation; rerun with more attempts |
| U2 peak = 2Q and afterDrain = Q | overshoot bound per writer is ≈ 2Q, as in A3 step 7 |
| U2 peak > 2Q+1 | bound in A3 wrong |
| retainedHeapDelta flat across Q while ramCache scales | blocks not actually retained by the cache (e.g. buffers copied); claim about memory wrong |

**B2h. Controls.**
- The test holds no block references, so retained heap comes only from the cache.
- `heapSize()` equality cross-checks the counting path :630-631 against the pinned count.
- T=1 vs T=3 at the same Q separates "per queue" from "per cache".
- U2 after-drain shows the pinned set falls once a batch is written, i.e. pinning is caused by
  staging, not by the test.
- Off-heap engine storage (direct memory) is not counted in heap, so heap delta is not the cache
  itself.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 16 GiB RAM, ≥ 15 GiB free on local `/mydata`. Pseudo-distributed HBase on the
  local filesystem: HMaster, one HRegionServer, HBase-managed ZooKeeper, each its own JVM. JDK 8
  (with `jdb`, `jcmd`, `jstat`).
- Build (copy first): `rsync -a ~/hbase-2.6.7/ /mydata/wq-s4/src/ && cd /mydata/wq-s4/src &&
  mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`;
  unpack `hbase-assembly/target/hbase-2.6.7-bin.tar.gz` to `/mydata/wq-s4/hbase` (`$HBASE_HOME`).
- `conf/hbase-env.sh` additions:
  ```sh
  export HBASE_LOG_DIR=/mydata/wq-s4/logs
  export HBASE_PID_DIR=/mydata/wq-s4/pids
  export HBASE_MANAGES_ZK=true
  export HBASE_MASTER_OPTS="-Xmx1g"
  export HBASE_REGIONSERVER_OPTS="-Xms4g -Xmx4g -XX:+UseG1GC -agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=127.0.0.1:8071"
  ```
  (`bin/hbase` puts `HBASE_REGIONSERVER_OPTS` after the default heap, `bin/hbase:642,897`, so -Xmx4g wins.)
- `conf/hbase-site.xml`:
  ```xml
  <property><name>hbase.cluster.distributed</name><value>true</value></property>
  <property><name>hbase.rootdir</name><value>file:///mydata/wq-s4/root</value></property>
  <property><name>hbase.wal.dir</name><value>file:///mydata/wq-s4/wal</value></property>
  <property><name>hbase.tmp.dir</name><value>/mydata/wq-s4/tmp</value></property>
  <property><name>hbase.zookeeper.property.dataDir</name><value>/mydata/wq-s4/zk</value></property>
  <property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
  <property><name>hbase.bucketcache.ioengine</name><value>file:/mydata/wq-s4/bc/bucketcache.data</value></property>
  <property><name>hbase.bucketcache.size</name><value>4096</value></property>
  <property><name>hbase.bucketcache.writer.threads</name><value>3</value></property>
  <property><name>hbase.bucketcache.writer.queuelength</name><value>Q</value></property>
  <property><name>hbase.server.allocator.pool.enabled</name><value>false</value></property>
  <property><name>hfile.block.cache.size</name><value>0.2</value></property>
  ```
  The allocator pool is disabled so every read data block is a heap `byte[]`: the pinned set is
  then visible in a heap histogram and in old-gen occupancy.
- `mkdir -p /mydata/wq-s4/{root,wal,tmp,zk,bc,logs,pids,out}`.

**B3b. Knobs.**
`hbase.bucketcache.writer.queuelength` Q ∈ {16, 64 (default), 1024, 4096}, T = 3 fixed. Bounds
T·Q = 48, 192, 3 072, 12 288 blocks ≈ 3 MiB, 13 MiB, 200 MiB, 800 MiB — the last two well above
heap noise and well inside the 4 GiB heap. Set in `hbase-site.xml`; **RS restart** per value
(`hbase-daemon.sh restart regionserver`, or stop/start the whole set). The table is loaded once and
reused; the non-persistent bucket cache starts empty after each restart.

Writer lag is forced deterministically: after RS start and before reads, suspend the three
`BucketCacheWriter-*` threads with `jdb` over JDWP, so the queues cannot drain (this does not touch
the checked code path, only the consumer). Optional natural-lag variant (needs root, cgroup v2):
start the RS under `systemd-run --scope` and throttle its writes on the `/mydata` device with
`systemctl set-property --runtime <scope> IOWriteBandwidthMax="/dev/<dev> 2M"` during reads.

**B3c. Workload.**
- Load once: `hbase pe --nomapred --presplit=6 --valueSize=1000 --rows=500000 sequentialWrite 4`
  (2 000 000 rows ≈ 2.1 GB of cells; CF block size 64 KiB → ≈ 32 000 data blocks), then in
  `hbase shell`: `flush 'TestTable'` and `major_compact 'TestTable'`, wait until compaction is done
  (`compaction_state 'TestTable'` → `NONE`). Fallback if `hbase pe` is missing from the
  assembly: `hbase ltt -tn TestTable -write 1:1000:16 -num_keys 2000000`.
- Read per Q, after writers are suspended:
  `hbase pe --nomapred --rows=100000 randomRead 16` (1.6 M random Gets over ≈ 32 000 blocks).
  Every data-block miss calls `cacheBlock`; with writers suspended, accepted blocks stay in
  `ramCache` and every later miss on another block is offered again. Each queue receives ≈ 10 700
  distinct block keys by hash ≥ Q = 4 096, so all three queues fill for every Q. Duration a few
  minutes per Q.

**B3d. Observables and instruments.**
- Pinned entries (primary): `jcmd <rs-pid> GC.class_histogram | grep -E 'BucketCache\$RAMQueueEntry|hfile.HFileBlock |\[B '`
  (forces a full GC, so only live objects counted): instance count of `RAMQueueEntry`.
- Pinned bytes: `jcmd <rs-pid> GC.heap_info` and `jstat -gc <rs-pid>` (old-gen used `OU`) right
  after a `jcmd <rs-pid> GC.run`; delta against the post-suspension baseline.
- `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`:
  `blockCacheFailedInsertionCount`, `blockCacheCount`, `l2CacheHitCount`.
- RS log: `failedBlockAdditions=` in the BucketCache stats line (`BucketCache.java:1016`, every 5 min).
- Writer state: `jdb` `where <id>` on each suspended writer shows `ArrayBlockingQueue.take` under
  `getRAMQueueEntries` (no batch held).
- Sampling: one baseline after suspension, then every 30 s during reads (count + JMX), and one final
  reading 10 s after reads stop.
- Not directly observable: per-queue occupancy (use count total) and the in-flight caller term C
  (zero once reads stop).

**B3e. Procedure.**
1. Build, unpack, configure (B3a) with Q = 64. `start-hbase.sh`; `jps` shows HMaster,
   HRegionServer, HQuorumPeer.
2. Load and compact (B3c). Then `hbase-daemon.sh restart regionserver` (empties the bucket cache);
   wait until `status` in `hbase shell` shows all regions online.
3. For each Q in 16, 64, 1024, 4096 (edit `hbase.bucketcache.writer.queuelength`, restart the RS,
   wait for regions; confirm the RS log line `Started bucket cache; ... writerThreadNum=3, writerQLen=<Q>`):
   1. `RS=$(jps | awk '/HRegionServer/{print $1}')`
   2. Open a held jdb session:
      `mkfifo /mydata/wq-s4/jdb.in; jdb -connect com.sun.jdi.SocketAttach:hostname=127.0.0.1,port=8071 < /mydata/wq-s4/jdb.in > /mydata/wq-s4/out/jdb-$Q.log 2>&1 & exec 3>/mydata/wq-s4/jdb.in`
      (keep fd 3 open: when jdb disconnects, JDWP resumes the threads it suspended).
   3. `echo threads >&3; sleep 3; grep BucketCacheWriter /mydata/wq-s4/out/jdb-$Q.log` → three ids
      `0x…`; `echo "suspend <id0> <id1> <id2>" >&3`; `echo "where <id0>" >&3` and check the frame
      is `ArrayBlockingQueue.take`.
   4. Baseline: `jcmd $RS GC.class_histogram > out/histo-$Q-base.txt; jcmd $RS GC.heap_info > out/heap-$Q-base.txt; curl ... > out/jmx-$Q-base.json`.
   5. Run `hbase pe --nomapred --rows=100000 randomRead 16`; in parallel, every 30 s, take the
      `RAMQueueEntry` count and JMX (`out/series-$Q.txt`).
   6. 10 s after PE ends: final `GC.class_histogram`, `GC.heap_info`, `jstat -gc $RS`, JMX.
   7. Resume control: `echo resume >&3`; after 60 s take the histogram and heap again
      (`out/*-$Q-resumed.txt`); then `echo quit >&3; exec 3>&-; rm /mydata/wq-s4/jdb.in`.
4. Baseline control at Q = 4096 without suspension (restart RS, skip 3.2–3.3, run 3.4–3.6):
   `out/*-4096-nosuspend.txt`.
5. Optional natural-lag variant (B3b) at Q = 64 and Q = 4096.
6. Cleanup (B4).

**B3f. Predictions.** (B ≈ 66–68 KiB heap per staged block: 64 KiB + last cell + header)

| Q | RAMQueueEntry live count, final (writers suspended) | old-gen delta vs baseline | blockCacheFailedInsertionCount |
|---|---|---|---|
| 16 | 48 | ≈ 3 MiB (within noise) | ≫ 48 (≈ data-block misses − 48, order 10^6) |
| 64 | 192 | ≈ 13 MiB (within noise) | ≫ 192 |
| 1024 | 3 072 | ≈ 200 MiB (± 30) | ≫ 3 072 |
| 4096 | 12 288 | ≈ 800 MiB (± 60), ≈ 4× the Q=1024 delta | ≫ 12 288 |

- During reads the count rises to T·Q within seconds and stays flat (± in-flight handlers ≤ 30).
- After resume: count → 0, old-gen delta → ≈ 0 (+ ~1–2 MiB `BucketEntry` objects); bucket-cache
  file gains ≈ T·Q blocks.
- No-suspend control at Q = 4096: every 30-s sample ≤ T·(2Q+1) = 24 579 and expected far lower
  (hundreds at most); final count 0; failedInsertions ≈ 0 unless the disk lags.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Final count = 3Q for each Q and old-gen delta ∝ Q (≈ 3Q·B) | key caps pinned staging memory in the real daemon (claim supported) |
| Count > 3Q + 30 with writers suspended | cap not enforced as traced; claim wrong |
| Count and delta do not change with Q (e.g. same at 1024 and 4096) | memory not governed by this key; claim wrong |
| Count < 3Q and failedInsertions ≈ 0 | limit not reached (not enough distinct misses or reads hit L1); not confirmed, enlarge workload |
| Count = 3Q but heap delta ≈ 0 | blocks not heap-backed (allocator pool still on?), check config; memory claim not shown |
| After resume count and delta drop to ≈ 0 | instrument tracks the staged blocks (control passed) |
| Natural-lag variant: count ≤ 3(2Q+1) and failedInsertions > 0 | cap binds without the debugger too |

**B3h. Controls.**
- Same table, same read workload, same heap for every Q; only the key changes.
- Resume step shows the heap delta is caused by staged blocks, not by other caches.
- No-suspend run shows the bound only matters under writer lag (and that the debugger alone
  does not cause the effect).
- Allocator pool disabled and L1 holds only index/bloom (`CombinedBlockCache.java:71-79`), so
  data-block heap growth is attributable to `ramCache`.
- Memstore is idle during reads (no writes), so it does not move old-gen.

**B4. Risks and cleanup.**
- Disk: ≈ 2–3 GB table + WAL under `/mydata/wq-s4/{root,wal}`, sparse 4 GB bucket-cache file
  under `/mydata/wq-s4/bc`, ≈ 2 GB build. Never on shared storage; the unit tier uses only
  `/mydata/wq-unit`.
- Memory: RS 4 GiB + master 1 GiB + ZK + PE client; keep Q ≤ 4096 with a 4 GiB heap.
- Ports: 2181, 16000/16010, 16020/16030, JDWP 8071 bound to 127.0.0.1 only.
- Suspended writers: always `resume` and `quit` jdb before stopping HBase (shutdown joins the
  writer threads).
- Stop: `stop-hbase.sh`; if needed `hbase-daemon.sh stop regionserver|master|zookeeper`; check
  `jps` shows no HMaster/HRegionServer/HQuorumPeer/PerformanceEvaluation/Jdb; `kill` leftovers.
  Unit tier: surefire forks exit with the build; check `jps` for stray `surefirebooter`.
- Remove `/mydata/wq-s4` and `/mydata/wq-unit` when done (after saving `out/`).

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java (heapSize)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/FileIOEngine.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketAllocator.java (default bucket sizes)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CacheStats.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketWriterThread.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketCache.java (fixtures)
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/CacheTestUtils.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options)
- conf/hbase-env.sh, bin/hbase, pom.xml (surefire argLine), CHANGES.md, RELEASENOTES.md
- ~/writeup-hbase/playbook-autonomous.md, ~/writeup-hbase/_TEMPLATE-autonomous.md

## D. Stage-4 feedback

none yet
