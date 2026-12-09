/*
 * Stage-4 probe, order 46: hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.
 * Unit tier B2, U3 as amended (A1-A3). Not upstream code. One MiniHBaseCluster per L in {5, 20}, the master on
 * MasterFifoRpcSchedulerFactory with 2 handlers / 1 report handler (callHandlerCount = 1), heap Netty allocator, and the
 * HoldCreate master coprocessor (holds preCreateTable of qfill_* tables on a static latch, <= 300 s, then throws
 * DoNotRetryIOException "harness: refused"). Client (A2): one AsyncConnection, AsyncAdmin with maxAttempts 1 (no retry),
 * 40 createTable calls of a 4 MiB PAD value issued without waiting. 10 s after the last call is issued, three samples 2 s
 * apart of the master scheduler's queueSize / general queue length / active handlers, RpcServer.callQueueSizeInBytes and
 * the client counters; then release, wait for every future (<= 120 s), print the outcomes. Lines "O46-U3 ...".
 */
package org.apache.hadoop.hbase.ipc;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.Random;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.DoNotRetryIOException;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.AsyncAdmin;
import org.apache.hadoop.hbase.client.AsyncConnection;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.RegionInfo;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.coprocessor.MasterCoprocessor;
import org.apache.hadoop.hbase.coprocessor.MasterCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.MasterObserver;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.master.HMaster;
import org.apache.hadoop.hbase.regionserver.RSRpcServices;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RPCTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RPCTests.TAG)
@Tag(MediumTests.TAG)
public class TestMasterFifoQueueCapMini {

  static final int MIB = 1 << 20;
  static final int THREADS = 40;
  static final int PAD = 4 * MIB;
  static volatile CountDownLatch RELEASE = new CountDownLatch(1);

  /** Master coprocessor: holds the general handler in preCreateTable for qfill_* tables, then refuses. */
  public static class HoldCreate implements MasterCoprocessor, MasterObserver {
    @Override
    public Optional<MasterObserver> getMasterObserver() {
      return Optional.of(this);
    }

