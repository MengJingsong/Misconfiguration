// B3a of the case file, unchanged (order 58, stage 4).
import org.apache.hadoop.yarn.api.records.FinalApplicationStatus;
import org.apache.hadoop.yarn.client.api.AMRMClient;
import org.apache.hadoop.yarn.conf.YarnConfiguration;
public class BigDiagAM {
  public static void main(String[] a) throws Exception {
    int n = Integer.parseInt(a[0]);
    StringBuilder sb = new StringBuilder(n);
    for (int i = 0; i < n - 8 && i >= 0; i++) sb.append((char) ('a' + i % 26));
    if (n >= 8) sb.append("TAIL-END");
    AMRMClient<AMRMClient.ContainerRequest> c = AMRMClient.createAMRMClient();
    c.init(new YarnConfiguration()); c.start();
    c.registerApplicationMaster("", 0, "");
    c.unregisterApplicationMaster(FinalApplicationStatus.SUCCEEDED, sb.toString(), null);
    c.stop();
  }
}
