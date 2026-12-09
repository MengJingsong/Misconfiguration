// C7 victim probe (design §2.5 "C7Probe"; copied from hbase:B6 VictimProbe): another user (run with HADOOP_USER_NAME=victim), stock 2.6.7 client, one Get on
// table victim every 200 ms until the file given as arg 0 exists. Logs one line per Get: epoch ms, OK/ERR, latency ms,
// error. Probe-side client settings (measurement only, not server constraints): hbase.client.retries.number=1,
// hbase.rpc.timeout=3000, hbase.client.operation.timeout=5000, hbase.client.meta.operation.timeout=5000.
import java.io.File;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.*;
import org.apache.hadoop.hbase.client.*;
import org.apache.hadoop.hbase.util.Bytes;

public class C7Probe {
  public static void main(String[] a) throws Exception {
    File stop = new File(a[0]);
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 1);
    conf.setInt("hbase.rpc.timeout", 3000);
    conf.setInt("hbase.client.operation.timeout", 5000);
    conf.setInt("hbase.client.meta.operation.timeout", 5000);
    Connection c = ConnectionFactory.createConnection(conf);
    Table t = c.getTable(TableName.valueOf("victim"));
    System.out.println(System.currentTimeMillis() + " probe start user=" + org.apache.hadoop.hbase.security.User.getCurrent().getShortName());
    int i = 0;
    while (!stop.exists()) {
      long t0 = System.currentTimeMillis();
      try {
        Result r = t.get(new Get(Bytes.toBytes(String.format("v%03d", i++ % 100))));
        long dt = System.currentTimeMillis() - t0;
        System.out.println(t0 + " OK " + dt + (r.isEmpty() ? " EMPTY" : ""));
      } catch (Throwable e) {
        long dt = System.currentTimeMillis() - t0;
        String m = String.valueOf(e).replace('\n', ' ');
        System.out.println(t0 + " ERR " + dt + " " + (m.length() > 300 ? m.substring(0, 300) : m));
      }
      System.out.flush();
      long sl = 200 - (System.currentTimeMillis() - t0);
      if (sl > 0) Thread.sleep(sl);
    }
    System.out.println(System.currentTimeMillis() + " probe stop");
    System.exit(0);
  }
}
