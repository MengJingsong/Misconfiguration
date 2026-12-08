/*
 * Stage-4 harness, order 29: hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous.
 * The case file's B2 class (TestLruMaxBlockSizeCap), as amended A1-A3 (2026-12-08):
 *  - part 1 (filed B2c): per knob K in {unset, 1 MiB, 4 MiB, 64 MiB}, a fresh LruBlockCache(256 MiB, 64 KiB,
 *    evictionThread=false, conf) built through the Configuration constructor (key read at LruBlockCache.java:275);
 *    2 real HFileBlocks each of 8 payload sizes; one CSV line per insert (B2d) and one summary line per arm;
 *  - A3: retained live heap per arm from `jcmd <self> GC.class_histogram` Total (live objects, TLAB-free),
 *    before and after the inserts, after finalization + GC; a discarded warm-up arm first; each block is built
 *    and offered inside offer() so nothing outside the cache keeps it reachable;
 *  - A2 part 1b: K = 1 MiB, 50 blocks of payload 1 MiB + 4096 -> the 50th failed insert logs the line-400 WARN
 *    (direct disallow evidence naming h and K); control: the same 50 blocks at K unset;
 *  - part 2 (filed): cache maxSize 8 MiB, one 12 MiB block at K unset and at K = 4 MiB;
 *  - shutdown(): LruBlockCache.shutdown() dereferences evictionThread (null here, :1198); NPE caught and logged.
 * The test asserts nothing; analyze.py applies the frozen bands to the O29 lines.
 */
package org.apache.hadoop.hbase.io.hfile;

import static org.apache.hadoop.hbase.io.ByteBuffAllocator.HEAP;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.Iterator;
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
public class TestLruMaxBlockSizeCap {
  static final long MiB = 1L << 20;
  static final int[] PAYLOADS = { 512 << 10, 2 << 20, (4 << 20) - 4096, (4 << 20) + 4096, 8 << 20,
    15 << 20, 17 << 20, 32 << 20 };
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";

  static HFileBlock block(int payload) {
    byte[] arr = new byte[HConstants.HFILEBLOCK_HEADER_SIZE + payload];
    return new HFileBlock(BlockType.DATA, payload, payload, -1, ByteBuff.wrap(ByteBuffer.wrap(arr)),
      HFileBlock.FILL_HEADER, -1, 52, -1, new HFileContextBuilder().build(), HEAP);
  }

  /** Builds one block and offers it; returns its heapSize. Nothing outside the cache keeps it. */
  static long offer(LruBlockCache c, BlockCacheKey k, int payload) {
    HFileBlock b = block(payload);
    long h = b.heapSize();
    c.cacheBlock(k, b);
    return h;
  }

  /** Accounted size of one entry, LruCachedBlock.heapSize() (LruCachedBlock.java:63). */
  static long entrySize(BlockCacheKey k, long h) {
    return ClassSize.align(k.heapSize()) + ClassSize.align(h) + LruCachedBlock.PER_BLOCK_OVERHEAD;
  }

