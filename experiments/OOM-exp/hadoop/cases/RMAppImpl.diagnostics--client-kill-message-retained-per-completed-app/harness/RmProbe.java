// U11 victim probe (case file §2.5; run as HADOOP_USER_NAME=victim): one long-lived YarnClient; every 1 s
// getYarnClusterMetrics() and an HTTP GET of /ws/v1/cluster/info; every 10 s submit one unmanaged app and kill it
// without a message. Never lists applications. One line per call: epoch_ms call OK|ERR latency_ms [detail]
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Collections;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.yarn.api.records.*;
import org.apache.hadoop.yarn.client.api.YarnClient;
import org.apache.hadoop.yarn.client.api.YarnClientApplication;
import org.apache.hadoop.yarn.conf.YarnConfiguration;

public class RmProbe {
  public static void main(String[] a) throws Exception {
    Configuration conf = new YarnConfiguration();
    conf.setLong("yarn.resourcemanager.connect.max-wait.ms", 10000);
    conf.setLong("yarn.resourcemanager.connect.retry-interval.ms", 1000);
    String web = "http://" + conf.get("yarn.resourcemanager.webapp.address");
    YarnClient yc = YarnClient.createYarnClient();
    yc.init(conf); yc.start();
    long n = 0;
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
        HttpURLConnection h = (HttpURLConnection) new URL(web + "/ws/v1/cluster/info").openConnection();
        h.setConnectTimeout(10000); h.setReadTimeout(10000);
        int code = h.getResponseCode();
        try (InputStream in = code < 400 ? h.getInputStream() : h.getErrorStream()) { if (in != null) while (in.read() >= 0) {} }
        out = "info " + (code == 200 ? "OK " : "ERR ") + (System.currentTimeMillis() - t1) + " http=" + code;
      } catch (Throwable t) {
        out = "info ERR " + (System.currentTimeMillis() - t1) + " " + t.getClass().getSimpleName();
      }
      System.out.println(t1 + " " + out);
      if (n % 10 == 0) {
        long t2 = System.currentTimeMillis();
        try {
          YarnClientApplication app = yc.createApplication();
          ApplicationSubmissionContext ctx = app.getApplicationSubmissionContext();
          ctx.setApplicationName("u11-victim-" + n); ctx.setQueue("default"); ctx.setUnmanagedAM(true);
          ctx.setAMContainerSpec(ContainerLaunchContext.newInstance(Collections.<String, LocalResource>emptyMap(),
              Collections.<String, String>emptyMap(), Collections.<String>emptyList(), null, null, null));
          ctx.setResource(Resource.newInstance(1024, 1));
          yc.submitApplication(ctx);
          yc.killApplication(ctx.getApplicationId());
          out = "submitkill OK " + (System.currentTimeMillis() - t2) + " " + ctx.getApplicationId();
        } catch (Throwable t) {
          out = "submitkill ERR " + (System.currentTimeMillis() - t2) + " " + t.getClass().getSimpleName();
        }
        System.out.println(t2 + " " + out);
      }
      System.out.flush();
      n++;
      long sleep = 1000 - (System.currentTimeMillis() - t0);
      if (sleep > 0) Thread.sleep(sleep);
    }
  }
}
