/*
 * Stage-4 harness, case perRegionServerBufferQueueSize-put-capacity--autonomous, unit tier B2
 * (the filed B2c test as amended A2-A5, 2026-12-08). Not upstream. Copied into
 * hbase-client/src/test/java/org/apache/hadoop/hbase/client/ of the per-case source copy.
 *
 * Changes against the filed text (each one is an amendment in the case file):
 *  A2  the ClusterConnection is a java.lang.reflect.Proxy stub, not a Mockito mock (Mockito records
 *      every getRegionLocation(table, row, reload) call with its arguments and a stack-trace
 *      location and keeps them reachable, so 200,000 recorded calls would sit in deltaHeap);
 *  A3  usedAfterGc() also runs System.runFinalization() (objects pending finalization inflate a
 *      baseline); the GC name and max heap are printed (MTX-ENV) to confirm the surefire JVM;
 *  A4  release() runs in a finally block before the assertions, so a failed assertion cannot keep
 *      one parameter's queue alive into the next parameter's baseline;
 *  A5  every MTX- line is also appended to target/mtx-readings.txt, and U1 prints the worker's
 *      queue.size() and currentProcessingCount read by reflection (queued / inflight).
 *  A12 (runbook defect 1, after unit attempt 1) a @BeforeAll warm-up runs one U1-shaped cycle at N = 1000
 *      (printed as MTX-WARM, never used for a band) so that no measured baseline is the JVM's first one.
 * The assertions are the filed ones (accepted = min(N, M), buffered = accepted, scheduled = 20000).
 */
package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.atomic.AtomicInteger;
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
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@Tag(SmallTests.TAG)
@Tag(ClientTests.TAG)
public class TestHTableMultiplexerQueueCap {
  static final TableName T = TableName.valueOf("mtx");
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final int M = 200000, V = 1024;
  static final RegionInfo RI = RegionInfoBuilder.newBuilder(T).build();
  static final HRegionLocation LOC =
    new HRegionLocation(RI, ServerName.valueOf("rs1.example", 16020, 1L));

  static void out(String line) {
    System.out.println(line);
    try (PrintWriter w = new PrintWriter(new FileWriter("target/mtx-readings.txt", true))) {
      w.println(line);
    } catch (IOException e) {
      System.out.println("MTX-WARN cannot write target/mtx-readings.txt: " + e);
    }
  }

  /** A2: stub connection (no Mockito: nothing is recorded per call). */
  static ClusterConnection stubConnection(Configuration conf) {
    final ConnectionConfiguration cc = new ConnectionConfiguration(conf);
    InvocationHandler h = (proxy, m, args) -> {
      switch (m.getName()) {
        case "getConnectionConfiguration":
          return cc;
        case "getRegionLocation":
          return LOC;
        case "getConfiguration":
          return conf;
        case "hashCode":
          return System.identityHashCode(proxy);
        case "equals":
          return proxy == args[0];
        case "toString":
          return "StubClusterConnection";
        default:
          Class<?> r = m.getReturnType();
          if (r == boolean.class) return false;
          if (r == int.class) return 0;
          if (r == long.class) return 0L;
          return null;
      }
    };
    return (ClusterConnection) Proxy.newProxyInstance(ClusterConnection.class.getClassLoader(),
      new Class<?>[] { ClusterConnection.class }, h);
  }

  static HTableMultiplexer newMux(Configuration conf, int n) throws Exception {
    return new HTableMultiplexer(stubConnection(conf), conf, n);
  }