    @Override
    public void preCreateTable(ObserverContext<MasterCoprocessorEnvironment> ctx, TableDescriptor desc,
      RegionInfo[] regions) throws IOException {
      if (!desc.getTableName().getNameAsString().startsWith("qfill_")) {
        return;
      }
      try {
        RELEASE.await(300, TimeUnit.SECONDS);
      } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
      }
      throw new DoNotRetryIOException("harness: refused " + desc.getTableName());
    }
  }

  static String classify(Throwable e) {
    boolean tb = false, held = false;
    for (Throwable t = e; t != null; t = t.getCause()) {
      String m = t.getClass().getName() + ": " + t.getMessage();
      if (m.contains("CallQueueTooBigException") || m.contains("Call queue is full")) {
        tb = true;
      }
      if (m.contains("harness: refused")) {
        held = true;
      }
      if (t.getCause() == t) {
        break;
      }
    }
    return held ? "held" : tb ? "tooBig" : "other";
  }

  void arm(int maxLen) throws Exception {
    RELEASE = new CountDownLatch(1);
    HBaseTestingUtility util = new HBaseTestingUtility();
    Configuration conf = util.getConfiguration();
    conf.set(RSRpcServices.MASTER_RPC_SCHEDULER_FACTORY_CLASS,
      "org.apache.hadoop.hbase.regionserver.MasterFifoRpcSchedulerFactory");
    conf.setInt(HConstants.REGION_SERVER_HANDLER_COUNT, 2);
    conf.setInt(MasterFifoRpcScheduler.MASTER_SERVER_REPORT_HANDLER_COUNT, 1);
    conf.set("hbase.netty.rpcserver.allocator", "heap");
    conf.set("hbase.coprocessor.master.classes", HoldCreate.class.getName());
    conf.setInt(RpcScheduler.IPC_SERVER_MAX_CALLQUEUE_LENGTH, maxLen);
    util.startMiniCluster();
    try {
      util.waitUntilNoRegionsInTransition(120000);
      HMaster master = util.getHBaseCluster().getMaster();
      MasterFifoRpcScheduler s = (MasterFifoRpcScheduler) master.getMasterRpcServices().getRpcScheduler();
      RpcServer rs = (RpcServer) master.getRpcServer();
      System.out.println("O46-U3CFG L=" + maxLen + " scheduler=" + s.getClass().getSimpleName() + " handlerCount="
        + s.handlerCount + " maxQueueLength=" + s.maxQueueLength + " rpcServer=" + rs.getClass().getSimpleName()
        + " baseQueueSize=" + s.queueSize.get() + " baseCallQueueSizeInBytes=" + rs.callQueueSizeInBytes.sum());
      Configuration cc = new Configuration(conf);
      cc.setInt("hbase.client.retries.number", 0);
      cc.setInt("hbase.rpc.timeout", 600000);
      cc.setInt("hbase.client.operation.timeout", 600000);
      byte[] pad = new byte[PAD];
      new Random(46).nextBytes(pad);
      final AtomicInteger held = new AtomicInteger(), tooBig = new AtomicInteger(), other = new AtomicInteger(),
          done = new AtomicInteger();
      final StringBuilder firstOther = new StringBuilder();
      try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(cc).get()) {
        AsyncAdmin admin = conn.getAdminBuilder().setMaxAttempts(1).setOperationTimeout(600, TimeUnit.SECONDS)
          .setRpcTimeout(600, TimeUnit.SECONDS).build();
        List<CompletableFuture<Void>> fs = new ArrayList<>();
        for (int i = 0; i < THREADS; i++) {
          TableDescriptor desc = TableDescriptorBuilder.newBuilder(TableName.valueOf("qfill_L" + maxLen + "_" + i))
            .setColumnFamily(ColumnFamilyDescriptorBuilder.of("f")).setValue(Bytes.toBytes("PAD"), pad).build();
          CompletableFuture<Void> f = admin.createTable(desc);
          f.whenComplete((r, e) -> {
            String c = e == null ? "created" : classify(e);
            if (c.equals("held")) {
              held.incrementAndGet();
            } else if (c.equals("tooBig")) {
              tooBig.incrementAndGet();
            } else {
              other.incrementAndGet();
              synchronized (firstOther) {
                if (firstOther.length() == 0) {
                  firstOther.append(String.valueOf(e).replace('\n', ' '));
                }
              }
            }
            done.incrementAndGet();
          });
          fs.add(f);
        }
        Thread.sleep(10000);
        for (int k = 1; k <= 3; k++) {
          System.out.println("O46-U3S L=" + maxLen + " sample=" + k + " queueSize=" + s.queueSize.get()
            + " generalQueueLength=" + s.getGeneralQueueLength() + " active=" + s.getActiveRpcHandlerCount()
            + " callQueueSizeInBytes=" + rs.callQueueSizeInBytes.sum() + " clientPending=" + (THREADS - done.get())
            + " clientTooBig=" + tooBig.get() + " clientHeld=" + held.get() + " clientOther=" + other.get());
          Thread.sleep(2000);
        }
        RELEASE.countDown();
        try {
          CompletableFuture.allOf(fs.toArray(new CompletableFuture[0])).get(120, TimeUnit.SECONDS);
        } catch (Exception e) {
          // counted per future
        }
        Thread.sleep(1000);
        System.out.println("O46-U3 L=" + maxLen + " maxQueueLength=" + s.maxQueueLength + " offered=" + THREADS
          + " padBytes=" + PAD + " held=" + held.get() + " tooBig=" + tooBig.get() + " other=" + other.get()
          + " done=" + done.get() + " afterReleaseQueueSize=" + s.queueSize.get() + " afterReleaseCallQueueSizeInBytes="
          + rs.callQueueSizeInBytes.sum() + " tablesCreated=" + admin.listTableNames().get().size());
        System.out.println("O46-U3OTHER L=" + maxLen + " firstOther=" + firstOther);
      }
    } finally {
      RELEASE.countDown();
      util.shutdownMiniCluster();
    }
  }

  @Test
  public void testU3() throws Exception {
    arm(5);
    arm(20);
  }
}
