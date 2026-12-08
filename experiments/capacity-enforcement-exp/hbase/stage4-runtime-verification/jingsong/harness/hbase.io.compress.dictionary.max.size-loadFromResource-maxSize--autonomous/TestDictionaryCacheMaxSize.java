/*
 * Stage-4 harness, order 21: hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.
 * The case file's B2c test class as amended by A2-A4 (2026-12-08, before any reading):
 *  - discarded warm-up arms before every measured window (A3), none of which creates DictionaryCache.CACHE in tests C/E;
 *  - allocation printed in exact bytes (ThreadMXBean, exact on JDK 8) instead of MiB with two decimals (A3);
 *  - retained heap read from the forced full GC itself: sum over heap pools of MemoryPoolMXBean.getCollectionUsage()
 *    after System.runFinalization()+System.gc() x3 (A3); the filed MemoryMXBean figure is printed as well (recorded only);
 *  - test A runs every probe first and asserts at the end, so one failed assertion does not hide later rows (A2);
 *  - an ENV line from inside the fork (heap, GC, JVM args) (A2).
 * Placed in hbase-compression/hbase-compression-zstd/src/test/java/org/apache/hadoop/hbase/io/compress/zstd/.
 */
package org.apache.hadoop.hbase.io.compress.zstd;

import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.lang.management.MemoryUsage;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.io.compress.DictionaryCache;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(SmallTests.TAG)
public class TestDictionaryCacheMaxSize {
  static final String R4 = DictionaryCache.RESOURCE_SCHEME + "dictcap/dictcap-4m.dict";
  static final String R16 = DictionaryCache.RESOURCE_SCHEME + "dictcap/dictcap-16m.dict";
  static final com.sun.management.ThreadMXBean TMX =
    (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();

  static void env(String test) {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    String xargs = "";
    for (String a : ManagementFactory.getRuntimeMXBean().getInputArguments()) {
      if (a.startsWith("-Xm") || a.startsWith("-XX:")) xargs += a + " ";
    }
    System.out.println("DICTCAP-ENV test=" + test + " java=" + System.getProperty("java.version")
      + " maxHeap=" + Runtime.getRuntime().maxMemory() + " gc=" + gcs + " args=" + xargs.trim()
      + " allocEnabled=" + TMX.isThreadAllocatedMemoryEnabled());
  }

  static Configuration conf(Integer max) {
    Configuration c = new Configuration(false);
    if (max != null) c.setInt(DictionaryCache.DICTIONARY_MAX_SIZE_KEY, max);
    return c;
  }

  static Throwable root(Throwable t) { while (t.getCause() != null) t = t.getCause(); return t; }

  /** Live heap read from the forced full GC itself (collection usage of every heap pool). */
  static long postGcHeap() {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      try { Thread.sleep(200); } catch (InterruptedException e) { }
    }
    long s = 0;
    for (MemoryPoolMXBean p : ManagementFactory.getMemoryPoolMXBeans()) {
      if (p.getType() == MemoryType.HEAP) {
        MemoryUsage cu = p.getCollectionUsage();
        if (cu != null) s += cu.getUsed();
      }
    }
    return s;
  }

  /** The filed instrument (recorded only): MemoryMXBean heap used, read right after postGcHeap(). */
  static long mxUsed() { return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }

  static String shortName(String res) { return res.substring(res.lastIndexOf('/') + 1); }

  /** Drives the check directly; returns len of the result or -1 if rejected. */
  static int probe(String tag, String res, int max) {
    long tid = Thread.currentThread().getId();
    Configuration c = new Configuration(false);
    long a0 = TMX.getThreadAllocatedBytes(tid);
    int n = -1; String outcome;
    try { n = DictionaryCache.loadFromResource(c, res, max).length; outcome = "LOADED"; }
    catch (IOException e) { outcome = "REJECTED"; outcomeMsg = e.getMessage(); }
    long a1 = TMX.getThreadAllocatedBytes(tid);
    System.out.println("DICTCAP-" + tag + " res=" + shortName(res) + " max=" + max + " outcome=" + outcome
      + " len=" + n + " allocB=" + (a1 - a0)
      + ("REJECTED".equals(outcome) ? " msg=" + outcomeMsg : ""));
    outcomeMsg = null;
    return n;
  }
  static String outcomeMsg;

