package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(MediumTests.TAG)
@Tag(ClientTests.TAG)
public class TestWriteBufferCapProbe {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final TableName T = TableName.valueOf("wbcap");
  private static final byte[] CF = Bytes.toBytes("f");
  private static final byte[] CQ = Bytes.toBytes("q");
  private static final byte[] VALUE = new byte[1024];
  private static final int N = 20000;

  @BeforeAll public static void up() throws Exception {
    UTIL.startMiniCluster(1); new Random(42).nextBytes(VALUE);
    System.out.printf("WBCAP-JVM maxMemory=%d gc=%s args=%s%n", Runtime.getRuntime().maxMemory(),
      java.lang.management.ManagementFactory.getGarbageCollectorMXBeans().stream().map(b -> b.getName())
        .collect(java.util.stream.Collectors.toList()),
      java.lang.management.ManagementFactory.getRuntimeMXBean().getInputArguments()); // A2
  }
  @AfterAll public static void down() throws Exception { UTIL.shutdownMiniCluster(); }
  @BeforeEach public void mk() throws Exception { UTIL.createTable(T, CF); }
  @AfterEach public void rm() throws Exception { UTIL.deleteTable(T); }

  private static Put put(int i) {
    return new Put(Bytes.toBytes(String.format("row%08d", i))).addColumn(CF, CQ, VALUE);
  }

  private void run(String label, Long key, Long param, boolean oneList) throws Exception {
    Configuration c = new Configuration(UTIL.getConfiguration());
    if (key != null) c.setLong(ConnectionConfiguration.WRITE_BUFFER_SIZE_KEY, key);
    try (Connection conn = ConnectionFactory.createConnection(c)) {
      BufferedMutatorParams p = new BufferedMutatorParams(T);
      if (param != null) p.writeBufferSize(param);
      BufferedMutatorImpl m = (BufferedMutatorImpl) conn.getBufferedMutator(p);
      long L = m.getWriteBufferSize();
      long h = put(0).heapSize();
      AtomicLong peak = new AtomicLong();
      Thread s = new Thread(() -> {
        while (!Thread.currentThread().isInterrupted()) {
          long v = m.getCurrentWriteBufferSize();
          if (v > peak.get()) peak.set(v);
          LockSupport.parkNanos(50_000);
        }
      });
      s.setDaemon(true); s.start();
      long maxAfter = 0, minAfterFill = Long.MAX_VALUE, prev = 0; int flushes = 0;
      int n = oneList ? 4096 : N;
      if (oneList) {
        List<Mutation> l = new ArrayList<>();
        for (int i = 0; i < n; i++) l.add(put(i));
        m.mutate(l);
        maxAfter = m.getCurrentWriteBufferSize();
      } else {
        for (int i = 0; i < n; i++) {
          m.mutate(put(i));
          long cur = m.getCurrentWriteBufferSize();
          if (cur < prev) flushes++;
          if (cur > maxAfter) maxAfter = cur;
          if (flushes > 0 && cur < minAfterFill) minAfterFill = cur;
          prev = cur;
        }
      }
      s.interrupt(); s.join();
      m.close();
      System.out.printf("WBCAP %s L=%d h=%d n=%d total=%d maxAfter=%d minAfterFill=%d flushes=%d"
        + " sampledPeak=%d rows=%d%n", label, L, h, n, n * h, maxAfter,
        minAfterFill == Long.MAX_VALUE ? -1 : minAfterFill, flushes, peak.get(), UTIL.countRows(T));
      assertEquals(n, UTIL.countRows(T));
    }
  }

  @Test public void u1() throws Exception { run("U1", 65536L, null, false); }
  @Test public void u2() throws Exception { run("U2", 524288L, null, false); }
  @Test public void u3() throws Exception { run("U3", null, null, false); }
  @Test public void u4() throws Exception { run("U4", 8388608L, null, false); }
  @Test public void u5() throws Exception { run("U5", 8388608L, 65536L, false); }
  @Test public void u6() throws Exception { run("U6", 65536L, null, true); }
}
