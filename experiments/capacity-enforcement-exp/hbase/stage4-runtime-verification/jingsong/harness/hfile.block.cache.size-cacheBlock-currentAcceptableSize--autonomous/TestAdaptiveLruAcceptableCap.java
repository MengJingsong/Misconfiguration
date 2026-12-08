/*
 * Stage-4 probe (not upstream) for case hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous,
 * order 28, unit tier B2 as amended A1-A4 (2026-12-08). Same arms, knobs and workload as the filed B2e
 * class (modes S, A, R and the ctrl arm), run in ONE ordered @Test after a discarded warm-up arm W
 * (A2: JUnit 5 does not run methods in declaration order, and heap baselines need a warm-up first).
 * Additions (A2): heap after finalization + GC, per-insert eviction observations in mode S, minSize via
 * reflection, and LruAdaptiveBlockCache.shutdown()'s NPE for thread-less caches caught and recorded.
 * Prints one machine-readable line per arm (ENV / READING / SYNC / WARMUP / DONE); analyze.py applies the
 * frozen bands of A4.
 */
package org.apache.hadoop.hbase.io.hfile;

import static org.apache.hadoop.hbase.io.ByteBuffAllocator.HEAP;

import java.lang.management.ManagementFactory;
import java.lang.ref.WeakReference;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.io.util.MemorySizeUtil;
import org.apache.hadoop.hbase.nio.ByteBuff;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestAdaptiveLruAcceptableCap {
  static final int ITEM = 64 * 1024;

  /** Reports ITEM bytes to the cache, holds none (filed B2e). */
  static final class FakeBlock implements Cacheable {
    @Override
    public long heapSize() {
      return ClassSize.align(ITEM);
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
    public void serialize(ByteBuffer d, boolean b) {
    }

    @Override
    public BlockType getBlockType() {
      return BlockType.DATA;
    }
  }

  /** Filed B2e realBlock(): an HFileBlock over a 64 KiB heap array (isSharedMem() = true: deep-cloned). */
  static HFileBlock realBlock() {
    byte[] arr = new byte[HConstants.HFILEBLOCK_HEADER_SIZE + ITEM];
    return new HFileBlock(BlockType.DATA, ITEM, ITEM, -1,
      ByteBuff.wrap(ByteBuffer.wrap(arr, 0, ITEM)), HFileBlock.FILL_HEADER, -1, 52, -1,
      new HFileContextBuilder().build(), HEAP);
  }

  static Configuration conf(String f, String acc, String min) {
    Configuration c = HBaseConfiguration.create();
    c.set(BlockCacheFactory.BLOCKCACHE_POLICY_KEY, "AdaptiveLRU");
    c.set(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, f);
    if (acc != null) {
      c.set("hbase.lru.blockcache.acceptable.factor", acc);
      c.set("hbase.lru.blockcache.min.factor", min);
    }
    return c;
  }

  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static long minSize(LruAdaptiveBlockCache c) throws Exception {
    Method m = LruAdaptiveBlockCache.class.getDeclaredMethod("minSize");
    m.setAccessible(true);
    return (Long) m.invoke(c);
  }

  static void shutdownQuietly(LruAdaptiveBlockCache c) {
    try {
      c.shutdown();
    } catch (NullPointerException e) {
      // LruAdaptiveBlockCache.shutdown() dereferences a null eviction thread (:1343; orders 24, 25, 27)
      System.out.println("SHUTDOWN_NPE");
    }
  }

  void run(String label, Configuration c, char mode) throws Exception {
    long heapMax = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax();
    long m = MemorySizeUtil.getOnHeapCacheSize(c);
    long used0 = mode == 'R' ? usedAfterGc() : 0;
    LruAdaptiveBlockCache cache = mode == 'S'
      ? new LruAdaptiveBlockCache(m, ITEM, false, c)
      : (LruAdaptiveBlockCache) BlockCacheFactory.createBlockCache(c);
    long o = cache.getCurrentSize();
    long acc = cache.acceptableSize();
    long min = minSize(cache);
    long hard = (long) (c.getFloat(LruAdaptiveBlockCache.LRU_HARD_CAPACITY_LIMIT_FACTOR_CONFIG_NAME, 1.2f)
      * acc);
    long n = 3 * m / ITEM, maxSeen = 0;
    long s = -1, crossings = 0, drops = 0, aboveAcc = 0, postMin = Long.MAX_VALUE, postMax = -1;
    long firstCross = -1;
    for (long i = 0; i < n; i++) {
      long before = cache.getCurrentSize();
      Cacheable b = mode == 'R' ? realBlock() : new FakeBlock();
      cache.cacheBlock(new BlockCacheKey("f-" + label, i * ITEM), b);
      b = null;
      long after = cache.getCurrentSize();
      if (i == 0) {
        s = after - before;
      }
      if (mode == 'S') {
        if (before + s > acc) { // this insert's newSize passed currentAcceptableSize (:550)
          crossings++;
          if (firstCross < 0) {
            firstCross = i;
          }
        }
        if (after < before) { // the size fell inside cacheBlock: the inline eviction ran
          drops++;
          postMin = Math.min(postMin, after);
          postMax = Math.max(postMax, after);
        }
        if (after > acc) {
          aboveAcc++;
        }
      }
      maxSeen = Math.max(maxSeen, after);
    }
    long afterLoop = cache.getCurrentSize();
    if (mode != 'S') { // let the eviction thread finish (it also self-wakes every 10 s)
      long deadline = System.currentTimeMillis() + 15000;
      while (System.currentTimeMillis() < deadline
        && (cache.isEvictionInProgress() || cache.getCurrentSize() > acc)) {
        Thread.sleep(100);
      }
    }
    long end = cache.getCurrentSize();
    long used1 = mode == 'R' ? usedAfterGc() : 0;
    long evictions = cache.getStats().getEvictionCount();
    long evictedBlocks = cache.getStats().getEvictedCount();
    long failed = cache.getStats().getFailedInserts();
    long blocks = cache.getBlockCount();
    int pct = cache.getCacheDataBlockPercent();
    System.out.println(String.format(
      "READING,%s,%c,heapMax=%d,m=%d,acc=%d,hard=%d,n=%d,maxSeen=%d,end=%d,"
        + "evictions=%d,failedInserts=%d,blocks=%d,heapDelta=%d,O=%d,min=%d,s=%d,afterLoop=%d,"
        + "evictedBlocks=%d,pct=%d,used0=%d,used1=%d",
      label, mode, heapMax, m, acc, hard, n, maxSeen, end, evictions, failed, blocks, used1 - used0, o,
      min, s, afterLoop, evictedBlocks, pct, used0, used1));
    if (mode == 'S') {
      System.out.println(String.format(
        "SYNC,%s,crossings=%d,firstCross=%d,drops=%d,aboveAcc=%d,postEvictMin=%d,postEvictMax=%d",
        label, crossings, firstCross, drops, aboveAcc, postMin, postMax));
    }
    if (mode == 'R') {
      WeakReference<LruAdaptiveBlockCache> wr = new WeakReference<>(cache);
      shutdownQuietly(cache);
      cache = null;
      long used2 = usedAfterGc();
      System.out.println(String.format("RELEASE,%s,used2=%d,freedOnRelease=%d,collected=%s", label,
        used2, used1 - used2, wr.get() == null));
    } else {
      shutdownQuietly(cache);
    }
  }

  void ctrlNoCap() throws Exception { // positive control, see B2h (filed)
    Configuration c = conf("0.20", null, null);
    long m = MemorySizeUtil.getOnHeapCacheSize(c);
    LruAdaptiveBlockCache cache = new LruAdaptiveBlockCache(m, ITEM, false, c);
    long o = cache.getCurrentSize();
    long n = m / 2 / ITEM; // half of maxSize: below acceptable
    for (long i = 0; i < n; i++) {
      cache.cacheBlock(new BlockCacheKey("ctl", i * ITEM), new FakeBlock());
    }
    System.out.println("READING,ctrl,S,m=" + m + ",size=" + cache.getCurrentSize() + ",evictions="
      + cache.getStats().getEvictionCount() + ",blocks=" + cache.getBlockCount() + ",n=" + n + ",O=" + o
      + ",acc=" + cache.acceptableSize());
    shutdownQuietly(cache);
  }

  @Test
  public void testAcceptableCap() throws Exception {
    System.out.println(String.format(
      "ENV,java=%s,vm=%s,maxHeap=%d,gcs=%s,ARRAY=%d,OBJECT=%d,REFERENCE=%d,PER_BLOCK_OVERHEAD=%d,"
        + "keyHeap=%d,HFileBlockFixed=%d",
      System.getProperty("java.version"), System.getProperty("java.vm.name"),
      ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax(),
      ManagementFactory.getGarbageCollectorMXBeans().stream().map(g -> g.getName())
        .reduce((a, x) -> a + "|" + x).orElse(""),
      ClassSize.ARRAY, ClassSize.OBJECT, ClassSize.REFERENCE, LruCachedBlock.PER_BLOCK_OVERHEAD,
      new BlockCacheKey("k", 0L).heapSize(), HFileBlock.FIXED_OVERHEAD));
    run("W", conf("0.10", null, null), 'R'); // discarded warm-up (A2)
    System.out.println("WARMUP done");
    run("f0.05", conf("0.05", null, null), 'S');
    run("f0.10", conf("0.10", null, null), 'S');
    run("f0.20", conf("0.20", null, null), 'S');
    run("f0.10-acc0.80", conf("0.10", "0.80", "0.70"), 'S');
    run("f0.05", conf("0.05", null, null), 'A');
    run("f0.10", conf("0.10", null, null), 'A');
    run("f0.20", conf("0.20", null, null), 'A');
    run("f0.10", conf("0.10", null, null), 'R');
    run("f0.20", conf("0.20", null, null), 'R');
    ctrlNoCap();
    System.out.println("DONE");
  }
}
