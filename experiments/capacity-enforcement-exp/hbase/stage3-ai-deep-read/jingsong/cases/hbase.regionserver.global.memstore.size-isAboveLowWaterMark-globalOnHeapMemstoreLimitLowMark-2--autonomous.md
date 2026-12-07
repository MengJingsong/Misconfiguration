# hbase.regionserver.global.memstore.size — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size-isAboveLowWaterMark-globalOnHeapMemstoreLimitLowMark--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:203`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L203): `} else if (getGlobalMemStoreHeapSize() >= globalOnHeapMemstoreLimitLowMark) {` in `isAboveLowWaterMark()` (the off-heap memstore branch). Not a helper unit. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. With an off-heap memstore, the heap that the memstores account for (one skip-list entry per cell, `ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY`) is held to `0.95 × Xmx × hbase.regionserver.global.memstore.size`. Above that mark the flush thread flushes the region with the biggest on-heap memstore. Writes are blocked at the full limit (line 178). For ordinary small cells the real heap held by the memstore follows the knob at about 1.7× the accounted value. One exception, recorded in A3 and tested as a separate arm: cells larger than `hbase.hregion.memstore.mslab.max.allocation` are deep-copied onto the heap but counted as off-heap, so this check never sees them (A3 also notes on-heap fallback chunks). |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.global.memstore.size`. Kind: configuration key, a fraction of the maximum heap. It is declared as `MEMSTORE_SIZE_KEY` at [`MemorySizeUtil.java:39`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L39). The Java default is `DEFAULT_MEMSTORE_SIZE = 0.4f` (MemorySizeUtil.java:53).
- **`hbase-default.xml` entry:** hbase-common/src/main/resources/hbase-default.xml:300-310 has an **empty** `<value>`. It is left empty on purpose so the old key can still be honoured. So `conf.getFloat(MEMSTORE_SIZE_KEY, conf.getFloat(MEMSTORE_SIZE_OLD_KEY, 0.4f))` (MemorySizeUtil.java:183-184) falls back to the old key `hbase.regionserver.global.memstore.upperLimit` and then to the Java constant 0.4. The Java constant wins when nothing is set. A value outside (0.0, 0.8] is replaced by 0.4 with a warning (MemorySizeUtil.java:185-192).
- **The operand** `globalOnHeapMemstoreLimitLowMark` is derived from several sources:
  - `globalOnHeapMemstoreLimit = (long)(MemoryMXBean heap max × fraction)` (RegionServerAccounting.java:72, MemorySizeUtil.java:259-267). Unit: bytes.
  - `hbase.regionserver.global.memstore.memory.size` (MemorySizeUtil.java:40-41, an absolute byte size, default empty) takes precedence over the fraction if it is set and lies in (0, 0.8] of max heap (MemorySizeUtil.java:163-181, 337-345).
  - Low mark: `globalOnHeapMemstoreLimitLowMark = (long)(globalOnHeapMemstoreLimit × globalMemStoreLimitLowMarkPercent)` (RegionServerAccounting.java:73-74). The percent comes from `hbase.regionserver.global.memstore.size.lower.limit` (MemorySizeUtil.java:44-45, default `DEFAULT_MEMSTORE_SIZE_LOWER_LIMIT = 0.95f` at :55; `hbase-default.xml`:321-332 is also empty).
  - In off-heap mode, `honorOldConfig` is false (RegionServerAccounting.java:59-60), so the deprecated `hbase.regionserver.global.memstore.lowerLimit` is ignored (MemorySizeUtil.java:212). A value > 1.0 is clamped to 1.0 (MemorySizeUtil.java:205-209).
- **Precondition:** the branch exists only in off-heap mode. That needs `hbase.regionserver.offheap.global.memstore.size` > 0 (MB; MemorySizeUtil.java:50-51; `hbase-default.xml`:784-793, default 0) **and** MSLAB enabled (`hbase.hregion.memstore.mslab.enabled`, default true; MemStoreLAB.java:50) (MemorySizeUtil.java:232-252).
- **How set:** `hbase-site.xml` of the RegionServer (or `-D` / test `Configuration`).
- **Restart needed:** yes. `RegionServerAccounting` is built once at RS construction (HRegionServer.java:689). The only runtime change is the HeapMemoryManager tuner (`setGlobalMemStoreLimits`, RegionServerAccounting.java:95-105, via MemStoreFlusher.java:835-836 from HeapMemoryManager.java:408). The tuner is off unless `hbase.regionserver.global.memstore.size.min.range`/`.max.range` differ from the fraction (HeapMemoryManager.java:131-163).
- **Read by:** the RegionServer.

**A2. What it caps.** The on-heap part of an **off-heap** memstore on one RegionServer, which is the heap overhead of the memstore index and cells. The compared quantity is `globalMemStoreHeapSize`, the sum of all regions' memstore `heapSize` deltas (RegionServerAccounting.java:38-39, 125-127, 143-147).

What each cell contributes to that sum:
- **On-heap accounting.** When a cell is added to a segment whose MSLAB is off-heap, `heapSizeChange` adds only `indexEntryOnHeapSize`, which for a `MutableSegment` is `ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY` (Segment.java:346-361, 380-384; MutableSegment.java:125-128; ClassSize.java:301-302). That is about 40 B with compressed oops (align(12+3·4)=24 + align(24/2)=16).
- **Off-heap accounting.** `offHeapSizeChange` adds `cell.heapSize()`, which for a chunk cell is `align(FIXED_OVERHEAD=32) + serialized length` (Segment.java:363-378; ByteBufferKeyValue.java:40-41, 263-268). So the cell POJO's own heap bytes are counted on the off-heap side.

