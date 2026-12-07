# hbase.regionserver.global.memstore.size — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalOnHeapMemstoreLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RegionServerAccounting.java:72`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L72) (given; an assignment in the constructor `RegionServerAccounting(Configuration)`, not an if statement: `this.globalOnHeapMemstoreLimit = MemorySizeUtil.getOnheapGlobalMemStoreSize(conf);`). Main enforcement point used for naming: the if statement in `isAboveHighWaterMark()` at [`RegionServerAccounting.java:178`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L178) (`else if (getGlobalMemStoreHeapSize() >= this.globalOnHeapMemstoreLimit)`); the operand is written `this.globalOnHeapMemstoreLimit`, the file name uses the field name `globalOnHeapMemstoreLimit`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive` — the value set at line 72 is enforced only when the off-heap memstore is on (`hbase.regionserver.offheap.global.memstore.size` > 0 and MSLAB on); there it blocks every client write RPC and forces flushes once the memstores' accounted on-heap size reaches `fraction × max heap`, so on-heap memstore usage is capped. The cap acts on an accounted value that leaves out the on-heap cell object (about 32 B per cell, booked as off-heap), so real memstore heap should level off at about 1.6–1.7× the limit, but it still levels off and scales with the knob. |
| Ground | — |

> **Link rule.** The constraint's declaration (A1) and the if statement (the Entry pointer row and A3) are permalinks at `rel/2.6.7`.

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.global.memstore.size` (exact key, no placeholder).
- **Kind:** configuration key, a float fraction of the JVM's maximum heap.
- **First declared:** `MemorySizeUtil.MEMSTORE_SIZE_KEY` at [`MemorySizeUtil.java:39`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L39). Its default is the Java constant `DEFAULT_MEMSTORE_SIZE = 0.4f` (`MemorySizeUtil.java:53`). The `hbase-default.xml` entry (`hbase-common/src/main/resources/hbase-default.xml:300-310`) has an **empty value on purpose**, so the old key can still be honoured. An empty `<value>` does not set a usable value, so the Java fallback chain applies: `conf.getFloat(MEMSTORE_SIZE_KEY, conf.getFloat(MEMSTORE_SIZE_OLD_KEY, 0.4f))` (`MemorySizeUtil.java:183-184`). The Java default of 0.4 wins at runtime.
- **Other sources of the same value:**
  - `hbase.regionserver.global.memstore.memory.size` (`MEMSTORE_MEMORY_SIZE_KEY`, `MemorySizeUtil.java:40-41`): an absolute byte size. It takes precedence if it is set and its fraction of max heap is in (0, 0.8] (`MemorySizeUtil.java:163-172`). Leave it unset in every run.
  - The deprecated `hbase.regionserver.global.memstore.upperLimit` (`MemorySizeUtil.java:42-43`).
  - The JVM max heap, `MemoryMXBean.getHeapMemoryUsage().getMax()` (`MemorySizeUtil.java:79-87, 259-266`).
  - A value outside (0, 0.8] is replaced by 0.4 with a WARN (`MemorySizeUtil.java:185-192`).
  - At startup the RegionServer checks that memstore + block cache ≤ 100 % minus free heap (default 20 %) (`MemorySizeUtil.java:95-122`, called at `HRegionServer.java:637`). With the default block cache of 0.4 (`HConstants.java:1066`), the largest memstore fraction that starts is 0.4.
- **Unit:** fraction of max heap. The derived limit is in bytes: `globalOnHeapMemstoreLimit = (long)(max × fraction)` (`MemorySizeUtil.java:259-266`).
- **How to set:** `hbase-site.xml` on the RegionServer. It is read once in the constructor `RegionServerAccounting(Configuration)` (`HRegionServer.java:689`). `MemStoreFlusher.onConfigurationChange` only handles the flusher count (`MemStoreFlusher.java:962-977`), so a change **needs a RegionServer restart**; `update_config` does not apply it. At runtime only the HeapMemoryManager tuner can move it (`setGlobalMemStoreLimits`, `RegionServerAccounting.java:95-105`, through `MemStoreFlusher.java:834-837`). The tuner is off unless `hbase.regionserver.global.memstore.size.min.range`/`max.range` are set (`HeapMemoryManager.java:132-145`).
- **Who reads it:** the RegionServer, also the RS part of the HMaster process. Clients do not read it.

**A2. What it caps.**
- **Resource:** RegionServer JVM heap held by memstores.
- **Quantity compared:** the RS-wide accounted memstore on-heap size, `RegionServerAccounting.getGlobalMemStoreHeapSize()` (a `LongAdder` sum, `RegionServerAccounting.java:39, 125-127`). Every region adds to it on each memstore change (`HRegion.java:1343-1351`) and takes from it on flush (`HRegion.java:1358-1362`).
- **Which variable holds the limit depends on the mode:**
  - **Off-heap memstore mode** (`hbase.regionserver.offheap.global.memstore.size` > 0 MB and `hbase.hregion.memstore.mslab.enabled=true`, `MemorySizeUtil.java:232-251`): the value set at line 72 is the limit on the memstores' heap overhead, checked at line 178 (high mark) and line 203 (low mark, `globalOnHeapMemstoreLimitLowMark = limit × 0.95`, line 73-74). This is the path under test.
  - **On-heap mode** (the default): the same key's value is also held in `globalMemStoreLimit` (line 57, via `getGlobalMemStoreSize` → `getOnheapGlobalMemStoreSize`, `MemorySizeUtil.java:251`). That variable is what gets checked (line 163). The line-72 field is then only reported (`MetricsRegionServerWrapperImpl.java:256-258`).
- **What the heap accounting counts in off-heap mode** (`Segment.java:346-378`):
  - On heap: only the index entry, `ClassSize.CONCURRENT_SKIPLISTMAP_ENTRY` (`MutableSegment.java:126-128`; `ClassSize.java:301-302`, 40 B with compressed oops).
  - Off heap: the cell's `heapSize()`. For a direct-buffer `ByteBufferKeyValue` this is `align(FIXED_OVERHEAD) + serializedSize` (`ByteBufferKeyValue.java:40-41, 263-267`).
  - So the on-heap cell object (`NoTagByteBufferChunkKeyValue`/`ByteBufferChunkKeyValue`, created at `MemStoreLABImpl.java:244-256`; about 32 B) is not counted against this limit. The real CSLM index nodes are also somewhat larger than the 16 B estimate.

**A3. Mechanism.**
1. **Limit set.** `RegionServerAccounting(conf)` (`RegionServerAccounting.java:55-76`):
   - `getGlobalMemStoreSize` returns (offheapMB × 1 MiB, NON_HEAP) when the off-heap memstore is on (lines 56-58).
   - The low-mark percent is `hbase.regionserver.global.memstore.size.lower.limit`, default 0.95. In off-heap mode the old `lowerLimit` key is not honoured (lines 59-60; `MemorySizeUtil.java:200-229`).
   - Line 72 sets `globalOnHeapMemstoreLimit = (long)(heapMax × fraction)`, and line 73-74 sets its low mark.
2. **High-water check.** `isAboveHighWaterMark()` (`RegionServerAccounting.java:159-185`), off-heap branch:
   - First, off-heap accounted ≥ off-heap limit → `ABOVE_OFFHEAP_HIGHER_MARK` (line 174).
   - Else the if statement [`RegionServerAccounting.java:178`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L178): `getGlobalMemStoreHeapSize() >= this.globalOnHeapMemstoreLimit` → `ABOVE_ONHEAP_HIGHER_MARK`.
   - Else `NORMAL`.
3. **Where writes block.** `MemStoreFlusher.reclaimMemStoreMemory()` (`MemStoreFlusher.java:709-787`) runs before every non-meta write in `RSRpcServices`:
   - `checkAndMutate` (line 672)
   - `doBatchOp`, i.e. multi/put batches, once per region action (line 1069)
   - `replay` (line 1235)
   - `mutate` (line 3018)

   If the check is not `NORMAL`, the handler logs `Blocking updates: global memstore heapsize X is >= blocking L` (lines 724-742, `logMsg` 789-793). It then wakes the flusher and waits on `blockSignal` in 5 s steps until the check returns `NORMAL` (lines 744-764, wait at line 753). The handler is blocked, not refused; nothing is thrown, and time blocked is added to `updatesBlockedMsHighWater` (lines 771-776). Below the high mark but above the low mark, it only wakes the flusher (lines 779-783).
4. **Flushing.**
   - The `FlushHandler` threads poll every `hbase.server.thread.wakefrequency` (10 s) or on wake-up. When `isAboveLowWaterMark()` (lines 191-210, the on-heap low mark at line 203) is not `NORMAL`, they call `flushOneForGlobalPressure(ABOVE_ONHEAP_LOWER_MARK)` (`MemStoreFlusher.java:321-345`).
   - That method picks the region with the largest **heap** memstore (`MemStoreFlusher.java:149-160`; `HRegionServer.java:3276-3284`) and flushes it as an emergency flush (`MemStoreFlusher.java:268-283`). This repeats while above the low mark. Each flush lowers the accounted heap through `decrMemStoreSize`.
   - The flush throughput controller also uses `getFlushPressure()` (line 217-224), whose off-heap branch divides by `globalOnHeapMemstoreLimitLowMark`.
5. **Overshoot and bypass.**
   - The check runs before the write and is not atomic with it. Every handler that passed the check applies its whole per-region batch, so the overshoot is at most about (concurrent write handlers) × (largest per-region batch's heap delta).
   - Writes to `hbase:meta` skip the check (`RSRpcServices.java:671, 1068, 1234, 3017`).
   - Server-internal writes that call `HRegion` directly skip it: coprocessor writes, and WAL replay at region open (`HRegion.replayRecoveredEdits*`), which flushes per region but does not consult the global check.
   - The accounted value leaves out the on-heap cell object (A2), so real memstore heap at the cap ≈ (24 B node + ~12 B amortised CSLM index + 32 B cell object) / 40 B ≈ 1.6–1.7× the accounted value. This is an under-count; it does not let usage grow without bound.
   - A per-region flush (`hbase.hregion.memstore.flush.size`, heap+off-heap > flush size, `HRegion.java:5225-5227`), periodic flush, or WAL-count flush can keep usage below the global limit, so that the limit is never reached. The design suppresses all three.

**A4. Other consumers.** Heap outside this constraint's control:
- On-heap block cache (`hfile.block.cache.size`, 0.4)
- RPC call queues and request buffers (`hbase.ipc.server.max.callqueue.size`)
- Scanner results and `hbase.server.scanner.max.result.size`
- Region and store objects, compaction and flush writers (block buffers), WAL buffers
- MSLAB chunks themselves: off-heap in this mode, bounded by the off-heap key and `-XX:MaxDirectMemorySize`
- The master's procedure store in the same process when in standalone mode
- The on-heap cell objects of the memstore (booked as off-heap; see A2)

**A5. Evidence beyond the source.**
- `hbase-default.xml:300-341` describes the key, the byte-size key and the lower limit, plus `hbase-default.xml:785-791` for the off-heap key.
- `RELEASENOTES.md` HBASE-15786 ("Create DBB backed MSLAB pool"; the off-heap key needs MSLAB, otherwise the on-heap % is used) — https://issues.apache.org/jira/browse/HBASE-15786
- `RELEASENOTES.md` HBASE-15625 (`hbase.regionserver.free.heap.min.memory.size`, which affects the startup validation) — https://issues.apache.org/jira/browse/HBASE-15625
- Existing test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java:75-112`: it checks only that `isAboveHighWaterMark`/`isAboveLowWaterMark` return `ABOVE_ONHEAP_*` when a synthetic heap size equal to `getGlobalOnHeapMemStoreLimit()` is added. It does no real writes and no blocking.
- No online documentation was consulted.

