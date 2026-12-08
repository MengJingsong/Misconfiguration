/*
 * Stage-4 probe (capacity-enforcement-exp, HBase, order 20):
 * hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous, unit tier B2 (as amended A1-A4).
 * Not upstream code. Copied into hbase-common/src/test/java/org/apache/hadoop/hbase/io/ of a per-case source copy.
 *
 * One looping @Test (A2): a discarded warm-up arm first, then U0..U6 (phases 1-3), the concurrency phase for the U2
 * and U3 settings, and the positive-direction control PC (cap 1000, demand 200). Every allocator is built through the
 * public ByteBuffAllocator.create(conf, true). Prints one line per case/phase ("ROW ...", read by analyze.py);
 * the test itself asserts nothing about the bands (analyze.py applies the frozen bands) and fails only on an
 * unexpected exception.
 */
package org.apache.hadoop.hbase.io;

import java.lang.management.BufferPoolMXBean;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.nio.ByteBuff;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RPCTests.TAG)
@Tag(SmallTests.TAG)
public class TestMaxBufferCountCap {

  private static final int BS = 66560;
  private static final String KEY = "hbase.server.allocator.max.buffer.count";
  private static final String ALIAS = "hbase.ipc.server.reservoir.initial.max";

  private static BufferPoolMXBean directPool() {
    for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
      if ("direct".equals(b.getName())) {
        return b;
      }
    }
    throw new IllegalStateException("no direct BufferPoolMXBean");
  }

  private static final BufferPoolMXBean DIRECT = directPool();

  private static String maxDirect() {
    try {
      return String.valueOf(Class.forName("sun.misc.VM").getMethod("maxDirectMemory").invoke(null));
    } catch (Exception e) {
      return "n/a";
    }
  }

  private static void settle() {
    System.gc();
    System.runFinalization();
    System.gc();
  }

  private static Configuration confKey(int n) {
    Configuration c = new Configuration(false);
    c.setInt(KEY, n);
    return c;
  }

  private static final class Held {
    final List<ByteBuff> list = new ArrayList<>();
    int direct, heap;

    void add(ByteBuff b) {
      list.add(b);
      for (ByteBuffer nb : b.nioByteBuffers()) {
        if (nb.isDirect()) {
          direct++;
        } else {
          heap++;
        }
      }
    }

    void releaseAll() {
      for (ByteBuff b : list) {
        b.release();
      }
      list.clear();
      direct = 0;
      heap = 0;
    }
  }

  private static String state(ByteBuffAllocator a, long d0, long c0) {
    return "used=" + a.getUsedBufferCount() + " total=" + a.getTotalBufferCount() + " poolBytes="
      + a.getPoolAllocationBytes() + " heapBytes=" + a.getHeapAllocationBytes() + " dD="
      + (DIRECT.getMemoryUsed() - d0) + " dCount=" + (DIRECT.getCount() - c0);
  }

  /** Phases 1-3 of B2c for one setting. tag WARMUP is the discarded warm-up arm (A2). */
  private static void runCase(String tag, Configuration conf, int expectN) {
    settle();
    long d0 = DIRECT.getMemoryUsed();
    long c0 = DIRECT.getCount();
    System.out.println("ROW " + tag + " phase=0 D0=" + d0 + " C0=" + c0 + " t=" + System.currentTimeMillis());
    ByteBuffAllocator a = ByteBuffAllocator.create(conf, true);
    Held p1 = new Held();
    Held p2 = new Held();
    try {
      int n = a.getTotalBufferCount();
      int k = n + 50;
      System.out.println("ROW " + tag + " phase=created N=" + n + " expectN=" + expectN + " class="
        + a.getClass().getName() + " reservoir=" + a.isReservoirEnabled() + " bufSize=" + a.getBufferSize()
        + " " + state(a, d0, c0));
      // Phase 1: K = N + 50 single buffers, all held.
      for (int i = 0; i < k; i++) {
        p1.add(a.allocateOneBuffer());
      }
      System.out.println("ROW " + tag + " phase=1 N=" + n + " K=" + k + " heldDirect=" + p1.direct
        + " heldHeap=" + p1.heap + " " + state(a, d0, c0));
      // Phase 2: 5 x allocate(10 x 66560), held.
      long heapBefore = a.getHeapAllocationBytes();
      StringBuilder shapes = new StringBuilder();
      for (int i = 0; i < 5; i++) {
        ByteBuff b = a.allocate(10 * BS);
        int dir = 0, hp = 0;
        StringBuilder caps = new StringBuilder();
        for (ByteBuffer nb : b.nioByteBuffers()) {
          if (nb.isDirect()) {
            dir++;
          } else {
            hp++;
          }
          caps.append(nb.capacity()).append('/');
        }
        shapes.append(i).append(':').append(dir).append('d').append(hp).append('h').append(':').append(caps)
          .append(',');
        p2.add(b);
      }
      System.out.println("ROW " + tag + " phase=2 N=" + n + " p2Direct=" + p2.direct + " p2Heap=" + p2.heap
        + " heapDelta=" + (a.getHeapAllocationBytes() - heapBefore) + " shapes=" + shapes + " "
        + state(a, d0, c0));
      // Phase 3: release everything, then K single buffers again, held.
      p1.releaseAll();
      p2.releaseAll();
      long poolBefore = a.getPoolAllocationBytes();
      heapBefore = a.getHeapAllocationBytes();
      System.out.println("ROW " + tag + " phase=released N=" + n + " " + state(a, d0, c0));
      for (int i = 0; i < k; i++) {
        p1.add(a.allocateOneBuffer());
      }
      System.out.println("ROW " + tag + " phase=3 N=" + n + " K=" + k + " heldDirect=" + p1.direct
        + " heldHeap=" + p1.heap + " poolDelta=" + (a.getPoolAllocationBytes() - poolBefore) + " heapDelta="
        + (a.getHeapAllocationBytes() - heapBefore) + " " + state(a, d0, c0));
    } finally {
      p1.releaseAll();
      p2.releaseAll();
      a.clean();
      settle();
      System.out.println("ROW " + tag + " phase=clean dD=" + (DIRECT.getMemoryUsed() - d0) + " dCount="
        + (DIRECT.getCount() - c0));
    }
  }

  /** Concurrency phase of B2c step 4: 16 threads x 2000 iterations of allocate(3 x 66560) + release. */
  private static void runConcurrent(String tag, int n) throws InterruptedException {
    settle();
    long d0 = DIRECT.getMemoryUsed();
    long c0 = DIRECT.getCount();
    System.out.println("ROW " + tag + " phase=0 D0=" + d0 + " C0=" + c0);
    final ByteBuffAllocator a = ByteBuffAllocator.create(confKey(n), true);
    final CountDownLatch start = new CountDownLatch(1);
    final AtomicLong maxSeen = new AtomicLong();
    final AtomicLong errors = new AtomicLong();
    List<Thread> ts = new ArrayList<>();
    try {
      for (int t = 0; t < 16; t++) {
        Thread th = new Thread(() -> {
          try {
            start.await();
            for (int i = 0; i < 2000; i++) {
              ByteBuff b = a.allocate(3 * BS);
              long u = a.getUsedBufferCount();
              maxSeen.accumulateAndGet(u, Math::max);
              b.release();
            }
          } catch (Throwable e) {
            errors.incrementAndGet();
            e.printStackTrace();
          }
        });
        ts.add(th);
        th.start();
      }
      start.countDown();
      for (Thread th : ts) {
        th.join();
      }
      System.out.println("ROW " + tag + " phase=conc N=" + n + " threads=16 iters=2000 maxUsedSeen=" + maxSeen.get()
        + " errors=" + errors.get() + " free=" + a.getFreeBufferCount() + " " + state(a, d0, c0));
    } finally {
      a.clean();
      settle();
      System.out.println("ROW " + tag + " phase=clean dD=" + (DIRECT.getMemoryUsed() - d0) + " dCount="
        + (DIRECT.getCount() - c0));
    }
  }

  /** Positive-direction control (B2h): cap 1000, demand K = 200 single buffers (phase 1 only). */
  private static void runPositive(String tag, int n, int k) {
    settle();
    long d0 = DIRECT.getMemoryUsed();
    long c0 = DIRECT.getCount();
    System.out.println("ROW " + tag + " phase=0 D0=" + d0 + " C0=" + c0);
    ByteBuffAllocator a = ByteBuffAllocator.create(confKey(n), true);
    Held p1 = new Held();
    try {
      for (int i = 0; i < k; i++) {
        p1.add(a.allocateOneBuffer());
      }
      System.out.println("ROW " + tag + " phase=1 N=" + a.getTotalBufferCount() + " K=" + k + " heldDirect="
        + p1.direct + " heldHeap=" + p1.heap + " " + state(a, d0, c0));
    } finally {
      p1.releaseAll();
      a.clean();
      settle();
      System.out.println("ROW " + tag + " phase=clean dD=" + (DIRECT.getMemoryUsed() - d0) + " dCount="
        + (DIRECT.getCount() - c0));
    }
  }

  @Test
  public void testMaxBufferCountCap() throws Exception {
    Runtime rt = Runtime.getRuntime();
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    System.out.println("ENV java.version=" + System.getProperty("java.version") + " maxHeap=" + rt.maxMemory()
      + " maxDirect=" + maxDirect() + " gc=" + gcs + " pageAlign="
      + System.getProperty("sun.nio.PageAlignDirectMemory") + " inputArgs="
      + ManagementFactory.getRuntimeMXBean().getInputArguments());
    // Discarded warm-up arm (A2): same workload, cap 2.
    runCase("WARMUP", confKey(2), 2);
    System.out.println("WARMUP done");
    runCase("U0", confKey(0), 0);
    runCase("U1", confKey(1), 1);
    runCase("U2", confKey(10), 10);
    runCase("U3", confKey(100), 100);
    Configuration u4 = new Configuration(false);
    u4.setInt("hbase.regionserver.handler.count", 10);
    runCase("U4", u4, 620);
    runCase("U5", new Configuration(false), 1860);
    Configuration u6 = HBaseConfiguration.create();
    u6.set(ALIAS, "37");
    System.out.println("ROW U6 phase=conf aliasGet=" + u6.get(ALIAS) + " keyGet=" + u6.get(KEY));
    runCase("U6", u6, 37);
    runConcurrent("CU2", 10);
    runConcurrent("CU3", 100);
    runPositive("PC", 1000, 200);
    System.out.println("DONE");
  }
}
