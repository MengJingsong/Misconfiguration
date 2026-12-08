// U11 kill driver (case file §2.5). One long-lived YarnClient (run as HADOOP_USER_NAME=mallory). Per application i:
// submit (unmanaged AM unless --managed), build an M-character message, kill it with that message (RPC
// YarnClient.killApplication; --managed: the YarnClientImpl resend loop with a send counter; --rest: curl PUT .../state
// as dr.who), then wait for state KILLED with GET /ws/v1/cluster/apps/<id>/state (returns only the state; no
// diagnostics copy). Stops at the first failed call, KILLED not reached in 30 s, RM unreachable 10 s, k_max or wall time.
// Args: --arm A --m M --kmax K [--start S] [--wallmin W] [--nomsg] [--managed] [--rest DIR] [--report]
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.yarn.api.ApplicationClientProtocol;
import org.apache.hadoop.yarn.api.protocolrecords.KillApplicationRequest;
import org.apache.hadoop.yarn.api.protocolrecords.KillApplicationResponse;
import org.apache.hadoop.yarn.api.records.*;
import org.apache.hadoop.yarn.client.ClientRMProxy;
import org.apache.hadoop.yarn.client.api.YarnClient;
import org.apache.hadoop.yarn.client.api.YarnClientApplication;
import org.apache.hadoop.yarn.conf.YarnConfiguration;

public class KillFlood {
  static String web;

  static String message(int i, int m) {
    if (m <= 0) return null;
    char[] c = new char[m];
    String head = "U11." + String.format("%06d", i) + ".";
    String tail = "TAILEND";
    head.getChars(0, head.length(), c, 0);
    for (int j = head.length(); j < m - tail.length(); j++) c[j] = (char) ('a' + (j % 26));
    tail.getChars(0, tail.length(), c, m - tail.length());
    return new String(c);
  }

  static String httpGet(String path, int timeoutMs) throws IOException {
    HttpURLConnection h = (HttpURLConnection) new java.net.URL(web + path).openConnection();
    h.setConnectTimeout(timeoutMs); h.setReadTimeout(timeoutMs);
    h.setRequestProperty("Accept", "application/json");
    try (InputStream in = h.getInputStream()) {
      ByteArrayOutputStream b = new ByteArrayOutputStream();
      byte[] buf = new byte[8192]; int n;
      while ((n = in.read(buf)) > 0) b.write(buf, 0, n);
      return b.toString("UTF-8");
    }
  }

  static long receivedBytes() {
    try {
      String j = httpGet("/jmx?qry=Hadoop:service=ResourceManager,name=RpcActivityForPort8032", 2000);
      int k = j.indexOf("\"ReceivedBytes\" : ");
      if (k < 0) return -1;
      int s = k + 18, e = s; while (e < j.length() && Character.isDigit(j.charAt(e))) e++;
      return Long.parseLong(j.substring(s, e));
    } catch (Exception e) { return -1; }
  }

  // returns state string, or null if RM unreachable for 10 s, or "TIMEOUT"
  static String waitState(ApplicationId id, String want, long maxMs) throws InterruptedException {
    long t0 = System.currentTimeMillis(), lastOk = t0; String s = "?";
    while (System.currentTimeMillis() - t0 < maxMs) {
      try {
        String j = httpGet("/ws/v1/cluster/apps/" + id + "/state", 2000);
        lastOk = System.currentTimeMillis();
        int k = j.indexOf("\"state\":\"");
        if (k >= 0) { s = j.substring(k + 9, j.indexOf('"', k + 9)); if (s.equals(want)) return s; }
      } catch (IOException e) {
        if (System.currentTimeMillis() - lastOk > 10000) return null;
      }
      Thread.sleep(100);
    }
    return "TIMEOUT(" + s + ")";
  }

