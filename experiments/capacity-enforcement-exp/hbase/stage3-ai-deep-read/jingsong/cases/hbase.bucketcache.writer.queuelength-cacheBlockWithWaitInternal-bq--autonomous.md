# hbase.bucketcache.writer.queuelength — verification solution  <!-- file: cases/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BucketCache.java:617`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L617), `successfulAddition = bq.offer(re, queueAdditionWaitTime, TimeUnit.MILLISECONDS);` in `cacheBlockWithWaitInternal`. Line 617 is not itself an `if`: it is the bounded-queue admission inside [`if (wait)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L615), and its result is checked by [`if (!successfulAddition)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L625). The capacity comparison happens inside `ArrayBlockingQueue.offer` on `bq`, whose capacity is the constraint. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`: the writer-queue capacity bounds how many blocks can be staged in the BucketCache `ramCache` waiting to be written; a block that does not fit is dropped (not cached), so the heap/off-heap held by staged blocks is capped at about `threads × (2 × queuelength + 1) × block size`. It is a count cap, not a byte cap, and the in-flight batch doubles it. |
| Ground | — |

Naming parts: `[constraint]` = `hbase.bucketcache.writer.queuelength`; `[function]` = `cacheBlockWithWaitInternal` (the method enclosing line 617, also the main enforcement point); `[operand]` = `bq` (the limit-side operand at line 617: the bounded queue whose capacity is the limit; the other argument `queueAdditionWaitTime` is a time bound, not a memory bound).

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.bucketcache.writer.queuelength` (exact key, no placeholder).
- Kind: configuration key.
- First declared: [`BlockCacheFactory.java:55`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java#L55) (`BUCKET_CACHE_WRITER_QUEUE_KEY`). Default `DEFAULT_BUCKET_CACHE_WRITER_QUEUE = 64` at `BlockCacheFactory.java:66`. There is no `hbase-default.xml` entry (checked `hbase-common/src/main/resources/hbase-default.xml`; only `hbase.bucketcache.ioengine`, `.size` and `.bucket.sizes` are there), so the Java default 64 is what applies. `BucketCache.DEFAULT_WRITER_QUEUE_ITEMS = 64` (`BucketCache.java:157`) is a second constant with the same value. Only tests use it; the production path does not read it.
- Unit: entries (blocks) per writer queue.
- Read once in `BlockCacheFactory.createBucketCache` at `BlockCacheFactory.java:231`. It is passed as `writerQLen` to `BucketCache(...)` (`BlockCacheFactory.java:257-259`), which creates one `new ArrayBlockingQueue<>(writerQLen)` per writer thread (`BucketCache.java:363-365`).
- Co-source: `hbase.bucketcache.writer.threads` (`BlockCacheFactory.java:53`, default 3 at `:65`, read at `:229-230`) sets the number of queues T. The queue count therefore multiplies the cap. `hbase.bucketcache.queue.addition.waittime` (`BucketCache.java:296-297`, default 0, dynamic via `onConfigurationChange` at `BucketCache.java:960-961`) only sets how long a waiting caller blocks for a slot.
- How set: `hbase-site.xml` on the RegionServer (or any process that creates a BucketCache, for example the HMaster if it hosts regions). It is only active when `hbase.bucketcache.ioengine` is set (`BlockCacheFactory.java:214-217`). It is **not dynamic**: `onConfigurationChange` (`BucketCache.java:953-966`) does not re-read it, so a change needs a RegionServer restart. A value ≤ 0 makes `ArrayBlockingQueue`'s constructor throw `IllegalArgumentException` at cache construction.
- Read by: HRegionServer (through `BlockCacheFactory.createBlockCache`, `BlockCacheFactory.java:110-130`).

**A2. What it caps.** The number of `RAMQueueEntry` objects (each holding one `Cacheable`/`HFileBlock` with its data buffer) that are staged in `BucketCache.ramCache` and the writer queues waiting to be written to the IO engine. Their bytes live on the RegionServer heap, or in the `ByteBuffAllocator` off-heap pool when the block was read into a pooled buffer (`HFileReaderImpl.java:1418-1419`, `1312-1330`; `ByteBuffAllocator.java:162-196`). The quantity compared at the check is `bq.size()` against `bq`'s capacity (= `writerQLen`), inside `ArrayBlockingQueue.offer`. The staged bytes are tracked by `BucketCache.heapSize` (`LongAdder`, `BucketCache.java:225`), which grows only on successful admission (`BucketCache.java:631`).

**A3. Mechanism.**
1. A data block enters the BucketCache through `CombinedBlockCache.cacheBlock` (`CombinedBlockCache.java:70-78`, non-meta blocks go to L2) → `BucketCache.cacheBlock` (`BucketCache.java:543-558`). Client reads come from `HFileReaderImpl.readBlock` (`HFileReaderImpl.java:1450-1457`) with `waitWhenCache = cacheOnly` (true only for prefetch). Cache-on-write comes from `HFileWriterImpl.doCacheOnWrite` (`HFileWriterImpl.java:594`) with `true`. The caller waits only if `waitWhenCache && queueAdditionWaitTime > 0` (`BucketCache.java:557`).
2. `cacheBlockWithWait` skips keys already present (`BucketCache.java:570-580`). Otherwise it calls `cacheBlockWithWaitInternal`.
3. `cacheBlockWithWaitInternal` creates the `RAMQueueEntry` (`:600-601`) and **first** puts it in `ramCache` with `putIfAbsent`, which `retain()`s the block (`:609`, `RAMCache.putIfAbsent` at `:2391-2400`). It then picks a queue by key hash (`:612-613`).
4. **The check:** [`BucketCache.java:617`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L617) `bq.offer(re, queueAdditionWaitTime, ms)` (wait path) or `:623` `bq.offer(re)` (no-wait path, the normal client-read path). `ArrayBlockingQueue.offer` returns `false` when the queue holds `writerQLen` entries (after waiting up to `queueAdditionWaitTime` on the wait path).
5. Outcome at the limit ([`if (!successfulAddition)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L625), `:625-628`): the entry is removed from `ramCache` (which releases the block reference), `cacheStats.failInsert()` is counted (exported as `blockCacheFailedInsertionCount`, `MetricsRegionServerSource.java:357`, `MetricsRegionServerWrapperImpl.java:335`), and the block is **not cached**. The read itself still succeeds. Below the limit (`:629-631`): `blockNumber` is incremented (exported as `l2CacheCount`) and so is `heapSize`.
6. Drain: each `WriterThread` (`:1323-1361`) does `getRAMQueueEntries` = `take()` + `drainTo(receptacle)` (`:1565-1573`), then `doDrain` (`:1441-1556`) writes each entry to the IO engine, `sync`s, and removes it from `ramCache` (`:1533-1537`). That removal frees the staged memory.

