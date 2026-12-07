package org.apache.hadoop.mapreduce.v2.hs;

import java.io.File;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.SortedMap;

import javax.management.MBeanServer;
import javax.management.ObjectName;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileUtil;
import org.apache.hadoop.mapreduce.v2.jobhistory.JHAdminConfig;
import org.apache.log4j.AppenderSkeleton;
import org.apache.log4j.spi.LoggingEvent;
import org.junit.Assert;
import org.junit.BeforeClass;
import org.junit.FixMethodOrder;
import org.junit.Test;
import org.junit.runners.MethodSorters;
import org.slf4j.LoggerFactory;

/**
 * Stage-4 unit tier, Jingsong's Hadoop order 55 (case
 * mapreduce.jobhistory.datestring.cache.size-add-maxSize--autonomous, B2 + A1-A3).
 * Prints T0/T1/T2/T3a/T3b lines; the evaluation is done outside (unit-eval.py).
 */
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
public class TestSerialNumberIndexCap {
  static final String KEY = JHAdminConfig.MR_HISTORY_DATESTRING_CACHE_SIZE;
  static final String DATE = "2026/12/03".intern();

  static class DropCounter extends AppenderSkeleton {
    volatile int n;
    @Override protected void append(LoggingEvent e) {
      Object m = e.getMessage();
      if (m != null && m.toString().contains("from the SerialNumberIndex")) {
        n++;
      }
    }
    @Override public void close() { }
    @Override public boolean requiresLayout() { return false; }
  }

  static final DropCounter COUNTER = new DropCounter();
  static String base;