## B. Verification solution

**B1. Claim under test.** Setup: the RegionServer runs with the off-heap memstore on, an off-heap budget large enough not to bind, and per-region, periodic and WAL-triggered flushes turned off. Claim: under a sustained write load, the RegionServer's memstore on-heap size (accounted, and the real heap objects that back it) levels off at about `hbase.regionserver.global.memstore.size × max heap`. The accounted value peaks in [0.95 L, L + small overshoot]; the real value is about 1.6–1.7× that. Updates are blocked with flush type `ABOVE_ONHEAP_HIGHER_MARK`, and the plateau scales linearly with the fraction. The claim is wrong if the accounted heap goes well past L, if the plateau does not move with the fraction, or if the real heap objects keep growing while the accounted value is held.

### B2. Unit tier

**B2a. Environment and build.**
- Linux, JDK 8, Maven ≥ 3.5.
- Copy the tree to local disk, e.g. `rsync -a ~/hbase-2.6.7/ /local/$USER/hbase-unit/`, and work only there.
- Build: `cd /local/$USER/hbase-unit && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestOnHeapMemStoreLimitOffheapMode.java`. It is in package `regionserver` so it can call the package-private `getGlobalOnHeapMemStoreLimit()`.
- JVM: the surefire default `-Xmx2200m` (`pom.xml:728, 739`), with no `-XX:MaxDirectMemorySize`, so the JDK 8 default (= max heap) applies to direct memory.
- `ChunkCreator.initialize` is a JVM-wide singleton (`ChunkCreator.java:120-129`), so **run each knob value in its own `mvn` invocation**, i.e. its own forked JVM.