  static long allocated() {
    return ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean())
      .getThreadAllocatedBytes(Thread.currentThread().getId());
  }

  /** Live heap (bytes) from GC.class_histogram Total of this JVM; also prints the Total and [B lines. */
  static long liveTotal(String tag) {
    System.runFinalization();
    System.gc();
    System.runFinalization();
    System.gc();
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    long total = -1;
    String totalLine = "", bLine = "";
    try {
      Process p = new ProcessBuilder(JCMD, pid, "GC.class_histogram").redirectErrorStream(true).start();
      try (BufferedReader r =
        new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"))) {
        String line;
        while ((line = r.readLine()) != null) {
          String t = line.trim();
          if (t.startsWith("Total")) {
            totalLine = t;
            String[] f = t.split("\\s+");
            total = Long.parseLong(f[f.length - 1]);
          } else if (t.endsWith(" [B")) {
            bLine = t;
          }
        }
      }
      p.waitFor();
    } catch (Exception e) {
      System.out.printf("O29-HIST %s ERROR %s%n", tag, e);
    }
    System.out.printf("O29-HIST %s | %s | %s%n", tag, totalLine, bLine);
    return total;
  }

  static void close(LruBlockCache c, String label) {
    c.clearCache();
    try {
      c.shutdown();
      System.out.printf("O29-SHUTDOWN %s ok%n", label);
    } catch (NullPointerException e) {
      System.out.printf("O29-SHUTDOWN %s NPE (evictionThread=null)%n", label);
    }
  }

  static Configuration conf(Long k) {
    Configuration conf = HBaseConfiguration.create();
    if (k != null) {
      conf.setLong("hbase.lru.max.block.size", k);
    }
    return conf;
  }

  /** Part 1 arm: 2 blocks of each payload in PAYLOADS (or only the first nPayloads). */
  void part1(String arm, Long k, int nPayloads) {
    LruBlockCache c = new LruBlockCache(256L << 20, 64 * 1024, false, conf(k));
    String ks = k == null ? "unset" : k.toString();
    long overhead = c.getOverhead();
    long live0 = liveTotal(arm + "-before");
    long a0 = allocated();
    int accepted = 0;
    long sumE = 0;
    for (int pi = 0; pi < nPayloads; pi++) {
      int p = PAYLOADS[pi];
      for (int i = 0; i < 2; i++) {
        BlockCacheKey key = new BlockCacheKey("f" + p, i);
        long sb = c.getCurrentSize();
        long h = offer(c, key, p);
        long sa = c.getCurrentSize();
        Cacheable got = c.getBlock(key, false, false, false);
        boolean acc = got != null;
        if (got != null) {
          got.release();
          accepted++;
          sumE += entrySize(key, h);
        }
        // K,P,heapSize,accepted,sizeBefore,sizeAfter,failedInserts,blockCount,evictedCount (+ e)
        System.out.printf("O29-INS,%s,%s,%d,%d,%b,%d,%d,%d,%d,%d,%d%n", arm, ks, p, h, acc, sb, sa,
          c.getStats().getFailedInserts(), c.getBlockCount(), c.getStats().getEvictedCount(),
          entrySize(key, h));
      }
    }
    long a1 = allocated();
    long maxEntry = 0;
    for (Iterator<CachedBlock> it = c.iterator(); it.hasNext();) {
      maxEntry = Math.max(maxEntry, it.next().getSize());
    }
    long live1 = liveTotal(arm + "-after");
    System.out.printf(
      "O29-ARM %s K=%s accepted=%d failed=%d blockCount=%d dataBlockCount=%d maxEntry=%d"
        + " sizeMinusOverhead=%d sumE=%d evicted=%d evictions=%d live0=%d live1=%d dLive=%d"
        + " dLiveMiB=%.2f allocB=%d overhead=%d maxSize=%d acceptable=%d%n",
      arm, ks, accepted, c.getStats().getFailedInserts(), c.getBlockCount(), c.getDataBlockCount(),
      maxEntry, c.getCurrentSize() - overhead, sumE, c.getStats().getEvictedCount(),
      c.getStats().getEvictionCount(), live0, live1, live1 - live0, (live1 - live0) / (double) MiB,
      a1 - a0, overhead, c.getMaxSize(), (long) Math.floor(c.getMaxSize() * 0.99));
    close(c, arm);
  }

  /** Part 1b (A2): 50 blocks of payload 1 MiB + 4096 at knob k. */
  void part1b(String arm, Long k) {
    LruBlockCache c = new LruBlockCache(256L << 20, 64 * 1024, false, conf(k));
    int p = (1 << 20) + 4096;
    long h = 0;
    int cached = 0;
    long s0 = c.getCurrentSize();
    for (int i = 0; i < 50; i++) {
      BlockCacheKey key = new BlockCacheKey("w" + arm, i);
      h = offer(c, key, p);
      Cacheable got = c.getBlock(key, false, false, false);
      if (got != null) {
        cached++;
        got.release();
      }
    }
    System.out.printf("O29-P1B %s K=%s P=%d h=%d cached=%d failed=%d blockCount=%d dSize=%d"
      + " evicted=%d%n", arm, k == null ? "unset" : k.toString(), p, h, cached,
      c.getStats().getFailedInserts(), c.getBlockCount(), c.getCurrentSize() - s0,
      c.getStats().getEvictedCount());
    close(c, arm);
  }

  /** Part 2: cache maxSize 8 MiB, one 12 MiB block. */
  void part2(String arm, Long k) {
    LruBlockCache c = new LruBlockCache(8L << 20, 64 * 1024, false, conf(k));
    long acc = (long) Math.floor(c.getMaxSize() * 0.99);
    long hard = (long) (1.2f * acc);
    BlockCacheKey key = new BlockCacheKey("p2" + arm, 0);
    long sb = c.getCurrentSize();
    long h = offer(c, key, 12 << 20);
    long sa = c.getCurrentSize();
    Cacheable got = c.getBlock(key, false, false, false);
    boolean present = got != null;
    if (got != null) {
      got.release();
    }
    System.out.printf("O29-P2 %s K=%s h=%d sizeBefore=%d sizeAfter=%d failed=%d evicted=%d"
      + " evictions=%d blockCount=%d presentAfter=%b maxSize=%d acceptable=%d hardLimit=%d%n", arm,
      k == null ? "unset" : k.toString(), h, sb, sa, c.getStats().getFailedInserts(),
      c.getStats().getEvictedCount(), c.getStats().getEvictionCount(), c.getBlockCount(), present,
      c.getMaxSize(), acc, hard);
    close(c, arm);
  }

  @Test
  public void sweep() {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    System.out.printf("O29-ENV maxHeap=%d gc=%s java=%s allocEnabled=%s%n",
      Runtime.getRuntime().maxMemory(), gcs, System.getProperty("java.version"),
      ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean())
        .isThreadAllocatedMemoryEnabled());
    // Discarded warm-up arm (A3): same code path, first three payloads, default knob.
    part1("warmup", null, 3);
    part1("unset", null, PAYLOADS.length);
    part1("1MiB", 1L << 20, PAYLOADS.length);
    part1("4MiB", 4L << 20, PAYLOADS.length);
    part1("64MiB", 64L << 20, PAYLOADS.length);
    part1b("p1b-1MiB", 1L << 20);
    part1b("p1b-unset", null);
    part2("p2-unset", null);
    part2("p2-4MiB", 4L << 20);
  }
}
