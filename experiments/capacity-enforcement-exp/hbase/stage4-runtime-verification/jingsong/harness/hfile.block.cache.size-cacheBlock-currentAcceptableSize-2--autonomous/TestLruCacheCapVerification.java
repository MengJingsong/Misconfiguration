/*
 * Stage-4 probe (unit tier, B2 as amended A2-A4) for
 * hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous (queue order 31).
 * The filed B2e class (U0-U3), restructured as ONE ordered @Test (A2): ENV, a discarded warm-up arm W,
 * then U0, U1 (f = 0.05/0.10/0.20), U2 (a = 0.50/0.75/0.99, eviction thread off), U3 (16 threads), DONE.
 * Changes against the filed text (all A2): live heap = class-histogram Total (DiagnosticCommand
 * gcClassHistogram, a full GC, TLAB-free) after runFinalization + System.gc() x3; the filed MemoryMXBean
 * reading is printed too (mx*), not banded; U2 counts crossings of acceptable / size drops per insert;
 * shutdown() NPE of a thread-less cache is caught; extra fields (min, overhead, blockCount, evictedCount).
 * It asserts nothing: every reading is printed and the frozen bands are applied by analyze.py.
 */
package org.apache.hadoop.hbase.io.hfile;

import static org.apache.hadoop.hbase.io.ByteBuffAllocator.HEAP;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.io.util.MemorySizeUtil;
import org.apache.hadoop.hbase.nio.ByteBuff;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(MediumTests.TAG)
public class TestLruCacheCapVerification {
  static final int PAYLOAD = 64 * 1024;

  /** As filed (B2e): a real on-heap DATA HFileBlock, built as in TestLruBlockCache. */
  static HFileBlock block() {
    byte[] arr = new byte[HConstants.HFILEBLOCK_HEADER_SIZE + PAYLOAD];
    return new HFileBlock(BlockType.DATA, PAYLOAD, PAYLOAD, -1,
      ByteBuff.wrap(ByteBuffer.wrap(arr, 0, PAYLOAD)), HFileBlock.FILL_HEADER, -1, 52, -1,
      new HFileContextBuilder().build(), HEAP);
  }

  /** A2: TLAB-free live heap = Total of a live class histogram (forces a full GC). */
  static long histTotal() throws Exception {
    MBeanServer s = ManagementFactory.getPlatformMBeanServer();
    ObjectName on = new ObjectName("com.sun.management:type=DiagnosticCommand");
    String out = (String) s.invoke(on, "gcClassHistogram", new Object[] { new String[0] },
      new String[] { String[].class.getName() });
    for (String line : out.split("\n")) {
      if (line.startsWith("Total")) {
        String[] p = line.trim().split("\\s+");
        return Long.parseLong(p[2]);
      }
    }
    return -1;
  }

  /** {histogram Total, MemoryMXBean used (filed instrument, recorded only)}. */
  static long[] live() throws Exception {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    long mx = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
    long h = histTotal();
    return new long[] { h, mx };
  }

  static void r(String fmt, Object... a) {
    System.out.println("READING " + String.format(fmt, a));
  }

  static void p(String s) {
    System.out.println(s);
  }

  static long heapMax() {
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax();
  }

  static long minOf(long m, float f) {
    return (long) Math.floor(m * f);
  }

  static void close(LruBlockCache c, String tag) {
    try {
      c.shutdown();
    } catch (NullPointerException e) {
      // LruBlockCache.shutdown() (:1198) dereferences a null evictionThread (A2)
      p("SHUTDOWN_NPE " + tag);
    }
    c.clearCache();
  }

