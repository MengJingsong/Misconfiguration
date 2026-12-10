/*
 * Stage-4 harness, queue order 103 (Jingsong, HBase 2.6.7), case
 * replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous.
 * B2e test class as filed, with the dated amendments A2 (2026-12-10):
 *  - mocks of ReplicationSource are stubOnly (no invocation recording; the readers call
 *    isPeerEnabled()/getPeerId() thousands of times),
 *  - the peer id of each reader carries the case label ("<label>-p<k>"), so the WARN line
 *    "peer=<label>-p<k>, can't read more edits from WAL as buffer usage ..." is attributable per case,
 *  - the drain takes every batch first, stops and joins the readers, and only then releases the
 *    drained batches (so no reader can start a new batch from a release made during the drain),
 *  - the RESULT line also prints the size capacity, and CASE-START/CASE-END markers,
 *  - CAPPROBE_MODE=instcheck runs only two small pre-freeze instrument-check cases (ICQ, ICC).
 */
package org.apache.hadoop.hbase.replication.regionserver;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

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
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(ReplicationTests.TAG)
@Tag(MediumTests.TAG)
public class TestTotalBufferQuotaCap extends WALEntryStreamTestBase {
  private static final int R = 3;
  private static final boolean INSTCHECK = "instcheck".equals(System.getenv("CAPPROBE_MODE"));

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
    List<Path> paths, String label, int k) {
    ReplicationSource src = mock(ReplicationSource.class, withSettings().stubOnly());
    when(src.getSourceManager()).thenReturn(mgr);
    when(src.getSourceMetrics()).thenReturn(new MetricsSource("cap" + k));
    when(src.getWALFileLengthProvider()).thenReturn(log);
    when(src.getServer()).thenReturn(mock(Server.class, withSettings().stubOnly()));
    when(src.isRecovered()).thenReturn(false);
    when(src.isPeerEnabled()).thenReturn(true);
    when(src.getPeerId()).thenReturn(label + "-p" + k);
    when(src.getQueueId()).thenReturn(label + "-p" + k);
    ReplicationSourceLogQueue q =
      new ReplicationSourceLogQueue(c, new MetricsSource("capq" + k), src);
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
      if (u != last) {
        last = u;
        lastChange = System.currentTimeMillis();
      }
      if (u > 0 && System.currentTimeMillis() - lastChange > 3000) {
        break;
      }
      Thread.sleep(20);
    }
    maxOut[0] = max;
    return mgr.getTotalBufferUsed();
  }

  private void runCase(String label, long quota, long sizeCap, int valueSize, int n)
    throws Exception {
    System.out.println("CASE-START " + label + " t=" + System.currentTimeMillis());
    List<Path> paths = writeWal(n, valueSize);
    Configuration c = new Configuration(CONF);
    c.setLong(HConstants.REPLICATION_SOURCE_TOTAL_BUFFER_KEY, quota);
    c.setLong("replication.source.size.capacity", sizeCap);
    c.setInt("replication.source.nb.capacity", 1_000_000);
    c.setInt("replication.source.nb.batches", 1);
    c.setLong("replication.source.sleepforretries", 10);
    ReplicationSourceManager mgr = new ReplicationSourceManager(null, null, c, null, null, null,
      null, null, null,
      mock(MetricsReplicationGlobalSourceSource.class, withSettings().stubOnly()));
    List<ReplicationSourceWALReader> readers = new ArrayList<>();
    for (int k = 0; k < R; k++) {
      readers.add(startReader(mgr, c, paths, label, k));
    }
    long[] max = new long[1];
    long plateau = waitPlateau(mgr, max);

    // release cycle: act as reader 0's shipper for one batch
    WALEntryBatch b0 = readers.get(0).poll(2000);
    long released = b0 == null ? 0 : mgr.releaseWALEntryBatchBufferQuota(b0);
    b0 = null;
    long afterRelease = mgr.getTotalBufferUsed();
    long[] max2 = new long[1];
    long plateau2 = waitPlateau(mgr, max2);

    // stop, drain every queue (no release yet), join, then release (A2)
    for (ReplicationSourceWALReader r : readers) {
      r.setReaderRunning(false);
    }
    List<WALEntryBatch> drainedBatches = new ArrayList<>();
    long drained = 0, sMin = Long.MAX_VALUE, sMax = 0;
    int entries = 0, batches = 0, maxEntriesPerBatch = 0;
    for (ReplicationSourceWALReader r : readers) {
      WALEntryBatch b;
      while ((b = r.poll(2000)) != null) {
        batches++;
        drained += b.getUsedBufferSize();
        entries += b.getNbEntries();
        maxEntriesPerBatch = Math.max(maxEntriesPerBatch, b.getNbEntries());
        for (WAL.Entry e : b.getWalEntries()) {
          long s = WALEntryBatch.getEntrySizeExcludeBulkLoad(e);
          sMin = Math.min(sMin, s);
          sMax = Math.max(sMax, s);
        }
        drainedBatches.add(b);
      }
    }
    int alive = 0;
    for (ReplicationSourceWALReader r : readers) {
      r.interrupt();
      r.join(5000);
      if (r.isAlive()) {
        alive++;
      }
    }
    long usedBeforeRelease = mgr.getTotalBufferUsed();
    for (WALEntryBatch b : drainedBatches) {
      mgr.releaseWALEntryBatchBufferQuota(b);
    }
    drainedBatches.clear();
    System.out.printf("RESULT case=%s L=%d R=%d cap=%d V=%d N=%d plateau=%d max=%d released=%d "
      + "afterRelease=%d plateau2=%d max2=%d drainedBytes=%d drainedEntries=%d batches=%d "
      + "maxEntriesPerBatch=%d sMin=%d sMax=%d usedBeforeRelease=%d finalUsed=%d aliveReaders=%d%n",
      label, quota, R, sizeCap, valueSize, n, plateau, max[0], released, afterRelease, plateau2,
      max2[0], drained, entries, batches, maxEntriesPerBatch, sMin, sMax, usedBeforeRelease,
      mgr.getTotalBufferUsed(), alive);
    System.out.println("CASE-END " + label + " t=" + System.currentTimeMillis());
  }

  @Test
  public void quota1MiB() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("L1M", 1L << 20, 4L << 20, 8192, 3000);
  }

  @Test
  public void quota4MiB() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("L4M", 4L << 20, 4L << 20, 8192, 3000);
  }

  @Test
  public void quota16MiB() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("L16M", 16L << 20, 4L << 20, 8192, 3000);
  }

  @Test
  public void controlQuotaAboveStructuralBound() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("CTRL", 1L << 30, 4L << 20, 8192, 3000);
  }

  @Test
  public void overshootLargeEntries() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("BIG", 1L << 20, 4L << 20, 2 * 1024 * 1024, 40);
  }

  // pre-freeze instrument check only (CAPPROBE_MODE=instcheck): small quota case and small control
  @Test
  public void instcheckQuota() throws Exception {
    Assumptions.assumeTrue(INSTCHECK);
    runCase("ICQ", 256L << 10, 4L << 20, 8192, 400);
  }

  @Test
  public void instcheckControl() throws Exception {
    Assumptions.assumeTrue(INSTCHECK);
    runCase("ICC", 1L << 30, 512L << 10, 8192, 400);
  }
}
