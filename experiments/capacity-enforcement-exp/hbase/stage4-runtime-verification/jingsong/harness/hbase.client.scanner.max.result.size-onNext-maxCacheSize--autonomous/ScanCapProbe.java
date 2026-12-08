/*
 * Stage-4 harness (capacity-enforcement-exp, HBase, Jingsong), case
 * hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous, cluster tier B3 as amended A5-A7.
 * The case file's B3a probe plus: warm-up before BASELINE, DEBUGENABLED/ENV lines, C_PER_ROW/CVAR, PHASE END.
 */
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;
import java.util.concurrent.ForkJoinPool;
import java.util.stream.Collectors;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.AsyncConnection;
import org.apache.hadoop.hbase.client.AsyncTable;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.ResultScanner;
import org.apache.hadoop.hbase.client.Scan;
import org.slf4j.LoggerFactory;

public class ScanCapProbe {
  static final String KEY = "hbase.client.scanner.max.result.size";

  // args: mode (capped|perscan|uncapped) [M bytes, -1 = take from the client conf dir's hbase-site.xml]
  public static void main(String[] a) throws Exception {
    String mode = a[0];
    long m = a.length > 1 ? Long.parseLong(a[1]) : -1;
    Configuration conf = HBaseConfiguration.create();
    if (mode.equals("capped") && m > 0) {
      conf.setLong(KEY, m);
    }
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    List<String> gcs = ManagementFactory.getGarbageCollectorMXBeans().stream()
      .map(GarbageCollectorMXBean::getName).collect(Collectors.toList());
    out("ENV mode=" + mode + " m=" + m + " maxMemory=" + Runtime.getRuntime().maxMemory() + " gcs="
      + gcs + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments());
    out("KEY " + conf.get(KEY));
    out("DEBUGENABLED "
      + LoggerFactory.getLogger("org.apache.hadoop.hbase.client.AsyncTableResultScanner").isDebugEnabled());
    try (AsyncConnection conn = ConnectionFactory.createAsyncConnection(conf).get()) {
      AsyncTable<?> t = conn.getTable(TableName.valueOf("TestTable"), ForkJoinPool.commonPool());
      List<Result> w = t.scanAll(new Scan().setLimit(1)).get();
      out("WARMUP rows=" + w.size());
      w = null;
      phase("BASELINE", pid, 20);
      if (mode.equals("uncapped")) {
        List<Result> all = t.scanAll(new Scan()).get();
        long sum = 0;
        for (Result r : all) {
          sum += size(r);
        }
        out("SUMHEAP " + sum + " rows=" + all.size());
        phase("HOLDING rows=" + all.size(), pid, 20);
        out("END " + all.size());
        all = null;
        phase("END", pid, 20);
        out("EXIT");
        return;
      }
      Scan scan = new Scan().setScanMetricsEnabled(true);
      if (mode.equals("perscan")) {
        scan.setMaxResultSize(m);
      }
      ResultScanner s = t.getScanner(scan);
      Thread.sleep(10000);
      out("RPCS_AT_STALL " + s.getScanMetrics().countOfRPCcalls.get());
      phase("STALLED", pid, 20);
      out("RPCS_AFTER_STALL " + s.getScanMetrics().countOfRPCcalls.get());
      long n = 0, c0 = -1, cvar = 0;
      for (Result r; (r = s.next()) != null;) {
        n++;
        long c = size(r);
        if (c0 < 0) {
          c0 = c;
        }
        if (c != c0) {
          cvar++;
        }
      }
      out("ROWS " + n + " RPCS " + s.getScanMetrics().countOfRPCcalls.get());
      out("C_PER_ROW " + c0 + " CVAR " + cvar);
      s.close();
      s = null;
      scan = null;
      phase("END", pid, 20);
      out("EXIT");
    }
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

  static void phase(String p, String pid, int sec) throws InterruptedException {
    out("PHASE " + p + " pid=" + pid + " t=" + System.currentTimeMillis());
    Thread.sleep(sec * 1000L);
  }
}
