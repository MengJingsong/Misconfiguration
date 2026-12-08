# hbase.bucketcache.writer.queuelength — verification solution  <!-- file: cases/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`BucketCache.java:617`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L617), `successfulAddition = bq.offer(re, queueAdditionWaitTime, TimeUnit.MILLISECONDS);` in `cacheBlockWithWaitInternal`. Line 617 is not itself an `if`: it is the bounded-queue admission inside [`if (wait)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L615), and its result is checked by [`if (!successfulAddition)`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/bucket/BucketCache.java#L625). The capacity comparison happens inside `ArrayBlockingQueue.offer` on `bq`, whose capacity is the constraint. |
| Pinned source | `rel/2.6.7` |
| Stage-4 amendments | A1–A5, 2026-12-08 (stage-4 audit, before any reading), next to the text they change |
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

> **A1 (stage-4 audit, 2026-12-08) — unit environment and commands (replaces the B2a copy, build and run lines).** Node
> `pc75`, run folder `$R` = `/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-run1`. Source: `copy-source.sh pc75:$R/src` (the repository's `systems/hbase/source/`,
> `rel/2.6.7`). No `mvn install` (it would overwrite the shared `~/.m2` 2.6.7 artifacts, which are already there from the
> node build). The probe goes to `$R/src/hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/` and runs
> with Maven online: `mvn -B -pl hbase-server test -Dtest=TestBucketCacheWriterQueueCap -Dhadoop.profile=3.0
> -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.Xmx=3g` (`harness/unit-run.sh run`; the
> surefire fork gets `-enableassertions -Xmx3g -Xms1000m`, Parallel GC, from `hbase-surefire.argLine`, `pom.xml:728-743`).
> Then the upstream `TestBucketWriterThread` runs the same way as a regression check (recorded only). Verdicts are read
> from surefire counts and the printed lines, not from Maven's exit code.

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

> **A2 (stage-4 audit, 2026-12-08) — unit harness (replaces the B2e sketch's structure; the tests, Q values, N and the
> HeldBC class are unchanged).**
> - **One ordered `@Test`** (JUnit 5 does not order methods): a discarded **warm-up arm** (test 1 at Q = 64, printed
>   `arm=warmup`, never banded), then test 1 at Q = 16, 64, 1024, 4096, test 2 (Q = 256), test 3 (Q = 16, wait 100 ms,
>   N = T·Q + 30 = 78), test 4 (Q = 1024, N = 768). After each `shutdown()` the test sleeps 2 s (the non-persistent
>   cache's cleanup thread clears queues and `ramCache` asynchronously, `BucketCache.java:1846-1877`).
> - **Exact per-queue prediction.** Before each offer the test computes the block's writer queue with the source's own
>   rule (`BucketCache.java:612`: `(key.hashCode() & 0x7FFFFFFF) % T`) and counts n_i offers per queue. With no drain,
>   `ArrayBlockingQueue.offer` admits exactly the first Q offers to queue i, so the expected staged count is
>   Σ_i min(Q, n_i), and the expected `heapSize()` is the sum of `heapSize()` of exactly those blocks. This replaces
>   "≈ 4Q per queue" and makes the B2g row "uneven hashing" unnecessary (it is kept as a validity check: every n_i > Q).
> - **Retained heap, TLAB-free.** `deltaHeap` is read from this JVM's own `jcmd GC.class_histogram` (live objects, a
>   forced full GC) after `runFinalization()` + `gc()` twice: Total bytes, `[B` bytes and the live count of
>   `BucketCache$RAMQueueEntry`, H0 right after cache construction, H1 after the offers (the test keeps no block
>   reference). This replaces `MemoryMXBean…getUsed()` (TLAB-granular; stage-4 lessons of orders 16 and 26).
> - The test asserts nothing; it prints one `O37-U1`/`U2`/`U3`/`U4` line per arm and `analyze.py` applies the bands of A3.
> - Test 2 prints the staged count while gated, the queue sizes right after the writers took their batches, and the
>   time to an empty `ramCache` after the gate opens.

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

