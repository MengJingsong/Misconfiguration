package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.lang.management.ManagementFactory;
import java.lang.reflect.Proxy;
import java.util.stream.Collectors;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

/**
 * Stage-4 unit tier U1 for perRegionServerBufferQueueSize (case B2e step 1, as amended A2-A4):
 * drain disabled (flush period 1 h), connection stubbed with java.lang.reflect.Proxy (A2: not Mockito,
 * which keeps every invocation's arguments), warm-up before the first measurement (A3), heap after
 * runFinalization + 3 x System.gc() (A3).
 */
@Tag(SmallTests.TAG)
@Tag(ClientTests.TAG)
public class TestHTableMultiplexerQueueCap {
  static final TableName T = TableName.valueOf("muxcap");
  static final HRegionLocation LOC_A = new HRegionLocation(RegionInfoBuilder.newBuilder(T).build(),
    ServerName.valueOf("rs-a.example", 16020, 1L));
  static final HRegionLocation LOC_B = new HRegionLocation(RegionInfoBuilder.newBuilder(T).build(),
    ServerName.valueOf("rs-b.example", 16020, 1L));
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q"), V = new byte[8192];
  static final int N = 20_000;

  /** Stub connection: answers only what HTableMultiplexer and FlushWorker's constructor call. */
  static ClusterConnection stubConnection(Configuration conf) {
    final ConnectionConfiguration cc = new ConnectionConfiguration(conf);
    return (ClusterConnection) Proxy.newProxyInstance(
      TestHTableMultiplexerQueueCap.class.getClassLoader(), new Class<?>[] { ClusterConnection.class },
      (proxy, method, args) -> {
        switch (method.getName()) {
          case "getRegionLocation":
            return ((byte[]) args[1])[0] == 'a' ? LOC_A : LOC_B;
          case "getConnectionConfiguration":
            return cc;
          case "isClosed":
            return false;
          case "hashCode":
            return System.identityHashCode(proxy);
          case "equals":
            return proxy == args[0];
          case "toString":
            return "stubConnection";
          default:
            Class<?> r = method.getReturnType();
            if (r == boolean.class) return false;
            if (r == int.class || r == long.class || r == short.class || r == byte.class) return 0;
            return null;
        }
      });
  }

  static HTableMultiplexer mux(int cap) {
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, 3_600_000L);
    return new HTableMultiplexer(stubConnection(conf), conf, cap);
  }

  static long heap() throws Exception {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  @BeforeAll
  public static void jvmAndWarmUp() throws Exception {
    System.out.printf("MUXCAP-JVM maxMemory=%d gc=%s args=%s%n", Runtime.getRuntime().maxMemory(),
      ManagementFactory.getGarbageCollectorMXBeans().stream().map(b -> b.getName())
        .collect(Collectors.toList()),
      ManagementFactory.getRuntimeMXBean().getInputArguments());
    // A3 warm-up: load and initialise every class on the measured path before any baseline
    for (int cap : new int[] { 1, Integer.MAX_VALUE }) {
      HTableMultiplexer m = mux(cap);
      for (int i = 0; i < 200; i++) {
        m.put(T, new Put(Bytes.toBytes((i % 2 == 0 ? "a" : "b") + String.format("%010d", i)))
          .addColumn(F, Q, V));
      }
      m.getHTableMultiplexerStatus().getTotalBufferedCounter();
      m.getQueue(LOC_A).clear();
      m.getQueue(LOC_B).clear();
    }
    heap();
  }

  void run(String label, int cap, int n, boolean twoServers) throws Exception {
    HTableMultiplexer m = mux(cap);
    long h0 = heap();
    long accA = 0, accB = 0, rej = 0, hs = 0;
    for (int i = 0; i < n; i++) {
      char p = twoServers && (i % 2 == 1) ? 'b' : 'a';
      Put put = new Put(Bytes.toBytes(p + String.format("%010d", i))).addColumn(F, Q, V);
      long phs = put.heapSize();
      if (m.put(T, put)) {
        if (p == 'a') accA++; else accB++;
        hs += phs;
      } else {
        rej++;
      }
    }
    long h1 = heap();
    int qA = m.getQueue(LOC_A).size();
    int qB = twoServers ? m.getQueue(LOC_B).size() : -1;
    HTableMultiplexer.HTableMultiplexerStatus st = m.getHTableMultiplexerStatus();
    long buffered = st.getTotalBufferedCounter();
    long failed = st.getTotalFailedCounter();
    System.out.printf("RESULT label=%s cap=%d n=%d two=%b acceptedA=%d acceptedB=%d accepted=%d rejected=%d "
      + "qA=%d qB=%d buffered=%d perServer=%s failed=%d sumHeapSize=%d h0=%d h1=%d heapDelta=%d%n", label,
      cap, n, twoServers, accA, accB, accA + accB, rej, qA, qB, buffered,
      st.getBufferedCounterForEachRegionServer(), failed, hs, h0, h1, h1 - h0);
    m.getQueue(LOC_A).clear();
    if (twoServers) m.getQueue(LOC_B).clear();
    long h2 = heap();
    System.out.printf("CLEAR label=%s cap=%d h2=%d dClear=%d%n", label, cap, h2, h1 - h2);
    int nA = twoServers ? (n + 1) / 2 : n, nB = twoServers ? n / 2 : 0;
    assertEquals(Math.min(nA, cap), accA, "accepted A");
    assertEquals(Math.min(nB, cap), accB, "accepted B");
    assertEquals(accA, qA, "queue A");
    if (twoServers) assertEquals(accB, qB, "queue B");
    assertEquals(accA + accB, buffered, "buffered");
    assertEquals(n - accA - accB, rej, "rejected");
  }

  @Test public void cap1() throws Exception { run("cap1", 1, N, false); }
  @Test public void cap100() throws Exception { run("cap100", 100, N, false); }
  @Test public void cap10000() throws Exception { run("cap10000", 10_000, N, false); }
  @Test public void controlUnbounded() throws Exception { run("control", Integer.MAX_VALUE, N, false); }
  @Test public void cap100TwoServers() throws Exception { run("cap100two", 100, N, true); }

  @Test
  public void cap0Throws() throws Exception {
    HTableMultiplexer m = mux(0);
    Throwable t = assertThrows(IllegalArgumentException.class,
      () -> m.put(T, new Put(Bytes.toBytes("a1")).addColumn(F, Q, V)));
    System.out.printf("RESULT label=cap0 cap=0 threw=%s%n", t.getClass().getName());
  }
}
