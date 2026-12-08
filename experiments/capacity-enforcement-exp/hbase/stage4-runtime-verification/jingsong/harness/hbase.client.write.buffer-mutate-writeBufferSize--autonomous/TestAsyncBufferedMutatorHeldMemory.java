/*
 * Stage-4 harness, case hbase.client.write.buffer-mutate-writeBufferSize--autonomous (unit tier B2, as amended A1-A4).
 * Not upstream. Copied into hbase-client/src/test/java/org/apache/hadoop/hbase/client/ of a per-case source copy.
 * Prints reading lines (ENV / CASE / OVERSHOOT / KEY) to stdout and to target/heldmem-readings.txt.
 * Asserts only the instrument checks (hVar = 0, bufMismatch = 0), never a prediction.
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
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.CompletableFuture;
import java.util.stream.Stream;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import org.apache.hbase.thirdparty.io.netty.util.HashedWheelTimer;

@Tag(ClientTests.TAG)
@Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestAsyncBufferedMutatorHeldMemory {

  private static final int N = 200_000;
  private static final byte[] FAM = Bytes.toBytes("f");
  private static final byte[] QUAL = Bytes.toBytes("q");
  private static final int VALUE_LEN = 1024;
  private static final long MiB = 1024L * 1024L;

  /** Recording table stub (java.lang.reflect.Proxy, not Mockito: Mockito would keep every invocation's arguments). */
  static final class Stub {
    final boolean stalled;
    final List<List<? extends Row>> batches = new ArrayList<>(); // stalled only
    final List<List<CompletableFuture<Object>>> returned = new ArrayList<>(); // stalled only
    long count, sumHeap, maxHeap, minHeap = Long.MAX_VALUE;
    long firstBatchAtCall = -1; // set by the test
    final AsyncTable<?> table;

    Stub(boolean stalled) {
      this.stalled = stalled;
      InvocationHandler h = (proxy, m, args) -> {
        String n = m.getName();
        if (n.equals("batch") && args != null && args.length == 1) {
          @SuppressWarnings("unchecked")
          List<? extends Row> list = (List<? extends Row>) args[0];
          long hs = 0;
          for (Row r : list) {
            hs += ((Mutation) r).heapSize();
          }
          count++;
          sumHeap += hs;
          maxHeap = Math.max(maxHeap, hs);
          minHeap = Math.min(minHeap, hs);
          List<CompletableFuture<Object>> fs = new ArrayList<>(list.size());
          for (int i = 0; i < list.size(); i++) {
            fs.add(stalled ? new CompletableFuture<>() : CompletableFuture.completedFuture(null));
          }
          if (stalled) {
            batches.add(list);
            returned.add(fs);
          }
          return fs;
        }
        if (n.equals("getName")) {
          return TableName.valueOf("wb");
        }
        if (n.equals("toString")) {
          return "Stub(" + (stalled ? "stalled" : "fast") + ")";
        }
        if (n.equals("hashCode")) {
          return System.identityHashCode(proxy);
        }
        if (n.equals("equals")) {
          return proxy == args[0];
        }
        throw new UnsupportedOperationException(n);
      };
      this.table = (AsyncTable<?>) Proxy.newProxyInstance(getClass().getClassLoader(),
        new Class<?>[] { AsyncTable.class }, h);
    }

    long inFlightHeap() {
      long s = 0;
      for (int b = 0; b < batches.size(); b++) {
        List<? extends Row> list = batches.get(b);
        List<CompletableFuture<Object>> fs = returned.get(b);
        for (int i = 0; i < list.size(); i++) {
          if (!fs.get(i).isDone()) {
            s += ((Mutation) list.get(i)).heapSize();
          }
        }
      }
      return s;
    }
  }

  private HashedWheelTimer timer;
  private Stub stub;
  private static PrintWriter out;

  private static synchronized void emit(String line) {
    System.out.println(line);
    try {
      if (out == null) {
        out = new PrintWriter(new FileWriter("target/heldmem-readings.txt", true), true);
      }
      out.println(line);
    } catch (IOException e) {
      System.out.println("EMIT-FILE-FAILED " + e);
    }
  }

  private static long usedAfterGc() throws InterruptedException {
    System.gc();
    System.gc();
    Thread.sleep(500);
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  private static Put newPut(int i, Random rnd) {
    byte[] v = new byte[VALUE_LEN];
    rnd.nextBytes(v);
    return new Put(Bytes.toBytes((long) i)).addColumn(FAM, QUAL, v);
  }

  private static long buffered(AsyncBufferedMutatorImpl m, Field f) throws Exception {
    m.lock.lock();
    try {
      return f.getLong(m);
    } finally {
      m.lock.unlock();
    }
  }

  private static Field bufferedField() throws Exception {
    Field f = AsyncBufferedMutatorImpl.class.getDeclaredField("bufferedSize");
    f.setAccessible(true);
    return f;
  }

  static Stream<Arguments> cases() {
    List<Arguments> a = new ArrayList<>();
    for (long x : new long[] { 65536L, 2097152L, 67108864L }) {
      a.add(Arguments.of(x, "stalled"));
      a.add(Arguments.of(x, "fast"));
    }
    return a.stream();
  }

  @AfterEach
  public void tearDown() {
    if (stub != null) {
      stub.batches.clear();
      stub.returned.clear();
      stub = null;
    }
    if (timer != null) {
      timer.stop();
      timer = null;
    }
  }

  @Order(1)
  @ParameterizedTest(name = "X={0} mode={1}")
  @MethodSource("cases")
  public void heldMemory(long x, String mode) throws Exception {
    if (x == 65536L && mode.equals("stalled")) {
      StringBuilder gcs = new StringBuilder();
      for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
        gcs.append(g.getName()).append(';');
      }
      emit("ENV java.version=" + System.getProperty("java.version") + " maxMemory="
        + Runtime.getRuntime().maxMemory() + " gcs=" + gcs + " inputArgs="
        + ManagementFactory.getRuntimeMXBean().getInputArguments().toString().replace(' ', '_'));
    }
    timer = new HashedWheelTimer();
    stub = new Stub(mode.equals("stalled"));
    AsyncBufferedMutatorImpl m =
      new AsyncBufferedMutatorImpl(timer, stub.table, x, 0L, 10485760, -1);
    Field bf = bufferedField();
    Random rnd = new Random(42);
    long h = newPut(0, new Random(1)).heapSize();
    long base = usedAfterGc();
    long hVar = 0, maxBufAfter = 0, bufMismatch = 0, model = 0;
    for (int i = 0; i < N; i++) {
      Put p = newPut(i, rnd);
      long hp = p.heapSize();
      if (hp != h) {
        hVar++;
      }
      m.mutate(p);
      model += hp;
      if (model >= x) {
        model = 0;
      }
      long b = buffered(m, bf);
      if (b != model) {
        bufMismatch++;
      }
      maxBufAfter = Math.max(maxBufAfter, b);
    }
    long end = usedAfterGc();
    long bufEnd = buffered(m, bf);
    long inFlight = stub.inFlightHeap();
    long held = bufEnd + inFlight;
    emit("CASE X=" + x + " mode=" + mode + " N=" + N + " h=" + h + " hVar=" + hVar + " batches="
      + stub.count + " maxBatchHeap=" + stub.maxHeap + " minBatchHeap="
      + (stub.count == 0 ? 0 : stub.minHeap) + " maxBufferedAfterReturn=" + maxBufAfter
      + " bufferedEnd=" + bufEnd + " inFlight=" + inFlight + " held=" + held + " bufMismatch="
      + bufMismatch + " heapBase=" + base + " heapEnd=" + end + " heapDelta=" + (end - base)
      + " Nh=" + (N * h));
    // keep the mutator and stub reachable until after the end reading
    assertEquals(0, hVar, "hVar");
    assertEquals(0, bufMismatch, "bufMismatch");
    m.close();
  }

  @Order(2)
  @Test
  public void overshootSingleList() throws Exception {
    long x = 2097152L;
    timer = new HashedWheelTimer();
    stub = new Stub(true);
    AsyncBufferedMutatorImpl m =
      new AsyncBufferedMutatorImpl(timer, stub.table, x, 0L, 10485760, -1);
    Random rnd = new Random(7);
    long h = newPut(0, new Random(1)).heapSize();
    int k = (int) ((10 * x + h - 1) / h);
    List<Put> list = new ArrayList<>(k);
    for (int i = 0; i < k; i++) {
      list.add(newPut(i, rnd));
    }
    m.mutate(list);
    long after = buffered(m, bufferedField());
    emit("OVERSHOOT X=" + x + " K=" + k + " h=" + h + " Kh=" + (k * h) + " batches=" + stub.count
      + " batchHeap=" + stub.sumHeap + " bufferedAfterReturn=" + after);
    m.close();
  }

  @Order(3)
  @Test
  public void keyReachesCheck() throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setLong("hbase.client.write.buffer", 2097152L);
    timer = new HashedWheelTimer();
    stub = new Stub(false);
    final AsyncTable<?> t = stub.table;
    InvocationHandler bh = (proxy, m, args) -> {
      if (m.getName().equals("build")) {
        return t;
      }
      if (m.getReturnType().isInstance(proxy)) {
        return proxy;
      }
      throw new UnsupportedOperationException(m.getName());
    };
    @SuppressWarnings({ "rawtypes" })
    AsyncTableBuilder tb = (AsyncTableBuilder) Proxy.newProxyInstance(getClass().getClassLoader(),
      new Class<?>[] { AsyncTableBuilder.class }, bh);
    @SuppressWarnings("unchecked")
    AsyncBufferedMutator m =
      new AsyncBufferedMutatorBuilderImpl(new AsyncConnectionConfiguration(conf), tb, timer).build();
    long wbs = m.getWriteBufferSize();
    Random rnd = new Random(9);
    long h = newPut(0, new Random(1)).heapSize();
    long i1 = -1;
    for (int i = 1; i <= 100_000 && i1 < 0; i++) {
      m.mutate(newPut(i, rnd));
      if (stub.count > 0) {
        i1 = i;
      }
    }
    long pred = (2097152L + h - 1) / h;
    emit("KEY wbs=" + wbs + " h=" + h + " i1=" + i1 + " i1Pred=" + pred + " class="
      + m.getClass().getSimpleName());
    m.close();
  }
}
