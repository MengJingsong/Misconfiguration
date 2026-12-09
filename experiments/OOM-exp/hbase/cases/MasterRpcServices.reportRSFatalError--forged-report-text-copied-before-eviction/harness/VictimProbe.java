// hbase:B2 victim probe (design §2.5; recorded only): another user (run with HADOOP_USER_NAME=victim), stock 2.6.7
// client, Admin.getClusterMetrics(LIVE_SERVERS) every 1 s with a 5 s operation timeout, until the file in arg 0 exists.
// One line per attempt: epoch ms, OK/ERR, latency ms, live servers or error. Probe-side client settings (measurement
// only, not server constraints): hbase.client.retries.number=1, hbase.rpc.timeout=5000,
// hbase.client.operation.timeout=5000.
import java.io.File;
import java.util.EnumSet;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.ClusterMetrics;
import org.apache.hadoop.hbase.ClusterMetrics.Option;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;

public class VictimProbe {
  public static void main(String[] a) throws Exception {
    File stop = new File(a[0]);
    Configuration conf = HBaseConfiguration.create();
    conf.setInt("hbase.client.retries.number", 1);
    conf.setInt("hbase.rpc.timeout", 5000);
    conf.setInt("hbase.client.operation.timeout", 5000);
    Connection c = ConnectionFactory.createConnection(conf);
    Admin admin = c.getAdmin();
    System.out.println(System.currentTimeMillis() + " probe start user="
      + org.apache.hadoop.hbase.security.User.getCurrent().getShortName());
    while (!stop.exists()) {
      long t0 = System.currentTimeMillis();
      try {
        ClusterMetrics cm = admin.getClusterMetrics(EnumSet.of(Option.LIVE_SERVERS));
        System.out.println(t0 + " OK " + (System.currentTimeMillis() - t0) + " live="
          + cm.getLiveServerMetrics().size());
      } catch (Throwable e) {
        String m = String.valueOf(e).replace('\n', ' ');
        System.out.println(t0 + " ERR " + (System.currentTimeMillis() - t0) + " "
          + (m.length() > 300 ? m.substring(0, 300) : m));
      }
      System.out.flush();
      long sl = 1000 - (System.currentTimeMillis() - t0);
      if (sl > 0) Thread.sleep(sl);
    }
    System.out.println(System.currentTimeMillis() + " probe stop");
    System.exit(0);
  }
}
