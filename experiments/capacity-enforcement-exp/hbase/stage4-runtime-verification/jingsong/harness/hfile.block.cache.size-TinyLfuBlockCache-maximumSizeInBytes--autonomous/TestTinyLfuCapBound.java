/*
 * Stage-4 probe (not upstream) for hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous,
 * queue order 32. The filed B2e class, as amended A2 (2026-12-08): ONE ordered @Test (JUnit 5 does not order
 * separate methods), a discarded warm-up arm first, TLAB-free heap readings (the JVM's own
 * DiagnosticCommand gcClassHistogram "Total", after runFinalization + System.gc), and no band assertions
 * inside the test (bands are applied by analyze.py from the printed lines, so a missed band never stops
 * the later arms). Lives in package org.apache.hadoop.hbase.io.hfile to reach TinyLfuBlockCache.cache.
 *
 * Output lines (stdout -> surefire *-output.txt):
 *   ENV,...                         JVM, GC, heap max, NCPU, ClassSize constants
 *   SAMPLE,<arm>,i=,cs=,bc=,ev=     every 256 inserts, WITHOUT cleanUp (B2d)
 *   READING,<arm>,k=v,...           final values after cleanUp + quiescence, heap readings
 *   WARMUP done / DONE
 */
package org.apache.hadoop.hbase.io.hfile;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.Executor;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils.HFileBlockPair;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestTinyLfuCapBound {

  private static final long MiB = 1L << 20;
  private static final int BLOCK = 65536;
  private static final long MAX_BLOCK = 16L * MiB;
  private static final Random RND = new Random(32);

  private static void out(String s) {
    System.out.println(s);
    System.out.flush();
  }

  private static long heapMax() {
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax();
  }

  private static void quiesce() throws InterruptedException {
    ForkJoinPool.commonPool().awaitQuiescence(10, TimeUnit.SECONDS);
    Thread.sleep(100);
    ForkJoinPool.commonPool().awaitQuiescence(10, TimeUnit.SECONDS);
  }

  /** TLAB-free live-heap reading: the JVM's GC.class_histogram (forces a full GC), Total and [B rows. */
  private static long[] histogram() throws Exception {
    quiesce();
    for (int i = 0; i < 2; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    MBeanServer s = ManagementFactory.getPlatformMBeanServer();
    ObjectName on = new ObjectName("com.sun.management:type=DiagnosticCommand");
    String h = (String) s.invoke(on, "gcClassHistogram", new Object[] { new String[0] },
      new String[] { String[].class.getName() });
    long total = -1, bytesB = -1;
    for (String l : h.split("\n")) {
      String t = l.trim();
      String[] p = t.split("\\s+");
      if (t.startsWith("Total") && p.length >= 3) {
        total = Long.parseLong(p[2]);
      } else if (p.length == 4 && p[3].equals("[B")) {
        bytesB = Long.parseLong(p[2]);
      }
    }
    return new long[] { total, bytesB };
  }

  private static HFileBlockPair one() {
    return CacheTestUtils.generateHFileBlocks(BLOCK, 1)[0];
  }

  /**
   * One arm (B2c/B2d as amended A2/A3). load = 4.0 (4 x M of inserts, phase 2 on) or 0.5 (under-cap
   * control, phase 2 off).
   */
  private void arm(String label, Supplier<TinyLfuBlockCache> factory, double load, boolean phase2,
    String extra) throws Exception {
    long[] h0 = histogram();
    long hmBefore = heapMax();
    TinyLfuBlockCache cache = factory.get();
    long hmAfter = heapMax();
    long m = cache.size();
    // w: weight of one cached clone (B2c)
    HFileBlockPair first = one();
    long origHeap = first.block.heapSize();
    cache.cacheBlock(first.blockName, first.block);
    first = null;
    cache.cache.cleanUp();
    quiesce();
    long w = cache.getCurrentSize();
    long n = load >= 1.0 ? (long) Math.ceil(load * m / (double) w) : (long) Math.floor(load * m / (double) w);
    long inserts = 1;
    int ringLen = phase2 ? (int) (n / 4) : 0;
    BlockCacheKey[] ring = new BlockCacheKey[Math.max(ringLen, 1)];
    long maxCs = w, maxBc = 1, samples = 0, samplesOverM = 0, samplesOver105 = 0;
    for (long i = 1; i < n; i++) {
      HFileBlockPair p = one();
      cache.cacheBlock(p.blockName, p.block);
      inserts++;
      if (phase2 && i >= n - ringLen) {
        ring[(int) (i - (n - ringLen))] = p.blockName;
      }
      if (inserts % 256 == 0) {
        long cs = cache.getCurrentSize();
        long bc = cache.getBlockCount();
        long ev = cache.getStats().getEvictionCount();
        maxCs = Math.max(maxCs, cs);
        maxBc = Math.max(maxBc, bc);
        samples++;
        if (cs > m) {
          samplesOverM++;
        }
        if (cs > 1.05 * m) {
          samplesOver105++;
        }
        out("SAMPLE," + label + ",i=" + inserts + ",cs=" + cs + ",bc=" + bc + ",ev=" + ev);
      }
    }
    long reads = 0, hits = 0, inserts2 = 0;
    if (phase2) {
      // re-read a random 25% of the last N/4 keys, then insert another N/4 new blocks (B2c phase 2)
      for (int k = 0; k < ringLen; k++) {
        if (RND.nextInt(4) == 0 && ring[k] != null) {
          reads++;
          Cacheable c = cache.getBlock(ring[k], true, false, true);
          if (c != null) {
            hits++;
            c.release();
          }
        }
      }
      for (long i = 0; i < ringLen; i++) {
        HFileBlockPair p = one();
        cache.cacheBlock(p.blockName, p.block);
        inserts++;
        inserts2++;
        if (inserts % 256 == 0) {
          long cs = cache.getCurrentSize();
          long bc = cache.getBlockCount();
          long ev = cache.getStats().getEvictionCount();
          maxCs = Math.max(maxCs, cs);
          maxBc = Math.max(maxBc, bc);
          samples++;
          if (cs > m) {
            samplesOverM++;
          }
          if (cs > 1.05 * m) {
            samplesOver105++;
          }
          out("SAMPLE," + label + ",i=" + inserts + ",cs=" + cs + ",bc=" + bc + ",ev=" + ev);
        }
      }
    }
    ring = null;
    // end of the arm: forced maintenance, then wait for the asynchronous removal notifications
    cache.cache.cleanUp();
    quiesce();
    long waitMs = 0;
    while (waitMs < 10000 && cache.getStats().getEvictionCount() + cache.getBlockCount() != inserts) {
      Thread.sleep(50);
      waitMs += 50;
      cache.cache.cleanUp();
    }
    long cs = cache.getCurrentSize();
    long size = cache.size();
    long bc = cache.getBlockCount();
    long ev = cache.getStats().getEvictionCount();
    long evd = cache.getStats().getEvictedCount();
    long[] h1 = histogram();
    long cs2 = cache.getCurrentSize();
    long bc2 = cache.getBlockCount();
    cache.shutdown();
    cache = null;
    long[] h2 = histogram();
    out("READING," + label + extra + ",m=" + m + ",size=" + size + ",hmBefore=" + hmBefore + ",hmAfter="
      + hmAfter + ",w=" + w + ",origHeap=" + origHeap + ",n=" + n + ",inserts=" + inserts + ",inserts2="
      + inserts2 + ",reads=" + reads + ",hits=" + hits + ",cs=" + cs + ",bc=" + bc + ",ev=" + ev
      + ",evicted=" + evd + ",maxCs=" + maxCs + ",maxBc=" + maxBc + ",samples=" + samples
      + ",samplesOverM=" + samplesOverM + ",samplesOver105=" + samplesOver105 + ",waitMs=" + waitMs
      + ",csAtHeap=" + cs2 + ",bcAtHeap=" + bc2 + ",heap0=" + h0[0] + ",heap1=" + h1[0] + ",heap2="
      + h2[0] + ",heapDelta=" + (h1[0] - h0[0]) + ",heapFreed=" + (h1[0] - h2[0]) + ",bytes0=" + h0[1]
      + ",bytes1=" + h1[1] + ",bytesDelta=" + (h1[1] - h0[1]));
  }

  private static Supplier<TinyLfuBlockCache> direct(long m, Executor ex) {
    return () -> new TinyLfuBlockCache(m, BLOCK, MAX_BLOCK, ex);
  }

  private static Supplier<TinyLfuBlockCache> conf(float f, String memorySize) {
    return () -> {
      Configuration c = HBaseConfiguration.create();
      c.set("hfile.block.cache.policy", "TinyLFU");
      c.setFloat("hfile.block.cache.size", f);
      if (memorySize != null) {
        c.set("hfile.block.cache.memory.size", memorySize);
      }
      BlockCache bc = BlockCacheFactory.createBlockCache(c);
      out("FACTORY,f=" + f + ",memory.size=" + memorySize + ",class=" + bc.getClass().getName());
      return (TinyLfuBlockCache) bc;
    };
  }

  @Test
  public void capBound() throws Exception {
    List<String> gcs = new ArrayList<>();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.add(g.getName());
    }
    out("ENV,java=" + System.getProperty("java.version") + ",gc=" + String.join("+", gcs) + ",heapMax="
      + heapMax() + ",ncpu=" + Runtime.getRuntime().availableProcessors() + ",commonPoolParallelism="
      + ForkJoinPool.getCommonPoolParallelism() + ",ARRAY=" + ClassSize.ARRAY + ",OBJECT="
      + ClassSize.OBJECT + ",REFERENCE=" + ClassSize.REFERENCE + ",HFileBlock.FIXED_OVERHEAD="
      + HFileBlock.FIXED_OVERHEAD + ",MULTI_BYTE_BUFFER_HEAP_SIZE="
      + HFileBlock.MULTI_BYTE_BUFFER_HEAP_SIZE + ",caffeine="
      + com.github.benmanes.caffeine.cache.Caffeine.class.getPackage().getImplementationVersion()
      + ",args=" + String.join(" ", ManagementFactory.getRuntimeMXBean().getInputArguments()).replace(',', ';'));
    Executor fjp = ForkJoinPool.commonPool();
    Executor sync = Runnable::run;
    // discarded warm-up arm (A2): same workload, small
    arm("W", direct(8 * MiB, fjp), 4.0, true, ",kind=warmup");
    out("WARMUP done");
    // Test A: the line-93 operand directly, M in {8, 32, 128} MiB x {commonPool, Runnable::run}
    for (long mm : new long[] { 8, 32, 128 }) {
      arm("A" + mm + "F", direct(mm * MiB, fjp), 4.0, true, ",kind=direct,exec=commonPool");
      arm("A" + mm + "S", direct(mm * MiB, sync), 4.0, true, ",kind=direct,exec=sync");
    }
    // Test B: configuration path, f in {0.02, 0.05, 0.10}
    arm("B002", conf(0.02f, null), 4.0, true, ",kind=conf,f=0.02");
    arm("B005", conf(0.05f, null), 4.0, true, ",kind=conf,f=0.05");
    arm("B010", conf(0.10f, null), 4.0, true, ",kind=conf,f=0.10");
    // Test B precedence: f = 0.10 with hfile.block.cache.memory.size = 67108864
    arm("P", conf(0.10f, "67108864"), 4.0, true, ",kind=precedence,f=0.10");
    // under-cap control (B2h): 0.5 x M, M = 32 MiB, commonPool
    arm("CTRL", direct(32 * MiB, fjp), 0.5, false, ",kind=ctrl,exec=commonPool");
    out("DONE");
  }
}