  static Put newPut(int i) {
    byte[] v = new byte[V];
    ThreadLocalRandom.current().nextBytes(v);
    return new Put(Bytes.toBytes(String.format("r%09d", i))).addColumn(F, Q, v);
  }

  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static void env() {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(b.getName()).append(';');
    }
    out(String.format("MTX-ENV maxHeap=%d gc=%s java=%s args=%s", Runtime.getRuntime().maxMemory(),
      gcs, System.getProperty("java.version"),
      ManagementFactory.getRuntimeMXBean().getInputArguments()));
  }

  static void release(HTableMultiplexer mux) throws Exception {
    for (String name : new String[] { "executor", "pool" }) {
      Field f = HTableMultiplexer.class.getDeclaredField(name);
      f.setAccessible(true);
      ((ExecutorService) f.get(mux)).shutdownNow();
    }
  }

  @SuppressWarnings("unchecked")
  static HTableMultiplexer.FlushWorker worker(HTableMultiplexer mux) throws Exception {
    Field f = HTableMultiplexer.class.getDeclaredField("serverToFlushWorkerMap");
    f.setAccessible(true);
    return ((Map<HRegionLocation, HTableMultiplexer.FlushWorker>) f.get(mux)).get(LOC);
  }

  static int inflight(HTableMultiplexer.FlushWorker w) throws Exception {
    Field f = HTableMultiplexer.FlushWorker.class.getDeclaredField("currentProcessingCount");
    f.setAccessible(true);
    return ((AtomicInteger) f.get(w)).get();
  }

  /** A12: discarded warm-up cycle (same code path as U1 at N = 1000), so every measured baseline is a steady one. */
  @BeforeAll
  public static void warmUp() throws Exception {
    env();
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, 3_600_000L);
    long base = usedAfterGc();
    HTableMultiplexer mux = newMux(conf, 1000);
    long accepted = 0;
    try {
      for (int i = 0; i < M; i++) {
        if (mux.put(T, newPut(i))) accepted++;
      }
      long delta = usedAfterGc() - base;
      out(String.format("MTX-WARM n=1000 M=%d accepted=%d base=%d deltaHeap=%d (warm-up, not a reading)",
        M, accepted, base, delta));
    } finally {
      release(mux);
    }
  }

  @ParameterizedTest
  @ValueSource(ints = { 1000, 10000, 50000, Integer.MAX_VALUE })
  public void queueCapBoundsRetainedPuts(int n) throws Exception {
    env();
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, 3_600_000L);
    long base = usedAfterGc();
    HTableMultiplexer mux = newMux(conf, n);
    long accepted = 0, rejected = 0, buffered;
    try {
      long s0 = newPut(0).heapSize();
      for (int i = 0; i < M; i++) {
        if (mux.put(T, newPut(i))) accepted++;
        else rejected++;
      }
      buffered = mux.getHTableMultiplexerStatus().getTotalBufferedCounter();
      HTableMultiplexer.FlushWorker w = worker(mux);
      int queued = w.getQueue().size(), inflightNow = inflight(w);
      long delta = usedAfterGc() - base;
      out(String.format(
        "MTX-U1 n=%d M=%d accepted=%d rejected=%d buffered=%d queued=%d inflight=%d s0=%d "
          + "base=%d deltaHeap=%d perAccepted=%.1f",
        n, M, accepted, rejected, buffered, queued, inflightNow, s0, base, delta,
        accepted == 0 ? 0.0 : (double) delta / accepted));
    } finally {
      release(mux);
    }
    assertEquals(Math.min((long) n, M), accepted);
    assertEquals(accepted, buffered);
  }

  @Test
  public void resubmitBacklogIsNotBoundedByQueueCap() throws Exception {
    env();
    int n = 1000, attempts = 50000;
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, 3_600_000L);
    conf.setInt(HTableMultiplexer.TABLE_MULTIPLEXER_MAX_RETRIES_IN_QUEUE, 20000);
    long base = usedAfterGc();
    HTableMultiplexer mux = newMux(conf, n);
    long scheduled = 0;
    try {
      mux.put(T, newPut(-1)); // creates the worker
      HTableMultiplexer.FlushWorker w = worker(mux);
      for (int i = 0; i < attempts; i++) {
        // maxAttempCount 16 -> retryCount 15; delay = 3600000 ms * RETRY_BACKOFF[0] -> stays queued
        if (w.resubmitFailedPut(new HTableMultiplexer.PutStatus(RI, newPut(i), 16), LOC)) {
          scheduled++;
        }
      }
      long delta = usedAfterGc() - base;
      out(String.format(
        "MTX-U2 n=%d attempts=%d scheduled=%d retryInQueue=%d queued=%d base=%d deltaHeap=%d",
        n, attempts, scheduled, w.getRetryInQueue().get(), w.getQueue().size(), base, delta));
    } finally {
      release(mux);
    }
    assertEquals(20000, scheduled);
  }
}
