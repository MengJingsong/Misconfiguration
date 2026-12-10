/*
 * Stage-4 cluster probe, order 82 (B3a as amended A6-A9, 2026-12-09).
 * Usage:
 *   ping                    wait for 1 live RS; print its ServerName; if table o82 exists, wait until r0000 is readable
 *   load N                  create o82 (family f, DisabledRegionSplitPolicy) and put rows r0000.. with a 1,048,576 B
 *                           value filled with (byte) i, one row per Put; then flush, major-compact, wait for 1 file
 *   get N C R TAG           clear the large log, C threads each run R x table.get(List<Get>) of rows 0..N-1 and validate,
 *                           wait 3 s, print every Multi LARGE_LOG record (LL lines) of the sub-run
 *   wide TAG                write row "wide" (64 qualifiers c00..c63 x 1,048,576 B) if absent, clear the large log,
 *                           run get([wide, r0000]), print LL lines
 * Client timeouts raised (hbase.rpc.timeout 180 s, operation timeout 600 s) so a server-side hold (A7) never times out.
 */
package o82;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.CompactionState;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.LogEntry;
import org.apache.hadoop.hbase.client.OnlineLogRecord;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.ServerType;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.util.Bytes;

public class MultiGetProbe {
  static final TableName TN = TableName.valueOf("o82");
  static final byte[] F = Bytes.toBytes("f");
  static final byte[] Q = Bytes.toBytes("q");
  static final int VLEN = 1048576;

  static void p(String s) {
    System.out.println("t=" + (System.currentTimeMillis() / 1000.0) + " " + s);
    System.out.flush();
  }

