/*
 * Stage-4 harness, order 38: hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous.
 * The case file's B2 class TestWriterQueueCap (B2a), as amended A2 (2026-12-08, before any reading):
 *  - one ordered @Test (JUnit 5 does not order methods): a discarded warm-up arm (T = 3, Q = 64), then U1 for
 *    (T, Q) = (3, 1), (3, 16), (3, 64), (3, 256), (1, 64) as filed (B2b), then U2 (T = 1, Q = 64, batch in flight);
 *  - every cache is the filed NoWriterBucketCache: BucketCache("offheap", 64 MiB, 64 KiB, null, T, Q, null, 60000,
 *    conf), the constructor BlockCacheFactory.createBucketCache uses for the key (BlockCacheFactory.java:257-259),
 *    with startWriterThreads() overridden so the writer queues never drain;
 *  - the filed workload: fresh 64 KiB blocks (CacheTestUtils.generateHFileBlocks(65536, 1), random unique key, no
 *    reference kept by the test) offered with cacheBlock(key, block) (wait = false -> the offer at BucketCache.java:623)
 *    until every writer queue is full, then EXTRA = 1000 more;
 *  - A2: the admitted set is predicted per key before it is offered with the source's own queue rule
 *    (BucketCache.java:612): queue = (key.hashCode() & 0x7FFFFFFF) % T; with no drain, queue i admits the first Q of
 *    its offers, so staged count and heapSize() are predicted exactly;
 *  - A2: retained heap is read TLAB-free from this JVM's own `jcmd GC.class_histogram` (live objects after a forced
 *    full GC): Total bytes, `[B` bytes and the live BucketCache$RAMQueueEntry count, after runFinalization + GC twice;
 *  - A2: in U2 the test's own batch list is cleared (after recording its size) before the after-drain reading, so the
 *    test holds no block reference at any reading;
 *  - the test asserts nothing: analyze.py applies the frozen bands (A3) to the O38-U lines, so every arm runs.
 */
package org.apache.hadoop.hbase.io.hfile.bucket;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.BlockingQueue;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.io.hfile.BlockCacheKey;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils;
import org.apache.hadoop.hbase.io.hfile.CacheTestUtils.HFileBlockPair;
import org.apache.hadoop.hbase.io.hfile.HFileBlock;
import org.apache.hadoop.hbase.testclassification.IOTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(IOTests.TAG)
@Tag(SmallTests.TAG)
public class TestWriterQueueCap {
  static final int BLK = 64 * 1024;
  static final int EXTRA = 1000;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final String RQE = "org.apache.hadoop.hbase.io.hfile.bucket.BucketCache$RAMQueueEntry";

  /** The filed B2a class: BucketCache whose writer threads never start, so queues never drain. */
  static class NoWriterBucketCache extends BucketCache {
    NoWriterBucketCache(int t, int q) throws IOException {
      super("offheap", 64L * 1024 * 1024, BLK, null, t, q, null, 60000, HBaseConfiguration.create());
    }

    @Override
    protected void startWriterThreads() {
    }
  }

  /** Offer statistics: per-queue offers and predicted admissions (first Q per queue, no drain). */
  static class Stats {
    long attempts;
    int[] offers;
    int[] admitted;
    long expHeap;
    long minBlockHeap = Long.MAX_VALUE, maxBlockHeap = Long.MIN_VALUE;

    Stats(int t) {
      offers = new int[t];
      admitted = new int[t];
    }

    long expAdmitted() {
      long s = 0;
      for (int a : admitted) {
        s += a;
      }
      return s;
    }
  }

  static int queueOf(BlockCacheKey k, int t) {
    return (k.hashCode() & 0x7FFFFFFF) % t; // BucketCache.java:612
  }

  static boolean allFull(BucketCache bc) {
    for (BlockingQueue<BucketCache.RAMQueueEntry> q : bc.writerQueues) {
      if (q.remainingCapacity() > 0) {
        return false;
      }
    }
    return true;
  }

  static long queued(BucketCache bc) {
    long s = 0;
    for (BlockingQueue<BucketCache.RAMQueueEntry> q : bc.writerQueues) {
      s += q.size();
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

  static void offerOne(BucketCache bc, Stats s, int t, int q) {
    HFileBlockPair p = CacheTestUtils.generateHFileBlocks(BLK, 1)[0];
    int qi = queueOf(p.getBlockName(), t);
    long h = p.getBlock().heapSize();
    s.minBlockHeap = Math.min(s.minBlockHeap, h);
    s.maxBlockHeap = Math.max(s.maxBlockHeap, h);
    s.offers[qi]++;
    if (s.admitted[qi] < q) { // prediction: every fill starts with empty queues, no drain
      s.admitted[qi]++;
      s.expHeap += h;
    }
    bc.cacheBlock(p.getBlockName(), p.getBlock()); // wait = false -> bq.offer(re) at BucketCache.java:623
    s.attempts++;
  }

  /** The filed fill(): insert fresh blocks until every queue is full, then EXTRA more. */
  static Stats fill(BucketCache bc, int t, int q) {
    Stats s = new Stats(t);
    while (!allFull(bc) && s.attempts < 100L * t * q + 10000) {
      offerOne(bc, s, t, q);
    }
    boolean fullBeforeExtra = allFull(bc);
    for (int i = 0; i < EXTRA; i++) {
      offerOne(bc, s, t, q);
    }
    if (!fullBeforeExtra) {
      s.attempts = -s.attempts; // flagged: the loop limit ended the fill before every queue was full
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
          String x = line.trim();
          String[] f = x.split("\\s+");
          if (x.startsWith("Total")) {
            totalLine = x;
            total = Long.parseLong(f[f.length - 1]);
          } else if (f.length == 4 && f[3].equals("[B")) {
            bLine = x;
            bytesB = Long.parseLong(f[2]);
          } else if (f.length == 4 && f[3].equals(RQE)) {
            rLine = x;
            rqe = Long.parseLong(f[1]);
          }
        }
      }
      p.waitFor();
    } catch (Exception e) {
      System.out.printf("O38-HIST %s ERROR %s%n", tag, e);
    }
    System.out.printf("O38-HIST %s | %s | %s | %s%n", tag, totalLine, bLine, rLine);
    return new long[] { total, bytesB, rqe };
  }

