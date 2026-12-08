// Stage-4 unit-tier probe for hbase.io.compress.dictionary.max.size (DictionaryCache.loadFromHadoopFs).
// Case: hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous (B2a, amended A1/A2).
// Usage: java -Xms384m -Xmx384m -XX:+UseParallelGC -cp <cp> DictCapProbe <mode> <path> <maxSize|unset> [path2]
//   mode one  : one getDictionary(conf, file://path)
//   mode two  : getDictionary(file://path) then getDictionary(file://path2) (captured-path quirk, A3 step 7)
//   mode zstd : ZstdCodec round trip of 1 MiB of text with dictionary file://path (B3 pre-check, U9)
// Warm-up arm (A2): before any measured call, the full getDictionary path is exercised twice on a 4096-byte
// file ($dir/warm next to <path>, or argument -Dwarm=<file>): once refused (maxSize 1024) and once accepted
// (the run's own conf); after each the static DictionaryCache.CACHE is reset to null by reflection, so the
// measured call builds the cache afresh, exactly as the first call in a fresh JVM does, but with classes,
// FileSystem cache, logging and exception paths already warm. Then finalization + GC before every baseline.
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.io.compress.DictionaryCache;
import org.apache.hadoop.hbase.io.compress.zstd.ZstdCodec;

public class DictCapProbe {
  static final String KEY = "hbase.io.compress.dictionary.max.size";
  static final MemoryMXBean MEM = ManagementFactory.getMemoryMXBean();
  static final com.sun.management.ThreadMXBean TMX =
    (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();

  static long alloc() {
    return TMX.getThreadAllocatedBytes(Thread.currentThread().getId());
  }

  static long gcUsed() {
    for (int i = 0; i < 2; i++) {
      System.runFinalization();
      System.gc();
    }
    return MEM.getHeapMemoryUsage().getUsed();
  }

  static void resetCache() throws Exception {
    Field f = DictionaryCache.class.getDeclaredField("CACHE");
    f.setAccessible(true);
    f.set(null, null);
  }

  static String chain(Throwable t) {
    StringBuilder sb = new StringBuilder();
    while (t != null) {
      if (sb.length() > 0) sb.append(" <- caused by ");
      sb.append(t.getClass().getName()).append(": ").append(t.getMessage());
      t = t.getCause();
    }
    return sb.toString();
  }

  static Configuration conf(String max) {
    Configuration c = new Configuration();
    if (!"unset".equals(max)) c.setInt(KEY, Integer.parseInt(max));
    return c;
  }

  public static void main(String[] a) throws Exception {
    String mode = a[0], path = a[1], max = a[2];
    String warm = System.getProperty("warm",
      new java.io.File(new java.io.File(path).getParentFile(), "warm").getPath());
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) gcs.append(g.getName()).append(',');
    System.out.println("PROBE mode=" + mode + " path=" + path + " max=" + max + " maxHeap="
      + Runtime.getRuntime().maxMemory() + " gc=" + gcs + " java=" + System.getProperty("java.version"));

    // ---- warm-up arm (discarded) ----
    Configuration cw = new Configuration();
    cw.setInt(KEY, 1024);
    try {
      DictionaryCache.getDictionary(cw, "file://" + warm);
      System.out.println("WARMUP refused-arm unexpected OK");
    } catch (Throwable t) {
      System.out.println("WARMUP refused-arm " + chain(t));
    }
    resetCache();
    Configuration c = conf(max);
    byte[] w = DictionaryCache.getDictionary(c, "file://" + warm);
    System.out.println("WARMUP accepted-arm len=" + w.length);
    w = null;
    resetCache();
    // exercise the probe's own bookkeeping once
    long dummy = alloc() + gcUsed();

    if ("zstd".equals(mode)) {
      zstd(path);
      return;
    }
    if ("selftest".equals(mode)) {
      // instrument known-answer check: new byte[1 MiB] must read 1,048,592 B allocated and ~1 MiB retained
      long s0 = gcUsed();
      long b0 = alloc();
      byte[] x = new byte[1048576];
      long b1 = alloc();
      long s1 = gcUsed();
      System.out.println("SELFTEST alloc=" + (b1 - b0) + " retained=" + (s1 - s0) + " len=" + x.length);
      return;
    }

    long h0 = gcUsed();
    long a0 = alloc();
    byte[] d = null;
    String outcome;
    try {
      d = DictionaryCache.getDictionary(c, "file://" + path);
      outcome = "OK len=" + d.length;
    } catch (Throwable t) {
      outcome = "FAIL " + chain(t);
    }
    long a1 = alloc();
    long h1 = gcUsed();
    System.out.println("RESULT1 " + outcome);
    System.out.println("ALLOC1 " + (a1 - a0));
    System.out.println("RETAINED1 " + (h1 - h0) + " h0=" + h0 + " h1=" + h1);
    System.out.println("CONTAINS1 " + DictionaryCache.contains("file://" + path));

    if ("two".equals(mode)) {
      String p2 = a[3];
      long a2 = alloc();
      byte[] d2 = null;
      String o2;
      try {
        d2 = DictionaryCache.getDictionary(c, "file://" + p2);
        o2 = "OK len=" + d2.length + " sameArray=" + (d2 == d)
          + " sameContent=" + (d != null && Arrays.equals(d, d2));
      } catch (Throwable t) {
        o2 = "FAIL " + chain(t);
      }
      long a3 = alloc();
      long h2 = gcUsed();
      System.out.println("RESULT2 " + o2);
      System.out.println("ALLOC2 " + (a3 - a2));
      System.out.println("RETAINED12 " + (h2 - h0));
      System.out.println("CONTAINS2 " + DictionaryCache.contains("file://" + p2));
      System.out.println("KEEP " + (d2 == null ? -1 : d2.length));
    }
    System.out.println("KEEP " + (d == null ? -1 : d.length) + " dummy=" + (dummy & 1));
  }

  static void zstd(String path) throws Exception {
    Configuration c = new Configuration();
    c.setInt(KEY, 134217728);
    c.set("hbase.io.compress.zstd.dictionary", "file://" + path);
    ZstdCodec codec = new ZstdCodec();
    codec.setConf(c);
    StringBuilder sb = new StringBuilder();
    int i = 0;
    while (sb.length() < 1048576) sb.append("row-").append(i++).append(" value text for the zstd dictionary round trip\n");
    byte[] in = sb.toString().substring(0, 1048576).getBytes(StandardCharsets.US_ASCII);
    try {
      ByteArrayOutputStream bo = new ByteArrayOutputStream();
      OutputStream os = codec.createOutputStream(bo);
      os.write(in);
      os.close();
      byte[] comp = bo.toByteArray();
      InputStream is = codec.createInputStream(new ByteArrayInputStream(comp));
      ByteArrayOutputStream back = new ByteArrayOutputStream();
      byte[] buf = new byte[65536];
      int n;
      while ((n = is.read(buf)) > 0) back.write(buf, 0, n);
      is.close();
      boolean ok = Arrays.equals(in, back.toByteArray());
      System.out.println("ROUNDTRIP " + (ok ? "ok" : "fail") + " in=" + in.length + " compressed=" + comp.length
        + " dictLen=" + DictionaryCache.getDictionary(c, "file://" + path).length);
    } catch (Throwable t) {
      System.out.println("ROUNDTRIP fail " + chain(t));
    }
  }
}
