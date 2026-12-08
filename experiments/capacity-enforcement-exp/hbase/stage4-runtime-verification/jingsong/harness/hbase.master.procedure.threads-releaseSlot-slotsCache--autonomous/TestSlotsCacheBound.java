/*
 * Stage-4 harness, case hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous (order 23).
 * The case file's B2a test, amended before the freeze (A2-A5, 2026-12-08):
 *  - one @Test method running the arms in a fixed order: a discarded warm-up, the GATED grid
 *    (the test thread holds the store's private ReentrantLock `lock` until all M writers are queued
 *    on it in pushData, each holding a filled slot), the NATURAL grid (latch only, as filed) and the
 *    reset control (60 / 80 MiB);
 *  - the store lives only inside runStore(); heapGone is read after that frame has returned
 *    (the filed version re-assigned a variable captured by a lambda and did not compile);
 *  - heap readings after System.runFinalization() + System.gc() x3, read right after the last GC;
 *  - all sync batches recorded (hbase.procedure.store.wal.sync.stats.count = 1,000,000; default 10);
 *  - proc ids start at 2^20 so every insert entry has the same size (3-byte varint);
 *  - readings printed as SLOTREADING lines on stdout and appended to target/slot-readings.txt.
 */
package org.apache.hadoop.hbase.procedure2.store.wal;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedTransferQueue;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantLock;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseCommonTestingUtility;
import org.apache.hadoop.hbase.procedure2.ProcedureTestingUtility;
import org.apache.hadoop.hbase.procedure2.ProcedureTestingUtility.LoadCounter;
import org.apache.hadoop.hbase.procedure2.ProcedureTestingUtility.TestProcedure;
import org.apache.hadoop.hbase.procedure2.util.ByteSlot;
import org.apache.hadoop.hbase.testclassification.MasterTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.CommonFSUtils;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(MasterTests.TAG)
@Tag(MediumTests.TAG)
public class TestSlotsCacheBound {
  private static final int MiB = 1 << 20;
  private static final AtomicLong PROC_ID = new AtomicLong(1L << 20);
  private final HBaseCommonTestingUtility htu = new HBaseCommonTestingUtility();
  private PrintWriter out;

  private void emit(String line) {
    String l = "SLOTREADING " + line;
    System.out.println(l);
    out.println(l);
    out.flush();
  }

  private static Object field(Object o, String name) throws Exception {
    Field f = WALProcedureStore.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(o);
  }

  @SuppressWarnings("unchecked")
  private static LinkedTransferQueue<ByteSlot> cache(WALProcedureStore s) throws Exception {
    return (LinkedTransferQueue<ByteSlot>) field(s, "slotsCache");
  }

  /** [retained bytes, slots with null buffer, slots with buffer > 4 KiB, max buffer length]. */
  private static long[] scan(LinkedTransferQueue<ByteSlot> q, TreeMap<Integer, Integer> lens) {
    long t = 0, nul = 0, big = 0, max = 0;
    for (ByteSlot b : q) {
      byte[] buf = b.getBuffer();
      if (buf == null) {
        nul++;
        continue;
      }
      t += buf.length;
      if (buf.length > 4096) big++;
      max = Math.max(max, buf.length);
      if (lens != null) lens.merge(buf.length, 1, Integer::sum);
    }
    return new long[] { t, nul, big, max };
  }