  /**
   * As filed: insert until cumulative offered heap >= factor*maxSize. Returns {peakAfterCall, b, inserted,
   * crossings, drops, postDropMax, postDropMin, violations}. A crossing is an insert whose before + b exceeds
   * acceptable (line 445 fires); a drop is an insert after which the size is lower than before it.
   */
  static long[] fill(LruBlockCache c, String tag, double factor, boolean assertAcceptable, long bKnown) {
    long m = c.getMaxSize(), a = c.acceptableSize(), peak = 0, b = bKnown, offered = 0;
    long crossings = 0, drops = 0, pdMax = Long.MIN_VALUE, pdMin = Long.MAX_VALUE, viol = 0;
    int i = 0;
    while (offered < factor * m) {
      long before = c.getCurrentSize();
      c.cacheBlock(new BlockCacheKey(tag, (long) i * PAYLOAD), block());
      long after = c.getCurrentSize();
      if (b < 0) {
        b = after - before;
      }
      if (before + b > a) {
        crossings++;
      }
      if (after < before) {
        drops++;
        pdMax = Math.max(pdMax, after);
        pdMin = Math.min(pdMin, after);
      }
      peak = Math.max(peak, after);
      offered += b;
      i++;
      if (assertAcceptable && after > a) {
        viol++;
        r("%s VIOLATION after-call size %d > acceptable %d at i=%d", tag, after, a, i);
      }
    }
    return new long[] { peak, b, i, crossings, drops, pdMax, pdMin, viol };
  }