```java
package org.apache.hadoop.hbase.regionserver;

import static org.junit.jupiter.api.Assertions.assertTrue;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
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
public class TestOnHeapMemStoreLimitOffheapMode {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final byte[] FAM = Bytes.toBytes("f");

  @Test
  public void run() throws Exception {
    float frac = Float.parseFloat(System.getProperty("ms.frac", "0.02"));
    long offMB = Long.parseLong(System.getProperty("ms.offheapMB", "1024"));
    double mult = Double.parseDouble(System.getProperty("ms.mult", "3"));
    Configuration conf = UTIL.getConfiguration();
    conf.setFloat(MemorySizeUtil.MEMSTORE_SIZE_KEY, frac);
    conf.unset(MemorySizeUtil.MEMSTORE_MEMORY_SIZE_KEY);
    conf.setLong(MemorySizeUtil.OFFHEAP_MEMSTORE_SIZE_KEY, offMB);   // 0 => on-heap mode control
    conf.setBoolean(MemStoreLAB.USEMSLAB_KEY, true);
    conf.setLong("hbase.regionserver.optionalcacheflushinterval", 0);
    conf.setInt("hbase.hstore.blockingStoreFiles", 1000);
    conf.setInt("hbase.regionserver.handler.count", 3);
    UTIL.startMiniCluster(1);
    try {
      HRegionServer rs = UTIL.getMiniHBaseCluster().getRegionServer(0);
      RegionServerAccounting acc = rs.getRegionServerAccounting();
      long heapMax = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax();
      long L = acc.getGlobalOnHeapMemStoreLimit();
      long Lchk = acc.isOffheap() ? L : acc.getGlobalMemStoreLimit();   // limit actually compared
      System.out.printf("CFG frac=%s offMB=%d offheap=%s heapMax=%d L=%d Lmain=%d%n",
        frac, offMB, acc.isOffheap(), heapMax, L, acc.getGlobalMemStoreLimit());

      TableName tn = TableName.valueOf("ms_t");
      byte[][] splits = new byte[9][];
      for (int i = 1; i <= 9; i++) splits[i - 1] = Bytes.toBytes(Integer.toString(i));
      TableDescriptor td = TableDescriptorBuilder.newBuilder(tn)
        .setMemStoreFlushSize(4L << 30)                                 // no per-region flush
        .setColumnFamily(ColumnFamilyDescriptorBuilder.of(FAM)).build();
      UTIL.getAdmin().createTable(td, splits);
      UTIL.waitTableAvailable(tn);

      final long totalCells = (long) Math.ceil(mult * Lchk / 40.0);     // 40 B accounted heap per cell
      final AtomicLong seq = new AtomicLong();
      final AtomicBoolean done = new AtomicBoolean(false);
      final long[] maxH = {0}, maxO = {0};
      final long[] nOn = {0}, nOff = {0}, nSamples = {0};
      Thread sampler = new Thread(() -> {
        while (!done.get()) {
          long h = acc.getGlobalMemStoreHeapSize(), o = acc.getGlobalMemStoreOffHeapSize();
          maxH[0] = Math.max(maxH[0], h); maxO[0] = Math.max(maxO[0], o);
          FlushType ft = acc.isAboveHighWaterMark();
          if (ft == FlushType.ABOVE_ONHEAP_HIGHER_MARK) nOn[0]++;
          if (ft == FlushType.ABOVE_OFFHEAP_HIGHER_MARK) nOff[0]++;
          nSamples[0]++;
          try { Thread.sleep(2); } catch (InterruptedException e) { return; }
        }
      });
      sampler.start();
      List<Thread> writers = new ArrayList<>();
      for (int t = 0; t < 4; t++) {
        writers.add(new Thread(() -> {
          try (Table table = UTIL.getConnection().getTable(tn)) {
            while (seq.get() * 10 < totalCells) {
              List<Put> batch = new ArrayList<>(100);
              for (int k = 0; k < 100; k++) {
                long s = seq.getAndIncrement();
                Put p = new Put(Bytes.toBytes(String.format("%d%025d", s % 10, s)));
                for (int q = 0; q < 10; q++) p.addColumn(FAM, Bytes.toBytes("q" + q), new byte[] { 1 });
                p.setDurability(Durability.SKIP_WAL);
                batch.add(p);
              }
              table.put(batch);
            }
          } catch (Exception e) { throw new RuntimeException(e); }
        }));
      }
      long t0 = System.currentTimeMillis();
      writers.forEach(Thread::start);
      for (Thread w : writers) w.join();
      done.set(true); sampler.join();
      int storeFiles = 0;
      for (HRegion r : rs.getRegions(tn)) for (HStore s : r.getStores()) storeFiles += s.getStorefilesCount();
      long blockedMs = rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum();
      System.out.printf("RESULT frac=%s L=%d maxH=%d maxH/L=%.4f maxO=%d cells=%d storeFiles=%d "
        + "blockedMs=%d onHighSamples=%d offHighSamples=%d samples=%d secs=%d%n",
        frac, Lchk, maxH[0], (double) maxH[0] / Lchk, maxO[0], seq.get() * 10, storeFiles, blockedMs,
        nOn[0], nOff[0], nSamples[0], (System.currentTimeMillis() - t0) / 1000);
      if (System.getProperty("ms.control") == null) {                 // claim run only
        assertTrue(maxH[0] <= Lchk + (1L << 20), "accounted heap overshot L by > 1 MiB");
        assertTrue(maxH[0] >= (long) (0.95 * Lchk), "limit never approached");
        assertTrue(nOn[0] > 0 && blockedMs > 0, "on-heap high mark never seen / no blocking");
      }
    } finally {
      UTIL.shutdownMiniCluster();
    }
  }
}
```

