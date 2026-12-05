// Stage-4 cluster driver (B3c + A6, 2026-12-05) for order 59: kill absent applications so the RM logs one distinct
// RMAuditLogger WARN per call. Usage: java -cp "$(yarn classpath):." KillAbsent <from> <to>
import java.util.Map;
import java.util.TreeMap;
import org.apache.hadoop.yarn.api.records.ApplicationId;
import org.apache.hadoop.yarn.client.api.YarnClient;
import org.apache.hadoop.yarn.conf.YarnConfiguration;
import org.apache.hadoop.yarn.exceptions.ApplicationNotFoundException;

public class KillAbsent {
  public static void main(String[] args) throws Exception {
    int from = Integer.parseInt(args[0]);
    int to = Integer.parseInt(args[1]);
    YarnClient c = YarnClient.createYarnClient();
    c.init(new YarnConfiguration());
    c.start();
    long notFound = 0;
    long other = 0;
    long killed = 0;
    Map<String, Integer> otherByClass = new TreeMap<String, Integer>();
    long t0 = System.currentTimeMillis();
    for (int i = from; i <= to; i++) {
      try {
        c.killApplication(ApplicationId.newInstance(1, i));
        killed++;
      } catch (ApplicationNotFoundException e) {
        notFound++;
      } catch (Exception e) {
        other++;
        String k = e.getClass().getName();
        Integer v = otherByClass.get(k);
        otherByClass.put(k, v == null ? 1 : v + 1);
        if (other <= 3) {
          System.out.println("KA-OTHER " + i + " " + e);
        }
      }
      if ((i - from + 1) % 10000 == 0) {
        System.out.println("KA-PROGRESS " + i + " " + (System.currentTimeMillis() - t0) + " ms");
      }
    }
    System.out.println("KA-DONE from=" + from + " to=" + to + " notFound=" + notFound + " killed=" + killed
        + " other=" + other + " " + otherByClass + " ms=" + (System.currentTimeMillis() - t0));
    c.stop();
  }
}
