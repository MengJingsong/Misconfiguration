// OOM-exp hbase:S8 stage-2 harness (design §2.5): the other user. As user victim, one Get of a random row of table
// victim every 200 ms (operation timeout 5 s); logs "OK|FAIL <t> <latency ms> [exception]" until <stopfile> exists.
import java.io.File;
import java.util.Random;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.Table;
import org.apache.hadoop.hbase.util.Bytes;

public class S8Victim {
  public static void main(String[] a) throws Exception {
    File stop = new File(a[0]);
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.operation.timeout", 5000);
    Random rnd = new Random(8);
    try (Connection c = ConnectionFactory.createConnection(conf);
      Table t = c.getTable(TableName.valueOf("victim"))) {
      while (!stop.exists()) {
        long t0 = System.currentTimeMillis();
        String row = String.format("v%03d", rnd.nextInt(100));
        try {
          Result r = t.get(new Get(Bytes.toBytes(row)));
          long lat = System.currentTimeMillis() - t0;
          if (r.isEmpty()) System.out.println("FAIL " + t0 + " " + lat + " empty-result " + row);
          else System.out.println("OK " + t0 + " " + lat);
        } catch (Exception e) {
          System.out.println("FAIL " + t0 + " " + (System.currentTimeMillis() - t0) + " "
            + e.getClass().getSimpleName());
        }
        System.out.flush();
        long sl = 200 - (System.currentTimeMillis() - t0);
        if (sl > 0) Thread.sleep(sl);
      }
    }
    System.exit(0);
  }
}