**A3. Mechanism.**
1. **Writes call the check.** Every write RPC (`mutate`, `multi`/`doBatchOp`, `checkAndMutate`, replay) calls `MemStoreFlusher.reclaimMemStoreMemory()` first (RSRpcServices.java:672, 1069, 1235, 3018).
2. **High-water check.** `reclaimMemStoreMemory()` first checks the high mark (MemStoreFlusher.java:713). In off-heap mode that is RegionServerAccounting.java:174 (off-heap data ≥ off-heap limit) and then :178 (heap ≥ `globalOnHeapMemstoreLimit`). While above, the handler **blocks** in `blockSignal.wait(5s)`, waking the flusher, until both are below (MemStoreFlusher.java:718-778). The blocked time is added to `updatesBlockedTime`.
3. **Low-water check.** If not above the high mark, it calls `isAboveLowWaterMark()` (MemStoreFlusher.java:780-783) and wakes the flush thread if the result is not NORMAL.
4. **The target check.** In `isAboveLowWaterMark()` with `memType == NON_HEAP`:
   - line 199 is checked first: off-heap size ≥ `globalMemStoreLimitLowMark` (the off-heap low mark). If true it returns `ABOVE_OFFHEAP_LOWER_MARK` and line 203 is not evaluated.
   - Otherwise [`RegionServerAccounting.java:203`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L203) compares `getGlobalMemStoreHeapSize()` with `globalOnHeapMemstoreLimitLowMark`. If greater or equal it returns `ABOVE_ONHEAP_LOWER_MARK`.
   - Otherwise it returns `NORMAL`.
5. **What the flush thread does.** A `FlushHandler` wakes on a wake-up token or every `hbase.server.thread.wakefrequency` (10 s) (MemStoreFlusher.java:322-324). On any non-NORMAL type it calls `flushOneForGlobalPressure(type)` (:334).
   - For `ABOVE_ONHEAP_LOWER_MARK` it ranks regions by **on-heap** memstore size (:157-160, 194-198).
   - It flushes the largest one that does not have too many store files, or the largest overall if that is more than 2× bigger (:204-224). It logs `Flush of region ... due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK, Total Memstore Heap size=...` (:272-280).
   - It then re-enqueues a wake-up token (:344), so the loop repeats while the server stays above the mark.
   - The accounting is decremented when the flush commits, so the snapshot counts until then.
6. **Soft and hard limits.** The low mark is a soft trigger: writes are not blocked by it. The hard stop is line 178 at the full on-heap limit.
7. **Overshoot.** The check runs *before* a batch is applied. So the accounted heap can exceed the limit by the batches in flight (at most one per RPC handler). Concurrent handlers can also all pass the check at once.
8. **Bypasses (heap that this operand never sees):**
   - **Big cells.** `MemStoreLABImpl.copyCellInto` returns null when the serialized size is greater than `hbase.hregion.memstore.mslab.max.allocation` (default 256 KiB; MemStoreLAB.java:57-58; MemStoreLABImpl.java:148-153, 182-188). `AbstractMemStore.doAdd` then `deepClone`s the cell into an **on-heap** `KeyValue` byte[] (AbstractMemStore.java:156-172, 207-211; ByteBufferKeyValue.java:318-324). But accounting asks the segment's MSLAB `isOnHeap()`, and in off-heap mode that is false (MemStoreLABImpl.java:387-394). So only the ~40 B index entry is added to heap, and the whole `KeyValue.heapSize()` goes to the **off-heap** counter (Segment.java:346-378). Such cells' heap is bounded only by the off-heap checks (lines 174/199) at `hbase.regionserver.offheap.global.memstore.size`, which can be larger than the heap.
   - **Pool exhaustion.** When the off-heap chunk pool is exhausted, `ChunkCreator.getChunk` creates an `OnheapChunk` (2 MiB) (ChunkCreator.java:176-205, 236-245). It is still accounted as off-heap.
   - **Uncounted cell objects.** The `ByteBufferChunkKeyValue`/`NoTagByteBufferChunkKeyValue` POJO (~32 B per cell) lives on the heap but is counted on the off-heap side (Segment.java:372-373). For small cells the real heap is therefore about (40+32)/40 ≈ 1.7–1.8× the operand.

**A4. Other consumers.** Other things use the same RegionServer heap outside this constraint:
- the on-heap block cache (`hfile.block.cache.size`, 0.4 of heap);
- RPC request/response buffers and call queues;
- scanner results;
- the WAL ring buffer;
- the client inside a mini-cluster JVM;
- the deep-copied big cells and on-heap fallback chunks from A3.

The off-heap side (MSLAB chunks, direct memory) is capped separately by `hbase.regionserver.offheap.global.memstore.size` (lines 174/199).

Per-region limits are separate: `hbase.hregion.memstore.flush.size` triggers a flush when heap+off-heap > flush size (HRegion.java:5225-5227), and `flush.size × hbase.hregion.memstore.block.multiplier` rejects writes with `RegionTooBusyException` (HRegion.java:5106-5131). Both can flush memstores before the global mark is reached, so the solution raises them out of the way.

**A5. Evidence beyond the source.**
- hbase-common/src/main/resources/hbase-default.xml:300-332 and :784-793 (key descriptions).
- The existing unit test `TestRegionServerAccounting#testOffheapMemstoreLowerWaterMarkLimitsDueToHeapSize` (hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java:100-111). It asserts `ABOVE_ONHEAP_LOWER_MARK` after a synthetic `incGlobalMemStoreSize`. It checks only the comparison, not the flush or real heap.
- No external documentation or JIRA was relied on.

