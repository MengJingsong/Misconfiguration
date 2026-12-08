/*
 * Stage-4 harness (capacity-enforcement-exp, HBase, Jingsong), case
 * hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous, unit tier B2 as amended A1-A4.
 * The case file's B2e test, with A2's changes: readings are written to target/prefetch-readings.txt and
 * checked after every arm has run (no assertion stops the sweep); a default arm (key unset); the prefetch
 * thread's state and the RPC count at 1 s and 3 s into the stall; c and cVar measured per arm.
 * Not upstream code. Copied into hbase-server/src/test/java/org/apache/hadoop/hbase/client/ of a per-case copy.
 */
package org.apache.hadoop.hbase.client;

import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Assertions;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(ClientTests.TAG)
@Tag(MediumTests.TAG)
public class TestAsyncPrefetchCacheBound {
  static final HBaseTestingUtility UTIL = new HBaseTestingUtility();
  static final TableName TN = TableName.valueOf("pf");
  static final byte[] CF = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final int ROWS = 20000, VAL = 1024;
  static final String KEY = HConstants.HBASE_CLIENT_SCANNER_MAX_RESULT_SIZE_KEY;
  static PrintWriter OUT;
  static final List<String> PROBLEMS = new ArrayList<>();

  static void out(String s) {
    System.out.println("PREFETCH " + s);
    OUT.println(s);
    OUT.flush();
  }

  @BeforeAll
  static void up() throws Exception {
    new File("target").mkdirs();
    OUT = new PrintWriter(new FileWriter("target/prefetch-readings.txt", false));
    List<String> gcs = ManagementFactory.getGarbageCollectorMXBeans().stream()
      .map(GarbageCollectorMXBean::getName).collect(Collectors.toList());
    out("ENV maxMemory=" + Runtime.getRuntime().maxMemory() + " gcs=" + gcs + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments() + " java="
      + System.getProperty("java.version"));
    UTIL.startMiniCluster(1);
    out("CONF serverMax=" + UTIL.getConfiguration()
      .getLong(HConstants.HBASE_SERVER_SCANNER_MAX_RESULT_SIZE_KEY, -1) + " clientKeyInBaseConf="
      + UTIL.getConfiguration().get(KEY) + " caching="
      + UTIL.getConfiguration().get(HConstants.HBASE_CLIENT_SCANNER_CACHING) + " asyncKey="
      + UTIL.getConfiguration().get(Scan.HBASE_CLIENT_SCANNER_ASYNC_PREFETCH)
      + " lease=" + UTIL.getConfiguration().get(HConstants.HBASE_CLIENT_SCANNER_TIMEOUT_PERIOD));
    Random rnd = new Random(42);
    try (Table t = UTIL.createTable(TN, CF)) {
      List<Put> puts = new ArrayList<>();
      for (int i = 0; i < ROWS; i++) {
        byte[] v = new byte[VAL];
        rnd.nextBytes(v);
        puts.add(new Put(Bytes.toBytes(String.format("r%08d", i))).addColumn(CF, Q, v));
        if (puts.size() == 1000) {
          t.put(puts);
          puts.clear();
        }
      }
      if (!puts.isEmpty()) {
        t.put(puts);
      }
    }
    UTIL.flush(TN);
    out("LOADED rows=" + ROWS + " regions=" + UTIL.getAdmin().getRegions(TN).size());
  }

  @AfterAll
  static void down() throws Exception {
    UTIL.shutdownMiniCluster();
    if (OUT != null) {
      OUT.close();
    }
  }

  static Object get(Object o, Class<?> c, String f) throws Exception {
    Field fd = c.getDeclaredField(f);
    fd.setAccessible(true);
    return fd.get(o);
  }

  static String prefetchThreads() {
    StringBuilder sb = new StringBuilder();
    for (Map.Entry<Thread, StackTraceElement[]> e : Thread.getAllStackTraces().entrySet()) {
      Thread th = e.getKey();
      if (!th.getName().endsWith(".asyncPrefetcher") || !th.isAlive()) {
        continue;
      }
      boolean inAwait = false;
      for (StackTraceElement el : e.getValue()) {
        if (el.getClassName().contains("ClientAsyncPrefetchScanner$PrefetchRunnable")) {
          inAwait = el.getLineNumber() == 178;
          break;
        }
      }
      String top = "";
      for (StackTraceElement el : e.getValue()) {
        if (el.getClassName().contains("ClientAsyncPrefetchScanner")) {
          top = el.toString();
          break;
        }
      }
      sb.append(th.getName()).append('/').append(th.getState()).append("/awaitNotFull=")
        .append(inAwait).append('@').append(top).append(';');
    }
    return sb.toString();
  }

