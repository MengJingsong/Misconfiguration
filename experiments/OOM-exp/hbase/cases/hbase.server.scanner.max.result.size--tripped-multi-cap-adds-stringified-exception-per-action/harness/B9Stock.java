// B9 stock attacker (design §2.5, S arms): the STOCK 2.6.7 client (shaded), default client configuration, run as
// HADOOP_USER_NAME=mallory. Builds List<Get> of N x new Get("r") on table b9 and calls table.get(list) ONCE in one thread
// (HTable.get(List) -> batch -> AsyncProcess.submitAll: one MultiAction / one RPC per server; refused actions are resent
// by the client at once). Logs the start, a heartbeat every 5 s (own heap used), and the return or exception with its
// time. The harness kills it at the end of the run window. Usage: java -Xmx8g -cp ... B9Stock --n 2500000
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class B9Stock {
  static final long T0 = System.currentTimeMillis();
  static synchronized void log(String s) {
    System.out.println(String.format("%d +%.3f %s", System.currentTimeMillis(), (System.currentTimeMillis() - T0) / 1000.0, s));
    System.out.flush();
  }
  public static void main(String[] a) throws Exception {
    int n = 2500000;
    for (int i = 0; i < a.length; i += 2) {
      if (a[i].equals("--n")) n = Integer.parseInt(a[i + 1]); else throw new IllegalArgumentException(a[i]);
    }
    Configuration conf = HBaseConfiguration.create();
    log("start n=" + n + " user=" + org.apache.hadoop.hbase.security.User.getCurrent().getShortName()
      + " hbase.rpc.timeout=" + conf.get("hbase.rpc.timeout") + " retries=" + conf.get("hbase.client.retries.number")
      + " operation.timeout=" + conf.get("hbase.client.operation.timeout"));
    Connection c = ConnectionFactory.createConnection(conf);
    Table t = c.getTable(TableName.valueOf("b9"));
    // warm the region location so the batch goes straight to the RS
    try (RegionLocator rl = c.getRegionLocator(TableName.valueOf("b9"))) {
      log("region " + rl.getRegionLocation(Bytes.toBytes("r"), true));
    }
    List<Get> gets = new ArrayList<>(n);
    for (int i = 0; i < n; i++) gets.add(new Get(Bytes.toBytes("r")));
    Thread hb = new Thread(() -> {
      Runtime rt = Runtime.getRuntime();
      while (true) {
        try { Thread.sleep(5000); } catch (InterruptedException e) { return; }
        log("heartbeat clientHeapUsedMiB=" + (rt.totalMemory() - rt.freeMemory()) / 1048576);
      }
    }, "heartbeat");
    hb.setDaemon(true);
    hb.start();
    log("calling table.get(list of " + n + " Gets)");
    long t1 = System.currentTimeMillis();
    try {
      Result[] rs = t.get(gets);
      long ok = 0, cells = 0;
      for (Result r : rs) if (r != null && !r.isEmpty()) { ok++; cells += r.size(); }
      log("RETURNED after " + (System.currentTimeMillis() - t1) / 1000.0 + " s: results=" + rs.length + " nonEmpty=" + ok + " cells=" + cells);
    } catch (Throwable e) {
      String m = String.valueOf(e).replace('\n', ' ');
      log("EXCEPTION after " + (System.currentTimeMillis() - t1) / 1000.0 + " s: " + (m.length() > 600 ? m.substring(0, 600) : m));
    }
    System.exit(0);
  }
}