  @Test public void testA_boundary() {
    env("A");
    probe("W", R4, 8192);    // warm-up (class loading, rejection path), discarded
    probe("W", R4, 8388608); // warm-up (load + toByteArray path), discarded
    probe("W", R4, 8192);    // warm-up again, discarded
    List<int[]> got = new ArrayList<>();
    got.add(new int[] { -1, probe("A", R4, 4194303) });
    got.add(new int[] { 4194304, probe("A", R4, 4194304) });
    got.add(new int[] { 4194304, probe("A", R4, 8388608) });
    got.add(new int[] { 4194304, probe("A", R4, DictionaryCache.DEFAULT_DICTIONARY_MAX_SIZE) });
    got.add(new int[] { -1, probe("A", R16, 4194304) });
    got.add(new int[] { -1, probe("A", R16, DictionaryCache.DEFAULT_DICTIONARY_MAX_SIZE) });
    got.add(new int[] { 16777216, probe("A", R16, 33554432) });
    System.out.println("DICTCAP-A done rows=" + got.size());
    for (int[] g : got) assertEquals(g[0], g[1]);
  }

  /** The first conf that creates the static cache freezes the limit (secondary, A4). */
  @Test public void testB_firstConfFreezesLimit() {
    env("B");
    RuntimeException e1 = assertThrows(RuntimeException.class,
      () -> DictionaryCache.getDictionary(conf(4194304), R16));
    System.out.println("DICTCAP-B first: " + root(e1).getMessage());
    RuntimeException e2 = assertThrows(RuntimeException.class,
      () -> DictionaryCache.getDictionary(conf(33554432), R16));
    System.out.println("DICTCAP-B second: " + root(e2).getMessage());
    System.out.println("DICTCAP-B contains=" + DictionaryCache.contains(R16));
    assertTrue(root(e2).getMessage().contains("limit=4194304"));
    assertFalse(DictionaryCache.contains(R16));
  }

  /** Within the limit: one D-byte array is retained by the cache. */
  @Test public void testC_withinLimitRetained() throws IOException {
    env("C");
    // warm-up without creating DictionaryCache.CACHE (A3), discarded
    DictionaryCache.loadFromResource(new Configuration(false), R16, 33554432);
    try { DictionaryCache.loadFromResource(new Configuration(false), R4, 8192); } catch (IOException e) { }
    long u0 = postGcHeap(); long m0 = mxUsed();
    byte[] d1 = DictionaryCache.getDictionary(conf(33554432), R16);
    byte[] d2 = DictionaryCache.getDictionary(conf(33554432), R16);
    int len = d1.length; boolean same = d1 == d2; boolean contains = DictionaryCache.contains(R16);
    d1 = null; d2 = null;
    long u1 = postGcHeap(); long m1 = mxUsed();
    System.out.println("DICTCAP-C len=" + len + " same=" + same + " contains=" + contains
      + " retainedB=" + (u1 - u0) + " u0=" + u0 + " u1=" + u1 + " mxRetainedB=" + (m1 - m0));
    assertEquals(16777216, len);
    assertTrue(same);
    assertTrue(contains);
  }

  /** Over the limit: nothing retained. */
  @Test public void testE_defaultRejects() throws IOException {
    env("E");
    // warm-up without creating DictionaryCache.CACHE (A3), discarded
    try { DictionaryCache.loadFromResource(new Configuration(false), R16, 10485760); } catch (IOException e) { }
    DictionaryCache.loadFromResource(new Configuration(false), R4, 8388608);
    long u0 = postGcHeap(); long m0 = mxUsed();
    RuntimeException e = assertThrows(RuntimeException.class,
      () -> DictionaryCache.getDictionary(conf(null), R16));
    boolean contains = DictionaryCache.contains(R16);
    long u1 = postGcHeap(); long m1 = mxUsed();
    System.out.println("DICTCAP-E msg=" + root(e).getMessage());
    System.out.println("DICTCAP-E contains=" + contains + " retainedB=" + (u1 - u0) + " u0=" + u0
      + " u1=" + u1 + " mxRetainedB=" + (m1 - m0));
    assertTrue(root(e).getMessage().contains("limit=10485760"));
    assertFalse(contains);
  }

  /** Control: exposes the loader-closure defect (A3 step 7); not part of the claim. */
  @Test public void testD_closureControl() {
    env("D");
    byte[] a = DictionaryCache.getDictionary(conf(33554432), R4);
    byte[] b = DictionaryCache.getDictionary(conf(33554432), R16);
    System.out.println("DICTCAP-D first=" + a.length + " second=" + b.length);
  }
}