Bypasses and overshoots:
- **In-flight batch.** Entries taken by a writer leave the queue but stay in `ramCache`, and keep their data, until the end of `doDrain`. Meanwhile the queue can refill to `writerQLen`. Per writer thread the staged count is therefore ≤ `2·Q + 1` (receptacle ≤ Q+1 because one producer can slip in between `take` and `drainTo`, plus a full queue of Q). Total ≤ `T·(2Q+1)`.
- **Count, not bytes.** Each entry is one whole block. Its size is the column family's BLOCKSIZE (default 64 KiB), or larger when one cell exceeds it. The byte bound is `T·(2Q+1)·max block size` and is not set by any byte limit.
- **Eviction while queued.** `evictBlock` → `removeFromRamCache` (`:967-975`, `:855-862`) drops the `ramCache` entry and decrements `heapSize`, but the `RAMQueueEntry` stays in the queue holding the `Cacheable` until drained. The queue count still bounds it, but `heapSize` under-counts it.
- `CacheFullException` in `doDrain` loops with `freeSpace`/`sleep(50)` (`:1491-1497`) without advancing. This lengthens the in-flight period but does not admit more.
- The cache is disabled during persistent-cache retrieval (`isCacheEnabled`, `:479-481`, checked at `:569`/`:591`), so nothing is staged then.
- Shutdown clears queues and `ramCache` (`:1873-1877`).

**A4. Other consumers.** Of the same resources, outside this constraint's control:
- RegionServer heap: the L1 `LruBlockCache` for index/bloom blocks (`hfile.block.cache.size`), memstores, RPC call queues and response buffers, the BucketCache `backingMap`/`blocksByHFile` index (scales with bucket cache size, not Q), and scanner results.
- Off-heap: the BucketCache `offheap` engine itself (`hbase.bucketcache.size`) and the `ByteBuffAllocator` pool (`hbase.server.allocator.*`).
- The blocks being read for clients that are *not* cached (failed inserts) are still allocated, then released after the RPC.

