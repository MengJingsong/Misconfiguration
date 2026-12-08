/*
 * Stage-4 probe (not upstream) for case
 * hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous, order 27, unit tier B2
 * as amended A1-A4 (2026-12-08). Drives LruAdaptiveBlockCache.cacheBlock directly with 64 KiB items that carry a
 * real 65,536-byte payload (A2), over the hard-limit factor f, in three modes:
 *   S = stalled eviction (evict() overridden to free nothing), N = normal synchronous eviction (no override in effect),
 *   C = 16 concurrent inserters, stalled, 10 repetitions.
 * Prints one machine-readable line per arm (ENV / ROW / CREP / DONE); analyze.py applies the frozen bands.
 * Arms run in a fixed order in ONE @Test, after a discarded warm-up arm W (A2: heap baselines only after a warm-up).
 */
package org.apache.hadoop.hbase.io.hfile;

import java.lang.management.ManagementFactory;
import java.lang.ref.WeakReference;
import java.nio.ByteBuffer;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestLruAdaptiveHardLimit {

  static final long MAX = 10L * 1024 * 1024; // maxSize = 10,485,760
  static final int BLK = 64 * 1024; // item payload = 65,536 B
  static final int N = 400; // items per arm
  static final String HF = "hf";

  /** A cache whose evict() can be stalled; counts evict() calls (each call = one eviction request). */
  static final class Probe {
    final LruAdaptiveBlockCache cache;
    final AtomicLong evictCalls = new AtomicLong();

    Probe(float f, final boolean stall) {
      final AtomicLong calls = evictCalls;
      cache = new LruAdaptiveBlockCache(MAX, BLK, /* evictionThread */ false,
        (int) Math.ceil(1.2 * MAX / BLK), 0.75f, 16, 0.95f, 0.99f, 0.25f, 0.50f, 0.25f, f, false,
        16L << 20, Integer.MAX_VALUE, 500L, 0.01f) {
        @Override
        long evict() {
          calls.incrementAndGet();
          return stall ? 0L : super.evict();
        }
      };
    }
  }

  /** Cacheable like TestLruAdaptiveBlockCache.CachedItem, but holding a real payload of BLK bytes. */
  static final class Item implements Cacheable {
    final BlockCacheKey key;
    final byte[] payload;

    Item(int i) {
      key = new BlockCacheKey(HF, i * (long) BLK);
      payload = new byte[BLK];
      payload[i % BLK] = (byte) i;
    }

    @Override
    public long heapSize() {
      return ClassSize.align(BLK);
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

  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(100);
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static void shutdownQuietly(LruAdaptiveBlockCache c) {
    try {
      c.shutdown();
    } catch (NullPointerException e) {
      // LruAdaptiveBlockCache.shutdown() dereferences a null eviction thread (known, order 25);
      // the stats executor was already shut down before the NPE.
      System.out.println("SHUTDOWN_NPE");
    }
  }

  /** One single-threaded arm. heap = measure retained heap of the cache after GC. */
  static void arm(String label, String mode, float f, boolean heap) throws Exception {
    long base = heap ? usedAfterGc() : -1;
    Probe p = new Probe(f, "S".equals(mode));
    LruAdaptiveBlockCache c = p.cache;
    long o = c.getCurrentSize();
    long ov = c.getOverhead();
    long acc = c.acceptableSize();
    long h = (long) (f * acc); // the operand as computed at LruAdaptiveBlockCache.java:523
    long b = -1, max = o, firstFail = -1, sizeAtFirstFail = -1;
    int exactSteps = 0, kSteps = 0;
    for (int i = 0; i < N; i++) {
      long before = c.getCurrentSize();
      long failBefore = c.getStats().getFailedInserts();
      Item it = new Item(i);
      c.cacheBlock(it.key, it, false);
      it = null;
      long after = c.getCurrentSize();
      long failAfter = c.getStats().getFailedInserts();
      if (i == 0) {
        b = after - before;
      }
      if (failAfter == failBefore && after - before == b) {
        exactSteps++;
      }
      if (failAfter == failBefore) {
        kSteps++;
      }
      if (failAfter > failBefore && firstFail < 0) {
        firstFail = i;
        sizeAtFirstFail = before;
      }
      max = Math.max(max, after);
    }
    long fin = c.getCurrentSize();
    long count = c.getBlockCount();
    long failed = c.getStats().getFailedInserts();
    long evicted = c.getStats().getEvictedCount();
    long evictionRuns = c.getStats().getEvictionCount();
    // which keys are cached
    int cachedKeys = 0, cachedPrefix = 0;
    boolean prefix = true;
    for (int i = 0; i < N; i++) {
      boolean in = c.containsBlock(new BlockCacheKey(HF, i * (long) BLK));
      if (in) {
        cachedKeys++;
      }
      if (prefix && in) {
        cachedPrefix++;
      } else {
        prefix = false;
      }
    }
    int pct = c.getCacheDataBlockPercent();
    long bExpect = ClassSize.align(new BlockCacheKey(HF, 0L).heapSize()) + ClassSize.align(BLK)
      + LruCachedBlock.PER_BLOCK_OVERHEAD;
    long evictCalls = p.evictCalls.get();
    long withCache = -1, released = -1;
    boolean collected = false;
    if (heap) {
      withCache = usedAfterGc();
      WeakReference<LruAdaptiveBlockCache> wr = new WeakReference<>(c);
      shutdownQuietly(c);
      c = null;
      p = null;
      released = usedAfterGc();
      collected = wr.get() == null;
    } else {
      shutdownQuietly(c);
    }
    System.out.println(String.format(
      "ROW %s mode=%s f=%s O=%d OV=%d A=%d H=%d B=%d Bexp=%d final=%d max=%d count=%d failed=%d evicted=%d "
        + "evictionRuns=%d evictCalls=%d firstFail=%d sizeAtFirstFail=%d okInserts=%d exactSteps=%d "
        + "cachedKeys=%d cachedPrefix=%d pct=%d base=%d withCache=%d released=%d retained=%d collected=%s",
      label, mode, f, o, ov, acc, h, b, bExpect, fin, max, count, failed, evicted, evictionRuns,
      evictCalls, firstFail, sizeAtFirstFail, kSteps, exactSteps, cachedKeys,
      cachedPrefix, pct, base, withCache, released, heap ? withCache - released : -1, collected));
  }

  /** Mode C: 16 threads x 25 distinct items, stalled eviction, f = 1.2, started together on a latch. */
  static void concurrent(int rep) throws Exception {
    final float f = 1.2f;
    final Probe p = new Probe(f, true);
    final LruAdaptiveBlockCache c = p.cache;
    long o = c.getCurrentSize();
    long acc = c.acceptableSize();
    long h = (long) (f * acc);
    final int threads = 16, per = 25;
    final CountDownLatch start = new CountDownLatch(1);
    // payloads are created before the latch so that the threads only call cacheBlock
    final Item[][] items = new Item[threads][per];
    for (int t = 0; t < threads; t++) {
      for (int j = 0; j < per; j++) {
        items[t][j] = new Item(t * per + j);
      }
    }
    Thread[] ts = new Thread[threads];
    for (int t = 0; t < threads; t++) {
      final int tt = t;
      ts[t] = new Thread(() -> {
        try {
          start.await();
        } catch (InterruptedException e) {
          return;
        }
        for (int j = 0; j < per; j++) {
          c.cacheBlock(items[tt][j].key, items[tt][j], false);
          items[tt][j] = null;
        }
      });
      ts[t].start();
    }
    start.countDown();
    for (Thread t : ts) {
      t.join();
    }
    long fin = c.getCurrentSize();
    long count = c.getBlockCount();
    long b = ClassSize.align(new BlockCacheKey(HF, 0L).heapSize()) + ClassSize.align(BLK)
      + LruCachedBlock.PER_BLOCK_OVERHEAD;
    System.out.println(String.format(
      "CREP %d f=%s O=%d A=%d H=%d B=%d final=%d count=%d failed=%d evicted=%d overshoot=%d "
        + "finalCheck=%d",
      rep, f, o, acc, h, b, fin, count, c.getStats().getFailedInserts(),
      c.getStats().getEvictedCount(), fin - h, o + count * b));
    shutdownQuietly(c);
  }

  @Test
  public void testHardLimit() throws Exception {
    System.out.println(String.format(
      "ENV java=%s vm=%s maxHeap=%d gcs=%s ARRAY=%d OBJECT=%d REFERENCE=%d PER_BLOCK_OVERHEAD=%d "
        + "keyHeap=%d",
      System.getProperty("java.version"), System.getProperty("java.vm.name"),
      Runtime.getRuntime().maxMemory(),
      ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((a, x) -> a + "|" + x).orElse(""),
      ClassSize.ARRAY, ClassSize.OBJECT, ClassSize.REFERENCE, LruCachedBlock.PER_BLOCK_OVERHEAD,
      new BlockCacheKey(HF, 0L).heapSize()));
    arm("W", "S", 1.0f, true); // discarded warm-up (A2)
    System.out.println("WARMUP done");
    arm("S0.5", "S", 0.5f, true);
    arm("S1.0", "S", 1.0f, true);
    arm("S1.2", "S", 1.2f, true);
    arm("S2.0", "S", 2.0f, true);
    arm("N0.5", "N", 0.5f, true);
    arm("N1.2", "N", 1.2f, true);
    arm("N2.0", "N", 2.0f, true);
    for (int r = 1; r <= 10; r++) {
      concurrent(r);
    }
    System.out.println("DONE");
  }
}
