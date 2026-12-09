// hbase:B11 stage 3-b confirm runs (2026-12-09): ACL setup, ACL checks and the no-grant Put stream.
// Public stock 2.6.7 client API only (ConnectionFactory, Admin.grant / getUserPermissions, Table.put / get).
// The acting user is the claimed `simple` user name (HADOOP_USER_NAME, set by confirm-run.sh); shipped client defaults.
//
// Modes:
//   aclwait <timeoutS>                       waits until hbase:acl is available (AccessController loaded on the master)
//   grant <user> <scope> <actions>           scope: @<namespace> | global | <table>; actions e.g. W, R, C, RWXCA
//   perms <table>                            prints the table's user permissions (Admin.getUserPermissions)
//   try <put|get> <table> <row>              one small Put (1-byte cell f:try) or Get; prints TRY ... OK | DENIED | ERR
//   deny <table> <threads> <n> <content> <seconds> <stop>
//                                            each thread its own Connection; back-to-back single-row Puts of n cells
//                                            f:q<i> = one shared 1 MiB value, no warm-up put; logs each outcome
//                                            (DENIED = AccessDeniedException, OK, ERR = anything else)
import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.security.User;
import org.apache.hadoop.hbase.security.access.GetUserPermissionsRequest;
import org.apache.hadoop.hbase.security.access.Permission;
import org.apache.hadoop.hbase.security.access.UserPermission;
import org.apache.hadoop.hbase.util.Bytes;

public class B11Acl {
  static final int MIB = 1 << 20;
  static final byte[] F = Bytes.toBytes("f");

  static void log(String s) {
    System.out.println(System.currentTimeMillis() + " " + s);
    System.out.flush();
  }

  static String exc(Throwable t) {
    String m = String.valueOf(t).replace('\n', ' ');
    return m.length() > 400 ? m.substring(0, 400) : m;
  }

  static boolean denied(Throwable t) {
    for (Throwable c = t; c != null; c = c.getCause()) {
      if (String.valueOf(c).contains("AccessDeniedException")) return true;
    }
    return false;
  }

  static Permission.Action[] actions(String s) {
    List<Permission.Action> l = new ArrayList<>();
    for (char ch : s.toCharArray()) {
      for (Permission.Action a : Permission.Action.values()) if (a.code() == (byte) ch) l.add(a);
    }
    return l.toArray(new Permission.Action[0]);
  }