  @BeforeClass
  public static void setUpClass() {
    base = System.getProperty("o55.unit.dir");
    Assert.assertNotNull("o55.unit.dir not set", base);
    org.apache.log4j.Logger.getLogger(HistoryFileManager.class).addAppender(COUNTER);
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName().replace(' ', '_')).append(',');
    }
    System.out.println("JVM maxHeap=" + Runtime.getRuntime().maxMemory() + " gcs=" + gcs
        + " java.version=" + System.getProperty("java.version"));
  }

  /** {TreeMap$Entry instances, HashSet instances, Total bytes} of live objects (full GC). */
  static long[] histo() throws Exception {
    MBeanServer mbs = ManagementFactory.getPlatformMBeanServer();
    ObjectName on = new ObjectName("com.sun.management:type=DiagnosticCommand");
    String out = (String) mbs.invoke(on, "gcClassHistogram",
        new Object[] {new String[0]}, new String[] {String[].class.getName()});
    long entry = 0, hs = 0, total = -1;
    for (String l : out.split("\n")) {
      String[] f = l.trim().split("\\s+");
      if (f.length >= 4 && f[0].endsWith(":")) {
        if (f[3].equals("java.util.TreeMap$Entry")) {
          entry = Long.parseLong(f[1]);
        } else if (f[3].equals("java.util.HashSet")) {
          hs = Long.parseLong(f[1]);
        }
      } else if (f.length >= 3 && f[0].equals("Total")) {
        total = Long.parseLong(f[2]);
      }
    }
    return new long[] {entry, hs, total};
  }

  static long usedMx() throws InterruptedException {
    for (int i = 0; i < 3; i++) {
      System.gc();
    }
    Thread.sleep(200);
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  @SuppressWarnings("unchecked")
  static SortedMap<String, Set<String>> cacheOf(Object index) throws Exception {
    Field f = index.getClass().getDeclaredField("cache");
    f.setAccessible(true);
    return (SortedMap<String, Set<String>>) f.get(index);
  }

  static Object newIndex(int cap) throws Exception {
    Class<?> c = Class.forName(
        "org.apache.hadoop.mapreduce.v2.hs.HistoryFileManager$SerialNumberIndex");
    Constructor<?> k = c.getDeclaredConstructor(int.class);
    k.setAccessible(true);
    return k.newInstance(cap);
  }

  static Method addMethod(Object index) throws Exception {
    Method m = index.getClass().getDeclaredMethod("add", String.class, String.class);
    m.setAccessible(true);
    return m;
  }

  /** A2 instrument check on known objects. */
  @Test
  public void t0Instruments() throws Exception {
    long[] h0 = histo();
    List<Set<String>> keep = new ArrayList<Set<String>>();
    for (int i = 0; i < 10000; i++) {
      keep.add(new HashSet<String>());
    }
    long[] h1 = histo();
    int before = COUNTER.n;
    LoggerFactory.getLogger(HistoryFileManager.class)
        .error("t0 check: Dropping 999999 from the SerialNumberIndex (instrument check)");
    int counted = COUNTER.n - before;
    System.out.println("T0 dHashSet=" + (h1[1] - h0[1]) + " dTotal=" + (h1[2] - h0[2])
        + " keep=" + keep.size() + " appenderCounted=" + counted);
    COUNTER.n = 0;
  }

  /** Test 1: full path through HistoryFileManager.initExisting, N = 5000 serial dirs. */
  @Test
  public void t1InitExisting() throws Exception {
    final int n = 5000;
    int[] caps = {1000, 4999, 5000, 5001, 200000};
    for (int cap : caps) {
      File b = new File(base);
      FileUtil.fullyDelete(b);
      File day = new File(b, "done/2026/12/03");
      for (int i = 1; i <= n; i++) {
        File d = new File(day, String.format("%06d", i));
        Assert.assertTrue(d.mkdirs());
      }
      Configuration conf = new Configuration();
      conf.set("fs.defaultFS", "file:///");
      conf.set(JHAdminConfig.MR_HISTORY_DONE_DIR, "file://" + b.getAbsolutePath() + "/done");
      conf.set(JHAdminConfig.MR_HISTORY_INTERMEDIATE_DONE_DIR,
          "file://" + b.getAbsolutePath() + "/inter");
      conf.setInt(KEY, cap);
      COUNTER.n = 0;
      System.out.println("T1-BEGIN cap=" + cap);
      HistoryFileManager hfm = new HistoryFileManager();
      hfm.init(conf);
      hfm.initExisting();
      int drops = COUNTER.n;
      System.out.println("T1-END cap=" + cap);
      Field f = HistoryFileManager.class.getDeclaredField("serialNumberIndex");
      f.setAccessible(true);
      SortedMap<String, Set<String>> cache = cacheOf(f.get(hfm));
      System.out.println("T1 cap=" + cap + " N=" + n + " size=" + cache.size()
          + " firstKey=" + cache.firstKey() + " lastKey=" + cache.lastKey()
          + " drops=" + drops + " confCap=" + conf.getInt(KEY, -1));
      hfm.stop();
    }
    FileUtil.fullyDelete(new File(base));
  }

  /** Test 2: heap per key, N = 250000, class histogram of live objects (A2). */
  @Test
  public void t2Heap() throws Exception {
    final int n = 250000;
    int[] caps = {25000, 100000, 200000, 1000000};
    Object index = null;
    for (int cap : caps) {
      index = null;
      long[] h0 = histo();
      long u0 = usedMx();
      index = newIndex(cap);
      Method add = addMethod(index);
      COUNTER.n = 0;
      // the ERROR lines of evictions are counted, not printed per line here
      for (int i = 1; i <= n; i++) {
        add.invoke(index, String.format("%06d", i), DATE);
      }
      int drops = COUNTER.n;
      long[] h1 = histo();
      long u1 = usedMx();
      SortedMap<String, Set<String>> cache = cacheOf(index);
      System.out.println("T2 cap=" + cap + " N=" + n + " size=" + cache.size()
          + " dEntry=" + (h1[0] - h0[0]) + " dHashSet=" + (h1[1] - h0[1])
          + " dTotal=" + (h1[2] - h0[2]) + " dUsedMx=" + (u1 - u0) + " drops=" + drops
          + " firstKey=" + cache.firstKey() + " lastKey=" + cache.lastKey());
    }
    index = null;
  }

  /** Test 3: edge checks (self-eviction NPE; per-key value sets not bounded). */
  @Test
  public void t3Edges() throws Exception {
    Object index = newIndex(1000);
    Method add = addMethod(index);
    for (int i = 1; i <= 1000; i++) {
      add.invoke(index, String.format("%06d", i), DATE);
    }
    String thrown = "none";
    String at = "";
    try {
      add.invoke(index, "000000", DATE);
    } catch (InvocationTargetException e) {
      Throwable c = e.getCause();
      thrown = c.getClass().getName();
      if (c.getStackTrace().length > 0) {
        at = c.getStackTrace()[0].toString();
      }
    }
    SortedMap<String, Set<String>> cache = cacheOf(index);
    System.out.println("T3a cap=1000 thrown=" + thrown + " at=" + at + " size=" + cache.size()
        + " has000000=" + cache.containsKey("000000") + " firstKey=" + cache.firstKey());

    Object idx2 = newIndex(10);
    Method add2 = addMethod(idx2);
    for (int y = 1000; y < 2000; y++) {
      add2.invoke(idx2, "000005", String.format("%04d/01/01", y));
    }
    SortedMap<String, Set<String>> c2 = cacheOf(idx2);
    System.out.println("T3b cap=10 keys=" + c2.size() + " setSize=" + c2.get("000005").size());
  }
}
