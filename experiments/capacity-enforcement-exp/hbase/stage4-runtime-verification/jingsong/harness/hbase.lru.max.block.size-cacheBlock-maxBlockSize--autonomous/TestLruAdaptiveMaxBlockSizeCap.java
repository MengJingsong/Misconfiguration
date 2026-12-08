/*
 * Stage-4 harness, order 24: hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.
 * The case file's B2e class, as amended (A2-A4, 2026-12-08):
 *  - N_BIG = 50 big blocks per arm (A2: the 50th failed insert logs the line-509 WARN, direct disallow evidence);
 *  - each block is built and offered in a separate method (offer), so no block stays reachable from the
 *    run() frame after the loop (A3: retained-copy audit);
 *  - discarded warm-up arms before every measured arm's baseline; baselines after finalization + 3 GCs (A3);
 *  - exact accounted-size prediction printed by the test (40->50 * e, e from LruCachedBlock's own formula);
 *  - ThreadMXBean allocated bytes recorded for the big phase (secondary, transient copies);
 *  - shutdown(): LruAdaptiveBlockCache.shutdown() dereferences evictionThread, which is null when the cache is
 *    built with evictionThread=false (:1343); the NPE is caught and recorded (A4).
 * The test asserts nothing; analyze.py applies the frozen bands to the O24 lines.
 */
package org.apache.hadoop.hbase.io.hfile;

import static org.apache.hadoop.hbase.io.ByteBuffAllocator.HEAP;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.nio.ByteBuff;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestLruAdaptiveMaxBlockSizeCap {
  static final long CACHE_MAX = 512L << 20;
  static final int BIG = 4 << 20, SMALL = 64 << 10, N_BIG = 50, N_SMALL = 40;

  static HFileBlock block(int payload) {
    byte[] a = new byte[HConstants.HFILEBLOCK_HEADER_SIZE + payload];
    return new HFileBlock(BlockType.DATA, payload, payload, -1, ByteBuff.wrap(ByteBuffer.wrap(a)),
      HFileBlock.FILL_HEADER, -1, 0, -1, new HFileContextBuilder().build(), HEAP);
  }

  /** Builds one block and offers it; the block is unreachable from the caller afterwards. */
  static long offer(LruAdaptiveBlockCache c, String prefix, int i, int payload) {
    HFileBlock b = block(payload);
    long h = b.heapSize();
    c.cacheBlock(new BlockCacheKey(prefix, (long) i * payload), b);
    return h;
  }

  /** Accounted size of one cached entry, LruCachedBlock.heapSize() formula (LruCachedBlock.java:63). */
  static long entrySize(String prefix, long h) {
    BlockCacheKey k = new BlockCacheKey(prefix, 0L);
    return ClassSize.align(k.heapSize()) + ClassSize.align(h) + LruCachedBlock.PER_BLOCK_OVERHEAD;
  }

  static long heapAfterGc() {
    System.runFinalization();
    for (int i = 0; i < 3; i++) {
      System.gc();
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static long allocated() {
    return ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean())
      .getThreadAllocatedBytes(Thread.currentThread().getId());
  }

  static void close(LruAdaptiveBlockCache c, String label) {
    c.clearCache();
    try {
      c.shutdown();
      System.out.printf("O24-SHUTDOWN %s ok%n", label);
    } catch (NullPointerException e) {
      System.out.printf("O24-SHUTDOWN %s NPE (evictionThread=null)%n", label);
    }
  }

  void run(String label, Long knob, int nBig) {
    Configuration conf = HBaseConfiguration.create();
    if (knob != null) {
      conf.setLong("hbase.lru.max.block.size", knob);
    }
    LruAdaptiveBlockCache c = new LruAdaptiveBlockCache(CACHE_MAX, 64 << 10, false, conf);
    long s0 = c.getCurrentSize(), n0 = c.getBlockCount(), d0 = c.getDataBlockCount();
    long h0 = heapAfterGc();
    long a0 = allocated();
    long h = 0;
    for (int i = 0; i < nBig; i++) {
      h = offer(c, "big", i, BIG);
    }
    long a1 = allocated();
    long s1 = c.getCurrentSize(), n1 = c.getBlockCount(), d1 = c.getDataBlockCount();
    long f1 = c.getStats().getFailedInserts();
    long h1 = heapAfterGc();
    int hits = 0;
    for (int i = 0; i < nBig; i++) {
      Cacheable r = c.getBlock(new BlockCacheKey("big", (long) i * BIG), true, false, false);
      if (r != null) {
        hits++;
        r.release();
      }
    }
    long hs = 0;
    for (int i = 0; i < N_SMALL; i++) {
      hs = offer(c, "small", i, SMALL);
    }
    long s2 = c.getCurrentSize(), n2 = c.getBlockCount(), d2 = c.getDataBlockCount();
    long f2 = c.getStats().getFailedInserts();
    int hitsSmall = 0;
    for (int i = 0; i < N_SMALL; i++) {
      Cacheable r = c.getBlock(new BlockCacheKey("small", (long) i * SMALL), true, false, false);
      if (r != null) {
        hitsSmall++;
        r.release();
      }
    }
    long eBig = entrySize("big", h), eSmall = entrySize("small", hs);
    System.out.printf(
      "O24 %s knob=%s nBig=%d h=%d eBig=%d predSizeIfAll=%d dSizeBig=%d blocksBig=%d dataBlocksBig=%d"
        + " failed=%d hitsBig=%d dHeapB=%d dHeapMiB=%.2f allocBigB=%d hSmall=%d eSmall=%d"
        + " dSizeSmall=%d blocksSmall=%d dataBlocksSmall=%d failedAfterSmall=%d hitsSmall=%d"
        + " s0=%d maxSize=%d acceptable=%d%n",
      label, knob == null ? "unset" : knob.toString(), nBig, h, eBig, nBig * eBig, s1 - s0, n1 - n0,
      d1 - d0, f1, hits, h1 - h0, (h1 - h0) / 1048576.0, a1 - a0, hs, eSmall, s2 - s1, n2 - n1,
      d2 - d1, f2 - f1, hitsSmall, s0, c.getMaxSize(), (long) (c.getMaxSize() * 0.99f));
    close(c, label);
  }

  @Test
  public void sweep() {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    System.out.printf("O24-ENV maxHeap=%d gc=%s java=%s allocEnabled=%s%n",
      Runtime.getRuntime().maxMemory(), gcs, System.getProperty("java.version"),
      ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean())
        .isThreadAllocatedMemoryEnabled());
    long h = block(BIG).heapSize();
    System.out.printf("O24-H h=%d%n", h);
    // Discarded warm-up arms (A3): same workload, small N, one accepting and one rejecting.
    run("warmup-accept", null, 4);
    run("warmup-reject", 1L << 20, 4);
    run("default", null, N_BIG);
    run("eq", h, N_BIG);
    run("eqMinus1", h - 1, N_BIG);
    run("1MiB", 1L << 20, N_BIG);
    run("8MiB", 8L << 20, N_BIG);
  }
}
