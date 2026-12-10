# replication.total.buffer.quota — verification solution  <!-- file: cases/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | given: [`ReplicationSourceManager.java:224`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L224) (the assignment `this.totalBufferLimit = conf.getLong(...)` in the constructor; not an if statement). Main enforcement point used for naming: the if in `checkBufferQuota`, [`ReplicationSourceManager.java:1027`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L1027) `if (totalBufferUsed.get() > totalBufferLimit)`, together with its companion comparison in `acquireBufferQuota`, [`ReplicationSourceManager.java:995`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L995) |
| Pinned source | `rel/2.6.7` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`: the quota bounds the estimated heap of WAL entries that all replication sources of a RegionServer have read but not yet shipped; readers stop starting new batches once the shared counter exceeds it, so held usage plateaus at `L` plus at most one WAL entry per reader thread. |
| Ground | — |

> Naming: `[constraint]` = `replication.total.buffer.quota` (the key string declared in `HConstants`);
> `[function]` = `checkBufferQuota` (the given line is in the constructor and holds no if; the if that
> gates reading is in `checkBufferQuota`); `[operand]` = `totalBufferLimit`.

## A. Constraint trace

**A1. The constraint.**
- Name: `replication.total.buffer.quota`. Kind: configuration key.
- Declared: [`HConstants.java:1028`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1028)
  `REPLICATION_SOURCE_TOTAL_BUFFER_KEY = "replication.total.buffer.quota"`; default constant
  `REPLICATION_SOURCE_TOTAL_BUFFER_DFAULT = 256 * 1024 * 1024` at `HConstants.java:1030`. Javadoc
  (`HConstants.java:1023-1027`): "Max total size of buffered entries in all replication peers. It will
  prevent server getting OOM if there are many peers."
- `hbase-default.xml`: **no entry** (grep finds none), so the Java default 268,435,456 bytes (256 MiB)
  is what applies unless `hbase-site.xml` sets it.
- Unit: bytes (of estimated heap, see A2). Read as a `long` (`conf.getLong`).
- Read once, in the `ReplicationSourceManager` constructor
  ([`ReplicationSourceManager.java:224-225`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L224-L225))
  into the `final long totalBufferLimit` (`:167`). The manager is built once per RegionServer by
  `Replication.java:131`. `Replication.onConfigurationChange` (`Replication.java:273-275`) only swaps
  its own `conf` field; nothing re-reads the key, so **a change needs a RegionServer restart**
  (`update_config` does not apply it).
- Set in: the RegionServer's `hbase-site.xml` (used in both tiers here; in the unit tier, on the
  `Configuration` object handed to the manager). Per-peer configuration does not affect it: the
  peer-config overlay is applied only to the source's merged conf in `createSource`
  (`ReplicationSourceManager.java:321-331`), not to the manager.
- Process: HRegionServer (the replication source side, `ReplicationSourceManager`). The HMaster does
  not read it.
- Related knobs that shape how much each reader holds (named here, not the constraint):
  `replication.source.size.capacity` (per-batch heap cap, default 64 MiB,
  `ReplicationSourceWALReader.java:100-101`), `replication.source.nb.capacity` (per-batch entry
  count, default 25000, `:102`), `replication.source.nb.batches` (reader→shipper queue capacity,
  default 1, `:105`, `:110`).

**A2. What it caps.**
RegionServer **heap**: the WAL entries (`WAL.Entry` = `WALKeyImpl` + `WALEdit` with its cells)
that replication WAL-reader threads have read from WAL files and that are held in
`WALEntryBatch` objects until the shipper has successfully replicated them. The compared quantity
is `totalBufferUsed` (`AtomicLong`, `ReplicationSourceManager.java:165`), shared by **all**
replication sources on the RS (normal per-peer sources, recovered sources, the catalog source),
i.e. by all reader threads (one per source per WAL group). Each entry contributes
`WALEntryBatch.getEntrySizeExcludeBulkLoad(entry) = edit.heapSize() + key.estimatedSerializedSizeOf()`
(`WALEntryBatch.java:179-183`; `WALEdit.heapSize()` = `ClassSize.ARRAYLIST` + Σ `cell.heapSize()`,
`WALEdit.java:288-294`). It is an estimate of heap, not a measured size; bulk-loaded HFile bytes are
excluded from it (they are on the filesystem, not in heap).

**A3. Mechanism.**
1. The RS constructs `ReplicationSourceManager`; `totalBufferLimit = L` (`:224`).
2. Each `ReplicationSourceWALReader` thread loops (`ReplicationSourceWALReader.java:136-208`).
   Before starting a new batch it calls `checkBufferQuota()` (`:149`, `:277-284`), which calls the
   manager's check, the **if** at
   [`ReplicationSourceManager.java:1027`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L1027):
   `if (totalBufferUsed.get() > totalBufferLimit)` → logs WARN
   `peer=..., can't read more edits from WAL as buffer usage {}B exceeds limit {}B` (`:1028-1029`) and
   returns false; the reader sleeps `replication.source.sleepforretries` (default 1000 ms, `:107`,
   `:280`) and `continue`s — it reads nothing new. Otherwise (used ≤ L) it creates a batch and reads.