**A5. Evidence beyond the source.**
- In-tree tests: `TestBucketWriterThread` (a BucketCache subclass that does not start writers; the pattern reused below) and `TestBucketCache` around `:893-930` (uses `QUEUE_ADDITION_WAIT_TIME` with `writerQLen=1`).
- Code comments cite HBASE-20789 (`BucketCache.java:602-608`, ramCache/heapSize accounting) and HBASE-29249 (`:940-952`, dynamic configs, which excludes this key).
- No `hbase-default.xml` entry and no reference-guide copy in this tree. No external page was relied on.

## B. Verification solution

**B1. Claim under test.** With BucketCache enabled and its writers unable to keep up, the number of data blocks staged in memory awaiting write (and the memory they hold) stays at or below `T·(2Q+1)` blocks for `Q = hbase.bucketcache.writer.queuelength`, `T = hbase.bucketcache.writer.threads`. Further blocks are rejected (`failedInserts` grows), and the staged count/memory scales with Q. The claim is wrong if the staged count exceeds `T·(2Q+1)`, or if it does not change when Q changes while the writers are stalled.

### B2. Unit tier

**B2a. Environment and build.** Linux, JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk: `rsync -a ~/hbase-2.6.7/ $RUN/src/` (with `$RUN` a local directory such as `/mydata/<person>-s4/o37`, ≥ 20 GB free).
- `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketCacheWriterQueueCap.java`. It goes in the same package so it can reach the package-private `writerQueues`, `writerThreads`, `ramCache`, `doDrain`.
- Run: `mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestBucketCacheWriterQueueCap -Dsurefire.Xmx=3g -Dsurefire.firstPartForkCount=1`. `surefire.Xmx` feeds `-Xmx` (`pom.xml:728`, `:739`); MaxDirectMemory defaults to Xmx, which is enough for a 256 MiB `offheap` engine.

**B2b. Knobs.** The `writerQLen` constructor argument (exactly what `BlockCacheFactory.java:231` passes for the key), Q ∈ {16, 64 (default), 1024, 4096}, at T = 3 (default threads). These span two orders of magnitude, so the staged bytes (≈ 3·Q·64 KiB = 3 MiB … 768 MiB) are far apart and well above measurement noise at the top. `QUEUE_ADDITION_WAIT_TIME` is set to 100 ms in one test only, through the `Configuration` passed to the constructor.

**B2c. Workload.** Distinct 64 KiB heap blocks from `CacheTestUtils.generateHFileBlocks(65536, 1)[0]` (random unique key, `ByteBuffAllocator.HEAP`). Each block is created, cached, and the test's reference is dropped, so only the cache can keep it alive. Writers are held so nothing drains.
- Test 1: N = 4·T·Q + 64 offers. With random hashing every queue receives about 4Q > Q offers, so all T queues fill: expected admitted = T·Q, rejected = N − T·Q.
- Test 2: fill the queues (4·T·Q offers), start the writers whose `doDrain` blocks on a gate (each takes its whole queue of Q), then offer 4·T·Q more, which refill the queues. Staged = 2·T·Q exactly.
- Test 3: the wait path, Q = 16, N = T·Q + 30 with `waitWhenCache = true` and wait time 100 ms.
- Test 4 (below-limit control): Q = 1024, N = T·Q/4 = 768.

**B2d. Observables and instruments.** Directly from the object:
- `Σ bc.writerQueues.get(i).size()` (queued)
- `bc.ramCache.delegate.size()` (staged entries)
- `bc.heapSize()` (staged bytes as accounted)
- `bc.getBlockCount()`
- `bc.getStats().getFailedInserts()`
- retained heap: `MemoryMXBean.getHeapMemoryUsage().getUsed()` after three `System.gc()` + 200 ms sleeps, minus a baseline taken after cache construction.

Every value is printed in one line per test: `Q= N= queued= staged= heapSize= failed= deltaHeap=`. Not directly observable: the exact bytes per block object beyond the 64 KiB buffer; `heapSize()` gives the code's own estimate.

