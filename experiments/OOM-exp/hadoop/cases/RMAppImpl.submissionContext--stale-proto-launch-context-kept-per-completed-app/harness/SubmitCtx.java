// U33 driver (U12's SubmitCtx, adapted; U33 case file §2.5). One YarnClient; per application: createApplication(), an ApplicationSubmissionContext
// whose AM ContainerLaunchContext carries the chosen payload, submitApplication() (returns at ACCEPTED), optional kill.
// Modes / options:
//   --payload lr|env|small   LR16: minimal local-resource entries up to --kb KiB of CLC; ENV16: env entries (keys carry
//                            the app sequence); small: commands ["sleep 1"] only
//   --kb N (16384)  --count N  --seq-start N (1)  --arm NAME  --am-mb N (1024)  --kill  --flag <file>
//   --hook "<bash cmd>" --hook-every N   run after every N-th accepted application (env SEQ set)
//   --occupier --am-cmd "<cmd>" --out <file>   submit one occupier app (AM = the given command), wait RUNNING
//   --kill-pending <name-substring>            kill every ACCEPTED/RUNNING app whose name contains it; wait KILLED
//   --unmanaged-finish   (U33 A-FIN) per application: submit as an unmanaged AM, wait for the attempt LAUNCHED,
//                        getAMRMToken, register + finishApplicationMaster(SUCCEEDED, "", "") as the attempt's UGI,
//                        wait FINISHED (U11's UnregFlood flow)
// Output: one line per event, epoch ms first.
import java.io.File;
import java.nio.file.Files;
import java.security.PrivilegedExceptionAction;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.security.UserGroupInformation;
import org.apache.hadoop.security.token.Token;
import org.apache.hadoop.yarn.client.api.AMRMClient;
import org.apache.hadoop.yarn.security.AMRMTokenIdentifier;
import org.apache.hadoop.yarn.api.records.*;
import org.apache.hadoop.yarn.api.records.impl.pb.ContainerLaunchContextPBImpl;
import org.apache.hadoop.yarn.client.api.YarnClient;
import org.apache.hadoop.yarn.client.api.YarnClientApplication;
import org.apache.hadoop.yarn.conf.YarnConfiguration;
import org.apache.hadoop.yarn.proto.YarnProtos;

public class SubmitCtx {
  static void p(String s) { System.out.println(System.currentTimeMillis() + " " + s); System.out.flush(); }

  static final String B36 = "0123456789abcdefghijklmnopqrstuvwxyz";
  static String b36(long v, int w) {
    char[] c = new char[w];
    for (int i = w - 1; i >= 0; i--) { c[i] = B36.charAt((int) (v % 36)); v /= 36; }
    return new String(c);
  }

  static YarnProtos.ContainerLaunchContextProto build(String payload, long targetBytes, int seq) {
    YarnProtos.ContainerLaunchContextProto.Builder b = YarnProtos.ContainerLaunchContextProto.newBuilder();
    b.addCommand("sleep 1");
    int cmdBytes = b.build().getSerializedSize();
    if (payload.equals("lr")) {
      long n = (targetBytes - cmdBytes) / 24;  // 24 wire bytes per minimal entry (§2.4)
      for (long i = 0; i < n; i++) {
        String s = b36(i, 4);
        b.addLocalResources(YarnProtos.StringLocalResourceMapProto.newBuilder().setKey("r" + s)
            .setValue(YarnProtos.LocalResourceProto.newBuilder()
                .setResource(YarnProtos.URLProto.newBuilder().setFile("/" + s))
                .setType(YarnProtos.LocalResourceTypeProto.FILE)
                .setVisibility(YarnProtos.LocalResourceVisibilityProto.APPLICATION)));
      }
    } else if (payload.equals("env")) {
      long n = (targetBytes - cmdBytes) / 17;  // 17 wire bytes per env entry (§2.4)
      String pre = "e" + b36(seq % 1296, 2);
      for (long i = 0; i < n; i++) {
        String s = b36(i, 4);
        b.addEnvironment(YarnProtos.StringStringMapProto.newBuilder().setKey(pre + s).setValue(s));
      }
    }
    return b.build();
  }

  static boolean isOom(Throwable t) {
    for (Throwable c = t; c != null; c = c.getCause()) if (String.valueOf(c).contains("OutOfMemoryError")) return true;
    return false;
  }

  static boolean rmReachable(YarnClient yc) {
    try { yc.getYarnClusterMetrics(); return true; } catch (Throwable t) { return false; }
  }