  static byte[] row(int i) {
    return Bytes.toBytes(String.format("r%04d", i));
  }

  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.rpc.timeout", 180000);
    conf.setInt("hbase.client.operation.timeout", 600000);
    conf.setInt("hbase.client.scanner.timeout.period", 180000);
    try (Connection c = ConnectionFactory.createConnection(conf); Admin admin = c.getAdmin()) {
      switch (a[0]) {
        case "ping": ping(c, admin); break;
        case "load": load(c, admin, Integer.parseInt(a[1])); break;
        case "get": get(c, admin, Integer.parseInt(a[1]), Integer.parseInt(a[2]), Integer.parseInt(a[3]), a[4]); break;
        case "wide": wide(c, admin, a[1]); break;
        default: throw new IllegalArgumentException(a[0]);
      }
    }
  }

  static Set<ServerName> servers(Admin admin) throws Exception {
    return admin.getClusterMetrics().getLiveServerMetrics().keySet();
  }

  static void ping(Connection c, Admin admin) throws Exception {
    long t0 = System.currentTimeMillis();
    while (servers(admin).size() < 1) {
      Thread.sleep(500);
    }
    boolean ex = admin.tableExists(TN);
    if (ex) {
      try (Table t = c.getTable(TN)) {
        while (true) {
          try {
            Result r = t.get(new Get(row(0)));
            if (!r.isEmpty()) {
              break;
            }
          } catch (Exception e) {
            p("ping retry " + e.getClass().getSimpleName());
          }
          Thread.sleep(500);
        }
      }
    }
    p("PING servers=" + servers(admin) + " tableExists=" + ex + " waitedMs=" + (System.currentTimeMillis() - t0));
  }

  static void load(Connection c, Admin admin, int n) throws Exception {
    if (!admin.tableExists(TN)) {
      admin.createTable(TableDescriptorBuilder.newBuilder(TN).setColumnFamily(ColumnFamilyDescriptorBuilder.of(F))
        .setRegionSplitPolicyClassName("org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy").build());
    }
    try (Table t = c.getTable(TN)) {
      for (int i = 0; i < n; i++) {
        byte[] v = new byte[VLEN];
        Arrays.fill(v, (byte) i);
        t.put(new Put(row(i)).addColumn(F, Q, v));
      }
    }
    p("LOADED " + n);
    admin.flush(TN);
    Thread.sleep(2000);
    admin.majorCompact(TN);
    Thread.sleep(5000);
    while (admin.getCompactionState(TN) != CompactionState.NONE) {
      Thread.sleep(1000);
    }
    p("COMPACTED regions=" + admin.getRegions(TN).size());
  }

  static void clearLL(Admin admin) throws Exception {
    Thread.sleep(3000);
    admin.clearSlowLogResponses(servers(admin));
  }

  static void printLL(Admin admin, String tag) throws Exception {
    Thread.sleep(3000);
    List<LogEntry> es = admin.getLogEntries(servers(admin), "LARGE_LOG", ServerType.REGION_SERVER, 8192,
      new HashMap<>());
    List<OnlineLogRecord> m = new ArrayList<>();
    int other = 0;
    for (LogEntry e : es) {
      OnlineLogRecord o = (OnlineLogRecord) e;
      if ("Multi".equals(o.getMethodName())) {
        m.add(o);
      } else {
        other++;
      }
    }
    Collections.reverse(m);
    m.sort((x, y) -> Long.compare(x.getStartTime(), y.getStartTime()));
    int i = 0;
    for (OnlineLogRecord o : m) {
      p(String.format("LL tag=%s i=%d start=%d responseSize=%d blockBytes=%d multiGets=%d", tag, i++,
        o.getStartTime(), o.getResponseSize(), o.getBlockBytesScanned(), o.getMultiGetsCount()));
    }
    p(String.format("LLSUM tag=%s multi=%d other=%d", tag, m.size(), other));
  }

  static boolean valid(Result[] rs, List<Get> gets) {
    if (rs.length != gets.size()) {
      return false;
    }
    for (int i = 0; i < rs.length; i++) {
      byte[] gr = gets.get(i).getRow();
      if (rs[i] == null || rs[i].isEmpty()) {
        return false;
      }
      if (Bytes.toString(gr).equals("wide")) {
        if (rs[i].rawCells().length != 64) {
          return false;
        }
        continue;
      }
      int idx = Integer.parseInt(Bytes.toString(gr).substring(1));
      byte[] v = rs[i].getValue(F, Q);
      if (v == null || v.length != VLEN || v[0] != (byte) idx || v[VLEN - 1] != (byte) idx) {
        return false;
      }
    }
    return true;
  }

  static void get(Connection c, Admin admin, int n, int threads, int reps, String tag) throws Exception {
    clearLL(admin);
    List<Get> gets = new ArrayList<>();
    for (int i = 0; i < n; i++) {
      gets.add(new Get(row(i)));
    }
    AtomicInteger ok = new AtomicInteger();
    AtomicInteger bad = new AtomicInteger();
    List<Thread> ts = new ArrayList<>();
    long t0 = System.currentTimeMillis();
    p("GETSTART tag=" + tag + " n=" + n + " c=" + threads + " r=" + reps);
    for (int k = 0; k < threads; k++) {
      Thread th = new Thread(() -> {
        try (Table t = c.getTable(TN)) {
          for (int r = 0; r < reps; r++) {
            Result[] rs = t.get(new ArrayList<>(gets));
            if (valid(rs, gets)) {
              ok.incrementAndGet();
            } else {
              bad.incrementAndGet();
            }
          }
        } catch (Exception e) {
          bad.incrementAndGet();
          p("GETERR " + e);
        }
      });
      ts.add(th);
      th.start();
    }
    for (Thread th : ts) {
      th.join();
    }
    p(String.format("GET tag=%s n=%d c=%d r=%d ms=%d validCalls=%d badCalls=%d", tag, n, threads, reps,
      System.currentTimeMillis() - t0, ok.get(), bad.get()));
    printLL(admin, tag);
  }

  static void wide(Connection c, Admin admin, String tag) throws Exception {
    try (Table t = c.getTable(TN)) {
      if (t.get(new Get(Bytes.toBytes("wide"))).isEmpty()) {
        Put wp = new Put(Bytes.toBytes("wide"));
        for (int j = 0; j < 64; j++) {
          byte[] v = new byte[VLEN];
          Arrays.fill(v, (byte) j);
          wp.addColumn(F, Bytes.toBytes(String.format("c%02d", j)), v);
        }
        t.put(wp);
        p("WIDE written");
      }
      clearLL(admin);
      List<Get> gets = new ArrayList<>();
      gets.add(new Get(Bytes.toBytes("wide")));
      gets.add(new Get(row(0)));
      Result[] rs = t.get(new ArrayList<>(gets));
      p(String.format("GET tag=%s n=2 c=1 r=1 validCalls=%d badCalls=%d", tag, valid(rs, gets) ? 1 : 0,
        valid(rs, gets) ? 0 : 1));
      printLL(admin, tag);
    }
  }
}