  /** m > 0: Scan#setMaxResultSize(m); m <= 0: leave to the connection's key. Returns readings. */
  long[] probe(String arm, Connection conn, long m, boolean async) throws Exception {
    Scan scan = new Scan().setAsyncPrefetch(async).setScanMetricsEnabled(true);
    if (m > 0) {
      scan.setMaxResultSize(m);
    }
    try (Table t = conn.getTable(TN); ResultScanner rs = t.getScanner(scan)) {
      ClientScanner cs = (ClientScanner) rs;
      long effM = cs.getMaxResultSize();
      AtomicLong peak = new AtomicLong(), loads = new AtomicLong();
      List<Long> afterLoad = java.util.Collections.synchronizedList(new ArrayList<>());
      AtomicLong ctr =
        async ? (AtomicLong) get(rs, ClientAsyncPrefetchScanner.class, "cacheSizeInBytes") : null;
      long maxCache =
        async ? (Long) get(rs, ClientAsyncPrefetchScanner.class, "maxCacheSize") : -1;
      if (async) {
        ((ClientAsyncPrefetchScanner) rs).setPrefetchListener(ok -> {
          loads.incrementAndGet();
          long v = ctr.get();
          peak.accumulateAndGet(v, Math::max);
          if (afterLoad.size() < 8) {
            afterLoad.add(v);
          }
        });
      }
      Result first = rs.next();
      int rows = first != null ? 1 : 0;
      long c0 = first != null ? ConnectionUtils.calcEstimatedSize(first) : -1;
      long cVar = 0;
      Thread.sleep(1000); // stalled consumer
      long ctr1 = async ? ctr.get() : -1;
      long rpc1 = rs.getScanMetrics().countOfRPCcalls.get();
      long loads1 = loads.get();
      Thread.sleep(2000);
      long recount = 0;
      int cached = 0;
      for (Result r : cs.cache) {
        recount += ConnectionUtils.calcEstimatedSize(r);
        cached++;
      }
      long stall = async ? ctr.get() : recount;
      long rpc3 = rs.getScanMetrics().countOfRPCcalls.get();
      long loadsAtStall = loads.get();
      String threads = prefetchThreads();
      int lastCount = cs.getCacheCount();
      long syncPeak = 0;
      if (!async) {
        syncPeak = recount + c0; // the first load, including the row already returned
      }
      Result r;
      while ((r = rs.next()) != null) {
        rows++;
        long c = ConnectionUtils.calcEstimatedSize(r);
        if (c != c0) {
          cVar++;
        }
        if (async) {
          peak.accumulateAndGet(ctr.get(), Math::max);
        } else if (cs.getCacheCount() > lastCount) { // sync: just reloaded
          long s = 0;
          for (Result x : cs.cache) {
            s += ConnectionUtils.calcEstimatedSize(x);
          }
          syncPeak = Math.max(syncPeak, s + c);
        }
        lastCount = cs.getCacheCount();
        if (rows % 50 == 0) {
          Thread.sleep(1); // slow consumer
        }
      }
      long rpcs = rs.getScanMetrics().countOfRPCcalls.get();
      long pk = async ? Math.max(peak.get(), stall) : syncPeak;
      out("ARM " + arm + " async=" + async + " M=" + effM + " maxCacheSize=" + maxCache + " ctr1s="
        + ctr1 + " stall=" + stall + " recount=" + recount + " cached=" + cached + " rpc1s=" + rpc1
        + " rpc3s=" + rpc3 + " loads1s=" + loads1 + " loadsAtStall=" + loadsAtStall + " peak=" + pk
        + " loads=" + loads.get() + " rows=" + rows + " rpcs=" + rpcs + " c=" + c0 + " cVar=" + cVar
        + " peakOverM=" + String.format("%.4f", (double) pk / effM) + " afterLoad=" + afterLoad);
      out("THREADS " + arm + " " + threads);
      return new long[] { effM, maxCache, stall, recount, pk, loads.get(), rpcs, rows, c0, cVar,
        ctr1, rpc1, rpc3, loads1, loadsAtStall };
    }
  }

