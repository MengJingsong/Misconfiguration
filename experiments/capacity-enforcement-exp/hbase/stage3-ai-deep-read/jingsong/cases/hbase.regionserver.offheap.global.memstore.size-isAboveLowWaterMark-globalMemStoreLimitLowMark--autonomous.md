# hbase.regionserver.offheap.global.memstore.size — verification solution  <!-- file: cases/hbase.regionserver.offheap.global.memstore.size-isAboveLowWaterMark-globalMemStoreLimitLowMark--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:199`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L199), `if (getGlobalMemStoreOffHeapSize() >= globalMemStoreLimitLowMark)` in `RegionServerAccounting.isAboveLowWaterMark()` (off-heap branch). Not a helper unit. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous stage-3 agent, 2026-12-07 |
| Estimate | `positive`: the check is the trigger of the RegionServer's global-pressure flushing for an off-heap memstore; once the accounted off-heap memstore size reaches `offheap.global.memstore.size × lower.limit` the flush handlers flush the largest region (by off-heap size) until it is back below the mark, so the accounted off-heap memstore size, and with it the number of MSLAB DirectByteBuffer chunks the pool ever has to create, tracks the low mark (bounded above by the pooled-chunk cap 0.9 × the key, after which chunks spill on-heap). |
| Ground | — |

> **Link rule.** Two places must be links, not plain `file:line`: **the constraint's
> declaration** (A1) and **the if statement** (the check; the Entry pointer row above and
> A3). Use a permalink at the pinned tag.

## A. Constraint trace

**A1. The constraint.**

- **Name:** `hbase.regionserver.offheap.global.memstore.size` (primary; the one a user tunes to size the off-heap memstore). The limit-side operand at the check, `globalMemStoreLimitLowMark`, is derived from two sources:
  1. `hbase.regionserver.offheap.global.memstore.size` (this key), and
  2. `hbase.regionserver.global.memstore.size.lower.limit` (`MemorySizeUtil.MEMSTORE_SIZE_LOWER_LIMIT_KEY`, `MemorySizeUtil.java:44-45`), a fraction of the upper limit, default `DEFAULT_MEMSTORE_SIZE_LOWER_LIMIT = 0.95f` (`MemorySizeUtil.java:55`). For the off-heap case the deprecated `hbase.regionserver.global.memstore.lowerLimit` is **not** honoured: the constructor passes `honorOldConfig = (memType == HEAP)` = false (`RegionServerAccounting.java:59-60`), so `getGlobalMemStoreHeapLowerMark` returns the new key or 0.95 (`MemorySizeUtil.java:200-212`). A value > 1.0 is clamped to 1.0 (`MemorySizeUtil.java:205-209`); values ≤ 0 are not validated.
  3. A precondition: `hbase.hregion.memstore.mslab.enabled` (`MemStoreLAB.USEMSLAB_KEY`, default `true`, `MemStoreLAB.java:49-50`, `hbase-default.xml:770-771`). If MSLAB is off, the off-heap key is ignored with a WARN and the memstore is on-heap (`MemorySizeUtil.java:239-251`), so the line-199 branch is never taken.
- **Kind:** configuration key.
- **Declared:** [`MemorySizeUtil.java:50-51`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L50-L51) (`OFFHEAP_MEMSTORE_SIZE_KEY`); `hbase-default.xml:784-793` (value `0`, "Unit: megabytes").
- **Unit:** megabytes (MiB): `long offheapMSGlobal = conf.getLong(OFFHEAP_MEMSTORE_SIZE_KEY, 0)` then `offheapMSGlobal * 1024 * 1024` bytes (`MemorySizeUtil.java:233-242`).
- **Default:** 0 both in the Java fallback (`MemorySizeUtil.java:233`) and in `hbase-default.xml:786`; they agree. 0 means "off-heap memstore disabled" (`offheapMSGlobal > 0` test at `MemorySizeUtil.java:234`); then `memType = HEAP` and the line-195 branch runs instead of line 199. For `lower.limit`, `hbase-default.xml:322-323` has an empty `<value>` intentionally (comment at `:327-330`), so the Java default 0.95 wins.
- **Derivation of the operand:** `globalMemStoreLimit = offheapMB × 2^20` (`MemorySizeUtil.java:241`, stored at `RegionServerAccounting.java:57`); `globalMemStoreLimitLowMark = (long)(globalMemStoreLimit × lowMarkPercent)` (`RegionServerAccounting.java:70-71`). `setGlobalMemStoreLimits` (the HeapMemoryManager tuner) does **not** change it for off-heap: the off-heap branch only updates the on-heap limits (`RegionServerAccounting.java:95-104`).
- **How set:** `hbase-site.xml` on the RegionServer (or `-D` on the daemon). Read once in the `RegionServerAccounting` constructor (built at `HRegionServer.java:689`) and in `initializeMemStoreChunkCreator` (`HRegionServer.java:1804-1825`); `MemStoreFlusher` has no `onConfigurationChange` for it (only `hbase.hstore.flusher.count`, `MemStoreFlusher.java:951-965`). **A RegionServer restart is required**; `update_config` has no effect.
- **Read by:** every RegionServer (and the HMaster, which extends HRegionServer and calls `initializeMemStoreChunkCreator()` for its local store region, `HMaster.java:952-954`). The JVM must also have `-XX:MaxDirectMemorySize` large enough (`HBASE_OFFHEAPSIZE` in `hbase-env.sh` → `bin/hbase:188-189`).

**A2. What it caps.**

