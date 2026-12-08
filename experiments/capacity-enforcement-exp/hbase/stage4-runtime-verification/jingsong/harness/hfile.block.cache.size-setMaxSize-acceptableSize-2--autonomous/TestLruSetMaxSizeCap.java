/*
 * Stage-4 probe (unit tier, B2 as amended A2-A4) for
 * hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous (queue order 30).
 * Drives LruBlockCache.setMaxSize(long) (LruBlockCache.java:349-355, the check at :352) directly.
 * Prints one line per reading (ENV / ROW / POST / TB / PCTRL / WARMUP / DONE / SHUTDOWN_NPE); the frozen
 * bands are applied by analyze.py, not by assertions here (A2). The test fails only on an unexpected exception.
 */
package org.apache.hadoop.hbase.io.hfile;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.lang.management.MemoryUsage;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestLruSetMaxSizeCap {

  static final long M = 104_857_600L; // B2b: 100 MiB
  static final int BS = 65_536;

  /** B2c: Cacheable stub holding a real byte[size]; heapSize = ClassSize.align(data.length). */
  static final class Blk implements Cacheable {
    final BlockCacheKey key;
    final byte[] data;

    Blk(long off, int size) {
      key = new BlockCacheKey("f", off);
      data = new byte[size];
    }

    @Override
    public long heapSize() {
      return ClassSize.align(data.length);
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
    public void serialize(ByteBuffer b, boolean m) {
    }

    @Override
    public BlockType getBlockType() {
      return BlockType.DATA;
    }
  }

  private static void out(String s) {
    System.out.println(s);
  }

  /** B2b: the 14-argument constructor with the filed arguments. */
  static LruBlockCache newCache(long max, boolean thread) {
    return new LruBlockCache(max, BS, thread, (int) Math.ceil(1.2 * max / BS),
      LruBlockCache.DEFAULT_LOAD_FACTOR, LruBlockCache.DEFAULT_CONCURRENCY_LEVEL, 0.95f, 0.99f, 0.25f,
      0.50f, 0.25f, 1.2f, false, 16L * 1024 * 1024);
  }

  /** Same float expression as LruBlockCache.minSize() (:1160-1162). */
  static long minSizeOf(long max) {
    return (long) Math.floor(max * 0.95f);
  }

  static long accSizeOf(long max) {
    return (long) Math.floor(max * 0.99f);
  }

  /**
   * A2: TLAB-free live heap. runFinalization + System.gc() three times (200 ms sleeps), then the sum over heap
   * pools of MemoryPoolMXBean.getCollectionUsage() (usage right after the last GC that collected the pool; the
   * last one is a full GC, which collects every pool). getHeapMemoryUsage().getUsed() is printed for reference.
   */
  static long[] heapAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    long coll = 0;
    for (MemoryPoolMXBean p : ManagementFactory.getMemoryPoolMXBeans()) {
      if (p.getType() == MemoryType.HEAP) {
        MemoryUsage u = p.getCollectionUsage();
        if (u != null) {
          coll += u.getUsed();
        }
      }
    }
    return new long[] { coll, ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed() };
  }

  /** Accounted heap of the next block: measured as the size delta of inserting one block (B2c nextBlockHeap). */
  static long blockHeap() {
    LruBlockCache c = newCache(M, false);
    long s0 = c.getCurrentSize();
    c.cacheBlock(new BlockCacheKey("f", 0L), new Blk(0L, BS));
    long b = c.getCurrentSize() - s0;
    close(c, "probe-b");
    return b;
  }

  /** B2c Fill (full): insert while getCurrentSize() + b <= acceptableSize(). Returns the next offset index. */
  static int fillFull(LruBlockCache c, long b) {
    int i = 0;
    while (c.getCurrentSize() + b <= c.acceptableSize()) {
      c.cacheBlock(new BlockCacheKey("f", i * (long) BS), new Blk(i * (long) BS, BS));
      i++;
    }
    return i;
  }

  /** B2c Fill (70 %) and the A2 threaded fill (94 %): insert while getCurrentSize() < frac * max. */
  static int fillTo(LruBlockCache c, double frac, long max) {
    int i = 0;
    long target = (long) (frac * max);
    while (c.getCurrentSize() < target) {
      c.cacheBlock(new BlockCacheKey("f", i * (long) BS), new Blk(i * (long) BS, BS));
      i++;
    }
    return i;
  }

  static void close(LruBlockCache c, String tag) {
    c.clearCache();
    try {
      c.shutdown();
    } catch (NullPointerException e) {
      // LruBlockCache.shutdown() (:1198) calls evictionThread.shutdown() with no null check (A2)
      out("SHUTDOWN_NPE " + tag + " evictionThread=null");
    }
  }

  /** One Test A case: fresh cache (thread off), fill, setMaxSize((long)(r*M)), readings. */
  private void runA(String tag, double r, boolean seventy, boolean heap, boolean post, long b) throws Exception {
    LruBlockCache c = newCache(M, false);
    long ov = c.getOverhead();
    long acc0 = c.acceptableSize();
    int next = seventy ? fillTo(c, 0.70, M) : fillFull(c, b);
    long S0 = c.getCurrentSize();
    long n = c.getBlockCount();
    long fillRuns = c.getStats().getEvictionCount();
    long fillEvicted = c.getStats().getEvictedCount();
    long fillFail = c.getStats().getFailedInserts();
    long mp = (long) (r * M);
    long[] hb = heap ? heapAfterGc() : new long[] { -1, -1 };
    long runs0 = c.getStats().getEvictionCount();
    long ev0 = c.getStats().getEvictedCount();
    boolean inProg = c.isEvictionInProgress();
    long t0 = System.nanoTime();
    c.setMaxSize(mp);
    long t1 = System.nanoTime();
    long S1 = c.getCurrentSize();
    long accP = c.acceptableSize();
    long minP = minSizeOf(mp);
    long runs = c.getStats().getEvictionCount() - runs0;
    long evicted = c.getStats().getEvictedCount() - ev0;
    long count1 = c.getBlockCount();
    long[] ha = heap ? heapAfterGc() : new long[] { -1, -1 };
    long S1later = -1;
    long runsLater = -1;
    if (seventy && r > 0.708) {
      Thread.sleep(1000); // B2e: r = 0.71, insert nothing and re-read S after 1 s
      S1later = c.getCurrentSize();
      runsLater = c.getStats().getEvictionCount() - runs0;
    }
    out(String.format("ROW %s r=%s M=%d b=%d ov=%d acc0=%d S0=%d count0=%d fillRuns=%d fillEvicted=%d fillFail=%d "
      + "Mp=%d acc=%d min=%d fire=%b inProgBefore=%b S1=%d count1=%d runsDelta=%d evictedBlocks=%d callMicros=%d "
      + "maxAfter=%d S1later=%d runsLater=%d heapBefore=%d heapAfter=%d heapDrop=%d heapUsedBefore=%d "
      + "heapUsedAfter=%d freed=%d",
      tag, r, M, b, ov, acc0, S0, n, fillRuns, fillEvicted, fillFail, mp, accP, minP, S0 > accP, inProg, S1,
      count1, runs, evicted, (t1 - t0) / 1000, c.getMaxSize(), S1later, runsLater, hb[0], ha[0],
      heap ? hb[0] - ha[0] : -1, hb[1], ha[1], S0 - S1));
    if (post) {
      // A2 post-shrink load (thread off): 2 x M / 64 KiB = 3200 fresh blocks, size read after each insert
      long e0 = c.getStats().getEvictionCount();
      long f0 = c.getStats().getFailedInserts();
      long maxS = 0, maxAfterEvict = 0;
      int evictInserts = 0;
      for (int j = 0; j < 3200; j++) {
        long eb = c.getStats().getEvictionCount();
        c.cacheBlock(new BlockCacheKey("f", (next + j) * (long) BS), new Blk((next + j) * (long) BS, BS));
        long s = c.getCurrentSize();
        maxS = Math.max(maxS, s);
        if (c.getStats().getEvictionCount() > eb) {
          evictInserts++;
          maxAfterEvict = Math.max(maxAfterEvict, s);
        }
      }
      out(String.format("POST %s inserts=3200 Mp=%d acc=%d min=%d b=%d maxS=%d evictInserts=%d maxAfterEvict=%d "
        + "runs=%d failIns=%d finalS=%d finalCount=%d hard=%d",
        tag, mp, accP, minP, b, maxS, evictInserts, maxAfterEvict, c.getStats().getEvictionCount() - e0,
        c.getStats().getFailedInserts() - f0, c.getCurrentSize(), c.getBlockCount(), (long) (1.2f * accP)));
    }
    close(c, tag);
  }

  @Test
  @Order(1)
  public void fullCacheShrink() throws Exception {
    List<String> gcs = new ArrayList<>();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.add(g.getName());
    }
    long b = blockHeap();
    out(String.format("ENV java=%s maxHeap=%d gcs=%s args=%s ARRAY=%d OBJECT=%d REFERENCE=%d "
      + "CACHE_FIXED_OVERHEAD=%d PER_BLOCK_OVERHEAD=%d KEY_FIXED=%d b=%d",
      System.getProperty("java.version"), Runtime.getRuntime().maxMemory(), gcs,
      ManagementFactory.getRuntimeMXBean().getInputArguments(), ClassSize.ARRAY, ClassSize.OBJECT,
      ClassSize.REFERENCE, LruBlockCache.CACHE_FIXED_OVERHEAD, LruCachedBlock.PER_BLOCK_OVERHEAD,
      BlockCacheKey.FIXED_OVERHEAD, b));
    // A2: discarded warm-up arm W1 (the r = 0.50 procedure with heap readings and the post-shrink load)
    runA("W1", 0.50, false, true, true, b);
    out("WARMUP done");
    runA("F1.00", 1.00, false, false, false, b);
    runA("F0.98", 0.98, false, false, false, b);
    runA("F0.75", 0.75, false, false, false, b);
    runA("F0.50", 0.50, false, true, true, b);
    runA("F0.25", 0.25, false, false, false, b);
    runA("F0.10", 0.10, false, false, false, b);
    out("DONE fullCacheShrink");
  }

  @Test
  @Order(2)
  public void boundary() throws Exception {
    long b = blockHeap();
    runA("B0.71", 0.71, true, false, false, b);
    runA("B0.705", 0.705, true, false, false, b);
    out("DONE boundary");
  }

  /**
   * B2e asyncThread() as amended (A2): eviction thread on, fill to 0.94 x M (so the thread's own 10-s wake-up
   * evicts nothing before the resize), fixed phases. Treatment T: r = 0.50 (check fires). Control C:
   * M' = floor(S0 / 0.97) (check false, S0 above the new min, so only the 10-s wake-up can evict).
   */
  @Test
  @Order(3)
  public void asyncThread() throws Exception {
    long b = blockHeap();
    long[] sleeps = { 500, 2500, 4500, 6500, 8500 };
    for (String arm : new String[] { "T", "C" }) {
      for (int t = 0; t < sleeps.length; t++) {
        LruBlockCache c = newCache(M, true);
        long tc = System.nanoTime();
        while (!c.getEvictionThread().isEnteringRun()) {
          Thread.sleep(1);
        }
        long te = System.nanoTime();
        fillTo(c, 0.94, M);
        long tf = System.nanoTime();
        long S0 = c.getCurrentSize();
        long ov = c.getOverhead();
        long runsFill = c.getStats().getEvictionCount();
        long evFill = c.getStats().getEvictedCount();
        long waitMs = Math.max(0, sleeps[t] - (tf - te) / 1_000_000);
        Thread.sleep(waitMs);
        long mp = arm.equals("T") ? M / 2 : (long) Math.floor(S0 / 0.97);
        long minP = minSizeOf(mp);
        long target = minP; // S <= minSize(M') after an eviction run (A3)
        long ev0 = c.getStats().getEvictedCount();
        long t0 = System.nanoTime();
        c.setMaxSize(mp);
        long accP = c.acceptableSize();
        boolean reached = false;
        long tr = t0;
        while (System.nanoTime() - t0 < 15_000_000_000L) {
          if (c.getCurrentSize() <= target) {
            reached = true;
            tr = System.nanoTime();
            break;
          }
          Thread.sleep(10);
        }
        out(String.format("TB %s%d sleepMs=%d fillMs=%d phaseMs=%d S0=%d ov=%d b=%d Mp=%d acc=%d min=%d fire=%b "
          + "reached=%b delayMs=%.1f Send=%d evictedFill=%d runsFill=%d evicted=%d",
          arm, t + 1, sleeps[t], (tf - te) / 1_000_000, ((t0 - te) / 1_000_000) % 10_000, S0, ov, b, mp, accP,
          minP, S0 > accP, reached, reached ? (tr - t0) / 1e6 : -1.0, c.getCurrentSize(), evFill, runsFill,
          c.getStats().getEvictedCount() - ev0));
        close(c, "TB" + arm + (t + 1));
      }
    }
    out("DONE asyncThread");
  }

  /** B2e step 4: positive control, fresh cache of max 0.5 x M (thread off), 2000 blocks inserted. */
  @Test
  @Order(4)
  public void insertControl() throws Exception {
    long mp = M / 2;
    LruBlockCache c = newCache(mp, false);
    long maxS = 0;
    for (int j = 0; j < 2000; j++) {
      c.cacheBlock(new BlockCacheKey("f", j * (long) BS), new Blk(j * (long) BS, BS));
      maxS = Math.max(maxS, c.getCurrentSize());
    }
    out(String.format("PCTRL Mp=%d acc=%d min=%d inserts=2000 maxS=%d finalS=%d count=%d runs=%d evicted=%d failIns=%d",
      mp, c.acceptableSize(), minSizeOf(mp), maxS, c.getCurrentSize(), c.getBlockCount(),
      c.getStats().getEvictionCount(), c.getStats().getEvictedCount(), c.getStats().getFailedInserts()));
    close(c, "PCTRL");
    out("DONE insertControl");
  }
}