  public static void main(String[] a) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    String me = User.getCurrent().getShortName();
    switch (a[0]) {
      case "aclwait": {
        long end = System.currentTimeMillis() + 1000L * Integer.parseInt(a[1]);
        try (Connection c = ConnectionFactory.createConnection(conf); Admin ad = c.getAdmin()) {
          while (true) {
            boolean ok = false;
            try { ok = ad.isTableAvailable(TableName.valueOf("hbase:acl")); } catch (Throwable e) { log("aclwait " + exc(e)); }
            if (ok) { log("ACL-READY user=" + me); break; }
            if (System.currentTimeMillis() > end) { log("ACL-TIMEOUT"); System.exit(2); }
            Thread.sleep(1000);
          }
        }
        break;
      }
      case "grant": {
        String user = a[1], scope = a[2];
        Permission.Action[] acts = actions(a[3]);
        Permission p;
        if (scope.startsWith("@")) p = Permission.newBuilder(scope.substring(1)).withActions(acts).build();
        else if ("global".equals(scope)) p = Permission.newBuilder().withActions(acts).build();
        else p = Permission.newBuilder(TableName.valueOf(scope)).withActions(acts).build();
        try (Connection c = ConnectionFactory.createConnection(conf); Admin ad = c.getAdmin()) {
          ad.grant(new UserPermission(user, p), false);
          log("GRANTED by=" + me + " to=" + user + " scope=" + scope + " actions=" + a[3]);
        }
        break;
      }
      case "perms": {
        try (Connection c = ConnectionFactory.createConnection(conf); Admin ad = c.getAdmin()) {
          for (UserPermission up : ad.getUserPermissions(GetUserPermissionsRequest.newBuilder(TableName.valueOf(a[1])).build())) {
            log("PERM " + a[1] + " " + up);
          }
        }
        break;
      }
      case "try": {
        String op = a[1];
        try (Connection c = ConnectionFactory.createConnection(conf); Table tb = c.getTable(TableName.valueOf(a[2]))) {
          long t0 = System.currentTimeMillis();
          try {
            if ("put".equals(op)) tb.put(new Put(Bytes.toBytes(a[3])).addColumn(F, Bytes.toBytes("try"), new byte[1]));
            else tb.get(new Get(Bytes.toBytes(a[3])));
            log("TRY user=" + me + " " + op + " " + a[2] + " OK ms=" + (System.currentTimeMillis() - t0));
          } catch (Throwable e) {
            log("TRY user=" + me + " " + op + " " + a[2] + (denied(e) ? " DENIED" : " ERR") + " ms="
              + (System.currentTimeMillis() - t0) + " " + exc(e));
          }
        }
        break;
      }
      case "deny":
        deny(conf, me, a[1], Integer.parseInt(a[2]), Integer.parseInt(a[3]), a[4], Integer.parseInt(a[5]), new File(a[6]));
        break;
      default: throw new IllegalArgumentException(a[0]);
    }
    System.exit(0);
  }

  static void deny(Configuration conf, String me, String t, int threads, int n, String content, int seconds, File stop)
      throws Exception {
    byte[] v = new byte[MIB];
    if (!"zero".equals(content)) throw new IllegalArgumentException(content);
    long end = System.currentTimeMillis() + 1000L * seconds;
    AtomicLong sent = new AtomicLong(), den = new AtomicLong(), ok = new AtomicLong(), err = new AtomicLong();
    long t00 = System.currentTimeMillis();
    log("DENY start user=" + me + " table=" + t + " threads=" + threads + " n=" + n + " content=" + content + " seconds=" + seconds);
    List<Thread> ths = new ArrayList<>();
    for (int k = 0; k < threads; k++) {
      final int tid = k;
      Thread th = new Thread(() -> {
        try (Connection c = ConnectionFactory.createConnection(conf); Table tb = c.getTable(TableName.valueOf(t))) {
          boolean first = true;
          for (int i = 0; System.currentTimeMillis() < end && !stop.exists(); i++) {
            Put p = new Put(Bytes.toBytes(String.format("d%02d-%07d", tid, i)));
            for (int j = 0; j < n; j++) p.addColumn(F, Bytes.toBytes("q" + j), v);
            long t0 = System.currentTimeMillis();
            sent.incrementAndGet();
            try {
              tb.put(p);
              ok.incrementAndGet();
              log("T" + tid + " PUT " + i + " OK start=" + t0 + " ms=" + (System.currentTimeMillis() - t0));
            } catch (Throwable e) {
              boolean d = denied(e);
              (d ? den : err).incrementAndGet();
              log("T" + tid + " PUT " + i + (d ? " DENIED" : " ERR") + " start=" + t0 + " ms=" + (System.currentTimeMillis() - t0)
                + ((first || !d) ? " " + exc(e) : ""));
              first = false;
            }
          }
        } catch (Throwable e) {
          log("T" + tid + " FATAL " + exc(e));
        }
      });
      th.start();
      ths.add(th);
    }
    while (true) {
      boolean alive = false;
      for (Thread th : ths) alive |= th.isAlive();
      if (!alive) break;
      Thread.sleep(10000);
      log("PROGRESS sent=" + sent.get() + " denied=" + den.get() + " ok=" + ok.get() + " err=" + err.get());
    }
    log("DONE sent=" + sent.get() + " denied=" + den.get() + " ok=" + ok.get() + " err=" + err.get() + " s="
      + (System.currentTimeMillis() - t00) / 1000.0);
  }
}
