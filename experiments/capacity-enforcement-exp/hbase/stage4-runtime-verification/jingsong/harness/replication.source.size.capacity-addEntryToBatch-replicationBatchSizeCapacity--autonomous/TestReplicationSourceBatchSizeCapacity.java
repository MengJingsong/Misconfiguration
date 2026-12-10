/*
 * Stage-4 harness, queue order 107 (Jingsong, HBase 2.6.7), case
 * replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous.
 * B2a-B2e test class as filed, with the dated pre-freeze amendments (2026-12-10, see case-amended.md):
 *  - A2: one @Test per B2b row, run in name order after a discarded warm-up arm (t0Warmup) so every heap
 *    baseline is taken after the JVM's first-reading extras (lesson o7);
 *  - A3: heap H0/H1 are read with measure-lib `jvm.py live-heap <own pid>` (jcmd GC.run + GC.run_finalization +
 *    GC.class_histogram Total: live bytes after a full GC, TLAB-free), not MemoryMXBean (lessons o16/o26);
 *  - A4: mocks are stubOnly (Mockito keeps no invocation arguments), the global metrics mock is stubOnly;
 *  - A5: the test asserts nothing about the predictions; it logs one O107-BATCH line per drained batch and one
 *    O107-RESULT line per case, and the frozen check-unit.py judges B2f. The test only fails on harness errors
 *    (plateau not reached, entries lost).
 *  - CAPPROBE_MODE=instcheck runs only a small pre-freeze instrument check (one size arm and one quota arm).
 */
package org.apache.hadoop.hbase.replication.regionserver;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.withSettings;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.util.Random;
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
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(ReplicationTests.TAG)
@Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.MethodName.class)
public class TestReplicationSourceBatchSizeCapacity extends WALEntryStreamTestBase {
  private static final boolean INSTCHECK = "instcheck".equals(System.getenv("CAPPROBE_MODE"));
  private static final String LIB =
    "/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py";
  private static final long QUOTA_NEVER = 8L << 30; // 8 GiB, never binds (B2b)

  @BeforeAll
  public static void setUpBeforeClass() throws Exception {
    TEST_UTIL.getConfiguration().setClass(WALFactory.WAL_PROVIDER, FSHLogProvider.class,
      AbstractFSWALProvider.class);
    TEST_UTIL.getConfiguration().setLong("hbase.regionserver.hlog.blocksize", 4L << 30);
    startCluster();
  }

  @BeforeEach
  public void init() throws Exception {
    CONF.setBoolean(HConstants.ENABLE_WAL_COMPRESSION, false);
    initWAL();
  }

  private void appendBig(int count, int valueSize) throws Exception {
    byte[] value = new byte[valueSize];
    new Random(107).nextBytes(value);
    long txid = 0;
    for (int i = 0; i < count; i++) {
      long now = EnvironmentEdgeManager.currentTime();
      WALEdit edit = new WALEdit();
      edit.add(new KeyValue(Bytes.toBytes(i), family, qualifier, now, value));
      txid = log.appendData(info,
        new WALKeyImpl(info.getEncodedNameAsBytes(), tableName, now, mvcc, scopes), edit);
      if (i % 50 == 49) {
        log.sync(txid);
      }
    }
    log.sync(txid);
  }

