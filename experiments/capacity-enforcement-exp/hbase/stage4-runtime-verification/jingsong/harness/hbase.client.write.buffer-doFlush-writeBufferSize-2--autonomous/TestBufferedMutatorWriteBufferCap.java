package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(MediumTests.TAG)
@Tag(ClientTests.TAG)
public class TestBufferedMutatorWriteBufferCap {
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final TableName TN = TableName.valueOf("bmcap");
  private static final byte[] CF = Bytes.toBytes("f");
  private static final byte[] Q = Bytes.toBytes("q");
  private static final int N = Integer.getInteger("bmcap.n", 20000);
  private static final int VS = Integer.getInteger("bmcap.value", 1000);
  private static final byte[] V = new byte[VS];

  @BeforeAll
  public static void setUp() throws Exception {
    Bytes.random(V);
    // A1 (stage 4, 2026-12-08): print-only JVM check
    StringBuilder gc = new StringBuilder();
    for (java.lang.management.GarbageCollectorMXBean b : java.lang.management.ManagementFactory
      .getGarbageCollectorMXBeans()) gc.append(b.getName()).append(';');
    System.out.printf("BMCAP ENV java=%s maxHeap=%d gc=%s N=%d value=%d%n",
      System.getProperty("java.version"), Runtime.getRuntime().maxMemory(), gc, N, VS);
    UTIL.startMiniCluster(1);
    UTIL.createTable(TN, CF);
  }

  @AfterAll
  public static void tearDown() throws Exception {
    UTIL.shutdownMiniCluster();
  }

  private static Put put(int i) {
    return new Put(Bytes.toBytes(String.format("r%010d", i))).addColumn(CF, Q, V);
  }

  /** returns {W, m, maxAfterReturn, flushes, finalBuffer} */
  private long[] runSingle(long w) throws Exception {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    conf.setLong(ConnectionConfiguration.WRITE_BUFFER_SIZE_KEY, w);
    conf.setInt(ConnectionConfiguration.BUFFERED_MUTATOR_MAX_MUTATIONS_KEY, -1);
    conf.setLong(ConnectionConfiguration.WRITE_BUFFER_PERIODIC_FLUSH_TIMEOUT_MS, 0);
    try (Connection c = ConnectionFactory.createConnection(conf);
      BufferedMutatorImpl bm = (BufferedMutatorImpl) c.getBufferedMutator(TN)) {
      assertEquals(w, bm.getWriteBufferSize());
      long max = 0, flushes = 0, prev = 0, m = 0;
      for (int i = 0; i < N; i++) {
        Put p = put(i);
        long h = p.heapSize();
        m = Math.max(m, h);
        bm.mutate(p);
        long s = bm.getCurrentWriteBufferSize();
        if (s < prev + h) flushes++;
        max = Math.max(max, s);
        prev = s;
      }
      long fin = bm.getCurrentWriteBufferSize();
      System.out.printf("BMCAP single W=%d m=%d N=%d maxAfterReturn=%d flushes=%d final=%d%n",
        w, m, N, max, flushes, fin);
      return new long[] { w, m, max, flushes, fin };
    }
  }

  private long runThreads(long w, int t) throws Exception {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    conf.setLong(ConnectionConfiguration.WRITE_BUFFER_SIZE_KEY, w);
    AtomicLong max = new AtomicLong();
    try (Connection c = ConnectionFactory.createConnection(conf);
      BufferedMutatorImpl bm = (BufferedMutatorImpl) c.getBufferedMutator(TN)) {
      List<Thread> ts = new ArrayList<>();
      for (int k = 0; k < t; k++) {
        final int base = k * (N / t);
        Thread th = new Thread(() -> {
          try {
            for (int i = base; i < base + N / t; i++) {
              bm.mutate(put(i));
              max.accumulateAndGet(bm.getCurrentWriteBufferSize(), Math::max);
            }
          } catch (Exception e) {
            throw new RuntimeException(e);
          }
        });
        ts.add(th);
        th.start();
      }
      for (Thread th : ts) th.join();
      System.out.printf("BMCAP threads=%d W=%d m=%d N=%d maxAfterReturn=%d%n", t, w,
        put(0).heapSize(), N, max.get());
    }
    return max.get();
  }

  @Test public void w64k() throws Exception { check(runSingle(64L * 1024)); }
  @Test public void w1m() throws Exception { check(runSingle(1L << 20)); }
  @Test public void w2mDefault() throws Exception { check(runSingle(2097152L)); }
  @Test public void w8m() throws Exception { check(runSingle(8L << 20)); }
  @Test public void w0() throws Exception {
    long[] r = runSingle(0L);
    assertEquals(0L, r[2]); // every mutate flushes
  }
  @Test public void controlUnlimited() throws Exception {
    long[] r = runSingle(Long.MAX_VALUE);
    assertEquals(0L, r[3]);                       // never flushed by size
    assertTrue(r[4] >= (long) N * (r[1] - 64));   // whole workload buffered (~N*m)
  }
  @Test public void threads8w1m() throws Exception {
    long max = runThreads(1L << 20, 8);
    long m = put(0).heapSize();
    assertTrue(max <= (1L << 20) + 8 * m, "max=" + max);
  }

  private static void check(long[] r) {
    long w = r[0], m = r[1], max = r[2];
    assertTrue(max <= w, "after-return buffer " + max + " > W " + w);
    assertTrue(max > w - m, "buffer never approached W: " + max);
    assertTrue(r[3] >= ((long) N * m) / (w + m) - 1, "too few flushes: " + r[3]);
  }
}