  static String a(int[] x) {
    return Arrays.toString(x).replace(" ", "");
  }

  /** U1 (B2c): fill to the limit and EXTRA past it with writers not running; read counts and retained heap. */
  static void runU1(String arm, int t, int q) throws Exception {
    NoWriterBucketCache bc = new NoWriterBucketCache(t, q);
    boolean init = bc.waitForCacheInitialization(10000);
    long[] h0 = hist(arm + "-H0");
    Stats s = fill(bc, t, q);
    long[] h1 = hist(arm + "-H1");
    System.out.printf(
      "O38-U1 arm=%s T=%d Q=%d init=%b attempts=%d offersPerQueue=%s expPerQueue=%s queuePerQueue=%s allFull=%b"
        + " expAdmitted=%d queued=%d staged=%d blockCount=%d failed=%d heapSize=%d expHeapSize=%d"
        + " blockHeapMin=%d blockHeapMax=%d H0=%d H1=%d dTotal=%d dB=%d rqeH0=%d rqeH1=%d%n",
      arm, t, q, init, s.attempts, a(s.offers), a(s.admitted), a(queueSizes(bc)), allFull(bc),
      s.expAdmitted(), queued(bc), bc.ramCache.delegate.size(), bc.getBlockCount(),
      bc.getStats().getFailedInserts(), bc.heapSize(), s.expHeap, s.minBlockHeap, s.maxBlockHeap, h0[0],
      h1[0], h1[0] - h0[0], h1[1] - h0[1], h0[2], h1[2]);
    bc.shutdown();
    Thread.sleep(2000); // the async cleanup clears the queues and ramCache
  }

  /** U2 (B2c): one batch in flight (taken the way a writer does), refill, then doDrain the batch. */
  static void runU2() throws Exception {
    int t = 1, q = 64;
    NoWriterBucketCache bc = new NoWriterBucketCache(t, q);
    boolean init = bc.waitForCacheInitialization(10000);
    long[] h0 = hist("U2-H0");
    Stats s1 = fill(bc, t, q);
    long staged1 = bc.ramCache.delegate.size();
    List<BucketCache.RAMQueueEntry> batch =
      BucketCache.getRAMQueueEntries(bc.writerQueues.get(0), new ArrayList<>());
    int batchSize = batch.size();
    long afterTake = bc.ramCache.delegate.size();
    long queuedAfterTake = queued(bc);
    Stats s2 = fill(bc, t, q);
    long peak = bc.ramCache.delegate.size();
    long queuedPeak = queued(bc);
    long heapSizePeak = bc.heapSize();
    long[] hPeak = hist("U2-Hpeak");
    bc.doDrain(batch, ByteBuffer.allocate(HFileBlock.BLOCK_METADATA_SPACE));
    batch.clear(); // A2: the test keeps no reference to the drained blocks
    batch = null;
    long afterDrain = bc.ramCache.delegate.size();
    long queuedAfterDrain = queued(bc);
    long backing = bc.getBackingMap().size();
    long heapSizeAfter = bc.heapSize();
    long[] hAfter = hist("U2-Hafter");
    System.out.printf(
      "O38-U2 T=%d Q=%d init=%b attempts1=%d attempts2=%d staged1=%d batch=%d ramAfterTake=%d queuedAfterTake=%d"
        + " ramPeak=%d queuedPeak=%d ramAfterDrain=%d queuedAfterDrain=%d backingMap=%d heapSizePeak=%d"
        + " heapSizeAfter=%d failed=%d H0=%d Hpeak=%d Hafter=%d dPeak=%d dAfter=%d rqeH0=%d rqePeak=%d"
        + " rqeAfter=%d realCacheSize=%d%n",
      t, q, init, s1.attempts, s2.attempts, staged1, batchSize, afterTake, queuedAfterTake, peak,
      queuedPeak, afterDrain, queuedAfterDrain, backing, heapSizePeak, heapSizeAfter,
      bc.getStats().getFailedInserts(), h0[0], hPeak[0], hAfter[0], hPeak[0] - h0[0], hAfter[0] - h0[0],
      h0[2], hPeak[2], hAfter[2], bc.size());
    bc.shutdown();
    Thread.sleep(2000);
  }

  @Test
  public void testWriterQueueCap() throws Exception {
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName().replace(' ', '_')).append(';');
    }
    System.out.printf("O38-ENV java=%s maxHeap=%d gcs=%s args=%s%n", System.getProperty("java.version"),
      Runtime.getRuntime().maxMemory(), gcs,
      ManagementFactory.getRuntimeMXBean().getInputArguments().toString().replace(' ', '_'));
    runU1("warmup", 3, 64); // discarded (A2)
    int[][] arms = { { 3, 1 }, { 3, 16 }, { 3, 64 }, { 3, 256 }, { 1, 64 } };
    for (int[] x : arms) {
      runU1("T" + x[0] + "Q" + x[1], x[0], x[1]);
    }
    runU2();
    System.out.println("O38-END");
  }
}