  private static long heapAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(200);
    }
    System.gc();
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  private WALProcedureStore newStore(int numSlots, Path dir) throws Exception {
    Configuration conf = htu.getConfiguration();
    conf.setBoolean(CommonFSUtils.UNSAFE_STREAM_CAPABILITY_ENFORCE, false);
    conf.setBoolean(WALProcedureStore.USE_HSYNC_CONF_KEY, false);
    conf.setInt(WALProcedureStore.STORE_WAL_SYNC_STATS_COUNT, 1_000_000);
    WALProcedureStore s = ProcedureTestingUtility.createWalStore(conf, dir);
    s.start(numSlots);
    s.recoverLease();
    s.load(new LoadCounter());
    return s;
  }

  /** Runs the workload on a fresh store; returns the line fragment and heapWith/heapStopped. */
  private String runStore(String label, int numSlots, int writers, int payload, int rounds,
    boolean gated, Path dir) throws Exception {
    WALProcedureStore store = newStore(numSlots, dir);
    LinkedTransferQueue<ByteSlot> q = cache(store);
    long[] s0 = scan(q, null);
    emit(String.format("%s phase=afterStart numSlots=%d M=%d S=%d gated=%b cacheSize=%d retained=%d",
      label, numSlots, writers, payload, gated, q.size(), s0[0]));
    ReentrantLock lock = (ReentrantLock) field(store, "lock");
    AtomicInteger errors = new AtomicInteger();
    int minQueued = Integer.MAX_VALUE;
    StringBuilder gateCache = new StringBuilder();
    for (int r = 0; r < rounds; r++) {
      CountDownLatch go = new CountDownLatch(1);
      List<Thread> ts = new ArrayList<>();
      for (int w = 0; w < writers; w++) {
        Thread t = new Thread(() -> {
          try {
            go.await();
            long id = PROC_ID.getAndIncrement();
            store.insert(new TestProcedure(id, 0, new byte[payload]), null);
            store.delete(id);
          } catch (Throwable e) {
            errors.incrementAndGet();
            e.printStackTrace();
          }
        }, "slot-writer-" + label + "-" + r + "-" + w);
        t.start();
        ts.add(t);
      }
      if (gated) {
        lock.lock();
        try {
          go.countDown();
          long deadline = System.currentTimeMillis() + 120_000;
          int queued = 0;
          while (System.currentTimeMillis() < deadline) {
            queued = 0;
            for (Thread t : ts) {
              if (lock.hasQueuedThread(t)) queued++;
            }
            if (queued == writers) break;
            Thread.sleep(5);
          }
          minQueued = Math.min(minQueued, queued);
          gateCache.append(r == 0 ? "" : ",").append(q.size());
        } finally {
          lock.unlock();
        }
      } else {
        go.countDown();
      }
      for (Thread t : ts) t.join();
    }
    int maxBatch = 0, nBatches = 0, overN = 0;
    long sumSynced = 0;
    for (WALProcedureStore.SyncMetrics m : store.getSyncMetrics()) {
      int e = (int) m.getSyncedEntries();
      maxBatch = Math.max(maxBatch, e);
      nBatches++;
      sumSynced += e;
      if (e > numSlots) overN++;
    }
    long heapWith = heapAfterGc();
    TreeMap<Integer, Integer> lens = new TreeMap<>();
    long[] s1 = scan(q, lens);
    int size = q.size();
    store.stop(false);
    long heapStopped = heapAfterGc(); // stop() does not clear slotsCache
    int sizeStopped = q.size();
    FileSystem fs = dir.getFileSystem(htu.getConfiguration());
    fs.delete(dir, true);
    return String.format("phase=afterWorkload numSlots=%d M=%d S=%d rounds=%d gated=%b errors=%d "
      + "gateQueuedMin=%s cacheAtGate=%s cacheSize=%d cacheSizeAfterStop=%d retained=%d nullSlots=%d "
      + "bigSlots=%d maxBuf=%d bufLens=%s maxSyncBatch=%d nBatches=%d batchesOverN=%d sumSynced=%d "
      + "heapWith=%d heapStopped=%d",
      numSlots, writers, payload, rounds, gated, errors.get(),
      gated ? Integer.toString(minQueued) : "na", gated ? gateCache.toString() : "na", size,
      sizeStopped, s1[0], s1[1], s1[2], s1[3], lens.toString().replace(" ", ""), maxBatch,
      nBatches, overN, sumSynced, heapWith, heapStopped);
  }

  private void runOne(String label, int numSlots, int writers, int payload, int rounds,
    boolean gated) throws Exception {
    Path dir = new Path(htu.getDataTestDir(), "slots-" + label);
    String frag = runStore(label, numSlots, writers, payload, rounds, gated, dir);
    long heapGone = heapAfterGc(); // the store was only reachable from runStore's frame
    long heapWith = Long.parseLong(frag.replaceAll(".*heapWith=(\\d+).*", "$1"));
    emit(String.format("%s %s heapGone=%d heapDelta=%d", label, frag, heapGone,
      heapWith - heapGone));
  }

  @Test
  public void testSlotsCacheBound() throws Exception {
    out = new PrintWriter(new FileWriter("target/slot-readings.txt", true));
    try {
      StringBuilder gcs = new StringBuilder();
      for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
        gcs.append(g.getName().replace(' ', '_')).append(';');
      }
      emit(String.format("ENV java=%s maxHeap=%d gcs=%s args=%s", System.getProperty("java.version"),
        Runtime.getRuntime().maxMemory(), gcs,
        ManagementFactory.getRuntimeMXBean().getInputArguments().toString().replace(" ", "")));
      // discarded warm-up arm (lesson of order 7): same workload, small
      runOne("warmup-g", 4, 16, 1 * MiB, 1, true);
      runOne("warmup-n", 4, 16, 1 * MiB, 1, false);
      int[] slotsValues = { 4, 16, 64 };
      int[] writerValues = { 1, 4, 16, 64, 128 };
      for (boolean gated : new boolean[] { true, false }) {
        for (int n : slotsValues) {
          for (int m : writerValues) {
            runOne((gated ? "g" : "n") + "-n" + n + "-m" + m, n, m, 1 * MiB, 3, gated);
          }
        }
      }
      runOne("reset60", 4, 1, 60 * MiB, 1, false); // buffer <= 64 MiB: kept
      runOne("reset80", 4, 1, 80 * MiB, 1, false); // buffer > 64 MiB: dropped by ByteSlot.reset()
      emit("DONE");
    } finally {
      out.close();
    }
  }
}