**B2e. Procedure.**
1. Write the test class (sketch; JUnit 5 as used in this tree):
```java
package org.apache.hadoop.hbase.io.hfile.bucket;
// imports: Configuration, HBaseConfiguration, CacheTestUtils, CacheTestUtils.HFileBlockPair,
// IOTests, SmallTests, ManagementFactory, ByteBuffer, List, CountDownLatch, TimeUnit, JUnit 5
@Tag(IOTests.TAG) @Tag(SmallTests.TAG)
public class TestBucketCacheWriterQueueCap {
  static final int BLOCK = 64 * 1024, T = 3;
  static volatile CountDownLatch GATE = new CountDownLatch(0);
  static class HeldBC extends BucketCache {
    HeldBC(int q, Configuration c) throws IOException {
      super("offheap", 256L << 20, BLOCK, null, T, q, null, 60_000, c);
    }
    @Override protected void startWriterThreads() { /* held */ }
    void releaseWriters() { super.startWriterThreads(); }
    @Override void doDrain(List<RAMQueueEntry> e, ByteBuffer m) throws InterruptedException {
      GATE.await(); super.doDrain(e, m);
    }
  }
  static long used() throws Exception { for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }
  static void offer(BucketCache bc, int n, boolean wait) {
    for (int i = 0; i < n; i++) { HFileBlockPair p = CacheTestUtils.generateHFileBlocks(BLOCK, 1)[0];
      bc.cacheBlock(p.getBlockName(), p.getBlock(), false, wait); } }
  static int queued(BucketCache bc) { int s = 0; for (BlockingQueue<?> q : bc.writerQueues) s += q.size(); return s; }
  void capCase(int q) throws Exception {           // Test 1
    HeldBC bc = new HeldBC(q, HBaseConfiguration.create()); bc.waitForCacheInitialization(10000);
    long base = used(); int n = 4 * T * q + 64; offer(bc, n, false); long d = used() - base;
    print(q, n, bc, d);
    assertEquals(T * q, queued(bc)); assertEquals(T * q, bc.ramCache.delegate.size());
    assertEquals(n - T * q, bc.getStats().getFailedInserts()); bc.shutdown(); }
  @Test void q16() throws Exception { capCase(16); }   @Test void q64() throws Exception { capCase(64); }
  @Test void q1024() throws Exception { capCase(1024); } @Test void q4096() throws Exception { capCase(4096); }
  @Test void inFlightDoubles() throws Exception {  // Test 2, Q = 256
    int q = 256; GATE = new CountDownLatch(1);
    HeldBC bc = new HeldBC(q, HBaseConfiguration.create()); bc.waitForCacheInitialization(10000);
    offer(bc, 4 * T * q, false); bc.releaseWriters();
    while (queued(bc) != 0) Thread.sleep(10);          // each writer took its full queue
    offer(bc, 4 * T * q, false); print(q, 8 * T * q, bc, -1);
    assertEquals(2 * T * q, bc.ramCache.delegate.size());
    GATE.countDown(); long t0 = System.currentTimeMillis();
    while (!bc.ramCache.isEmpty() && System.currentTimeMillis() - t0 < 30000) Thread.sleep(50);
    assertTrue(bc.ramCache.isEmpty()); bc.shutdown(); }
  @Test void waitPathSameCap() throws Exception {  // Test 3
    Configuration c = HBaseConfiguration.create(); c.setLong(BucketCache.QUEUE_ADDITION_WAIT_TIME, 100);
    HeldBC bc = new HeldBC(16, c); bc.waitForCacheInitialization(10000);
    long t0 = System.nanoTime(); offer(bc, T * 16 + 30, true);
    long ms = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - t0);
    assertEquals(T * 16, bc.ramCache.delegate.size()); assertTrue(ms >= 30 * 100 - 200); bc.shutdown(); }
  @Test void belowCapAllAdmitted() throws Exception { // Test 4
    HeldBC bc = new HeldBC(1024, HBaseConfiguration.create()); bc.waitForCacheInitialization(10000);
    offer(bc, 768, false); assertEquals(768, bc.ramCache.delegate.size());
    assertEquals(0, bc.getStats().getFailedInserts()); bc.shutdown(); }
}
```
   `print` writes the B2d line to stdout. `GATE` defaults to an open latch so tests 1, 3 and 4 never drain only because writers are not started.