**B2b. Knobs.**
- `ms.frac`, i.e. `hbase.regionserver.global.memstore.size`, set in the test `Configuration` before the mini cluster starts: **0.01, 0.02, 0.05**. With heap max ≈ 2.0–2.15 GiB, L ≈ 21, 43 and 107 MiB. These are small enough to reach quickly and inside the allowed range (0, 0.8]; startup validation passes because 1 + 40 ≤ 80 %.
- Fixed: `ms.offheapMB=1024` (off-heap memstore on; at the cap the off-heap accounted is about 2.2 × L ≤ 236 MiB, far under 1024 MiB), MSLAB on, 3 handlers, per-region flush size 4 GiB, periodic flush off, SKIP_WAL (no WAL-count flush).

**B2c. Workload.**
- 4 writer threads put rows of 10 cells each, in batches of 100 rows (1000 cells per RPC, ~100 cells per region action). Total cells = 3 × L / 40.
- Cell: row 26 B, family `f`, qualifier `q0..q9`, 1-byte value; serialized length 4+4+2+26+1+1+2+8+1+1 = 50 B.
- Accounted per cell in off-heap mode: heap 40 B, off-heap align(32+50) = 88 B.
- Without the cap, accounted heap would reach 3 × L (e.g. 0.05 → about 8.4 M cells, 320 MiB). With the cap it must level off at L. The 10 regions spread the global flushes.