  void check(boolean ok, String what) {
    out((ok ? "PASS " : "FAIL ") + what);
    if (!ok) {
      PROBLEMS.add(what);
    }
  }

  @Test
  public void sweep() throws Exception {
    Connection conn = UTIL.getConnection();
    long c = 1104; // A3: 32 + align(16 + 1055)
    long table = (long) ROWS * c;
    List<long[]> bounded = new ArrayList<>();
    List<String> names = new ArrayList<>();
    for (long m : new long[] { 64L << 10, 256L << 10, 1L << 20, 4L << 20 }) {
      bounded.add(probe("PS" + (m >> 10) + "K", conn, m, true));
      names.add("PS" + (m >> 10) + "K");
    }
    bounded.add(probe("DEF", conn, 0, true)); // A2: key unset -> default 2 MiB
    names.add("DEF");
    Configuration kc = new Configuration(UTIL.getConfiguration());
    kc.setLong(KEY, 1L << 20);
    try (Connection k = ConnectionFactory.createConnection(kc)) {
      bounded.add(probe("KEY1M", k, 0, true));
      names.add("KEY1M");
    }
    long[] ctl = probe("LONGMAX", conn, Long.MAX_VALUE, true); // control: no cap
    long[] syn = probe("SYNC1M", conn, 1L << 20, false); // control: sync scanner

    // A3 bands, checked after every arm has run (A2: readings, not early assertion failures)
    long[] expM = { 64L << 10, 256L << 10, 1L << 20, 4L << 20, 2L << 20, 1L << 20 };
    for (int i = 0; i < bounded.size(); i++) {
      long[] p = bounded.get(i);
      String n = names.get(i);
      long m = expM[i];
      long bMax = (long) Math.ceil(1.05 * m) + c;
      long hi = 2 * m + bMax;
      check(p[7] == ROWS && p[8] == c && p[9] == 0, n + " validity rows=" + p[7] + " c=" + p[8]
        + " cVar=" + p[9]);
      check(p[2] == p[3], n + " recount==stall " + p[3] + " vs " + p[2]);
      check(p[0] == m, n + " effM=" + p[0] + " expected " + m);
      check(p[1] == 2 * m, n + " maxCacheSize=" + p[1] + " == 2M=" + 2 * m);
      check(p[2] >= m && p[2] <= hi, n + " stall=" + p[2] + " in [" + m + ", " + hi + "]");
      check(p[10] == p[2] && p[11] == p[12] && p[13] == p[14],
        n + " flat 1s->3s ctr " + p[10] + "->" + p[2] + " rpc " + p[11] + "->" + p[12] + " loads "
          + p[13] + "->" + p[14]);
      check(p[4] <= hi, n + " peak=" + p[4] + " <= " + hi);
    }
    double sr = (double) bounded.get(3)[2] / bounded.get(0)[2];
    double pr = (double) bounded.get(3)[4] / bounded.get(0)[4];
    check(sr >= 16 && pr >= 16,
      "scaling stall(4M)/stall(64K)=" + String.format("%.2f", sr) + " peak ratio="
        + String.format("%.2f", pr) + " >= 16");
    long maxBoundedPeak = 0;
    for (long[] p : bounded) {
      maxBoundedPeak = Math.max(maxBoundedPeak, p[4]);
    }
    check(ctl[7] == ROWS && ctl[2] == ctl[3], "LONGMAX validity rows=" + ctl[7]);
    check(ctl[2] >= (long) (0.9 * table) && ctl[2] > 4L * (4L << 20) && ctl[2] > maxBoundedPeak,
      "LONGMAX stall=" + ctl[2] + " >= 0.9T=" + (long) (0.9 * table) + " and > 16 MiB and > "
        + maxBoundedPeak);
    check(syn[7] == ROWS, "SYNC1M validity rows=" + syn[7]);
    out("DIAG SYNC1M firstLoad(recount+c)=" + (syn[3] + c) + " syncPeak=" + syn[4]
      + " async PS1024K peak=" + bounded.get(2)[4] + " ratio="
      + String.format("%.3f", (double) syn[4] / bounded.get(2)[4]));
    out("SUMMARY problems=" + PROBLEMS.size() + " " + PROBLEMS);
    Assertions.assertTrue(PROBLEMS.isEmpty(), "band misses: " + PROBLEMS);
  }
}
