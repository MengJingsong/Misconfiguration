package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import org.apache.hbase.thirdparty.io.netty.util.HashedWheelTimer;

@Tag(SmallTests.TAG)
@Tag(ClientTests.TAG)
public class TestAsyncBufferedMutatorWriteBufferCap {
  private static final byte[] CF = Bytes.toBytes("f");
  private static final byte[] CQ = Bytes.toBytes("q");
  private static final byte[] VALUE = new byte[1000];
  private static HashedWheelTimer TIMER;

  @BeforeAll
  public static void setUp() {
    TIMER = new HashedWheelTimer();
    // A2 (1): print-only environment line
    StringBuilder gc = new StringBuilder();
    for (java.lang.management.GarbageCollectorMXBean b : java.lang.management.ManagementFactory
      .getGarbageCollectorMXBeans()) {
      gc.append(b.getName()).append(';');
    }
    boolean ea = false;
    assert ea = true;
    System.out.printf("ENV java=%s maxHeap=%d gc=%s assertions=%s%n",
      System.getProperty("java.version"), Runtime.getRuntime().maxMemory(), gc,
      ea ? "on" : "off");
  }

  @AfterAll
  public static void tearDown() { TIMER.stop(); }

  static final class Rec {
    final List<Long> batchHeaps = new ArrayList<>();
    final List<Integer> batchCounts = new ArrayList<>();
    final List<CompletableFuture<Object>> pending = new ArrayList<>();
    volatile boolean stall;
  }

  @SuppressWarnings("unchecked")
  static AsyncTable<ScanResultConsumer> mockTable(Rec rec) {
    AsyncTable<ScanResultConsumer> t = mock(AsyncTable.class);
    when(t.getName()).thenReturn(TableName.valueOf("t"));
    doAnswer(inv -> {
      List<? extends Row> actions = inv.getArgument(0);
      long heap = 0;
      for (Row r : actions) { heap += ((Mutation) r).heapSize(); }
      List<CompletableFuture<Object>> fs = new ArrayList<>(actions.size());
      synchronized (rec) {
        rec.batchHeaps.add(heap);
        rec.batchCounts.add(actions.size());
        for (int i = 0; i < actions.size(); i++) {
          CompletableFuture<Object> f = new CompletableFuture<>();
          if (rec.stall) { rec.pending.add(f); } else { f.complete(null); }
          fs.add(f);
        }
      }
      return fs;
    }).when(t).batch(anyList());
    return t;
  }

  static long buffered(AsyncBufferedMutatorImpl m) throws Exception {
    Field f = AsyncBufferedMutatorImpl.class.getDeclaredField("bufferedSize");
    f.setAccessible(true);
    m.lock.lock();
    try { return f.getLong(m); } finally { m.lock.unlock(); }
  }

  static Put put(long i) {
    return new Put(Bytes.toBytes(String.format("row-%012d", i))).addColumn(CF, CQ, VALUE);
  }

  static AsyncBufferedMutatorImpl mutator(Rec rec, long w) {
    return new AsyncBufferedMutatorImpl(TIMER, mockTable(rec), w, 0L, 10485760, -1);
  }

  /** Push totalHeap bytes of estimated heap in calls of k puts; return max bufferedSize seen. */
  static long push(AsyncBufferedMutatorImpl m, long totalHeap, int k, long[] rowCounter)
    throws Exception {
    long pushed = 0, maxBuf = 0;
    while (pushed < totalHeap) {
      List<Put> call = new ArrayList<>(k);
      for (int i = 0; i < k; i++) { call.add(put(rowCounter[0]++)); }
      for (Put p : call) { pushed += p.heapSize(); }
      m.mutate(call);
      maxBuf = Math.max(maxBuf, buffered(m));
    }
    return maxBuf;
  }

