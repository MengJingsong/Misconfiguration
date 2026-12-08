// U11 A-UNREG driver (case file §2.5, OC-236 holders). Per application: submit an unmanaged AM, wait until the
// attempt is LAUNCHED, take the AMRM token (getAMRMToken, the owner's call for an unmanaged AM), register and
// unregister with an M-character diagnostics message (AMRMClient as the attempt's UGI; it repeats until
// unregistered), wait for state FINISHED (GET /ws/v1/cluster/apps/<id>/state). Stops like KillFlood.
// Args: --arm A --m M --kmax K [--start S] [--wallmin W] [--report]
import java.security.PrivilegedExceptionAction;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.security.UserGroupInformation;
import org.apache.hadoop.security.token.Token;
import org.apache.hadoop.yarn.api.records.*;
import org.apache.hadoop.yarn.client.api.AMRMClient;
import org.apache.hadoop.yarn.client.api.YarnClient;
import org.apache.hadoop.yarn.client.api.YarnClientApplication;
import org.apache.hadoop.yarn.conf.YarnConfiguration;
import org.apache.hadoop.yarn.security.AMRMTokenIdentifier;

public class UnregFlood {
  public static void main(String[] a) throws Exception {
    String arm = "x"; int m = 0, kmax = 1, start = 1; double wallMin = 30; boolean report = false;
    for (int i = 0; i < a.length; i++) {
      switch (a[i]) {
        case "--arm": arm = a[++i]; break;
        case "--m": m = Integer.parseInt(a[++i]); break;
        case "--kmax": kmax = Integer.parseInt(a[++i]); break;
        case "--start": start = Integer.parseInt(a[++i]); break;
        case "--wallmin": wallMin = Double.parseDouble(a[++i]); break;
        case "--report": report = true; break;
        default: throw new IllegalArgumentException(a[i]);
      }
    }
    final Configuration conf = new YarnConfiguration();
    conf.setLong("yarn.resourcemanager.connect.max-wait.ms", 10000);
    conf.setLong("yarn.resourcemanager.connect.retry-interval.ms", 1000);
    KillFlood.web = "http://" + conf.get("yarn.resourcemanager.webapp.address");
    YarnClient yc = YarnClient.createYarnClient();
    yc.init(conf); yc.start();
    System.out.println("# UnregFlood arm=" + arm + " m=" + m + " kmax=" + kmax + " user=" + System.getenv("HADOOP_USER_NAME"));
    System.out.println("# i app M submit_ms unreg_ret_ms finished_ms outcome rb_delta(8032 only)");
    long wall0 = System.currentTimeMillis(); int done = 0;
    for (int i = start; i < start + kmax; i++) {
      if (System.currentTimeMillis() - wall0 > wallMin * 60000) { System.out.println("STOP wall " + wallMin + " min"); break; }
      ApplicationId id = null; long t0 = System.currentTimeMillis(), t3 = 0;
      try {
        YarnClientApplication app = yc.createApplication();
        ApplicationSubmissionContext ctx = app.getApplicationSubmissionContext();
        id = ctx.getApplicationId();
        ctx.setApplicationName("u11-" + arm + "-" + i);
        ctx.setQueue("default");
        ctx.setUnmanagedAM(true);
        ctx.setAMContainerSpec(ContainerLaunchContext.newInstance(Collections.<String, LocalResource>emptyMap(),
            Collections.<String, String>emptyMap(), Collections.<String>emptyList(), null, null, null));
        ctx.setResource(Resource.newInstance(1024, 1));
        yc.submitApplication(ctx);
        ApplicationAttemptId att = null;
        long tw = System.currentTimeMillis();
        while (true) {
          ApplicationReport r = yc.getApplicationReport(id);
          att = r.getCurrentApplicationAttemptId();
          if (att != null && yc.getApplicationAttemptReport(att).getYarnApplicationAttemptState()
              == YarnApplicationAttemptState.LAUNCHED) break;
          if (System.currentTimeMillis() - tw > 30000) throw new RuntimeException("attempt not LAUNCHED in 30 s");
          Thread.sleep(100);
        }
        Token<AMRMTokenIdentifier> tok = yc.getAMRMToken(id);
        UserGroupInformation ugi = UserGroupInformation.createRemoteUser(att.toString());
        ugi.addToken(tok);
        final String msg = KillFlood.message(i, m);
        ugi.doAs(new PrivilegedExceptionAction<Void>() {
          public Void run() throws Exception {
            AMRMClient<AMRMClient.ContainerRequest> c = AMRMClient.createAMRMClient();
            c.init(conf); c.start();
            c.registerApplicationMaster("", 0, "");
            c.unregisterApplicationMaster(FinalApplicationStatus.SUCCEEDED, msg, null);
            c.stop();
            return null;
          }
        });
        t3 = System.currentTimeMillis();
      } catch (Throwable t) {
        String s = String.valueOf(t.getMessage());
        System.out.println("UNREGFAIL i=" + i + " app=" + id + " after_ms=" + (System.currentTimeMillis() - t0) + " "
            + t.getClass().getName() + ": " + s.substring(0, Math.min(400, s.length())).replace('\n', ' '));
        System.out.flush();
        break;
      }
      String st = KillFlood.waitState(id, "FINISHED", 30000);
      long t4 = System.currentTimeMillis();
      System.out.println(i + " " + id + " " + m + " " + t0 + " " + t3 + " " + t4 + " " + st);
      System.out.flush();
      if (st == null) { System.out.println("STOP rm unreachable 10 s"); break; }
      if (!"FINISHED".equals(st)) { System.out.println("STOP not FINISHED in 30 s: " + st); break; }
      done++;
      if (report) {
        ApplicationReport r = yc.getApplicationReport(id);
        ApplicationAttemptReport ar = yc.getApplicationAttemptReport(r.getCurrentApplicationAttemptId());
        String d = r.getDiagnostics(), da = ar.getDiagnostics();
        System.out.println("REPORT i=" + i + " app_diag_len=" + (d == null ? -1 : d.length()) + " attempt_diag_len="
            + (da == null ? -1 : da.length()) + " attempt_tail=" + (da == null ? "" : da.substring(Math.max(0, da.length() - 40))));
      }
    }
    System.out.println("DONE finished=" + done + " wall_ms=" + (System.currentTimeMillis() - wall0));
    System.out.flush();
    System.exit(0);
  }
}
