// U12 occupier AM (case file §2.5): registers with the RM, requests no container, heartbeats every 1 s until killed,
// logging each heartbeat's latency (epoch_ms hb OK|ERR latency_ms). Uses the synchronous AMRMClient so that the
// latency of each allocate() call can be timed (implementation note; same protocol as AMRMClientAsync).
import org.apache.hadoop.yarn.client.api.AMRMClient;
import org.apache.hadoop.yarn.client.api.AMRMClient.ContainerRequest;
import org.apache.hadoop.yarn.conf.YarnConfiguration;

public class OccupierAM {
  public static void main(String[] a) throws Exception {
    AMRMClient<ContainerRequest> c = AMRMClient.createAMRMClient();
    c.init(new YarnConfiguration());
    c.start();
    c.registerApplicationMaster("", 0, "");
    System.out.println(System.currentTimeMillis() + " registered");
    while (true) {
      long t0 = System.currentTimeMillis();
      String out;
      try { c.allocate(0.1f); out = "hb OK " + (System.currentTimeMillis() - t0); }
      catch (Throwable t) { out = "hb ERR " + (System.currentTimeMillis() - t0) + " " + t.getClass().getSimpleName(); }
      System.out.println(t0 + " " + out);
      System.out.flush();
      long s = 1000 - (System.currentTimeMillis() - t0);
      if (s > 0) Thread.sleep(s);
    }
  }
}