3. For every entry added to a batch, `addEntryToBatch` (`ReplicationSourceWALReader.java:211-228`)
   calls `acquireWALEntryBufferQuota` (`:223` → `ReplicationSourceManager.java:965-968`) which adds the
   entry's size to the batch's `usedBufferSize` and to `totalBufferUsed` (`:990-996`, `:1009-1017`,
   also publishing metric `source.walReaderEditsBufferUsage`), and returns
   [`newBufferUsed >= totalBufferLimit`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java#L995).
   If true, the batch is closed (`ReplicationSourceWALReader.java:226`), put on the queue (`:183`),
   and the next loop iteration hits the check of step 2.
4. Release: after the shipper's `replicate()` succeeds, `source.postShipEdits(entries,
   entryBatch.getUsedBufferSize())` (`ReplicationSourceShipper.java:198`) →
   `manager.releaseBufferQuota(batchSize)` (`ReplicationSource.java:807`). If the batch could not be
   queued (exception), the reader releases it (`ReplicationSourceWALReader.java:186-192`). On source
   termination, batches still in the queue are released by `clearWALEntryBatch`
   (`ReplicationSourceShipper.java:341-372`).
5. While the peer cannot take edits (no sinks, RPC failures), the shipper keeps the batch and
   retries (`ReplicationSourceShipper.java:157-219`; with no sinks
   `HBaseInterClusterReplicationEndpoint.connectToPeers` loops, `:214-228`, or `replicate` returns
   false, `:516-528`), so the quota is not released — this is the case the quota exists for.

Per reader, held batches without the quota are bounded only structurally: one batch in the shipper,
`nb.batches` (=1) in the queue, one being built / blocked on `put` → ≈ 3 × `size.capacity`
(3 × 64 MiB = 192 MiB per peer per WAL group by default). With P peers that grows as 192·P MiB; the
quota bounds the sum.

Overshoot / bypass:
- Overshoot: a reader that passed the check (used ≤ L) keeps adding until its own add crosses L; with
  R reader threads in flight, the total can end at most at **L + R·s_max** (s_max = largest entry's
  size), since each reader adds at most one entry after the crossing. One WAL entry can be large (a
  client multi-put mini-batch is one WAL entry), so overshoot is bounded per reader but not by `L`.
- `>` in the check vs `>=` in acquire: at exactly `used == L` one more batch may start (negligible).
- Under-count, not over-use: if `clearWALEntryBatch` times out (`ReplicationSourceShipper.java:345-349`)
  the counter is not decremented (counter higher than real usage → readers starve, memory lower).
- Not accounted: see A4. The accounting is an estimate (`heapSize()`), so real retained heap can
  differ by object overhead.

**A4. Other consumers.**
Outside this counter, on the same RS heap: memstores (`hbase.regionserver.global.memstore.size`),
block cache, RPC call queues / request buffers, the `WALEntryStream` reader buffers and decoders
(per reader), the replication endpoint's per-sink copies when it builds batches and RPC cell blocks
(`HBaseInterClusterReplicationEndpoint.java:530` onward), the replication **sink** side
(`ReplicationSink` applying edits received from other clusters), and HFile-refs bookkeeping.
On disk, WAL files that replication has not finished are kept (`WALs/`, `oldWALs/`) and grow
without bound while a peer is stuck — not controlled by this key.

**A5. Evidence beyond the source.**
- HBASE-17314 "Limit total buffered size for all replication sources"
  (https://issues.apache.org/jira/browse/HBASE-17314), release note in the tree
  (`RELEASENOTES.md:7724-7726`): adds `replication.total.buffer.quota` "to limit total size of
  buffered entries in all replication peers. It will prevent server getting OOM if there are many
  peers. Default value is 256MB."
- Tests in the tree: `TestGlobalReplicationThrottler` (quota 200 B, 3 peers; asserts used ≤
  quota·(peers+1), i.e. allows one entry of overshoot per reader); `TestBasicWALEntryStream`
  (`:803-839`) asserts `totalBufferUsed` equals the sum of `getEntrySizeExcludeBulkLoad` of the
  batch's entries.

## B. Verification solution

**B1. Claim under test.** On a RegionServer whose replication peers cannot take edits, the shared
counter `totalBufferUsed` (metric `source.walReaderEditsBufferUsage`) and the heap retained by
buffered WAL entries stop growing at `L = replication.total.buffer.quota` plus at most one WAL entry
per reader thread (`L ≤ plateau ≤ L + R·s_max`), whatever the WAL backlog; when `L` is above the
structural per-reader bound, the plateau is set by that bound instead and does not depend on `L`.

### B2. Unit tier

**B2a. Environment and build.**
- Linux host, JDK 8, Maven ≥ 3.5. Copy the tree first:
  `mkdir -p /mydata/hbase-s4 && rsync -a ~/hbase-2.6.7/ /mydata/hbase-s4/src/` (never build in the
  shared copy).
- Add one test file:
  `/mydata/hbase-s4/src/hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestTotalBufferQuotaCap.java`
  (code in B2e). It is in the same package so it can use package-private members
  (`acquire/releaseWALEntryBatchBufferQuota`, `WALEntryBatch`), and it extends the existing
  `WALEntryStreamTestBase` (MiniDFSCluster with 3 DataNodes in the test JVM; `log`, `logQueue`,
  `info`, `tableName`, `family`, `qualifier`, `scopes`, `mvcc`, `fs` come from there,
  `WALEntryStreamTestBase.java:54-188`).
- Build: `cd /mydata/hbase-s4/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`
- Run: `mvn -pl hbase-server test -Dtest=TestTotalBufferQuotaCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`
  (default surefire heap is 2200m, `pom.xml:728`; 3g leaves room). The tree's tests use JUnit 5
  (`@Tag`, `@BeforeAll`), so the new test does too.

> **A1 (2026-12-10, stage-4 audit; runbook only, B2f unchanged).** Run on node `pc75` under
> `R=/mydata/jingsong-s4-hbase/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit-run1`: the source is copied
> with `copy-source.sh pc75:$R/src` (not `rsync ~/hbase-2.6.7`); **no `mvn install`** (all 2.6.7 modules are already in
> the node's `~/.m2` from the base build; installing from a case copy is not allowed). The test file is copied from
> `harness/TestTotalBufferQuotaCap.java`, and each repetition runs from `harness/run-unit.sh run <rep>`:
> `mvn -B -pl hbase-server test -Dtest=TestTotalBufferQuotaCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false`. Surefire counts (Tests run / Failures / Errors) are read, not Maven's exit
> code. Steps 4–5: the `RESULT` lines and the WARN lines (`grep -o "peer=<label>-p<k>, can't read more edits ..."`) are
> extracted from each repetition's `-output.txt` and checked by `harness/check-unit.py` (bands in A3); three repetitions.

**B2b. Knobs.** All set on the `Configuration` passed to the manager and readers:
- `replication.total.buffer.quota` = `L` ∈ {1 MiB = 1,048,576; 4 MiB = 4,194,304; 16 MiB =
  16,777,216} (all below the structural bound, so the quota should bind), and control
  `L = 1 GiB` (above the structural bound; the quota must not bind).
- Fixed: `R = 3` reader threads (3 mocked sources sharing one manager, as 3 peers would);
  `replication.source.size.capacity = 4 MiB` (structural bound with no shipper:
  2 batches × 4 MiB per reader → ≈ 24 MiB for 3 readers);
  `replication.source.nb.capacity = 1,000,000` (count never binds);
  `replication.source.nb.batches = 1`; `replication.source.sleepforretries = 10` ms.
- Overshoot variant: entry size `s ≈ 2 MiB` (value 2,097,152 B) with `L = 1 MiB`.

**B2c. Workload.** One WAL written in the test with `N` entries, each one `KeyValue` with a value of
`V` bytes, then rolled (closed). Each of the 3 readers gets its own log queue with the same WAL
paths, so each reader has the whole backlog available. No shipper is started: nothing is ever
released, which models a peer that accepts nothing.
- Normal: `V = 8192`, `N = 3000` → `s ≈ 8.3 KB` (value + KeyValue overhead + key; measured exactly in
  the test), backlog per reader ≈ 25 MB > structural 8 MiB per reader, so every `L` above is
  reachable: e.g. `L = 16 MiB` needs ≈ 2,000 entries in total across readers, 3 readers can hold
  ≈ 3,000 (24 MiB) without the quota.
- Overshoot: `V = 2,097,152`, `N = 40` (≈ 80 MB WAL).

**B2d. Observables and instruments.**
- `mgr.getTotalBufferUsed()` sampled every 20 ms from the test thread: max, and the plateau (value
  after it has not changed for 3 s; timeout 20 s).
- After stopping readers: number of batches/entries drained from each reader's queue, Σ
  `batch.getUsedBufferSize()` (must equal the plateau: accounting consistency), min/max per-entry
  size via `WALEntryBatch.getEntrySizeExcludeBulkLoad`.
- Release cycle: release one batch of reader 0 (as a shipper would), observe the counter drop and
  climb back.
- All printed as one `RESULT ...` line per case to
  `hbase-server/target/surefire-reports/org.apache.hadoop.hbase.replication.regionserver.TestTotalBufferQuotaCap-output.txt`.
- Not observed: real heap (cluster tier does that).

**B2e. Procedure.**
1. Copy tree and build (B2a).
2. Create the test file:

```java
package org.apache.hadoop.hbase.replication.regionserver;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.PriorityBlockingQueue;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.Server;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.ReplicationTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.EnvironmentEdgeManager;
import org.apache.hadoop.hbase.wal.AbstractFSWALProvider;
import org.apache.hadoop.hbase.wal.FSHLogProvider;
import org.apache.hadoop.hbase.wal.WAL;
import org.apache.hadoop.hbase.wal.WALEdit;
import org.apache.hadoop.hbase.wal.WALFactory;
import org.apache.hadoop.hbase.wal.WALKeyImpl;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(ReplicationTests.TAG)
@Tag(MediumTests.TAG)
public class TestTotalBufferQuotaCap extends WALEntryStreamTestBase {
  private static final int R = 3;

