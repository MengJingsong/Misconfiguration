package org.apache.hadoop.mapred;

import java.io.DataOutputStream;
import java.io.IOException;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.zip.CRC32;
import java.util.zip.CheckedOutputStream;

import javax.management.ObjectName;

import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.mapreduce.MRJobConfig;
import org.apache.hadoop.security.UserGroupInformation;
import org.junit.Before;
import org.junit.FixMethodOrder;
import org.junit.Test;
import org.junit.runners.MethodSorters;

/** Stage-4 unit tier (B2, amendments A1-A5) of order 44: IndexCache cap at IndexCache.java:132. */
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
public class TestIndexCacheCap {
  private static final long FILL = 7L;
  private static final String[] HCLS = {
    "org.apache.hadoop.mapred.IndexCache$IndexInformation", "org.apache.hadoop.mapred.SpillRecord",
    "java.nio.HeapByteBuffer", "java.nio.ByteBufferAsLongBufferB", "[B", "[C", "java.lang.String",
    "java.util.concurrent.ConcurrentHashMap$Node", "java.util.concurrent.LinkedBlockingQueue$Node",
    "[Ljava.util.concurrent.ConcurrentHashMap$Node;"};
  private static volatile Object keep;

  private JobConf conf;
  private FileSystem fs;
  private Path dir;
  private String user;