- **Resource:** RegionServer **off-heap (direct) memory** used by memstore MSLAB chunks (`OffheapChunk.allocateDataBuffer` → `ByteBuffer.allocateDirect(size)`, `OffheapChunk.java:41-46`).
- **Quantity compared:** `RegionServerAccounting.globalMemStoreOffHeapSize` (a `LongAdder`, `RegionServerAccounting.java:41`), the sum over all regions of per-cell "off-heap size" increments. Per cell added, `Segment.offHeapSizeChange` adds `cell.heapSize()` when the segment's MSLAB is off-heap (`Segment.java:363-378`); for a cell copied into a direct chunk (`ByteBufferChunkKeyValue`), `heapSize() = align(FIXED_OVERHEAD) + serializedSize` (`ByteBufferKeyValue.java:263-268`, `FIXED_OVERHEAD` at `:40-41`), i.e. the KeyValue bytes in the chunk plus ~40 bytes of object overhead. The increments reach the global counter through `HRegion.incMemStoreSize → rsAccounting.incGlobalMemStoreSize` (`HRegion.java:1343-1351`, `RegionServerAccounting.java:143-147`) and are removed after a flush through `decrMemStoreSize` (`HRegion.java:1358-1365`).
- So the operand is an **accounting proxy** of direct bytes, not a measurement: it counts cell bytes (+overhead), not chunk bytes (chunks are 2 MiB and partly filled), and it does not know whether a chunk is actually direct (see A3 overflow).

**A3. Mechanism.**

1. Startup: `MemorySizeUtil.getGlobalMemStoreSize` returns `(offheapMB×2^20, NON_HEAP)` when the key > 0 and MSLAB is on (`MemorySizeUtil.java:232-242`). `RegionServerAccounting` stores the limit and low mark (`RegionServerAccounting.java:55-74`). `MemStoreFlusher` logs `globalMemStoreLimit=…, globalMemStoreLimitLowMark=…, Offheap=true` (`MemStoreFlusher.java:130-136`) — the knob check.
2. Chunk pool: `initializeMemStoreChunkCreator` uses the same global size with `poolSizePercentage = 1.0` for off-heap (`HRegionServer.java:1809-1823`). The data pool gets `maxCount = (int)(globalMemStoreSize × (1 − indexChunkSizePercent) × 1.0 / chunkSize)` (`ChunkCreator.java:95-97, 482`), with defaults `chunkSize = 2 MiB`, `indexchunksize.percent = 0.1`, `initialsize = 0.0` (`MemStoreLAB.java:53-65`). So at most `0.9 × key` MiB of **direct** data chunks are ever created; chunks are created lazily (`ChunkCreator.java:360-380`) and, when returned, kept in the pool (never freed) (`ChunkCreator.java:390-399`). When the pool has created `maxCount` chunks and none is free, a new chunk is created **on-heap** (`createChunk(false, …)` → `OnheapChunk`, `ChunkCreator.java:189-203, 237-246`).
3. Write path: every mutate/multi/checkAndMutate/replay RPC calls `MemStoreFlusher.reclaimMemStoreMemory()` before applying the batch (`RSRpcServices.java:672, 1069, 1235, 3018`). It first tests the **high** mark (`RegionServerAccounting.isAboveHighWaterMark`, off-heap branch `RegionServerAccounting.java:174`: `offHeapSize >= globalMemStoreLimit`); if above, the handler **blocks** (5 s waits, re-checked) until below (`MemStoreFlusher.java:713-777`). Otherwise it tests the **low** mark (`MemStoreFlusher.java:780-783`) and, if above, calls `wakeupFlushThread()` (enqueue `WAKEUPFLUSH_INSTANCE`).
4. **The check** — [`RegionServerAccounting.java:199`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L199): `if (getGlobalMemStoreOffHeapSize() >= globalMemStoreLimitLowMark) return FlushType.ABOVE_OFFHEAP_LOWER_MARK;` else, at `:203`, `getGlobalMemStoreHeapSize() >= globalOnHeapMemstoreLimitLowMark` (on-heap overhead of the off-heap memstore, limit `= heapMax × hbase.regionserver.global.memstore.size × lower.limit`, `:72-74`) → `ABOVE_ONHEAP_LOWER_MARK`; else `NORMAL`.
5. Outcome when reached: each `FlushHandler` (default 2, `hbase.hstore.flusher.count`) that dequeues the wake-up token or times out its poll (`hbase.server.thread.wakefrequency`, 10 s) calls `isAboveLowWaterMark()` (`MemStoreFlusher.java:322-324`); if not `NORMAL` it calls `flushOneForGlobalPressure(type)` (`:334`), re-enqueues a wake-up (`:344`), and loops — so flushing continues one region at a time until the line-199 test is false. `flushOneForGlobalPressure` sorts regions by **off-heap** memstore size for `ABOVE_OFFHEAP_*` (`:153-155`, `HRegionServer.java:3261-3269`), prefers the biggest region without too many store files but takes a region > 2× bigger regardless (`:170-224`), logs `Flush of region … due to global heap pressure. Flush type=ABOVE_OFFHEAP_LOWER_MARK, Total Memstore Heap size=…, Total Memstore Off-Heap size=…, Region memstore size=…` (`:272-280`) and flushes all its stores (`flushRegion(..., true, null, …)` → `region.flushcache(null, …)`, `:281, 612-629`). After the flush commits, the region's off-heap size is subtracted, and the snapshot's MSLAB chunks go back to the pool.
6. Nothing is rejected at the low mark: writes continue; the low mark only **starts** background flushing. The hard stop is the high mark (step 3).

