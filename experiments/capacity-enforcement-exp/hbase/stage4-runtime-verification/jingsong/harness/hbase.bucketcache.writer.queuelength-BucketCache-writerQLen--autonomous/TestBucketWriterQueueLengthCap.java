/*
 * Stage-4 harness, order 36: hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous.
 * The case file's B2e class, as amended A1-A4 (see case-amended.md). Copied into the per-case source copy at
 * hbase-server/src/test/java/org/apache/hadoop/hbase/io/hfile/bucket/ (same package: package-private writerQueues,
 * ramCache.delegate, startWriterThreads(), putIntoBackingMap()).
 *
 * The test RECORDS readings (lines "O36|...", also written to $O36_OUT); the frozen bands are evaluated by
 * analyze.py. It asserts only setup preconditions (cache enabled, writer reached the stall point), so one missed
 * band never hides the readings of the later parts.
 */
package org.apache.hadoop.hbase.io.hfile.bucket;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.io.hfile.BlockCache;
import org.apache.hadoop.hbase.io.hfile.BlockCacheFactory;
import org.apache.hadoop.hbase.io.hfile.BlockCacheKey;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils;
import org.apache.hadoop.hbase.io.hfile.CombinedBlockCache;
import org.apache.hadoop.hbase.io.hfile.HFileBlock;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestBucketWriterQueueLengthCap {

  static final int BLK = 8192;
  static final long CAP = 64L << 20;
  static PrintWriter out;

  static synchronized void log(String s) {
    String line = "O36|" + System.currentTimeMillis() + "|" + s;
    System.out.println(line);
    if (out != null) {
      out.println(line);
      out.flush();
    }
  }

  @BeforeAll
  public static void open() throws IOException {
    String p = System.getenv("O36_OUT");
    if (p != null) {
      out = new PrintWriter(new FileWriter(p, true));
    }
    Runtime rt = Runtime.getRuntime();
    StringBuilder gcs = new StringBuilder();
    for (java.lang.management.GarbageCollectorMXBean gc : ManagementFactory
      .getGarbageCollectorMXBeans()) {
      gcs.append(gc.getName()).append(';');
    }
    log("ENV|java=" + System.getProperty("java.version") + "|maxHeap=" + rt.maxMemory() + "|gcs="
      + gcs + "|args=" + ManagementFactory.getRuntimeMXBean().getInputArguments());
  }

  @AfterAll
  public static void close() {
    if (out != null) {
      out.close();
    }
  }

  /** Writers never start (as TestBucketWriterThread.MockBucketCache). */
  static class NoWriterCache extends BucketCache {
    NoWriterCache(int t, int q) throws IOException {
      super("offheap", CAP, BLK, null, t, q, null, 60_000, HBaseConfiguration.create());
    }

    @Override
    protected void startWriterThreads() {
    }
  }

  /** Writers start only on demand and stall in putIntoBackingMap until the gate opens. */
  static class StalledCache extends BucketCache {
    volatile boolean allowStart; // no initializer: false during super()
    volatile CountDownLatch gate, entered;

    StalledCache(int t, int q) throws IOException {
      super("offheap", CAP, BLK, null, t, q, null, 60_000, HBaseConfiguration.create());
    }

    @Override
    protected void startWriterThreads() {
      if (allowStart) {
        super.startWriterThreads();
      }
    }

    @Override
    protected void putIntoBackingMap(BlockCacheKey k, BucketEntry e) {
      entered.countDown();
      try {
        gate.await();
      } catch (InterruptedException ie) {
        Thread.currentThread().interrupt();
      }
      super.putIntoBackingMap(k, e);
    }
  }

  static String state(BucketCache bc) {
    StringBuilder qs = new StringBuilder();
    int sum = 0;
    for (int i = 0; i < bc.writerQueues.size(); i++) {
      int s = bc.writerQueues.get(i).size();
      sum += s;
      qs.append(i == 0 ? "" : ",").append(s);
    }
    return "queues=" + qs + "|qsum=" + sum + "|ram=" + bc.ramCache.delegate.size() + "|heapSize="
      + bc.heapSize() + "|failed=" + bc.getStats().getFailedInserts() + "|blockCount="
      + bc.getBlockCount() + "|backingMap=" + bc.getBackingMap().size();
  }

  // ---------------------------------------------------------------- U0: key -> queue capacity
  @Test
  @Order(0)
  public void u0Wiring() throws Exception {
    for (Integer q : new Integer[] { 16, null, 1024 }) {
      Configuration conf = HBaseConfiguration.create();
      conf.set("hbase.bucketcache.ioengine", "offheap");
      conf.set("hbase.bucketcache.size", "64");
      if (q != null) {
        conf.setInt("hbase.bucketcache.writer.queuelength", q);
      }
      BlockCache bc = BlockCacheFactory.createBlockCache(conf);
      try {
        BucketCache b = (BucketCache) ((CombinedBlockCache) bc).getSecondLevelCache();
        StringBuilder rc = new StringBuilder();
        for (int i = 0; i < b.writerQueues.size(); i++) {
          rc.append(i == 0 ? "" : ",").append(b.writerQueues.get(i).remainingCapacity());
        }
        log("U0|key=" + (q == null ? "unset" : q) + "|queues=" + b.writerQueues.size()
          + "|remainingCapacity=" + rc);
      } finally {
        bc.shutdown();
      }
    }
  }

  // ---------------------------------------------------------------- U1 (Part 1): writers never start
  @Test
  @Order(1)
  public void u1Part1() throws Exception {
    HFileBlock[] blocks = gen8();
    long h = blocks[0].heapSize();
    for (HFileBlock b : blocks) {
      assertTrue(b.heapSize() == h, "generated blocks differ in heapSize");
    }
    log("U1|H=" + h + "|serializedLength=" + blocks[0].getSerializedLength());
    for (int t : new int[] { 1, 3 }) {
      for (int q : new int[] { 1, 16, 64, 1024 }) {
        part1(t, q, 4 * t * q + 100, blocks, "arm");
      }
    }
    // control: Q larger than the number of offers (N = 4*64+100 = 356, Q = 357, T = 1)
    part1(1, 357, 356, blocks, "control");
  }

  static HFileBlock[] gen8() {
    CacheTestUtils.HFileBlockPair[] p = CacheTestUtils.generateHFileBlocks(BLK, 8);
    HFileBlock[] b = new HFileBlock[p.length];
    for (int i = 0; i < p.length; i++) {
      b[i] = p[i].getBlock();
    }
    return b;
  }

  void part1(int t, int q, int n, HFileBlock[] blocks, String kind) throws Exception {
    NoWriterCache bc = new NoWriterCache(t, q);
    try {
      assertTrue(bc.waitForCacheInitialization(10000), "cache not enabled");
      for (int i = 0; i < n; i++) {
        bc.cacheBlock(new BlockCacheKey("f" + i, 0), blocks[i % blocks.length]);
      }
      log("U1|" + kind + "|T=" + t + "|Q=" + q + "|N=" + n + "|" + state(bc));
    } finally {
      bc.shutdown();
    }
  }

  // ---------------------------------------------------------------- U2 (Part 2): writer stalled mid-drain
  @Test
  @Order(2)
  public void u2Part2() throws Exception {
    HFileBlock[] blocks = gen8();
    for (int q : new int[] { 16, 64, 1024 }) {
      StalledCache bc = new StalledCache(1, q);
      try {
        assertTrue(bc.waitForCacheInitialization(10000), "cache not enabled");
        bc.gate = new CountDownLatch(1);
        bc.entered = new CountDownLatch(1);
        for (int i = 0; i < q; i++) {
          bc.cacheBlock(new BlockCacheKey("a" + i, 0), blocks[i % 8]);
        }
        log("U2|Q=" + q + "|phase=prestart|" + state(bc));
        bc.allowStart = true;
        bc.startWriterThreads();
        boolean e = bc.entered.await(10, TimeUnit.SECONDS);
        log("U2|Q=" + q + "|phase=stalled|entered=" + e + "|" + state(bc));
        assertTrue(e, "writer never reached putIntoBackingMap");
        for (int i = 0; i < 3 * q; i++) {
          bc.cacheBlock(new BlockCacheKey("b" + i, 0), blocks[i % 8]);
        }
        log("U2|Q=" + q + "|phase=plus3Q|" + state(bc));
        bc.gate.countDown();
        long dl = System.currentTimeMillis() + 10_000;
        while (bc.ramCache.delegate.size() > 0 && System.currentTimeMillis() < dl) {
          Thread.sleep(10);
        }
        log("U2|Q=" + q + "|phase=gateopen|" + state(bc));
      } finally {
        if (bc.gate != null) {
          bc.gate.countDown();
        }
        bc.shutdown();
      }
    }
  }

  // ---------------------------------------------------------------- U3 (Part 3): concurrent race
  @Test
  @Order(3)
  public void u3Part3() throws Exception {
    final HFileBlock[] blocks = gen8();
    final int t = 3, q = 64, producers = 8;
    final StalledCache bc = new StalledCache(t, q);
    try {
      assertTrue(bc.waitForCacheInitialization(10000), "cache not enabled");
      bc.gate = new CountDownLatch(1);
      bc.entered = new CountDownLatch(t);
      final AtomicBoolean stop = new AtomicBoolean(false);
      final AtomicBoolean started = new AtomicBoolean(false);
      final AtomicInteger maxRam = new AtomicInteger(), maxRamAfterStart = new AtomicInteger();
      final AtomicInteger maxQsum = new AtomicInteger(), samples = new AtomicInteger();
      final long[] offers = new long[producers];
      List<Thread> ts = new ArrayList<>();
      for (int p = 0; p < producers; p++) {
        final int id = p;
        ts.add(new Thread(() -> {
          long n = 0;
          while (!stop.get()) {
            bc.cacheBlock(new BlockCacheKey("p" + id + "_" + n, 0), blocks[(int) (n % 8)]);
            n++;
          }
          offers[id] = n;
        }, "o36-producer-" + p));
      }
      Thread sampler = new Thread(() -> {
        while (!stop.get()) {
          int r = bc.ramCache.delegate.size();
          int s = 0;
          for (int i = 0; i < t; i++) {
            s += bc.writerQueues.get(i).size();
          }
          maxRam.accumulateAndGet(r, Math::max);
          if (started.get()) {
            maxRamAfterStart.accumulateAndGet(r, Math::max);
          }
          maxQsum.accumulateAndGet(s, Math::max);
          samples.incrementAndGet();
          try {
            Thread.sleep(1);
          } catch (InterruptedException ie) {
            return;
          }
        }
      }, "o36-sampler");
      sampler.start();
      for (Thread th : ts) {
        th.start();
      }
      Thread.sleep(100);
      log("U3|phase=before-writers|" + state(bc));
      bc.allowStart = true;
      bc.startWriterThreads();
      started.set(true);
      Thread.sleep(4900);
      stop.set(true);
      for (Thread th : ts) {
        th.join();
      }
      sampler.join();
      long total = 0;
      for (long o : offers) {
        total += o;
      }
      boolean allEntered = bc.entered.await(1, TimeUnit.SECONDS);
      log("U3|T=" + t + "|Q=" + q + "|producers=" + producers + "|offers=" + total + "|samples="
        + samples.get() + "|maxRam=" + maxRam.get() + "|maxRamAfterStart=" + maxRamAfterStart.get()
        + "|maxQsum=" + maxQsum.get() + "|allWritersStalled=" + allEntered + "|final|" + state(bc));
    } finally {
      if (bc.gate != null) {
        bc.gate.countDown();
      }
      bc.shutdown();
    }
  }

  // ---------------------------------------------------------------- U4 (Part 4): retained heap
  static long[] hist() throws Exception {
    for (int i = 0; i < 2; i++) {
      System.runFinalization();
      System.gc();
    }
    MBeanServer s = ManagementFactory.getPlatformMBeanServer();
    ObjectName on = new ObjectName("com.sun.management:type=DiagnosticCommand");
    String h = (String) s.invoke(on, "gcClassHistogram", new Object[] { null },
      new String[] { String[].class.getName() });
    long total = -1, rqe = 0, hfb = 0, rqeBytes = 0, hfbBytes = 0;
    for (String line : h.split("\n")) {
      String[] f = line.trim().split("\\s+");
      if (f.length >= 3 && f[0].equals("Total")) {
        total = Long.parseLong(f[2]);
      } else if (f.length >= 4) {
        if (f[3].equals("org.apache.hadoop.hbase.io.hfile.bucket.BucketCache$RAMQueueEntry")) {
          rqe = Long.parseLong(f[1]);
          rqeBytes = Long.parseLong(f[2]);
        } else if (f[3].equals("org.apache.hadoop.hbase.io.hfile.HFileBlock")) {
          hfb = Long.parseLong(f[1]);
          hfbBytes = Long.parseLong(f[2]);
        }
      }
    }
    return new long[] { total, rqe, hfb, rqeBytes, hfbBytes };
  }

  static void offerFresh(BucketCache bc, int n, String prefix) {
    for (int i = 0; i < n; i++) {
      HFileBlock b = CacheTestUtils.generateHFileBlocks(BLK, 1)[0].getBlock();
      bc.cacheBlock(new BlockCacheKey(prefix + i, 0), b);
    }
  }

  @Test
  @Order(4)
  public void u4Part4() throws Exception {
    String[] arms = { "warmup16", "Q16", "Q1024" };
    int[] qs = { 16, 16, 1024 };
    for (int a = 0; a < arms.length; a++) {
      int q = qs[a];
      int n = 4 * 3 * q + 100;
      Thread.sleep(2000); // let earlier caches' cleanup threads finish
      NoWriterCache bc = new NoWriterCache(3, q);
      try {
        assertTrue(bc.waitForCacheInitialization(10000), "cache not enabled");
        long[] h0 = hist();
        offerFresh(bc, n, "g");
        long[] h1 = hist();
        log("U4|arm=" + arms[a] + "|T=3|Q=" + q + "|N=" + n + "|base_total=" + h0[0]
          + "|base_rqe=" + h0[1] + "|base_hfb=" + h0[2] + "|after_total=" + h1[0] + "|after_rqe="
          + h1[1] + "|after_hfb=" + h1[2] + "|after_rqeBytes=" + h1[3] + "|after_hfbBytes=" + h1[4]
          + "|dTotal=" + (h1[0] - h0[0]) + "|" + state(bc));
      } finally {
        bc.shutdown();
      }
    }
  }
}