> **A3 (stage-4 audit, 2026-12-08) — unit predictions as exact bands, and the readings table restated (replaces the "≈"
> values of B2f and the rows of B2g; the claim B1 is unchanged).** T = 3; generated blocks are 64 KiB heap blocks.
>
> **Retained copies counted from source.** Each admitted block is held once: `RAMQueueEntry` → the offered `HFileBlock`
> (`BucketCache.java:600-601`, no copy) → its `SingleByteBuff`/`HeapByteBuffer` → one `byte[65536]` (65,552 B with the
> array header; `CacheTestUtils.java:309`), plus the `BlockCacheKey` and its random-long `String` name, the `HFileContext`,
> the `ramCache` `ConcurrentHashMap` node and the queue slot (the `ArrayBlockingQueue` array is preallocated at
> construction, before H0). Rejected blocks are removed from `ramCache` (`:625-628`) and are garbage. So the live heap per
> staged block is ≥ 65,552 B and, with all the small objects (≈ 0.4–0.8 KB), ≤ 67,000 B. Instrument allowance: the
> histogram is exact to the byte for live objects, but other live state moves between H0 and H1 (map tables, stats,
> class metadata objects): −1 MiB / +2 MiB.
>
> | Band | Test | Quantity | Frozen band |
> |---|---|---|---|
> | U-V | all | validity | `O37-ENV` printed; surefire `Tests run: 1, Failures: 0, Errors: 0`; in test 1 every queue got n_i > Q offers (the limit is driven past at every Q) |
> | U1a | 1, each Q ∈ {16, 64, 1024, 4096} | staged | per-queue sizes = per-queue min(Q, n_i) exactly; queued = `ramCache` size = `getBlockCount()` = Σ min(Q, n_i) (= T·Q = 48 / 192 / 3,072 / 12,288 when every n_i > Q) |
> | U1b | 1 | rejected | `failedInserts` = N − Σ min(Q, n_i) exactly (N = 4·T·Q + 64 = 256 / 832 / 12,352 / 49,216) |
> | U1c | 1 | accounted bytes | `heapSize()` = Σ `heapSize()` of the admitted blocks, exactly |
> | U1d | 1 | live staged objects | live `RAMQueueEntry` H1 − H0 = Σ min(Q, n_i) exactly |
> | U1e | 1 | retained heap | histogram Total H1 − H0 ∈ [S × 65,552 − 1 MiB, S × 67,000 + 2 MiB], S = Σ min(Q, n_i) |
> | U2 | 2, Q = 256 | in-flight batch | queues empty after the writers' take; staged while gated = exp1 + exp2 exactly (= 2·T·Q = 1,536 when every n_i > Q) and ≤ T·(2Q + 1) = 1,539; queued while gated = exp2; `ramCache` empty within 30 s of opening the gate |
> | U3 | 3, Q = 16, wait 100 ms | wait path | per-queue sizes = min(16, n_i); staged = Σ min(16, n_i); failed = 78 − staged; elapsed ∈ [failed × 100 − 50, failed × 100 + 5,000] ms |
> | U4 | 4, Q = 1024, N = 768 | below the limit | staged = 768, failed = 0, `heapSize()` = Σ `heapSize()` of the 768 blocks |
>
> Recorded only (no band): the warm-up arm; `[B` deltas; per-arm offer time; test 2's `heapSize`, `blockCount` and
> `realCacheSize` after the drain; the upstream `TestBucketWriterThread` result.
>
> | Observation (unit, as amended) | Verdict |
> |---|---|
> | U-V holds and U1–U4 all hold: staged = Σ min(Q, n_i) (= T·Q) at every Q, the rest rejected, live entries and retained heap follow the staged count and so scale with Q | **Confirmed — caps** |
> | staged > Σ min(Q, n_i) in test 1 or 3, or staged while gated > T·(2Q + 1) in test 2 | **Refuted — does not cap** (something stages blocks beyond the queue capacity) |
> | staged the same for all four Q | **Refuted — does not cap** (Q does not govern staging) |
> | the count bands (U1a, U1b, U1d, U2 counts, U3 counts, U4 counts) hold but U1e's retained heap exceeds 2 × its upper bound at some Q | **Refuted — does not cap** (counter capped, real resource grows) |
> | the count bands hold, and another band (U1c, U1e within 2 × its upper bound, U3 elapsed, U2 drain time) is missed | **Partial — caps** (does not settle the tier, 2026-12-07 tier rule) |
> | U-V fails (some n_i ≤ Q, the test did not run, or it errored) | **Not confirmed** / **Invalid** (harness error) |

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

