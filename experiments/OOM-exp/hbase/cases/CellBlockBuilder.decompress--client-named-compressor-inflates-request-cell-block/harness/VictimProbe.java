// OOM-exp hbase:B3 stage 2 harness: another user's stock client (design §2.5 "Victim probe").
// Run with HADOOP_USER_NAME=victim. Instrument settings of this client only (not server constraints):
// hbase.rpc.timeout=5000, hbase.client.operation.timeout=10000, hbase.client.retries.number=2.
// Usage: VictimProbe <log> <stopFile> [maxSeconds]
// Creates table 'victim' (family f) if absent; every 1 s a put of one 100-byte cell and a get of it.
// Logs: epoch_ms op latency_ms outcome [detail]; "READY" after the first OK put+get.
import java.io.*;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class VictimProbe {
  static PrintWriter log;

  static synchronized void L(String s) {
    log.println(System.currentTimeMillis() + " " + s);
    log.flush();
  }

  static String classify(Throwable t) {
    StringBuilder chain = new StringBuilder();
    boolean timeout = false, refused = false;
    for (Throwable c = t; c != null && chain.length() < 400; c = c.getCause()) {
      String n = c.getClass().getSimpleName();
      chain.append(n).append('>');
      String m = String.valueOf(c.getMessage());
      if (n.contains("Timeout") || m.contains("timeout") || m.contains("Timeout")) timeout = true;
      if (n.contains("ConnectException") || m.contains("Connection refused")) refused = true;
      if (c.getCause() == c) break;
    }
    String cls = refused ? "REFUSED" : timeout ? "TIMEOUT" : "OTHER";
    return cls + " " + chain;
  }

  public static void main(String[] a) throws Exception {
    log = new PrintWriter(new FileWriter(a[0], true));
    File stop = new File(a[1]);
    long maxMs = (a.length > 2 ? Long.parseLong(a[2]) : 3600) * 1000L;
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.rpc.timeout", 5000);
    conf.setInt("hbase.client.operation.timeout", 10000);
    conf.setInt("hbase.client.retries.number", 2);
    TableName tn = TableName.valueOf("victim");
    byte[] fam = Bytes.toBytes("f"), q = Bytes.toBytes("q");
    byte[] val = new byte[100];
    Arrays.fill(val, (byte) 'v');
    long start = System.currentTimeMillis();
    L("START user=" + System.getenv("HADOOP_USER_NAME"));
    Connection conn = ConnectionFactory.createConnection(conf);
    // create table (retry until it exists, up to 180 s)
    while (System.currentTimeMillis() - start < 180000) {
      try (Admin admin = conn.getAdmin()) {
        if (!admin.tableExists(tn)) {
          admin.createTable(TableDescriptorBuilder.newBuilder(tn)
            .setColumnFamily(ColumnFamilyDescriptorBuilder.of(fam)).build());
          L("CREATED victim");
        }
        break;
      } catch (Exception e) {
        L("CREATE-FAIL " + classify(e));
        Thread.sleep(2000);
      }
    }
    boolean ready = false;
    long i = 0;
    Table t = conn.getTable(tn);
    while (!stop.exists() && System.currentTimeMillis() - start < maxMs) {
      long t0 = System.currentTimeMillis();
      byte[] row = Bytes.toBytes("r" + (i++ % 1000));
      String pr, gr;
      boolean okBoth = true;
      try {
        t.put(new Put(row).addColumn(fam, q, val));
        pr = "OK";
      } catch (Exception e) { pr = classify(e); okBoth = false; }
      long t1 = System.currentTimeMillis();
      L("put " + (t1 - t0) + " " + pr);
      try {
        Result res = t.get(new Get(row));
        gr = (res.getValue(fam, q) != null && res.getValue(fam, q).length == 100) ? "OK" : "OTHER empty";
        if (!gr.equals("OK")) okBoth = false;
      } catch (Exception e) { gr = classify(e); okBoth = false; }
      long t2 = System.currentTimeMillis();
      L("get " + (t2 - t1) + " " + gr);
      if (okBoth && !ready) { ready = true; L("READY"); }
      long sl = 1000 - (System.currentTimeMillis() - t0);
      if (sl > 0) Thread.sleep(sl);
    }
    L("STOP");
    try { t.close(); conn.close(); } catch (Exception e) { }
    log.close();
    System.exit(0);
  }
}
