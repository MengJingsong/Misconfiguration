// HBase Kerberos kit smoke client (stock HBase 2.6.7 client API). Login: the ticket cache named by KRB5CCNAME
// (kinit-as.sh), or a keytab with "--keytab <principal> <keytab>" as the first arguments.
// Client-side settings only: hbase.rpc.timeout=5000, hbase.client.operation.timeout=15000, retries=2.
// Usage: KitClient [--keytab P K] whoami
//        KitClient [--keytab P K] setup <table> <grantee>    (as hbase: create table, family f; grant RW to grantee)
//        KitClient [--keytab P K] putget <table>             (put row r1 = 1 KiB, get it back, compare)
//        KitClient simple <table> <user>                     (client with SIMPLE auth as <user>: expected refused)
import java.security.PrivilegedExceptionAction;
import java.util.Arrays;
import java.util.Random;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.security.access.AccessControlClient;
import org.apache.hadoop.hbase.security.access.Permission;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.security.UserGroupInformation;

public class KitClient {
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");

  static Configuration conf() {
    Configuration c = HBaseConfiguration.create();
    c.setInt("hbase.rpc.timeout", 5000);
    c.setInt("hbase.client.operation.timeout", 15000);
    c.setInt("hbase.client.meta.operation.timeout", 15000);
    c.setInt("hbase.client.retries.number", 2);
    return c;
  }

  static String chain(Throwable t) {
    StringBuilder sb = new StringBuilder();
    for (Throwable r = t; r != null; r = (r.getCause() == r ? null : r.getCause())) {
      sb.append(sb.length() == 0 ? "" : " <- ").append(r.getClass().getName()).append(": ")
        .append(String.valueOf(r.getMessage()).replace('\n', ' '));
      if (sb.length() > 400) break;
    }
    return sb.toString();
  }

  public static void main(String[] a0) throws Exception {
    String[] a = a0;
    final Configuration c = conf();
    if (a[0].equals("simple")) {
      final String tab = a[1], user = a[2];
      c.set("hbase.security.authentication", "simple");
      c.set("hadoop.security.authentication", "simple");
      UserGroupInformation.setConfiguration(c);
      UserGroupInformation u = UserGroupInformation.createRemoteUser(user);
      long t0 = System.currentTimeMillis();
      try {
        u.doAs((PrivilegedExceptionAction<Void>) () -> {
          try (Connection cn = ConnectionFactory.createConnection(c); Table t = cn.getTable(TableName.valueOf(tab))) {
            Result r = t.get(new Get(Bytes.toBytes("r1")));
            System.out.println("SIMPLE-NOT-REFUSED got " + r);
          }
          return null;
        });
      } catch (Throwable e) {
        System.out.println("SIMPLE-REFUSED after " + (System.currentTimeMillis() - t0) + " ms: " + chain(e));
      }
      System.exit(0);
    }
    UserGroupInformation.setConfiguration(c);
    if (a[0].equals("--keytab")) {
      UserGroupInformation.loginUserFromKeytab(a[1], a[2]);
      a = Arrays.copyOfRange(a, 3, a.length);
    }
    final String[] b = a;
    UserGroupInformation ugi = UserGroupInformation.getLoginUser();
    System.out.println("LOGIN " + ugi + " auth=" + ugi.getAuthenticationMethod() + " hasKerberosCredentials="
      + ugi.hasKerberosCredentials());
    int rc = ugi.doAs((PrivilegedExceptionAction<Integer>) () -> {
      try (Connection cn = ConnectionFactory.createConnection(c)) {
        if (b[0].equals("whoami")) {
          System.out.println("CONNECTED as " + cn.getAdmin().getClusterMetrics().getLiveServerMetrics().keySet());
          return 0;
        }
        TableName tn = TableName.valueOf(b[1]);
        if (b[0].equals("setup")) {
          try (Admin ad = cn.getAdmin()) {
            if (!ad.tableExists(tn)) {
              ad.createTable(TableDescriptorBuilder.newBuilder(tn).setColumnFamily(ColumnFamilyDescriptorBuilder.of(F)).build());
            }
          }
          AccessControlClient.grant(cn, tn, b[2], null, null, Permission.Action.READ, Permission.Action.WRITE);
          System.out.println("SETUP-OK table " + tn + " granted RW to " + b[2] + ": "
            + AccessControlClient.getUserPermissions(cn, tn.getNameAsString()));
          return 0;
        }
        if (b[0].equals("putget")) {
          byte[] v = new byte[1024];
          new Random(42).nextBytes(v);
          try (Table t = cn.getTable(tn)) {
            long t0 = System.nanoTime();
            t.put(new Put(Bytes.toBytes("r1")).addColumn(F, Q, v));
            long t1 = System.nanoTime();
            byte[] g = t.get(new Get(Bytes.toBytes("r1"))).getValue(F, Q);
            long t2 = System.nanoTime();
            boolean ok = g != null && Arrays.equals(g, v);
            System.out.println((ok ? "PUTGET-OK" : "PUTGET-MISMATCH") + " put " + (t1 - t0) / 1000000 + " ms, get "
              + (t2 - t1) / 1000000 + " ms, " + (g == null ? -1 : g.length) + " B");
            return ok ? 0 : 3;
          }
        }
        System.out.println("unknown mode " + b[0]);
        return 2;
      } catch (Throwable e) {
        System.out.println("FAILED " + b[0] + ": " + chain(e));
        return 1;
      }
    });
    System.exit(rc);
  }
}
