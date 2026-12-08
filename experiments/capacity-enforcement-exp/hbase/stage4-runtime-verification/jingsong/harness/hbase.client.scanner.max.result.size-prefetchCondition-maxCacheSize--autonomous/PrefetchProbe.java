/*
 * Stage-4 harness (capacity-enforcement-exp, HBase, Jingsong), case
 * hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous, cluster tier B3 as amended A5-A8.
 * The case file's B3c/B3e probe (-Dm, -Dasync, -Dscan) plus A6: a warm-up scan and an in-process BASELINE phase
 * before the measured scan, reflected maxCacheSize / effective M / counter / cache count, the RPC count and the
 * prefetch thread's state during the stall, C_PER_ROW/CVAR, and an END phase after the scanner is closed.
 * Default package; reflection only (no package-private access).
 */
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.ResultScanner;
import org.apache.hadoop.hbase.client.Scan;
import org.apache.hadoop.hbase.client.Table;

public class PrefetchProbe {
  static final String KEY = "hbase.client.scanner.max.result.size";
  static final String ASYNC = "hbase.client.scanner.async.prefetch";
  static final int STALL_SEC = 45; // A6: below the 60 s scanner lease

  public static void main(String[] a) throws Exception {
    long m = Long.parseLong(System.getProperty("m", "-1"));
    boolean async = Boolean.parseBoolean(System.getProperty("async", "true"));
    boolean doScan = Boolean.parseBoolean(System.getProperty("scan", "true"));
    Configuration conf = HBaseConfiguration.create();
    if (m > 0) {
      conf.setLong(KEY, m);
    }
    conf.setBoolean(ASYNC, async);
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    List<String> gcs = ManagementFactory.getGarbageCollectorMXBeans().stream()
      .map(GarbageCollectorMXBean::getName).collect(Collectors.toList());
    out("ENV m=" + m + " async=" + async + " scan=" + doScan + " maxMemory="
      + Runtime.getRuntime().maxMemory() + " gcs=" + gcs + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments());
    out("KEY " + conf.get(KEY) + " ASYNCKEY " + conf.get(ASYNC) + " LEASE "
      + conf.get("hbase.client.scanner.timeout.period"));
    try (Connection conn = ConnectionFactory.createConnection(conf);
      Table t = conn.getTable(TableName.valueOf("pf"))) {
      // warm-up: one sync scan of one row, closed (A6)
      try (ResultScanner w = t.getScanner(new Scan().setLimit(1).setAsyncPrefetch(false))) {
        out("WARMUP rows=" + (w.next() != null ? 1 : 0));
      }
      phase("BASELINE", pid, 20);
      if (!doScan) {
        phase("END", pid, 20);
        out("EXIT");
        return;
      }
      Scan scan = new Scan().setScanMetricsEnabled(true);
      ResultScanner s = t.getScanner(scan);
      Class<?> cs = Class.forName("org.apache.hadoop.hbase.client.ClientScanner");
      Class<?> ap = Class.forName("org.apache.hadoop.hbase.client.ClientAsyncPrefetchScanner");
      boolean isAsync = ap.isInstance(s);
      long effM = (Long) get(s, cs, "maxScannerResultSize");
      long maxCache = isAsync ? (Long) get(s, ap, "maxCacheSize") : -1;
      AtomicLong ctr = isAsync ? (AtomicLong) get(s, ap, "cacheSizeInBytes") : null;
      @SuppressWarnings("unchecked")
      Queue<Result> cache = (Queue<Result>) get(s, cs, "cache");
      out("SCANNER class=" + s.getClass().getSimpleName() + " effM=" + effM + " maxCacheSize="
        + maxCache);
      Result first = s.next();
      long c0 = size(first);
      long n = 1, cvar = 0;
      Thread.sleep(1000);
      stallLine("STALL1", s, ctr, cache);
      phaseNoSleep("STALLED", pid);
      for (int i = 0; i < STALL_SEC / 5; i++) {
        Thread.sleep(5000);
        stallLine("STALL" + (5 * (i + 1) + 1), s, ctr, cache);
      }
      out("THREADS " + prefetchThreads());
      phaseNoSleep("DRAINING", pid);
      long peak = isAsync ? ctr.get() : -1;
      for (Result r; (r = s.next()) != null;) {
        n++;
        long c = size(r);
        if (c != c0) {
          cvar++;
        }
        if (isAsync) {
          peak = Math.max(peak, ctr.get());
        }
        if (n % 100 == 0) {
          Thread.sleep(1); // slow consumer
        }
        if (n % 10000 == 0) {
          out("ROWS " + n + " ctr=" + (isAsync ? ctr.get() : -1) + " cached=" + cache.size()
            + " rpcs=" + s.getScanMetrics().countOfRPCcalls.get() + " t=" + System.currentTimeMillis());
        }
      }
      out("DONE rows=" + n + " rpcs=" + s.getScanMetrics().countOfRPCcalls.get() + " peakSampled="
        + peak);
      out("C_PER_ROW " + c0 + " CVAR " + cvar);
      s.close();
      s = null;
      cache = null;
      first = null;
      phase("END", pid, 20);
      out("EXIT");
    }
  }

  static void stallLine(String tag, ResultScanner s, AtomicLong ctr, Queue<Result> cache) {
    long recount = 0;
    int k = 0;
    for (Result r : cache) {
      recount += size(r);
      k++;
    }
    out(tag + " ctr=" + (ctr != null ? ctr.get() : -1) + " recount=" + recount + " cached=" + k
      + " rpcs=" + s.getScanMetrics().countOfRPCcalls.get() + " t=" + System.currentTimeMillis());
  }

  static String prefetchThreads() {
    StringBuilder sb = new StringBuilder();
    for (Map.Entry<Thread, StackTraceElement[]> e : Thread.getAllStackTraces().entrySet()) {
      Thread th = e.getKey();
      if (!th.getName().endsWith(".asyncPrefetcher") || !th.isAlive()) {
        continue;
      }
      String at = "";
      for (StackTraceElement el : e.getValue()) {
        if (el.getClassName().contains("ClientAsyncPrefetchScanner")) {
          at = el.toString();
          break;
        }
      }
      sb.append(th.getName()).append('/').append(th.getState()).append('@').append(at).append(';');
    }
    return sb.length() == 0 ? "none" : sb.toString();
  }

  static Object get(Object o, Class<?> c, String f) throws Exception {
    Field fd = c.getDeclaredField(f);
    fd.setAccessible(true);
    return fd.get(o);
  }

  static long size(Result r) {
    long c = 0;
    for (Cell cell : r.rawCells()) {
      c += cell.heapSize();
    }
    return c;
  }

  static void out(String s) {
    System.out.println(s);
    System.out.flush();
  }

  static void phaseNoSleep(String p, String pid) {
    out("PHASE " + p + " pid=" + pid + " t=" + System.currentTimeMillis());
  }

  static void phase(String p, String pid, int sec) throws InterruptedException {
    phaseNoSleep(p, pid);
    Thread.sleep(sec * 1000L);
  }
}
