/*
 * Stage-4 harness, order 26: hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous.
 * The case file's B2e class (TestLruAdaptiveMaxBlockSizeCap), as amended (A2, 2026-12-08):
 *  - the three methods of B2e run in a fixed order (@Order); they log every B2d observable on lines
 *    starting with MAXBLK and assert nothing: analyze.py applies the frozen B2f bands (A2/A3);
 *  - part 2 writes the B2c HFile once (@BeforeAll) under HBaseCommonTestingUtility's data dir;
 *  - testRealBlocksKnobs runs one discarded warm-up arm (same workload, knob unset) before the four knob arms;
 *    every heap reading is MemoryMXBean used heap right after System.runFinalization() + 3 x System.gc()
 *    (200 ms apart), taken (a) after the reader is open and before pass 1, (b) after pass 2's scanner is
 *    closed (the reader stays open, so its load-on-open data is in both);
 *  - each scan runs in its own method, so no block stays reachable from the arm's frame;
 *  - shutdown(): LruAdaptiveBlockCache.shutdown() dereferences evictionThread, null for evictionThread=false
 *    (:1343); the NPE is caught and logged;
 *  - ThreadMXBean allocated bytes per pass recorded (secondary: transient copies of rejected blocks).
 *  - D1 (2026-12-08): P2BLOCK entrySize is LruCachedBlock's accounted entry size (it was CachedBlock.getSize()).
 */