  @ParameterizedTest
  @CsvSource({ "16384,1", "16384,64", "1048576,1", "1048576,64", "8388608,1", "8388608,64",
    "67108864,1", "67108864,64" })
  public void testBufferAndBatchBoundedByWriteBuffer(long w, int k) throws Exception {
    Rec rec = new Rec();
    long h = put(0).heapSize();
    long hCall = h * k;
    long total = Math.max(8 * w, 32L * 1024 * 1024);
    AsyncBufferedMutatorImpl m = mutator(rec, w);
    long[] rows = new long[] { 0 };
    long maxBuf = push(m, total, k, rows);
    int sizeTriggered = rec.batchHeaps.size();
    long minB = Long.MAX_VALUE, maxB = 0;
    for (long b : rec.batchHeaps) { minB = Math.min(minB, b); maxB = Math.max(maxB, b); }
    int maxBatchCount = 0;
    for (int c : rec.batchCounts) { maxBatchCount = Math.max(maxBatchCount, c); }
    long calls = rows[0] / k; // A2 (2): print-only
    long callsPerBatch = (w + hCall - 1) / hCall;
    long predBatches = calls / callsPerBatch;
    m.close();
    System.out.printf("RESULT cap W=%d k=%d h=%d Hcall=%d total=%d maxBuffered=%d "
      + "sizeTriggeredBatches=%d minBatch=%d maxBatch=%d expectedBatches~%d%n", w, k, h, hCall,
      total, maxBuf, sizeTriggered, minB, maxB, total / Math.max(w, hCall));
    System.out.printf("RESULT capx W=%d k=%d calls=%d callsPerBatch=%d predBatches=%d "
      + "predMaxBuffered=%d predBatchHeap=%d maxBatchCount=%d%n", w, k, calls, callsPerBatch,
      predBatches, (callsPerBatch - 1) * hCall, callsPerBatch * hCall, maxBatchCount);
    assertTrue(maxBuf < w, "buffer left at/above W");
    assertTrue(sizeTriggered > 0);
    assertTrue(minB >= w, "size-triggered batch below W");
    assertTrue(maxB < w + hCall, "batch reached W + Hcall");
  }

  @Test
  public void testSingleLargeCallOvershoots() throws Exception {
    Rec rec = new Rec();
    long w = 1048576;
    long h = put(0).heapSize();
    int k = (int) ((16L * 1024 * 1024) / h) + 1;
    AsyncBufferedMutatorImpl m = mutator(rec, w);
    push(m, 1, k, new long[] { 0 }); // exactly one call
    System.out.printf("RESULT bigcall W=%d Hcall=%d batches=%d batchHeap=%d%n", w, h * k,
      rec.batchHeaps.size(), rec.batchHeaps.get(0));
    assertEquals(1, rec.batchHeaps.size());
    assertEquals(h * k, (long) rec.batchHeaps.get(0));
    m.close();
  }

  @Test
  public void testUncappedControl() throws Exception {
    Rec rec = new Rec();
    long w = 1L << 40;
    long total = 64L * 1024 * 1024;
    AsyncBufferedMutatorImpl m = mutator(rec, w);
    long maxBuf = push(m, total, 1, new long[] { 0 });
    int before = rec.batchHeaps.size();
    m.flush();
    System.out.printf("RESULT control W=%d total=%d maxBuffered=%d batchesBeforeFlush=%d "
      + "flushBatch=%d%n", w, total, maxBuf, before, rec.batchHeaps.get(0));
    assertEquals(0, before);
    assertTrue(maxBuf >= total);
    m.close();
  }

  @Test
  public void testStalledServerNoBackpressure() throws Exception {
    Rec rec = new Rec();
    rec.stall = true;
    long w = 1048576;
    long total = 32L * 1024 * 1024;
    AsyncBufferedMutatorImpl m = mutator(rec, w);
    long t0 = System.nanoTime();
    long[] rows = new long[] { 0 };
    long maxBuf = push(m, total, 1, rows);
    long ms = (System.nanoTime() - t0) / 1_000_000;
    long outstandingHeap = 0;
    for (long b : rec.batchHeaps) { outstandingHeap += b; }
    System.out.printf("RESULT stalled W=%d total=%d maxBuffered=%d batchesInFlight=%d "
      + "inFlightHeap=%d pendingFutures=%d loopMs=%d%n", w, total, maxBuf,
      rec.batchHeaps.size(), outstandingHeap, rec.pending.size(), ms);
    System.out.printf("RESULT stalledx calls=%d h=%d%n", rows[0], put(0).heapSize()); // A2 (3)
    assertTrue(maxBuf < w);
    rec.pending.forEach(f -> f.complete(null));
    m.close();
  }

  @Test
  public void testConfigKeyReachesMutator() throws Exception {
    Rec rec = new Rec();
    AsyncTable<ScanResultConsumer> table = mockTable(rec);
    @SuppressWarnings("unchecked")
    AsyncTableBuilder<ScanResultConsumer> tb = mock(AsyncTableBuilder.class);
    when(tb.build()).thenReturn(table);
    Configuration conf = HBaseConfiguration.create();
    long dflt = new AsyncBufferedMutatorBuilderImpl(new AsyncConnectionConfiguration(conf), tb,
      TIMER).build().getWriteBufferSize();
    conf.setLong("hbase.client.write.buffer", 3L * 1024 * 1024);
    long set = new AsyncBufferedMutatorBuilderImpl(new AsyncConnectionConfiguration(conf), tb,
      TIMER).build().getWriteBufferSize();
    System.out.printf("RESULT conf default=%d set=%d%n", dflt, set);
    assertEquals(2097152L, dflt);
    assertEquals(3L * 1024 * 1024, set);
  }
}
