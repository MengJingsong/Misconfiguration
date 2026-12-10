/*
 * Stage-4 unit probe, order 85
 * (hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous).
 * B2e of the case file as amended (A1-A4, 2026-12-10). One arm per surefire JVM: -Dgmc.arm=<label> selects it and
 * -Dgmc.out=<file> receives the readings (appended). The case's @ParameterizedTest is split into arms (A1):
 *   u01 (frac 0.1, preFlush delay 20000 ms), u02 (0.2, 20000), u03 (0.3, 20000), uctl (0.2, delay 0, control),
 *   uinst (0.1, delay 5000, pre-freeze instcheck only).
 * Workload, knobs and instruments as in B2b-B2d; the sampler runs every 1 ms (case: 5 ms) and also counts samples
 * at or above the limit. Output lines: "GMC-RESULT <arm> k=v ...", "GMC-INFO <arm> ...", "GMC-ERROR <arm> ...".
 */
package org.apache.hadoop.hbase.regionserver;

import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.coprocessor.ObserverContext;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessor;
import org.apache.hadoop.hbase.coprocessor.RegionCoprocessorEnvironment;
import org.apache.hadoop.hbase.coprocessor.RegionObserver;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.Threads;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestGlobalMemStoreLimitCap {

  public static class SlowFlushObserver implements RegionCoprocessor, RegionObserver {
    static volatile long delayMs = 0;
    static final AtomicLong DELAYED = new AtomicLong();

    @Override
    public Optional<RegionObserver> getRegionObserver() {
      return Optional.of(this);
    }

    @Override
    public void preFlush(ObserverContext<RegionCoprocessorEnvironment> c, FlushLifeCycleTracker t)
      throws IOException {
      if (
        delayMs > 0 && c.getEnvironment().getRegionInfo().getTable().getNameAsString().equals("capT")
      ) {
        DELAYED.incrementAndGet();
        Threads.sleep(delayMs);
      }
    }
  }

  static void emit(String line) {
    System.out.println(line);
    String f = System.getProperty("gmc.out");
    if (f != null) {
      try (PrintWriter pw = new PrintWriter(new FileWriter(f, true))) {
        pw.println(line);
      } catch (IOException e) {
        System.out.println("GMC-ERROR cannot write " + f + ": " + e);
      }
    }
  }

  @Test
  public void run() throws Exception {
    String arm = System.getProperty("gmc.arm", "none");
    emit("GMC-START " + arm + " t=" + System.currentTimeMillis());
    try {
      switch (arm) {
        case "u01": cap(arm, 0.1f, 20000); break;
        case "u02": cap(arm, 0.2f, 20000); break;
        case "u03": cap(arm, 0.3f, 20000); break;
        case "uctl": cap(arm, 0.2f, 0); break;
        case "uinst": cap(arm, 0.1f, 5000); break;
        default: emit("GMC-ERROR " + arm + " unknown arm");
      }
    } catch (Throwable t) {
      emit("GMC-ERROR " + arm + " " + t.toString().replace('\n', ' '));
      throw t;
    }
    emit("GMC-END " + arm + " t=" + System.currentTimeMillis());
  }

  void cap(String arm, float frac, long delay) throws Exception {
    HBaseTestingUtility util = new HBaseTestingUtility();
    Configuration conf = util.getConfiguration();
    conf.setFloat("hbase.regionserver.global.memstore.size", frac);
    conf.setFloat("hfile.block.cache.size", 0.1f);
    conf.setLong("hbase.hregion.memstore.flush.size", 4L << 30);
    conf.setInt("hbase.regionserver.maxlogs", 1000);
    conf.setInt("hbase.rpc.timeout", 180000);
    conf.set("hbase.coprocessor.region.classes", SlowFlushObserver.class.getName());
    SlowFlushObserver.delayMs = delay;
    util.startMiniCluster(1);
    try {
      HRegionServer rs = util.getMiniHBaseCluster().getRegionServer(0);
      RegionServerAccounting rsa = rs.getRegionServerAccounting();
      long limit = rsa.getGlobalMemStoreLimit();
      long heapMaxStart = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax();
      TableName tn = TableName.valueOf("capT");
      byte[] fam = Bytes.toBytes("f");
      util.createTable(tn, fam);
      final int BATCH = 100, VAL = 10240, W = 8;
      AtomicLong rowSeq = new AtomicLong();
      java.util.function.Supplier<List<Put>> mk = () -> {
        List<Put> l = new ArrayList<>(BATCH);
        for (int i = 0; i < BATCH; i++) {
          l.add(new Put(Bytes.toBytes(String.format("%016d", rowSeq.getAndIncrement())))
            .addColumn(fam, Bytes.toBytes("q"), new byte[VAL]));
        }
        return l;
      };
      long h0 = rsa.getGlobalMemStoreHeapSize();
      try (Table t = util.getConnection().getTable(tn)) {
        t.put(mk.get());
      }
      long batchHeap = rsa.getGlobalMemStoreHeapSize() - h0;
      AtomicLong maxHeap = new AtomicLong(), maxData = new AtomicLong();
      AtomicLong samples = new AtomicLong(), atOrAbove = new AtomicLong();
      AtomicBoolean done = new AtomicBoolean();
      Thread sampler = new Thread(() -> {
        while (!done.get()) {
          long h = rsa.getGlobalMemStoreHeapSize();
          maxHeap.accumulateAndGet(h, Math::max);
          maxData.accumulateAndGet(rsa.getGlobalMemStoreDataSize(), Math::max);
          samples.incrementAndGet();
          if (h >= limit) {
            atOrAbove.incrementAndGet();
          }
          Threads.sleep(1);
        }
      }, "gmc-sampler");
      sampler.setDaemon(true);
      sampler.start();
      long perWriter = (long) Math.ceil(1.5 * limit / (BATCH * (VAL + 60.0)) / W);
      long t0 = System.currentTimeMillis();
      ExecutorService ex = Executors.newFixedThreadPool(W);
      List<Future<?>> fs = new ArrayList<>();
      for (int w = 0; w < W; w++) {
        fs.add(ex.submit(() -> {
          try (Table t = util.getConnection().getTable(tn)) {
            for (long b = 0; b < perWriter; b++) {
              t.put(mk.get());
            }
          }
          return null;
        }));
      }
      for (Future<?> f : fs) {
        f.get();
      }
      long loadMs = System.currentTimeMillis() - t0;
      ex.shutdown();
      done.set(true);
      sampler.join();
      long blockedMs = rs.getMemStoreFlusher().getUpdatesBlockedMsHighWater().sum();
      HRegion region = rs.getRegions(tn).get(0);
      long tooBusy = region.getBlockedRequestsCount();
      emit(String.format(
        "GMC-RESULT %s frac=%.2f delay=%d heapMaxStart=%d heapMaxEnd=%d limit=%d lowMark=%d "
          + "maxHeap=%d maxData=%d batchHeap=%d blockedMs=%d tooBusy=%d perWriter=%d writers=%d "
          + "rows=%d samples=%d atOrAbove=%d preFlushDelayed=%d loadMs=%d regions=%d endHeap=%d",
        arm, frac, delay, heapMaxStart,
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax(), limit,
        rsa.getGlobalMemStoreLimitLowMark(), maxHeap.get(), maxData.get(), batchHeap, blockedMs,
        tooBusy, perWriter, W, rowSeq.get(), samples.get(), atOrAbove.get(),
        SlowFlushObserver.DELAYED.get(), loadMs, rs.getRegions(tn).size(),
        rsa.getGlobalMemStoreHeapSize()));
    } finally {
      util.shutdownMiniCluster();
    }
  }
}
