# hbase.regionserver.hlog.splitlog.buffersize — verification solution  <!-- file: cases/hbase.regionserver.hlog.splitlog.buffersize-appendEntry-maxHeapUsage--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`EntryBuffers.java:83`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java#L83), `while (totalBuffered > maxHeapUsage && controller.thrown.get() == null)` in `EntryBuffers.appendEntry` (the given line is the main enforcement point) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. The WAL-splitting reader thread adds each edit's estimated heap to `totalBuffered`, then blocks at line 83 until writer threads have drained it back to or below `maxHeapUsage`. So the split buffer's accounted heap is capped at `buffersize` plus one entry for each concurrent split. The estimate leaves out the WAL key and entry objects, so real heap is a constant factor k ≥ 1 above it: about 1.0–1.3 for KB-sized cells, more for tiny cells. It still scales with the cap. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.regionserver.hlog.splitlog.buffersize` (exact key, no placeholder).
- Kind: configuration key.
- First declared: [`WALSplitter.java:128`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALSplitter.java#L128) as `SPLIT_WAL_BUFFER_SIZE`. It is read at [`WALSplitter.java:162`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALSplitter.java#L162) with `this.conf.getLong(SPLIT_WAL_BUFFER_SIZE, 128 * 1024 * 1024)`.
- `hbase-default.xml` entry: none. `grep splitlog hbase-common/src/main/resources/hbase-default.xml` finds nothing.
- Unit: bytes of estimated Java heap. These are `HeapSize` estimates, not serialized WAL bytes.
- Default: 134217728 (128 MiB). It comes only from the inline literal at `WALSplitter.java:162`; there is no `DEFAULT_` constant and no XML value, so nothing conflicts.
- Where it flows: the value goes into `WALSplitter.bufferSize` and then into the `EntryBuffers` / `BoundedEntryBuffers` constructor in `createOutputSinkAndEntryBuffers` (`WALSplitter.java:259-273`). There it becomes `maxHeapUsage` (`EntryBuffers.java:56-60`).
- How it is set: in `hbase-site.xml` of the process that splits WALs. In 2.6 with the default procedure-based splitting (`hbase.split.wal.zk.coordinated=false`, `HConstants.java:1546`), that process is the **RegionServer** that receives a `SplitWALRemoteProcedure`. It runs `SplitWALCallable.doCall`, then `SplitLogWorker.splitLog(..., rs.getConfiguration(), ...)` (`SplitWALCallable.java:86`), then `WALSplitter.splitLogFile`, which builds a new `WALSplitter` per WAL file (`WALSplitter.java:195`).
- Restart or online: because the value is read from the RS configuration once per split, `update_config` (which runs `conf.reloadConfiguration()`, `HRegionServer.java:3948-3955`) should apply it to the next split without a restart. The procedures below restart anyway, to remove any doubt.
- Related settings that are not the primary constraint:
  - `hbase.regionserver.wal.max.splitters`, default 2 (`HConstants.java:1548-1550`). It sets how many WALs one RS splits at once, so the RS-wide cap is that number times `buffersize` (`HRegionServer.java:2242-2246`, `SplitWALManager.java:79`).
  - `hbase.split.writer.creation.bounded` (`WALSplitter.java:126,161`). It selects `BoundedEntryBuffers`.
  - `hbase.regionserver.hlog.splitlog.writer.threads`, default 3 (`WALSplitter.java:129,163`).
  - The same check line also serves `RegionReplicaReplicationEndpoint`. There the limit comes from a different key, `hbase.region.replica.replication.buffersize`, also defaulting to 128 MiB (`RegionReplicaReplicationEndpoint.java:131-132`); see A4.

**A2. What it caps.**
- Resource: the heap of the splitting RegionServer, specifically the WAL edits that have been read from the WAL being split but not yet written to recovered.edits (or HFiles).
- Compared quantity: `EntryBuffers.totalBuffered`. It is the sum over buffered entries of `incrHeap = entry.getEdit().heapSize() + ClassSize.align(2 * ClassSize.REFERENCE)` (`EntryBuffers.java:167`), where `WALEdit.heapSize()` = `ClassSize.ARRAYLIST` + Σ `cell.heapSize()` (`WALEdit.java:288-294`).
- For a WAL-decoded `KeyValue`, each cell gets its own `byte[]` at offset 0: `KeyValueCodecWithTags.KeyValueDecoder` → `KeyValueUtil.createKeyValueFromInputStream` (`WALCellCodec.java:404-408`, `KeyValueCodecWithTags.java:75-77`). So `heapSize` = `align(FIXED_OVERHEAD)` + `sizeOfByteArray(length)` (`KeyValue.java:2235-2247`).
- Not counted: the `WAL.Entry` object, the `WALKeyImpl` (and its `clusterIds` list, `UUID`s and scope map, `WALKeyImpl.java:82-114`), the `WALEdit` object header and its element array slots, and the `RegionEntryBuffer`/`ArrayList` holding the entries. These are roughly 150–300 bytes per entry, so real heap = k × `totalBuffered`.

**A3. Mechanism.**
1. `WALSplitter.splitWAL` reads the WAL one entry at a time on one thread (`WALSplitter.java:319`). It skips edits that are already flushed (line 363) and meta/region events (line 368), and calls `entryBuffers.appendEntry(entry)` (line 372).
2. `appendEntry` adds the entry to the per-region `RegionEntryBuffer` under `synchronized(this)` and gets back `incrHeap` (`EntryBuffers.java:71-78`). The entry is stored **before** the check.
3. Under `controller.dataAvailable` it does `totalBuffered += incrHeap` (line 82) and then reaches the **check**, [`EntryBuffers.java:83`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java#L83): `while (totalBuffered > maxHeapUsage && controller.thrown.get() == null)`.
   - **True:** log at DEBUG "Used {} bytes of buffered edits, waiting for IO threads" (line 84) and `dataAvailable.wait(2000)` (line 85), then re-check. The reader thread, and so the whole split, stops reading the WAL until writers free space.
   - **False:** `notifyAll()` (line 87) wakes the writer threads, `checkForErrors()` runs (line 89), and the reader continues.
4. Writer threads (`OutputSink.WriterThread.doRun`, `OutputSink.java:222-250`) loop on `getChunkToWrite()`. That method removes the largest region buffer not currently being written (`EntryBuffers.java:93-111`). The writer writes it and then calls `doneWriting`, which subtracts its `heapSize()` from `totalBuffered` and notifies (`EntryBuffers.java:113-125`).
   - A buffer being written still counts until `doneWriting`, so in-flight data is inside the cap.
   - `BoundedEntryBuffers.getChunkToWrite` returns null until `totalBuffered >= maxHeapUsage` (`BoundedEntryBuffers.java:37-42`). With `hbase.split.writer.creation.bounded=true`, or `hbase.wal.split.to.hfile=true`, the buffer therefore always fills to the cap before anything is written. The rest is written at close by `writeRemainingEntryBuffers` (`BoundedRecoveredEditsOutputSink.java:83-118`).
5. Overshoot and bypass:
   - Because the add comes before the check, `totalBuffered` can exceed the cap by **one entry's** `incrHeap`. One `WALEdit` can be a whole mini-batch, so a single entry can be large.
   - If a writer thread failed (`controller.thrown != null`), the loop exits without waiting and `checkForErrors` throws (line 89; `WALSplitter.java:553-571`). The split then aborts rather than growing without bound.
   - The cap applies **per split**. An RS running `hbase.regionserver.wal.max.splitters` splits at once holds up to that many × (`buffersize` + one entry).
   - The cap counts only the estimate (A2), so real heap is k × cap.

**A4. Other consumers.** Other things use the same RS heap without being under this cap:
- Writers. With the default `RecoveredEditsOutputSink`, one `RecoveredEditsWriter` stays open per region for the whole split (`RecoveredEditsOutputSink.java:49,75-88`), each with output-stream buffers (on HDFS, `DFSOutputStream` packet queues). `hbase.split.writer.creation.bounded` exists to limit this.
- The WAL reader's own stream buffers.
- After the split, recovered-edits replay into memstores when the regions open on their new server (governed by memstore limits).
- The normal block cache, memstores and RPC buffers of the splitting RS.
- `RegionReplicaReplicationEndpoint` builds its own `EntryBuffers` with `hbase.region.replica.replication.buffersize` (`RegionReplicaReplicationEndpoint.java:131-132`). That is the same check with a different key, used when `hbase.region.replica.replication.enabled` is on.
- Disk: recovered.edits files are written under the WAL root. Their total size is about the WAL's size and is not bounded by this key.

**A5. Evidence beyond the source.** In-tree tests (read, not run):
- `hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALSplit.java:1036-1151`. `testThreadingSlowWriterSmallBuffer` runs a split with a 1 KiB buffer and slow mock writers and checks that it completes; it measures nothing.
- `TestWALMethods.java:118-167`. `testEntrySink` checks the `totalBuffered` / `getChunkToWrite` / `doneWriting` accounting with a 1 MiB cap, but does not exercise blocking.
- `TestOutputSinkWriter.java`, which covers writer-error propagation through `PipelineController`.
- `TestWALSplitBoundedLogWriterCreation.java`, which re-runs `TestWALSplit` with `hbase.split.writer.creation.bounded=true`.

No external documentation was relied on. The key does not appear in `hbase-default.xml`.

## B. Verification solution

**B1. Claim under test.** During a WAL split, the reader-side buffer's accounted size `totalBuffered` never exceeds `hbase.regionserver.hlog.splitlog.buffersize` plus one entry's `incrHeap`. The splitting RegionServer's live heap attributable to buffered edits therefore stays at about k × `buffersize` per concurrent split, with k ≥ 1 roughly constant for a fixed cell size: it rises and falls with the key, rather than with the WAL size, whenever the WAL holds more than `buffersize` of edits.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 (or 11) and Maven ≥ 3.5, on a private copy of the tree: `rsync -a ~/hbase-2.6.7/ $WORK/hbase-src/`, with `$WORK` on local disk with at least 15 GB free. Never build in the shared copy.
- Build: `cd $WORK/hbase-src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test sources: add the new file `hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestEntryBuffersCap.java`, and add one method to the copy's `TestWALSplit.java`. Both go in package `org.apache.hadoop.hbase.wal`, which is needed to reach the package-private `totalBuffered`, `RegionEntryBuffer` and `PipelineController.dataAvailable`.
- JVM: `-Dsurefire.Xmx=3g` (the default is 2200m, `pom.xml:728`). Test stdout goes to `hbase-server/target/surefire-reports/<Class>-output.txt`.

**B2b. Knobs.**
- `maxHeapUsage` (the value the key feeds), passed straight to `new EntryBuffers(controller, cap)` in Test U1 and through `localConf.setLong("hbase.regionserver.hlog.splitlog.buffersize", cap)` in Test U2.
  - U1 values: 64 KiB, 1 MiB, 16 MiB, 128 MiB. These span three orders of magnitude, and 128 MiB is the default.
  - U2 values: 1 MiB and 8 MiB, with a 1 GiB positive control.
- Cell value size: 10 B and 1000 B. This exposes the factor k for tiny and KB-sized cells.
- Sink type: default versus bounded. Run U2 from `TestWALSplit` and from `TestWALSplitBoundedLogWriterCreation`, which sets `hbase.split.writer.creation.bounded=true` (`TestWALSplitBoundedLogWriterCreation.java:29-33`).

**B2c. Workload.**
- **U1, the check alone.** A producer thread calls `eb.appendEntry` with single-cell entries: a 26-byte row, family `f`, qualifier `q`, a fresh random value of size *vs*, and 10 encoded region names. No writer threads run, so nothing drains.
  - Every entry has the same `incr` (measured as `new RegionEntryBuffer(..).appendEntry(e)`, about 1.1 KB for vs=1000 and about 140 B for vs=10).
  - The producer blocks exactly when n·incr > cap, that is after n = ⌊cap/incr⌋+1 appends. `maxEntries` = 4·⌊cap/incr⌋+100 guarantees the limit is reached; at 128 MiB and vs=1000 that is ≈ 121 k entries before blocking.
- **U2, the full split pipeline.** A copy of `doTestThreading` (`TestWALSplit.java:1065-1151`):
  - a mock reader yields 40 000 entries with 1000-byte values, round-robin over 10 regions;
  - the mock writer sleeps 1 ms per `append`, so three writer threads drain at most about 3000 entries/s while the mock reader produces at memory speed;
  - accounted total ≈ 40 000 × 1.1 KB ≈ 44 MB, which is more than the 1 MiB and 8 MiB caps.

**B2d. Observables and instruments.**
- U1:
  - `appended` (an `AtomicLong` incremented after each `appendEntry` returns);
  - `totalBuffered`, read under `synchronized(controller.dataAvailable)`;
  - producer `Thread.State` (`TIMED_WAITING` means blocked at line 85);
  - live heap Δ = `MemoryMXBean.getHeapMemoryUsage().getUsed()` after 3× `System.gc()`, taken at the blocked state minus the same before the producer starts. k = Δ / `totalBuffered`.
- U2: a sampler thread reads the splitter's private field `entryBuffers` by reflection every 1 ms, reads `eb.totalBuffered`, and records the maximum.
- What cannot be seen directly: per-object retained size. Δ heap is approximate (±a few MB of GC noise), so k is computed only at caps of 16 MiB and above.

**B2e. Procedure.**
1. Create `TestEntryBuffersCap.java`:

```java
package org.apache.hadoop.hbase.wal;

import static org.junit.jupiter.api.Assertions.*;
import java.lang.management.ManagementFactory;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.wal.WALSplitter.PipelineController;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestEntryBuffersCap {
  static final TableName TN = TableName.valueOf("capt");
  static final byte[] FAM = Bytes.toBytes("f"), QUAL = Bytes.toBytes("q");
  static final int REGIONS = 10;
  static volatile Object KEEP; // keeps the buffers reachable while measuring

  static byte[] region(long i) { return Bytes.toBytes(String.format("%032x", i % REGIONS)); }

  static WAL.Entry entry(long seq, int vs) {
    byte[] val = new byte[vs];
    ThreadLocalRandom.current().nextBytes(val);
    WALEdit edit = new WALEdit();
    edit.add(new KeyValue(Bytes.toBytes(String.format("%026d", seq)), FAM, QUAL, seq,
      KeyValue.Type.Put, val));
    return new WAL.Entry(
      new WALKeyImpl(region(seq), TN, seq, seq, HConstants.DEFAULT_CLUSTER_ID), edit);
  }

  static long incrOf(int vs) {
    return new EntryBuffers.RegionEntryBuffer(TN, region(0)).appendEntry(entry(0, vs));
  }

  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  /** returns {appended, totalBuffered, heapDelta, blocked?1:0} */
  static long[] fill(long cap, int vs, long maxEntries) throws Exception {
    PipelineController c = new PipelineController();
    EntryBuffers eb = new EntryBuffers(c, cap);
    KEEP = eb;
    long base = usedAfterGc();
    AtomicLong appended = new AtomicLong();
    AtomicReference<Throwable> err = new AtomicReference<>();
    Thread p = new Thread(() -> {
      try {
        for (long s = 1; s <= maxEntries; s++) { eb.appendEntry(entry(s, vs)); appended.incrementAndGet(); }
      } catch (InterruptedException ie) { /* released by test */ }
      catch (Throwable t) { err.set(t); }
    }, "producer");
    p.setDaemon(true);
    p.start();
    long last = -1; int stable = 0;
    while (p.isAlive() && stable < 5) {
      Thread.sleep(200);
      long a = appended.get();
      stable = (a == last && p.getState() == Thread.State.TIMED_WAITING) ? stable + 1 : 0;
      last = a;
    }
    long tb;
    synchronized (c.dataAvailable) { tb = eb.totalBuffered; }
    long used = usedAfterGc();
    boolean blocked = p.isAlive();
    p.interrupt(); p.join(10000);
    KEEP = null;
    assertNull(err.get());
    return new long[] { appended.get(), tb, used - base, blocked ? 1 : 0 };
  }

  @Test
  public void capBoundsOperandAndHeap() throws Exception {
    long[] caps = { 64L << 10, 1L << 20, 16L << 20, 128L << 20 };
    for (int vs : new int[] { 10, 1000 }) {
      long incr = incrOf(vs);
      for (long cap : caps) {
        long[] r = fill(cap, vs, 4 * (cap / incr) + 100);
        System.out.printf("RESULT vs=%d cap=%d incr=%d appended=%d totalBuffered=%d heapDelta=%d k=%.3f blocked=%d%n",
          vs, cap, incr, r[0], r[1], r[2], (double) r[2] / r[1], r[3]);
        assertEquals(1, r[3], "producer must block");
        assertEquals(cap / incr, r[0]);
        assertTrue(r[1] > cap && r[1] <= cap + incr);
      }
      long n = 2 * ((128L << 20) / incr); // positive control: no effective cap
      long[] pc = fill(Long.MAX_VALUE, vs, n);
      System.out.printf("CONTROL vs=%d n=%d totalBuffered=%d heapDelta=%d k=%.3f blocked=%d%n",
        vs, pc[0], pc[1], pc[2], (double) pc[2] / pc[1], pc[3]);
      assertEquals(0, pc[3]);
      assertEquals(n, pc[0]);
    }
  }
}
```

2. Add `testBufferCapOperand` to the copy's `TestWALSplit.java`. Clone `doTestThreading` (`TestWALSplit.java:1065-1151`) into a helper `long maxBuffered(long cap, int n, int vs, int slowMs)` with these changes:
   - set `localConf.setLong("hbase.regionserver.hlog.splitlog.buffersize", cap)`;
   - use 10 regions `r0..r9` (`makeRegionDirs`);
   - the mock reader returns `createTestEntry(TABLE_NAME, region, Bytes.toBytes(index), FAMILY, QUALIFIER, new byte[vs], index)` with a fresh value array per entry;
   - the mock writer's `append` only sleeps `slowMs`, with the order assertion removed;
   - before `logSplitter.splitWAL(...)`, start a daemon sampler thread:
     ```java
     Field f = WALSplitter.class.getDeclaredField("entryBuffers");
     f.setAccessible(true);
     // then loop until stopped:
     EntryBuffers eb = (EntryBuffers) f.get(logSplitter);
     if (eb != null) max = Math.max(max, eb.totalBuffered);
     Thread.sleep(1);
     ```
   - after `splitWAL` returns, stop the sampler, assert that `getOutputCounts()` sums to n, and return max.

   The test method calls the helper for cap ∈ {1 MiB, 8 MiB, 1 GiB} with n=40 000, vs=1000, slowMs=1, and prints `RESULT2 sink=<bounded|default> cap=.. max=.. incr=..`. Get the sink name from `logSplitter.outputSink.getClass().getSimpleName()`.
3. Run:
   - `cd $WORK/hbase-src && mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -Dtest=TestEntryBuffersCap -Dsurefire.failIfNoSpecifiedTests=false`
   - then `-Dtest='TestWALSplit#testBufferCapOperand'`
   - then `-Dtest='TestWALSplitBoundedLogWriterCreation#testBufferCapOperand'`, which reuses the inherited method with the bounded sink.
4. Collect: `grep -h 'RESULT\|CONTROL' hbase-server/target/surefire-reports/*-output.txt`.

**B2f. Predictions.**
- U1, for every (vs, cap): the producer blocks; `appended` = ⌊cap/incr⌋ exactly; cap < `totalBuffered` ≤ cap + incr.
  - For vs=1000 that is ⌊cap/≈1.1 KB⌋: about 59 at 64 KiB, about 950 at 1 MiB, and about 121 k at 128 MiB.
- U1 heap:
  - heapDelta at 128 MiB ≈ 8 × heapDelta at 16 MiB (±15 %);
  - k (128 MiB) ∈ [1.1, 1.4] for vs=1000 and ∈ [1.8, 4] for vs=10, because the uncounted `WALKeyImpl`/`Entry` overhead dominates tiny cells;
  - k at 16 MiB is within ±20 % of k at 128 MiB.
- U1 control (cap = Long.MAX_VALUE, 2× the 128 MiB entry count): never blocks; heapDelta ≈ 2 × heapDelta(128 MiB) (±15 %).
- U2, both sinks, cap 1 MiB and 8 MiB: max sampled `totalBuffered` ≤ cap + incr, and ≥ 0.85·cap. For the bounded sink it is ≥ cap, because the bounded writers take nothing below cap. The split finishes with all 40 000 edits counted.
- U2 control (cap 1 GiB):
  - bounded sink: max ≈ the full 40 000·incr ≈ 44 MB, since nothing drains before close;
  - default sink: max ≥ 30 MB, since the writers drain only about 3 entries/ms while the reader finishes within a few seconds.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Producer blocks with `appended`=⌊cap/incr⌋ and `totalBuffered` ∈ (cap, cap+incr] for every cap | The check works as traced: the accounted buffer is capped, with an overshoot of one entry |
| `totalBuffered` > cap + incr, or the producer never blocks with finite cap | Claim wrong (the check does not bind) |
| heapDelta scales ~linearly with cap and k is stable per vs | Real heap follows the cap through a constant factor (claim confirmed) |
| heapDelta flat across caps while the control's heapDelta is large | The cap binds only the accounting, not the heap (claim wrong) |
| k ≫ 4 for vs=1000, or k varies strongly with cap | The estimate is badly wrong. Report the cap as binding only the estimate, and flag it |
| U2 max ≤ cap+incr and the control max ≫ cap | The pipeline obeys the cap, and the workload can exceed it when unconstrained (confirmed) |
| U2 control max ≈ the capped max | The workload never pushed past the cap, so the test is not informative (not confirmed); increase n or slowMs |
| U2 split hangs | Possible deadlock from the cap; record it as a finding (not expected: writers always drain) |

**B2h. Controls.**
- The Long.MAX_VALUE / 1 GiB runs show that the same workload produces more buffered heap without the cap.
- GC noise: there is a baseline before each fill, 3× `System.gc()`, and k is computed only at ≥ 16 MiB.
- `KEEP` and the blocked producer keep the buffers reachable, so heapDelta is not lost to GC.
- Fixed-size entries make `incr` constant, so the exact count `appended` = ⌊cap/incr⌋ is a sharp test of the check's arithmetic.
- Running U2 for both sink classes covers `EntryBuffers` and `BoundedEntryBuffers`, which share line 83.

### B3. Cluster tier

**B3a. Environment and build.**
- Host and storage: one Linux host with at least 12 GB free RAM and at least 15 GB free local disk at `$RUN` (for example `RUN=/mydata/s4-o112`; check with `df -h $RUN`).
- Build from the private copy:
  - `mvn clean install -DskipTests -Dhadoop.profile=3.0`
  - `mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C $RUN`, giving `HB=$RUN/hbase-2.6.7`.
- Daemons, pseudo-distributed on the local filesystem:
  - one HBase-managed ZooKeeper;
  - one HMaster;
  - two RegionServers through `bin/local-regionservers.sh` offsets 1 and 2 (ports 16021/16031 and 16022/16032). RS1 holds the data and is killed; RS2 is the split worker under measurement.
  - Do not use `start-hbase.sh`, which would start a third RS from `conf/regionservers`.
- `$HB/conf/hbase-env.sh`:
  ```
  export JAVA_HOME=<jdk8 or 11>
  export HBASE_HEAPSIZE=4G
  export HBASE_MASTER_OPTS="-Xmx1g"
  export HBASE_ZOOKEEPER_OPTS="-Xmx512m"
  export HBASE_LOG_DIR=$RUN/logs
  export HBASE_PID_DIR=$RUN/pids
  export HBASE_MANAGES_ZK=true
  ```
  `local-regionservers.sh` clears `HBASE_REGIONSERVER_OPTS`, so the RS heap comes from `HBASE_HEAPSIZE`. Total ≈ 9.5 GB.
- `$HB/conf/hbase-site.xml`:

  | Key | Value | Why |
  |---|---|---|
  | `hbase.cluster.distributed` | `true` | |
  | `hbase.rootdir` | `file://$RUN/hbase` | |
  | `hbase.tmp.dir` | `$RUN/tmp` | |
  | `hbase.zookeeper.property.dataDir` | `$RUN/zk` | |
  | `fs.file.impl` | `org.apache.hadoop.fs.RawLocalFileSystem` | No `.crc` side files, and hflush reaches the OS, so a `kill -9` leaves a readable WAL |
  | `hbase.unsafe.stream.capability.enforce` | `false` | |
  | `hbase.wal.provider` | `filesystem` | |
  | `hbase.regionserver.hlog.blocksize` | `2147483648` | Together with the next key, one WAL file holds the whole load |
  | `hbase.regionserver.logroll.multiplier` | `0.95` | |
  | `hbase.hregion.memstore.flush.size` | `1073741824` | No flush, so no edits are skipped at split (`WALSplitter.java:363`) |
  | `hbase.regionserver.global.memstore.size` | `0.5` | |
  | `hbase.regionserver.optionalcacheflushinterval` | `0` | |
  | `zookeeper.session.timeout` | `20000` | |
  | `hbase.regionserver.wal.max.splitters` | `1` | One split at a time, so peak = 1 × cap |
  | `hbase.split.writer.creation.bounded` | `true` | Main arm; the buffer deterministically fills to the cap, `BoundedEntryBuffers.java:37-42` |
  | `hbase.regionserver.hlog.splitlog.buffersize` | knob | |

- `$HB/conf/log4j2.properties`: append
  ```
  logger.entrybuffers.name = org.apache.hadoop.hbase.wal.EntryBuffers
  logger.entrybuffers.level = DEBUG
  ```
  This logs the operand at line 84.
- If the split fails on the local filesystem (checksum or EOF errors on the WAL tail), fall back to a single-node HDFS from Hadoop 3.4 with its data on `$RUN/dfs` and `hbase.rootdir=hdfs://localhost:8020/hbase`. Everything else stays the same.

**B3b. Knobs.**
- `hbase.regionserver.hlog.splitlog.buffersize`:
  - 33554432 (32 MiB);
  - 134217728 (128 MiB, the default);
  - 536870912 (512 MiB);
  - positive control 2147483648 (2 GiB, above the WAL's accounted size).
- Set it in `hbase-site.xml` before the daemons start. Every run starts from an empty `$RUN/{hbase,zk,tmp,logs,pids}`, so the change takes a fresh start. Only RS2 reads it.
- Secondary arm: the default sink (`hbase.split.writer.creation.bounded=false`) at 32 MiB.
- Optional control: `hbase.regionserver.wal.max.splitters=2`, with `hbase.regionserver.logroll.multiplier=0.25`, which makes about 4 WAL files.

**B3c. Workload.**
- Load: `$HB/bin/hbase pe --nomapred --presplit=20 --rows=800000 --valueSize=1000 --autoFlush=false --table=SplitBuf randomWrite 1`. This writes 800 000 single-cell puts of 1000 B through the client API to RS1 only, because RS2 is not yet started.
- Arithmetic:
  - one cell ≈ 4+4+44+1000 = 1052 B serialized, and `heapSize` ≈ 32 + align(16+1052) = 1104 B;
  - 800 000 cells give an accounted total ≈ 883 MB (≈ 842 MiB), with a WAL file of about 850 MB;
  - that is more than every tested cap except the 2 GiB control;
  - RS1 memstore ≈ 1 GB < 0.5 × 4 GB × 0.95, so nothing flushes.
- Entries: with `autoFlush=false`, the client's 2 MB write buffer is grouped per region into multi-put mini-batches. Each WAL entry is one mini-batch of about 100 cells (≈ 110 KB), so the per-entry overshoot and the uncounted per-entry overhead are small (k ≈ 1.0–1.15).
- Trigger: `kill -9` RS1. The master runs a ServerCrashProcedure, and RS2 splits RS1's meta WAL and then its one data WAL.
- Duration: load about 3–8 min; split about 0.5–3 min (longer with histogram sampling).

**B3d. Observables and instruments.**
- Operand: the RS2 log lines `Used N bytes of buffered edits, waiting for IO threads`. N is `totalBuffered` at line 84.
  - `grep -o 'Used [0-9]* bytes' $RUN/logs/hbase-*-2-regionserver-*.log | awk '{print $2}' | sort -n | tail -1` gives the maximum.
  - The count of such lines is the number of blocking episodes.
- Actual resource: RS2 live heap.
  - Every 1 s during the split window: `jcmd $PID2 GC.class_histogram > $RUN/obs/h.$(date +%s.%N)`. This forces a full GC, so it measures live objects.
  - Read the `Total` line (bytes) and the rows for `org.apache.hadoop.hbase.wal.WAL$Entry`, `org.apache.hadoop.hbase.wal.WALKeyImpl`, `org.apache.hadoop.hbase.KeyValue` and `[B`.
  - Δheap = Total(sample) − Total(baseline taken just before the kill).
  - Also sample `grep VmRSS /proc/$PID2/status`, for context only.
- Split window: from the RS2 log line `Splitting .*<RS1 server name>.*` for the non-meta WAL to the matching `Processed <n> edits across <r> Regions`. Only samples inside that window count; afterwards region opens replay edits into memstore.
- Correctness: the `Processed` line's edit count, and a row count before the kill and after recovery.
- What cannot be observed directly: the heap of buffered edits on their own. `[B` mixes with other byte arrays; Δ of the histogram total against the baseline and the `WAL$Entry`/`KeyValue` instance counts are the proxies.

**B3e. Procedure.** For each knob value (32 MiB, 128 MiB, 512 MiB, 2 GiB; then the default-sink arm at 32 MiB):

1. Clean and configure: `rm -rf $RUN/{hbase,zk,tmp,logs,pids,obs}; mkdir -p $RUN/{logs,pids,obs}`. Set the knob in `hbase-site.xml`.
2. Start ZooKeeper, the master and RS1:
   ```
   $HB/bin/hbase-daemon.sh start zookeeper
   $HB/bin/hbase-daemon.sh start master
   $HB/bin/local-regionservers.sh start 1
   ```
   Wait until `echo "status" | $HB/bin/hbase shell -n` shows 1 server.
3. Turn the balancer off: `echo "balance_switch false" | $HB/bin/hbase shell -n`.
4. Load (B3c). Check that `ls -l $RUN/hbase/WALs/*,16021,*/` shows one non-meta WAL ≥ 800 MB and that there are no store files: `find $RUN/hbase/data/default/SplitBuf -path '*/info0/*' -type f | wc -l` should be 0.
5. Record the pre-kill row count: `echo "count 'SplitBuf', INTERVAL => 200000, CACHE => 10000" | $HB/bin/hbase shell -n` (about 500 k distinct rows expected).
6. Start RS2: `$HB/bin/local-regionservers.sh start 2`. Wait for 2 servers. Then `PID2=$(cat $RUN/pids/hbase-$USER-2-regionserver.pid)` and `jcmd $PID2 GC.class_histogram > $RUN/obs/h.base`.
7. Start the sampler: `while true; do jcmd $PID2 GC.class_histogram > $RUN/obs/h.$(date +%s.%N); grep VmRSS /proc/$PID2/status >> $RUN/obs/rss.txt; sleep 1; done &`, and record its PID.
8. `kill -9 $(cat $RUN/pids/hbase-$USER-1-regionserver.pid)`, and note the time.
9. Wait for the non-meta `Processed .* edits across` line in RS2's log, plus 10 s, then stop the sampler. Wait until all 20 regions are open on RS2 (`echo "status 'simple'" | hbase shell -n`).
10. Recount rows as in step 5; the count must match.
11. Extract from the samples inside the window:
    - max N from the `Used N bytes` lines;
    - peak Δheap;
    - peak `WAL$Entry` and `KeyValue` counts.
12. Stop everything:
    ```
    $HB/bin/local-regionservers.sh stop 2
    $HB/bin/hbase-daemon.sh stop master
    $HB/bin/hbase-daemon.sh stop zookeeper
    ```
    Then confirm with `jps` that no `HRegionServer`/`HMaster`/`HQuorumPeer` is left; `kill` any leftover by PID from `$RUN/pids`.

**B3f. Predictions.** All are for the bounded sink with max.splitters=1; k ≈ 1.0–1.15 here (see B3c).

| buffersize | max logged N | peak Δheap in split window | "Used … waiting" lines |
|---|---|---|---|
| 32 MiB | ∈ [33.5 MB, 33.5 MB + one entry (≤ 2.2 MB)] | 35–80 MB | many (hundreds or more) |
| 128 MiB | ∈ [134.2 MB, 134.2 MB + ≤ 2.2 MB] | 135–190 MB | many |
| 512 MiB | ∈ [536.9 MB, 536.9 MB + ≤ 2.2 MB] | 540–660 MB | present |
| 2 GiB (control) | no lines (never > cap) | ≈ whole WAL: 880–1050 MB | none |

- Relations: peak Δheap(512 MiB) − peak Δheap(32 MiB) ≈ 480 MiB × k ≈ 500–580 MB, and Δheap increases monotonically with the cap.
- Default-sink arm at 32 MiB:
  - if any `Used` lines appear, their max ∈ [33.5 MB, +2.2 MB] and peak Δheap ≤ 80 MB;
  - if none appear, the writers kept up and the cap was never reached, which is not informative.
- Optional max.splitters=2 control: peak Δheap at about 2× the single-split value for the same cap.
- What would refute the claim:
  - a logged N above cap + one entry;
  - Δheap at 32 MiB close to the 2 GiB control's;
  - Δheap not rising with the cap.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Max N ∈ [cap, cap + entry] and peak Δheap ≈ k·cap for all three caps; the control is ≈ the whole WAL | Claim confirmed: the key caps the split buffer's heap |
| Max N > cap + one entry | Claim wrong (the check is bypassed or the accounting is inconsistent) |
| Peak Δheap similar for 32 MiB and 512 MiB and ≈ the control | Claim wrong: heap does not follow the key |
| Δheap follows the cap but k ≫ 1.3 | The cap binds the estimate; real heap is underestimated (partial confirmation; report k) |
| The control's Δheap is not much above the 512 MiB run | Workload too small or the WAL was flushed and skipped; not confirmed. Check `skipped=` in the `Processed` line and the WAL size |
| No `Used` lines at a cap below the WAL size with the bounded sink | Not expected; check that the key was read (fresh start) and the sink class in the log |
| Row count after recovery ≠ before | Split correctness problem; record it, and the run is invalid for the memory claim |

**B3h. Controls.**
- The 2 GiB run is the positive control: the same WAL and workload with an unbinding cap, which shows the workload moves heap.
- The baseline histogram on RS2 just before the kill removes RS2's idle heap.
- Samples are limited to the split window, which excludes memstore replay.
- `max.splitters=1` removes concurrency.
- `flush.size` 1 GiB and `optionalcacheflushinterval=0` ensure no edits are skipped (check `skipped=0` in the `Processed` line).
- The bounded sink makes reaching the cap independent of writer speed. The default-sink arm shows the same check on the default path.
- The row count before and after shows that the cap did not drop data.

**B4. Risks and cleanup.**
- Disk:
  - unit tier: Maven build ≈ 10 GB in `$WORK`;
  - cluster tier: per run ≈ 0.85 GB WAL + ≈ 0.85 GB recovered.edits + ≈ 0.6 GB HFiles after replay, plus logs (DEBUG lines for EntryBuffers only). Delete `$RUN/{hbase,zk,tmp,logs,obs}` between runs.
  - All paths are on local disk under `$WORK`/`$RUN`; none are on shared storage, and nothing is written in `~/hbase-2.6.7`.
- Memory: master 1 GB + ZooKeeper 0.5 GB + 2 × 4 GB RS ≈ 9.5 GB. `jcmd GC.class_histogram` causes a full GC each second on RS2, which stretches the split but is harmless.
- Ports: 2181, 16000/16010, 16021/16031, 16022/16032. Check that they are free first (`ss -ltn`).
- Leftovers:
  - after each run, stop RS2, the master and ZooKeeper (B3e step 12);
  - RS1 is already dead from `kill -9`; check that its PID is gone;
  - kill the sampler loop;
  - run `jps` and expect no HBase processes;
  - unit-tier forks end with Maven, but `jps` should show no `surefirebooter` afterwards.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/EntryBuffers.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedEntryBuffers.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALSplitter.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/OutputSink.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/RecoveredEditsOutputSink.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/BoundedRecoveredEditsOutputSink.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/AbstractRecoveredEditsOutputSink.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALEdit.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALKeyImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WAL.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALCellCodec.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SplitLogWorker.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/SplitWALCallable.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/SplitWALManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/RegionReplicaReplicationEndpoint.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/util/ServerRegionReplicaUtil.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/KeyValue.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/util/ClassSize.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodec.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodecWithTags.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALSplit.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALSplitBoundedLogWriterCreation.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestWALMethods.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/wal/TestOutputSinkWriter.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- bin/local-regionservers.sh
- conf/hbase-env.sh, conf/log4j2.properties
- pom.xml (surefire settings)

## D. Stage-4 feedback

none yet