  /** U1 arm (filed u1CacheSizeKnob body) for one fraction. */
  static void u1(String label, String fs, double mainFactor) throws Exception {
    float f = Float.parseFloat(fs);
    Configuration conf = HBaseConfiguration.create();
    conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, f);
    long[] base = live();
    long heapMax = heapMax();
    long refM = MemorySizeUtil.getOnHeapCacheSize(conf);
    BlockCache bc = BlockCacheFactory.createBlockCache(conf);
    LruBlockCache c = (LruBlockCache) bc;
    long m = c.getMaxSize(), a = c.acceptableSize(), hard = (long) (1.2f * a), min = minOf(m, 0.95f);
    long overhead = c.getOverhead();
    AtomicBoolean stop = new AtomicBoolean();
    AtomicLong sampled = new AtomicLong();
    Thread s = new Thread(() -> {
      while (!stop.get()) {
        sampled.accumulateAndGet(c.getCurrentSize(), Math::max);
      }
    });
    s.setDaemon(true);
    s.start();
    long t0 = System.nanoTime();
    long[] half = fill(c, label + "ctl-" + fs, 0.5, false, -1);
    long tHalf = (System.nanoTime() - t0) / 1_000_000;
    r("%s f=%s CONTROL halfFill size=%d evictions=%d evicted=%d blocks=%d inserted=%d b=%d overhead=%d ms=%d",
      label, fs, c.getCurrentSize(), c.getStats().getEvictionCount(), c.getStats().getEvictedCount(),
      c.getBlockCount(), half[2], half[1], overhead, tHalf);
    long[] res = fill(c, label + "-" + fs, mainFactor, false, -1);
    long atEnd = c.getCurrentSize();
    Thread.sleep(12_000); // > EvictionThread 10 s periodic wait
    stop.set(true);
    s.join();
    long settled = c.getCurrentSize();
    long blocks = c.getBlockCount();
    long[] after = live();
    r("%s f=%s heapMax=%d refM=%d maxSize=%d acceptable=%d min=%d hard=%d b=%d inserted=%d halfInserted=%d "
      + "peakAfterCall=%d peakSampled=%d atEnd=%d settled=%d liveDelta=%d mxDelta=%d evictions=%d evicted=%d "
      + "failedInserts=%d blockCount=%d overhead=%d histBase=%d histAfter=%d",
      label, fs, heapMax, refM, m, a, min, hard, res[1], half[2] + res[2], half[2],
      Math.max(half[0], res[0]), sampled.get(), atEnd, settled, after[0] - base[0], after[1] - base[1],
      c.getStats().getEvictionCount(), c.getStats().getEvictedCount(), c.getStats().getFailedInserts(), blocks,
      overhead, base[0], after[0]);
    close(c, label + "-" + fs);
  }

  /** U2 arm (filed u2AcceptableFactorKnob body) for one acceptable factor, eviction thread off. */
  static void u2(String as) throws Exception {
    float af = Float.parseFloat(as);
    Configuration conf = HBaseConfiguration.create();
    conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, 0.10f);
    conf.setFloat("hbase.lru.blockcache.acceptable.factor", af);
    conf.setFloat("hbase.lru.blockcache.min.factor", af - 0.04f);
    long m = MemorySizeUtil.getOnHeapCacheSize(conf);
    long heapMax = heapMax();
    LruBlockCache c = new LruBlockCache(m, PAYLOAD, false, conf); // eviction thread off -> sync
    long[] res = fill(c, "u2-" + as, 3.0, true, -1);
    r("U2 a=%s heapMax=%d maxSize=%d acceptable=%d min=%d b=%d peakAfterCall=%d final=%d evictions=%d "
      + "failedInserts=%d evicted=%d blockCount=%d inserted=%d crossings=%d drops=%d postDropMax=%d "
      + "postDropMin=%d violations=%d overhead=%d",
      as, heapMax, m, c.acceptableSize(), (long) Math.floor(m * (af - 0.04f)), res[1], res[0],
      c.getCurrentSize(), c.getStats().getEvictionCount(), c.getStats().getFailedInserts(),
      c.getStats().getEvictedCount(), c.getBlockCount(), res[2], res[3], res[4], res[5], res[6], res[7],
      c.getOverhead());
    close(c, "u2-" + as);
  }

  /** U3 (filed u3Concurrency body). */
  static void u3(int k) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, 0.10f);
    LruBlockCache c = (LruBlockCache) BlockCacheFactory.createBlockCache(conf);
    long m = c.getMaxSize(), a = c.acceptableSize(), hard = (long) (1.2f * a), min = minOf(m, 0.95f);
    AtomicLong peak = new AtomicLong();
    AtomicInteger next = new AtomicInteger();
    long blocksToOffer = 3 * m / PAYLOAD;
    List<Thread> ts = new ArrayList<>();
    for (int t = 0; t < k; t++) {
      Thread th = new Thread(() -> {
        int i;
        while ((i = next.getAndIncrement()) < blocksToOffer) {
          c.cacheBlock(new BlockCacheKey("u3", (long) i * PAYLOAD), block());
          peak.accumulateAndGet(c.getCurrentSize(), Math::max);
        }
      });
      ts.add(th);
      th.start();
    }
    for (Thread th : ts) {
      th.join();
    }
    long atEnd = c.getCurrentSize();
    Thread.sleep(12_000);
    r("U3 k=%d heapMax=%d maxSize=%d acceptable=%d min=%d hard=%d peak=%d atEnd=%d settled=%d failedInserts=%d "
      + "evictions=%d evicted=%d blockCount=%d offered=%d",
      k, heapMax(), m, a, min, hard, peak.get(), atEnd, c.getCurrentSize(), c.getStats().getFailedInserts(),
      c.getStats().getEvictionCount(), c.getStats().getEvictedCount(), c.getBlockCount(), blocksToOffer);
    close(c, "u3");
  }

  /** U0 (filed u0InstrumentControl body): held blocks outside any cache. */
  static void u0(String label, long target) throws Exception {
    long[] base = live();
    List<HFileBlock> hold = new ArrayList<>();
    long held = 0;
    while (held < target) {
      HFileBlock blk = HFileBlock.deepCloneOnHeap(block());
      hold.add(blk);
      held += blk.heapSize();
    }
    long[] after = live();
    r("%s heldHeapSize=%d liveDelta=%d mxDelta=%d blocks=%d", label, held, after[0] - base[0],
      after[1] - base[1], hold.size());
    hold.clear();
  }

  @Test
  public void run() throws Exception {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName().replace(' ', '_')).append(',');
    }
    p("ENV heapMax=" + heapMax() + " gcs=" + gcs + " java=" + System.getProperty("java.version")
      + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments().toString().replace(' ', '_'));
    // W: discarded warm-up arm (A2): same workload, small (f = 0.02, U0 with 50 MiB)
    u1("W", "0.02", 3.0);
    u0("W0", 50L * 1024 * 1024);
    p("WARMUP done");
    u0("U0", 200L * 1024 * 1024);
    for (String fs : System.getProperty("u1.fractions", "0.05,0.10,0.20").split(",")) {
      u1("U1", fs, 3.0);
    }
    for (String as : System.getProperty("u2.factors", "0.50,0.75,0.99").split(",")) {
      u2(as);
    }
    u3(Integer.getInteger("u3.threads", 16));
    p("DONE");
  }
}