2. Run the command in B2a. Collect the printed lines from `hbase-server/target/surefire-reports/*TestBucketCacheWriterQueueCap-output.txt`.
3. Delete the copy's `target/` afterwards if disk is tight.

**B2f. Predictions.** T = 3, 64 KiB blocks:

| Q | N | queued = staged | failed | heapSize | deltaHeap |
|---|---|---|---|---|---|
| 16 | 256 | 48 | 208 | ≈ 48 × 64.x KiB ≈ 3.0–3.2 MiB | ≈ 3 MiB (in noise) |
| 64 | 832 | 192 | 640 | ≈ 12–13 MiB | ≈ 12 MiB |
| 1024 | 12352 | 3072 | 9280 | ≈ 192–200 MiB | ≈ 192–205 MiB |
| 4096 | 49216 | 12288 | 36928 | ≈ 768–800 MiB | ≈ 768–820 MiB |

- Test 2: staged = 2·3·256 = 1536 while gated, then 0 within 30 s after release.
- Test 3: staged = 48, elapsed ≥ ≈ 3.0 s (30 rejected offers × 100 ms).
- Test 4: staged = 768, failed = 0.
- Staged count and deltaHeap grow linearly with Q (ratio 4096/64 ≈ 64).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| staged = T·Q exactly in test 1 for every Q, failed = N − T·Q, deltaHeap ∝ Q | Claim confirmed: the queue length caps staged blocks and their memory. |
| staged > T·Q in test 1 (writers held) or > 2·T·Q in test 2 | Claim refuted: something stages blocks beyond the queue capacity. |
| staged equal for all Q | Claim refuted: Q does not govern staging. |
| staged < T·Q with failed > 0 in test 1 | Uneven hashing left a queue unfilled (unlikely at 4Q per queue); rerun with larger N before concluding. |
| deltaHeap ≫ heapSize at Q = 4096 | Heap held by something else (test garbage not collected); repeat the GC loop. The count readings still decide. |
| test 2 does not drain to 0 | A writer is stuck. Not a refutation of the cap, but note it. |

**B2h. Controls.**
- Test 4 (below the limit nothing is rejected) shows the rejections in test 1 come from the cap and not from another path.
- Test 2 shows the in-flight doubling.
- Test 3 shows the wait path does not bypass the cap.
- The test drops its own block references, so deltaHeap measures what the cache retains.
- Distinct random keys rule out the `putIfAbsent` dedup path (`:609`).

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 16 GB RAM and ≥ 20 GB free local disk under `$RUN` (e.g. `/mydata/<person>-s4/o37`; never NFS/shared storage).
- Pseudo-distributed HBase on the local filesystem: HMaster, one HRegionServer, and an HBase-managed HQuorumPeer.
- Build: in `$RUN/src` run `mvn clean install -DskipTests -Dhadoop.profile=3.0`, then `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`, then `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN` → `$HB=$RUN/hbase-2.6.7`.
- Writer stall tool: Byteman agent from Maven Central (a package registry): `mvn org.apache.maven.plugins:maven-dependency-plugin:3.6.1:copy -Dartifact=org.jboss.byteman:byteman:4.0.23 -DoutputDirectory=$RUN/byteman`. Any 4.0.x ≥ 4.0.23 works with JDK 8/11.
- `$RUN/stall.btm` holds every BucketCache writer at `doDrain` entry for 300 s per batch while a flag file exists:
```
RULE o37 stall BucketCache writer
CLASS org.apache.hadoop.hbase.io.hfile.bucket.BucketCache
METHOD doDrain
AT ENTRY
IF new java.io.File("RUNDIR/stall.flag").exists()
DO java.lang.Thread.sleep(300000L)
ENDRULE
```
  (replace `RUNDIR` with the absolute `$RUN`).
