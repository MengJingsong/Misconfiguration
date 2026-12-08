/*
 * Stage-4 harness, order 37: hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.
 * The case file's B2 class (TestBucketCacheWriterQueueCap), as amended A2/A3 (2026-12-08):
 *  - one ordered @Test (JUnit 5 does not order methods): a discarded warm-up arm (Q = 64), then test 1 for
 *    Q = 16, 64, 1024, 4096, test 2 (in-flight batch, Q = 256), test 3 (wait path, Q = 16), test 4 (below the
 *    limit, Q = 1024);
 *  - every cache is the filed HeldBC: BucketCache("offheap", 256 MiB, 64 KiB, null, T = 3, Q, null, 60000, conf),
 *    the same constructor BlockCacheFactory.createBucketCache uses for the key (BlockCacheFactory.java:257-259),
 *    with the writer threads held (startWriterThreads overridden) and doDrain gated by a latch (test 2);
 *  - A2: the expected admission per writer queue is computed from each key before it is offered, with the
 *    source's own queue choice (BucketCache.java:612): queue = (key.hashCode() & 0x7FFFFFFF) % T; with no
 *    drain, queue i admits min(Q, n_i) of its n_i offers (the first Q), so the prediction is exact;
 *  - A2: retained heap is read TLAB-free from this JVM's own `jcmd GC.class_histogram` (live objects, forced full
 *    GC) Total, `[B` bytes and the live BucketCache$RAMQueueEntry instance count, after runFinalization + GC twice;
 *  - the test asserts nothing; analyze.py applies the frozen bands (A3) to the O37-U lines.
 */
