package org.apache.hadoop.hbase.procedure2.store.wal;

import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedTransferQueue;
import java.util.concurrent.atomic.AtomicLong;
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
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Tag(MasterTests.TAG)
@Tag(MediumTests.TAG)
public class TestSlotsCacheBound {
  private static final Logger LOG = LoggerFactory.getLogger(TestSlotsCacheBound.class);
  private static final int MiB = 1 << 20;
  private static final AtomicLong PROC_ID = new AtomicLong(1);
  private final HBaseCommonTestingUtility htu = new HBaseCommonTestingUtility();

  @SuppressWarnings("unchecked")
  private static LinkedTransferQueue<ByteSlot> cache(WALProcedureStore s) throws Exception {
    Field f = WALProcedureStore.class.getDeclaredField("slotsCache");
    f.setAccessible(true);
    return (LinkedTransferQueue<ByteSlot>) f.get(s);
  }

  private static long retained(LinkedTransferQueue<ByteSlot> q) {
    long t = 0;
    for (ByteSlot b : q) {
      if (b.getBuffer() != null) t += b.getBuffer().length;
    }
    return t;
  }

  private static long heapAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  private WALProcedureStore newStore(int numSlots, Path dir) throws Exception {
    Configuration conf = htu.getConfiguration();
    conf.setBoolean(CommonFSUtils.UNSAFE_STREAM_CAPABILITY_ENFORCE, false);
    conf.setBoolean(WALProcedureStore.USE_HSYNC_CONF_KEY, false);
    WALProcedureStore s = ProcedureTestingUtility.createWalStore(conf, dir);
    s.start(numSlots);
    s.recoverLease();
    s.load(new LoadCounter());
    return s;
  }

  /** M writers, R rounds; each round: all M insert one S-byte procedure at once, then delete it. */
  private void runOne(String label, int numSlots, int writers, int payload, int rounds)
    throws Exception {
    Path dir = new Path(htu.getDataTestDir(), "slots-" + label);
    FileSystem fs = dir.getFileSystem(htu.getConfiguration());
    WALProcedureStore store = newStore(numSlots, dir);
    LinkedTransferQueue<ByteSlot> q = cache(store);
    LOG.info("SLOTREADING {} phase=afterStart numSlots={} M={} S={} cacheSize={} retained={}",
      label, numSlots, writers, payload, q.size(), retained(q));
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
          } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
          }
        });
        t.start();
        ts.add(t);
      }
      go.countDown();
      for (Thread t : ts) t.join();
    }
    int maxBatch = 0;
    for (WALProcedureStore.SyncMetrics m : store.getSyncMetrics()) {
      maxBatch = (int) Math.max(maxBatch, m.getSyncedEntries());
    }
    long heapWith = heapAfterGc();
    int size = q.size();
    long ret = retained(q);
    store.stop(false);
    long heapStopped = heapAfterGc(); // stop() does not clear slotsCache
    q = null;
    store = null;
    long heapGone = heapAfterGc();
    LOG.info("SLOTREADING {} phase=afterWorkload numSlots={} M={} S={} rounds={} cacheSize={} "
      + "retained={} maxSyncBatch={} heapWith={} heapStopped={} heapGone={} heapDelta={}",
      label, numSlots, writers, payload, rounds, size, ret, maxBatch, heapWith, heapStopped,
      heapGone, heapWith - heapGone);
    fs.delete(dir, true);
  }

  @Test
  public void testGrid() throws Exception {
    int[] slotsValues = { 4, 16, 64 };
    int[] writerValues = { 1, 4, 16, 64, 128 };
    for (int n : slotsValues) {
      for (int m : writerValues) {
        runOne("n" + n + "-m" + m, n, m, 1 * MiB, 3);
      }
    }
  }

  @Test
  public void testResetThresholdControl() throws Exception {
    runOne("reset60", 4, 1, 60 * MiB, 1); // buffer <= 64 MiB: kept
    runOne("reset80", 4, 1, 80 * MiB, 1); // buffer > 64 MiB: dropped by ByteSlot.reset()
  }
}