  /** measure-lib live-heap of this JVM: returns {liveBytes, keyValueInstances}; prints the JSON. */
  private static long[] liveHeap(String tag) throws Exception {
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    ProcessBuilder pb = new ProcessBuilder("python3", "-I", LIB, "live-heap", pid, "--classes",
      "org.apache.hadoop.hbase.KeyValue,[B");
    pb.redirectErrorStream(true);
    Process p = pb.start();
    StringBuilder sb = new StringBuilder();
    try (BufferedReader r =
      new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8))) {
      String line;
      while ((line = r.readLine()) != null) {
        sb.append(line.trim());
      }
    }
    int rc = p.waitFor();
    String json = sb.toString();
    System.out.println("O107-HEAP " + tag + " rc=" + rc + " " + json);
    long live = -1, kv = -1;
    java.util.regex.Matcher m =
      java.util.regex.Pattern.compile("\"live_bytes\": ?(\\d+)").matcher(json);
    if (m.find()) {
      live = Long.parseLong(m.group(1));
    }
    m = java.util.regex.Pattern
      .compile("\"org.apache.hadoop.hbase.KeyValue\": ?\\{\"instances\": ?(\\d+)").matcher(json);
    if (m.find()) {
      kv = Long.parseLong(m.group(1));
    }
    return new long[] { live, kv };
  }

  private ReplicationSourceWALReader newReader(Configuration c, ReplicationSourceManager mgr,
    String label) {
    ReplicationSource src = mock(ReplicationSource.class, withSettings().stubOnly());
    when(src.getSourceManager()).thenReturn(mgr);
    when(src.getSourceMetrics()).thenReturn(new MetricsSource("o107" + label));
    when(src.getWALFileLengthProvider()).thenReturn(log);
    when(src.getServer()).thenReturn(mock(Server.class, withSettings().stubOnly()));
    when(src.isRecovered()).thenReturn(false);
    when(src.isPeerEnabled()).thenReturn(true);
    when(src.getPeerId()).thenReturn(label);
    when(src.getQueueId()).thenReturn(label);
    return new ReplicationSourceWALReader(fs, c, logQueue, 0, e -> e, src, fakeWalGroupId);
  }

  /** Waits until totalBufferUsed > 0 is unchanged for 2 s (60 s timeout); returns it or -1. */
  private static long waitPlateau(ReplicationSourceManager mgr) throws Exception {
    long last = -1, lastChange = System.currentTimeMillis();
    long end = System.currentTimeMillis() + 60000;
    while (System.currentTimeMillis() < end) {
      long u = mgr.getTotalBufferUsed();
      if (u != last) {
        last = u;
        lastChange = System.currentTimeMillis();
      }
      if (u > 0 && System.currentTimeMillis() - lastChange >= 2000) {
        return u;
      }
      Thread.sleep(20);
    }
    return -1;
  }

  private void runCase(String label, long cap, int valueSize, int k, long quota, Integer nbCap)
    throws Exception {
    System.out.println("O107-CASE-START " + label + " t=" + System.currentTimeMillis());
    appendBig(k, valueSize);
    Configuration c = new Configuration(CONF);
    c.setLong("replication.source.size.capacity", cap);
    c.setLong(HConstants.REPLICATION_SOURCE_TOTAL_BUFFER_KEY, quota);
    if (nbCap != null) {
      c.setInt("replication.source.nb.capacity", nbCap);
    }
    ReplicationSourceManager mgr = new ReplicationSourceManager(null, null, c, null, null, null,
      null, null, null,
      mock(MetricsReplicationGlobalSourceSource.class, withSettings().stubOnly()));
    ReplicationSourceWALReader reader = newReader(c, mgr, label);
    long[] h0 = liveHeap(label + "-H0");
    reader.start();
    long p = waitPlateau(mgr);
    if (p < 0) {
      reader.setReaderRunning(false);
      reader.interrupt();
      reader.join(10000);
      throw new AssertionError("plateau not reached in 60 s for " + label);
    }
    Thread.State st = reader.getState();
    int qsize = reader.entryBatchQueue.size();
    Thread.sleep(1000);
    long p2 = mgr.getTotalBufferUsed();
    long[] h1 = liveHeap(label + "-H1");
    long p3 = mgr.getTotalBufferUsed();
    // drain, mimicking the shipper's release
    int consumed = 0, idx = 0;
    long b1Used = -1, b2Used = -1, firstEntrySize = -1;
    while (consumed < k) {
      WALEntryBatch b = reader.poll(30000);
      if (b == null) {
        break;
      }
      idx++;
      if (firstEntrySize < 0 && b.getNbEntries() > 0) {
        WAL.Entry e0 = b.getWalEntries().get(0);
        firstEntrySize = WALEntryBatch.getEntrySizeExcludeBulkLoad(e0);
      }
      if (idx == 1) {
        b1Used = b.getUsedBufferSize();
      } else if (idx == 2) {
        b2Used = b.getUsedBufferSize();
      }
      consumed += b.getNbEntries();
      System.out.println("O107-BATCH case=" + label + " idx=" + idx + " nb=" + b.getNbEntries()
        + " heap=" + b.getHeapSize() + " used=" + b.getUsedBufferSize() + " eof="
        + b.isEndOfFile());
      mgr.releaseWALEntryBatchBufferQuota(b);
    }
    reader.setReaderRunning(false);
    reader.interrupt();
    reader.join(10000);
    System.out.println("O107-RESULT case=" + label + " C=" + cap + " V=" + valueSize + " K=" + k
      + " quota=" + quota + " nbCap=" + (nbCap == null ? 25000 : nbCap) + " e=" + firstEntrySize
      + " P=" + p + " P2=" + p2 + " P3=" + p3 + " state=" + st + " qsize=" + qsize + " b1used="
      + b1Used + " b2used=" + b2Used + " H0=" + h0[0] + " H1=" + h1[0] + " KV0=" + h0[1] + " KV1="
      + h1[1] + " batches=" + idx + " consumed=" + consumed + " readerAlive=" + reader.isAlive()
      + " finalUsed=" + mgr.getTotalBufferUsed());
    System.out.println("O107-CASE-END " + label + " t=" + System.currentTimeMillis());
    if (consumed != k) {
      throw new AssertionError("entries consumed " + consumed + " != " + k + " in " + label);
    }
  }

  @Test
  public void t0Warmup() throws Exception {
    // discarded warm-up arm (A2): same workload shape, small; not judged
    runCase("W0", 1L << 20, 100_000, 60, QUOTA_NEVER, null);
  }

  @Test
  public void t1U1() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("U1", 1_048_576L, 100_000, 1000, QUOTA_NEVER, null);
  }

  @Test
  public void t2U2() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("U2", 4_194_304L, 100_000, 1000, QUOTA_NEVER, null);
  }

  @Test
  public void t3U3() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("U3", 16_777_216L, 100_000, 1000, QUOTA_NEVER, null);
  }

  @Test
  public void t4U4() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("U4", 67_108_864L, 100_000, 3000, QUOTA_NEVER, null);
  }

  @Test
  public void t5U5() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("U5", 4_194_304L, 3_000_000, 20, QUOTA_NEVER, null);
  }

  @Test
  public void t6U6() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("U6", 4_194_304L, 8_000_000, 6, QUOTA_NEVER, null);
  }

  @Test
  public void t7U7() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("U7", 67_108_864L, 100_000, 1000, 8_388_608L, null);
  }

  @Test
  public void t8U8() throws Exception {
    Assumptions.assumeFalse(INSTCHECK);
    runCase("U8", 67_108_864L, 100_000, 1000, QUOTA_NEVER, 50);
  }

  // pre-freeze instrument check only (CAPPROBE_MODE=instcheck)
  @Test
  public void t9InstcheckSize() throws Exception {
    Assumptions.assumeTrue(INSTCHECK);
    runCase("IC1", 2_097_152L, 100_000, 120, QUOTA_NEVER, null);
  }

  @Test
  public void t9InstcheckQuota() throws Exception {
    Assumptions.assumeTrue(INSTCHECK);
    runCase("IC7", 67_108_864L, 100_000, 120, 1_048_576L, null);
  }
}