## B. Verification solution

**B1. Claim under test.**
1. **Main claim.** On a RegionServer with an off-heap memstore, the accounted memstore heap (`globalMemStoreHeapSize`):
   - first triggers a global-pressure flush of type `ABOVE_ONHEAP_LOWER_MARK` when it reaches `lower.limit × floor(maxHeap × hbase.regionserver.global.memstore.size)`;
   - never exceeds `floor(maxHeap × fraction)` by more than one in-flight batch;
   - scales linearly with the fraction.

   The real heap held by memstore objects (skip-list nodes plus chunk-cell POJOs) scales the same way, at about 1.7× the accounted value.
2. **Secondary claim (bypass).** Cells larger than 256 KiB are held on the heap but escape this cap entirely.

### B2. Unit tier

**B2a. Environment and build.**
- **Host and copy:** a Linux host with JDK 8 and Maven ≥ 3.5. Copy the tree to local disk first: `rsync -a ~/hbase-2.6.7/ /mydata/$USER-o97/src/`. Do all of the following in that copy.
- **Build:** `cd /mydata/$USER-o97/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- **Test file:** add `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestOffheapMemstoreHeapLowMark.java` (B2e). It is in package `regionserver` because `getGlobalOnHeapMemStoreLimit()` is package-private.
- **JVM:** surefire's default `-Xmx2200m` (pom.xml:728, 739). Direct memory defaults to the max heap on JDK 8, which is enough for a 512 MB off-heap pool.
- **One knob value per JVM.** `ChunkCreator` is a JVM-wide singleton that keeps its first configuration (ChunkCreator.java:120-129). Each knob value is therefore a separate `mvn test` run, passed by environment variable. Surefire forks inherit the environment.
- **Timeout:** tag the class `LargeTests` (13 min timeout, HBaseJupiterExtension.java:85-87).

**B2b. Knobs.** Each knob is set by environment variable and read in `@BeforeAll`.

| Run | `MS_FRACTION` (= `hbase.regionserver.global.memstore.size`) | `MS_LOWER` (lower.limit) | `MS_VALUE_SIZE` | `MS_ROWS` | Purpose |
|---|---|---|---|---|---|
| U1 | 0.01 | default 0.95 | 10 | 4,000,000 | cap binds early |
| U2 | 0.02 | default | 10 | 4,000,000 | 2× U1 |
| U3 | 0.04 | default | 10 | 4,000,000 | 4× U1 |
| U4 | 0.04 | 0.5 | 10 | 4,000,000 | isolates the line-203 operand (low mark) from the line-178 high mark |
| U5 (positive control) | 0.40 | default | 10 | 4,000,000 | cap loose: same workload, heap branch cannot fire |
| U6 (bypass) | 0.01 | default | 300000 | 1,200 | cells > 256 KiB |

Fixed in every run (set in `@BeforeAll`):
- `hbase.regionserver.offheap.global.memstore.size=512` (MB);
- `hbase.hregion.memstore.flush.size=1073741824` and `hbase.hregion.max.filesize=107374182400`. These stop per-region flushes and splits; the test `hbase-site.xml` sets max.filesize to 64 MB, hbase-server/src/test/resources/hbase-site.xml:120-121;
- `hbase.hstore.blockingStoreFiles=1000`.

Why these values: with max heap M ≈ 2.1–2.2 GB, U1–U3 give limits L ≈ 21/42/84 MB. Those are low enough that the heap branch fires well before the off-heap one (see B2c). 0.40 is the default fraction, where it cannot fire.

**B2c. Workload.**
- **Writes:** `BufferedMutator` puts with `Durability.SKIP_WAL` (no WAL-roll flushes) into table `MSW`, family `info0`, qualifier `0`, 26-byte zero-padded row keys, pre-split into 4 regions, interleaved so all regions grow together.
- **Cell size:** KeyValue serialized = 8 + (2+26+1+5+1+8+1) + 10 = 62 B.
- **Accounted per cell:**
  - heap = `CONCURRENT_SKIPLISTMAP_ENTRY` ≈ 40 B (the test prints the real value);
  - off-heap = align(32) + 62 = 94 → 96 B.
- **Arithmetic for U3** (largest cap): L ≈ 84 MB, low mark 0.95·L ≈ 80 MB, reached at ≈ 2.0 M cells. The off-heap accounted value at that point is ≈ 2.0 M × 96 ≈ 192 MB, below the off-heap low mark 0.95 × 512 MiB = 510 MB. So line 199 is false and line 203 decides. 4 M rows is ~2× what U3 needs and 8× what U1 needs.
- **Without any flush** the accounted heap would reach 4 M × 40 = 160 MB. In U5 the off-heap total (≈384 MB) also stays under 510 MB, so no global flush occurs.
- **U6 (bypass):** 1,200 × ~300 KB ≈ 360 MB of data, 17× the U1 limit of 21 MB, and under the off-heap low mark. Each cell's serialized size (~300,050 B) is above the 262,144 B max allocation.

**B2d. Observables and instruments.**
- **Sampler thread** (every 20 ms) records `rsa.getGlobalMemStoreHeapSize()`, `getGlobalMemStoreOffHeapSize()` and `rsa.isAboveLowWaterMark()`. The last is a direct call of the check, which has no side effects. Samples go to a CSV. The thread keeps the max values, counts per `FlushType`, and the heap value at the first `ABOVE_ONHEAP_LOWER_MARK` sample.
- **After the run:** `HStore.getFlushedCellsCount()` and `getStorefilesCount()` summed over the table's regions.
- **Real heap** (U6 and context only): `MemoryMXBean` heap used after `System.gc()`, before and after the writes. This includes the client in the same JVM, so it is coarse.
- **From the surefire output file:** the count of `Flush type=ABOVE_ONHEAP_LOWER_MARK` and `Blocking updates` lines.
- **Not observable directly:** the flush thread's own decision. It is inferred from the log line and the flushed-cell count. Peaks shorter than 20 ms may also be missed.

**B2e. Procedure.**
1. Create the test file:

```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.ByteBufferKeyValue;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.BufferedMutator;
import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.io.util.MemorySizeUtil;
import org.apache.hadoop.hbase.testclassification.LargeTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(LargeTests.TAG)
public class TestOffheapMemstoreHeapLowMark {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final float F = Float.parseFloat(env("MS_FRACTION", "0.02"));
  private static final String LOWER = System.getenv("MS_LOWER");
  private static final int VALUE_SIZE = Integer.parseInt(env("MS_VALUE_SIZE", "10"));
  private static final long ROWS = Long.parseLong(env("MS_ROWS", "4000000")); // multiple of 4
  private static final String OUT = env("MS_OUT", "/tmp/ms-unit.csv");
  private static final TableName T = TableName.valueOf("MSW");
  private static final byte[] FAM = Bytes.toBytes("info0");
  private static final byte[] Q = Bytes.toBytes("0");