Bypasses / overshoots:
- Between crossing the low mark and the flush completing, writes continue; the operand overshoots by (write rate × (wake latency + flush time)), bounded by the high mark (blocking).
- Cells larger than `hbase.hregion.memstore.mslab.max.allocation` (256 KiB, `MemStoreLAB.java:57-58`) are not copied into MSLAB (`MemStoreLABImpl.java:187-189`, `Segment.java:157-169`): they stay on heap but are still accounted as off-heap, because `offHeapSizeChange` asks the segment's MSLAB, not the cell (`Segment.java:366-374`, `MemStoreLABImpl.java:392-394`). Over-count of direct memory.
- Pool overflow: chunks beyond `maxCount` are on-heap (`ChunkCreator.java:201-203`) but their cells are still accounted as off-heap. With the default `lower.limit` 0.95, the low mark (0.95 × key, in accounted bytes ≈ 1.04 × chunk bytes for 1 KB cells) sits right at the data-pool capacity (0.9 × key), so with defaults the **pool cap**, not the low mark, is what bounds direct memory.
- Direct memory is a high-water mark: pooled chunks are never released (`ChunkCreator.java:390-399`; tuner shrink is disabled for off-heap, `:430-435`).
- If no region can be flushed (`flushOneForGlobalPressure` returns false), the handler sleeps 1 s and retries (`MemStoreFlusher.java:334-342`); the operand then grows to the high mark and writers block.
- Region-open failure leaks chunks if `dropMemStoreContents` fails (`HRegion.java:975-990`).

**A4. Other consumers.** Direct memory in the same RegionServer outside this constraint: the RPC `ByteBuffAllocator` reservoir (`hbase.server.allocator.pool.enabled`, up to `handlers × (2 MiB / 65 KiB) × 2` buffers of 65 KiB ≈ 125 MiB with 30 handlers, `ByteBuffAllocator.java:121, 182-185`); Netty transport buffers (with Unsafe on JDK 8 these are "no-cleaner" buffers and are not counted in the `direct` BufferPool MXBean); an off-heap BucketCache (`hbase.bucketcache.ioengine=offheap`, not configured here); the index-chunk pool (only used by CompactingMemStore with CHUNK_MAP index; default memstore type NONE, `CompactingMemStore.java:53-56`); the HMaster's local store region's MSLAB (separate JVM in the cluster tier, same JVM in the unit tier). On-heap: the memstore's CSLM index entries and cell objects (`Segment.heapSizeChange`, `:346-361`), which are guarded separately by the line-203 branch.

