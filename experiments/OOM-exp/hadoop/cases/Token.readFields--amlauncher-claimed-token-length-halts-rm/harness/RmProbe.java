// U3 victim probe (case file §2.5): one long-lived YarnClient (run as HADOOP_USER_NAME=victim); every 1 s
// getYarnClusterMetrics() and getApplications(); one line per call: epoch_ms call OK|ERR latency_ms [detail]
import org.apache.hadoop.conf.Configuration;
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
      try {
        int n = yc.getApplications().size();
        out = "apps OK " + (System.currentTimeMillis() - t1) + " n=" + n;
      } catch (Throwable t) {
        out = "apps ERR " + (System.currentTimeMillis() - t1) + " " + t.getClass().getSimpleName();
      }
      System.out.println(t1 + " " + out);
      System.out.flush();
      long sleep = 1000 - (System.currentTimeMillis() - t0);
      if (sleep > 0) Thread.sleep(sleep);
    }
  }
}
