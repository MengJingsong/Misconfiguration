/*
 * Stage-4 harness, HBase queue order 105 (Jingsong), case
 * replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous, unit tier B2 as amended A1-A3.
 * Not upstream code. Copied into the per-case source copy only.
 *
 * One @Test runs every arm in a fixed order (a discarded warm-up arm first) and writes one readings file
 * (env NBB_OUT, default target/nbb-readings.txt); the verdict is computed by check-unit.py, not by assertions here.
 * The real-heap reading at each plateau is measure-lib's live-heap (jcmd GC.class_histogram after GC.run and
 * GC.run_finalization) on this JVM's own pid, run as a child process (env NBB_LIB = measure-lib dir).
 */
package org.apache.hadoop.hbase.replication.regionserver;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import java.io.ByteArrayOutputStream;
import java.io.FileWriter;
import java.io.InputStream;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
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
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(ReplicationTests.TAG)
@Tag(MediumTests.TAG)
public class TestNbBatchesBound extends WALEntryStreamTestBase {
  static final long C = 64 * 1024;
  static final int ENTRIES = 3000;
  static final long GIB = 1L << 30;
  static final String CLASSES = "org.apache.hadoop.hbase.wal.WAL$Entry,"
    + "org.apache.hadoop.hbase.replication.regionserver.WALEntryBatch,org.apache.hadoop.hbase.KeyValue,[B";

  private PrintWriter out;

  @BeforeAll
  public static void up() throws Exception {
    TEST_UTIL.getConfiguration().setClass(WALFactory.WAL_PROVIDER, FSHLogProvider.class,
      AbstractFSWALProvider.class);
    startCluster();
  }

  private void line(String s) {
    out.println(s);
    out.flush();
    System.out.println(s);
  }

  private static String pid() {
    return ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
  }

  /** measure-lib live-heap on this JVM; returns its JSON squeezed onto one line. */
  private String liveHeap() {
    try {
      String lib = System.getenv("NBB_LIB");
      ProcessBuilder pb = new ProcessBuilder("python3", "-I", lib + "/jvm.py", "live-heap", pid(),
        "--classes", CLASSES);
      pb.redirectErrorStream(true);
      Process p = pb.start();
      ByteArrayOutputStream bo = new ByteArrayOutputStream();
      try (InputStream in = p.getInputStream()) {
        byte[] b = new byte[8192];
        int n;
        while ((n = in.read(b)) > 0) {
          bo.write(b, 0, n);
        }
      }
      int rc = p.waitFor();
      String s = new String(bo.toByteArray(), StandardCharsets.UTF_8).replaceAll("\\s*\\n\\s*", " ");
      return rc == 0 ? s : "NA rc=" + rc + " " + s;
    } catch (Exception e) {
      return "NA " + e;
    }
  }

  private void backlog() throws Exception {
    byte[] v = new byte[1024];
    long txid = -1;
    for (int i = 0; i < ENTRIES; i++) {
      WALEdit e = new WALEdit();
      e.add(new KeyValue(Bytes.toBytes(String.format("row%06d", i)), family, qualifier,
        EnvironmentEdgeManager.currentTime(), v));
      txid = log.appendData(info, new WALKeyImpl(info.getEncodedNameAsBytes(), tableName,
        EnvironmentEdgeManager.currentTime(), mvcc, scopes), e);
    }
    log.sync(txid);
  }

  private static boolean inPut(Thread t) {
    for (StackTraceElement el : t.getStackTrace()) {
      if (
        el.getClassName().equals("java.util.concurrent.LinkedBlockingQueue")
          && el.getMethodName().equals("put")
      ) {
        return true;
      }
    }
    return false;
  }

