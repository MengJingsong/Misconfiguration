/*
 * Stage-4 harness (capacity-enforcement-exp, HBase, Jingsong), case
 * hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous, unit tier B2 as amended A1-A4.
 * Not upstream code. Copied into hbase-server/src/test/java/org/apache/hadoop/hbase/client/ of a per-case source copy.
 */
package org.apache.hadoop.hbase.client;

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(MediumTests.TAG)
@Tag(ClientTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestAsyncScanCacheCap {

  private static final HBaseTestingUtility TEST_UTIL = new HBaseTestingUtility();
  private static final TableName TABLE = TableName.valueOf("capt");
  private static final TableName BIG = TableName.valueOf("capt_big");
  private static final byte[] CF = Bytes.toBytes("cf");
  private static final byte[] Q = Bytes.toBytes("q");
  private static final String KEY = HConstants.HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY;
  private static final int ROWS = 6400;
  private static final int VALUE = 10240;
  private static PrintWriter OUT;
  private static Field CACHE;
  private static Field MAXC;

  private static void out(String s) {
    System.out.println("SCANCAP " + s);
    OUT.println(s);
    OUT.flush();
  }

  @BeforeAll
  public static void setUp() throws Exception {
    new File("target").mkdirs();
    OUT = new PrintWriter(new FileWriter("target/scancap-readings.txt", false));
    CACHE = AsyncTableResultScanner.class.getDeclaredField("cacheSize");
    CACHE.setAccessible(true);
    MAXC = AsyncTableResultScanner.class.getDeclaredField("maxCacheSize");
    MAXC.setAccessible(true);
    List<String> gcs = ManagementFactory.getGarbageCollectorMXBeans().stream()
      .map(GarbageCollectorMXBean::getName).collect(Collectors.toList());
    out("ENV maxMemory=" + Runtime.getRuntime().maxMemory() + " gcs=" + gcs + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments() + " java="
      + System.getProperty("java.version"));
    TEST_UTIL.startMiniCluster(1);
    out("SERVERKEY hbase.server.scanner.max.result.size=" + TEST_UTIL.getConfiguration()
      .getLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, -1) + " clientKeyInBaseConf="
      + TEST_UTIL.getConfiguration().get(KEY));
    TEST_UTIL.createTable(TABLE, CF);
    TEST_UTIL.createTable(BIG, CF);
    try (AsyncConnection conn =
      ConnectionFactory.createAsyncConnection(TEST_UTIL.getConfiguration()).get()) {
      AsyncTable<?> t = conn.getTable(TABLE);
      byte[] v = new byte[VALUE];
      for (int b = 0; b < ROWS / 100; b++) {
        List<Put> puts = new ArrayList<>();
        for (int i = b * 100; i < (b + 1) * 100; i++) {
          puts.add(new Put(Bytes.toBytes(String.format("%05d", i))).addColumn(CF, Q, v));
        }
        t.putAll(puts).get();
      }
      Put big = new Put(Bytes.toBytes("r0"));
      byte[] bv = new byte[102400];
      for (int i = 0; i < 64; i++) {
        big.addColumn(CF, Bytes.toBytes(String.format("q%02d", i)), bv);
      }
      conn.getTable(BIG).put(big).get();
    }
    TEST_UTIL.flush(TABLE);
    TEST_UTIL.flush(BIG);
    out("LOADED rows=" + ROWS + " regions(capt)="
      + TEST_UTIL.getHBaseCluster().getRegions(TABLE).size() + " regions(capt_big)="
      + TEST_UTIL.getHBaseCluster().getRegions(BIG).size());
  }

  @AfterAll
  public static void tearDown() throws Exception {
    TEST_UTIL.shutdownMiniCluster();
    out("DONE");
    OUT.close();
  }

  private static long cache(AsyncTableResultScanner s) throws Exception {
    synchronized (s) {
      return CACHE.getLong(s);
    }
  }

  private static long maxc(AsyncTableResultScanner s) throws Exception {
    return MAXC.getLong(s);
  }

  private static long rpcs(AsyncTableResultScanner s) {
    return s.getScanMetrics() == null ? -1 : s.getScanMetrics().countOfRPCcalls.get();
  }

  private static boolean waitSuspended(AsyncTableResultScanner s, long ms) throws Exception {
    long end = System.currentTimeMillis() + ms;
    while (System.currentTimeMillis() < end) {
      if (s.isSuspended()) {
        return true;
      }
      Thread.sleep(10);
    }
    return s.isSuspended();
  }

  private static Configuration conf(long key) {
    Configuration c = new Configuration(TEST_UTIL.getConfiguration());
    if (key > 0) {
      c.setLong(KEY, key);
    }
    return c;
  }

  private static Scan scan(long perScan) {
    Scan scan = new Scan().setScanMetricsEnabled(true);
    if (perScan > 0) {
      scan.setMaxResultSize(perScan);
    }
    return scan;
  }

  /** Drains the scanner; returns {rows, peakSampled, cMin, cMax, cVar(vs first)}. */
  private static long[] drain(AsyncTableResultScanner s) throws Exception {
    long rows = 0, peak = 0, c0 = -1, cMin = Long.MAX_VALUE, cMax = 0, cVar = 0;
    for (Result r; (r = s.next()) != null;) {
      rows++;
      long c = ConnectionUtils.calcEstimatedSize(r);
      if (c0 < 0) {
        c0 = c;
      }
      if (c != c0) {
        cVar++;
      }
      cMin = Math.min(cMin, c);
      cMax = Math.max(cMax, c);
      peak = Math.max(peak, cache(s));
      if (rows % 50 == 0) {
        Thread.sleep(1);
      }
    }
    return new long[] { rows, peak, cMin, cMax, cVar };
  }

  private void getScannerArm(String label, long key, long perScan) throws Exception {
    Configuration c = conf(key);
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(c).get()) {
      AsyncTableResultScanner s = (AsyncTableResultScanner) conn
        .getTable(TABLE, ForkJoinPool.commonPool()).getScanner(scan(perScan));
      long t0 = System.nanoTime();
      boolean susp = waitSuspended(s, 30000);
      long waitMs = (System.nanoTime() - t0) / 1000000;
      long x1 = cache(s), r1 = rpcs(s), mc = maxc(s);
      Thread.sleep(2000);
      long x2 = cache(s), r2 = rpcs(s);
      boolean susp2 = s.isSuspended();
      long[] d = drain(s);
      long rEnd = rpcs(s);
      s.close();
      out("ARM variant=getScanner arm=" + label + " confKey=" + c.get(KEY) + " perScan=" + perScan
        + " maxCacheSize=" + mc + " suspended=" + susp + " waitMs=" + waitMs + " x1=" + x1
        + " rpc1=" + r1 + " x2=" + x2 + " rpc2=" + r2 + " suspended2=" + susp2 + " rows=" + d[0]
        + " peakDrainSampled=" + d[1] + " cMin=" + d[2] + " cMax=" + d[3] + " cVar=" + d[4]
        + " rpcEnd=" + rEnd);
    }
  }

  private static final class Recording extends AsyncTableResultScanner {
    final List<Long> batches = Collections.synchronizedList(new ArrayList<>());
    final List<Long> after = Collections.synchronizedList(new ArrayList<>());
    volatile int onNextCount;

    Recording(TableName t, Scan scan, long maxCache) {
      super(t, scan, maxCache);
    }

    @Override
    public synchronized void onNext(Result[] results, ScanController controller) {
      long b = 0;
      for (Result r : results) {
        b += ConnectionUtils.calcEstimatedSize(r);
      }
      super.onNext(results, controller);
      long cs;
      try {
        cs = CACHE.getLong(this);
      } catch (IllegalAccessException e) {
        throw new RuntimeException(e);
      }
      batches.add(b);
      after.add(cs);
      onNextCount++;
    }
  }

  private void subclassArm(String label, TableName table, long key, long effM, Scan scan)
    throws Exception {
    Configuration c = conf(key);
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(c).get()) {
      Recording s = new Recording(table, scan, 2 * effM);
      conn.getTable(table).scan(scan, s);
      boolean susp = waitSuspended(s, 30000);
      long x1 = cache(s), r1 = rpcs(s);
      int n1 = s.onNextCount;
      Thread.sleep(2000);
      long x2 = cache(s), r2 = rpcs(s);
      int n2 = s.onNextCount;
      long[] d = drain(s);
      s.close();
      List<Long> b, a;
      synchronized (s) {
        b = new ArrayList<>(s.batches);
        a = new ArrayList<>(s.after);
      }
      long peak = a.stream().mapToLong(Long::longValue).max().orElse(0);
      long bMinExLast = Long.MAX_VALUE, bMaxExLast = 0;
      for (int i = 0; i < b.size() - 1; i++) {
        bMinExLast = Math.min(bMinExLast, b.get(i));
        bMaxExLast = Math.max(bMaxExLast, b.get(i));
      }
      long bLast = b.isEmpty() ? -1 : b.get(b.size() - 1);
      out("ARM variant=subclass arm=" + label + " table=" + table + " confKey=" + c.get(KEY)
        + " scanMaxResultSize=" + scan.getMaxResultSize() + " allowPartial="
        + scan.getAllowPartialResults() + " maxCacheSize=" + maxc(s) + " suspended=" + susp
        + " x1=" + x1 + " rpc1=" + r1 + " onNext1=" + n1 + " x2=" + x2 + " rpc2=" + r2
        + " onNext2=" + n2 + " rows=" + d[0] + " peakDrainSampled=" + d[1] + " peakOnNext=" + peak
        + " onNextTotal=" + b.size() + " batchMinExLast=" + bMinExLast + " batchMaxExLast="
        + bMaxExLast + " batchLast=" + bLast + " cMin=" + d[2] + " cMax=" + d[3] + " cVar=" + d[4]);
      out("BATCHES arm=" + label + " table=" + table + " allowPartial="
        + scan.getAllowPartialResults() + " sizes=" + b + " cacheAfter=" + a);
    }
  }

  @Test
  @Order(1)
  public void capArms() throws Exception {
    long[][] arms = { { 262144, 0, 262144 }, { 1048576, 0, 1048576 }, { -1, 0, 2097152 },
      { 4194304, 0, 4194304 }, { -1, 1048576, 1048576 } };
    String[] labels = { "K256", "K1M", "DEF", "K4M", "PS1M" };
    for (int i = 0; i < arms.length; i++) {
      getScannerArm(labels[i], arms[i][0], arms[i][1]);
      subclassArm(labels[i], TABLE, arms[i][0], arms[i][2], scan(arms[i][1]));
    }
  }

  @Test
  @Order(2)
  public void positiveControl() throws Exception {
    try (AsyncConnection conn =
      ConnectionFactory.createAsyncConnection(TEST_UTIL.getConfiguration()).get()) {
      List<Result> kept = Collections.synchronizedList(new ArrayList<>());
      CompletableFuture<Void> done = new CompletableFuture<>();
      conn.getTable(TABLE).scan(new Scan(), new AdvancedScanResultConsumer() {
        @Override
        public void onNext(Result[] results, ScanController controller) {
          Collections.addAll(kept, results);
        }

        @Override
        public void onError(Throwable error) {
          done.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
          done.complete(null);
        }
      });
      done.get(120, TimeUnit.SECONDS);
      long sum = 0;
      synchronized (kept) {
        for (Result r : kept) {
          sum += ConnectionUtils.calcEstimatedSize(r);
        }
      }
      out("CONTROL kind=consumer rows=" + kept.size() + " sum=" + sum);
      List<Result> all = conn.getTable(TABLE).scanAll(new Scan()).get(120, TimeUnit.SECONDS);
      long sum2 = 0;
      for (Result r : all) {
        sum2 += ConnectionUtils.calcEstimatedSize(r);
      }
      out("CONTROL kind=scanAll rows=" + all.size() + " sum=" + sum2);
    }
  }

  @Test
  @Order(3)
  public void largeRow() throws Exception {
    long cBig;
    try (AsyncConnection conn =
      ConnectionFactory.createAsyncConnection(TEST_UTIL.getConfiguration()).get()) {
      Result r = conn.getTable(BIG).get(new Get(Bytes.toBytes("r0"))).get();
      cBig = r.rawCells()[0].heapSize();
      out("LARGE cells=" + r.rawCells().length + " cBig=" + cBig + " rowEstimate="
        + ConnectionUtils.calcEstimatedSize(r));
    }
    subclassArm("LARGE-default", BIG, 262144, 262144, new Scan().setScanMetricsEnabled(true));
    subclassArm("LARGE-partial", BIG, 262144, 262144,
      new Scan().setScanMetricsEnabled(true).setAllowPartialResults(true));
  }
}
