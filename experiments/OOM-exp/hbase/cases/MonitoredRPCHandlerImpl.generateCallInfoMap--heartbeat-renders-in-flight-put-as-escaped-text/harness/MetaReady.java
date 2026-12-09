// (copied from hbase:B2 harness) readiness: hbase:meta assigned = Admin.listTableNames() succeeds (design §2.5). Retries up to arg0 seconds.
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;

public class MetaReady {
  public static void main(String[] a) throws Exception {
    long end = System.currentTimeMillis() + 1000L * Integer.parseInt(a[0]);
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 2);
    while (System.currentTimeMillis() < end) {
      try (Connection c = ConnectionFactory.createConnection(conf); Admin ad = c.getAdmin()) {
        int n = ad.listTableNames().length;
        System.out.println("META_READY tables=" + n + " epoch=" + System.currentTimeMillis());
        System.exit(0);
      } catch (Throwable t) {
        System.out.println("not ready: " + String.valueOf(t).replace('\n', ' '));
        Thread.sleep(2000);
      }
    }
    System.exit(1);
  }
}
