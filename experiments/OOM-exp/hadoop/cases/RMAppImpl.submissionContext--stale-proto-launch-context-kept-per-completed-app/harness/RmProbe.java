// U33 victim probe (U12's; U33 case file §2.5): one long-lived YarnClient (HADOOP_USER_NAME=victim); every 1 s
// getYarnClusterMetrics() and getApplicationReport(occupier); one line per call: epoch_ms call OK|ERR latency_ms [detail]
// Usage: RmProbe <file holding the occupier application id> | -   ('-': no occupier, cluster metrics only: U33 A-FIN)
import java.nio.file.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.yarn.api.records.ApplicationId;
import org.apache.hadoop.yarn.client.api.YarnClient;
import org.apache.hadoop.yarn.conf.YarnConfiguration;

public class RmProbe {
  public static void main(String[] a) throws Exception {
    Configuration conf = new YarnConfiguration();
    conf.setLong("yarn.resourcemanager.connect.max-wait.ms", 10000);
    conf.setLong("yarn.resourcemanager.connect.retry-interval.ms", 1000);
    YarnClient yc = YarnClient.createYarnClient();
    yc.init(conf);
    yc.start();
    ApplicationId occ = a[0].equals("-") ? null
        : ApplicationId.fromString(new String(Files.readAllBytes(Paths.get(a[0]))).trim());
    while (true) {
      long t0 = System.currentTimeMillis();
      String out;
      try {
        int nm = yc.getYarnClusterMetrics().getNumNodeManagers();
        out = "metrics OK " + (System.currentTimeMillis() - t0) + " nms=" + nm;
      } catch (Throwable t) {
        out = "metrics ERR " + (System.currentTimeMillis() - t0) + " " + t.getClass().getSimpleName();
      }
      System.out.println(t0 + " " + out);
      long t1 = System.currentTimeMillis();
      if (occ != null) {
      try {
        String s = yc.getApplicationReport(occ).getYarnApplicationState().toString();
        out = "report OK " + (System.currentTimeMillis() - t1) + " occ=" + s;
      } catch (Throwable t) {
        out = "report ERR " + (System.currentTimeMillis() - t1) + " " + t.getClass().getSimpleName();
      }
      System.out.println(t1 + " " + out);
      }
      System.out.flush();
      long sleep = 1000 - (System.currentTimeMillis() - t0);
      if (sleep > 0) Thread.sleep(sleep);
    }
  }
}
