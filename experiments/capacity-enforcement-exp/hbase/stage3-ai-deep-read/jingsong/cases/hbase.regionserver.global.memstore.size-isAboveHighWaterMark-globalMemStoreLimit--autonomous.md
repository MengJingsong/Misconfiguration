# hbase.regionserver.global.memstore.size — verification solution  <!-- file: cases/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | Given target: [`RegionServerAccounting.java:57`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L57). It is not an if statement. It is the assignment `this.globalMemStoreLimit = globalMemstoreSizePair.getFirst();` in the `RegionServerAccounting(Configuration)` constructor. The if statement that compares usage against this field, and that this case uses as the enforcement point, is in `isAboveHighWaterMark()`: [`RegionServerAccounting.java:163`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L163) `if (getGlobalMemStoreHeapSize() >= globalMemStoreLimit)`. |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The value set at line 57 is the high-water mark. `MemStoreFlusher.reclaimMemStoreMemory()` checks it before every non-meta client write RPC and blocks the write until flushes bring the RegionServer's accounted global memstore heap size back under it. Flushing also starts at 95% of it. So memstore heap is capped at about the limit, plus the batches already admitted. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- **Name:** `hbase.regionserver.global.memstore.size`, a configuration key (a float fraction of the maximum heap).
- **Declared:** as `MEMSTORE_SIZE_KEY` at [`MemorySizeUtil.java:39`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L39).
- **`hbase-default.xml` entry:** `hbase-common/src/main/resources/hbase-default.xml:300-310`. The `<value>` is intentionally empty so that the deprecated key `hbase.regionserver.global.memstore.upperLimit` is still honoured. The description says "Defaults to 40% of heap (0.4)".
- **Default:** `DEFAULT_MEMSTORE_SIZE = 0.4f` (`MemorySizeUtil.java:53`). An empty value in `hbase-default.xml` makes `conf.getFloat` fall back to this default, so the Java constant wins and there is no conflict.
- **Unit and value range:** a fraction of `MemoryMXBean.getHeapMemoryUsage().getMax()`, which is roughly `-Xmx`. Values outside `(0.0, 0.8]` are reset to 0.4 with a WARN (`MemorySizeUtil.java:183-192`, `MEMSTORE_HEAP_MAX_FRACTION = 0.8f` at :57). The limit in bytes is `(long)(max * fraction)` (`getOnheapGlobalMemStoreSize`, `MemorySizeUtil.java:259-267`).
- **Other sources that feed line 57 (the primary one is the key above):**
  - `hbase.regionserver.global.memstore.memory.size` (`MEMSTORE_MEMORY_SIZE_KEY`, `MemorySizeUtil.java:40`). This is an absolute byte size. It takes precedence when it is > 0 and gives a fraction in `(0, 0.8]` (`MemorySizeUtil.java:163-181`).
  - The deprecated `hbase.regionserver.global.memstore.upperLimit` (`MemorySizeUtil.java:42`). It is used only when the main key is unset (`:184`).
  - `hbase.regionserver.offheap.global.memstore.size` (MB, `MemorySizeUtil.java:50`). If this is > 0 and MSLAB is enabled, line 57 instead gets the off-heap limit in bytes, `memType` becomes `NON_HEAP`, and the on-heap fraction moves to `globalOnHeapMemstoreLimit` (line 72) (`getGlobalMemStoreSize`, `MemorySizeUtil.java:232-252`). This case tests the default on-heap path, where the off-heap key is 0.
  - The low-water fraction comes from `hbase.regionserver.global.memstore.size.lower.limit`, default 0.95 (`MemorySizeUtil.java:44,55,200-229`). It is applied at lines 59-71.
- **Startup validation:** at startup the RegionServer requires memstore fraction + block-cache fraction ≤ 1 − 0.2 (`HRegionServer.java:637` → `MemorySizeUtil.validateRegionServerHeapMemoryAllocation`, `MemorySizeUtil.java:95-122`; `HConstants.HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD = 0.2f`, `HConstants.java:1095`). If not, it throws.
- **How it is set:** in `hbase-site.xml` on the RegionServer. It is read once in the constructor at `HRegionServer.java:689`. A change needs a RegionServer restart: `HRegionServer.onConfigurationChange` (`HRegionServer.java:4028-4048`) does not re-read it, so `update_config` has no effect.
- **Runtime changes:** the only runtime change is through the HeapMemoryManager tuner, via `setGlobalMemStoreLimits` (`RegionServerAccounting.java:95-105`, called from `MemStoreFlusher.setGlobalMemStoreLimit`, `MemStoreFlusher.java:835-838`). The tuner is off unless `hbase.regionserver.global.memstore.size.max.range`/`.min.range` differ from the fraction (`HeapMemoryManager.java:131-157`).
- **Which process reads it:** the RegionServer, including an HMaster that carries regions. The client does not read it.

**A2. What it caps.** The RegionServer JVM **heap** used by memstores: the cells written to all regions' memstores and not yet flushed, plus their index entries. The check compares `RegionServerAccounting.globalMemStoreHeapSize`, a `LongAdder`, against `globalMemStoreLimit`. That sum is not measured heap. It is the accounted heap size: each cell's `heapSize()` plus the skip-list index entry size, aligned (`Segment.heapSizeChange`, `Segment.java:346-361`). Every region adds to it through `HRegion.incMemStoreSize` (`HRegion.java:1343-1350`) and subtracts after a flush commits (`HRegion.java:3020`). Flushing to disk turns this memory into HFile bytes under `hbase.rootdir`, but disk is not what this key caps.

**A3. Mechanism.**
1. At construction, line 57 sets `globalMemStoreLimit = max * 0.4` (by default), and lines 70-71 set `globalMemStoreLimitLowMark = limit * 0.95`. `MemStoreFlusher` logs both at startup: `"globalMemStoreLimit=..., globalMemStoreLimitLowMark=..., Offheap=false"` (`MemStoreFlusher.java:130-137`).
2. **Admission check (blocking):** every non-meta client mutation RPC calls `reclaimMemStoreMemory()` before the mutation is applied:
   - `mutate`: `RSRpcServices.java:3018`
   - `multi`/`doBatchOp`: `:1069`
   - `checkAndMutate`: `:672`
   - region-replica replay: `:1235`