package org.apache.hadoop.hbase.io.hfile.bucket;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.io.hfile.BlockCacheKey;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils.HFileBlockPair;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestBucketCacheWriterQueueCap {
  static final int BLOCK = 64 * 1024, T = 3;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final String RQE = "org.apache.hadoop.hbase.io.hfile.bucket.BucketCache$RAMQueueEntry";
  static volatile CountDownLatch GATE = new CountDownLatch(0);

  /** The filed HeldBC (B2e): writers not started until releaseWriters(); doDrain waits on GATE. */
  static class HeldBC extends BucketCache {
    HeldBC(int q, Configuration c) throws IOException {
      super("offheap", 256L << 20, BLOCK, null, T, q, null, 60_000, c);
    }

    @Override
    protected void startWriterThreads() {
      /* held */ }

    void releaseWriters() {
      super.startWriterThreads();
    }

    @Override
    void doDrain(List<RAMQueueEntry> e, ByteBuffer m) throws InterruptedException {
      GATE.await();
      super.doDrain(e, m);
    }
  }

  /** Offer statistics: per-queue offers and expected admissions (first Q per queue, no drain). */
  static class Stats {
    int n;
    int[] offers = new int[T];
    int[] admitted = new int[T];
    long expHeap;

    int expAdmitted() {
      int s = 0;
      for (int a : admitted) {
        s += a;
      }
      return s;
    }
  }

  static int queueOf(BlockCacheKey k) {
    return (k.hashCode() & 0x7FFFFFFF) % T; // BucketCache.java:612
  }

  /** Offers n fresh 64 KiB blocks (CacheTestUtils.generateHFileBlocks, random unique key); keeps no reference. */
  static Stats offer(BucketCache bc, int n, boolean wait, int q) {
    Stats s = new Stats();
    s.n = n;
    for (int i = 0; i < n; i++) {
      HFileBlockPair p = CacheTestUtils.generateHFileBlocks(BLOCK, 1)[0];
      int qi = queueOf(p.getBlockName());
      s.offers[qi]++;
      if (s.admitted[qi] < q) {
        s.admitted[qi]++;
        s.expHeap += p.getBlock().heapSize();
      }
      bc.cacheBlock(p.getBlockName(), p.getBlock(), false, wait);
    }
    return s;
  }

  static int[] queueSizes(BucketCache bc) {
    int[] r = new int[bc.writerQueues.size()];
    for (int i = 0; i < r.length; i++) {
      r[i] = bc.writerQueues.get(i).size();
    }
    return r;
  }

  static int queued(BucketCache bc) {
    int s = 0;
    for (BlockingQueue<?> q : bc.writerQueues) {
      s += q.size();
    }
    return s;
  }

  /** Live heap from GC.class_histogram of this JVM: {Total bytes, [B bytes, RAMQueueEntry instances}. */
  static long[] hist(String tag) {
    System.runFinalization();
    System.gc();
    System.runFinalization();
    System.gc();
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    long total = -1, bytesB = -1, rqe = 0;
    String totalLine = "", bLine = "", rLine = "";
    try {
      Process p = new ProcessBuilder(JCMD, pid, "GC.class_histogram").redirectErrorStream(true).start();
      try (BufferedReader r =
        new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"))) {
        String line;
        while ((line = r.readLine()) != null) {
          String t = line.trim();
          String[] f = t.split("\\s+");
          if (t.startsWith("Total")) {
            totalLine = t;
            total = Long.parseLong(f[f.length - 1]);
          } else if (f.length == 4 && f[3].equals("[B")) {
            bLine = t;
            bytesB = Long.parseLong(f[2]);
          } else if (f.length == 4 && f[3].equals(RQE)) {
            rLine = t;
            rqe = Long.parseLong(f[1]);
          }
        }
      }
      p.waitFor();
    } catch (Exception e) {
      System.out.printf("O37-HIST %s ERROR %s%n", tag, e);
    }
    System.out.printf("O37-HIST %s | %s | %s | %s%n", tag, totalLine, bLine, rLine);
    return new long[] { total, bytesB, rqe };
  }

  static String a(int[] x) {
    return Arrays.toString(x).replace(" ", "");
  }

  /** Test 1 (B2c): N = 4*T*Q + 64 offers, writers held; plus the retained-heap reading (A2). */
  static void capArm(String arm, int q) throws Exception {
    HeldBC bc = new HeldBC(q, HBaseConfiguration.create());
    bc.waitForCacheInitialization(10000);
    long[] h0 = hist(arm + "-H0");
    int n = 4 * T * q + 64;
    long t0 = System.nanoTime();
    Stats s = offer(bc, n, false, q);
    long ms = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - t0);
    long[] h1 = hist(arm + "-H1");
    System.out.printf(
      "O37-U1 arm=%s Q=%d T=%d N=%d offersPerQueue=%s expPerQueue=%s queuePerQueue=%s expAdmitted=%d queued=%d"
        + " staged=%d blockCount=%d failed=%d heapSize=%d expHeapSize=%d H0=%d H1=%d dTotal=%d dB=%d rqeH0=%d"
        + " rqeH1=%d offerMs=%d%n",
      arm, q, T, n, a(s.offers), a(s.admitted), a(queueSizes(bc)), s.expAdmitted(), queued(bc),
      bc.ramCache.delegate.size(), bc.getBlockCount(), bc.getStats().getFailedInserts(), bc.heapSize(),
      s.expHeap, h0[0], h1[0], h1[0] - h0[0], h1[1] - h0[1], h0[2], h1[2], ms);
    bc.shutdown();
    Thread.sleep(2000); // the async cleanup thread clears the queues and ramCache
  }

  /** Test 2 (B2c): fill, release gated writers (each takes its queue), refill; staged = both batches. */
  static void inFlight(int q) throws Exception {
    GATE = new CountDownLatch(1);
    HeldBC bc = new HeldBC(q, HBaseConfiguration.create());
    bc.waitForCacheInitialization(10000);
    Stats s1 = offer(bc, 4 * T * q, false, q);
    int staged1 = bc.ramCache.delegate.size(), queued1 = queued(bc);
    bc.releaseWriters();
    long t0 = System.currentTimeMillis();
    while (queued(bc) != 0 && System.currentTimeMillis() - t0 < 30000) {
      Thread.sleep(10);
    }
    int queuedAfterTake = queued(bc);
    Stats s2 = offer(bc, 4 * T * q, false, q);
    Thread.sleep(500);
    int stagedGated = bc.ramCache.delegate.size(), queuedGated = queued(bc);
    long heapGated = bc.heapSize();
    long failedGated = bc.getStats().getFailedInserts();
    GATE.countDown();
    long t1 = System.currentTimeMillis();
    while (!bc.ramCache.isEmpty() && System.currentTimeMillis() - t1 < 30000) {
      Thread.sleep(50);
    }
    long drainMs = System.currentTimeMillis() - t1;
    System.out.printf(
      "O37-U2 Q=%d T=%d N1=%d N2=%d exp1=%d exp2=%d exp1PerQueue=%s exp2PerQueue=%s staged1=%d queued1=%d"
        + " queuedAfterTake=%d stagedGated=%d queuedGated=%d queueGatedPerQueue=%s heapSizeGated=%d"
        + " expHeapSize=%d failedGated=%d stagedAfterRelease=%d queuedAfterRelease=%d drainMs=%d"
        + " blockCountEnd=%d realCacheSize=%d%n",
      q, T, s1.n, s2.n, s1.expAdmitted(), s2.expAdmitted(), a(s1.admitted), a(s2.admitted), staged1,
      queued1, queuedAfterTake, stagedGated, queuedGated, "n/a", heapGated, s1.expHeap + s2.expHeap,
      failedGated, bc.ramCache.delegate.size(), queued(bc), drainMs, bc.getBlockCount(), bc.size());
    bc.shutdown();
    Thread.sleep(2000); // the async cleanup thread clears the queues and ramCache
    GATE = new CountDownLatch(0);
  }

  /** Test 3 (B2c): wait path, QUEUE_ADDITION_WAIT_TIME = 100 ms, N = T*Q + 30. */
  static void waitPath(int q) throws Exception {
    Configuration c = HBaseConfiguration.create();
    c.setLong(BucketCache.QUEUE_ADDITION_WAIT_TIME, 100);
    HeldBC bc = new HeldBC(q, c);
    bc.waitForCacheInitialization(10000);
    int n = T * q + 30;
    long t0 = System.nanoTime();
    Stats s = offer(bc, n, true, q);
    long ms = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - t0);
    System.out.printf(
      "O37-U3 Q=%d T=%d N=%d waitMs=100 offersPerQueue=%s expPerQueue=%s queuePerQueue=%s expAdmitted=%d"
        + " staged=%d failed=%d elapsedMs=%d%n",
      q, T, n, a(s.offers), a(s.admitted), a(queueSizes(bc)), s.expAdmitted(),
      bc.ramCache.delegate.size(), bc.getStats().getFailedInserts(), ms);
    bc.shutdown();
    Thread.sleep(2000); // the async cleanup thread clears the queues and ramCache
  }

  /** Test 4 (B2c): below the limit, Q = 1024, N = 768. */
  static void below(int q, int n) throws Exception {
    HeldBC bc = new HeldBC(q, HBaseConfiguration.create());
    bc.waitForCacheInitialization(10000);
    Stats s = offer(bc, n, false, q);
    System.out.printf(
      "O37-U4 Q=%d T=%d N=%d offersPerQueue=%s expAdmitted=%d staged=%d queued=%d failed=%d heapSize=%d"
        + " expHeapSize=%d%n",
      q, T, n, a(s.offers), s.expAdmitted(), bc.ramCache.delegate.size(), queued(bc),
      bc.getStats().getFailedInserts(), bc.heapSize(), s.expHeap);
    bc.shutdown();
    Thread.sleep(2000); // the async cleanup thread clears the queues and ramCache
  }

  @Test
  public void testWriterQueueCap() throws Exception {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    System.out.printf("O37-ENV java=%s maxHeap=%d gcs=%s args=%s%n", System.getProperty("java.version"),
      Runtime.getRuntime().maxMemory(), gcs,
      ManagementFactory.getRuntimeMXBean().getInputArguments().toString().replace(' ', '_'));
    capArm("warmup", 64); // discarded (A2)
    for (int q : new int[] { 16, 64, 1024, 4096 }) {
      capArm("Q" + q, q);
    }
    inFlight(256);
    waitPath(16);
    below(1024, 768);
    System.out.println("O37-END");
  }
}