**B2d. Observables and instruments.**
- Sampled every 2 ms in-JVM:
  - `RegionServerAccounting.getGlobalMemStoreHeapSize()` (the check's operand) and its maximum `maxH`
  - `getGlobalMemStoreOffHeapSize()` (`maxO`)
  - the `isAboveHighWaterMark()` result, counted per type
- At the end:
  - `MemStoreFlusher.getUpdatesBlockedMsHighWater()`
  - store-file count, which shows that global-pressure flushes happened even though per-region flush is suppressed
- The test log (`hbase-server/target/surefire-reports/*-output.txt`), grepped for `Blocking updates: global memstore heapsize` (which prints L) and `due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK`.
- Not observable here: the real heap bytes of the memstore objects (that is the cluster tier), and the exact moment each handler passes the check.

**B2e. Procedure.**
1. Make the scratch copy and build (B2a). Put the test file in place in the copy.
2. For each `f` in 0.01, 0.02, 0.05:
   `mvn -pl hbase-server test -PrunLargeTests -Dhadoop.profile=3.0 -Dtest=TestOnHeapMemStoreLimitOffheapMode -DfailIfNoTests=false -Dms.frac=$f -Dms.offheapMB=1024 2>&1 | tee unit-$f.log`
   Check that the `CFG` line shows the `frac` you passed. If surefire did not forward `-Dms.*`, change the defaults in the test instead.
3. Positive control (off-heap cap binds): `-Dms.frac=0.05 -Dms.offheapMB=64 -Dms.control=1`.
4. On-heap-mode reference: `-Dms.frac=0.02 -Dms.offheapMB=0 -Dms.control=1`. Here line 163 compares the same fraction against the full on-heap size.
5. Save the `CFG`/`RESULT` lines and `grep -c "Blocking updates" unit-$f.log` for each run. Then `jps` to check no surefire JVM is left.

**B2f. Predictions.**

| Run | L (≈) | maxH | maxH/L | maxO | flush/block type | blockedMs, storeFiles |
|---|---|---|---|---|---|---|
| f=0.01, off=1024 | 21 MiB | in [0.95 L, L + 1 MiB] (overshoot ≤ 3 handlers × ~4 KB) | 0.95–1.02 | ≈ 2.2 × maxH ≤ 50 MiB | `ABOVE_ONHEAP_HIGHER_MARK` samples > 0, no `OFFHEAP` | > 0, > 10 |
| f=0.02, off=1024 | 43 MiB | same relation | 0.95–1.02 | ≤ 100 MiB | same | > 0, > 10 |
| f=0.05, off=1024 | 107 MiB | same relation | 0.95–1.02 | ≤ 240 MiB | same | > 0, > 10 |
| control f=0.05, off=64 | 107 MiB | ≈ 64 MiB × 40/88 ≈ 29 MiB ≪ L | ≈ 0.27 | in [0.95 × 64, 64 + 1] MiB | `ABOVE_OFFHEAP_HIGHER_MARK` only | > 0 |
| reference f=0.02, off=0 | 43 MiB (`Lmain` = L) | ≤ L + 1 MiB (here the heap includes the cell bytes) | 0.95–1.02 | 0 | `ABOVE_ONHEAP_HIGHER_MARK` (line 163) | > 0 |

Across the three claim runs, `maxH` should scale with `f` (ratio about 1 : 2 : 5).

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| maxH in [0.95 L, L + 1 MiB] for all three f, plateau ratio about 1:2:5, `ABOVE_ONHEAP_HIGHER_MARK` seen, blockedMs > 0 | Claim supported: the line-72 value caps accounted on-heap memstore |
| maxH > L + 1 MiB (e.g. ≥ 1.1 L) | Claim wrong as stated: the check is bypassed or overshoot is larger than modeled; find which write path skipped `reclaimMemStoreMemory` |
| maxH reaches about 3 L (all cells written with no blocking) | Claim refuted: the limit does not bind |
| maxH flat across f | Claim refuted: something other than this key governs |
| maxH ≪ 0.95 L and storeFiles > 0 with no `Blocking updates` | Not confirmed: another flush trigger (per-region, periodic) kept usage low; check config |
| Only `ABOVE_OFFHEAP_*` in a claim run | Not confirmed: the off-heap cap bound first; raise `ms.offheapMB` |
| Control: maxO at about 64 MiB, `ABOVE_OFFHEAP_HIGHER_MARK`, maxH ≪ L | Instruments discriminate; a cap that is known to bind is seen |

**B2h. Controls.**
- The off-heap-cap control shows that the same workload and sampler register a different cap binding, and that heap stays below L when it is not the binding cap.
- The on-heap-mode reference shows that the same fraction binds through line 163 when the off-heap memstore is off.
- Per-region, periodic and WAL flushes are suppressed, so the only remaining flush cause is global pressure.
- The `CFG` line confirms `isOffheap=true` and the L actually in use.
- Store files > 0 in a claim run, with flush size 4 GiB, can only come from global-pressure flushes.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 8 GB RAM and ≥ 10 GB free local disk. JDK 8 or 11, Maven ≥ 3.5.
- Pseudo-distributed on the local filesystem: HBase-managed ZooKeeper, one HMaster, one RegionServer, each in its own JVM.
- Build in a local copy:

  ```
  rsync -a ~/hbase-2.6.7/ /local/$USER/hbase-build/ && cd /local/$USER/hbase-build
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  export RUN=/local/$USER/ms-run; mkdir -p $RUN && tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN
  export HBASE_HOME=$RUN/hbase-2.6.7
  ```

- `$HBASE_HOME/conf/hbase-env.sh` (appended):

  ```
  export HBASE_HEAPSIZE=1g
  export HBASE_OPTS="-XX:+UseG1GC"
  export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:MaxDirectMemorySize=3g"
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  ```

  The RS `-Xmx` comes after `HEAP_SETTINGS` on the java line (`bin/hbase:870, 893`), so it wins. G1 is set so that `getMax()` = `-Xmx` exactly.
- `$HBASE_HOME/conf/hbase-site.xml`:

  | Key | Value |
  |---|---|
  | `hbase.cluster.distributed` | `true` |
  | `hbase.rootdir` | `file://$RUN/root` |
  | `hbase.wal.dir` | `file://$RUN/wal` |
  | `hbase.tmp.dir` | `$RUN/tmp` |
  | `hbase.zookeeper.property.dataDir` | `$RUN/zk` |
  | `hbase.zookeeper.quorum` | `localhost` |
  | `hbase.unsafe.stream.capability.enforce` | `false` |
  | `hbase.regionserver.offheap.global.memstore.size` | `2048` |
  | `hbase.hregion.memstore.mslab.enabled` | `true` |
  | `hbase.regionserver.global.memstore.size` | knob |
  | `hbase.hregion.memstore.flush.size` | `4294967296` |
  | `hbase.regionserver.optionalcacheflushinterval` | `0` |
  | `hbase.hstore.blockingStoreFiles` | `1000` |
  | `hbase.regionserver.metrics.period` | `1000` |

  Leave `hbase.regionserver.global.memstore.memory.size` and the `*.min.range`/`*.max.range` tuner keys unset. If the default ports (2181, 16000, 16010, 16020, 16030) are taken on a shared host, move them: `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port`, `hbase.regionserver.info.port`.

**B3b. Knobs.**
- `hbase.regionserver.global.memstore.size` ∈ **{0.05, 0.1, 0.2}**, in `hbase-site.xml`. A change needs a full restart (`stop-hbase.sh`, then `start-hbase.sh`) with a wiped `$RUN/{root,wal,zk,tmp}`.
- With the 2 GiB G1 heap, L ≈ 102.4, 204.8 and 409.6 MiB.
- The predicted real memstore heap at the cap (≤ 1.9 × L ≈ 780 MiB) stays inside 2 GiB.
- The off-heap accounted at the cap (≈ 2.2 × L ≤ 0.9 GiB) stays under the 2048 MB off-heap limit and under the 3 GiB direct-memory limit.
- Startup validation: 20 + 40 ≤ 80.

**B3c. Workload.**
- Command:
  `$HBASE_HOME/bin/hbase pe --nomapred --presplit=10 --rows=400000 --columns=10 --valueSize=1 --writeToWAL=false --table=ms_t sequentialWrite 8`
- That is 8 client threads × 400 000 rows × 10 cells = 32 M cells, each 53 B serialized (row 26, family `info0`, 1-byte qualifier and value). Accounted per cell: heap 40 B, off-heap 88 B.
- Total accounted heap written = 1.28 GB ≈ 3.1 × L at 0.2 (12.5 × L at 0.05). The limit is reached in every run.
- PE uses a BufferedMutator (2 MB buffer). A per-region batch is about 5 000 cells (≈ 200 KB accounted heap), so with 8 concurrent clients the overshoot is ≤ about 2 MiB; the prediction allows 8 MiB.
- Duration: a few minutes per run. Disk: ≤ 2 GB of HFiles plus compaction temp.
- Run PE from `$RUN` with `HBASE_HEAPSIZE=1g`.

**B3d. Observables and instruments.**
- **Accounted operand (1 Hz):**
  `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`
  Record `memStoreHeapSize` (the sum over regions of region heap size; same increments as `RegionServerAccounting`, `HRegion.java:1343-1351`), `memStoreOffHeapSize`, `memStoreSize`, `updatesBlockedTime`, `blockedRequestCount` and `flushQueueLength`.
- **Limit in use and type of block:** RS log `$RUN/logs/hbase-*-regionserver-*.log`:
  - `globalMemStoreLimit=... Offheap=true` at start (`MemStoreFlusher.java:130-136`)
  - `Blocking updates: global memstore heapsize X is >= blocking L`, which prints L from line 72
  - `Flush of region ... due to global heap pressure. Flush type=ABOVE_ONHEAP_...`
- **Real heap held by memstore (the actual resource), every 30 s during load:**
  `jcmd $RSPID GC.class_histogram` (does a full GC; acceptable). Sum the bytes of `org.apache.hadoop.hbase.regionserver.NoTagByteBufferChunkKeyValue`, `java.util.concurrent.ConcurrentSkipListMap$Node` and `java.util.concurrent.ConcurrentSkipListMap$Index`, minus the same sum from a baseline histogram taken after startup and before PE. Call the result `Mreal`. Pair each histogram with the JMX `memStoreHeapSize` sampled in the same second.
- **Whole heap:** `jstat -gc $RSPID 1000` (OU, old-gen used), and JMX `java.lang:type=Memory` `HeapMemoryUsage.used`.
- **Context only:** direct memory, from JMX `java.nio:type=BufferPool,name=direct` `MemoryUsed`. Pooled chunks are kept after flush, so this does not drop.
- **Heap max check:** `jcmd $RSPID VM.flags | grep MaxHeapSize` (expect 2147483648).
- **Not directly observable:** the exact peak of `Mreal` between histograms. It is estimated as (the `Mreal`/accounted ratio) × max accounted.

**B3e. Procedure.**
1. Build and lay out (B3a). Set the knob to 0.05. Wipe the data directories: `rm -rf $RUN/{root,wal,zk,tmp,logs}`.
2. Start: `$HBASE_HOME/bin/start-hbase.sh`. Wait for `hbase shell` `status` to report 1 server.
   `RSPID=$(jps | awk '/HRegionServer/{print $1}')`; check `VM.flags`.
3. Baseline: `jcmd $RSPID GC.class_histogram > $RUN/h0.txt`.
4. Start the samplers in the background:
   - `while :; do date +%s; curl -s '<jmx url>'; sleep 1; done > $RUN/jmx.log &`
   - `while :; do date +%s; jcmd $RSPID GC.class_histogram | egrep 'ChunkKeyValue|ConcurrentSkipListMap\$(Node|Index)'; sleep 30; done > $RUN/hist.log &`
   - `jstat -gc $RSPID 1000 > $RUN/jstat.log &`
5. Run the PE command (B3c). Keep the samplers running for 60 s after it ends, then kill them.
6. Collect:
   - max `memStoreHeapSize`
   - `Mreal` per histogram and the ratio `Mreal`/`memStoreHeapSize`
   - `grep -c "Blocking updates: global memstore heapsize"` and the printed L
   - flush types
   - final `updatesBlockedTime`
   - `du -sh $RUN/root`
7. `$HBASE_HOME/bin/stop-hbase.sh`, then `jps`. If an HMaster, HRegionServer or HQuorumPeer is left, run `hbase-daemon.sh stop <name>`, or `kill` as the last resort.
8. Repeat steps 1–7 for 0.1 and 0.2.
9. Positive control: knob 0.2 with `hbase.regionserver.offheap.global.memstore.size=256`, same workload.
10. No-pressure control: knob 0.2 (off-heap 2048) with PE `--rows=40000` (3.2 M cells, ≈ 122 MiB accounted < 0.95 L = 389 MiB).

**B3f. Predictions.**

| Run | L | max `memStoreHeapSize` | `Mreal`/accounted | peak `Mreal` (≈ ratio × max) | Log / metrics |
|---|---|---|---|---|---|
| 0.05 | 102.4 MiB | in [97 MiB, 110 MiB] | 1.4–1.9 (≈ 1.7) | ≈ 175 MiB, ≤ 210 MiB | `Blocking updates: global memstore heapsize ... >= blocking 102.4 M`; flush type `ABOVE_ONHEAP_*`; `updatesBlockedTime` > 0; `memStoreOffHeapSize` ≤ 2.2 × 110 MiB |
| 0.1 | 204.8 MiB | in [195 MiB, 213 MiB] | same | ≈ 350 MiB, ≤ 405 MiB | same, blocking at 204.8 M |
| 0.2 | 409.6 MiB | in [389 MiB, 418 MiB] | same | ≈ 700 MiB, ≤ 795 MiB | same, blocking at 409.6 M |
| control: 0.2, off 256 | 409.6 MiB | ≈ 256 × 40/88 ≈ 116 MiB ≪ 389 | same | ≈ 200 MiB | `Blocking updates: the global offheap memstore datasize ... >= blocking 256 M`, no on-heap blocking |
| control: 0.2, 3.2 M cells | 409.6 MiB | ≈ 122 MiB at end, rises with cells written, no plateau | same | ≈ 210 MiB | no `Blocking updates`, no global-pressure flush, no HFiles in `$RUN/root/data/default/ms_t` |

The max accounted value and peak `Mreal` should scale with the fraction as about 1 : 2 : 4. Old-gen after a full GC should follow `Mreal` plus a constant baseline.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Max accounted in [0.95 L, L + 8 MiB] at each value, scaling 1:2:4; `Mreal` follows at a stable ratio of about 1.7; on-heap blocking logged | Claim supported: the key caps real memstore heap, at about 1.7× its nominal value |
| Max accounted ≫ L (e.g. ≥ 1.2 L) | Claim refuted: the check does not hold the operand |
| Accounted held at L but `Mreal` keeps rising over time, or the ratio grows with cells written | Claim refuted for the actual resource: the accounting leaves out a growing heap object |
| Ratio stable but well above 2 | Supported as a cap, but the under-count is larger than modeled; report the factor |
| Plateau flat across fractions | Claim refuted: another mechanism binds |
| No `Blocking updates`, HFiles created by other flush types (periodic, per-region) | Not confirmed: the test did not reach the limit; fix the suppressing config |
| Control (off 256): off-heap blocking at about 256 MiB, heap ≈ 116 MiB | The workload and instruments do detect a binding cap; the on-heap limit is not what governs there |
| No-pressure control: accounted grows linearly to about 122 MiB with no blocking | Without global pressure the memstore keeps everything, so the plateaus above come from the global check |

**B3h. Controls.**
- The off-heap-limit control: the same workload, with a cap known to bind.
- The no-pressure control: usage grows freely below the limit.
- Per-region, periodic and WAL flushes are suppressed; `blockingStoreFiles` is raised so that no store is excluded from emergency flushes.
- The heap max is fixed with G1 and checked with `VM.flags`.
- The baseline histogram is subtracted.
- `hbase:meta` writes, which bypass the check, are negligible in volume.
- A fresh `rootdir` for each run, so no WAL replay at region open.

**B4. Risks and cleanup.**
- **Disk:** keep `$RUN` and the build copy on local disk with ≥ 10 GB free; never in the shared source tree or on NFS.
- **Memory:** the RS can use about 2 GiB heap + 3 GiB direct, the master 1 GiB, ZK and PE about 1 GiB each. Check `free -g` before starting.
- **Ports:** HBase uses 2181, 16000, 16010, 16020 and 16030; move them (B3a) if they are in use.
- **Unit tier:** the mini cluster's data is under `hbase-server/target/test-data` in the scratch copy. Delete it with the copy.
- **Cleanup after every run:**
  - `stop-hbase.sh`
  - `jps` must show no HMaster, HRegionServer, HQuorumPeer, PerformanceEvaluation or surefire JVM
  - kill the samplers (`jobs`, then `kill %n`)
  - `rm -rf $RUN/{root,wal,zk,tmp}`
  - at the end, `rm -rf $RUN /local/$USER/hbase-build /local/$USER/hbase-unit` if they are no longer needed
- **Timing:** `jcmd GC.class_histogram` pauses the RS briefly; PE retries cover it.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (lines 660-675, 1055-1075, 1220-1240, 3005-3020)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (lines 920-945, 1335-1365, 5100-5135, 5225-5227)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (lines 637, 689, 1804-1830, 3261-3284, 4000)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java (lines 100-145, grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java (lines 300-400)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MutableSegment.java (grep, 120-135)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java (lines 120-129)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java (grep)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ByteBufferChunkKeyValue.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (lines 55-58)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java (lines 245-275, 517-529)
hbase-server/src/main/java/org/apache/hadoop/hbase/util/TableDescriptorChecker.java (grep)
hbase-common/src/main/java/org/apache/hadoop/hbase/ByteBufferKeyValue.java (grep, 38-46, 263-268)
hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java (grep, 301-302)
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (grep)
hbase-common/src/main/resources/hbase-default.xml
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java (grep)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapper.java (grep)
hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSourceImpl.java (lines 510-520)
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRequestsPerSecondMetric.java (lines 18-80)
hbase-server/src/test/resources/hbase-site.xml (grep)
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (grep, 761-763, 2405-2432, 2829-2881, 2895-2930)
hbase-annotations/src/test/java/org/apache/hadoop/hbase/testclassification/LargeTests.java (grep)
hbase-client/src/main/java/org/apache/hadoop/hbase/client/TableDescriptorBuilder.java (grep)
hbase-assembly/pom.xml (lines 45-95)
pom.xml (surefire properties and profiles, grep)
conf/hbase-env.sh (grep)
bin/hbase (lines 155-190, 700-705, 865-895)
RELEASENOTES.md (HBASE-15786, HBASE-15625 entries)
https://issues.apache.org/jira/browse/HBASE-15786 (cited from RELEASENOTES.md, not fetched)
https://issues.apache.org/jira/browse/HBASE-15625 (cited from RELEASENOTES.md, not fetched)

## D. Stage-4 feedback

none yet
