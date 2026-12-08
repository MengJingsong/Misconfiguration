// Stage-4 harness (capacity-enforcement-exp, HBase, Jingsong), case
// Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous, cluster tier B3 as amended A4-A6.
// The case file's B3c MrsProbe with A5's changes: every Result returned by next() is held (the
// application-visible part of what the scanner buffered); `nexts` next() calls per scanner (2 for the
// partial-results runs, so the measured window holds the second loadCache, not only the first response;
// 1 for C7/C8); baseline after a warm-up Get on both tables and a 3 s settle; System.runFinalization()
// before every GC; per-scanner client counters printed (held Results/cells and their heapSize sum,
// ClientScanner cache size, ScanMetrics RPC_CALLS / BYTES_IN_RESULTS); waits so the runner can take
// jcmd histograms at PHASE BASELINE and PHASE HELD. Not upstream code.
// usage: java MrsProbe load
//        java MrsProbe probe <table> <M bytes or -1> <N> <allowPartial> <rowFilter> <nexts>
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;
import java.util.Queue;
import java.util.Random;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.CompareOperator;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.BufferedMutator;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.ResultScanner;
import org.apache.hadoop.hbase.client.Scan;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.filter.SingleColumnValueFilter;
import org.apache.hadoop.hbase.util.Bytes;

public class MrsProbe {
  static final byte[] F = Bytes.toBytes("f");

  static long used() throws Exception {
    for (int i = 0; i < 3; i++) {
      System.runFinalization();
      System.gc();
      Thread.sleep(1000);
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static int cacheSize(ResultScanner rs) {
    try {
      Class<?> c = rs.getClass();
      while (c != null && !c.getSimpleName().equals("ClientScanner")) {
        c = c.getSuperclass();
      }
      Field f = c.getDeclaredField("cache");
      f.setAccessible(true);
      return ((Queue<?>) f.get(rs)).size();
    } catch (Exception e) {
      return -1;
    }
  }

  public static void main(String[] a) throws Exception {
    System.out.println("JVM " + ManagementFactory.getRuntimeMXBean().getName() + " maxHeap="
      + Runtime.getRuntime().maxMemory() + " args="
      + ManagementFactory.getRuntimeMXBean().getInputArguments());
    try (Connection c = ConnectionFactory.createConnection(HBaseConfiguration.create())) {
      if (a[0].equals("load")) {
        load(c, "mrs", 128, 16, "q%02d");
        load(c, "mrs_wide", 2, 2048, "q%04d");
        System.out.println("LOADED");
        return;
      }
      TableName tn = TableName.valueOf(a[1]);
      long m = Long.parseLong(a[2]);
      int n = Integer.parseInt(a[3]);
      boolean partial = Boolean.parseBoolean(a[4]), rowFilter = Boolean.parseBoolean(a[5]);
      int nexts = Integer.parseInt(a[6]);
      for (String other : new String[] { "mrs", "mrs_wide" }) {
        try (Table w = c.getTable(TableName.valueOf(other))) {
          w.get(new Get(Bytes.toBytes("row-00000")).addColumn(F, Bytes.toBytes("none")));
        }
      }
      Table t = c.getTable(tn);
      Thread.sleep(3000);
      long h0 = used();
      System.out.println("PHASE BASELINE H0 " + h0);
      System.out.flush();
      Thread.sleep(8000); // runner: jcmd histogram (baseline)
      long h0b = used();
      List<ResultScanner> open = new ArrayList<>();
      List<Result> held = new ArrayList<>();
      for (int i = 0; i < n; i++) {
        Scan s = new Scan().setCacheBlocks(false).setAllowPartialResults(partial);
        s.setScanMetricsEnabled(true);
        if (m > 0) {
          s.setMaxResultSize(m);
        }
        if (rowFilter) {
          s.setFilter(new SingleColumnValueFilter(F,
            Bytes.toBytes(tn.getNameAsString().equals("mrs") ? "q00" : "q0000"),
            CompareOperator.NOT_EQUAL, Bytes.toBytes("never")));
        }
        ResultScanner rs = t.getScanner(s);
        long hc = 0, cells = 0, results = 0;
        for (int k = 0; k < nexts; k++) {
          Result r = rs.next();
          if (r == null) {
            break;
          }
          held.add(r);
          results++;
          for (Cell cell : r.rawCells()) {
            hc += cell.heapSize();
            cells++;
          }
        }
        open.add(rs);
        System.out.println("SCANNER " + i + " returnedResults=" + results + " returnedCells=" + cells
          + " returnedHeap=" + hc + " cachedResults=" + cacheSize(rs));
      }
      long h1 = used();
      for (ResultScanner rs : open) {
        System.out.println("METRICS " + rs.getScanMetrics().getMetricsMap());
      }
      System.out.println("H0 " + h0 + " H0b " + h0b + " H1 " + h1 + " DELTA " + (h1 - h0)
        + " DELTA_B " + (h1 - h0b) + " PER_SCANNER " + (h1 - h0) / n + " N " + n + " M " + m
        + " partial " + partial + " rowFilter " + rowFilter + " nexts " + nexts + " heldResults "
        + held.size());
      System.out.println("PHASE HELD");
      System.out.flush();
      Thread.sleep(15000); // runner: jcmd histogram (held), below the 60 s scanner lease
      for (ResultScanner rs : open) {
        rs.close();
      }
      t.close();
      System.out.println("PHASE END held=" + held.size());
    }
  }

  static void load(Connection c, String name, int rows, int cols, String qf) throws Exception {
    Random rnd = new Random(1);
    try (BufferedMutator bm = c.getBufferedMutator(TableName.valueOf(name))) {
      for (int r = 0; r < rows; r++) {
        for (int q = 0; q < cols; q++) {
          byte[] v = new byte[65536];
          rnd.nextBytes(v);
          bm.mutate(new Put(Bytes.toBytes(String.format("row-%05d", r)))
            .addColumn(F, Bytes.toBytes(String.format(qf, q)), v));
        }
      }
    }
  }
}