**A5. Evidence beyond the source.**
- HBASE-15786 "Create DBB backed MSLAB pool" (introduced the key; release note in `RELEASENOTES.md:7888-7890`): https://issues.apache.org/jira/browse/HBASE-15786 — states the whole size is used for the MSLAB pool and that MSLAB must be on.
- Existing unit test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java:88-99` (`testOffheapMemstoreLowerWaterMarkLimitsDueToDataSize`) asserts `ABOVE_OFFHEAP_LOWER_MARK` with a 1 GiB key and 1 GiB accounted off-heap size — it checks the comparison only, not the flushing or memory.
- `hbase-default.xml:784-793` (unit MB), `:322-331` (lower.limit semantics).

## B. Verification solution

**B1. Claim under test.** With `hbase.regionserver.offheap.global.memstore.size = L` MiB and `hbase.regionserver.global.memstore.size.lower.limit = f`, under a sustained write load larger than L, the RegionServer's accounted global off-heap memstore size rises to `L·f`, global-pressure flushes of type `ABOVE_OFFHEAP_LOWER_MARK` start there, and it then stays in a band just around `L·f` (never reaching L except transiently); the direct memory held by MSLAB chunks follows `min(L·f / r + slack, ⌊0.9·L/2 MiB⌋·2 MiB)` (r ≈ 1.04 accounted/chunk bytes for 1 KB cells). The claim is wrong if the plateau of either quantity does not move with `L·f` while staying below the pool cap.

### B2. Unit tier

One JVM: `HBaseTestingUtility.startMiniCluster(1)` (MiniZK + MiniDFS + 1 master + 1 RS in the test JVM), table writes through the normal client API, and a sampler thread reading the check's own operand from the RS's `RegionServerAccounting`.

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5. Work on a private copy, never the shared tree:
  ```
  export WORK=/mydata/s4-offheap-lowmark            # local disk, ≥ 20 GB free
  mkdir -p $WORK && rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/
  cd $WORK/hbase-src
  mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0
  ```
- Test source: `$WORK/hbase-src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestOffheapMemstoreLowMark.java` (package `regionserver` so it can call package-private `RegionServerAccounting.getGlobalMemStoreLimitLowMark()`, `ChunkCreator.numberOfMappedChunks()` and `ChunkCreator.getMaxCount()`).
- JVM: surefire defaults (`-Xmx2200m`, `pom.xml:728`); `MaxDirectMemorySize` then defaults to the max heap (~2.1 GiB), enough for L ≤ 256. Tag the class `LargeTests` (13 min class timeout, `HBaseJupiterExtension.java:87`) and run with `-PrunLargeTests` (`pom.xml:4849-4858`; the default profile runs only Small/Medium).
- **One knob value per JVM**: `ChunkCreator` is a static singleton that ignores later `initialize` calls (`ChunkCreator.java:120-128`), and surefire uses `reuseForks=false` (`pom.xml:1696`), so each `mvn test` invocation is one fresh JVM with one configuration.

**B2b. Knobs.** Passed as `-D` system properties to the test (surefire forwards Maven user properties to the forked JVM; the test also falls back to environment variables `OFFHEAP_MB` / `LOWER_LIMIT`):

| Series | `offheapMB` (L) | `lowerLimit` (f) | `L·f` (low mark) | data-pool cap ⌊0.9·L/2⌋ chunks |
|---|---|---|---|---|
| U-f | 128 | 0.3 | 38.4 MiB | 57 (114 MiB) |
| U-f | 128 | 0.5 | 64 MiB | 57 |
| U-f | 128 | 0.7 | 89.6 MiB | 57 |
| U-f | 128 | 0.95 (default; also run once with the key unset) | 121.6 MiB | 57 |
| U-L | 64 | 0.5 | 32 MiB | 28 (56 MiB) |
| U-L | 256 | 0.5 | 128 MiB | 115 (230 MiB) |
| U-0 (control) | 0 (off-heap disabled) | 0.5 | n/a (on-heap path, line 195) | no direct chunks |

f ≤ 0.7 keeps the low mark well below the pool cap so the low mark, not the pool, is what binds; f = 0.95 is the default and shows the pool-cap interaction; two values of L at fixed f separate "follows L·f" from "follows f only".

Fixed settings in the test's `Configuration` (before `startMiniCluster`): `hbase.hregion.memstore.flush.size = 4294967296` (no per-region size flushes), `hbase.regionserver.optionalcacheflushinterval = 0` (no periodic flush, `HRegion.java:2675`), `hbase.server.allocator.pool.enabled = false` (RPC buffers on heap, removes a direct-memory consumer), `hbase.hstore.blockingStoreFiles = 1000`, `hbase.regionserver.global.memstore.size = 0.4` (default, explicit), MSLAB enabled (default). Table: 8 regions, compaction disabled, `DisabledRegionSplitPolicy`, `Durability.SKIP_WAL` (no WAL-count flushes).

**B2c. Workload.** N = 1,050,000 puts, row = 16 bytes (`%02d` region prefix 00..07 + `%014d` sequence, round-robin over 8 regions), family `f`, qualifier `q`, value 1000 random bytes. Serialized KeyValue = 4+4 + (2+16+1+1+1+8+1) + 1000 = 1038 B; accounted off-heap per cell ≈ 1038 + 40 = 1078 B (r ≈ 1.04). Total ≈ 1.04 GiB of cell bytes, ≥ 4 × L for every L ≤ 256 and ≥ 8 × the largest low mark (128 MiB), so the low mark is crossed many times. Writes via one `BufferedMutator` (write buffer 2 MiB) from 4 writer threads.

**B2d. Observables and instruments.**
- Operand: `rsAcct.getGlobalMemStoreOffHeapSize()` (the exact left side of line 199), sampled every 5 ms by a sampler thread; also `rsAcct.isAboveLowWaterMark()` and `isAboveHighWaterMark()` results per sample, `getGlobalMemStoreHeapSize()`.
- Limit: `rsAcct.getGlobalMemStoreLimitLowMark()`, `getGlobalMemStoreLimit()`, `isOffheap()` read once (knob check).
- Direct memory: `BufferPoolMXBean` named `direct` → `getMemoryUsed()`, `getCount()` (each 2 MiB chunk is one buffer); chunk counts: `ChunkCreator.getInstance().numberOfMappedChunks()` (pooled + live; includes on-heap overflow chunks while live) and `getMaxCount()`.
- Flushes: RS log lines `Flush of region … Flush type=ABOVE_OFFHEAP_LOWER_MARK` and `Blocking updates: the global offheap memstore datasize` (grep `target/surefire-reports/*-output.txt`).
- Not directly observable: which chunks are on-heap overflow (no counter; infer from `numberOfMappedChunks() > getMaxCount()` or direct `MemoryUsed` flat while mapped chunks rise).
- Output: CSV `target/offheap-lowmark-L<L>-f<f>.csv` with `t_ms,offHeap,heap,lowType,highType,directUsed,directCount,mappedChunks`, plus a summary line printed to stdout.

Test sketch (complete enough to compile with the module's test classpath):

```java
package org.apache.hadoop.hbase.regionserver;

import java.io.PrintWriter;
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.io.util.MemorySizeUtil;
import org.apache.hadoop.hbase.testclassification.LargeTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(LargeTests.TAG)
public class TestOffheapMemstoreLowMark {
  private static String knob(String p, String env, String dflt) {
    String v = System.getProperty(p);
    if (v == null) v = System.getenv(env);
    return v == null ? dflt : v;
  }

  @Test
  public void run() throws Exception {
    long offheapMB = Long.parseLong(knob("offheapMB", "OFFHEAP_MB", "128"));
    String lower = knob("lowerLimit", "LOWER_LIMIT", "0.5"); // "unset" = do not set the key
    long nPuts = Long.parseLong(knob("nPuts", "N_PUTS", "1050000"));
    HBaseTestingUtility util = new HBaseTestingUtility();
    Configuration c = util.getConfiguration();
    c.setLong(MemorySizeUtil.OFFHEAP_MEMSTORE_SIZE_KEY, offheapMB);
    if (!"unset".equals(lower)) c.set(MemorySizeUtil.MEMSTORE_SIZE_LOWER_LIMIT_KEY, lower);
    c.setLong("hbase.hregion.memstore.flush.size", 4L << 30);
    c.setLong("hbase.regionserver.optionalcacheflushinterval", 0);
    c.setBoolean("hbase.server.allocator.pool.enabled", false);
    c.setInt("hbase.hstore.blockingStoreFiles", 1000);
    util.startMiniCluster(1);
    try {
      HRegionServer rs = util.getMiniHBaseCluster().getRegionServer(0);
      RegionServerAccounting acct = rs.getRegionServerAccounting();
      System.out.printf("KNOB offheap=%s limit=%d lowMark=%d poolMax=%d%n", acct.isOffheap(),
        acct.getGlobalMemStoreLimit(), acct.getGlobalMemStoreLimitLowMark(),
        ChunkCreator.getInstance() == null ? -1 : ChunkCreator.getInstance().getMaxCount());
      TableName tn = TableName.valueOf("lowmark");
      byte[][] splits = new byte[7][];
      for (int i = 1; i <= 7; i++) splits[i - 1] = Bytes.toBytes(String.format("%02d", i));
      util.getAdmin().createTable(TableDescriptorBuilder.newBuilder(tn)
        .setColumnFamily(ColumnFamilyDescriptorBuilder.of("f"))
        .setCompactionEnabled(false).setDurability(Durability.SKIP_WAL)
        .setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName()).build(), splits);
      util.waitTableAvailable(tn);
      BufferPoolMXBean direct = ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)
        .stream().filter(b -> b.getName().equals("direct")).findFirst().get();
      AtomicBoolean stop = new AtomicBoolean();
      AtomicLong maxOff = new AtomicLong(), maxDirect = new AtomicLong(), maxMapped = new AtomicLong();
      long baseDirect = direct.getMemoryUsed();
      long t0 = System.currentTimeMillis();
      String csv = "target/offheap-lowmark-L" + offheapMB + "-f" + lower + ".csv";
      Thread sampler = new Thread(() -> {
        try (PrintWriter w = new PrintWriter(csv)) {
          w.println("t_ms,offHeap,heap,lowType,highType,directUsed,directCount,mappedChunks");
          while (!stop.get()) {
            long off = acct.getGlobalMemStoreOffHeapSize();
            long d = direct.getMemoryUsed();
            ChunkCreator cc = ChunkCreator.getInstance();
            long m = cc == null ? -1 : cc.numberOfMappedChunks();
            maxOff.accumulateAndGet(off, Math::max);
            maxDirect.accumulateAndGet(d, Math::max);
            maxMapped.accumulateAndGet(m, Math::max);
            w.printf("%d,%d,%d,%s,%s,%d,%d,%d%n", System.currentTimeMillis() - t0, off,
              acct.getGlobalMemStoreHeapSize(), acct.isAboveLowWaterMark(),
              acct.isAboveHighWaterMark(), d, direct.getCount(), m);
            Thread.sleep(5);
          }
        } catch (Exception e) { throw new RuntimeException(e); }
      });
      sampler.start();
      int threads = 4;
      Thread[] ws = new Thread[threads];
      for (int t = 0; t < threads; t++) {
        final int id = t;
        ws[t] = new Thread(() -> {
          try (BufferedMutator bm = util.getConnection().getBufferedMutator(
            new BufferedMutatorParams(tn).writeBufferSize(2L << 20))) {
            byte[] v = new byte[1000];
            for (long i = id; i < nPuts; i += threads) {
              ThreadLocalRandom.current().nextBytes(v);
              byte[] row = Bytes.toBytes(String.format("%02d%014d", i % 8, i / 8));
              bm.mutate(new Put(row).addColumn(Bytes.toBytes("f"), Bytes.toBytes("q"), v.clone()));
            }
          } catch (Exception e) { throw new RuntimeException(e); }
        });
        ws[t].start();
      }
      for (Thread w : ws) w.join();
      Thread.sleep(15000); // let the flushers drain to below the low mark
      stop.set(true);
      sampler.join();
      System.out.printf("SUMMARY L=%d f=%s lowMark=%d maxOffHeap=%d endOffHeap=%d baseDirect=%d "
        + "maxDirect=%d maxMappedChunks=%d%n", offheapMB, lower,
        acct.getGlobalMemStoreLimitLowMark(), maxOff.get(), acct.getGlobalMemStoreOffHeapSize(),
        baseDirect, maxDirect.get(), maxMapped.get());
    } finally {
      util.shutdownMiniCluster();
    }
  }
}
```

**B2e. Procedure.**
1. Build as in B2a; write the test file into `$WORK/hbase-src/...` (never into `~/hbase-2.6.7` or the shared repository).
2. For each row of B2b, a separate invocation:
   ```
   cd $WORK/hbase-src
   mvn -pl hbase-server test -PrunLargeTests -Dhadoop.profile=3.0 \
     -Dtest=TestOffheapMemstoreLowMark -DoffheapMB=128 -DlowerLimit=0.5 -Dsurefire.timeout=1800 \
     2>&1 | tee $WORK/unit-L128-f0.5.log
   ```
   (U-0: `-DoffheapMB=0`; "unset": `-DlowerLimit=unset`.)
3. Collect `hbase-server/target/offheap-lowmark-*.csv`, the `KNOB` and `SUMMARY` lines, and grep the surefire output for `Flush type=ABOVE_OFFHEAP_LOWER_MARK` (count, and the `Total Memstore Off-Heap size=` values) and `Blocking updates`.
4. Between runs: `rm -rf hbase-server/target/test-data`; after the last run `jps` must show no `surefire` JVM.

**B2f. Predictions.** (stated before any run; MiB = 2^20 B; "band" = samples after the first crossing and before the writers stop)
- Knob check: `KNOB offheap=true limit=L·2^20 lowMark=(long)(L·2^20·f) poolMax=⌊0.9·L/2⌋` (L=128 → 57). U-0: `offheap=false`.
- U-f (L=128): first `ABOVE_OFFHEAP_LOWER_MARK` flush logged with `Total Memstore Off-Heap size` ≥ L·f; max sampled operand in [L·f, L·f + 0.15·L]: f=0.3 → [38.4, 57.6] MiB; 0.5 → [64, 83.2]; 0.7 → [89.6, 108.8]; 0.95 → [121.6, 128] (here the high mark 128 MiB is only 6.4 MiB above; brief `ABOVE_OFFHEAP_HIGHER_MARK` samples and `Blocking updates` lines may appear). In the band the operand oscillates between ≈ (7/8)·L·f (one of 8 equal regions flushed) and the max. Max operand strictly increasing in f. Number of `ABOVE_OFFHEAP_LOWER_MARK` flush lines ≈ 1.1 GiB / (L·f/8) (e.g. ≈ 230 at f=0.3, ≈ 140 at 0.5), i.e. decreasing in f. After the 15 s drain the operand < L·f.
- U-L (f=0.5): max operand in [L·f, L·f+0.15·L]: 64 → [32, 41.6] MiB; 128 → [64, 83.2]; 256 → [128, 166.4].
- Direct memory (maxDirect − baseDirect) ≈ maxMappedChunks × 2 MiB while below the pool cap: ≈ L·f/1.04 + ≤ 8 partial chunks (16 MiB) + chunks for writes during a flush; i.e. within [0.9·L·f, L·f + 0.2·L]: L=128 f=0.3 → [35, 64] MiB; f=0.5 → [58, 90]; f=0.7 → [81, 115] but ≤ 114 MiB pool cap; f=0.95 → exactly the cap, 57 × 2 MiB = 114 MiB, with `maxMappedChunks > 57` (on-heap overflow). U-L: 64 → ≤ 56 MiB cap; 256 → [115, 179] MiB.
- U-0: direct memory does not grow with the workload (≤ baseline + a few MiB); line-199 branch never evaluated (lowType only `ABOVE_ONHEAP_LOWER_MARK` or `NORMAL`).
- Heap operand stays ≪ on-heap low mark (≈ 0.4·0.95·2.1 GiB ≈ 800 MiB; per cell ≈ 48 B → < 15 MiB at L=256), so no `ABOVE_ONHEAP_LOWER_MARK` flushes in U-f/U-L.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Max operand ∈ [L·f, L·f+0.15·L] for every run, increasing with L·f across U-f and U-L; flushes typed `ABOVE_OFFHEAP_LOWER_MARK` begin at ≥ L·f | Claim confirmed for the operand: line 199 drives flushing at the low mark |
| Direct (and mapped chunks) increase with L·f below the cap, and stop at ⌊0.9L/2⌋·2 MiB at f=0.95 while mapped chunks exceed it | Direct memory follows the low mark until the pool cap binds; the default 0.95 is capped by the pool |
| Operand grows to ≈ L (high mark) with `Blocking updates` in runs with f ≤ 0.7, or flushes start only at L | **Claim wrong**: the low mark is not what governs; the high mark is |
| Max operand the same for f = 0.3 and f = 0.7 (within 10 %) | **Claim wrong** (low mark ineffective) |
| Operand ≫ L (no blocking) | Accounting or blocking broken; claim wrong and a larger defect |
| Flushes typed `ABOVE_ONHEAP_LOWER_MARK` dominate | Heap branch (line 203) is binding, not line 199; reduce cell count overhead (bigger values) and rerun — not confirmed |
| No `ABOVE_OFFHEAP_LOWER_MARK` flush ever and operand never ≥ L·f | Workload too small or knob not applied (check KNOB line) — not confirmed |
| Direct memory flat while operand moves (f ≤ 0.7) | Chunks not direct (MSLAB disabled? pool full from start?) — inspect KNOB line; the operand claim stands but the actual-resource claim is refuted for this run |

**B2h. Controls.**
- KNOB line proves `isOffheap()` and the exact low mark used.
- U-0 (off-heap disabled) shows the same workload produces no direct-memory growth, so growth in other runs is due to MSLAB off-heap chunks.
- f=0.95 vs f ≤ 0.7: distinguishes the low mark from the pool cap.
- Two L at fixed f: distinguishes "follows L·f" from "follows f".
- Per-region flush size 4 GiB, periodic flush off, SKIP_WAL, compaction off, split off: removes every other flush trigger, so every flush in the log should be a global-pressure flush; any other flush reason in the log is a confound to report.
- RPC allocator pool off: removes the main other direct-memory consumer.

### B3. Cluster tier

Pseudo-distributed HBase on one Linux host from a tarball built from the tag: HBase-managed ZooKeeper, one HMaster, one RegionServer, `hbase.rootdir` on the local filesystem.

**B3a. Environment and build.**
- Host: Linux, ≥ 8 GiB free RAM, ≥ 4 cores, ≥ 30 GiB free on a local disk mounted at `/mydata`. JDK 8 (or 11), Maven ≥ 3.5.
- Build (in the private copy from B2a):
  ```
  cd $WORK/hbase-src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p $WORK/dist && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $WORK/dist
  export HBASE_HOME=$WORK/dist/hbase-2.6.7
  ```
- Directories (local disk only): `$WORK/data/root` (`hbase.rootdir`), `$WORK/data/wal` (`hbase.wal.dir`), `$WORK/data/tmp` (`hbase.tmp.dir`), `$WORK/data/zk` (`hbase.zookeeper.property.dataDir`), `$WORK/logs` (`HBASE_LOG_DIR`), `$WORK/pids` (`HBASE_PID_DIR`).
- `$HBASE_HOME/conf/hbase-env.sh` (append):
  ```
  export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64     # adjust
  export HBASE_HEAPSIZE=2G
  export HBASE_OFFHEAPSIZE=3G          # -XX:MaxDirectMemorySize for every daemon (limit, not a reservation)
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=$WORK/logs
  export HBASE_PID_DIR=$WORK/pids
  export HBASE_REGIONSERVER_OPTS="$HBASE_REGIONSERVER_OPTS -XX:NativeMemoryTracking=summary"
  ```
- `$HBASE_HOME/conf/hbase-site.xml` (fixed part; `$WORK` written out literally):
  ```
  hbase.cluster.distributed                     = true
  hbase.rootdir                                 = file://$WORK/data/root
  hbase.wal.dir                                 = file://$WORK/data/wal
  hbase.tmp.dir                                 = $WORK/data/tmp
  hbase.zookeeper.quorum                        = localhost
  hbase.zookeeper.property.dataDir              = $WORK/data/zk
  hbase.unsafe.stream.capability.enforce        = false
  hbase.hregion.memstore.flush.size             = 4294967296
  hbase.regionserver.optionalcacheflushinterval = 0
  hbase.hstore.blockingStoreFiles               = 200
  hbase.server.allocator.pool.enabled           = false
  hbase.hregion.memstore.mslab.enabled          = true
  ```
  plus the knob keys of B3b. `conf/regionservers` = `localhost`.

**B3b. Knobs.** In `hbase-site.xml`; every change needs a full restart (`stop-hbase.sh`, wipe data, `start-hbase.sh`); the keys are read only at RS construction (A1).

| Run | `hbase.regionserver.offheap.global.memstore.size` (L, MiB) | `hbase.regionserver.global.memstore.size.lower.limit` (f) | L·f | pool cap (chunks / MiB) |
|---|---|---|---|---|
| C-f1 | 512 | 0.3 | 153.6 MiB | 230 / 460 |
| C-f2 | 512 | 0.5 | 256 MiB | 230 / 460 |
| C-f3 | 512 | 0.7 | 358.4 MiB | 230 / 460 |
| C-f4 | 512 | (unset → 0.95) | 486.4 MiB | 230 / 460 |
| C-L1 | 256 | 0.5 | 128 MiB | 115 / 230 |
| C-L3 | 1024 | 0.5 | 512 MiB | 460 / 920 |
| C-0 (control) | 0 (unset) | 0.5 | on-heap memstore | none |

**B3c. Workload.** PerformanceEvaluation through the normal client API, 4 client threads, 8 pre-split regions, 1000-byte values, WAL skipped, no splits:
```
$HBASE_HOME/bin/hbase pe --nomapred --presplit=8 --valueSize=1000 --rows=1000000 \
  --writeToWAL=false --autoFlush=false \
  --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy \
  randomWrite 4 2>&1 | tee $WORK/pe-<run>.log
```
Cell: row 26 B, family `info0`, qualifier `0`, value 1000 → serialized 4+4+(2+26+1+5+1+8+1)+1000 = 1048 B, accounted ≈ 1088 B. 4 × 10^6 puts ≈ 4.2 GB written into memstores ≥ 4 × L for every L (≥ 8 × the largest low mark 512 MiB). Duration: a few minutes (PE prints throughput); the run ends when PE exits plus a 60 s drain.

**B3d. Observables and instruments.**
- Actual resource (primary): RS direct memory from the JMX servlet, sampled every 1 s:
  `curl -s 'http://localhost:16030/jmx?qry=java.nio:type=BufferPool,name=direct'` → `MemoryUsed`, `Count`, `TotalCapacity`. Since pooled chunks are never freed (A3), the plateau of `MemoryUsed` is the high-water chunk demand.
- Cross-check: `jcmd <RS pid> VM.native_memory summary` at start, end (`Internal` category on JDK 8 / `Other` on JDK 11 includes direct buffers).
- Operand (accounted, 5 s granularity): `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'` → `memStoreOffHeapSize`, `memStoreHeapSize`, `memStoreSize`, `flushQueueLength`, `updatesBlockedTime` (`MetricsRegionServerWrapperImpl.java:964`).
- Operand at every trigger (exact): RS log `Flush of region … due to global heap pressure. Flush type=ABOVE_OFFHEAP_LOWER_MARK, … Total Memstore Off-Heap size=…`; and `Blocking updates: the global offheap memstore datasize … is >= blocking …` / `Memstore is above high water mark and block … ms` (high mark).
- Knob check: RS log line `globalMemStoreLimit=…, globalMemStoreLimitLowMark=…, Offheap=true` and `Allocating data MemStoreChunkPool with chunk size 2 MB, max count …, initial count 0` (`ChunkCreator.java:488-489`).
- Disk: `du -sb $WORK/data` before/after (for space, not a claim).
- Not observable directly: number of on-heap overflow chunks (infer from `MemoryUsed` reaching the pool cap while the operand keeps rising).

Sampler (one per run):
```
RS=$(jps | awk '/HRegionServer/{print $1}')
while sleep 1; do
  t=$(date +%s)
  d=$(curl -s 'http://localhost:16030/jmx?qry=java.nio:type=BufferPool,name=direct' | python3 -c 'import sys,json;b=json.load(sys.stdin)["beans"][0];print(b["MemoryUsed"],b["Count"])')
  m=$(curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server' | python3 -c 'import sys,json;b=json.load(sys.stdin)["beans"][0];print(b["memStoreOffHeapSize"],b["memStoreHeapSize"],b["flushQueueLength"])')
  echo "$t $d $m"
done > $WORK/sample-<run>.txt
```

**B3e. Procedure.** For each run of B3b:
1. `rm -rf $WORK/data $WORK/logs && mkdir -p $WORK/data $WORK/logs $WORK/pids`; set the knob keys in `hbase-site.xml`.
2. `$HBASE_HOME/bin/start-hbase.sh`; wait until `echo status | $HBASE_HOME/bin/hbase shell -n` shows 1 live server.
3. Record the knob log lines (`grep -E 'globalMemStoreLimit=|MemStoreChunkPool' $WORK/logs/*regionserver*.log`), baseline direct `MemoryUsed` (B0) and NMT summary.
4. Start the sampler in the background; run the PE command; after PE exits wait 60 s; stop the sampler; NMT summary again.
5. Extract: max `MemoryUsed` − B0 (D), max `Count`; all `ABOVE_OFFHEAP_LOWER_MARK` lines with their `Total Memstore Off-Heap size` (first one, max, count); count of `Blocking updates` lines; max sampled `memStoreOffHeapSize`.
6. `$HBASE_HOME/bin/stop-hbase.sh`; `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer`; kill any leftover by pid.

**B3f. Predictions.** (before any run)
- Knob lines: `globalMemStoreLimit` = L MiB, `globalMemStoreLimitLowMark` = L·f, `Offheap=true`; pool `max count` = ⌊0.9·L/2⌋ (230 for 512). C-0: `Offheap=false`.
- Trigger value: first `ABOVE_OFFHEAP_LOWER_MARK` flush line has `Total Memstore Off-Heap size` ≥ L·f and ≤ L·f + 0.15·L; all such lines lie in [0.85·L·f, L·f + 0.15·L]. Max sampled `memStoreOffHeapSize` ≤ L·f + 0.15·L (C-f1 ≤ 230 MiB, C-f2 ≤ 333, C-f3 ≤ 435, C-L1 ≤ 166, C-L3 ≤ 666). Zero `Blocking updates` lines for f ≤ 0.7; possibly some for C-f4 (only 25.6 MiB between low and high mark).
- Direct memory D (pool high-water, MiB): ≈ L·f/1.04 + up to 16 MiB of partial chunks + ingest during one flush; predicted within [0.9·L·f, L·f + 0.2·L] and ≤ pool cap:
  - C-f1: [138, 256]; C-f2: [230, 358]; C-f3: [322, 460]; C-f4: = 460 (pool cap binds; `Count` growth stops at ≈ 230 chunk buffers above baseline).
  - C-L1: [115, 179]; C-L3: [461, 717].
  - Monotonic: D(C-f1) < D(C-f2) < D(C-f3) ≤ D(C-f4) = 460; D(C-L1) < D(C-f2) < D(C-L3); D roughly proportional to L·f below the cap (ratio D/(L·f) between 0.9 and 1.4 for all non-capped runs).
- C-0: D ≤ 32 MiB (no MSLAB direct chunks; only incidental buffers), flushes typed `ABOVE_ONHEAP_LOWER_MARK`.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| D and the trigger values scale with L·f as predicted, D capped at 460 MiB only in C-f4 | Claim confirmed: the low mark derived from the key governs both the accounted memstore and the real direct memory, up to the pool cap |
| D the same (±10 %) in C-f1, C-f2, C-f3 | **Claim wrong** for the actual resource: something other than the low mark (e.g. pool cap, preallocation) sets direct usage |
| D ≈ pool cap in all runs while trigger values follow L·f | Low mark governs the accounting but not the memory (chunks not returned/reused); claim refuted for the resource |
| Operand reaches L with `Blocking updates` in f ≤ 0.7 runs | **Claim wrong**: flushing does not start at the low mark |
| D > ⌊0.9L/2⌋·2 MiB + 32 MiB in any run | Direct memory exceeds what the key allows: another consumer or a pool leak; claim (cap) wrong for direct memory |
| C-0 D grows like C-f2 | Direct growth not caused by off-heap MSLAB; experiment confounded |
| No `ABOVE_OFFHEAP_LOWER_MARK` flushes, `Offheap=false` | Knob not applied (MSLAB off or key missing): not confirmed, fix config |

**B3h. Controls.**
- C-0 (key unset): same workload, no off-heap memstore → baseline direct growth from everything else (Netty, client handling, master).
- f sweep at fixed L and L sweep at fixed f separate the effect of L·f from L or f alone; C-f4 (default 0.95) shows where the pool cap takes over.
- Fixed settings remove other flush triggers (per-region size, periodic, WAL count, store-file blocking) and other direct consumers (RPC allocator pool); any flush log line not of "global heap pressure" type is reported as a confound.
- Knob lines in the RS log verify the values in effect.
- Positive control for the instrument: in every off-heap run, `Count` of direct buffers must rise in 2 MiB steps during the first seconds of writing (MSLAB chunk creation); if it does not, the instrument is not seeing the chunks.

**B4. Risks and cleanup.**
- Disk: unit tier writes ≈ 1.1 GiB of HFiles per run into `hbase-server/target/test-data` of the private copy (delete between runs); cluster tier ≈ 4.2 GiB HFiles + compaction temp per run under `$WORK/data` (wiped per run). Keep ≥ 30 GiB free on `/mydata`; nothing under `~/hbase-2.6.7`, the shared repository, or NFS.
- Memory: RS 2 GiB heap + up to 0.9 × 1024 MiB direct in C-L3; master 2 GiB heap (idle), ZK small; surefire JVM ≤ 2.2 GiB heap + ≤ 230 MiB direct.
- Ports: 2181 (ZK), 16000/16010 (master), 16020/16030 (RS); check `ss -ltnp` that they are free before starting; MiniCluster uses random ports.
- Leftovers: after each cluster run `stop-hbase.sh`, then `jps` must list none of `HMaster`, `HRegionServer`, `HQuorumPeer`; kill by pid from `$WORK/pids` if needed; kill the sampler loop. After unit runs, `jps` must list no `surefirebooter` JVM.
- Final cleanup: `rm -rf $WORK/data $WORK/logs $WORK/pids $WORK/hbase-src/hbase-server/target/test-data` (keep CSVs and extracted logs as results).

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (689, 1804-1830, 2350-2368, 3261-3285, 4019-4024)
hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (945-958)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (975-995, 1335-1365, 1548, 2640, 2658-2685)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (callers of reclaimMemStoreMemory)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java (157-176, 290-400)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java (indexEntrySize)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java (60-560)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/OffheapChunk.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java (110-200, 385-400)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (52-60)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (180-215, 330-350)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (950-975)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/FlushType.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/throttle/FlushThroughputControllerFactory.java
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (227-232, 319)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsHeapMemoryManagerSource.java (131-137)
hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java (38-46, 263-268)
hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java (69-121, 160-192)
hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java (247-249, 301-302)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (1154)
hbase-common/src/main/java/org/apache/hadoop/hbase/util/CommonFSUtils.java (64)
hbase-common/src/main/resources/hbase-default.xml (296-335, 709-793)
hbase-common/src/test/java/org/apache/hadoop/hbase/HBaseJupiterExtension.java (61-102)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreFlusher.java (header)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestCompactionLifeCycleTracker.java (header)
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (options, 143-147, 755-765, 2086, 2384, 2572)
bin/hbase (188-189); conf/hbase-env.sh (40); conf/hbase-site.xml (36-51)
pom.xml (598, 705-743, 1685-1739, 4808-4858, 4961-4971)
RELEASENOTES.md (137, 7888-7890)
https://issues.apache.org/jira/browse/HBASE-15786 (cited from RELEASENOTES.md; page not fetched)

## D. Stage-4 feedback

none yet
