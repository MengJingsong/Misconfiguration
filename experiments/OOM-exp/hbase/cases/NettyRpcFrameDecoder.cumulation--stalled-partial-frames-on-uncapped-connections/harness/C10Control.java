// OOM-exp hbase:C10 control client (design §2.5): another user's stock HBase 2.6.7 client.
// Run with HADOOP_USER_NAME=victim. Client-side measurement settings only (not server constraints):
// hbase.rpc.timeout=5000, hbase.client.operation.timeout=10000, hbase.client.meta.operation.timeout=10000,
// hbase.client.scanner.timeout.period=10000, hbase.client.retries.number=2.
// Usage: C10Control setup
//        C10Control probe <csv> <stopFile> [maxSeconds]
// setup: creates table c10ctl (family f, default descriptor), row s (1 KiB), rows m00..m07 (128 KiB each); prints READY.
// probe: two streams until <stopFile> exists:
//   warm: one Connection kept; every 1 s one round get1k, put1k, scan1m (m00..m08), put256k.
//   cold: every 5 s a new Connection (registry, meta lookup, RS), get1k and scan1m, close.
// CSV: epoch_ms,stream,op,ok,latency_ms,exception(first 120 chars)
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class C10Control {
  static final TableName TN = TableName.valueOf("c10ctl");
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static PrintWriter out;

  static Configuration conf() {
    Configuration c = HBaseConfiguration.create();
    c.setInt("hbase.rpc.timeout", 5000);
    c.setInt("hbase.client.operation.timeout", 10000);
    c.setInt("hbase.client.meta.operation.timeout", 10000);
    c.setInt("hbase.client.scanner.timeout.period", 10000);
    c.setInt("hbase.client.retries.number", 2);
    return c;
  }

  static byte[] val(int n, long seed) {
    byte[] b = new byte[n];
    new Random(seed).nextBytes(b);
    return b;
  }

  static synchronized void rec(String stream, String op, boolean ok, long lat, Throwable t) {
    String ex = "";
    if (t != null) {
      Throwable r = t;
      StringBuilder sb = new StringBuilder(t.getClass().getSimpleName());
      while (r.getCause() != null && r.getCause() != r) { r = r.getCause(); sb.append('>').append(r.getClass().getSimpleName()); }
      sb.append(": ").append(String.valueOf(t.getMessage()));
      ex = sb.toString().replace(',', ';').replace('\n', ' ');
      if (ex.length() > 120) ex = ex.substring(0, 120);
    }
    out.println(System.currentTimeMillis() + "," + stream + "," + op + "," + (ok ? 1 : 0) + "," + lat + "," + ex);
    out.flush();
  }

  interface Op { void run() throws Exception; }

  static void timed(String stream, String op, Op o) {
    long t0 = System.currentTimeMillis();
    try { o.run(); rec(stream, op, true, System.currentTimeMillis() - t0, null); }
    catch (Throwable e) { rec(stream, op, false, System.currentTimeMillis() - t0, e); }
  }

  static void scan1m(Table t) throws IOException {
    Scan s = new Scan().withStartRow(Bytes.toBytes("m00")).withStopRow(Bytes.toBytes("m08"));
    int rows = 0; long bytes = 0;
    try (ResultScanner rs = t.getScanner(s)) {
      for (Result r : rs) { rows++; bytes += r.getValue(F, Q).length; }
    }
    if (rows != 8 || bytes != 8L * 131072) throw new IOException("scan1m got rows=" + rows + " bytes=" + bytes);
  }

  static void get1k(Table t) throws IOException {
    Result r = t.get(new Get(Bytes.toBytes("s")));
    byte[] v = r.getValue(F, Q);
    if (v == null || v.length != 1024) throw new IOException("get1k empty");
  }

  public static void main(String[] a) throws Exception {
    if (a[0].equals("setup")) {
      out = new PrintWriter(new OutputStreamWriter(System.out));
      long start = System.currentTimeMillis();
      while (true) {
        try (Connection c = ConnectionFactory.createConnection(conf()); Admin ad = c.getAdmin()) {
          if (!ad.tableExists(TN)) {
            ad.createTable(TableDescriptorBuilder.newBuilder(TN).setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build());
          }
          try (Table t = c.getTable(TN)) {
            t.put(new Put(Bytes.toBytes("s")).addColumn(F, Q, val(1024, 1)));
            for (int i = 0; i < 8; i++) {
              t.put(new Put(Bytes.toBytes(String.format("m%02d", i))).addColumn(F, Q, val(131072, 100 + i)));
            }
            get1k(t);
            scan1m(t);
          }
          System.out.println("READY setup in " + (System.currentTimeMillis() - start) + " ms");
          System.exit(0);
        } catch (Exception e) {
          System.out.println("setup retry: " + e);
          if (System.currentTimeMillis() - start > 300000) { System.out.println("SETUP-FAILED"); System.exit(1); }
          Thread.sleep(3000);
        }
      }
    }
    // probe
    out = new PrintWriter(new FileWriter(a[1], true));
    final File stop = new File(a[2]);
    final long maxMs = (a.length > 3 ? Long.parseLong(a[3]) : 7200) * 1000L;
    final long start = System.currentTimeMillis();
    out.println("# START user=" + System.getenv("HADOOP_USER_NAME") + " t=" + start);
    out.flush();
    final Configuration cf = conf();
    final byte[] v1k = val(1024, 7), v256k = val(262144, 8);
    Thread cold = new Thread(() -> {
      while (!stop.exists() && System.currentTimeMillis() - start < maxMs) {
        long t0 = System.currentTimeMillis();
        Connection c = null;
        long tc = System.currentTimeMillis();
        try {
          c = ConnectionFactory.createConnection(cf);
          final Table t = c.getTable(TN);
          timed("cold", "get1k", () -> get1k(t));
          timed("cold", "scan1m", () -> scan1m(t));
        } catch (Throwable e) {
          rec("cold", "connect", false, System.currentTimeMillis() - tc, e);
        } finally {
          if (c != null) try { c.close(); } catch (Throwable e) { }
        }
        long sl = 5000 - (System.currentTimeMillis() - t0);
        if (sl > 0) try { Thread.sleep(sl); } catch (InterruptedException e) { return; }
      }
    }, "cold");
    cold.setDaemon(true);
    cold.start();
    Connection wc = ConnectionFactory.createConnection(cf);
    final Table wt = wc.getTable(TN);
    while (!stop.exists() && System.currentTimeMillis() - start < maxMs) {
      long t0 = System.currentTimeMillis();
      timed("warm", "get1k", () -> get1k(wt));
      timed("warm", "put1k", () -> wt.put(new Put(Bytes.toBytes("w")).addColumn(F, Q, v1k)));
      timed("warm", "scan1m", () -> scan1m(wt));
      timed("warm", "put256k", () -> wt.put(new Put(Bytes.toBytes("p")).addColumn(F, Q, v256k)));
      long sl = 1000 - (System.currentTimeMillis() - t0);
      if (sl > 0) Thread.sleep(sl);
    }
    out.println("# STOP t=" + System.currentTimeMillis());
    out.flush();
    System.exit(0);
  }
}
