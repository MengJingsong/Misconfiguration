// U5 stage 2 control client (ruling 1), run with HADOOP_USER_NAME=victim. Stock client; probe-only client settings
// hbase.rpc.timeout=5000, hbase.client.operation.timeout=10000, hbase.client.retries.number=2.
//   warm: one long-lived Connection, Get oc181v/v-0 every 200 ms.
//   cold: every 10 s a new Connection (new channel), one Get, close (bounded by a 30 s join; a hung attempt is logged
//         as HUNG and abandoned).
// Log line: <epoch ms> <warm|cold> <latency ms> <OK|exception class>[ detail]. Runs until killed or <stop-file> exists.
import java.io.*;
import java.util.concurrent.atomic.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class ControlProbe {
  static PrintStream OUT = System.out;
  static synchronized void log(String s) { OUT.println(s); OUT.flush(); }
  static Configuration conf() {
    Configuration c = HBaseConfiguration.create();
    c.setInt("hbase.rpc.timeout", 5000);
    c.setInt("hbase.client.operation.timeout", 10000);
    c.setInt("hbase.client.retries.number", 2);
    return c;
  }
  static String cls(Throwable t) {
    Throwable r = t; while (r.getCause() != null && r.getCause() != r) r = r.getCause();
    String m = String.valueOf(r.getMessage()).replace('\n', ' ');
    if (m.length() > 160) m = m.substring(0, 160);
    return t.getClass().getSimpleName() + " root=" + r.getClass().getSimpleName() + ":" + m;
  }
  public static void main(String[] a) throws Exception {
    final String stop = a.length > 0 ? a[0] : "/nonexistent";
    final byte[] row = Bytes.toBytes("v-0");
    final TableName tn = TableName.valueOf("oc181v");
    Thread warm = new Thread(() -> {
      Connection c = null;
      try { c = ConnectionFactory.createConnection(conf()); } catch (Exception e) { log(System.currentTimeMillis() + " warm 0 " + cls(e)); }
      long next = System.currentTimeMillis();
      while (!new File(stop).exists()) {
        long t = System.currentTimeMillis();
        try (Table tb = c.getTable(tn)) {
          Result r = tb.get(new Get(row));
          log(t + " warm " + (System.currentTimeMillis() - t) + (r.size() == 1 ? " OK" : " EMPTY"));
        } catch (Throwable e) { log(t + " warm " + (System.currentTimeMillis() - t) + " " + cls(e)); }
        next += 200; long sl = next - System.currentTimeMillis();
        if (sl > 0) { try { Thread.sleep(sl); } catch (InterruptedException ie) { return; } } else next = System.currentTimeMillis();
      }
    }, "warm");
    warm.setDaemon(true); warm.start();
    long next = System.currentTimeMillis();
    while (!new File(stop).exists()) {
      final long t = System.currentTimeMillis();
      final AtomicBoolean done = new AtomicBoolean(false);
      Thread ct = new Thread(() -> {
        try (Connection c = ConnectionFactory.createConnection(conf()); Table tb = c.getTable(tn)) {
          Result r = tb.get(new Get(row));
          log(t + " cold " + (System.currentTimeMillis() - t) + (r.size() == 1 ? " OK" : " EMPTY"));
        } catch (Throwable e) { log(t + " cold " + (System.currentTimeMillis() - t) + " " + cls(e)); }
        done.set(true);
      }, "cold");
      ct.setDaemon(true); ct.start(); ct.join(30000);
      if (!done.get()) log(t + " cold " + (System.currentTimeMillis() - t) + " HUNG");
      next += 10000; long sl = next - System.currentTimeMillis();
      if (sl > 0) Thread.sleep(sl); else next = System.currentTimeMillis();
    }
    System.exit(0);
  }
}