> **A1 (stage-4 audit, 2026-12-08) — cluster environment (replaces the B3a build, start/stop and `jps` lines; values in the
> tables are unchanged unless named).** Node `pc75`, run folder `$R` = `/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-run1`, `$RUN` in this section = `$R/cluster`.
> - **No build.** The node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07 with
>   `-Dhadoop.profile=3.0`) is copied to `$R/cluster/hbase` (`harness/cluster-run.sh precheck`); the filed full
>   `mvn clean install` would overwrite the shared `~/.m2`.
> - **Daemons** start and stop with `hbase-daemon.sh` (zookeeper, master, regionserver; `hbase master stop
>   --shutDownCluster`, then `hbase-daemon.sh stop zookeeper`), waiting for each JVM pid: `start-hbase.sh`/`stop-hbase.sh`
>   ssh to localhost, which fails on these nodes. `jps` is replaced by `ps -eo user,pid,comm | awk '$3=="java"'`.
> - `HBASE_OPTS="-XX:+UseG1GC"` is set explicitly (with `HBASE_OPTS` unset, `bin/hbase:160-170` adds CMS on JDK 8, which
>   conflicts with the RegionServer's G1); conf in `$R/cluster/conf` (`HBASE_CONF_DIR`), logs and pids per arm under
>   `$R/cluster/out/<arm>/`; `hbase.wal.dir` on the local FS with `hbase.wal.provider=filesystem`;
>   `hbase.zookeeper.quorum=localhost`; default ports (checked free).
> - **Byteman**: the 4.0.20 agent jar already in the node's `~/.m2` (`org/jboss/byteman/byteman/4.0.20`, copied to
>   `$R/cluster/byteman/byteman.jar`) instead of downloading 4.0.23; 4.0.20 supports JDK 8, and the rule uses only
>   `AT ENTRY` and a static call.
> - `hbase.regionserver.region.split.policy=DisabledRegionSplitPolicy` (PE `--splitPolicy` for the table) so the six
>   pre-split regions do not split at 256 MiB during the load; `hbase.regionserver.compaction.enabled=false` in the read
>   arms, so every arm reads the same six HFiles.

