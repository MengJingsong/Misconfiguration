package org.apache.hadoop.hbase.client;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessor;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.RegionObserver;
import org.apache.hadoop.hbase.regionserver.MiniBatchOperationInProgress;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

/**
 * Stage-4 unit tier U2 for perRegionServerBufferQueueSize (case B2e step 3, as amended A5): one mini
 * cluster, one table per C, a RegionObserver that blocks the first preBatchMutate of each table on a
 * per-table latch, so exactly one batch (k Puts) is in flight while the queue refills to C.
 * Expected: accepted = buffered = k + C, queue = C, 1 <= k <= C, rows after release = accepted.
 */
@Tag(MediumTests.TAG)
@Tag(ClientTests.TAG)
public class TestHTableMultiplexerQueueCapStall {
  static final HBaseTestingUtility U = new HBaseTestingUtility();
  static final ConcurrentHashMap<String, CountDownLatch> RELEASE = new ConcurrentHashMap<>();
  static final ConcurrentHashMap<String, AtomicBoolean> FIRST = new ConcurrentHashMap<>();
  static final ConcurrentHashMap<String, AtomicLong> FIRST_BATCH = new ConcurrentHashMap<>();
  static final int N = 20_000;

  public static class Stall implements RegionCoprocessor, RegionObserver {
    @Override
    public Optional<RegionObserver> getRegionObserver() {
      return Optional.of(this);
    }

    @Override
    public void preBatchMutate(ObserverContext<RegionCoprocessorEnvironment> c,
      MiniBatchOperationInProgress<Mutation> mb) throws IOException {
      String t = c.getEnvironment().getRegion().getTableDescriptor().getTableName().getNameAsString();
      AtomicBoolean first = FIRST.get(t);
      if (first != null && first.compareAndSet(true, false)) {
        FIRST_BATCH.get(t).set(mb.size());
        try {
          RELEASE.get(t).await(30, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
          throw new IOException(e);
        }
      }
    }
  }

  @BeforeAll
  public static void up() throws Exception {
    U.startMiniCluster(1);
    System.out.printf("MUXSTALL-JVM maxMemory=%d gc=%s args=%s%n", Runtime.getRuntime().maxMemory(),
      ManagementFactory.getGarbageCollectorMXBeans().stream().map(b -> b.getName())
        .collect(Collectors.toList()),
      ManagementFactory.getRuntimeMXBean().getInputArguments());
  }

  @AfterAll
  public static void down() throws Exception {
    U.shutdownMiniCluster();
  }

  void stall(int cap) throws Exception {
    TableName t = TableName.valueOf("muxstall" + cap);
    RELEASE.put(t.getNameAsString(), new CountDownLatch(1));
    FIRST.put(t.getNameAsString(), new AtomicBoolean(true));
    FIRST_BATCH.put(t.getNameAsString(), new AtomicLong(-1));
    U.getAdmin().createTable(TableDescriptorBuilder.newBuilder(t)
      .setColumnFamily(ColumnFamilyDescriptorBuilder.of("f")).setCoprocessor(Stall.class.getName())
      .build());
    U.waitUntilAllRegionsAssigned(t);
    Table table = U.getConnection().getTable(t);
    Configuration conf = new Configuration(U.getConfiguration()); // flush period default 100 ms
    HTableMultiplexer m = new HTableMultiplexer(U.getConnection(), conf, cap);
    byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q"), V = new byte[8192];
    int acc = 0, accW1 = 0;
    long t0 = System.nanoTime();
    for (int i = 0; i < N; i++) {
      if (i == cap) {
        accW1 = acc;
        System.out.printf("WAVE1 cap=%d accepted=%d ms=%.1f%n", cap, acc, (System.nanoTime() - t0) / 1e6);
        Thread.sleep(500); // let the worker drain wave 1 and block in the stalled RPC
      }
      if (m.put(t, new Put(Bytes.toBytes(String.format("r%010d", i))).addColumn(F, Q, V))) acc++;
    }
    HRegionLocation loc = U.getConnection().getRegionLocator(t).getRegionLocation(Bytes.toBytes("r"));
    int q = m.getQueue(loc).size();
    long buffered = m.getHTableMultiplexerStatus().getTotalBufferedCounter();
    long k = buffered - q;
    System.out.printf("RESULT cap=%d n=%d acceptedWave1=%d accepted=%d rejected=%d buffered=%d queue=%d "
      + "inFlight_k=%d firstBatchAtServer=%d%n", cap, N, accW1, acc, N - acc, buffered, q, k,
      FIRST_BATCH.get(t.getNameAsString()).get());
    RELEASE.get(t.getNameAsString()).countDown();
    U.waitFor(60_000, () -> m.getHTableMultiplexerStatus().getTotalBufferedCounter() == 0);
    Thread.sleep(500);
    System.out.printf("AFTER cap=%d rows=%d failed=%d buffered=%d%n", cap, U.countRows(table),
      m.getHTableMultiplexerStatus().getTotalFailedCounter(),
      m.getHTableMultiplexerStatus().getTotalBufferedCounter());
    table.close();
  }

  @Test public void stall1000() throws Exception { stall(1000); }
  @Test public void stall5000() throws Exception { stall(5000); }
}