- `$HB/conf/hbase-env.sh` (append):
```
export JAVA_HOME=<jdk8 home>
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
export HBASE_HEAPSIZE=1g
export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -Xms4g -Xmx4g -XX:MaxDirectMemorySize=5g -XX:+UseG1GC -javaagent:$RUN/byteman/byteman-4.0.23.jar=script:$RUN/stall.btm"
```
  (the RS `-Xmx4g` comes after `HBASE_HEAPSIZE`'s `-Xmx1g` and wins).
- `$HB/conf/hbase-site.xml`:

| key | value | why |
|---|---|---|
| `hbase.cluster.distributed` | `true` | separate RS process |
| `hbase.rootdir` | `file://$RUN/root` | local disk |
| `hbase.tmp.dir` | `$RUN/tmp` | local |
| `hbase.zookeeper.property.dataDir` | `$RUN/zk` | local |
| `hbase.unsafe.stream.capability.enforce` | `false` | WAL on local FS |
| `hbase.bucketcache.ioengine` | `offheap` | enables BucketCache |
| `hbase.bucketcache.size` | `4096` | MB; larger than the working set staged |
| `hbase.bucketcache.writer.threads` | `3` | T (default, explicit) |
| `hbase.bucketcache.writer.queuelength` | Q (per run) | the knob |
| `hbase.server.allocator.pool.enabled` | `false` | read blocks land on heap (`ByteBuffAllocator.java:162-196`), so staged bytes show in heap and `[B` histogram |
| `hfile.block.cache.size` | `0.1` | small L1 (index/bloom only) |

- Ports 2181, 16000, 16010, 16020, 16030 must be free (`ss -ltn`). If any is taken, set `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port` to free values and use them below.

**B3b. Knobs.** `hbase.bucketcache.writer.queuelength` ∈ {64 (default), 1024, 4096}, T = 3. Set in `hbase-site.xml`; a full restart (`stop-hbase.sh` / `start-hbase.sh`) is needed (the key is not dynamic, A1). The largest bound, 3·(2·4096+1)·~66 KiB ≈ 1.6 GiB, fits a 4 GiB heap. The stall (flag file present or absent) is the second, on/off knob.

**B3c. Workload.**
- Load once (flag absent, Q = 64): `$HB/bin/hbase pe --nomapred --size=2 --presplit=6 sequentialWrite 4`. This writes ≈ 2.15 M rows × ~1 KB (`PerformanceEvaluation.java:146`, `:2979-2996`), about 2.2 GB of HFiles, which is ≈ 35 k data blocks of 64 KiB.
- Then in `hbase shell`: `flush 'TestTable'`, `major_compact 'TestTable'`, and poll `compaction_state 'TestTable'` until `NONE`.
- Read (per run, flag present): `$HB/bin/hbase pe --nomapred --size=2 --rows=10000 randomRead 8` gives 80 k random Gets (`cacheBlocks` true) over ≈ 35 k blocks, so ≈ 35k·(1−e^(−80/35)) ≈ 31 k distinct block misses. That far exceeds T·(2Q+1) = 24.6 k even at Q = 4096, so every queue fills. Duration ≈ 1–3 min.

**B3d. Observables and instruments.** RS pid `P=$(jps | awk '/HRegionServer/{print $1}')`. Sample at t = 30 s, 60 s and after PE ends, all within the first 300 s stall window:
- (1) `jmap -histo:live $P | grep -E 'BucketCache\$RAMQueueEntry|HFileBlock$| \[B$'`: instance count of `RAMQueueEntry` (= staged blocks) and `[B` total bytes. This forces a full GC.
- (2) `jcmd $P GC.heap_info` right after (1): heap used after GC.
- (3) `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | grep -E '"l2CacheCount"|"l2CacheSize"|"blockCacheFailedInsertionCount"'`: `l2CacheCount` counts admitted blocks (`:630`), `l2CacheSize` = allocator used (≈ 0 while stalled), and `blockCacheFailedInsertionCount` counts rejections.
- (4) `$RUN/logs/*regionserver*.log`: grep `writerQLen=` to confirm Q (`BucketCache.java:389-392`).

Not directly observable: which queue each block went to, and the per-thread receptacle size (only the sum shows).

**B3e. Procedure.**
1. Build and configure (B3a). Set Q = 64. `rm -f $RUN/stall.flag`. `$HB/bin/start-hbase.sh`. `jps` should show HMaster, HRegionServer, HQuorumPeer. Check the RS log for `writerQLen=64`.
2. Load (B3c) once.
3. For each Q in 64, 1024, 4096:
   1. Stop HBase (`$HB/bin/stop-hbase.sh`; `jps` shows none), set Q, start, and wait for `status 'simple'` to show the regions online.
   2. Baseline: samples (1)–(3).
   3. `touch $RUN/stall.flag`.
   4. Start the read workload in the background, logging to `$RUN/pe-Q.log`, and take samples at 30 s, 60 s and after it ends.
   5. `rm $RUN/stall.flag`, wait 6 min (the current 300 s sleep ends, then the writers drain), and sample again.
4. Control run (no stall): at Q = 4096 with the flag absent, run the same read and sample at 30 s and 60 s.
5. Stop HBase and clean up (B4).

**B3f. Predictions.** T = 3, blocks ≈ 64–66 KiB, stalled samples:

| Q | RAMQueueEntry count | l2CacheCount (minus baseline) | `[B` / heap-after-GC rise over baseline | failedInsertion rise |
|---|---|---|---|---|
| 64 | 192 … 387, typically ≈ 195 | same as count | ≈ 12–25 MiB | ≈ (distinct misses − count), tens of thousands |
| 1024 | 3072 … 6147, typically ≈ 3075–3100 | same | ≈ 195–400 MiB | ≈ 25 k+ |
| 4096 | 12288 … 24579, typically ≈ 12.3 k | same | ≈ 0.78–1.6 GiB | ≈ 15 k+ |

- After the flag is removed and the writers drain: count → ~0, `l2CacheSize` ≈ count × ~66 KiB, and the heap rise disappears.
- Control (no stall): count stays ≪ T·Q (tens at most), and failed inserts stay near 0.
- The count and heap rise scale with Q (4096 vs 64 ≈ 64×).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Stalled count ≤ T·(2Q+1) for every Q, ≈ T·Q, rising with Q; `[B`/heap rise ≈ count × 64–66 KiB; failed inserts rise | Claim confirmed: the queue length governs how much memory staged blocks take. |
| Stalled count > T·(2Q+1) at any sample | Claim refuted: staged blocks exceed the cap. |
| Count/heap rise the same for Q = 64 and 4096 | Claim refuted: Q does not govern staged memory. |
| Count < T·Q with failed inserts ≈ 0 | Workload did not reach the limit (too few distinct misses, or stall not active: check the RS log or stdout for Byteman rule load and `l2CacheSize` growing); not confirmed, so rerun with more `--rows`. |
| Heap rise ≫ count × 66 KiB | Other heap consumers moved (A4). Compare the `[B` delta and the L1 metrics; the count still decides the cap. |

**B3h. Controls.**
- Baseline sample before the workload and the post-drain sample bracket the stall.
- The no-stall control shows the staging is normally transient, so the stall (and not the workload) creates the boundary.
- Pool disabled puts the staged bytes on heap, so heap-after-GC and `[B` capture them. The RS log line confirms the effective Q.
- `l2CacheSize` ≈ 0 while stalled shows nothing reached the IO engine.
- The Byteman rule only delays the consumer (`doDrain` entry); it does not touch the admission code at `:609-631`.

**B4. Risks and cleanup.**
- Unit tier: ~3 GB test heap and 256 MiB direct memory, within one JVM that surefire ends. The build output is in `$RUN/src/**/target`.
- Cluster tier:
  - Disk: ≈ 2.2 GB HFiles, ≈ 2.2 GB WAL and logs, plus the build (~5 GB), all under `$RUN`.
  - Memory: RS 4 GiB heap + 4–5 GiB direct, plus Master 1 GiB.
  - Ports: as listed; check they are free first.
  - Never leave the flag file while stopping: remove it first. Interrupting the writers at shutdown also ends the sleep (`BucketCache.java:1853-1855`).
- Cleanup:
  1. `rm -f $RUN/stall.flag`, then `$HB/bin/stop-hbase.sh`.
  2. `jps`: no HMaster/HRegionServer/HQuorumPeer/PerformanceEvaluation. Otherwise `$HB/bin/hbase-daemon.sh stop regionserver|master|zookeeper`, then `kill` the remaining pids.
  3. `ss -ltn` shows the ports released.
  4. `rm -rf $RUN/root $RUN/zk $RUN/tmp` when done, keeping `$RUN/logs` and the sample outputs.

## C. Sources read

- ~/writeup-hbase/playbook-autonomous.md
- ~/writeup-hbase/_TEMPLATE-autonomous.md
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/CombinedBlockCache.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileReaderImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileWriterImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/HFileBlock.java (heapSize)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketWriterThread.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/TestBucketCache.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/CacheTestUtils.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- pom.xml, conf/hbase-env.sh, bin/hbase

## D. Stage-4 feedback

none yet
