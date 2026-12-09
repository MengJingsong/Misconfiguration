/*
 * Stage-4 probe, order 55: hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.
 * Unit tier B2 as filed, with the pre-freeze amendments A1-A4 (case-amended.md). Not upstream code.
 * Changes against the filed B2a listing (all listed in A2):
 *  - the observer holds only rows starting with "r" (the measured load); warm-up rows "w..." pass;
 *  - a discarded sequential warm-up (3 x 4 MiB puts on the same Connection) runs before every baseline;
 *  - real-resource reading: pinnedDirectMemory() of the shaded PooledByteBufAllocator.DEFAULT (exact for live
 *    buffers; huge (> chunk) allocations exact-sized), taken after the warm-up (pinned0) and at the plateau;
 *  - client rejections are split by message (byte cap: "max.callqueue.size too small"; count cap: "too many items
 *    queued"); enteredAtPlateau is read before the release;
 *  - the CQRESULT line is printed before any assertion; the frozen bands are applied by analyze_unit.py.
 */
package org.apache.hadoop.hbase.ipc;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.InterruptedIOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.CallQueueTooBigException;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessor;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.RegionObserver;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.DirectMemoryUtils;
import org.apache.hadoop.hbase.wal.WALEdit;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.apache.hbase.thirdparty.io.netty.buffer.PooledByteBufAllocator;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestCallQueueSizeCap {
  private static final Logger LOG = LoggerFactory.getLogger(TestCallQueueSizeCap.class);
  private static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  private static final TableName TN = TableName.valueOf("cqcap");
  private static final byte[] CF = Bytes.toBytes("f");
  static final long CAP = Long.getLong("cq.cap", 64L << 20);
  static final int VALUE = Integer.getInteger("cq.value", 4 << 20);
  static final int K = Integer.getInteger("cq.calls", 64);
  static final String ARM = System.getProperty("cq.arm", "NA");
  static final int HANDLERS = 4;
  static final CountDownLatch RELEASE = new CountDownLatch(1);
  static final AtomicInteger ENTERED = new AtomicInteger();

  public static class BlockingObserver implements RegionCoprocessor, RegionObserver {
    @Override
    public Optional<RegionObserver> getRegionObserver() {
      return Optional.of(this);
    }

    @Override
    public void prePut(ObserverContext<RegionCoprocessorEnvironment> c, Put put, WALEdit edit)
      throws IOException {
      if (put.getRow().length == 0 || put.getRow()[0] != 'r') {
        return; // warm-up rows pass
      }
      ENTERED.incrementAndGet();
      try {
        RELEASE.await();
      } catch (InterruptedException e) {
        throw new InterruptedIOException();
      }
    }
  }

  @BeforeAll
  public static void setUp() throws Exception {
    Configuration conf = UTIL.getConfiguration();
    conf.setLong("hbase.ipc.server.max.callqueue.size", CAP);
    conf.setInt("hbase.regionserver.handler.count", HANDLERS);
    conf.setInt("hbase.ipc.server.max.callqueue.length", 10000); // keep the count cap out of the way
    UTIL.startMiniCluster(1);
    UTIL.getAdmin().createTable(TableDescriptorBuilder.newBuilder(TN)
      .setCoprocessor(BlockingObserver.class.getName())
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of(CF)).build());
    UTIL.waitTableAvailable(TN);
  }

  @AfterAll
  public static void tearDown() throws Exception {
    RELEASE.countDown();
    UTIL.shutdownMiniCluster();
  }

  private static boolean isCqtb(Throwable t) {
    for (; t != null; t = t.getCause()) {
      if (t instanceof CallQueueTooBigException) {
        return true;
      }
    }
    return false;
  }

  private static String allMessages(Throwable t) {
    StringBuilder sb = new StringBuilder();
    for (int i = 0; t != null && i < 20; t = t.getCause(), i++) {
      sb.append(t.getClass().getName()).append(": ").append(t.getMessage()).append(" | ");
    }
    return sb.toString();
  }

  private static long pinned() {
    return PooledByteBufAllocator.DEFAULT.pinnedDirectMemory();
  }

  @Test
  public void testCap() throws Exception {
    Configuration cconf = new Configuration(UTIL.getConfiguration());
    cconf.setInt(HConstants.HBASE_CLIENT_RETRIES_NUMBER, 0); // 1 attempt: rejections surface
    cconf.setInt(HConstants.HBASE_RPC_TIMEOUT_KEY, 600_000);
    cconf.setInt(HConstants.HBASE_RPC_WRITE_TIMEOUT_KEY, 600_000);
    cconf.setInt(HConstants.HBASE_CLIENT_OPERATION_TIMEOUT, 900_000);
    RpcServer rpc = (RpcServer) UTIL.getMiniHBaseCluster().getRegionServer(0).getRpcServer();
    RpcScheduler sched = rpc.getScheduler();
    LOG.info("CQINFO arm=" + ARM + " rpcServerClass=" + rpc.getClass().getName() + " maxQueueSizeInBytes="
      + rpc.maxQueueSizeInBytes + " chunkSize=" + PooledByteBufAllocator.DEFAULT.metric().chunkSize()
      + " schedClass=" + sched.getClass().getName() + " maxDirect=" + sun.misc.VM.maxDirectMemory()
      + " xmx=" + Runtime.getRuntime().maxMemory());
    AtomicLong max = new AtomicLong();
    ScheduledExecutorService ses = Executors.newSingleThreadScheduledExecutor();
    byte[] v = new byte[VALUE];
    ExecutorService pool = Executors.newFixedThreadPool(K);
    try (Connection conn = ConnectionFactory.createConnection(cconf)) {
      conn.getRegionLocator(TN).getRegionLocation(Bytes.toBytes("r"), true); // warm meta cache
      // discarded sequential warm-up (A2): same connection, same value size, not held
      try (Table t = conn.getTable(TN)) {
        for (int i = 0; i < 3; i++) {
          t.put(new Put(Bytes.toBytes("w" + i)).addColumn(CF, Bytes.toBytes("q"), v));
        }
      }
      Thread.sleep(2000);
      long q0 = rpc.callQueueSizeInBytes.sum();
      long dm0 = DirectMemoryUtils.getNettyDirectMemoryUsage();
      long pin0 = pinned();
      ses.scheduleAtFixedRate(
        () -> max.accumulateAndGet(rpc.callQueueSizeInBytes.sum(), Math::max), 0, 2,
        TimeUnit.MILLISECONDS);
      long tLoad = System.currentTimeMillis();
      List<Future<Throwable>> fs = new ArrayList<>();
      for (int i = 0; i < K; i++) {
        final byte[] row = Bytes.toBytes(String.format("r%04d", i));
        fs.add(pool.submit(() -> {
          try (Table t = conn.getTable(TN)) {
            t.put(new Put(row).addColumn(CF, Bytes.toBytes("q"), v));
            return null;
          } catch (Throwable e) {
            return e;
          }
        }));
      }
      // plateau: queueSize and the number of finished futures unchanged for 5 s
      long last = -1;
      int lastDone = -1;
      int stable = 0;
      for (int s = 0; s < 240 && stable < 10; s++) {
        Thread.sleep(500);
        long q = rpc.callQueueSizeInBytes.sum();
        int done = (int) fs.stream().filter(Future::isDone).count();
        stable = (q == last && done == lastDone && q > 0) ? stable + 1 : 0;
        last = q;
        lastDone = done;
      }
      long tPlateau = System.currentTimeMillis();
      long plateau = rpc.callQueueSizeInBytes.sum();
      int queued = sched.getGeneralQueueLength();
      int active = sched.getActiveGeneralRpcHandlerCount();
      int admitted = queued + active;
      long dmPlateau = DirectMemoryUtils.getNettyDirectMemoryUsage();
      long pinPlateau = pinned();
      int enteredAtPlateau = ENTERED.get();
      int rejectedAtPlateau = 0;
      int byteMsg = 0, countMsg = 0;
      String firstRejection = "none";
      for (Future<Throwable> f : fs) {
        if (f.isDone() && isCqtb(f.get())) {
          rejectedAtPlateau++;
          String m = allMessages(f.get());
          if (m.contains("max.callqueue.size too small")) {
            byteMsg++;
          }
          if (m.contains("too many items queued")) {
            countMsg++;
          }
          if ("none".equals(firstRejection)) {
            firstRejection = m.replace('\n', ' ');
          }
        }
      }
      long s = admitted > 0 ? plateau / admitted : -1;
      RELEASE.countDown();
      int ok = 0, cqtb = 0, other = 0;
      for (Future<Throwable> f : fs) {
        Throwable t = f.get(10, TimeUnit.MINUTES);
        if (t == null) {
          ok++;
        } else if (isCqtb(t)) {
          cqtb++;
        } else {
          other++;
          LOG.warn("other", t);
        }
      }
      Thread.sleep(2000);
      long after = rpc.callQueueSizeInBytes.sum();
      long pinAfter = pinned();
      LOG.info("CQREJECT arm=" + ARM + " first=" + firstRejection);
      LOG.info(String.format(
        "CQRESULT arm=%s cap=%d value=%d K=%d S=%d q0=%d plateau=%d max=%d admitted=%d queued=%d active=%d"
          + " enteredAtPlateau=%d entered=%d rejectedAtPlateau=%d byteMsg=%d countMsg=%d ok=%d cqtb=%d other=%d"
          + " after=%d dm0=%d dmPlateau=%d pin0=%d pinPlateau=%d pinAfter=%d plateauAfterMs=%d",
        ARM, CAP, VALUE, K, s, q0, plateau, max.get(), admitted, queued, active, enteredAtPlateau,
        ENTERED.get(), rejectedAtPlateau, byteMsg, countMsg, ok, cqtb, other, after, dm0, dmPlateau, pin0,
        pinPlateau, pinAfter, tPlateau - tLoad));
      assertTrue(max.get() <= CAP, "operand exceeded cap");
      assertEquals(K, ok + cqtb + other);
      if ((long) K * s > CAP) {
        assertTrue(plateau + s > CAP, "a further call would still have fit");
        assertEquals(CAP / s, admitted);
      }
    } finally {
      ses.shutdownNow();
      pool.shutdownNow();
    }
  }
}