  private void arm(String name, int n, long quota, boolean hold) throws Exception {
    testName = "nbb-" + name;
    initWAL();
    try {
      Configuration conf = new Configuration(CONF);
      conf.setInt("replication.source.nb.batches", n);
      conf.setLong("replication.source.size.capacity", C);
      conf.setLong(HConstants.REPLICATION_SOURCE_TOTAL_BUFFER_KEY, quota);
      MetricsReplicationGlobalSourceSource gm =
        mock(MetricsReplicationGlobalSourceSource.class, withSettings().stubOnly());
      ReplicationSourceManager mgr =
        new ReplicationSourceManager(null, null, conf, null, null, null, null, null, null, gm);
      ReplicationSource src = mock(ReplicationSource.class, withSettings().stubOnly());
      when(src.getSourceManager()).thenReturn(mgr);
      when(src.getSourceMetrics()).thenReturn(new MetricsSource("1"));
      when(src.getWALFileLengthProvider()).thenReturn(log);
      when(src.getServer()).thenReturn(mock(Server.class, withSettings().stubOnly()));
      when(src.isPeerEnabled()).thenReturn(true);
      backlog();
      line("HEAP arm=" + name + " phase=pre " + liveHeap());
      long t0 = System.currentTimeMillis();
      ReplicationSourceWALReader r =
        new ReplicationSourceWALReader(fs, conf, logQueue, 0, e -> e, src, fakeWalGroupId);
      r.setName("nbb-reader-" + name);
      r.start();
      WALEntryBatch held = hold ? r.take() : null; // emulate a stuck shipper
      long last = -1;
      int lastQ = -1;
      int stable = 0;
      long deadline = System.currentTimeMillis() + 60000;
      while (stable < 10 && System.currentTimeMillis() < deadline) {
        Thread.sleep(100);
        long u = mgr.getTotalBufferUsed();
        int q = r.entryBatchQueue.size();
        stable = (u == last && q == lastQ) ? stable + 1 : 0;
        last = u;
        lastQ = q;
      }
      long tPlateau = System.currentTimeMillis() - t0;
      List<WALEntryBatch> queued = new ArrayList<>(r.entryBatchQueue);
      long qEntries = 0;
      StringBuilder per = new StringBuilder();
      for (WALEntryBatch b : queued) {
        qEntries += b.getNbEntries();
        per.append(b.getNbEntries()).append(':').append(b.getHeapSize()).append(',');
      }
      WALEntryBatch any = held != null ? held : (queued.isEmpty() ? null : queued.get(0));
      long s = -1;
      if (any != null && !any.getWalEntries().isEmpty()) {
        WAL.Entry e0 = any.getWalEntries().get(0);
        s = WALEntryBatch.getEntrySizeExcludeBulkLoad(e0);
      }
      long k = s > 0 ? (C + s - 1) / s : -1;
      line("NBB arm=" + name + " n=" + n + " quota=" + quota + " hold=" + (hold ? 1 : 0) + " queue="
        + queued.size() + " used=" + mgr.getTotalBufferUsed() + " s=" + s + " k=" + k + " state="
        + r.getState() + " inPut=" + (inPut(r) ? 1 : 0) + " qEntries=" + qEntries + " heldEntries="
        + (held != null ? held.getNbEntries() : 0) + " heldHeap=" + (held != null ? held.getHeapSize() : 0)
        + " batches=" + per + " stable=" + stable + " tPlateauMs=" + tPlateau);
      queued = null; // drop the test's own list before the heap reading (lesson o34-41)
      any = null;
      line("HEAP arm=" + name + " phase=plateau " + liveHeap());
      // keep the held batch reachable through the reading
      line("HOLDREF arm=" + name + " " + (held != null ? held.getNbEntries() : 0));
      r.setReaderRunning(false);
      r.interrupt();
      r.join(10000);
      line("STOP arm=" + name + " alive=" + r.isAlive());
    } finally {
      log.close();
    }
  }

  @Test
  public void nbBatchesBound() throws Exception {
    String path = System.getenv().getOrDefault("NBB_OUT", "target/nbb-readings.txt");
    out = new PrintWriter(new FileWriter(path, false));
    boolean inst = "instcheck".equals(System.getenv("NBB_MODE"));
    line("BEGIN mode=" + (inst ? "instcheck" : "run") + " pid=" + pid() + " C=" + C + " ENTRIES="
      + ENTRIES + " maxHeap=" + Runtime.getRuntime().maxMemory() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().get(0).getName());
    arm("warmup", 2, GIB, false); // discarded (lesson o7)
    if (inst) {
      arm("N1", 1, GIB, false);
      arm("N2hold", 2, GIB, true);
      arm("quota", 16, 3 * C, false);
    } else {
      arm("N1", 1, GIB, false);
      arm("N2", 2, GIB, false);
      arm("N4", 4, GIB, false);
      arm("N8", 8, GIB, false);
      arm("N16", 16, GIB, false);
      arm("N4hold", 4, GIB, true);
      arm("quota", 16, 3 * C, false);
    }
    // N = 0 boundary row
    String threw = "none";
    try {
      Configuration conf = new Configuration(CONF);
      conf.setInt("replication.source.nb.batches", 0);
      ReplicationSource src = mock(ReplicationSource.class, withSettings().stubOnly());
      new ReplicationSourceWALReader(fs, conf, logQueue, 0, e -> e, src, fakeWalGroupId);
    } catch (Throwable t) {
      threw = t.getClass().getName();
    }
    line("ZERO threw=" + threw);
    line("END");
    out.close();
  }
}