> **A4 (stage-4 audit, 2026-12-08) — the writer stall (replaces `stall.btm`'s fixed `Thread.sleep(300000L)`).** The rule
> calls a helper instead of sleeping a fixed time:
> ```
> RULE o37 hold BucketCache writer while the stall flag exists
> CLASS org.apache.hadoop.hbase.io.hfile.bucket.BucketCache
> METHOD doDrain
> AT ENTRY
> IF true
> DO o37.Hold.hold("<$R>/cluster/stall.flag", $1.size())
> ENDRULE
> ```
> `o37.Hold.hold` (`harness/Hold.java`, jar on the RegionServer classpath via `HBASE_CLASSPATH`) sleeps in 200-ms steps
> while the flag file exists and returns ≤ 0.2 s after it is removed, or on interrupt (shutdown). It prints to the
> RegionServer's `.out` file `HOLD first-call` (the rule is active), `HOLD begin entries=<batch size>` and `HOLD end`
> per writer thread. It only delays the consumer at `doDrain` entry, as filed (B3h); the held batch is the writer's
> receptacle, which stays in `ramCache`. Reason: the filed 300-s sleep ties the stall to the first drain after the flag is
> set and would end mid-workload if a read lasts longer; the helper makes the stall exactly the flag's lifetime and the
> drain observable at once. Checked before the freeze on an empty instance (`run1/cluster/instcheck/`).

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

> **A5 (stage-4 audit, 2026-12-08) — procedure as run (replaces B3e steps 1–5 and the sampling of B3d; the workload sizes
> of B3c are unchanged).** `harness/cluster-run.sh load`, then `arms`:
> 1. **Load** (Q = 64, flag absent): `hbase pe --nomapred --size=2 --presplit=6 --compress=NONE --blockEncoding=NONE
>    --splitPolicy=…DisabledRegionSplitPolicy sequentialWrite 4`; `flush 'TestTable'`; `major_compact 'TestTable'`;
>    poll `compaction_state` every 20 s until `NONE` with 6 store files; HFile trailers (`hbase hfile -m`); stop.
> 2. **Arms** Q64, Q1024, Q4096 (stalled) and CTL4096 (Q = 4096, no stall, the B3e step-4 control), each from a full
>    restart with the knob in `hbase-site.xml`:
>    1. wait for 8 regions online (6 + `hbase:meta` + `hbase:namespace`); record the RS command line, the
>       `writerQLen=` log line (`BucketCache.java:389-392`) and the knob in `/conf`;
>    2. **warm-up** (discarded, flag absent): `hbase pe --nomapred --size=2 --rows=2000 randomRead 1` — loads the index
>       and bloom blocks into L1 and settles the fresh JVM (stage-4 lesson of orders 2/7: a fresh JVM's first baseline
>       carries 8–18 MB freed later); its blocks drain to the IO engine; idle 20 s;
>    3. **baseline** B0 (JMX) and H0 (`jcmd GC.run` twice, then `jcmd GC.class_histogram`: Total, `[B`, live
>       `BucketCache$RAMQueueEntry` count); a 1-s JMX sampler runs from here to the end of the arm;
>    4. stalled arms: `touch` the flag; then the filed read `hbase pe --nomapred --size=2 --rows=10000 randomRead 8` in
>       the background, a histogram every 15 s while it runs (`mid1`, `mid2`, …);
>    5. idle 20 s after PE ends (JMX values are cached 10 s); S_end (JMX) and two histograms Hend1, Hend2 5 s apart;
>    6. stalled arms: remove the flag, wait 60 s, S_drain (JMX) and Hdrain;
>    7. collect the `O37 HOLD` lines and ERROR count; stop all daemons and wait for their pids.
> The filed "30 s / 60 s" samples become the 15-s `mid` histograms; `jmap -histo:live` becomes `jcmd GC.class_histogram`
> (the same live histogram, JDK 8 `jcmd`), which also gives heap-after-GC (its Total), so `GC.heap_info` is not used.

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

> **A4 (stage-4 audit, 2026-12-08), continued — cluster predictions as bands, and the readings table restated (replaces
> the "typically ≈" values of B3f and the rows of B3g; the claim B1 is unchanged).** T = 3. "rqe" = live
> `BucketCache$RAMQueueEntry` instances in a histogram (exact count of staged blocks: queued + held batches).
>
> **Retained copies counted from source.** With the pool disabled, a missed data block is read into one heap `byte[]` of
> on-disk size with header + the next block's header (`HFileBlock.readBlockData`; ≈ 65.6–66.8 KB for a 64-KiB block of
> ~1.06-KB PE cells plus checksums); `unpack` returns the same block (no compression, `HFileBlock.java:633-639`) and
> `BlockCacheUtil.getBlockForCaching` (`:276-293`) wraps the **same** buffer (`shared = !hasArray() = false`): no copy.
> Per staged block: that array + the cached `HFileBlock`, its `HFileContext` clone, `SingleByteBuff`/`HeapByteBuffer`
> duplicate and `RefCnt`, the `RAMQueueEntry`, the `BlockCacheKey` (name `String` shared) and the `ramCache` node
> (≈ 0.4–0.8 KB). Band per staged block: [65,000, 68,000] B. Other heap between H0 and Hend: L1 index/bloom blocks
> (loaded by the warm-up), RPC buffers, JVM drift (≤ 18 MB seen in earlier HBase cases): allowance −24 MiB / +40 MiB.
>
> | Band | Arms | Quantity | Frozen band |
> |---|---|---|---|
> | C-V | all | validity | RS log `writerThreadNum=3, writerQLen=<Q>`; `/conf` shows Q; RS `-Xmx4g` and the Byteman agent on its command line; 8 regions; PE read exit 0 with 8 `Finished class … over 10000 rows`; stalled arms: 3 `HOLD begin` lines (writer threads 0, 1, 2) after the flag and `l2CacheSize` at S_end = at B0 (nothing written while held); control: no `HOLD begin`; 6 store files before and after |
> | C1 | Q64, Q1024, Q4096 | cap | every stalled histogram (each `mid`, Hend1, Hend2): rqe ≤ T·(2Q + 1) = 387 / 6,147 / 24,579 |
> | C2 | Q64, Q1024, Q4096 | at the limit | Hend1 and Hend2: rqe ∈ [T·Q + T, T·(2Q + 1)] = [195, 387] / [3,075, 6,147] / [12,291, 24,579] (each queue full, each writer holding a batch of ≥ 1) |
> | C3 | Q64, Q1024, Q4096 | disallow | `blockCacheFailedInsertionCount` S_end − B0 ≥ 1,000 |
> | C4 | Q64, Q1024, Q4096 | staged memory | Hend Total − H0 Total ∈ [rqe × 65,000 − 24 MiB, rqe × 68,000 + 40 MiB], Hend = the lower-Total of Hend1/Hend2, rqe its count |
> | C5 | Q64, Q1024, Q4096 | drain | Hdrain rqe ≤ 3 |
> | C6 | CTL4096 | control, no stall | every histogram (each `mid`, Hend1, Hend2) rqe ≤ 1,229 (0.1 · T·Q) |
> | C7 | CTL4096 | control, no stall | `blockCacheFailedInsertionCount` S_end − B0 ≤ 100 |
>
> Recorded only (no band): `l2CacheCount` S_end − B0 (expected = rqe while held, the admission counter `:630`); the exact
> decomposition rqe = T·Q + Σ `HOLD begin entries`; `l2CacheSize` growth after the drain; `[B` deltas; Hdrain Total;
> l2 hit/miss counts; PE throughput; the 1-s samples.
>
> | Observation (cluster, as amended) | Verdict |
> |---|---|
> | C-V holds and C1–C7 hold at every arm: the staged count sits in [T·Q + T, T·(2Q + 1)] and rises with Q, failed inserts rise, the heap rise is the staged blocks, staging ends when the writers drain, and stays far below T·Q without a stall | **Confirmed — caps** |
> | rqe > T·(2Q + 1) in any stalled histogram | **Refuted — does not cap** (staged blocks exceed the cap) |
> | Hend rqe at Q = 4096 within 10 % of Q = 64 | **Refuted — does not cap** (Q does not govern staged memory) |
> | C1 and C2 hold but the heap rise exceeds 2 × C4's upper bound at some Q | **Refuted — does not cap** (count capped, real memory grows) |
> | C2's lower bound missed with C3 < 1,000, or the stall not active (no `HOLD begin`, `l2CacheSize` grew) | **Not confirmed** (limit not reached) |
> | C1 and C2 hold at every Q, and another band (C3, C4 within 2 × its upper bound, C5, C6, C7) is missed | **Partial — caps** (does not settle the tier) |
> | C-V fails (wrong Q, a daemon down, PE errors) | **Invalid** |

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

