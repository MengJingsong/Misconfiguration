/*
 * Stage-4 harness (not upstream), queue order 33:
 * hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.
 * The case file's B2e class, as amended (A2-A4, 2026-12-08):
 *  - u1Boundary(): B2b/B2c part U1 as filed (CachedItem copy, Runnable::run, key set on a Configuration).
 *  - u2RealBlocks(): B2c part U2 as filed (two HFiles, two full pread scans per file and arm, a fresh
 *    TinyLfuBlockCache per knob, close(false), cache.cache.cleanUp()), plus (A3):
 *      * two discarded warm-up arms (default and 524288) before the first measured baseline;
 *      * TLAB-free retained-heap readings: the JVM's own DiagnosticCommand gcClassHistogram (a full GC)
 *        "Total" and "[B" rows, after runFinalization + System.gc, cache built before the baseline and
 *        strongly referenced until after the second reading;
 *      * every block offered and every scanner/reader is closed inside scanFile(), so nothing of a scan
 *        stays reachable from the arm's frame;
 *      * thread-allocated bytes of the scans (recorded only).
 *  The test asserts nothing; analyze.py applies the frozen bands to the O33 lines.
 */
package org.apache.hadoop.hbase.io.hfile;

import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.Iterator;
import java.util.Random;
import java.util.TreeMap;
import javax.management.MBeanServer;
import javax.management.ObjectName;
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
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestTinyLfuMaxBlockSizeCap {
  private static final String KEY = "hbase.tinylfu.max.block.size";
  private static final long MiB = 1L << 20;

  private static void out(String s) {
    System.out.println(s);
    System.out.flush();
  }

  private static void env() {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    out("O33-ENV java=" + System.getProperty("java.version") + " maxHeap=" + Runtime.getRuntime().maxMemory()
      + " gc=" + gcs + " caffeine="
      + com.github.benmanes.caffeine.cache.Caffeine.class.getPackage().getImplementationVersion()
      + " args=" + String.join(" ", ManagementFactory.getRuntimeMXBean().getInputArguments()));
  }

  // ---------------------------------------------------------------- U1 (synthetic boundary)

  /** Copy of TestTinyLfuBlockCache.CachedItem (TestTinyLfuBlockCache.java:261-294). */
  private static class CachedItem implements Cacheable {
    BlockCacheKey cacheKey;
    int size;

    CachedItem(String blockName, int size) {
      this.cacheKey = new BlockCacheKey(blockName, 0);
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

  @Test
  public void u1Boundary() {
    env();
    for (long k : new long[] { 524288L, 1048576L, 2097152L }) {
      Configuration conf = HBaseConfiguration.create();
      conf.setLong(KEY, k);
      TinyLfuBlockCache cache = new TinyLfuBlockCache(64 * MiB, 65536, Runnable::run, conf);
      CachedItem[] atK = new CachedItem[20], aboveK = new CachedItem[20], small = new CachedItem[20];
      for (int i = 0; i < 20; i++) {
        atK[i] = new CachedItem("k" + i, (int) k);
        aboveK[i] = new CachedItem("k8_" + i, (int) (k + 8));
        small[i] = new CachedItem("s" + i, 65536);
      }
      for (CachedItem c : atK) {
        cache.cacheBlock(c.cacheKey, c);
      }
      for (CachedItem c : aboveK) {
        cache.cacheBlock(c.cacheKey, c);
      }
      for (CachedItem c : small) {
        cache.cacheBlock(c.cacheKey, c);
      }
      cache.cache.cleanUp();
      long maxEntry = 0, nEntries = 0;
      for (Iterator<CachedBlock> it = cache.iterator(); it.hasNext();) {
        CachedBlock b = it.next();
        maxEntry = Math.max(maxEntry, b.getSize());
        nEntries++;
      }
      int presentK = 0, presentK8 = 0, presentS = 0;
      for (CachedItem c : atK) {
        presentK += cache.getBlock(c.cacheKey, true, false, false) != null ? 1 : 0;
      }
      for (CachedItem c : aboveK) {
        presentK8 += cache.getBlock(c.cacheKey, true, false, false) != null ? 1 : 0;
      }
      for (CachedItem c : small) {
        presentS += cache.getBlock(c.cacheKey, true, false, false) != null ? 1 : 0;
      }
      out("O33 part=U1 K=" + k + " blockCount=" + cache.getBlockCount() + " failedInserts="
        + cache.getStats().getFailedInserts() + " currentSize=" + cache.getCurrentSize() + " pred="
        + (20 * k + 20 * 65536) + " maxEntry=" + maxEntry + " entries=" + nEntries + " presentK=" + presentK
        + " presentK8=" + presentK8 + " presentSmall=" + presentS + " evictions="
        + cache.getStats().getEvictionCount() + " maxSize=" + cache.getMaxSize());
      cache.shutdown();
    }
    out("O33-U1 DONE");
  }

  // ---------------------------------------------------------------- U2 (real HFile blocks)

  /** TLAB-free live-heap reading: DiagnosticCommand gcClassHistogram (full GC); {Total, [B bytes}. */
  private static long[] histogram() throws Exception {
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

  private static long allocated() {
    return ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean())
      .getThreadAllocatedBytes(Thread.currentThread().getId());
  }

  private static void writeFile(FileSystem fs, Path p, int n, int valueSize, Configuration conf)
    throws Exception {
    HFileContext ctx = new HFileContextBuilder().withBlockSize(65536)
      .withCompression(Compression.Algorithm.NONE).build();
    HFile.Writer w =
      HFile.getWriterFactory(conf, CacheConfig.DISABLED).withPath(fs, p).withFileContext(ctx).create();
    Random r = new Random(42);
    byte[] fam = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    for (int i = 0; i < n; i++) {
      byte[] v = new byte[valueSize];
      r.nextBytes(v);
      w.append(new KeyValue(Bytes.toBytes(String.format("r%05d", i)), fam, q, 1L, v));
    }
    w.close();
    out("O33-FILE " + p.getName() + " cells=" + n + " valueSize=" + valueSize + " bytes="
      + fs.getFileStatus(p).getLen());
  }

  /** Opens the file, scans it fully twice (cacheBlocks=true, pread=true), closes with close(false). */
  private static long[] scanFile(FileSystem fs, Path p, CacheConfig cc, Configuration conf)
    throws Exception {
    HFile.Reader reader = HFile.createReader(fs, p, cc, true, conf);
    long[] cells = new long[2];
    for (int pass = 0; pass < 2; pass++) {
      HFileScanner s = reader.getScanner(conf, true, true);
      if (s.seekTo()) {
        do {
          cells[pass]++;
        } while (s.next());
      }
      s.close();
    }
    reader.close(false);
    return cells;
  }

  private static long[] arm(String label, Long knob, FileSystem fs, Path a, Path b) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    if (knob != null) {
      conf.setLong(KEY, knob);
    }
    TinyLfuBlockCache cache = new TinyLfuBlockCache(256 * MiB, 65536, Runnable::run, conf);
    CacheConfig cc = new CacheConfig(conf, cache);
    long[] h0 = histogram();
    long al0 = allocated();
    long[] cA = scanFile(fs, a, cc, conf);
    long failA = cache.getStats().getFailedInserts();
    long sizeAfterA = cache.getCurrentSize();
    long[] cB = scanFile(fs, b, cc, conf);
    long al1 = allocated();
    cache.cache.cleanUp();
    long failed = cache.getStats().getFailedInserts();
    long cs = cache.getCurrentSize();
    long bc = cache.getBlockCount();
    long[] h1 = histogram();
    long cs1 = cache.getCurrentSize();
    // per file and block type: count, min, max, sum of CachedBlock.getSize() (= value.heapSize())
    TreeMap<String, long[]> g = new TreeMap<>();
    for (Iterator<CachedBlock> it = cache.iterator(); it.hasNext();) {
      CachedBlock cb = it.next();
      String f = cb.getFilename().equals(a.getName()) ? "A" : cb.getFilename().equals(b.getName()) ? "B"
        : cb.getFilename();
      String k = f + "/" + cb.getBlockType();
      long[] v = g.computeIfAbsent(k, x -> new long[] { 0, Long.MAX_VALUE, 0, 0 });
      v[0]++;
      v[1] = Math.min(v[1], cb.getSize());
      v[2] = Math.max(v[2], cb.getSize());
      v[3] += cb.getSize();
    }
    StringBuilder groups = new StringBuilder();
    long aMin = -1, aMax = -1, aDataCount = 0, aDataSum = 0, bCount = 0, bSum = 0, other = 0;
    for (java.util.Map.Entry<String, long[]> e : g.entrySet()) {
      long[] v = e.getValue();
      groups.append(' ').append("grp:").append(e.getKey()).append("=n").append(v[0]).append(",min")
        .append(v[1]).append(",max").append(v[2]).append(",sum").append(v[3]);
      if (e.getKey().equals("A/DATA")) {
        aMin = v[1];
        aMax = v[2];
        aDataCount = v[0];
        aDataSum = v[3];
      } else if (e.getKey().startsWith("B/")) {
        bCount += v[0];
        bSum += v[3];
      } else {
        other += v[0];
      }
    }
    out("O33 part=U2 arm=" + label + " knob=" + (knob == null ? "unset" : knob.toString()) + " cellsA="
      + cA[0] + "," + cA[1] + " cellsB=" + cB[0] + "," + cB[1] + " failedAfterA=" + failA + " failed="
      + failed + " sizeAfterA=" + sizeAfterA + " currentSize=" + cs + " blockCount=" + bc + " aData="
      + aDataCount + " aSum=" + aDataSum + " aMin=" + aMin + " aMax=" + aMax + " bBlocks=" + bCount
      + " bSum=" + bSum + " otherBlocks=" + other + " heap0=" + h0[0] + " heap1=" + h1[0] + " dHeap="
      + (h1[0] - h0[0]) + " bytesB0=" + h0[1] + " bytesB1=" + h1[1] + " dBytesB=" + (h1[1] - h0[1])
      + " currentSizeAtHeap=" + cs1 + " allocScans=" + (al1 - al0) + " evictions="
      + cache.getStats().getEvictionCount() + " maxSize=" + cache.getMaxSize() + groups);
    cache.shutdown();
    return new long[] { aMin, aMax };
  }

  @Test
  public void u2RealBlocks() throws Exception {
    env();
    Configuration conf = HBaseConfiguration.create();
    Path dir = new HBaseCommonTestingUtility(conf).getDataTestDir("o33");
    FileSystem fs = FileSystem.get(conf);
    out("O33-FS " + fs.getUri() + " " + fs.getClass().getName() + " dir=" + dir);
    Path a = new Path(dir, "fileA"), b = new Path(dir, "fileB");
    writeFile(fs, a, 40, 1048576, conf);
    writeFile(fs, b, 400, 1024, conf);
    // discarded warm-up arms (A3)
    arm("warmup-default", null, fs, a, b);
    arm("warmup-low", 524288L, fs, a, b);
    out("O33-WARMUP done");
    long[] hh = arm("K_default", null, fs, a, b);
    long hMin = hh[0], hMax = hh[1];
    out("O33-H hMin=" + hMin + " hMax=" + hMax + " kReject=" + (hMin - 8) + " kAdmit=" + hMax);
    arm("K_reject", hMin - 8, fs, a, b);
    arm("K_admit", hMax, fs, a, b);
    arm("K_low", 524288L, fs, a, b);
    out("O33-U2 DONE");
  }
}