  private static String env(String k, String d) {
    String v = System.getenv(k);
    return v == null ? d : v;
  }

  private static byte[] row(long i) {
    return Bytes.toBytes(String.format("%026d", i));
  }

  @BeforeAll
  public static void setUp() throws Exception {
    Configuration c = UTIL.getConfiguration();
    c.setLong(MemorySizeUtil.OFFHEAP_MEMSTORE_SIZE_KEY, 512); // MB
    c.setFloat(MemorySizeUtil.MEMSTORE_SIZE_KEY, F);
    if (LOWER != null) {
      c.set(MemorySizeUtil.MEMSTORE_SIZE_LOWER_LIMIT_KEY, LOWER);
    }
    c.setLong(HConstants.HREGION_MEMSTORE_FLUSH_SIZE, 1L << 30);
    c.setLong(HConstants.HREGION_MAX_FILESIZE, 100L << 30);
    c.setInt("hbase.hstore.blockingStoreFiles", 1000);
    UTIL.startMiniCluster(1);
  }

  @AfterAll
  public static void tearDown() throws Exception {
    UTIL.shutdownMiniCluster();
  }

  @Test
  public void testHeapLowMark() throws Exception {
    HRegionServer rs = UTIL.getMiniHBaseCluster().getRegionServer(0);
    RegionServerAccounting rsa = rs.getRegionServerAccounting();
    assertTrue(rsa.isOffheap(), "off-heap memstore not active");
    long maxHeap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax();
    long onLimit = rsa.getGlobalOnHeapMemStoreLimit();
    float pct = rsa.getGlobalMemStoreLimitLowMarkPercent();
    long onLow = (long) (onLimit * pct);
    System.out.printf("CONFIG maxHeap=%d F=%s onLimit=%d lowPct=%s onLow=%d offLimit=%d offLow=%d"
      + " cslmEntry=%d bbkvFixed=%d%n", maxHeap, F, onLimit, pct, onLow,
      rsa.getGlobalMemStoreLimit(), rsa.getGlobalMemStoreLimitLowMark(),
      ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY, ByteBufferKeyValue.FIXED_OVERHEAD);

    byte[][] splits = new byte[3][];
    for (int i = 1; i <= 3; i++) {
      splits[i - 1] = row(ROWS / 4 * i);
    }
    UTIL.createTable(T, new byte[][] { FAM }, splits).close();
    UTIL.waitTableAvailable(T);

    System.gc();
    long heapUsedBefore = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
    long h0 = rsa.getGlobalMemStoreHeapSize();
    long o0 = rsa.getGlobalMemStoreOffHeapSize();
    AtomicBoolean stop = new AtomicBoolean();
    AtomicLong maxH = new AtomicLong();
    AtomicLong maxO = new AtomicLong();
    AtomicLong firstOnLowH = new AtomicLong(-1);
    Map<FlushType, Long> types = new EnumMap<>(FlushType.class);
    Thread sampler = new Thread(() -> {
      try (PrintWriter w = new PrintWriter(OUT)) {
        w.println("ms,heap,offheap,lowType");
        long t0 = System.currentTimeMillis();
        while (!stop.get()) {
          long h = rsa.getGlobalMemStoreHeapSize();
          long o = rsa.getGlobalMemStoreOffHeapSize();
          FlushType ft = rsa.isAboveLowWaterMark();
          synchronized (types) {
            types.merge(ft, 1L, Long::sum);
          }
          if (ft == FlushType.ABOVE_ONHEAP_LOWER_MARK) {
            firstOnLowH.compareAndSet(-1, h);
          }
          maxH.accumulateAndGet(h, Math::max);
          maxO.accumulateAndGet(o, Math::max);
          w.printf("%d,%d,%d,%s%n", System.currentTimeMillis() - t0, h, o, ft);
          Thread.sleep(20);
        }
      } catch (Exception e) {
        throw new RuntimeException(e);
      }
    }, "ms-sampler");
    sampler.start();

    byte[] value = new byte[VALUE_SIZE];
    long t0 = System.currentTimeMillis();
    try (BufferedMutator m = UTIL.getConnection().getBufferedMutator(T)) {
      long q = ROWS / 4;
      for (long i = 0; i < ROWS; i++) {
        Put p = new Put(row((i % 4) * q + i / 4));
        p.setDurability(Durability.SKIP_WAL);
        p.addColumn(FAM, Q, value);
        m.mutate(p);
      }
    }
    long writeMs = System.currentTimeMillis() - t0;
    Thread.sleep(3000); // let in-flight flushes finish
    stop.set(true);
    sampler.join();

    System.gc();
    long heapUsedAfter = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
    long flushedCells = 0;
    long files = 0;
    for (HRegion r : rs.getRegions(T)) {
      for (HStore s : r.getStores()) {
        flushedCells += s.getFlushedCellsCount();
        files += s.getStorefilesCount();
      }
    }
    System.out.printf("RESULT h0=%d o0=%d maxHeapAcct=%d maxOffAcct=%d firstOnLowH=%d types=%s"
      + " flushedCells=%d storeFiles=%d finalHeapAcct=%d finalOffAcct=%d heapUsedBefore=%d"
      + " heapUsedAfter=%d writeMs=%d%n", h0, o0, maxH.get(), maxO.get(), firstOnLowH.get(),
      types, flushedCells, files, rsa.getGlobalMemStoreHeapSize(),
      rsa.getGlobalMemStoreOffHeapSize(), heapUsedBefore, heapUsedAfter, writeMs);
  }
}
```

2. Run each knob value, keeping its output:

```bash
cd /mydata/$USER-o97/src
run() {  # $1=name, rest = env assignments
  name=$1; shift
  env "$@" MS_OUT=/mydata/$USER-o97/unit-$name.csv \
    mvn -pl hbase-server test -Dhadoop.profile=3.0 \
      -Dtest=TestOffheapMemstoreHeapLowMark#testHeapLowMark -DfailIfNoTests=false
  cp hbase-server/target/surefire-reports/*TestOffheapMemstoreHeapLowMark-output.txt \
     /mydata/$USER-o97/unit-$name.out
}
run U1 MS_FRACTION=0.01
run U2 MS_FRACTION=0.02
run U3 MS_FRACTION=0.04
run U4 MS_FRACTION=0.04 MS_LOWER=0.5
run U5 MS_FRACTION=0.40
run U6 MS_FRACTION=0.01 MS_VALUE_SIZE=300000 MS_ROWS=1200
```

3. Extract the results for each run:

```bash
grep -E '^(CONFIG|RESULT)' unit-U*.out
grep -c 'Flush type=ABOVE_ONHEAP_LOWER_MARK' unit-U*.out
grep -c 'Flush type=ABOVE_OFFHEAP_LOWER_MARK' unit-U*.out
grep -c 'Blocking updates: global memstore heapsize' unit-U*.out
```

**B2f. Predictions** (stated before any run). L = `onLimit` and `onLow` as printed by CONFIG; δ = 4 MB of in-flight slack.
- **All runs:**
  - `isOffheap` is true.
  - `onLimit` = floor(maxHeap × F) within ±1 byte.
  - `lowPct` = 0.95, or 0.5 in U4.
  - `cslmEntry` = 40 and `bbkvFixed` = 32 with compressed oops.
- **U1–U3:**
  - `types` contains `ABOVE_ONHEAP_LOWER_MARK` > 0 and **no** `ABOVE_OFFHEAP_LOWER_MARK`.
  - `firstOnLowH` ∈ [onLow, onLow + δ].
  - `maxHeapAcct − h0` ∈ [onLow − h0, L + δ].
  - `flushedCells` > 0, at least ROWS − L/40.
  - The log has ≥ 1 `Flush type=ABOVE_ONHEAP_LOWER_MARK` line and 0 `ABOVE_OFFHEAP_*` lines.
  - `maxHeapAcct` grows ≈ 2× from U1→U2 and U2→U3 (each ratio in 1.6–2.4). All are below 160 MB, the uncapped total.
- **U4 vs U3:** `firstOnLowH` ≈ 0.5·L (∈ [0.5L, 0.5L + δ]) versus ≈ 0.95·L in U3.
- **U5 (control):**
  - `types` has only `NORMAL`; there are no global-pressure flush lines; `flushedCells` = 0.
  - `maxHeapAcct − h0` ≈ ROWS × 40 = 160 MB (±10%), well above U3's cap of ~84 MB.
  - `maxOffAcct` ≈ 384 MB, below `offLow` ≈ 510 MB.
- **U6 (bypass):**
  - `maxHeapAcct − h0` ≈ 1,200 × 40 B ≈ 48 KB (< 1 MB).
  - `maxOffAcct − o0` ≈ 360 MB.
  - `types` only `NORMAL`; `flushedCells` = 0.
  - `heapUsedAfter − heapUsedBefore` ≈ +360 MB (≥ 300 MB), about 17× `onLimit` (≈21 MB).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| U1–U3: first `ABOVE_ONHEAP_LOWER_MARK` at ≈ onLow, peak ≤ L+δ, peaks scale ≈ 2× per step | Main claim holds at the operand level: line 203 triggers flushing at the configured mark and the accounted heap follows the knob. |
| U4 onset at ≈ 0.5·L, U3 at ≈ 0.95·L | The line-203 operand itself (not only line 178) decides when flushing starts. |
| U5 peak ≈ 160 MB with no flushes | The workload can drive the operand far past the U1–U3 caps; the cap, not the workload, held U1–U3 down (positive control). |
| U1–U3 peak far above L + δ (e.g. ≥ 1.5 L) or still rising at end | **Claim wrong:** the check does not bound the accounted heap. |
| U1–U3 no `ABOVE_ONHEAP_LOWER_MARK` while peak ≥ onLow | **Claim wrong:** line 203 not reached/effective (check that `isOffheap` is true). |
| U1–U3 flushes are `ABOVE_OFFHEAP_*` | Off-heap branch (line 199) fired first; the setup did not isolate line 203 (lower F, or raise off-heap size). Not a verdict. |
| Peaks do not scale with F | The knob does not control the operand (check that `onLimit` changed in CONFIG). |
| U6 heap acct ≈ 48 KB while heap used +360 MB | Bypass confirmed: big cells escape this cap. |
| U6 heap acct ≈ 360 MB or a heap-pressure flush occurs | Bypass claim wrong: big cells are counted on the heap side. |

**B2h. Controls.**
- U5 is the cap-loose control with the identical workload.
- U4 changes only the low-mark percent.
- The other flush triggers are disabled: SKIP_WAL (no WAL-roll flush), per-region flush size 1 GB, no splits (max.filesize 100 GB), many blocking store files, and the periodic flush interval of 1 h is longer than the run.
- `h0`/`o0` subtract the meta/namespace memstores.
- `types` shows which branch fired, so line 199 and line 203 outcomes are told apart.
- The tuner is off because no min/max range is set.

### B3. Cluster tier

**B3a. Environment and build.**
- **Host:** one Linux host with ≥ 12 GB free RAM and ≥ 15 GB free local disk under `/mydata/$USER-o97/`. Pseudo-distributed HBase on the local filesystem: managed ZooKeeper, one HMaster and one HRegionServer as separate JVMs. JDK 8.
- **Build** in the copy:
  ```bash
  cd /mydata/$USER-o97/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  mkdir -p /mydata/$USER-o97/dist
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/$USER-o97/dist
  export HB=/mydata/$USER-o97/dist/hbase-2.6.7
  ```
- **`$HB/conf/hbase-env.sh`** (append):
  ```bash
  export JAVA_HOME=<jdk8>
  export HBASE_MANAGES_ZK=true
  export HBASE_LOG_DIR=/mydata/$USER-o97/logs
  export HBASE_PID_DIR=/mydata/$USER-o97/pids
  export HBASE_HEAPSIZE=1g
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:MaxDirectMemorySize=2g -XX:+UseG1GC"
  ```
  The RS `-Xmx` comes after `$HEAP_SETTINGS` on the java command line and wins (bin/hbase:642, 870, 894-897). With G1, the MemoryMXBean max equals Xmx = 2,147,483,648 B.
- **`$HB/conf/hbase-site.xml`**:

  | Key | Value |
  |---|---|
  | `hbase.cluster.distributed` | true |
  | `hbase.rootdir` | `file:///mydata/$USER-o97/root` (literal path) |
  | `hbase.tmp.dir` | `/mydata/$USER-o97/tmp` |
  | `hbase.zookeeper.property.dataDir` | `/mydata/$USER-o97/zk` |
  | `hbase.unsafe.stream.capability.enforce` | false |
  | `hbase.zookeeper.property.clientPort` | 2281 |
  | `hbase.master.port` | 16100 |
  | `hbase.master.info.port` | 16110 |
  | `hbase.regionserver.port` | 16120 |
  | `hbase.regionserver.info.port` | 16130 |
  | `hbase.regionserver.offheap.global.memstore.size` | 1024 |
  | `hbase.regionserver.global.memstore.size` | F (per arm) |
  | `hbase.regionserver.global.memstore.size.lower.limit` | only in arm C4 |
  | `hbase.hregion.memstore.flush.size` | 2147483648 |
  | `hbase.hregion.max.filesize` | 107374182400 |
  | `hbase.hstore.blockingStoreFiles` | 1000 |
  | `hbase.regionserver.metrics.period` | 1000 |

  Check the chosen ports are free first: `ss -ltn | grep -E ':(2281|161[0-3]0)\b'` must print nothing.

**B3b. Knobs.** Every change needs a full restart (`stop-hbase.sh`, wipe data, `start-hbase.sh`; A1). With M = 2 GiB and off-heap 1024 MiB (off-heap low mark 1,020 MB):

| Arm | F | lower.limit | L (on-heap limit) | on-heap low mark | Workload |
|---|---|---|---|---|---|
| C1 | 0.02 | 0.95 | 42.9 MB | 40.8 MB | small cells |
| C2 | 0.04 | 0.95 | 85.9 MB | 81.6 MB | small cells |
| C3 | 0.08 | 0.95 | 171.8 MB | 163.2 MB | small cells |
| C4 | 0.08 | 0.5 | 171.8 MB | 85.9 MB | small cells |
| C5 (positive control) | 0.40 | 0.95 | 859 MB | 816 MB | small cells |
| C6 (bypass) | 0.02 | 0.95 | 42.9 MB | 40.8 MB | 300 KB cells |

F ≤ 0.4 keeps memstore + block cache ≤ 80% (MemorySizeUtil.java:95-122).

**B3c. Workload.** `PerformanceEvaluation` through the normal client path, with no WAL so WAL-roll flushes do not interfere.
- **Small-cell arms (C1–C5):**
  ```bash
  $HB/bin/hbase pe --nomapred --rows=3000000 --valueSize=10 --writeToWAL=false \
    --presplit=4 --table=MSW sequentialWrite 4
  ```
  That is 12 M cells, 62 B each (row 26 B, family `info0`, qualifier `0`; PerformanceEvaluation.java:143-147, 2384-2440), accounted 40 B heap / 96 B off-heap each.
  - C3 low mark: 163.2 MB / 40 ≈ 4.1 M cells, when off-heap acct ≈ 392 MB < 1,020 MB, so line 203 fires first.
  - C5: the heap low mark would need 20 M cells, but the off-heap low mark is reached at ≈ 10.6 M cells (heap acct ≈ 425 MB). So C5 flushes only through line 199.
  - Duration: a few minutes per arm.
- **Bypass arm (C6):**
  ```bash
  $HB/bin/hbase pe --nomapred --rows=625 --valueSize=300000 --writeToWAL=false \
    --presplit=4 --table=MSW sequentialWrite 4
  ```
  2,500 cells × ~300 KB ≈ 750 MB, below the off-heap low mark of 1,020 MB and under the 2 GB per-region flush size, so no flush is expected.

**B3d. Observables and instruments.**
- **(a) Accounted values via `/jmx`.** Every 2 s, read `http://localhost:16130/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server` and take `memStoreHeapSize`, `memStoreOffHeapSize`, `memStoreSize`, `updatesBlockedTime` and `flushQueueLength`. These are aggregates of region memstore sizes refreshed every 1 s (MetricsRegionServerSourceImpl.java:515-518).
- **(b) The limit.** It is not exported (`getOnHeapMemStoreLimit` has no metric source), so compute L = floor(`java.lang:type=Memory` `HeapMemoryUsage.max` × F) from `/jmx?qry=java.lang:type=Memory`.
- **(c) The actual resource.** Every 15 s, run `jcmd <rs-pid> GC.class_histogram`. This forces a full GC; note the perturbation. Sum the bytes of:
  - `java.util.concurrent.ConcurrentSkipListMap$Node`, `$Index` and `$HeadIndex`;
  - `org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue` and `ByteBufferChunkKeyValue` → "memstore heap objects";
  - for C6, `[B` and `org.apache.hadoop.hbase.NoTagsKeyValue`/`org.apache.hadoop.hbase.KeyValue`.

  Subtract a baseline histogram taken before PE starts.
- **(d) Context.** `jstat -gc <rs-pid> 2000` (old-gen used) and `/jmx?qry=java.nio:type=BufferPool,name=direct` `MemoryUsed`.
- **(e) RS log** (`$HBASE_LOG_DIR/hbase-$USER-regionserver-*.log`): count `Flush type=ABOVE_ONHEAP_LOWER_MARK`, `Flush type=ABOVE_OFFHEAP_LOWER_MARK` and `Blocking updates`. Record the `Total Memstore Heap size=` printed on the first heap-pressure flush.
- **Not observable directly:** the heap between histogram samples. Peaks between 15-s samples are missed, so the sawtooth maximum is approximated.

**B3e. Procedure** (per arm):
1. Set F, and lower.limit for C4, in `hbase-site.xml`. Then reset and start:
   ```bash
   rm -rf /mydata/$USER-o97/{root,tmp,zk,logs,pids}
   $HB/bin/start-hbase.sh
   ```
   Wait until `echo status | $HB/bin/hbase shell -n` reports 1 live server.
2. Find the RS pid. Do not use `jps`, which on a shared host may show other users' daemons:
   ```bash
   RS=$(cat /mydata/$USER-o97/pids/hbase-$USER-regionserver.pid)
   ```
3. Read `HeapMemoryUsage.max` from `/jmx?qry=java.lang:type=Memory` and compute L and the low mark.
4. Take the baseline: `jcmd $RS GC.class_histogram > /mydata/$USER-o97/arm/hist-0.txt`.
5. Start the samplers in the background:
   ```bash
   ( while :; do
       curl -s "http://localhost:16130/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server" \
       | python3 -c 'import sys,json,time; b=json.load(sys.stdin)["beans"][0]; print(int(time.time()), b["memStoreHeapSize"], b["memStoreOffHeapSize"], b["updatesBlockedTime"], b["flushQueueLength"])'
       sleep 2
     done > jmx.txt ) &
   ( i=1; while :; do
       jcmd $RS GC.class_histogram > hist-$i.txt
       i=$((i+1)); sleep 15
     done ) &
   ```
6. Run the PE command for the arm (B3c), then sleep 30 s.
7. Kill both samplers.
8. Sum the histograms:
   ```bash
   awk '/ConcurrentSkipListMap\$(Node|Index|HeadIndex)|ByteBufferChunkKeyValue/{s+=$3} END{print s}' hist-N.txt
   ```
   For C6 also sum `[B`. Subtract `hist-0`.
9. Count the log lines (B3d e).
10. Stop and check that nothing is left:
    ```bash
    $HB/bin/stop-hbase.sh
    jps -l    # must show no HMaster, HRegionServer or HQuorumPeer with our pids
    ls /mydata/$USER-o97/pids   # stale pid files may remain; their processes must be gone
    ```

**B3f. Predictions** (stated before any run).
- **C1–C3:**
  - heap-pressure flushes are logged with type `ABOVE_ONHEAP_LOWER_MARK`, and none `ABOVE_OFFHEAP_*`;
  - the first flush prints `Total Memstore Heap size` ∈ [low mark, L];
  - max `memStoreHeapSize` ≤ L + 4 MB (≈ 47 / 90 / 176 MB);
  - `updatesBlockedTime` may be > 0 (writes outrun flushes) but max stays ≤ L + 4 MB;
  - the max of the memstore-heap-object sums (histogram minus baseline) ∈ [0.8 L, 2.0 L] (expected ≈ 1.7 × accounted), and scales ≈ 2× per arm (ratios in 1.5–2.5);
  - the run completes with no OOM.
- **C4:** the first heap-pressure flush prints a heap size of ≈ 86 MB (∈ [85.9, 90] MB), versus ≈ 163 MB in C3.
- **C5 (control):**
  - only `ABOVE_OFFHEAP_LOWER_MARK` flushes, starting at ≈ 10.6 M cells;
  - max `memStoreHeapSize` ≈ 400–430 MB (≫ C3's 176 MB);
  - max histogram object sum ≈ 600–800 MB.
- **C6 (bypass):**
  - no global-pressure flush;
  - `memStoreHeapSize` stays < 1 MB, below L = 42.9 MB;
  - `memStoreOffHeapSize` ≈ 750 MB;
  - the `[B` bytes over baseline grow by ≈ 750 MB (≥ 600 MB), about 17× L;
  - direct-buffer `MemoryUsed` does **not** grow by ≈ 750 MB.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| C1–C3: heap-pressure flushes of type `ABOVE_ONHEAP_LOWER_MARK` start near the low mark, accounted peak ≤ L+δ, real memstore-object heap ∈ [0.8, 2.0]·L and doubling with F | Main claim confirmed: the knob caps real heap held by the off-heap memstore's index and cell objects. |
| C4 onset ≈ 0.5 L vs C3 ≈ 0.95 L | Line 203's operand (lower.limit × L) is what starts flushing. |
| C5 heap far above C3 with the same workload | Positive control: without a binding cap the same workload drives heap well past the C1–C3 values; the cap is what held them. |
| C1–C3 real memstore-object heap ≫ 2 L, or accounted peak ≫ L + δ, or not scaling with F | **Claim wrong:** the constraint does not govern actual heap (or the accounting factor is not as traced). |
| C1–C3 only `ABOVE_OFFHEAP_*` flushes | The off-heap branch preempted line 203; setup error, not a verdict (lower F). |
| RS OOM in C1–C3 | **Claim wrong** for the heap side (or another consumer; check the histogram). |
| C6 `[B` +≈750 MB with `memStoreHeapSize` < 1 MB and no flush | Bypass confirmed: cells > `mslab.max.allocation` escape this cap. |
| C6 heap-pressure flush at ≈ L | Bypass claim wrong. |

**B3h. Controls.**
- C5 is the same workload with the cap loose.
- C4 varies only the low-mark percent.
- The baseline histogram is subtracted.
- SKIP_WAL, the large per-region flush size, no splits and many blocking files remove the other flush triggers.
- The `isAboveLowWaterMark` branch is identified from the log `Flush type`.
- C6's direct-memory reading separates heap growth from off-heap growth.
- Every arm runs on a freshly wiped cluster, so leftover HFiles or memstores cannot carry over.

**B4. Risks and cleanup.**
- **Disk:** the unit tier writes under `hbase-server/target/test-data` in the local copy (< 2 GB). The cluster tier writes up to ~3 GB per arm under `/mydata/$USER-o97/root` and is wiped between arms. Nothing goes on shared storage, and nothing is written into `~/hbase-2.6.7`.
- **Memory:** RS 2 GB heap + up to 2 GB direct, HMaster 1 GB, ZK 1 GB, PE client ~1 GB. The unit JVM uses 2.2 GB.
- **Ports:** 2281 and 16100–16130 are used; check them first.
- **Leftover processes:** after each arm, run `stop-hbase.sh`, kill the sampler loops (`kill %1 %2`), and confirm with `jps -l` and `ps -p $(cat pids/*.pid)` that no HMaster, HRegionServer, HQuorumPeer or PE JVM of this run remains. For the unit tier, confirm no surefire fork remains (`jps -l | grep surefire`).
- **Final cleanup:** `rm -rf /mydata/$USER-o97` once the results are saved.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (lines 666-672, 1012-1069, 1186-1235, 2998-3018)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/AbstractMemStore.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (689, 1804-1825, 3480, 4000-4024)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (5106-5131, 5225-5227, 6538)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (131-170, 408)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HStore.java (1795, 2138)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (56-57)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ByteBufferChunkKeyValue.java, NoTagByteBufferChunkKeyValue.java (class declarations)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/throttle/FlushThroughputControllerFactory.java (37-38)
- hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/NoTagsByteBufferKeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java (2235-2245, 2456-2461)
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (435, 480-483, 1300-1301)
- hbase-common/src/main/resources/hbase-default.xml
- hbase-common/src/test/java/org/apache/hadoop/hbase/HBaseJupiterExtension.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapper.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRequestsPerSecondMetric.java (JUnit 5 mini-cluster pattern)
- hbase-server/src/test/java/org/apache/hadoop/hbase/HBaseTestingUtility.java (1628, 3098, 3269)
- hbase-server/src/test/resources/hbase-site.xml
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- hbase-assembly/pom.xml, hbase-assembly/src/main/assembly/hadoop-three-compat.xml
- bin/hbase, conf/hbase-env.sh, conf/hbase-site.xml, pom.xml (surefire settings)

## D. Stage-4 feedback

none yet
