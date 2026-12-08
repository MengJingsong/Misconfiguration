/*
 * Stage-4 harness, order 34: hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous.
 * The case file's B2 class (TestTinyLfuMaxBlockSizeProbe), as amended A1-A3 (2026-12-08):
 *  - one ordered @Test (JUnit 5 does not order methods): part 1 (synthetic items), the B2h positive control,
 *    then part 2 (real HFile blocks) with a discarded warm-up arm first;
 *  - every cache is built with the 4-arg constructor that reads the key,
 *    TinyLfuBlockCache(maxSize, avgBlockSize, Executor, Configuration) (TinyLfuBlockCache.java:78-82),
 *    executor Runnable::run (filed B2b);
 *  - A2: part 2 also reads the retained live heap per arm from this JVM's own `jcmd GC.class_histogram` Total
 *    (live objects, a forced full GC, TLAB-free), after runFinalization + GC twice, with the reader open:
 *    H0 before the first read pass, H1 after it (every block the test got back released, no test reference kept);
 *  - the test asserts nothing; analyze.py applies the frozen bands to the O34 lines.
 */
package org.apache.hadoop.hbase.io.hfile;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.Random;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.io.ByteBuffAllocator;
import org.apache.hadoop.hbase.io.compress.Compression;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.ClassSize;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestTinyLfuMaxBlockSizeProbe {
  static final long MiB = 1L << 20;
  static final String KEY = "hbase.tinylfu.max.block.size";
  static final Long[] LS = { 524288L, 1048576L, 4194304L, null };
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";

  /** Synthetic Cacheable like TestTinyLfuBlockCache.CachedItem: heapSize() = ClassSize.align(size). */
  static class Item implements Cacheable {
    final int size;

    Item(int size) {
      this.size = size;
    }

    @Override
    public long heapSize() {
      return ClassSize.align(size);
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
    public BlockType getBlockType() {
      return BlockType.DATA;
    }

    @Override
    public void serialize(ByteBuffer destination, boolean includeNextBlockMetadata) {
    }
  }

  static Configuration conf(Long l) {
    Configuration conf = HBaseConfiguration.create();
    if (l != null) {
      conf.setLong(KEY, l);
    }
    return conf;
  }

  static String ls(Long l) {
    return l == null ? "unset" : l.toString();
  }

  static TinyLfuBlockCache cache(long maxSize, Long l) {
    return new TinyLfuBlockCache(maxSize, 1048576L, Runnable::run, conf(l));
  }

  /** Live heap (bytes) from GC.class_histogram Total of this JVM; also prints the Total and [B lines. */
  static long[] liveTotal(String tag) {
    System.runFinalization();
    System.gc();
    System.runFinalization();
    System.gc();
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    long total = -1, bytesB = -1;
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
            String[] f = t.split("\\s+");
            bytesB = Long.parseLong(f[2]);
          }
        }
      }
      p.waitFor();
    } catch (Exception e) {
      System.out.printf("O34-HIST %s ERROR %s%n", tag, e);
    }
    System.out.printf("O34-HIST %s | %s | %s%n", tag, totalLine, bLine);
    return new long[] { total, bytesB };
  }

  /** Part 1 (filed B2c): 32 items of 1 MiB into a 64 MiB cache, then the boundary items L and L+8. */
  static void part1(Long l) {
    TinyLfuBlockCache c = cache(64 * MiB, l);
    long lv = l == null ? 16L * MiB : l;
    BlockCacheKey[] keys = new BlockCacheKey[32];
    for (int i = 0; i < 32; i++) {
      keys[i] = new BlockCacheKey("p1-" + ls(l), i);
      c.cacheBlock(keys[i], new Item(1048576));
    }
    c.cache.cleanUp();
    long cs32 = c.getCurrentSize(), bc32 = c.getBlockCount(), f32 = c.getStats().getFailedInserts();
    int adm = 0;
    for (BlockCacheKey k : keys) {
      if (c.containsBlock(k)) {
        adm++;
      }
    }
    BlockCacheKey kl = new BlockCacheKey("p1-" + ls(l) + "-L", 0);
    BlockCacheKey kl8 = new BlockCacheKey("p1-" + ls(l) + "-L8", 0);
    Item il = new Item((int) lv), il8 = new Item((int) lv + 8);
    c.cacheBlock(kl, il);
    c.cacheBlock(kl8, il8);
    c.cache.cleanUp();
    System.out.printf(
      "O34-P1 L=%s currentSize32=%d blockCount32=%d failed32=%d admitted1MiB=%d itemL=%d itemL8=%d"
        + " admittedL=%b admittedL8=%b currentSizeEnd=%d blockCountEnd=%d failedEnd=%d size=%d%n",
      ls(l), cs32, bc32, f32, adm, il.heapSize(), il8.heapSize(), c.containsBlock(kl),
      c.containsBlock(kl8), c.getCurrentSize(), c.getBlockCount(), c.getStats().getFailedInserts(),
      c.size());
    c.shutdown();
  }

  /** B2h control 1: maxSize 8 MiB, L 4 MiB, 32 items of 1 MiB -> the total cap binds. */
  static void positiveControl() {
    TinyLfuBlockCache c = cache(8 * MiB, 4L * MiB);
    for (int i = 0; i < 32; i++) {
      c.cacheBlock(new BlockCacheKey("pc", i), new Item(1048576));
    }
    c.cache.cleanUp();
    System.out.printf("O34-PC maxSize=%d L=%d currentSize=%d blockCount=%d failed=%d evicted=%d%n",
      c.size(), 4L * MiB, c.getCurrentSize(), c.getBlockCount(), c.getStats().getFailedInserts(),
      c.getStats().getEvictedCount());
    c.shutdown();
  }

  /** Writes the filed B2c part-2 HFile: 200 cells of 100,000 random bytes, 1 MiB blocks, no compression. */
  static Path writeFile(Configuration conf, FileSystem fs) throws Exception {
    Path dir = new Path(System.getProperty("test.build.data", "target/test-data"), "o34-probe");
    fs.mkdirs(dir);
    Path p = new Path(dir, "o34hfile");
    fs.delete(p, false);
    HFileContext ctx = new HFileContextBuilder().withBlockSize(1048576)
      .withCompression(Compression.Algorithm.NONE).build();
    HFile.Writer w = HFile.getWriterFactoryNoCache(conf).withPath(fs, p).withFileContext(ctx).create();
    Random rnd = new Random(34);
    byte[] f = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    for (int i = 0; i < 200; i++) {
      byte[] v = new byte[100000];
      rnd.nextBytes(v);
      w.append(new KeyValue(Bytes.toBytes(String.format("row%06d", i)), f, q, 1000L, v));
    }
    w.close();
    System.out.printf("O34-FILE path=%s len=%d%n", p, fs.getFileStatus(p).getLen());
    return p;
  }

  /** One read pass over every block before the load-on-open section; returns {offsets, heapSizes, types}. */
  static Object[] readPass(HFile.Reader reader) throws Exception {
    long end = reader.getTrailer().getLoadOnOpenDataOffset();
    long[] off = new long[1000], hs = new long[1000];
    String[] ty = new String[1000];
    int n = 0;
    long offset = 0;
    while (offset < end) {
      HFileBlock b = reader.readBlock(offset, -1, true, true, false, true, null, null);
      off[n] = offset;
      hs[n] = b.heapSize();
      ty[n] = b.getBlockType().toString();
      n++;
      offset += b.getOnDiskSizeWithHeader();
      b.release();
    }
    long[] o2 = new long[n], h2 = new long[n];
    String[] t2 = new String[n];
    System.arraycopy(off, 0, o2, 0, n);
    System.arraycopy(hs, 0, h2, 0, n);
    System.arraycopy(ty, 0, t2, 0, n);
    return new Object[] { o2, h2, t2 };
  }

  /** Part 2 arm (filed B2c/B2d, A2 heap readings). */
  static void part2(String arm, Long l, Configuration baseConf, FileSystem fs, Path p)
    throws Exception {
    TinyLfuBlockCache c = cache(64 * MiB, l);
    long lv = l == null ? 16L * MiB : l;
    CacheConfig cc = new CacheConfig(baseConf, null, c, ByteBuffAllocator.HEAP);
    HFile.Reader reader = HFile.createReader(fs, p, cc, true, baseConf);
    long[] h0 = liveTotal(arm + "-H0");
    Object[] r1 = readPass(reader);
    c.cache.cleanUp();
    long[] h1 = liveTotal(arm + "-H1");
    long[] off = (long[]) r1[0], hs = (long[]) r1[1];
    String[] ty = (String[]) r1[2];
    long cs1 = c.getCurrentSize(), bc1 = c.getBlockCount(), f1 = c.getStats().getFailedInserts();
    long hits0 = c.getStats().getHitCount();
    int data = 0, full = 0, cachedFull = 0, overL = 0;
    long hMinFull = Long.MAX_VALUE, hMaxFull = 0, hLast = -1, sumAdm = 0;
    boolean lastCached = false;
    StringBuilder per = new StringBuilder();
    for (int i = 0; i < off.length; i++) {
      boolean in = c.containsBlock(new BlockCacheKey(p.getName(), off[i]));
      if (in) {
        sumAdm += hs[i];
      }
      if (hs[i] > lv) {
        overL++;
      }
      if (ty[i].equals("DATA")) {
        data++;
        if (i == off.length - 1) {
          hLast = hs[i];
          lastCached = in;
        } else {
          full++;
          hMinFull = Math.min(hMinFull, hs[i]);
          hMaxFull = Math.max(hMaxFull, hs[i]);
          if (in) {
            cachedFull++;
          }
        }
      }
      per.append(ty[i]).append(':').append(off[i]).append(':').append(hs[i]).append(':')
        .append(in ? 1 : 0).append(' ');
    }
    System.out.printf("O34-BLOCKS %s L=%s %s%n", arm, ls(l), per.toString().trim());
    readPass(reader);
    c.cache.cleanUp();
    long hits2 = c.getStats().getHitCount() - hits0;
    long f2 = c.getStats().getFailedInserts();
    System.out.printf(
      "O34-P2 arm=%s L=%s blocks=%d dataBlocks=%d fullBlocks=%d hMinFull=%d hMaxFull=%d hLast=%d"
        + " overL=%d cachedFull=%d lastCached=%b currentSize=%d sumAdmittedHeap=%d blockCount=%d"
        + " failed1=%d failed2=%d hits2=%d H0=%d H1=%d dLive=%d bytesB0=%d bytesB1=%d dBytesB=%d%n",
      arm, ls(l), off.length, data, full, hMinFull, hMaxFull, hLast, overL, cachedFull, lastCached,
      cs1, sumAdm, bc1, f1, f2, hits2, h0[0], h1[0], h1[0] - h0[0], h0[1], h1[1], h1[1] - h0[1]);
    reader.close(false);
    c.shutdown();
  }

  @Test
  public void probe() throws Exception {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    System.out.printf("O34-ENV maxHeap=%d gc=%s java=%s args=%s%n", Runtime.getRuntime().maxMemory(),
      gcs, System.getProperty("java.version"),
      ManagementFactory.getRuntimeMXBean().getInputArguments());
    for (Long l : LS) {
      part1(l);
    }
    positiveControl();
    Configuration conf = HBaseConfiguration.create();
    FileSystem fs = FileSystem.getLocal(conf);
    Path p = writeFile(conf, fs);
    // Discarded warm-up arm (A2): same file and code path, L = 4 MiB.
    part2("warmup", 4194304L, conf, fs, p);
    for (Long l : LS) {
      part2("L" + ls(l), l, conf, fs, p);
    }
    fs.delete(p, false);
    System.out.println("O34-DONE");
  }
}