3. `reclaimMemStoreMemory()` (`MemStoreFlusher.java:709-786`) calls `isAboveHighWaterMark()`. In the on-heap case that is **the if statement** [`RegionServerAccounting.java:163`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java#L163): `getGlobalMemStoreHeapSize() >= globalMemStoreLimit` → `ABOVE_ONHEAP_HIGHER_MARK`.
   - **True:** the RPC handler thread logs `"Blocking updates: global memstore heapsize X is >= blocking Y"` (`:727-731`, `logMsg` `:788-792`). It wakes the flush thread (`:751`) and waits on `blockSignal` in a loop with a 5 s bound (`:753`), re-checking (`:763`) until the result is `NORMAL` or the server stops. While waiting it logs `"Memstore is above high water mark and block N ms"` every second (`:757-760`). When it unblocks it adds the blocked time to `updatesBlockedMsHighWater` (`:771-776`), which is exported as the `updatesBlockedTime` metric (`MetricsRegionServerWrapperImpl.java:657`), and logs `"Unblocking updates for server ..."`. The client is not rejected. Its RPC simply stalls, and can hit `hbase.rpc.timeout` (60 s, `HConstants.java:976`) if the stall is long.
   - **False:** the RPC proceeds. If usage is above the low mark it wakes the flusher (`:779-783`).
4. **Low-water flushing (proactive):** each `FlushHandler` wakes every `hbase.server.thread.wakefrequency` or when woken. It calls `isAboveLowWaterMark()` (`RegionServerAccounting.java:191-210`) and, while the result is not NORMAL, flushes the largest region (`flushOneForGlobalPressure`, `MemStoreFlusher.java:150-...`, loop at `:324-342`). Flush commits decrement the accounting (`HRegion.java:3020`) and `wakeUpIfBlocking()` releases the blocked writers (`MemStoreFlusher.java:656, 675-679`).
5. **Overshoot:** the check runs before the batch is applied and is not atomic with the increment. Any number of RPC handlers can pass the check at the same moment and then add their whole batch. Usage can therefore exceed the limit by up to (concurrent mutating handlers) × (heap size of one batch). With 30 default handlers (`hbase-default.xml:199-200`) and the client's 2 MB write buffer (`hbase-default.xml:497-498`), that is tens of MB.
6. **Bypasses:**
   - the meta region: the call is skipped when `isMetaRegion()` (the call sites above);
   - WAL replay at region open (`HRegion.replayRecoveredEdits`, `HRegion.java:5424`), which only checks the per-region flush size (`:5570`);
   - server-side code that calls `Region.put/batchMutate` directly, such as coprocessors, which does not go through `RSRpcServices`.

   In every bypass the accounting still increments, so later client writes are blocked.
7. **What the accounting does not see:** it is an estimate of heap. MSLAB allocates 2 MB chunks (`hbase.hregion.memstore.mslab.chunksize`, `hbase-default.xml:780-781`) and the unused tail of a chunk is not counted. The on-heap chunk pool keeps reclaimed chunks after a flush, up to `limit × hbase.hregion.memstore.chunkpool.maxsize` (default 1.0, `MemStoreLAB.java:62-64`; `HRegionServer.java:1804-1824`; `ChunkCreator.java:360-393`). Real heap held for memstores therefore stays near the limit after a flush, but the pool is itself sized from the same limit.

**A4. Other consumers.** The same RegionServer heap also holds:
- the on-heap L1 block cache (`hfile.block.cache.size`, default 0.4);
- RPC call queues and request buffers (`hbase.ipc.server.max.callqueue.size`, the ByteBuffAllocator pool);
- WAL append buffers and ring buffer;
- scanner results;
- compaction and flush working memory;
- region and store metadata;
- the MSLAB chunk pool above (sized from this limit but not counted in `globalMemStoreHeapSize`);
- the per-region blocking limit `hbase.hregion.memstore.flush.size × hbase.hregion.memstore.block.multiplier` (`HRegion.checkResources`, `HRegion.java:5106-5131`), a separate cap on the same memstore memory.

Other flush triggers also drain memstores independently of this key: the per-region flush size, `hbase.regionserver.maxlogs` (too many WALs), the periodic flusher, and `flush.per.changes`.

**A5. Evidence beyond the source.**
- `hbase-default.xml:300-332`: descriptions of the key, the byte-size variant and the lower limit, stating that updates are blocked and flushes forced.
- The in-tree unit test `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java` asserts `ABOVE_ONHEAP_HIGHER_MARK` when the accounted heap equals `getGlobalMemStoreLimit()`. It tests the comparison only, not the blocking or real heap.
- No external documents were relied on.

## B. Verification solution

**B1. Claim under test.** On a RegionServer with on-heap memstores, the accounted global memstore heap size (`RegionServerAccounting.getGlobalMemStoreHeapSize()`, JMX `memStoreHeapSize`) never exceeds `hbase.regionserver.global.memstore.size × MaxHeap` by more than the batches already admitted, because client writes block at that mark. The real live heap that memstores occupy follows that limit, scaling with the fraction. The claim is wrong if usage grows clearly past `limit + overshoot bound` while writes keep being admitted, or if the plateau does not move when the fraction changes.

### B2. Unit tier

**B2a. Environment and build.**

> **A1 (stage 4, 2026-12-10; runbook, B2a/B2e).** Run as follows instead of the steps below, which cannot run as written
> on the stage-4 nodes and in 2.6.7 (the claim, predictions and conclusions are unchanged by this amendment):
> - Source: the per-case copy made by `copy-source.sh` in `/mydata/jingsong-s4-hbase/<stem>-run1/src`; no `mvn install`
>   from the copy (all 2.6.7 modules are already in `~/.m2`; installing a copy into the shared `~/.m2` is forbidden).
> - Test class: harness `TestGlobalMemStoreLimitCap.java`. It is the B2e code with three changes: (1) the
>   `@ParameterizedTest`/`@CsvSource` (junit-jupiter-params) is replaced by one plain JUnit 5 `@Test` whose arm is chosen
>   by `-Dgmc.arm`, so each of the four runs gets its own fresh surefire JVM and heap: `u01` (0.1, 20000 ms), `u02`
>   (0.2, 20000), `u03` (0.3, 20000), `uctl` (0.2, 0); (2) the sampler period is 1 ms (case: 5 ms) and it also counts
>   samples at or above `limit`; (3) the result is one `GMC-RESULT` line (same fields plus `heapMaxStart`, `rows`,
>   `samples`, `atOrAbove`, `preFlushDelayed`, `loadMs`, `regions`, `endHeap`) appended to `-Dgmc.out`; the B2e
>   assertions are dropped, the bands of A2 are applied by `analyze_unit.py` instead.
> - Command (harness `unit-run.sh arms main u01 u02 u03 uctl`): `mvn -B -pl hbase-server test -Dtest=TestGlobalMemStoreLimitCap
>   -Dhadoop.profile=3.0 -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1
>   -Dsurefire.secondPartForkCount=1 -Dsurefire.Xmx=3g -Dgmc.arm=<arm> -Dgmc.out=<file>` (Maven online; MediumTests run in
>   surefire's second part, so no `-PrunMediumTests`). After each arm the script counts in the surefire `-output.txt`
>   the lines `Blocking updates: global memstore heapsize` and `Unblocking updates for server`, the `tuneOn=` value and
>   `Too many WALs` lines, as one `GMC-LOG` line.
> - Heap: surefire's argLine gives `-Xmx3g -Xms1000m` and no GC flag, so the fork runs the **Parallel** collector (JDK 8),
>   not G1 as B2f assumes; its `MemoryMXBean` max is 3 GiB minus one survivor space (2,863,661,056 B in the pre-freeze
>   check), which is what `MemorySizeUtil` reads. B2f's limits are therefore ≈ 286.4 / 572.7 / 859.1 MB, not 322/644/966.

- JDK 8 and Maven ≥ 3.5 on Linux.
- Copy the tree to local disk first and never build in `~/hbase-2.6.7`: `RUN=/mydata/hbase-cap` (any local disk with ≥ 40 GB free), then `rsync -a ~/hbase-2.6.7/ $RUN/src/`.
- Add the test file `$RUN/src/hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestGlobalMemStoreLimitCap.java` (code in B2e).
- Build: `cd $RUN/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Run: `mvn -pl hbase-server test -PrunMediumTests -Dtest=TestGlobalMemStoreLimitCap -Dsurefire.Xmx=3g -Dsurefire.Xms=3g -Dhadoop.profile=3.0`. Surefire's `-Xmx${surefire.Xmx}` comes from `pom.xml:728,739`. The tests are JUnit 5 and the vintage engine is excluded (`pom.xml:2278`), so the test uses `@Tag(MediumTests.TAG)` and runs under `-PrunMediumTests`.
- The test runs an in-JVM `MiniHBaseCluster` with 1 RegionServer, a `MiniDFSCluster` and a `MiniZooKeeperCluster`, all from `HBaseTestingUtility.startMiniCluster(1)`.

**B2b. Knobs.**
- Vary `hbase.regionserver.global.memstore.size` ∈ {0.1, 0.2, 0.3} with a fixed 3 GB heap. That gives limits of about 307 / 614 / 921 MiB. These are well apart, all reachable, and leave room for the mini cluster.
- Set on the mini cluster's `Configuration` before start (each run starts a fresh cluster):
  - `hfile.block.cache.size=0.1`, to stay inside the 0.8 validation and leave heap;
  - `hbase.hregion.memstore.flush.size=4294967296` (4 GiB), so neither per-region flush nor the per-region block (4 × 4 GiB) can act first;
  - `hbase.regionserver.maxlogs=1000`, so there is no too-many-WALs flush;
  - `hbase.rpc.timeout=180000`, so blocked writers do not time out;
  - `hbase.coprocessor.region.classes=<SlowFlushObserver>`.
- A test coprocessor delays `preFlush` by `delayMs` for table `capT` only. `preFlush` runs before the snapshot (`HRegion.java:2547`) and does not block writes, so the global flusher cannot drain the memstore fast and writers must reach the high mark. Values: delay 20000 ms for the three knob runs, and delay 0 as a control run at 0.2.

**B2c. Workload.**
- 8 writer threads, each calling `Table.put(List<Put>)` with batches of 100 puts. Each put is 1 cell with a 10 240-byte value and a 16-byte row key, so a batch is ≈ 1.03 MB of data.
- The total written is `1.5 × limit` of data: batches per writer = `ceil(1.5 × limit / (100 × 10 300) / 8)`. For 0.3 that is ≈ 1.38 GiB, about 134 000 cells.
- Since accounted heap ≥ data size, the high mark is reached in the first cycle. With the flush stalled for 20 s, writers then block at the mark.
- Before the writers start, the test writes one calibration batch alone and records `batchHeap`, the delta of `getGlobalMemStoreHeapSize()`. The overshoot bound used below is `8 × batchHeap`.

**B2d. Observables and instruments.**
- A sampler thread every 5 ms reads `rsa.getGlobalMemStoreHeapSize()` and `getGlobalMemStoreDataSize()` (the check's operand) and keeps the maxima.
- At the end the test reads:
  - `rsa.getGlobalMemStoreLimit()` and `getGlobalMemStoreLimitLowMark()`;
  - `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax()`;
  - `rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum()`;
  - the region's `getBlockedRequestsCount()`, which counts per-region `RegionTooBusyException`.
- The surefire output file `hbase-server/target/surefire-reports/...-output.txt` holds the RS log lines `Blocking updates` and `Unblocking updates`, which can be grepped.
- Real heap is not measured in this tier, because the master, DFS and test share the JVM.

**B2e. Procedure.**
1. Write the test class:

```java
package org.apache.hadoop.hbase.regionserver;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.regionserver.FlushLifeCycleTracker;
import org.apache.hadoop.hbase.testclassification.*;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.Threads;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.*;

@Tag(RegionServerTests.TAG) @Tag(MediumTests.TAG)
public class TestGlobalMemStoreLimitCap {
  public static class SlowFlushObserver implements RegionCoprocessor, RegionObserver {
    static volatile long delayMs = 0;
    @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
    @Override public void preFlush(ObserverContext<RegionCoprocessorEnvironment> c,
        FlushLifeCycleTracker t) throws IOException {
      if (delayMs > 0 && c.getEnvironment().getRegionInfo().getTable().getNameAsString().equals("capT")) {
        Threads.sleep(delayMs);
      }
    }
  }

  @ParameterizedTest
  @CsvSource({ "0.1,20000", "0.2,20000", "0.3,20000", "0.2,0" })
  public void cap(float frac, long delay) throws Exception {
    HBaseTestingUtility util = new HBaseTestingUtility();
    Configuration conf = util.getConfiguration();
    conf.setFloat("hbase.regionserver.global.memstore.size", frac);
    conf.setFloat("hfile.block.cache.size", 0.1f);
    conf.setLong("hbase.hregion.memstore.flush.size", 4L << 30);
    conf.setInt("hbase.regionserver.maxlogs", 1000);
    conf.setInt("hbase.rpc.timeout", 180000);
    conf.set("hbase.coprocessor.region.classes", SlowFlushObserver.class.getName());
    SlowFlushObserver.delayMs = delay;
    util.startMiniCluster(1);
    try {
      HRegionServer rs = util.getMiniHBaseCluster().getRegionServer(0);
      RegionServerAccounting rsa = rs.getRegionServerAccounting();
      long limit = rsa.getGlobalMemStoreLimit();
      TableName tn = TableName.valueOf("capT");
      byte[] fam = Bytes.toBytes("f");
      util.createTable(tn, fam);
      final int BATCH = 100, VAL = 10240, W = 8;
      AtomicLong rowSeq = new AtomicLong();
      java.util.function.Supplier<List<Put>> mk = () -> {
        List<Put> l = new ArrayList<>(BATCH);
        for (int i = 0; i < BATCH; i++) {
          l.add(new Put(Bytes.toBytes(String.format("%016d", rowSeq.getAndIncrement())))
            .addColumn(fam, Bytes.toBytes("q"), new byte[VAL]));
        }
        return l;
      };
      long h0 = rsa.getGlobalMemStoreHeapSize();
      try (Table t = util.getConnection().getTable(tn)) { t.put(mk.get()); }
      long batchHeap = rsa.getGlobalMemStoreHeapSize() - h0;
      AtomicLong maxHeap = new AtomicLong(), maxData = new AtomicLong();
      AtomicBoolean done = new AtomicBoolean();
      Thread sampler = new Thread(() -> {
        while (!done.get()) {
          maxHeap.accumulateAndGet(rsa.getGlobalMemStoreHeapSize(), Math::max);
          maxData.accumulateAndGet(rsa.getGlobalMemStoreDataSize(), Math::max);
          Threads.sleep(5);
        }
      });
      sampler.start();
      long perWriter = (long) Math.ceil(1.5 * limit / (BATCH * (VAL + 60.0)) / W);
      ExecutorService ex = Executors.newFixedThreadPool(W);
      List<Future<?>> fs = new ArrayList<>();
      for (int w = 0; w < W; w++) {
        fs.add(ex.submit(() -> {
          try (Table t = util.getConnection().getTable(tn)) {
            for (long b = 0; b < perWriter; b++) t.put(mk.get());
          }
          return null;
        }));
      }
      for (Future<?> f : fs) f.get();
      ex.shutdown();
      done.set(true);
      sampler.join();
      long blockedMs = rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum();
      long tooBusy = rs.getRegions(tn).get(0).getBlockedRequestsCount();
      System.out.printf("CAPRESULT frac=%.2f delay=%d heapMax=%d limit=%d lowMark=%d "
          + "maxHeap=%d maxData=%d batchHeap=%d blockedMs=%d tooBusy=%d%n",
        frac, delay, ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax(), limit,
        rsa.getGlobalMemStoreLimitLowMark(), maxHeap.get(), maxData.get(), batchHeap,
        blockedMs, tooBusy);
      assertEquals(0, tooBusy);
      assertTrue(maxHeap.get() <= limit + W * batchHeap, "exceeded limit + overshoot bound");
      if (delay > 0) {
        assertTrue(maxHeap.get() >= rsa.getGlobalMemStoreLimitLowMark(), "limit never reached");
        assertTrue(blockedMs > 0, "writers never blocked");
      }
    } finally {
      util.shutdownMiniCluster();
    }
  }
}
```

2. Run the `mvn ... test` command from B2a. It takes about 10 min, mostly the 20 s stalls.
3. Collect the results: `grep CAPRESULT hbase-server/target/surefire-reports/*TestGlobalMemStoreLimitCap*-output.txt` and `grep -c 'Blocking updates' hbase-server/target/surefire-reports/*TestGlobalMemStoreLimitCap*-output.txt`.
4. Check with `jps` that no surefire fork is left.

**B2f. Predictions.**

> **A2 (stage 4, 2026-12-10; frozen unit bands, before any run-1 reading).** The relations of B2f and B2g are applied as
> these bands (harness `analyze_unit.py`); `heapMax` is the run's own `heapMaxStart` (A1), not the G1 value below.
> - **Validity** (an arm failing any is invalid): no `GMC-ERROR`; `GMC-RESULT` and `GMC-LOG` present; `tooBusy` = 0;
>   one region; `limit` = `frac × heapMaxStart` within ±0.1 % (the knob reached the code, B2h); `batchHeap` in
>   [1,000,000, 1,200,000] B (100 cells × ≈ 10,278 B KeyValue + per-cell object and index overhead ≈ 1.03-1.04 MB; a
>   calibration outside this would void the overshoot bound); rows written = 100 × (1 + 8 × perWriter); `tuneOn=false`;
>   no `Too many WALs` line.
> - **B1** (delayed arms): `maxHeap` ≥ `lowMark` (the limit was reached).
> - **B2** (all arms, the cap): `maxHeap` ≤ `limit + 8 × batchHeap` (8 writers, one synchronous batch each; no further
>   allowance: the sampler reads the check's own operand, and a missed sample can only lower `maxHeap`).
> - **B3** (delayed arms, the disallow branch fired): `blockedMs` > 0 and ≥ 1 `Blocking updates` line.
> - Recorded only (no band): `maxData` < `maxHeap`, the 1 : 2 : 3 ratio of `maxHeap` (it follows from B1/B2 at three
>   limits that are > 2 × the overshoot apart), `blockedMs` and block-line counts of the control, `atOrAbove`.
 Let `limit = floor(heapMax × frac)`. With `-Xmx3g` under G1, `heapMax` ≈ 3 221 225 472, giving limit ≈ 322 MB (0.1), 644 MB (0.2), 966 MB (0.3). Expected values per run:

| Run | `limit` | `maxHeap` | `blockedMs` | `tooBusy` |
|---|---|---|---|---|
| frac 0.1, delay 20 s | ≈ 322 122 547 | in [0.95 × limit, limit + 8 × batchHeap]; `batchHeap` ≈ 1.05-1.15 MB, so the overshoot is ≤ ≈ 9 MB | > 0, ≥ ~10 000 | 0 |
| frac 0.2, delay 20 s | ≈ 644 245 094 | same relation to its own limit | > 0 | 0 |
| frac 0.3, delay 20 s | ≈ 966 367 641 | same relation to its own limit | > 0 | 0 |
| frac 0.2, delay 0 (control) | ≈ 644 245 094 | ≤ limit + 8 × batchHeap, likely at or below it as the flusher drains from the low mark | 0 or small | 0 |

The `maxHeap` of the three delayed runs grows close to 1 : 2 : 3. In every run `maxData` < `maxHeap`.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| `maxHeap` in [lowMark, limit + 8 × batchHeap] for each delayed run, `blockedMs` > 0, `Blocking updates` lines present, ratio ≈ 1 : 2 : 3 | The claim holds: the check at :163 caps the operand and the cap follows the knob. |
| `maxHeap` > limit + 8 × batchHeap, with `tooBusy` = 0 | The claim is wrong: writes are admitted past the mark. Inspect for a bypass path. |
| `maxHeap` the same for all three fractions | The claim is wrong (the knob is not the binding cap), or something else bound first. Check `tooBusy` and log reasons. |
| `maxHeap` < lowMark in a delayed run, `blockedMs` = 0 | Not confirmed: the limit was never reached (the workload or the stall failed). Fix the workload and re-run. |
| `tooBusy` > 0 | The per-region block intervened. The run is invalid for this claim; raise the flush size. |

> **A5 (stage 4, 2026-12-10; unit verdict mapping).** Any invalid arm (A2) → **Not confirmed**; otherwise any B2 FAIL →
> **Refuted — does not cap** (row 2); otherwise any B1 or B3 FAIL → **Not confirmed** (row 4); otherwise (all bands
> pass, which also excludes row 3, "same for all three fractions") → **Confirmed — caps** (row 1).


**B2h. Controls.**
- The `limit` printed by the test equals `frac × heapMax`, so the knob reached the code.
- The flush size is 4 GiB and `tooBusy` = 0, so the per-region cap is excluded.
- `maxlogs=1000` and no `Too many WALs` log lines exclude WAL-count flushes.
- The delay-0 run shows the stall only makes the mark reachable and does not create the cap.
- Each run starts a fresh cluster, so no accounting carries over.
- The HeapMemoryManager tuner is off by default (`HeapMemoryManager.java:131-157`). Grep `tuneOn=false` in the output.

### B3. Cluster tier

**B3a. Environment and build.**

> **A3 (stage 4, 2026-12-10; runbook, B3a/B3e).** Run with harness `cluster-run.sh` (claim, predictions and conclusions
> unchanged by this amendment):
> - No build: the node's built distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, Hadoop-3 profile) is copied to the
>   run folder. The coprocessor is the B3a source verbatim, compiled against `hbase --internal-classpath classpath`
>   (`cluster-run.sh cpbuild`).
> - Daemons: ssh to localhost fails on these nodes, so ZooKeeper, master and RegionServer are started one by one with
>   `hbase-daemon.sh` and stopped with `hbase master stop --shutDownCluster` + `hbase-daemon.sh stop zookeeper`, waiting
>   for each JVM to exit. Ports 22181/26000/26010/26020/26030. `HBASE_OPTS=-XX:+UseG1GC` for all JVMs (otherwise bin/hbase
>   sets CMS), `HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g"` (it follows `HBASE_HEAPSIZE=1g`, which the master, ZooKeeper and
>   the PE client get; the later `-Xmx3g` wins: MXBean max 3,221,225,472 B). Each arm has fresh conf/log/pid/data folders
>   under the run folder.
> - Arms (`<label>:<fraction>:<preFlush delay ms>:<rows per client>:<clients>`): `C02:0.2:30000:400000:8`,
>   `C04:default:30000:400000:8` (key **not set**: the shipped default 0.4, so the default is tested as such),
>   `C06:0.6:30000:400000:8`, control `CCTL:default:0:400000:8` (no coprocessor).
> - Table: created by the shell as `create 'TestTable', {NAME => 'info0'}, {SPLIT_POLICY => DisabledRegionSplitPolicy}`
>   (one region for the whole run, so the 256 MiB stepping split cannot add regions), then the B3e step-4 `alter` adds the
>   coprocessor with `capexp.delay.ms=<delay>` (skipped when delay = 0). PE is called with the same `--splitPolicy`, so
>   `checkTable` does not recreate the table (checked: `Table will be recreated` count 0).
> - Warm-up (discarded, before any baseline): `hbase pe --rows=5000 sequentialWrite 1` (5 MB, below the low mark), then
>   one JMX read (starts the attach agent).
> - Instruments: measure-lib `jvm.py` replaces the B3d/B3e commands: `poll RS 1000 ms` of `sub=Server`
>   `memStoreHeapSize`, `memStoreSize`, `updatesBlockedTime`, `flushQueueLength`, `blockedRequestCount` (M1; NA for an
>   unreadable sample); `live-heap` (GC + finalization + `GC.class_histogram`, live `OnheapChunk` instances, `[B` bytes and
>   the Total) at (a) after the warm-up, (b) and (c), replacing `GC.run` + `GC.heap_info` (A4); `jstat -gc 1000` recorded
>   only. (b) is taken by a watcher that polls the RS log every 0.5 s and starts the reading at the first new
>   `Blocking updates` line; it records the number of `Unblocking updates` lines just before and just after the reading.
>   (c): after PE, `flush 'TestTable'` (it too waits for the 30 s preFlush stall), 10 s, then the reading.
> - Counts from the RS log of the arm window: `Blocking updates`, `Unblocking updates`, `Memstore is above high water
>   mark`, `RegionTooBusyException|Over memstore limit|too busy`, `Too many WALs`, `too many store files`,
>   `java.lang.OutOfMemoryError`, `tuneOn=`, `Loaded coprocessor capexp`; PE `Finished TestClient` lines and
>   `Table will be recreated`.

- **Host:** one Linux host with ≥ 16 GB RAM (`free -g`) and ≥ 40 GB free on local disk at `$RUN` (`df -h $RUN`).
- **Mode:** pseudo-distributed on the local filesystem: an HMaster, one RegionServer and an HBase-managed ZooKeeper, all on localhost.
- **Build** (in the private copy `$RUN/src` from B2a):
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN`
  - `export HBASE_HOME=$RUN/hbase-2.6.7`
- **`$HBASE_HOME/conf/hbase-env.sh`** (append):

```sh
export JAVA_HOME=/path/to/jdk8
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=$RUN/logs
export HBASE_PID_DIR=$RUN/pids
export HBASE_MASTER_OPTS="-Xms1g -Xmx1g"
export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC"
```

`bin/hbase` puts `HBASE_REGIONSERVER_OPTS` after `HEAP_SETTINGS` (`bin/hbase:642,870,894`), so `-Xmx3g` wins.
- **`$HBASE_HOME/conf/hbase-site.xml`** (properties; replace `$RUN` with the literal path):
  - Basic setup:
    - `hbase.cluster.distributed=true`
    - `hbase.rootdir=file://$RUN/hbase-root`
    - `hbase.wal.dir=file://$RUN/wal`
    - `hbase.tmp.dir=$RUN/tmp`
    - `hbase.zookeeper.quorum=localhost`
    - `hbase.zookeeper.property.dataDir=$RUN/zk`
    - `hbase.unsafe.stream.capability.enforce=false` (needed on the local filesystem)
  - The knob: `hbase.regionserver.global.memstore.size=<knob>`
  - To isolate the global cap:
    - `hfile.block.cache.size=0.1`
    - `hbase.hregion.memstore.flush.size=4294967296`
    - `hbase.regionserver.maxlogs=1000`
  - For blocked writers and finer metrics:
    - `hbase.rpc.timeout=180000`
    - `hbase.regionserver.metrics.period=1000` (default 5000, `HConstants.java:1300-1301`)
- **Ports:** 2181, 16000, 16010, 16020, 16030 must be free: `ss -ltn | grep -E ':(2181|16000|16010|16020|16030)\b'` should print nothing. Otherwise change `hbase.zookeeper.property.clientPort`, `hbase.master.port`, `hbase.master.info.port`, `hbase.regionserver.port` and `hbase.regionserver.info.port`.
- **Flush-stall coprocessor jar** (to make the mark reachable deterministically; it only stalls `preFlush` for `TestTable`):

```sh
mkdir -p $RUN/cp/src/capexp $RUN/cp/classes
cat > $RUN/cp/src/capexp/SlowFlushObserver.java <<'EOF'
package capexp;
import java.io.IOException; import java.util.Optional;
import org.apache.hadoop.hbase.coprocessor.*;
import org.apache.hadoop.hbase.regionserver.FlushLifeCycleTracker;
public class SlowFlushObserver implements RegionCoprocessor, RegionObserver {
  @Override public Optional<RegionObserver> getRegionObserver() { return Optional.of(this); }
  @Override public void preFlush(ObserverContext<RegionCoprocessorEnvironment> c, FlushLifeCycleTracker t)
      throws IOException {
    long d = c.getEnvironment().getConfiguration().getLong("capexp.delay.ms", 0);
    if (d > 0) { try { Thread.sleep(d); } catch (InterruptedException e) { Thread.currentThread().interrupt(); } }
  }
}
EOF
javac -cp "$($HBASE_HOME/bin/hbase classpath)" -d $RUN/cp/classes $RUN/cp/src/capexp/SlowFlushObserver.java
jar cf $RUN/cp/slowflush.jar -C $RUN/cp/classes .
```

**B3b. Knobs.**
- Vary `hbase.regionserver.global.memstore.size` ∈ {0.2, 0.4 (default), 0.6} with a fixed `-Xmx3g`. That gives limits of ≈ 614 / 1229 / 1843 MiB. 0.6 + 0.1 block cache = 0.7 ≤ 0.8 passes validation.
- Set the knob in `hbase-site.xml` and do a full restart (`stop-hbase.sh`, then `start-hbase.sh`); it cannot be applied online (A1).
- The stall is a table attribute `capexp.delay.ms=30000` (online through `alter`). It is 30 s so that the plateau lasts long enough to take a heap reading, while staying below `hbase.rpc.timeout` = 180 s.
- Control run: the 0.4 run repeated with the coprocessor removed.

**B3c. Workload.**
- Use PerformanceEvaluation through the normal client path: `$HBASE_HOME/bin/hbase pe --nomapred --valueSize=1000 --rows=400000 sequentialWrite 8`. That is 8 client threads × 400 000 rows × 1000-byte values ≈ 3.2 GB of values. Each KeyValue is ≈ 1.05 KB, about 3.4 GB of data, which is ≥ 1.8 × the largest limit (1843 MiB).
- Each client uses a BufferedMutator with a 2 MB buffer. The table `TestTable` with family `info0` is created by a first tiny PE run.
- The first cycle reaches the mark for every knob value. With the flush stalled 30 s, writers block for ~30 s per cycle. Then the flush drains the region and the next cycle starts.
- Expected duration: 2-6 minutes per run, depending on disk speed.
- Data on disk per run: ≈ 3.4 GB WAL + 3.4 GB HFiles.

**B3d. Observables and instruments.**
- **Operand (JMX):** a sampler polls `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'` every 1 s and extracts `memStoreHeapSize`, `memStoreSize`, `updatesBlockedTime` and `flushQueueLength`. These are aggregated from stores every `metrics.period` = 1 s, so the sampled maximum during a 30 s plateau represents the operand to within one aggregation interval.
- **The limit:** the RS log line `globalMemStoreLimit=..., globalMemStoreLimitLowMark=..., Offheap=false`, and `MaxHeapSize` from `jcmd $RSPID VM.flags`.
- **Actual resource (live heap):** `jcmd $RSPID GC.run`, wait 3 s, then `jcmd $RSPID GC.heap_info`. Record the `used` value. Take this at:
  - (a) baseline, after the table exists and before the load;
  - (b) during the first plateau: after `Blocking updates` appears in the RS log and while `updatesBlockedTime` is rising;
  - (c) after the load ends and `flush 'TestTable'` completes. At this point the MSLAB pool still holds chunks.
- **Context:** `jstat -gc $RSPID 1000` to a file, for heap occupancy over time.
- **Log counts** in `$RUN/logs/hbase-*-regionserver-*.log`: `Blocking updates`, `Unblocking updates`, `above high water mark`, `Region is too busy`, `Too many WALs`, `tuneOn=`.
- **Cannot be observed directly:** the per-handler overshoot at the instant of crossing (1 s sampling is too coarse; the unit tier covers it), and how live heap splits between memstore and other consumers. The latter is inferred from the baseline subtraction.

**B3e. Procedure.**
1. `jps` should show no HMaster or HRegionServer. Clean `$RUN/{hbase-root,wal,tmp,zk,logs}`.
2. Set the knob. Run `$HBASE_HOME/bin/start-hbase.sh` and wait until `echo status | $HBASE_HOME/bin/hbase shell -n` shows 1 live server.
3. `RSPID=$(jps | awk '/HRegionServer/{print $1}')`. Confirm `jcmd $RSPID VM.flags | grep -o 'MaxHeapSize=[0-9]*'` and `grep globalMemStoreLimit $RUN/logs/*regionserver*.log`.
4. Create the table and add the coprocessor:
   - `$HBASE_HOME/bin/hbase pe --nomapred --valueSize=1000 --rows=1 sequentialWrite 1`
   - then `echo "alter 'TestTable', METHOD => 'table_att', 'coprocessor' => 'file://$RUN/cp/slowflush.jar|capexp.SlowFlushObserver|1073741823|capexp.delay.ms=30000'" | $HBASE_HOME/bin/hbase shell -n`
   - Skip the `alter` in the control run.
5. Baseline (a): `jcmd $RSPID GC.run; sleep 3; jcmd $RSPID GC.heap_info > $RUN/heap-a.txt`.
6. Start the samplers in the background:
   - `while sleep 1; do date +%s; curl -s '<jmx url above>' | grep -E '"(memStoreHeapSize|memStoreSize|updatesBlockedTime|flushQueueLength)"'; done > $RUN/jmx.txt &`
   - `jstat -gc $RSPID 1000 > $RUN/jstat.txt &`
7. Start the workload: `$HBASE_HOME/bin/hbase pe --nomapred --valueSize=1000 --rows=400000 sequentialWrite 8 > $RUN/pe.txt 2>&1 &`.
8. Plateau (b): poll `grep -c 'Blocking updates' <rs log>` every second. Within 5 s of the first match, run `jcmd $RSPID GC.run; sleep 3; jcmd $RSPID GC.heap_info > $RUN/heap-b.txt` and record the JMX `memStoreHeapSize` at that time.
9. Wait for PE to finish (`wait` on its PID). Then `echo "flush 'TestTable'" | hbase shell -n`, wait 10 s, and take (c) the same way into `$RUN/heap-c.txt`.
10. Stop the samplers. Copy `jmx.txt`, `jstat.txt`, `heap-*.txt`, `pe.txt` and the RS log into a per-run results folder. Run `$HBASE_HOME/bin/stop-hbase.sh` and check with `jps`.
11. Repeat for 0.2, 0.6 and the 0.4 no-coprocessor control.

**B3f. Predictions.**

> **A4 (stage 4, 2026-12-10; frozen cluster bands and instrument change, before any run-1 reading).**
> `limit` = `(long)(MaxHeap × fraction)` in float as `MemorySizeUtil.getOnheapGlobalMemStoreSize` computes it, with
> MaxHeap = 3,221,225,472: 644,245,094 / 1,288,490,188 / 1,932,735,283 B for 0.2 / 0.4 / 0.6.
> - **Real-heap instrument changed.** `GC.heap_info` "used" after `GC.run` counts eden/TLAB space handed out after the GC,
>   and the RS report (every 3 s) serialises every running request through the task monitor, which inflates any live
>   Total read while 8 writes are held (stage-4 lessons o16/o26/o44). The real memstore memory is read instead as the
>   number of live MSLAB chunks (`org.apache.hadoop.hbase.regionserver.OnheapChunk`, 2 MiB each; MSLAB is on by default,
>   the chunk pool starts empty: `initial count 0`), which holds the cells' bytes. Retained copies counted from source:
>   the cells live once, in chunks (`MemStoreLABImpl.copyCellInto`); the `OnheapChunk` objects of hbase:meta/namespace and
>   of the warm-up exist at (a) and stay in their memstores, so they cancel in the difference; no flush happens between
>   (a) and the first block, so no chunk is in the pool at (b); the blocked RPCs' request buffers are not chunks. The live
>   histogram Total and `[B` bytes are **recorded only**.
> - **Validity** (an arm failing any is invalid): MaxHeap = 3,221,225,472 B; 0 `too busy` lines, 0 `Too many WALs`, 0
>   `too many store files`, 0 `java.lang.OutOfMemoryError`; all 8 PE clients finished; table not recreated;
>   `tuneOn=false`; M1 `blockedRequestCount` max = 0; ≥ 10 valid M1 samples; stalled arms: `Loaded coprocessor capexp`.
> - **C1** (stalled arms; limit reached): M1 max `memStoreHeapSize` ≥ 0.95 × limit.
> - **C2** (all arms; the cap): M1 max `memStoreHeapSize` ≤ limit + 64 MiB. Overshoot from source: one region, so
>   `hbase.client.max.perregion.tasks` = 1 allows one in-flight multi per PE client: 8 × ≈ 2.25 MB heap; hbase:meta and
>   namespace memstores < 1 MiB; metrics2 aggregation (1 s) and the ~10 s JMX cache can only lower the sampled max, and a
>   30 s plateau is longer than both.
> - **C3** (stalled arms; disallow branch fired): ≥ 1 `Blocking updates` line and the last `updatesBlockedTime` > 0.
> - **C4** (stalled arms; real heap follows the limit): (`OnheapChunk`(b) − `OnheapChunk`(a)) × 2 MiB in
>   [0.85 × limit, limit + 64 MiB]. Derivation: at (b) writers are blocked, so the accounted heap is in
>   [limit, limit + overshoot]; a PE cell is ≈ 1,052 B in its chunk against ≈ 1,128 B accounted (cell object + skip-list
>   entry), so chunk bytes ≈ 0.93 × accounted, plus ≤ 2 MiB unused tail per active chunk; the ≈ 5 MB warm-up memstore is
>   in the accounted heap but not in the difference. Expected ≈ 0.92-0.95 × limit. Instrument resolution: exact count
>   (one chunk = 2 MiB). C4 is NA (not FAIL) when the (b) reading is missing or an `Unblocking updates` line appeared
>   during it.
> - Control arm: C2 only (plus validity); its blocking counts are recorded only.
> - **Recorded only:** Δ live Total and Δ`[B` at (b); (c) Δ chunks after the final flush (the chunk pool keeps up to
>   `0.9 × limit / 2 MiB` chunks: `poolSizePercentage × (1 − indexChunkSizePercentage)` in `ChunkCreator.initializePools`,
>   default 1.0 × (1 − 0.1); this replaces the B3f "Δc ≥ 0.8 × limit" bound, which the claim does not need); PE time; flush
>   lines.
 Let `limit = 0.2 / 0.4 / 0.6 × MaxHeap`. With MaxHeap = 3 221 225 472, that is ≈ 644 MB / 1 288 MB / 1 933 MB (614 / 1229 / 1843 MiB).
- **Max sampled JMX `memStoreHeapSize`** for each knob value is in [0.95 × limit, limit + 64 MiB]. The overshoot bound is 8 clients × 2 in-flight requests (`hbase.client.max.perserver.tasks`) × ≈ 2.3 MB heap per 2 MB buffer ≈ 37 MB, rounded up. The values for 0.2 : 0.4 : 0.6 are ≈ 1 : 2 : 3.
- **Blocking:** `updatesBlockedTime` > 0 and `Blocking updates` lines ≥ 1 per cycle.
- **Live heap at the plateau:** `Δb = used(b) − used(a)` ≈ JMX `memStoreHeapSize` at (b), within −10% / +15% of limit. Chunk tail waste and WAL/RPC buffers push it up; aggregation lag pushes it down. So Δb is ≈ 0.9-1.15 × limit: ≈ 0.55-0.72 GiB at 0.2, ≈ 1.1-1.4 GiB at 0.4, ≈ 1.65-2.1 GiB at 0.6.
- **Live heap after the final flush:** `Δc = used(c) − used(a)` ≤ limit + 64 MiB and ≥ 0.8 × limit. These are the chunks the MSLAB pool kept, capped at `limit / 2 MiB` chunks.
- **Control (0.4, no stall):** max `memStoreHeapSize` ≤ limit + 64 MiB. It may stay near the low mark with `updatesBlockedTime` = 0 if flushes keep up.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| JMX max in [0.95 × limit, limit + 64 MiB], `Blocking updates` present, Δb ≈ limit, scaling ≈ 1 : 2 : 3 across knobs | The claim holds: the key caps real memstore heap. |
| JMX max > limit + 64 MiB while PE throughput continues (no block) | The claim is wrong: admission control does not hold the mark. |
| JMX max near the limit but Δb ≫ limit, for example > 1.5 × limit, growing with the load | Accounting cap holds but real heap is not governed. Partly refutes the "actual resource" half of the claim; check `jmap -histo` for the extra. |
| Δb flat across knob values | The claim is wrong for the real resource. |
| No `Blocking updates` and JMX max < low mark in a stalled run | Not confirmed (the mark was not reached). Check that the coprocessor loaded (`describe 'TestTable'`, RS log `Loaded coprocessor`). |
| `Region is too busy` or `Too many WALs` lines | Another cap acted. The run is invalid; adjust the settings and re-run. |
| RegionServer OOM or GC overhead at 0.6 | Not a refutation, but the run is unusable at this heap size. Use 0.5 instead. |

> **A5 (stage 4, 2026-12-10; cluster verdict mapping).** Any invalid arm (A4; an OOM included) → **Not confirmed**;
> otherwise any C2 FAIL, or C4 above limit + 64 MiB → **Refuted — does not cap** (rows 2 and 3); otherwise any C1 or C3
> FAIL → **Not confirmed** (row 5); otherwise C4 below 0.85 × limit or NA → **Partial**; otherwise → **Confirmed — caps**
> (row 1; "flat across knob values", row 4, is excluded by C1/C2/C4 at three limits 644 MB apart).


**B3h. Controls.**
- The baseline (a) is subtracted from every reading.
- Each run is a fresh restart with cleaned data directories.
- The limit is echoed in the RS log and the MaxHeap is confirmed by `jcmd`.
- The per-region cap (flush size 4 GiB × 4) and the too-many-WALs trigger are disabled. Their absence is checked in the log.
- The tuner is off (`tuneOn=false` in the log).
- The no-stall control separates the cap from the stalling device.
- Three knob values check that the plateau follows the key and not some other fixed ceiling.

**B4. Risks and cleanup.**
- **Disk:** ≈ 7 GB per cluster run and ≈ 5 GB for the unit runs under `hbase-server/target/test-data`, all on `$RUN` (local disk). Delete `$RUN/{hbase-root,wal,tmp,zk}` between runs, and `$RUN/src/hbase-server/target/test-data` after the unit tier. Nothing is written to shared storage or to `~/hbase-2.6.7`.
- **Memory:** the RegionServer uses 3 GB heap, the master 1 GB, ZooKeeper the default, and the unit-tier fork 3 GB. Do not run the tiers concurrently.
- **Ports:** see B3a.
- **Processes:** after each run, `$HBASE_HOME/bin/stop-hbase.sh`. If it hangs, use `hbase-daemon.sh stop regionserver|master|zookeeper`. Kill leftover samplers with `kill %1 %2`. `jps` must show no `HMaster`, `HRegionServer`, `HQuorumPeer` or surefire fork. Kill any PE process.
- **Coprocessor jar:** it lives only in `$RUN/cp` and is removed with `$RUN`.

## C. Sources read

hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java
hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java (call sites of reclaimMemStoreMemory)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java (incMemStoreSize/decrMemStoreSize, checkResources, flushcache/preFlush, replayRecoveredEdits)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (constructor, initializeMemStoreChunkCreator, onConfigurationChange)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java (heapSizeChange)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ChunkCreator.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLAB.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/CompactingMemStore.java (default type)
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerWrapperImpl.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/throttle/PressureAwareFlushThroughputController.java
hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java, wal/WALUtil.java (maxlogs)
hbase-server/src/main/java/org/apache/hadoop/hbase/coprocessor/RegionObserver.java (preFlush)
hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
hbase-common/src/main/resources/hbase-default.xml
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestRegionServerAccounting.java
hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestMemStoreFlusher.java
hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java (option parsing, checkTable)
hbase-shell/src/main/ruby/shell/commands/alter.rb
bin/hbase
pom.xml, hbase-server/pom.xml (surefire, JUnit 5, test profiles)

## D. Stage-4 feedback

- **2026-12-10, stage 4 run 1 (node `pc99`)** — results:
  [`../../../stage4-runtime-verification/jingsong/results/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous.md).
  Unit **Confirmed — caps** (B2g row 1), cluster **Confirmed — caps** (B3g row 1); effect `caps`; outcome class
  **true positive**. Amendments A1–A5 (2026-12-10) above; frozen sha256 `f30fe0643fb70c1acc3c155fbe95370cd3708073dfacfae1c29b7371c5ae18cc`.
  Accounted memstore peaked at limit + 2.2–2.8 MB (unit, 0.1/0.2/0.3) and limit + 3.5–12.4 MB (cluster, 0.2/0.4/0.6);
  live MSLAB chunks at the block 0.933–0.938 × limit; writers blocked in every stalled arm.
  For stage 3: the mini cluster runs 3 RPC handlers, so the unit overshoot bound is 3 batches in practice; the no-stall
  controls also blocked on this hardware; after a flush the chunk pool keeps 0.9 × limit of live heap (B3f's "Δc"
  is that pool, recorded only).