**2026-12-08, stage 4 run 1 (Jingsong's HBase share, node `pc75`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md).
- Audit: Ready after amendments A1–A5 (2026-12-08, above, next to the text they change); frozen sha256 of this file after
  A1–A5 and before any reading: `9f6aca64e5525f66a6604c42bf4aa397d95f3f019e7de25bc1559375e5a37eb9` (as filed:
  `dfea1cd0480475a5a0a4f94608dfed82f6a301f16c5b4eb46e00f92180f1193d`).
- **Unit (B2, A3): Confirmed — caps.** With the writers held, staged = Σ min(Q, n_i) = T·Q exactly at Q = 16 / 64 / 1024 /
  4096 (48 / 192 / 3,072 / 12,288), every further block rejected (`failedInserts` = N − staged), live `RAMQueueEntry` =
  staged, retained heap 64.9–66.3 KB per staged block (0.81 GB at Q = 4096); in-flight batch 1,536 = 2·T·Q ≤ T·(2Q + 1)
  at Q = 256; the wait path capped at 48.
- **Cluster (B3, A4): Confirmed — caps.** Writers held by a flag-controlled Byteman stall: live `RAMQueueEntry` 195 / 3,075 /
  12,293 at Q = 64 / 1024 / 4096 (= T·Q + the held batches, ≤ T·(2Q + 1)), failed insertions +74,588 / +65,095 / +36,633,
  heap rise 14.5 / 207 / 823 MB, released by the drain; without the stall 0 staged and 0 failed over 28,558 admissions.
- **Effect:** caps. **Outcome class:** true positive (estimate `positive`).
- No runbook defect; no amendment after the freeze. Left for stage 3: the build/start commands of B2a/B3a and the "≈" values
  of B2f/B3f (replaced by A1–A5 in the run). Findings: the key is a count cap whose bytes scale with BLOCKSIZE and it is
  missing from `hbase-default.xml`; rejections during a stall are visible only as a DEBUG line and the failed-insertion
  metric; `l2CacheMissCount` counts about two lookups per block read (`HFileReaderImpl.java:1408-1411`).