  static YarnApplicationState waitState(YarnClient yc, ApplicationId id, EnumSet<YarnApplicationState> want, long ms)
      throws Exception {
    long t0 = System.currentTimeMillis();
    YarnApplicationState s = null;
    while (System.currentTimeMillis() - t0 < ms) {
      s = yc.getApplicationReport(id).getYarnApplicationState();
      if (want.contains(s)) return s;
      Thread.sleep(200);
    }
    return s;
  }

  public static void main(String[] a) throws Exception {
    Map<String, String> o = new HashMap<>();
    Set<String> flags = new HashSet<>();
    for (int i = 0; i < a.length; i++) {
      String k = a[i].substring(2);
      if (Arrays.asList("kill", "occupier", "unmanaged-finish").contains(k)) flags.add(k); else o.put(k, a[++i]);
    }
    String payload = o.getOrDefault("payload", "lr");
    long kb = Long.parseLong(o.getOrDefault("kb", "16384"));
    int count = Integer.parseInt(o.getOrDefault("count", "100000"));
    int seq0 = Integer.parseInt(o.getOrDefault("seq-start", "1"));
    int amMb = Integer.parseInt(o.getOrDefault("am-mb", "1024"));
    String arm = o.getOrDefault("arm", "x");
    String flag = o.get("flag");
    String hook = o.get("hook");
    int hookEvery = Integer.parseInt(o.getOrDefault("hook-every", "1"));

    Configuration conf = new YarnConfiguration();
    conf.setLong("yarn.resourcemanager.connect.max-wait.ms", 10000);
    conf.setLong("yarn.resourcemanager.connect.retry-interval.ms", 1000);
    conf.setLong("yarn.client.application-client-protocol.poll-timeout-ms", 120000);
    YarnClient yc = YarnClient.createYarnClient();
    yc.init(conf);
    yc.start();

    if (o.containsKey("kill-pending")) {
      String sub = o.get("kill-pending");
      List<ApplicationId> ids = new ArrayList<>();
      for (ApplicationReport r : yc.getApplications(EnumSet.of(YarnApplicationState.ACCEPTED,
          YarnApplicationState.RUNNING, YarnApplicationState.SUBMITTED)))
        if (r.getName().contains(sub)) ids.add(r.getApplicationId());
      for (ApplicationId id : ids) {
        long t0 = System.currentTimeMillis();
        yc.killApplication(id);
        YarnApplicationState s = waitState(yc, id, EnumSet.of(YarnApplicationState.KILLED), 60000);
        p("kill app=" + id + " state=" + s + " ms=" + (System.currentTimeMillis() - t0));
      }
      p("kill-pending done n=" + ids.size());
      yc.stop();
      return;
    }

    if (flags.contains("occupier")) {
      YarnClientApplication app = yc.createApplication();
      ApplicationSubmissionContext ctx = app.getApplicationSubmissionContext();
      ctx.setApplicationName("u33-occupier");
      ctx.setQueue("default");
      ctx.setResource(Resource.newInstance(1024, 1));
      ctx.setAMContainerSpec(ContainerLaunchContext.newInstance(null, null,
          Collections.singletonList(o.get("am-cmd")), null, null, null));
      ApplicationId id = ctx.getApplicationId();
      yc.submitApplication(ctx);
      YarnApplicationState s = waitState(yc, id, EnumSet.of(YarnApplicationState.RUNNING,
          YarnApplicationState.FAILED, YarnApplicationState.KILLED, YarnApplicationState.FINISHED), 120000);
      p("occupier app=" + id + " state=" + s);
      Files.write(new File(o.get("out")).toPath(), (id + "\n").getBytes());
      yc.stop();
      System.exit(s == YarnApplicationState.RUNNING ? 0 : 1);
    }

    YarnProtos.ContainerLaunchContextProto proto = null;
    if (!payload.equals("env")) {
      long t0 = System.currentTimeMillis();
      proto = build(payload, kb * 1024, 0);
      p("built payload=" + payload + " clc_bytes=" + proto.getSerializedSize() + " lr=" + proto.getLocalResourcesCount()
          + " env=" + proto.getEnvironmentCount() + " ms=" + (System.currentTimeMillis() - t0));
    }
    int accepted = 0;
    String end = "count";
    for (int seq = seq0; seq < seq0 + count; seq++) {
      if (flag != null && new File(flag).exists()) { end = "flag"; p("ENDPOINT flag before seq=" + seq); break; }
      YarnProtos.ContainerLaunchContextProto pr = proto;
      if (payload.equals("env")) {
        long tb = System.currentTimeMillis();
        pr = build(payload, kb * 1024, seq);
        p("built payload=env seq=" + seq + " clc_bytes=" + pr.getSerializedSize() + " env=" + pr.getEnvironmentCount()
            + " ms=" + (System.currentTimeMillis() - tb));
      }
      ApplicationId id = null;
      long ts = System.currentTimeMillis();
      try {
        YarnClientApplication app = yc.createApplication();
        ApplicationSubmissionContext ctx = app.getApplicationSubmissionContext();
        id = ctx.getApplicationId();
        ctx.setApplicationName("u33-" + arm + "-" + payload + "-" + seq);
        if (flags.contains("unmanaged-finish")) ctx.setUnmanagedAM(true);
        ctx.setQueue("default");
        ctx.setResource(Resource.newInstance(amMb, 1));
        ctx.setAMContainerSpec(new ContainerLaunchContextPBImpl(pr));
        ts = System.currentTimeMillis();
        yc.submitApplication(ctx);
        long te = System.currentTimeMillis();
        accepted++;
        String extra = "";
        if (flags.contains("kill")) {
          long tk = System.currentTimeMillis();
          yc.killApplication(id);
          YarnApplicationState s = waitState(yc, id, EnumSet.of(YarnApplicationState.KILLED), 60000);
          extra = " killed=" + s + " kill_ms=" + (System.currentTimeMillis() - tk);
        }
        if (flags.contains("unmanaged-finish")) {
          long tf = System.currentTimeMillis();
          ApplicationAttemptId att = null;
          while (true) {
            ApplicationReport r = yc.getApplicationReport(id);
            att = r.getCurrentApplicationAttemptId();
            if (att != null && yc.getApplicationAttemptReport(att).getYarnApplicationAttemptState()
                == YarnApplicationAttemptState.LAUNCHED) break;
            if (System.currentTimeMillis() - tf > 60000) throw new RuntimeException("attempt not LAUNCHED in 60 s");
            Thread.sleep(100);
          }
          long tl = System.currentTimeMillis();
          Token<AMRMTokenIdentifier> tok = yc.getAMRMToken(id);
          UserGroupInformation ugi = UserGroupInformation.createRemoteUser(att.toString());
          ugi.addToken(tok);
          final Configuration fconf = conf;
          ugi.doAs(new PrivilegedExceptionAction<Void>() {
            public Void run() throws Exception {
              AMRMClient<AMRMClient.ContainerRequest> c = AMRMClient.createAMRMClient();
              c.init(fconf); c.start();
              c.registerApplicationMaster("", 0, "");
              c.unregisterApplicationMaster(FinalApplicationStatus.SUCCEEDED, "", "");
              c.stop();
              return null;
            }
          });
          YarnApplicationState s = waitState(yc, id, EnumSet.of(YarnApplicationState.FINISHED,
              YarnApplicationState.FAILED, YarnApplicationState.KILLED), 60000);
          extra = " finished=" + s + " launched_ms=" + (tl - tf) + " fin_ms=" + (System.currentTimeMillis() - tf);
        }
        p("seq=" + seq + " app=" + id + " clc_bytes=" + pr.getSerializedSize() + " t_start=" + ts + " t_end=" + te
            + " submit_ms=" + (te - ts) + " outcome=accepted accepted=" + accepted + extra);
        if (hook != null && accepted % hookEvery == 0) {
          long th = System.currentTimeMillis();
          ProcessBuilder pb = new ProcessBuilder("bash", "-c", hook);
          pb.environment().put("SEQ", String.valueOf(seq));
          pb.inheritIO();
          int rc = pb.start().waitFor();
          p("hook seq=" + seq + " rc=" + rc + " ms=" + (System.currentTimeMillis() - th));
        }
      } catch (Throwable t) {
        long te = System.currentTimeMillis();
        String msg = String.valueOf(t).replace('\n', ' ');
        if (msg.length() > 400) msg = msg.substring(0, 400);
        p("seq=" + seq + " app=" + id + " clc_bytes=" + pr.getSerializedSize() + " t_start=" + ts + " t_end=" + te
            + " submit_ms=" + (te - ts) + " outcome=ERR " + msg);
        if (isOom(t)) { end = "oom"; p("ENDPOINT oom seq=" + seq + " accepted_before=" + accepted); break; }
        Thread.sleep(3000);
        if (flag != null && new File(flag).exists()) { end = "flag"; p("ENDPOINT flag after seq=" + seq); break; }
        boolean up = false;
        long tu = System.currentTimeMillis();
        while (System.currentTimeMillis() - tu < 30000) { if (rmReachable(yc)) { up = true; break; } Thread.sleep(1000); }
        if (!up) { end = "unreachable"; p("ENDPOINT unreachable seq=" + seq + " accepted_before=" + accepted); break; }
      }
    }
    p("DONE end=" + end + " accepted=" + accepted);
    System.exit(0);
  }
}
