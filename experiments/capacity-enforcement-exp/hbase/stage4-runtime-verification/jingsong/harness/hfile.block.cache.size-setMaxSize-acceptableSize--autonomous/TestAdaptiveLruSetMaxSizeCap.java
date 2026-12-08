/*
 * Stage-4 probe (unit tier, B2 as amended A2-A4) for
 * hfile.block.cache.size-setMaxSize-acceptableSize--autonomous (queue order 25).
 * Drives LruAdaptiveBlockCache.setMaxSize(long) (LruAdaptiveBlockCache.java:441-446) directly.
 * Prints one line per reading (ENV / ROW / POST / TB / WARMUP / DONE); the frozen bands are applied by analyze.py,
 * not by assertions here (A2). The test fails only on an unexpected exception.
 */
package org.apache.hadoop.hbase.io.hfile;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Tag(IOTests.TAG)
@Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestAdaptiveLruSetMaxSizeCap {
  private static final Logger LOG = LoggerFactory.getLogger(TestAdaptiveLruSetMaxSizeCap.class);

  static final long M0 = 64L * 1024 * 1024; // 67,108,864
  static final int BS = 65536;
  static final double FILL = 0.94;

  /** B2c: a Cacheable with a real 64 KiB payload. */
  static final class HeapItem implements Cacheable {
    final byte[] data = new byte[BS];

    @Override
    public long heapSize() {
      return ClassSize.align(ClassSize.ARRAY + BS) + ClassSize.align(ClassSize.OBJECT + ClassSize.REFERENCE);
    }

    @Override
    public int getSerializedLength() {
      return 0;
    }

    @Override
    public CacheableDeserializer<Cacheable> getDeserializer() {
      return null;
    }

    @Override
    public void serialize(ByteBuffer destination, boolean includeNextBlockMetadata) {
    }

    @Override
    public BlockType getBlockType() {
      return BlockType.DATA;
    }
  }

  private static void out(String s) {
    // stdout goes to the surefire -output.txt; LOG keeps the line in the test log as well
    System.out.println(s);
    LOG.info(s);
  }

  /** runFinalization + GC three times with 200 ms sleeps (B2d, A2), then heap used. */
  static long heapAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static long minSizeOf(long max) {
    return (long) Math.floor(max * 0.95f); // same expression as LruAdaptiveBlockCache.minSize()
  }

  /** Fill until the accounted size reaches 0.94 x M0 (B2c). Returns the next free key index. */
  static int fill(LruAdaptiveBlockCache c, int from) {
    int i = from;
    long target = (long) (FILL * M0);
    while (c.getCurrentSize() < target) {
      c.cacheBlock(new BlockCacheKey("f", i * (long) BS), new HeapItem());
      i++;
    }
    return i;
  }

  static void close(LruAdaptiveBlockCache c, String tag) {
    c.clearCache();
    try {
      c.shutdown();
    } catch (NullPointerException e) {
      // LruAdaptiveBlockCache.shutdown() calls evictionThread.shutdown() without a null check (A2)
      out("SHUTDOWN_NPE " + tag + " evictionThread=null");
    }
  }

  private static Configuration conf() {
    return HBaseConfiguration.create();
  }

  /** One Test A case (B2e step 1): fresh cache, fill, setMaxSize(M'), readings. */
  private void runA(String tag) throws Exception {
    LruAdaptiveBlockCache c = new LruAdaptiveBlockCache(M0, BS, false, conf());
    long ov = c.getOverhead();
    long acc0 = c.acceptableSize();
    int next = fill(c, 0);
    long F = c.getCurrentSize();
    long n = c.getBlockCount();
    long b = (F - ov) / n;
    long bRem = (F - ov) % n;
    long evRuns0 = c.getStats().getEvictionCount();
    long evicted0 = c.getStats().getEvictedCount();
    long fail0 = c.getStats().getFailedInserts();
    long mp;
    String k = tag.startsWith("W") ? "K4" : tag;
    switch (k) {
      case "K0": mp = M0; break;
      case "K1": mp = (long) Math.ceil(F / 0.99) + 2 * b; break;
      case "K2": mp = (long) Math.floor(F / 0.99) - 2 * b; break;
      case "K3": mp = M0 / 2; break;
      case "K4": mp = M0 / 4; break;
      case "K5": mp = (long) (0.05 * M0); break;
      case "K6": mp = 2 * M0; break;
      default: throw new IllegalArgumentException(tag);
    }
    boolean heap = k.equals("K4");
    long heapBefore = heap ? heapAfterGc() : -1;
    long sizeBeforeCall = c.getCurrentSize();
    long t0 = System.nanoTime();
    c.setMaxSize(mp);
    long t1 = System.nanoTime();
    long sizeAfter = c.getCurrentSize();
    long accP = c.acceptableSize();
    long minP = minSizeOf(mp);
    long evRuns = c.getStats().getEvictionCount() - evRuns0;
    long evicted = c.getStats().getEvictedCount() - evicted0;
    long countAfter = c.getBlockCount();
    long heapAfter = heap ? heapAfterGc() : -1;
    out(String.format("ROW %s M0=%d F=%d n=%d b=%d bRem=%d ov=%d acc0=%d fillEvRuns=%d fillEvicted=%d fillFail=%d "
        + "Mp=%d accP=%d minP=%d fire=%b sizeBeforeCall=%d sizeAfter=%d count=%d evRuns=%d evicted=%d "
        + "callMicros=%d maxAfter=%d heapBefore=%d heapAfter=%d heapDrop=%d freed=%d",
      tag, M0, F, n, b, bRem, ov, acc0, evRuns0, evicted0, fail0, mp, accP, minP, F > accP, sizeBeforeCall,
      sizeAfter, countAfter, evRuns, evicted, (t1 - t0) / 1000, c.getMaxSize(), heapBefore, heapAfter,
      heap ? heapBefore - heapAfter : -1, F - sizeAfter));
    if (heap) {
      // B2c post-shrink load: 2 x M0 / 64 KiB = 2048 fresh items, size read after each insert
      long ev0 = c.getStats().getEvictionCount();
      long maxSize = 0, maxAfterEvict = 0, minAfterEvict = Long.MAX_VALUE;
      int evictInserts = 0;
      for (int j = 0; j < 2048; j++) {
        long evBefore = c.getStats().getEvictionCount();
        c.cacheBlock(new BlockCacheKey("f", (next + j) * (long) BS), new HeapItem());
        long s = c.getCurrentSize();
        maxSize = Math.max(maxSize, s);
        if (c.getStats().getEvictionCount() > evBefore) {
          evictInserts++;
          maxAfterEvict = Math.max(maxAfterEvict, s);
          minAfterEvict = Math.min(minAfterEvict, s);
        }
      }
      out(String.format("POST %s inserts=2048 Mp=%d accP=%d minP=%d ov=%d b=%d maxSize=%d evictInserts=%d "
          + "maxAfterEvict=%d minAfterEvict=%d evRuns=%d failIns=%d finalSize=%d finalCount=%d hard=%d",
        tag, mp, accP, minP, ov, b, maxSize, evictInserts, maxAfterEvict, minAfterEvict,
        c.getStats().getEvictionCount() - ev0, c.getStats().getFailedInserts() - fail0, c.getCurrentSize(),
        c.getBlockCount(), (long) (1.2f * accP)));
    }
    close(c, tag);
  }

  @Test
  @Order(1)
  public void caseA() throws Exception {
    java.util.List<String> gcs = new java.util.ArrayList<>();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.add(g.getName());
    }
    out(String.format("ENV java=%s maxHeap=%d gcs=%s args=%s ARRAY=%d OBJECT=%d REFERENCE=%d "
        + "CHM=%d CHM_ENTRY=%d CHM_SEGMENT=%d CACHE_FIXED_OVERHEAD=%d PER_BLOCK_OVERHEAD=%d KEY_FIXED=%d",
      System.getProperty("java.version"), Runtime.getRuntime().maxMemory(), gcs,
      ManagementFactory.getRuntimeMXBean().getInputArguments(), ClassSize.ARRAY, ClassSize.OBJECT,
      ClassSize.REFERENCE, ClassSize.CONCURRENT_HASHMAP, ClassSize.CONCURRENT_HASHMAP_ENTRY,
      ClassSize.CONCURRENT_HASHMAP_SEGMENT, LruAdaptiveBlockCache.CACHE_FIXED_OVERHEAD,
      LruCachedBlock.PER_BLOCK_OVERHEAD, BlockCacheKey.FIXED_OVERHEAD));
    // discarded warm-up arm (A2): the K4 procedure once, readings tagged W and not banded
    runA("W1");
    out("WARMUP done");
    for (String k : new String[] { "K0", "K1", "K2", "K3", "K4", "K5", "K6" }) {
      runA(k);
    }
    out("DONE caseA");
  }

  /** Test B (B2e step 1, A2): eviction thread on, fixed phases, treatment M0/2 and control floor(F/0.97). */
  @Test
  @Order(2)
  public void caseB() throws Exception {
    long[] sleeps = { 500, 2500, 4500, 6500, 8500 };
    for (String arm : new String[] { "T", "C" }) {
      for (int t = 0; t < sleeps.length; t++) {
        LruAdaptiveBlockCache c = new LruAdaptiveBlockCache(M0, BS, true, conf());
        long tc = System.nanoTime();
        while (!c.getEvictionThread().isEnteringRun()) {
          Thread.sleep(1);
        }
        long te = System.nanoTime();
        fill(c, 0);
        long tf = System.nanoTime();
        long F = c.getCurrentSize();
        long n = c.getBlockCount();
        long ov = c.getOverhead();
        long b = (F - ov) / n;
        long evRuns0 = c.getStats().getEvictionCount();
        long evicted0 = c.getStats().getEvictedCount();
        Thread.sleep(sleeps[t]);
        long mp = arm.equals("T") ? M0 / 2 : (long) Math.floor(F / 0.97);
        long target = minSizeOf(mp) + ov + b;
        long accP;
        long t0 = System.nanoTime();
        c.setMaxSize(mp);
        accP = c.acceptableSize();
        boolean reached = false;
        long tr = t0;
        while (System.nanoTime() - t0 < 15_000_000_000L) {
          if (c.getCurrentSize() <= target) {
            reached = true;
            tr = System.nanoTime();
            break;
          }
          Thread.sleep(5);
        }
        out(String.format("TB %s%d sleepMs=%d fillMs=%d phaseMs=%d F=%d n=%d b=%d ov=%d Mp=%d accP=%d fire=%b "
            + "target=%d reached=%b delayMs=%.1f sizeEnd=%d enterMs=%d evRunsAfterFill=%d evictedFill=%d evRunsAfter=%d evicted=%d",
          arm, t + 1, sleeps[t], (tf - te) / 1_000_000, ((t0 - te) / 1_000_000) % 10_000, F, n, b, ov, mp, accP,
          F > accP, target, reached, reached ? (tr - t0) / 1e6 : -1.0, c.getCurrentSize(), (te - tc) / 1_000_000, evRuns0,
          evicted0, c.getStats().getEvictionCount() - evRuns0, c.getStats().getEvictedCount() - evicted0));
        close(c, "TB" + arm + (t + 1));
      }
    }
    out("DONE caseB");
  }
}