  @BeforeAll
  public static void setUpBeforeClass() throws Exception {
    TEST_UTIL.getConfiguration().setClass(WALFactory.WAL_PROVIDER, FSHLogProvider.class,
      AbstractFSWALProvider.class);
    startCluster();
  }

  @BeforeEach
  public void setUpWal() throws Exception {
    CONF.setBoolean(HConstants.ENABLE_WAL_COMPRESSION, false);
    initWAL();
  }

  private List<Path> writeWal(int n, int valueSize) throws Exception {
    byte[] value = new byte[valueSize];
    long txid = 0;
    for (int i = 0; i < n; i++) {
      WALEdit edit = new WALEdit();
      edit.add(new KeyValue(Bytes.toBytes(i), family, qualifier,
        EnvironmentEdgeManager.currentTime(), value));
      txid = log.appendData(info, new WALKeyImpl(info.getEncodedNameAsBytes(), tableName,
        EnvironmentEdgeManager.currentTime(), mvcc, scopes), edit);
      if (i % 50 == 49) {
        log.sync(txid);
      }
    }
    log.sync(txid);
    log.rollWriter();
    PriorityBlockingQueue<Path> q = logQueue.getQueue(fakeWalGroupId);
    List<Path> paths = new ArrayList<>(q);
    paths.sort((Comparator<? super Path>) q.comparator());
    return paths;
  }

  private ReplicationSourceWALReader startReader(ReplicationSourceManager mgr, Configuration c,
    List<Path> paths, int k) {
    ReplicationSource src = mock(ReplicationSource.class);
    when(src.getSourceManager()).thenReturn(mgr);
    when(src.getSourceMetrics()).thenReturn(new MetricsSource("cap" + k));
    when(src.getWALFileLengthProvider()).thenReturn(log);
    when(src.getServer()).thenReturn(mock(Server.class));
    when(src.isRecovered()).thenReturn(false);
    when(src.isPeerEnabled()).thenReturn(true);
    when(src.getPeerId()).thenReturn("p" + k);
    when(src.getQueueId()).thenReturn("p" + k);
    ReplicationSourceLogQueue q = new ReplicationSourceLogQueue(c, new MetricsSource("capq" + k), src);
    for (Path p : paths) {
      q.enqueueLog(p, "g" + k);
    }
    ReplicationSourceWALReader r =
      new ReplicationSourceWALReader(fs, c, q, 0, e -> e, src, "g" + k);
    r.start();
    return r;
  }

  private static long waitPlateau(ReplicationSourceManager mgr, long[] maxOut) throws Exception {
    long last = -1, lastChange = System.currentTimeMillis(), max = 0;
    long end = System.currentTimeMillis() + 20000;
    while (System.currentTimeMillis() < end) {
      long u = mgr.getTotalBufferUsed();
      max = Math.max(max, u);
      if (u != last) { last = u; lastChange = System.currentTimeMillis(); }
      if (u > 0 && System.currentTimeMillis() - lastChange > 3000) break;
      Thread.sleep(20);
    }
    maxOut[0] = max;
    return mgr.getTotalBufferUsed();
  }

  private void runCase(String label, long quota, int valueSize, int n) throws Exception {
    List<Path> paths = writeWal(n, valueSize);
    Configuration c = new Configuration(CONF);
    c.setLong(HConstants.REPLICATION_SOURCE_TOTAL_BUFFER_KEY, quota);
    c.setLong("replication.source.size.capacity", 4L * 1024 * 1024);
    c.setInt("replication.source.nb.capacity", 1_000_000);
    c.setInt("replication.source.nb.batches", 1);
    c.setLong("replication.source.sleepforretries", 10);
    ReplicationSourceManager mgr = new ReplicationSourceManager(null, null, c, null, null, null,
      null, null, null, mock(MetricsReplicationGlobalSourceSource.class));
    List<ReplicationSourceWALReader> readers = new ArrayList<>();
    for (int k = 0; k < R; k++) {
      readers.add(startReader(mgr, c, paths, k));
    }
    long[] max = new long[1];
    long plateau = waitPlateau(mgr, max);

    // release cycle: act as reader 0's shipper for one batch
    WALEntryBatch b0 = readers.get(0).poll(2000);
    long released = b0 == null ? 0 : mgr.releaseWALEntryBatchBufferQuota(b0);
    long afterRelease = mgr.getTotalBufferUsed();
    long[] max2 = new long[1];
    long plateau2 = waitPlateau(mgr, max2);

    // stop and drain
    for (ReplicationSourceWALReader r : readers) r.setReaderRunning(false);
    long drained = 0, sMin = Long.MAX_VALUE, sMax = 0;
    int entries = 0, batches = 0;
    for (ReplicationSourceWALReader r : readers) {
      WALEntryBatch b;
      while ((b = r.poll(2000)) != null) {
        batches++;
        drained += b.getUsedBufferSize();
        entries += b.getNbEntries();
        for (WAL.Entry e : b.getWalEntries()) {
          long s = WALEntryBatch.getEntrySizeExcludeBulkLoad(e);
          sMin = Math.min(sMin, s); sMax = Math.max(sMax, s);
        }
        mgr.releaseWALEntryBatchBufferQuota(b);
      }
    }
    for (ReplicationSourceWALReader r : readers) { r.interrupt(); r.join(5000); }
    System.out.printf("RESULT case=%s L=%d R=%d V=%d N=%d plateau=%d max=%d released=%d "
      + "afterRelease=%d plateau2=%d max2=%d drainedBytes=%d drainedEntries=%d batches=%d "
      + "sMin=%d sMax=%d finalUsed=%d%n", label, quota, R, valueSize, n, plateau, max[0],
      released, afterRelease, plateau2, max2[0], drained, entries, batches, sMin, sMax,
      mgr.getTotalBufferUsed());
  }