package org.apache.hadoop.hbase.io.hfile;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Random;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseCommonTestingUtility;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.io.compress.Compression;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestLruAdaptiveMaxBlockSizeCapDiag {
  static final long MAX_SIZE = 256L << 20; // B2b fixed: 256 MiB
  static final long BLOCK_SIZE_ARG = 64L << 10; // B2b fixed: 64 KiB (map sizing only)
  static final long M1 = 1048576L;
  static final int HFILE_BLOCKSIZE = 4194304;
  static final int N_CELLS = 16384;
  static final int VALUE_LEN = 1000;

  static final HBaseCommonTestingUtility UTIL = new HBaseCommonTestingUtility();
  static Path hfile;
  static FileSystem fs;

  /** B2c part 1: a Cacheable whose heapSize() is the given value (modelled on CachedItem). */
  static final class SizedItem implements Cacheable {
    final String name;
    final long size;

    SizedItem(String name, long size) {
      this.name = name;
      this.size = size;
    }

    @Override
    public long heapSize() {
      return size;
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

  static void p(String fmt, Object... args) {
    System.out.printf("DIAG " + fmt + "%n", args);
  }

  static Configuration conf(Long knob) {
    Configuration c = HBaseConfiguration.create();
    if (knob != null) {
      c.setLong("hbase.lru.max.block.size", knob);
    }
    return c;
  }

  static String knobStr(Long knob) {
    return knob == null ? "unset" : knob.toString();
  }

  static long heapAfterGc() throws InterruptedException {
    System.runFinalization();
    for (int i = 0; i < 3; i++) {
      System.gc();
      Thread.sleep(200);
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static long allocated() {
    return ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean())
      .getThreadAllocatedBytes(Thread.currentThread().getId());
  }

  static void shutdown(LruAdaptiveBlockCache c, String label) {
    c.clearCache();
    try {
      c.shutdown();
      p("SHUTDOWN %s ok", label);
    } catch (NullPointerException e) {
      p("SHUTDOWN %s NPE (evictionThread=null, LruAdaptiveBlockCache.java:1343)", label);
    }
  }

  /** Accounted size of one cached entry, LruCachedBlock.heapSize() (LruCachedBlock.java:63). */
  static long entrySize(BlockCacheKey k, long h) {
    return ClassSize.align(k.heapSize()) + ClassSize.align(h) + LruCachedBlock.PER_BLOCK_OVERHEAD;
  }


  static void histo(String tag) {
    try {
      String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
      Process pr = new ProcessBuilder("/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd", pid, "GC.class_histogram")
        .redirectErrorStream(true).start();
      java.io.BufferedReader r = new java.io.BufferedReader(new java.io.InputStreamReader(pr.getInputStream()));
      String l; int n = 0;
      while ((l = r.readLine()) != null) { if (n++ < 14 || l.startsWith("Total")) System.out.println("HISTO " + tag + " " + l); }
      pr.waitFor();
    } catch (Exception e) { System.out.println("HISTO err " + e); }
  }

  @BeforeAll
  public static void writeHFile() throws Exception {
    Configuration c = HBaseConfiguration.create();
    fs = FileSystem.getLocal(c);
    hfile = new Path(UTIL.getDataTestDir(), "maxblk.hfile");
    HFileContext ctx = new HFileContextBuilder().withBlockSize(HFILE_BLOCKSIZE)
      .withCompression(Compression.Algorithm.NONE).withIncludesTags(false).build();
    HFile.Writer w = HFile.getWriterFactory(c, new CacheConfig(c)).withPath(fs, hfile)
      .withFileContext(ctx).create();
    Random rnd = new Random(26);
    byte[] fam = Bytes.toBytes("f");
    byte[] qual = Bytes.toBytes("q");
    for (int i = 0; i < N_CELLS; i++) {
      byte[] v = new byte[VALUE_LEN];
      rnd.nextBytes(v);
      w.append(new KeyValue(Bytes.toBytes(String.format("%010d", i)), fam, qual, v));
    }
    w.close();
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    p("ENV maxHeap=%d gc=%s java=%s allocEnabled=%s", Runtime.getRuntime().maxMemory(), gcs,
      System.getProperty("java.version"),
      ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean())
        .isThreadAllocatedMemoryEnabled());
    p("HFILE path=%s len=%d cells=%d valueLen=%d blocksize=%d", hfile, fs.getFileStatus(hfile).getLen(),
      N_CELLS, VALUE_LEN, HFILE_BLOCKSIZE);
  }

  // ---------------------------------------------------------------- part 1

  void synthetic(String label, long knob) {
    LruAdaptiveBlockCache c = new LruAdaptiveBlockCache(MAX_SIZE, BLOCK_SIZE_ARG, false, conf(knob));
    long[] sizes = { M1 - 8, M1, M1 + 8, 2 * M1 };
    String[] names = { "Mminus8", "M", "Mplus8", "2M" };
    long admittedPred = 0;
    for (int i = 0; i < 4; i++) {
      BlockCacheKey k = new BlockCacheKey("syn-" + names[i], 0L);
      c.cacheBlock(k, new SizedItem(names[i], sizes[i]));
      Cacheable r = c.getBlock(k, false, false, false);
      boolean cached = r != null;
      if (r != null) {
        r.release();
      }
      p("P1 %s knob=%d item=%s heapSize=%d cached=%s entrySize=%d", label, knob, names[i], sizes[i],
        cached, entrySize(k, sizes[i]));
      if (sizes[i] <= knob) {
        admittedPred += entrySize(k, sizes[i]);
      }
    }
    long size4 = c.getCurrentSize() - c.getOverhead();
    p("P1 %s knob=%d after4 failed=%d blockCount=%d dataBlockCount=%d sizeMinusOverhead=%d"
      + " predAdmittedEntries=%d", label, knob, c.getStats().getFailedInserts(), c.getBlockCount(),
      c.getDataBlockCount(), size4, admittedPred);
    long extraEntries = 0;
    int extraCached = 0;
    for (int i = 0; i < 200; i++) {
      BlockCacheKey k = new BlockCacheKey("syn-extra-" + i, 0L);
      c.cacheBlock(k, new SizedItem("extra" + i, M1 + 8));
      if (c.containsBlock(k)) {
        extraCached++;
      }
      extraEntries += entrySize(k, M1 + 8);
    }
    long size204 = c.getCurrentSize() - c.getOverhead();
    p("P1 %s knob=%d after204 failed=%d blockCount=%d dataBlockCount=%d sizeMinusOverhead=%d"
      + " deltaSizeOver200=%d extraCached=%d extraEntriesIfAll=%d evictions=%d cacheDataBlockPercent=%d"
      + " maxSize=%d acceptable=%d", label, knob, c.getStats().getFailedInserts(), c.getBlockCount(),
      c.getDataBlockCount(), size204, size204 - size4, extraCached, extraEntries,
      c.getStats().getEvictionCount(), c.getCacheDataBlockPercent(), c.getMaxSize(),
      c.acceptableSize());
    shutdown(c, "P1-" + label);
  }

  @Test
  @Order(1)
  public void testBoundarySynthetic() {
    synthetic("M1MiB", M1);
    synthetic("control", Long.MAX_VALUE);
  }

  // ---------------------------------------------------------------- part 2

  /** One full pass of a pread, cacheBlocks scanner over the file; returns cells read. */
  static long scanPass(HFile.Reader reader, Configuration c) throws Exception {
    HFileScanner s = reader.getScanner(c, true, true);
    long n = 0;
    if (s.seekTo()) {
      n = 1;
      while (s.next()) {
        n++;
      }
    }
    s.close();
    return n;
  }

  /** Lists the cached data blocks: offset, block heapSize (from the cached object), entry size. */
  static List<long[]> cachedDataBlocks(LruAdaptiveBlockCache c, String hfileName) {
    List<long[]> out = new ArrayList<>();
    Iterator<CachedBlock> it = c.iterator();
    while (it.hasNext()) {
      CachedBlock cb = it.next();
      if (cb.getBlockType() == null || !cb.getBlockType().isData()) {
        continue;
      }
      BlockCacheKey k = new BlockCacheKey(hfileName, cb.getOffset());
      Cacheable b = c.getBlock(k, false, false, false);
      long h = -1;
      if (b != null) {
        h = b.heapSize();
        b.release();
      }
      // D1 (2026-12-08, after attempt a): CachedBlock.getSize() is the block's own heapSize, not the accounted
      // entry; log the entry size by LruCachedBlock.heapSize()'s formula (entrySize), and getSize() separately.
      out.add(new long[] { cb.getOffset(), h, entrySize(k, h), cb.getSize() });
    }
    out.sort((a, b) -> Long.compare(a[0], b[0]));
    return out;
  }

  void realArm(String label, Long knob, boolean listBlocks) throws Exception {
    Configuration c = conf(knob);
    LruAdaptiveBlockCache cache = new LruAdaptiveBlockCache(MAX_SIZE, BLOCK_SIZE_ARG, false, c);
    CacheConfig cacheConf = new CacheConfig(c, cache);
    HFile.Reader reader = HFile.createReader(fs, hfile, cacheConf, true, c);
    String name = reader.getName();
    long cnt0 = cache.getBlockCount(), dcnt0 = cache.getDataBlockCount();
    long ds0 = cache.getCurrentDataSize(), s0 = cache.getCurrentSize() - cache.getOverhead();
    long heap0 = heapAfterGc();
    histo(label + "-before");
    long[] cells = new long[2], fails = new long[2], dcnt = new long[2], cnt = new long[2],
      dsize = new long[2], size = new long[2], miss = new long[2], hit = new long[2], alloc = new long[2];
    for (int pass = 0; pass < 2; pass++) {
      long a0 = allocated();
      cells[pass] = scanPass(reader, c);
      alloc[pass] = allocated() - a0;
      fails[pass] = cache.getStats().getFailedInserts();
      cnt[pass] = cache.getBlockCount();
      dcnt[pass] = cache.getDataBlockCount();
      dsize[pass] = cache.getCurrentDataSize();
      size[pass] = cache.getCurrentSize() - cache.getOverhead();
      miss[pass] = cache.getStats().getMissCount();
      hit[pass] = cache.getStats().getHitCount();
    }
    long heap1 = heapAfterGc();
    histo(label + "-after");
    for (int pass = 0; pass < 2; pass++) {
      p("P2 %s knob=%s pass=%d cells=%d failed=%d blockCount=%d dataBlockCount=%d currentDataSize=%d"
        + " sizeMinusOverhead=%d misses=%d hits=%d allocB=%d", label, knobStr(knob), pass + 1,
        cells[pass], fails[pass], cnt[pass] - cnt0, dcnt[pass] - dcnt0, dsize[pass] - ds0,
        size[pass] - s0, miss[pass], hit[pass], alloc[pass]);
    }
    List<long[]> blocks = cachedDataBlocks(cache, name);
    long maxH = -1;
    StringBuilder sb = new StringBuilder();
    for (long[] b : blocks) {
      maxH = Math.max(maxH, b[1]);
      sb.append(b[0]).append(':').append(b[1]).append(':').append(b[2]).append(' ');
      if (listBlocks) {
        p("P2BLOCK %s offset=%d heapSize=%d entrySize=%d cachedBlockGetSize=%d", label, b[0], b[1], b[2], b[3]);
      }
    }
    p("P2 %s knob=%s cachedData=%d maxCachedHeapSize=%d blocks=[%s]", label, knobStr(knob),
      blocks.size(), maxH, sb.toString().trim());
    p("P2 %s knob=%s heapBefore=%d heapAfter=%d dHeapB=%d dHeapMB=%.3f evictions=%d"
      + " cacheDataBlockPercent=%d", label, knobStr(knob), heap0, heap1, heap1 - heap0,
      (heap1 - heap0) / 1e6, cache.getStats().getEvictionCount(), cache.getCacheDataBlockPercent());
    reader.close(false);
    shutdown(cache, "P2-" + label);
  }

  @Test
  @Order(2)
  public void testRealBlocksReference() throws Exception {
    realArm("reference", Long.MAX_VALUE, true);
  }

  @Test
  @Order(3)
  public void testRealBlocksKnobs() throws Exception {
    realArm("warmup", null, false); // discarded (A2)
    realArm("default", null, false);
    realArm("K4259840", 4259840L, false);
    realArm("K4194304", 4194304L, false);
    realArm("K1048576", 1048576L, false);
  }
}