  public static void main(String[] a) throws Exception {
    String arm = "x", restDir = null; int m = 0, kmax = 1, start = 1; double wallMin = 30;
    boolean nomsg = false, managed = false, report = false;
    for (int i = 0; i < a.length; i++) {
      switch (a[i]) {
        case "--arm": arm = a[++i]; break;
        case "--m": m = Integer.parseInt(a[++i]); break;
        case "--kmax": kmax = Integer.parseInt(a[++i]); break;
        case "--start": start = Integer.parseInt(a[++i]); break;
        case "--wallmin": wallMin = Double.parseDouble(a[++i]); break;
        case "--nomsg": nomsg = true; break;
        case "--managed": managed = true; break;
        case "--rest": restDir = a[++i]; break;
        case "--report": report = true; break;
        default: throw new IllegalArgumentException(a[i]);
      }
    }
    if (nomsg) m = 0;
    Configuration conf = new YarnConfiguration();
    conf.setLong("yarn.resourcemanager.connect.max-wait.ms", 10000);
    conf.setLong("yarn.resourcemanager.connect.retry-interval.ms", 1000);
    web = "http://" + conf.get("yarn.resourcemanager.webapp.address");
    YarnClient yc = YarnClient.createYarnClient();
    yc.init(conf); yc.start();
    ApplicationClientProtocol proto = ClientRMProxy.createRMProxy(conf, ApplicationClientProtocol.class);
    System.out.println("# KillFlood arm=" + arm + " m=" + m + " kmax=" + kmax + " start=" + start + " managed=" + managed
        + " rest=" + (restDir != null) + " user=" + System.getenv("HADOOP_USER_NAME") + " web=" + web
        + " maxMemory=" + Runtime.getRuntime().maxMemory());
    System.out.println("# i app M submit_ms kill_ret_ms killed_ms outcome sends rb_delta");
    long wall0 = System.currentTimeMillis();
    int done = 0;
    for (int i = start; i < start + kmax; i++) {
      if (System.currentTimeMillis() - wall0 > wallMin * 60000) { System.out.println("STOP wall " + wallMin + " min"); break; }
      ApplicationId id = null; long t0 = System.currentTimeMillis(), t1 = 0, t2 = 0, t3 = 0; int sends = 0; long rb0 = 0;
      try {
        YarnClientApplication app = yc.createApplication();
        ApplicationSubmissionContext ctx = app.getApplicationSubmissionContext();
        id = ctx.getApplicationId();
        ctx.setApplicationName("u11-" + arm + "-" + i);
        ctx.setQueue("default");
        ctx.setUnmanagedAM(!managed);
        ContainerLaunchContext clc = ContainerLaunchContext.newInstance(
            Collections.<String, LocalResource>emptyMap(), Collections.<String, String>emptyMap(),
            managed ? Collections.singletonList("sleep 600") : Collections.<String>emptyList(), null, null, null);
        ctx.setAMContainerSpec(clc);
        ctx.setResource(Resource.newInstance(1024, 1));
        yc.submitApplication(ctx);
        t1 = System.currentTimeMillis();
        String msg = message(i, m);
        rb0 = receivedBytes();
        t2 = System.currentTimeMillis();
        if (restDir != null) {
          File body = new File(restDir, "body.json");
          try (Writer w = new OutputStreamWriter(new FileOutputStream(body), StandardCharsets.UTF_8)) {
            w.write("{\"state\":\"KILLED\"");
            if (msg != null) { w.write(",\"diagnostics\":\""); w.write(msg); w.write("\""); }
            w.write("}");
          }
          msg = null;
          Process p = new ProcessBuilder("curl", "-s", "-o", new File(restDir, "put.out").getPath(), "-w", "%{http_code}",
              "-X", "PUT", "-H", "Content-Type: application/json", "--data-binary", "@" + body.getPath(),
              web + "/ws/v1/cluster/apps/" + id + "/state").redirectErrorStream(true).start();
          String code = new BufferedReader(new InputStreamReader(p.getInputStream())).readLine();
          p.waitFor(); sends = 1;
          if (code == null || !(code.equals("200") || code.equals("202"))) {
            String out = "";
            try { out = new String(java.nio.file.Files.readAllBytes(new File(restDir, "put.out").toPath()), "UTF-8"); } catch (Exception e) {}
            throw new IOException("HTTP " + code + " " + out.substring(0, Math.min(400, out.length())));
          }
        } else if (managed) {
          KillApplicationRequest req = KillApplicationRequest.newInstance(id);
          if (msg != null) req.setDiagnostics(msg);
          msg = null;
          while (true) {   // YarnClientImpl.killApplication's loop (poll interval 200 ms), counting sends
            KillApplicationResponse r = proto.forceKillApplication(req); sends++;
            if (r.getIsKillCompleted()) break;
            if (System.currentTimeMillis() - t2 > 60000) throw new IOException("kill not complete in 60 s");
            Thread.sleep(200);
          }
        } else {
          if (msg == null) yc.killApplication(id); else yc.killApplication(id, msg);
          msg = null; sends = 1;
        }
        t3 = System.currentTimeMillis();
      } catch (Throwable t) {
        String s = String.valueOf(t.getMessage());
        System.out.println("KILLFAIL i=" + i + " app=" + id + " after_ms=" + (System.currentTimeMillis() - t0) + " "
            + t.getClass().getName() + ": " + s.substring(0, Math.min(400, s.length())).replace('\n', ' '));
        System.out.flush();
        break;
      }
      String st = waitState(id, "KILLED", 30000);
      long t4 = System.currentTimeMillis();
      long rb = receivedBytes();
      System.out.println(i + " " + id + " " + m + " " + t0 + " " + t3 + " " + t4 + " " + st + " " + sends + " "
          + (rb >= 0 && rb0 >= 0 ? rb - rb0 : -1) + " submit_dur=" + (t1 - t0) + " kill_dur=" + (t3 - t2) + " wait_dur=" + (t4 - t3));
      System.out.flush();
      if (st == null) { System.out.println("STOP rm unreachable 10 s"); break; }
      if (!"KILLED".equals(st)) { System.out.println("STOP not KILLED in 30 s: " + st); break; }
      done++;
      if (report) {
        ApplicationReport r = yc.getApplicationReport(id);
        String d = r.getDiagnostics();
        System.out.println("REPORT i=" + i + " app=" + id + " diag_len=" + (d == null ? -1 : d.length()) + " head="
            + (d == null ? "" : d.substring(0, Math.min(130, d.length()))) + " tail="
            + (d == null ? "" : d.substring(Math.max(0, d.length() - 20))));
      }
    }
    System.out.println("DONE killed=" + done + " wall_ms=" + (System.currentTimeMillis() - wall0));
    System.out.flush();
    System.exit(0);
  }
}