  @Test public void quota1MiB() throws Exception { runCase("L1M", 1L << 20, 8192, 3000); }
  @Test public void quota4MiB() throws Exception { runCase("L4M", 4L << 20, 8192, 3000); }
  @Test public void quota16MiB() throws Exception { runCase("L16M", 16L << 20, 8192, 3000); }
  @Test public void controlQuotaAboveStructuralBound() throws Exception {
    runCase("CTRL", 1L << 30, 8192, 3000);
  }
  @Test public void overshootLargeEntries() throws Exception {
    runCase("BIG", 1L << 20, 2 * 1024 * 1024, 40);
  }
}
```

   (If `q.comparator()` is null the cast still works: `List.sort(null)` uses `Path`'s natural order.
   If the mocked `ReplicationSourceLogQueue` constructor needs more stubs at this tag, copy the
   `mock(ReplicationSource.class)` setup from `WALEntryStreamTestBase.initWAL()`, `:149-159`.)

> **A2 (2026-12-10, stage-4 audit; harness defects, B2f unchanged).** The class run is `harness/TestTotalBufferQuotaCap.java`, the
> code above with these changes: (a) the `ReplicationSource`, `Server` and global-metrics mocks are
> `withSettings().stubOnly()` (the readers call `isPeerEnabled()`/`getPeerId()` thousands of times; a recording mock keeps
> every invocation); (b) each reader's peer id is `<label>-p<k>`, so the WARN line of `checkBufferQuota`
> (`ReplicationSourceManager.java:1028-1029`) is attributable to its case; (c) the drain first polls every batch of every
> reader **without releasing**, then interrupts and joins the readers, then releases the drained batches (releasing during
> the drain would let a reader that has not yet seen `setReaderRunning(false)` start a new batch, so `drainedBytes` could
> exceed `plateau2` for a reason unrelated to the claim); (d) the `RESULT` line also prints `cap`, `maxEntriesPerBatch`,
> `usedBeforeRelease` and `aliveReaders`, framed by `CASE-START`/`CASE-END` lines; (e) with `CAPPROBE_MODE=instcheck` only
> two small pre-freeze instrument-check cases run (`ICQ`: L = 256 KiB, N = 400; `ICC`: L = 1 GiB, cap = 512 KiB, N = 400);
> otherwise they are skipped.
3. `cd /mydata/hbase-s4/src && mvn -pl hbase-server test -Dtest=TestTotalBufferQuotaCap -Dhadoop.profile=3.0 -Dsurefire.Xmx=3g`
4. `grep RESULT hbase-server/target/surefire-reports/*TestTotalBufferQuotaCap-output.txt`
5. Repeat step 3 twice more (3 runs) to see run-to-run variation of the overshoot.
6. Check no forked JVM is left: `jps -l | grep -i surefire` empty.

**B2f. Predictions.** (`s` = measured `sMax`, ≈ 8.3 KB for V = 8192; R = 3.)

| Case | `plateau` (and `plateau2`) | `drainedBytes` | other |
|---|---|---|---|
| L1M | in [1,048,576, 1,048,576 + 3s] ≈ [1.000, 1.024] MiB | = plateau2 exactly | WARN "can't read more edits" in log; `afterRelease` = plateau − released, then climbs back into the same range |
| L4M | in [4,194,304, 4,194,304 + 3s] | = plateau2 | same |
| L16M | in [16,777,216, 16,777,216 + 3s] | = plateau2 | same |
| CTRL (L = 1 GiB) | ≈ 3 readers × 2 batches × (4 MiB … 4 MiB + s) = [25,165,824, 25,165,824 + 6s] ≈ 24.0–24.05 MiB, set by `size.capacity`/`nb.batches`, not by L | = plateau2; batches = 6 | no "can't read more edits" WARN |
| BIG (L = 1 MiB, s ≈ 2 MiB) | k·s with k ∈ {1, 2, 3}, never more than 3s ≈ 6 MiB; each drained batch holds exactly 1 entry | = plateau2 | shows overshoot ≤ R·s_max, i.e. above L |

The relation that must hold: plateau(L1M) < plateau(L4M) < plateau(L16M) < plateau(CTRL), each
quota case within 3 entries of its L, and `finalUsed` = 0 after the drain.

> **A3 (2026-12-10, stage-4 audit; exact bands for B2f, frozen before any frozen-design reading was inspected).** `s` = the case's
> measured `sMax`; `cap` = 4 MiB. The counter is the manager's exact `AtomicLong` (no resolution allowance needed); no
> heap is read in this tier (no JVM-noise allowance). Frozen bands, checked by `harness/check-unit.py` in every repetition:
> - L1M, L4M, L16M: `plateau`, `plateau2`, `max`, `max2` each in `[L, L + 3s]`; `released` > 0; WARN lines with that
>   case's label > 0.
> - CTRL: `plateau`, `plateau2`, `max`, `max2` each in `[6·cap, 6·cap + 6s]`; `batches` = 6; WARN lines = 0.
> - BIG: `plateau`, `plateau2`, `max`, `max2` each = k·s with k ∈ {1, 2, 3} (and ≥ L); every drained batch holds 1 entry.
> - Every case: `drainedBytes` = `plateau2` and `finalUsed` = 0.
> - Relation: plateau L1M < L4M < L16M < CTRL.
> - Recorded only: `afterRelease` (a sleeping reader can refill within microseconds of the release, so it is not a
>   reliable "drop" reading; the live cap is shown by `plateau2`/`max2`), WARN-printed usage values, `aliveReaders`.
>
> Row mapping (B2g): every band holds in all three repetitions → **Confirmed — caps**; a quota case's plateau or max
> above `L + 3s` → **Refuted**; BIG above 3s or > 1 entry per batch → **Refuted** (overshoot part); a CTRL band missed →
> positive control failed (**Invalid**); `drainedBytes` ≠ `plateau2` or `finalUsed` ≠ 0 → accounting mismatch
> (**Not confirmed**); a plateau below L or no WARN → limit not reached (**Not confirmed**); any other miss → **Partial**.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Each quota case plateaus in `[L, L + R·s]`, CTRL at ≈ 24 MiB, `drainedBytes == plateau2` | claim confirmed at the mechanism level |
| A quota case plateaus well above `L + R·s` (e.g. at the CTRL value ≈ 24 MiB) | the check does not stop readers: **claim refuted** |
| A quota case plateaus below `L` (and readers are idle) | the limit was not reached (workload too small, readers stuck on something else): not confirmed; check N, the WAL path list, reader logs |
| CTRL plateau equals ≈ 1 GiB or keeps growing | structural bound reasoning wrong (batching); quota tier still valid but the control is not |
| CTRL plateau not ≈ 24 MiB but well below L for every reader | positive control failed (readers not reading): run invalid |
| `drainedBytes != plateau2` or `finalUsed != 0` | accounting leak/mismatch: the counter does not track what is held |
| BIG plateau > 3s | overshoot bound per reader wrong: refuted for the "+ one entry per reader" part |
| `afterRelease` does not drop, or `plateau2` does not return into the range | release path broken / cap is not sustained |

**B2h. Controls.**
- CTRL (L above the structural bound) with the same workload: usage moves with the other known cap
  (`replication.source.size.capacity` × batches), showing that the readers do read and hold data and
  that the quota cases' lower plateaus come from `L`.
- Three L values (factor 4 apart): plateau must track L, ruling out a fixed size coincidence.
- `drainedBytes` vs counter: the counter reflects real held batches.
- Release cycle: the plateau is a live cap, not a stall.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host with ≥ 16 GB RAM, JDK 8 (or 11), local disk `/mydata` (≥ 20 GB free). Everything
  under `/mydata/hbase-s4/`.
- Build the distribution from the copied tree:
  ```
  cd /mydata/hbase-s4/src
  mvn clean install -DskipTests -Dhadoop.profile=3.0
  mvn package assembly:single -DskipTests -Dhadoop.profile=3.0
  tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/hbase-s4/
  export HB=/mydata/hbase-s4/hbase-2.6.7
  ```
  (`hbase pe` is in `lib/` via the `hbase-mapreduce` test-jar dependency of `hbase-assembly`, `hbase-assembly/pom.xml:76-80`.)
- Two pseudo-distributed clusters sharing one ZooKeeper (the layout of `TestGlobalReplicationThrottler`):
  - **source**: HQuorumPeer (ZK, port 2181), HMaster (16000/16010), HRegionServer (16020/16030),
    `zookeeper.znode.parent=/hbase`, conf dir `/mydata/hbase-s4/conf-src`.
  - **sink**: HMaster (16100/16110), HRegionServer (16120/16130), same ZK,
    `zookeeper.znode.parent=/hbase-sink`, conf dir `/mydata/hbase-s4/conf-sink`. Its RegionServer is
    stopped after the peers are set up, so the source has a peer with a valid cluster id (needed for
    the source to start: `ReplicationSource.java:566-579`) but **no sinks**, and the source shippers
    hold their batches (`HBaseInterClusterReplicationEndpoint.java:214-228`, `:516-528`).
- Create both conf dirs: `cp -r $HB/conf /mydata/hbase-s4/conf-src; cp -r $HB/conf /mydata/hbase-s4/conf-sink`.
- `conf-src/hbase-site.xml` properties (`L` per run):
  | key | value |
  |---|---|
  | `hbase.cluster.distributed` | `true` |
  | `hbase.rootdir` | `file:///mydata/hbase-s4/run/src-root` |
  | `hbase.tmp.dir` | `/mydata/hbase-s4/run/src-tmp` |
  | `hbase.zookeeper.quorum` | `localhost` |
  | `hbase.zookeeper.property.clientPort` | `2181` |
  | `hbase.zookeeper.property.dataDir` | `/mydata/hbase-s4/run/zk` |
  | `zookeeper.znode.parent` | `/hbase` |
  | `hbase.unsafe.stream.capability.enforce` | `false` (local filesystem) |
  | `hbase.wal.provider` | `filesystem` (one WAL group per RS) |
  | `hbase.regionserver.hlog.blocksize` | `268435456` (WAL rolls at 128 MiB, so batches are not cut by rolls in the first 48 MiB) |
  | `replication.source.size.capacity` | `16777216` (16 MiB per batch, so the structural bound is 3 peers × 3 batches × 16 MiB ≈ 144 MiB) |
  | `replication.total.buffer.quota` | `L` (per run, B3b) |
- `conf-src/hbase-env.sh`: `export JAVA_HOME=...; export HBASE_MANAGES_ZK=true;
  export HBASE_LOG_DIR=/mydata/hbase-s4/run/logs-src; export HBASE_PID_DIR=/mydata/hbase-s4/run/pids-src;
  export HBASE_IDENT_STRING=src; export HBASE_REGIONSERVER_OPTS="-Xms3g -Xmx3g -XX:+UseG1GC";
  export HBASE_MASTER_OPTS="-Xmx1g"; export HBASE_ZOOKEEPER_OPTS="-Xmx512m"`.
- `conf-sink/hbase-site.xml`: same as source except `hbase.rootdir=file:///mydata/hbase-s4/run/sink-root`,
  `hbase.tmp.dir=/mydata/hbase-s4/run/sink-tmp`, `zookeeper.znode.parent=/hbase-sink`,
  `hbase.master.port=16100`, `hbase.master.info.port=16110`, `hbase.regionserver.port=16120`,
  `hbase.regionserver.info.port=16130`, and without the `replication.*` keys.
  `conf-sink/hbase-env.sh`: `HBASE_MANAGES_ZK=false`, `HBASE_LOG_DIR=/mydata/hbase-s4/run/logs-sink`,
  `HBASE_PID_DIR=/mydata/hbase-s4/run/pids-sink`, `HBASE_IDENT_STRING=sink`,
  `HBASE_REGIONSERVER_OPTS="-Xmx1g"`, `HBASE_MASTER_OPTS="-Xmx1g"`.

> **A4 (2026-12-10, stage-4 audit; runbook only).** No build: the distribution is copied from the node's
> `/mydata/jingsong-s4-hbase/hbase-2.6.7` to `$R/hbase`; `/mydata/hbase-s4/` reads `$R/` throughout (`$R/conf-src`,
> `$R/conf-sink`, data and logs under `$R/run/`). Both `hbase-env.sh` files also set
> `HBASE_OPTS="-Djava.net.preferIPv4Stack=true"`: when `HBASE_OPTS` is unset `bin/hbase` adds `-XX:+UseConcMarkSweepGC`
> on JDK 8, which conflicts with the source RS's `-XX:+UseG1GC`. The source RS writes a GC log. `HBASE_PID_DIR` is
> exported on every `hbase-daemon.sh` call. All steps: `harness/run-cluster.sh`.
>
> **A5 (2026-12-10, stage-4 audit; noise control, B3f unchanged).** `conf-src/hbase-site.xml` adds
> `hbase.hregion.memstore.mslab.enabled=false`: with MSLAB on, the chunk pool (`hbase.hregion.memstore.chunkpool.maxsize`
> default 1.0, `MemStoreLAB.java:64`, `HRegionServer.java:1805-1824`) keeps the 2 MiB chunks freed by a flush live, a
> heap term that depends on flush timing and would sit inside the histogram deltas. `TestTable` is created (and written)
> with PE `--splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy` (one region; ≈ 270 MB would
> cross the first 256 MiB split size). Before the baseline the run waits for `compaction_state 'TestTable'` = NONE.

**B3b. Knobs.** `replication.total.buffer.quota` in `conf-src/hbase-site.xml`, RS restart required
(we start fresh per run):
- `L` = 8 MiB (8388608), 32 MiB (33554432), 64 MiB (67108864): below the structural bound (144 MiB),
  quota should bind.
- Control `L` = default 256 MiB (remove the key): above the structural bound; plateau should be
  ≈ 144 MiB, set by `replication.source.size.capacity`.
- Baseline B0: `L` = 64 MiB but all peers disabled (`disable_peer`) before the workload: readers read
  nothing (`ReplicationSourceWALReader.java:142-145`), used = 0; heap baseline for the same data.
- Optional C2 (drain control): `L` = 64 MiB, sink RS left running and `TestTable` created on the
  sink: replication flows, used returns to ≈ 0 after the workload.

> **A6 (2026-12-10, stage-4 audit; design defect found in source before any reading — workload order).** A reader closes its
> batch whenever it catches up with the WAL writer (`readWALEntries`: `if (hasNext != WALEntryStream.HasNext.YES) break;`,
> `ReplicationSourceWALReader.java:262-270`) and holds at most three batches (shipper, queue of `nb.batches` = 1, one
> blocked on `put`). Tailing the WAL while PE is still writing would give batches of whatever was written since the last
> read; with nothing shipped, readers could block on full queues holding far less than `L` (limit never reached) and the
> CTRL's 144 MiB would not be reached. So in **every** arm the three peers are **disabled** right after their sources start
> (step 4), the workload is written, flushed and compacted with the peers disabled, the **B0 baseline is taken in the same
> JVM** (counter, two histograms 30 s apart), and only then are the three peers **enabled** and observed for 120 s. Each
> reader then has the whole ≈ 270 MB backlog in front of it and closes batches only at `size.capacity` or at the quota. The
> separate B0 run is replaced by this pre-enable phase of each arm (same data, peers disabled: B0's condition). The
> optional C2 is not run (the release path is covered by the unit tier's release cycle).

**B3c. Workload.**
- Table `TestTable` (PE default), family `info0` with `REPLICATION_SCOPE => 1`.
- `hbase pe --nomapred --autoFlush=true --valueSize=8192 --rows=8000 --table=TestTable sequentialWrite 4`:
  4 threads × 8,000 rows = 32,000 single-row puts, each its own WAL entry (`autoFlush` → `table.put`
  per row, `PerformanceEvaluation.java:2426-2437`); `s ≈ 8.3–8.5 KB` per entry, total WAL backlog
  ≈ 32,000 × 8.4 KB ≈ 270 MB, readable by each of the 3 peers' readers.
- Arithmetic: every peer can buffer up to 3 × 16 MiB = 48 MiB → 144 MiB for 3 peers ≤ 270 MB of
  backlog, so the control reaches its structural bound and every `L` ≤ 64 MiB is reached with
  ≥ 2× margin. Duration ≈ 1–3 min write + 2 min observation per run.

**B3d. Observables and instruments.**
- Counter: `curl -s 'http://localhost:16030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Replication' | grep -o '"source.walReaderEditsBufferUsage" : [0-9]*'`
  (metric name `MetricsReplicationGlobalSourceSource.java:25`, JMX context `RegionServer,sub=Replication`,
  `MetricsReplicationSource.java:32,42`), every 5 s during and 2 min after the workload; plateau =
  median of the last 12 samples.
- Live heap of the RS: `jcmd <rs-pid> GC.class_histogram > hist-<run>.txt` (forces a full GC; live
  objects only) after `flush 'TestTable'`; record the rows for `org.apache.hadoop.hbase.wal.WAL$Entry`
  (instances held by readers/shippers; the WAL writer uses `FSWALEntry`), `org.apache.hadoop.hbase.KeyValue`,
  `[B`, and `Total`. Twice per run, 30 s apart.
- Log: `grep -c "can't read more edits from WAL as buffer usage" $HBASE_LOG_DIR/hbase-src-regionserver-*.log`.
- Disk (context only, not part of the claim): `du -sb /mydata/hbase-s4/run/src-root/{WALs,oldWALs}`.
- RS pid: `jps | awk '/HRegionServer/{print $1}'` filtered by `ps -o args` containing `-Dhbase.log.dir=/mydata/hbase-s4/run/logs-src` (two RS JVMs exist until the sink RS is stopped).
- Not directly observable: which byte arrays belong to replication versus memstore/cache; handled by
  `flush` + the B0 baseline and the `WAL$Entry` count.

> **A7 (2026-12-10, stage-4 audit; instruments and exact bands for B3f, frozen before any cluster reading).**
> Instruments: counter = `/jmx` (`sub=Replication`, `source.walReaderEditsBufferUsage`) by curl every 5 s for the whole arm
> (`used.csv`; `NA` when unreadable); plateau = median of the last 12 numeric samples of the 120 s after `enable_peer`
> (exact long; at least 12 samples required). Heap = measure-lib `live-heap` (`jvm.py`: `jcmd GC.run`, `GC.run_finalization`,
> then `GC.class_histogram` Total — live bytes after a full GC, TLAB-free, exact for live objects) at b0-a and b0-b (before
> enable, 30 s apart) and a and b (after the observation, `flush`, 30 s; 30 s apart), with instance counts of
> `org.apache.hadoop.hbase.wal.WAL$Entry` (exact class; the WAL writer's entries are `FSWALEntry`), `KeyValue`, `[B`,
> `FSWALEntry`, `WALEntryBatch`. ΔEntries = WAL$Entry(a) − WAL$Entry(b0-a); Δheap = Total(a) − Total(b0-a). JVM noise is
> shown by b0-b − b0-a and b − a (recorded) and is covered by the ±25 % heap band.
> Retained copies counted from source: each held entry is one `WAL$Entry` + `WALKeyImpl` (with its encoded-region-name
> array, cluster-id list and scope map) + `WALEdit` (+ `ArrayList`) + one `KeyValue` with its **own** `byte[]`
> (`KeyValueUtil.createKeyValueFromInputStream`, `KeyValueUtil.java:645-663`, via `WALCellCodec.java:405-409`), plus one
> `Pair` + `Long` per entry and a 25,000-slot `ArrayList` per batch (`WALEntryBatch.java:41,64-66,72`); the stuck shipper
> waits in `connectToPeers` before `createBatches` (`HBaseInterClusterReplicationEndpoint.java:214-228, 504-509`), so it
> makes no copy. The counter per entry is `s` = `WALEdit.heapSize()` + `WALKeyImpl.estimatedSerializedSizeOf()` for a PE
> row (8,244-byte KeyValue: 44-byte key + 8,192-byte value) ≈ 8.4 KB; band operand **s ∈ [8,200, 8,700] B**; real heap
> per held entry ≈ 1.05–1.15 × s (the object headers above; the pre-freeze instrument check, a separate small arm with
> L = 8 MiB and 4 × 1,000 rows, read 1.128 with the per-entry objects listed — two `TreeMap`s, `ArrayList`s, `WALKeyImpl`,
> `Pair`, `Long` — accounting for the difference; the filed band [0.75, 1.25] is kept). The B3d `grep` pattern is
> corrected to `'"source.walReaderEditsBufferUsage" *: *[0-9]*'` (the servlet writes `"name": value`, no space before the
> colon; the first instrument check read NA with the filed pattern).
> Frozen bands (`harness/check-cluster.py`):
> - Every arm: all counter samples before enable = 0; baseline WAL$Entry ≤ 10; flat (max − min of the last 12 samples
>   ≤ 3 × 8,700 B); counter plateau / ΔEntries in [8,200, 8,700] B.
> - L8, L32, L64: plateau in `[L, L + 3 × 8,700]`; WARN lines > 0.
> - CTRL (key absent, 256 MiB): plateau in `[9 × 16 MiB, 9 × 16 MiB + 9 × 8,700]`; WARN lines = 0.
> - L32, L64, CTRL: Δheap / plateau in [0.75, 1.25]. L8: Δheap recorded only (B3f gave it no testable band).
> - Relations: plateau and ΔEntries rise L8 < L32 < L64 < CTRL (`check-cluster.py --summary`).
> - Recorded only: max counter after enable, WARN-printed usage values, KeyValue/[B deltas, `du` of WALs/oldWALs.
>
> Row mapping (B3g): all bands → **Confirmed — caps**; a quota arm's plateau above `L + 3s` → **Refuted**; Δheap/plateau
> ≥ 2 or bytes per held entry < 4,100 → **Refuted** (real heap not governed by the counter); plateau below L or no WARN →
> **Not confirmed** (limit not reached); a CTRL band missed → **Invalid** (positive control failed); any other band missed
> → **Partial**.

**B3e. Procedure.** For each run in {L8, L32, L64, CTRL(256 MiB), B0, optional C2}:
1. `rm -rf /mydata/hbase-s4/run && mkdir -p /mydata/hbase-s4/run`; set `L` in `conf-src/hbase-site.xml`.
   Check ports free: `ss -ltn | grep -E ':(2181|1600[0-9]|1601[0-9]|1602[0-9]|1603[0-9]|161[0-3][0-9])\b'` empty.
2. Start: `$HB/bin/hbase-daemon.sh --config /mydata/hbase-s4/conf-src start zookeeper`;
   `... --config conf-src start master`; `... --config conf-src start regionserver`;
   `$HB/bin/hbase-daemon.sh --config /mydata/hbase-s4/conf-sink start master`;
   `... --config conf-sink start regionserver`. Wait until
   `echo status | $HB/bin/hbase --config conf-src shell -n` and the same with `conf-sink` show 1 live server each.
3. Create table: `$HB/bin/hbase --config conf-src pe --nomapred --rows=1 --table=TestTable sequentialWrite 1`, then
   `echo "alter 'TestTable', {NAME => 'info0', REPLICATION_SCOPE => '1'}" | $HB/bin/hbase --config conf-src shell -n`
   (online). (C2 only: create `TestTable` with family `info0` on the sink too.)
4. Add peers: in the source shell, `add_peer '1', CLUSTER_KEY => 'localhost:2181:/hbase-sink'`, same
   for `'2'` and `'3'`. Wait until the source RS log has 3 lines matching `is replicating from cluster=`
   (`ReplicationSource.java:588`). B0 only: `disable_peer '1'`, `'2'`, `'3'`.
5. Except C2: `$HB/bin/hbase-daemon.sh --config conf-sink stop regionserver`; confirm
   `$HB/bin/hbase --config conf-src zkcli ls /hbase-sink/rs` prints `[]`.
6. Baseline sample: jmx counter (expect 0) and `jcmd <rs-pid> GC.class_histogram > hist-pre.txt`.
7. Workload: `$HB/bin/hbase --config conf-src pe --nomapred --autoFlush=true --valueSize=8192 --rows=8000 --table=TestTable sequentialWrite 4`,
   with a background loop sampling the jmx counter every 5 s into `used-<run>.csv`.
8. After PE exits, keep sampling 2 min. Then `echo "flush 'TestTable'" | hbase --config conf-src shell -n`,
   wait 30 s, `jcmd <rs-pid> GC.class_histogram > hist-<run>-a.txt`, 30 s later `... -b.txt`.
   Record the WARN-line count and `du`.
9. Stop: `hbase-daemon.sh --config conf-sink stop master` (and `stop regionserver` for C2),
   `hbase-daemon.sh --config conf-src stop regionserver`, `stop master`, `stop zookeeper`.
   `jps` must show no HMaster/HRegionServer/HQuorumPeer; kill leftovers by pid from the pid dirs.
10. Keep `used-*.csv`, `hist-*.txt`, logs; then delete `/mydata/hbase-s4/run`.

**B3f. Predictions.** (`s ≈ 8.4 KB`, R = 3 readers = 3 peers × 1 WAL group.)

| Run | counter plateau | `WAL$Entry` live instances (hist after flush) | live heap vs B0 (`Total` bytes) | WARN lines |
|---|---|---|---|---|
| L8 | 8,388,608 … 8,388,608 + 3s (≈ 8.00–8.03 MiB) | ≈ plateau / s ≈ 1,000 (± 3) | + ≈ 8 MiB (within noise of B0 unless noise < 8 MiB) | > 0, growing |
| L32 | 33,554,432 … + 3s | ≈ 4,000 | + 32 MiB ± 25 % | > 0 |
| L64 | 67,108,864 … + 3s | ≈ 8,000 | + 64 MiB ± 25 % | > 0 |
| CTRL (256 MiB) | ≈ 3 peers × 3 batches × (16 MiB … 16 MiB + s) ≈ 144–145 MiB, independent of L | ≈ 18,000 | + ≈ 144 MiB ± 25 % | 0 |
| B0 (peers disabled) | 0 | ≈ 0 | baseline | 0 |
| C2 (sink up) | rises during load, returns to ≈ 0 within ~1 min after PE ends | ≈ 0 at end | ≈ baseline | 0 or few |

Relations: plateau and `WAL$Entry` count rise monotonically with L for L8 < L32 < L64, and stay
flat after PE ends although WAL backlog (`du` of `WALs/`+`oldWALs/`) keeps the full ≈ 270 MB;
the heap delta is proportional to the counter (ratio between 0.75 and 1.25 for L64 and CTRL).

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Plateau within `[L, L + 3s]` for L8/L32/L64, CTRL ≈ 144 MiB, `WAL$Entry` and heap delta track the counter | claim confirmed: the quota caps the replication read buffer on the real RS |
| Plateau for L64 (or L8/L32) ≈ the CTRL value, or grows with the backlog | the quota is not enforced: **claim refuted** |
| Counter capped but `WAL$Entry` count / heap delta ≫ counter (e.g. heap delta ≥ 2× counter) | the counter is capped but real memory is not governed by it (estimate wrong or untracked copies): claim refuted for actual heap |
| Counter stays well below L (or 0) in L runs | limit never reached (peers not started, scope not set, sink not empty): not confirmed; check step 4–5 |
| CTRL not ≈ 144 MiB (e.g. ≈ 48 MiB or 0) | positive control failed or the structural bound is different (e.g. WAL roll cut batches); recheck before concluding |
| C2 counter does not return to ≈ 0 | release path broken (leak) |

**B3h. Controls.**
- CTRL: same workload with L above the structural bound → usage set by `replication.source.size.capacity`
  (a cap known to bind) → proves the workload fills buffers and that lower plateaus come from L.
- B0: same data, peers disabled → heap baseline and zero counter.
- C2: sink available → counter drains, showing buffering comes from the stuck peer.
- `flush` before histograms removes memstore data; two histograms 30 s apart give the noise floor.
- Writes use `autoFlush=true` so each WAL entry is one 8 KiB row, keeping `s` and the overshoot small
  and predictable.

**B4. Risks and cleanup.**
- Disk: ≈ 270 MB WAL + ≈ 270 MB HFiles per run on `/mydata`; the source keeps WALs while peers are
  stuck. Delete `/mydata/hbase-s4/run` after each run; the build tree `/mydata/hbase-s4/src` (~ few GB
  with `~/.m2`) can be removed at the end.
- Shared storage: all paths are under `/mydata/hbase-s4`; nothing on NFS or the shared source tree.
- Memory: RS 3 GB + 2 masters 1 GB + sink RS 1 GB + ZK 0.5 GB ≈ 6.5 GB; unit tier JVM 3 GB.
- Ports: 2181, 16000/16010/16020/16030, 16100/16110/16120/16130 — check free before start.
- Leftovers: after each run `jps` must list no `HMaster`, `HRegionServer`, `HQuorumPeer`; after the
  unit tier no surefire JVM. Kill by pid from `/mydata/hbase-s4/run/pids-*` if a stop hangs.
- Peers and replication queues live in ZK under `/hbase`; wiping `run/zk` with the run directory
  removes them, so no state carries across runs.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java
- hbase-common/src/main/resources/hbase-default.xml (grep: no entry for the key)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/SerialReplicationSourceWALReader.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryBatch.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceShipper.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSource.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/Replication.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/HBaseInterClusterReplicationEndpoint.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/HBaseReplicationEndpoint.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceLogQueue.java (API)
- hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsSource.java (grep)
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationSource.java
- hbase-hadoop2-compat/src/main/java/org/apache/hadoop/hbase/replication/regionserver/MetricsReplicationGlobalSourceSourceImpl.java (grep)
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALEdit.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WALKeyImpl.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/wal/WAL.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/AbstractFSWAL.java (roll size)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/wal/WALCellCodec.java
- hbase-common/src/main/java/org/apache/hadoop/hbase/codec/KeyValueCodec.java, KeyValueUtil.java (grep)
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestGlobalReplicationThrottler.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStream.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/TestBasicWALEntryStreamFSHLog.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/replication/regionserver/WALEntryStreamTestBase.java
- hbase-mapreduce/src/test/java/org/apache/hadoop/hbase/PerformanceEvaluation.java
- hbase-assembly/pom.xml, hbase-assembly/src/main/assembly/hadoop-three-compat.xml
- pom.xml (surefire heap), conf/hbase-env.sh, bin/hbase
- RELEASENOTES.md (HBASE-17314 entry)
- https://issues.apache.org/jira/browse/HBASE-17314 (cited from the in-tree release note; not fetched)

## D. Stage-4 feedback

2026-12-10, stage 4 run 1 on `pc75` (Jingsong's HBase share), results
`experiments/capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous.md`.
Amendments A1–A7 (2026-12-10) applied before the freeze; frozen sha256
`c23d7a162187208a5f080e03164c4ed46ff00b1a1ad0c803eade8e5a179bf803` (the sha256 of this file grows with this section).
- **Unit (B2):** strict **Not confirmed** — every band held in three repetitions (plateaus L + 2.98 s, + 2.9 s, + 2.6 s
  for L = 1/4/16 MiB; CTRL 6·cap + 5.4 s; BIG ≤ 3 s), except the A3 band "WARN lines > 0" for L16M (0 lines): a reader
  whose batch closes at the quota while its queue is full blocks in `put` and never reaches `checkBufferQuota`, so B2f's
  "same" for L16M was wrong. Lenient (owner call): **Confirmed — caps**.
- **Cluster (B3):** **Confirmed — caps** — counter plateaus 8,401,164 / 33,562,566 / 67,133,550 B for L = 8/32/64 MiB
  (L + < 3 entries), CTRL 151,069,428 B (9 × 16 MiB + 74 KB); held WAL entries 8,418 B each by the counter, live heap
  1.07–1.22 × the counter; 266 MB of WAL left unread.
- **Effect:** caps. **Outcome class:** true positive (lenient); strict class undetermined.
- Design note for stage 3: tailing a WAL that is still being written cuts batches at catch-up
  (`ReplicationSourceWALReader.java:262-270`), so a stuck-peer test should write first and enable the peers afterwards
  (A6); the JMX grep of B3d did not match the servlet's JSON (A7).