  @Before
  public void setUp() throws IOException {
    conf = new JobConf();
    fs = FileSystem.getLocal(conf).getRaw();
    dir = new Path(System.getProperty("ixcap.data", System.getProperty("test.build.data", "/tmp")), "ixcap")
        .makeQualified(fs.getUri(), fs.getWorkingDirectory());
    fs.mkdirs(dir);
    user = UserGroupInformation.getCurrentUser().getShortUserName();
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append('/');
    }
    System.out.println("IXCAP,instr,java=" + System.getProperty("java.version") + ",args="
        + ManagementFactory.getRuntimeMXBean().getInputArguments() + ",gcs=" + gcs + ",maxMemory="
        + Runtime.getRuntime().maxMemory() + ",dir=" + dir + ",user=" + user);
  }

  static String mapId(int i) {
    return "attempt_1700000000000_0001_m_" + String.format("%06d", i) + "_0";
  }

  private static void writeFile(FileSystem fs, Path f, long fill, int parts) throws IOException {
    FSDataOutputStream out = fs.create(f, true);
    CheckedOutputStream iout = new CheckedOutputStream(out, new CRC32());
    DataOutputStream dout = new DataOutputStream(iout);
    for (int i = 0; i < parts; ++i) {
      for (int j = 0; j < MapTask.MAP_OUTPUT_INDEX_RECORD_LENGTH / 8; ++j) {
        dout.writeLong(fill);
      }
    }
    out.writeLong(iout.getChecksum().getValue());
    dout.close();
  }

  private static Object field(Object o, String name) throws Exception {
    Field f = IndexCache.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(o);
  }
  static int used(IndexCache c) throws Exception { return ((AtomicInteger) field(c, "totalMemoryUsed")).get(); }
  static int allowed(IndexCache c) throws Exception { return (Integer) field(c, "totalMemoryAllowed"); }
  @SuppressWarnings("unchecked")
  static ConcurrentHashMap<String, Object> map(IndexCache c) throws Exception {
    return (ConcurrentHashMap<String, Object>) field(c, "cache");
  }
  static LinkedBlockingQueue<?> queue(IndexCache c) throws Exception { return (LinkedBlockingQueue<?>) field(c, "queue"); }

  /** Class histogram through the DiagnosticCommand MBean (forces a full GC). Map: class -> {instances, bytes}; key "TOTAL". */
  static Map<String, long[]> histo() throws Exception {
    String s = (String) ManagementFactory.getPlatformMBeanServer().invoke(
        new ObjectName("com.sun.management:type=DiagnosticCommand"), "gcClassHistogram",
        new Object[]{new String[0]}, new String[]{String[].class.getName()});
    Map<String, long[]> m = new HashMap<>();
    for (String line : s.split("\n")) {
      String t = line.trim();
      String[] p = t.split("\\s+");
      if (p.length >= 4 && p[0].endsWith(":")) {
        m.put(p[3], new long[]{Long.parseLong(p[1]), Long.parseLong(p[2])});
      } else if (p.length >= 3 && p[0].equals("Total")) {
        m.put("TOTAL", new long[]{Long.parseLong(p[1]), Long.parseLong(p[2])});
      }
    }
    return m;
  }
  static long n(Map<String, long[]> h, String c) { long[] v = h.get(c); return v == null ? 0 : v[0]; }
  static long b(Map<String, long[]> h, String c) { long[] v = h.get(c); return v == null ? 0 : v[1]; }
  static long heapUsed() { return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }

  private static boolean recOk(IndexRecord r) {
    return r.startOffset == FILL && r.rawLength == FILL && r.partLength == FILL;
  }

  /** Part 1 (B2b/B2c, A3): L in {1, 2, 4, unset=10}, P = 400, N = 400. */
  @Test
  public void t1CapEnforced() throws Exception {
    Path f = new Path(dir, "p400.index");
    writeFile(fs, f, FILL, 400);
    System.out.println("IXCAP,file,p400,len=" + fs.getFileStatus(f).getLen());
    String[] labels = {"1", "2", "4", "10u"};
    for (String lab : labels) {
      keep = null;
      Map<String, long[]> h0 = histo();
      JobConf c = new JobConf();
      if (!lab.endsWith("u")) {
        c.setInt(MRJobConfig.SHUFFLE_INDEX_CACHE, Integer.parseInt(lab));
      }
      IndexCache cache = new IndexCache(c);
      keep = cache;
      int maxUsed = 0, overAfterCall = 0, evictCalls = 0, firstEvict = -1, badRec = 0, queueMismatch = 0;
      int prevEntries = 0;
      for (int i = 0; i < 400; i++) {
        IndexRecord r = cache.getIndexInformation(mapId(i), i % 400, f, user);
        if (!recOk(r)) badRec++;
        int u = used(cache), e = map(cache).size(), q = queue(cache).size();
        maxUsed = Math.max(maxUsed, u);
        if (u > allowed(cache)) overAfterCall++;
        if (q != e) queueMismatch++;
        if (e <= prevEntries) { evictCalls++; if (firstEvict < 0) firstEvict = i; }
        prevEntries = e;
      }
      int entries = map(cache).size();
      boolean fifo = true;
      for (int k = 0; k < 400; k++) {
        boolean shouldBeIn = k >= 400 - entries;
        if (map(cache).containsKey(mapId(k)) != shouldBeIn) { fifo = false; }
      }
      Map<String, long[]> h1 = histo();
      System.out.println("IXCAP,part1,L=" + lab + ",P=400,N=400,allowed=" + allowed(cache) + ",used=" + used(cache)
          + ",entries=" + entries + ",queue=" + queue(cache).size() + ",maxUsed=" + maxUsed
          + ",overAfterCall=" + overAfterCall + ",consistent=" + cache.checkTotalMemoryUsed()
          + ",queueMismatchCalls=" + queueMismatch + ",histIndexInfo=" + n(h1, HCLS[0])
          + ",histSpillRecord=" + n(h1, HCLS[1]) + ",histHeapByteBufferDelta=" + (n(h1, HCLS[2]) - n(h0, HCLS[2]))
          + ",histLongBufDelta=" + (n(h1, HCLS[3]) - n(h0, HCLS[3])) + ",evictCalls=" + evictCalls
          + ",firstEvictCall=" + firstEvict + ",fifoLastEntries=" + fifo + ",badRecords=" + badRec);
      keep = null;
    }
  }

  /** Part 2 (B2b/B2c, A2): L in {1, 4}, P = 1, N = 60,000, reduce = 0; heap per entry. */
  @Test
  public void t2HeapPerEntry() throws Exception {
    Path f = new Path(dir, "p1.index");
    writeFile(fs, f, FILL, 1);
    System.out.println("IXCAP,file,p1,len=" + fs.getFileStatus(f).getLen());
    int[] ls = {1, 4};
    for (int lv : ls) {
      keep = null;
      JobConf c = new JobConf();
      c.setInt(MRJobConfig.SHUFFLE_INDEX_CACHE, lv);
      Map<String, long[]> h0 = histo();
      long heap0 = heapUsed();
      IndexCache cache = new IndexCache(c);
      keep = cache;
      int maxUsed = 0, overAfterCall = 0, badRec = 0;
      for (int i = 0; i < 60000; i++) {
        IndexRecord r = cache.getIndexInformation(mapId(i), 0, f, user);
        if (!recOk(r)) badRec++;
        int u = used(cache);
        maxUsed = Math.max(maxUsed, u);
        if (u > allowed(cache)) overAfterCall++;
      }
      Map<String, long[]> h1 = histo();
      long heap1 = heapUsed();
      int entries = map(cache).size();
      long heapDelta = heap1 - heap0;
      StringBuilder cls = new StringBuilder();
      long clsSum = 0;
      for (String k : HCLS) {
        long d = b(h1, k) - b(h0, k);
        clsSum += d;
        cls.append(",d[").append(k).append("]=").append(n(h1, k) - n(h0, k)).append('/').append(d);
      }
      System.out.println("IXCAP,part2,L=" + lv + ",P=1,N=60000,allowed=" + allowed(cache) + ",used=" + used(cache)
          + ",entries=" + entries + ",queue=" + queue(cache).size() + ",maxUsed=" + maxUsed
          + ",overAfterCall=" + overAfterCall + ",consistent=" + cache.checkTotalMemoryUsed()
          + ",histIndexInfo=" + n(h1, HCLS[0]) + ",histSpillRecord=" + n(h1, HCLS[1])
          + ",heap0=" + heap0 + ",heap1=" + heap1 + ",heapDelta=" + heapDelta
          + ",heapPerEntry=" + String.format("%.1f", (double) heapDelta / entries)
          + ",histTotalDelta=" + (b(h1, "TOTAL") - b(h0, "TOTAL"))
          + ",histClassSumDelta=" + clsSum + ",histClassSumPerEntry=" + String.format("%.1f", (double) clsSum / entries)
          + ",badRecords=" + badRec + cls);
      keep = null;
    }
  }

  /** Part 3 (B2b/B2c): L in {0, 4096, 2048}, P = 400, 3 calls each. */
  @Test
  public void t3EdgeValues() throws Exception {
    Path f = new Path(dir, "p400e.index");
    writeFile(fs, f, FILL, 400);
    int[] ls = {0, 4096, 2048};
    for (int lv : ls) {
      JobConf c = new JobConf();
      c.setInt(MRJobConfig.SHUFFLE_INDEX_CACHE, lv);
      IndexCache cache = new IndexCache(c);
      for (int i = 0; i < 3; i++) {
        String out;
        try {
          IndexRecord r = cache.getIndexInformation(mapId(i), i, f, user);
          out = "OK,recordOk=" + recOk(r);
        } catch (Throwable t) {
          out = "EXC," + t.getClass().getName() + "," + String.valueOf(t.getMessage()).replace(',', ';');
        }
        System.out.println("IXCAP,part3,L=" + lv + ",allowed=" + allowed(cache) + ",call=" + i + ",entries="
            + map(cache).size() + ",queue=" + queue(cache).size() + ",used=" + used(cache) + "," + out);
      }
    }
  }
}
