// OOM-exp hbase:U12 control (victim) client (design §2.5, §2.6): another user's stock HBase 2.6.7 client on the
// Kerberos kit, logged in from the kit keytab as principal "victim" (the attacker has no credentials at all).
// Client-side measurement settings only (not server constraints): hbase.rpc.timeout=5000,
// hbase.client.operation.timeout=10000, hbase.client.meta.operation.timeout=10000,
// hbase.client.scanner.timeout.period=10000, hbase.client.retries.number=2.
// Usage: U12Control setup <adminPrincipal> <victimPrincipal> <keytab>
//        U12Control probe  <victimPrincipal> <keytab> <csv> <stopFile> [maxSeconds]
// setup: as admin create table u12ctl (family f, default descriptor) and grant READ,WRITE to the victim; then as the
//        victim write row s (1 KiB) and rows m00..m07 (128 KiB each); print READY.
// probe: two streams until <stopFile> exists:
//   warm: one Connection kept; every 1 s one round get1k, put1k, scan1m (m00..m08), put256k, put5m (one 5 MiB cell,
//         under the 10 MiB hbase.client.keyvalue.maxsize default; its request frame needs > 4 MiB of new server memory).
//   cold: every 5 s a new Connection (registry, meta lookup, a new RS connection = a new Kerberos/GSSAPI SASL
//         handshake), get1k and scan1m, close. A failed setup is recorded as op "connect".
// CSV: epoch_ms,stream,op,ok,latency_ms,exception(first 120 chars)
import java.io.*;
import java.security.PrivilegedExceptionAction;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.security.access.AccessControlClient;
import org.apache.hadoop.hbase.security.access.Permission;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.security.UserGroupInformation;

public class U12Control {
  static final TableName TN = TableName.valueOf("u12ctl");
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
    byte[] v = t.get(new Get(Bytes.toBytes("s"))).getValue(F, Q);
    if (v == null || v.length != 1024) throw new IOException("get1k empty");
  }

  public static void main(String[] a) throws Exception {
    final Configuration cf = conf();
    UserGroupInformation.setConfiguration(cf);
    if (a[0].equals("setup")) {
      out = new PrintWriter(new OutputStreamWriter(System.out));
      UserGroupInformation admin = UserGroupInformation.loginUserFromKeytabAndReturnUGI(a[1], a[3]);
      UserGroupInformation victim = UserGroupInformation.loginUserFromKeytabAndReturnUGI(a[2], a[3]);
      final String vshort = victim.getShortUserName();
      long start = System.currentTimeMillis();
      while (true) {
        try {
          admin.doAs((PrivilegedExceptionAction<Void>) () -> {
            try (Connection c = ConnectionFactory.createConnection(cf); Admin ad = c.getAdmin()) {
              if (!ad.tableExists(TN)) {
                ad.createTable(TableDescriptorBuilder.newBuilder(TN).setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build());
              }
              try {
                AccessControlClient.grant(c, TN, vshort, null, null, Permission.Action.READ, Permission.Action.WRITE);
              } catch (Throwable e) {
                throw new IOException("grant failed", e);
              }
            }
            return null;
          });
          victim.doAs((PrivilegedExceptionAction<Void>) () -> {
            try (Connection c = ConnectionFactory.createConnection(cf); Table t = c.getTable(TN)) {
              t.put(new Put(Bytes.toBytes("s")).addColumn(F, Q, val(1024, 1)));
              for (int i = 0; i < 8; i++) {
                t.put(new Put(Bytes.toBytes(String.format("m%02d", i))).addColumn(F, Q, val(131072, 100 + i)));
              }
              get1k(t);
              scan1m(t);
            }
            return null;
          });
          System.out.println("READY setup in " + (System.currentTimeMillis() - start) + " ms (admin " + admin.getUserName()
            + ", victim " + victim.getUserName() + " = " + vshort + ")");
          System.exit(0);
        } catch (Exception e) {
          System.out.println("setup retry: " + e);
          if (System.currentTimeMillis() - start > 300000) { System.out.println("SETUP-FAILED"); System.exit(1); }
          Thread.sleep(3000);
        }
      }
    }
    // probe
    UserGroupInformation victim = UserGroupInformation.loginUserFromKeytabAndReturnUGI(a[1], a[2]);
    out = new PrintWriter(new FileWriter(a[3], true));
    final File stop = new File(a[4]);
    final long maxMs = (a.length > 5 ? Long.parseLong(a[5]) : 7200) * 1000L;
    final long start = System.currentTimeMillis();
    out.println("# START user=" + victim.getUserName() + " auth=" + victim.getAuthenticationMethod() + " t=" + start);
    out.flush();
    final byte[] v1k = val(1024, 7), v256k = val(262144, 8), v5m = val(5 << 20, 9);
    victim.doAs((PrivilegedExceptionAction<Void>) () -> {
      Thread cold = new Thread(() -> {
        while (!stop.exists() && System.currentTimeMillis() - start < maxMs) {
          long t0 = System.currentTimeMillis();
          Connection c = null;
          try {
            c = ConnectionFactory.createConnection(cf);
            final Table t = c.getTable(TN);
            timed("cold", "get1k", () -> get1k(t));
            timed("cold", "scan1m", () -> scan1m(t));
          } catch (Throwable e) {
            rec("cold", "connect", false, System.currentTimeMillis() - t0, e);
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
        timed("warm", "put5m", () -> wt.put(new Put(Bytes.toBytes("b")).addColumn(F, Q, v5m)));
        long sl = 1000 - (System.currentTimeMillis() - t0);
        if (sl > 0) Thread.sleep(sl);
      }
      return null;
    });
    out.println("# STOP t=" + System.currentTimeMillis());
    out.flush();
    System.exit(0);
  }
}
