/*
 * Stage-4 harness, order 47 (cluster tier B3a "Flood client", as amended A7): N concurrent RegionServerReport RPCs
 * of a spoofed server (the live RS's host:port with startcode 1, so ServerManager answers YouAreDeadException with
 * no state change) carrying one Coprocessor whose name is S bytes of 'x'. Sent straight to the master's
 * RegionServerStatusService over one RpcClient (one connection), each call from its own thread released by a start
 * barrier. Usage: RsReportFlood <N> <S> <timeoutMs>   |   RsReportFlood --selftest
 * Prints "FLOOD ..." once per second and "FLOOD FINAL ..." at the end; first message of each class as
 * "FLOOD first-<class> ...". Classes: rejCount (CallQueueTooBigException "too many items queued"), rejBytes
 * (CallQueueTooBigException "max.callqueue.size too small?"), rejOther (other CallQueueTooBig text), answered
 * (YouAreDeadException), ok (no exception), other (anything else); pending = started - finished.
 */
package o47;

import java.util.EnumSet;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.ClusterMetrics;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.client.Admin;
import org.apache.hadoop.hbase.client.Connection;
import org.apache.hadoop.hbase.client.ConnectionFactory;
import org.apache.hadoop.hbase.ipc.HBaseRpcControllerImpl;
import org.apache.hadoop.hbase.ipc.RpcClient;
import org.apache.hadoop.hbase.ipc.RpcClientFactory;
import org.apache.hadoop.hbase.security.User;

import org.apache.hbase.thirdparty.com.google.protobuf.BlockingRpcChannel;

import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.ClusterStatusProtos.ServerLoad;
import org.apache.hadoop.hbase.shaded.protobuf.generated.HBaseProtos.Coprocessor;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RegionServerStatusProtos.RegionServerReportRequest;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RegionServerStatusProtos.RegionServerStatusService;

public final class RsReportFlood {
  static final String[] CLASSES = { "rejCount", "rejBytes", "rejOther", "answered", "ok", "other" };
  static final ConcurrentHashMap<String, AtomicInteger> COUNTS = new ConcurrentHashMap<>();
  static final ConcurrentHashMap<String, Boolean> FIRST = new ConcurrentHashMap<>();
  static final AtomicInteger STARTED = new AtomicInteger();
  static final AtomicInteger DONE = new AtomicInteger();
  static long T0;

  static String describe(Throwable e) {
    StringBuilder sb = new StringBuilder();
    for (Throwable t = e; t != null; t = t.getCause()) {
      sb.append(t.getClass().getName()).append(": ").append(t.getMessage()).append(" | ");
      if (t.getCause() == t) {
        break;
      }
    }
    return sb.toString().replace('\n', ' ');
  }

  static String classify(String d) {
    if (d == null) {
      return "ok";
    }
    if (d.contains("CallQueueTooBigException")) {
      if (d.contains("max.callqueue.size too small?")) {
        return "rejBytes";
      }
      if (d.contains("too many items queued ?")) {
        return "rejCount";
      }
      return "rejOther";
    }
    if (d.contains("YouAreDeadException")) {
      return "answered";
    }
    return "other";
  }

  static int c(String k) {
    return COUNTS.get(k).get();
  }

  static String line() {
    int rej = c("rejCount") + c("rejBytes") + c("rejOther");
    return String.format(
      "t=%.1f epoch=%.3f started=%d rejected=%d rejCount=%d rejBytes=%d rejOther=%d answered=%d ok=%d"
        + " other=%d pending=%d",
      (System.currentTimeMillis() - T0) / 1000.0, System.currentTimeMillis() / 1000.0, STARTED.get(),
      rej, c("rejCount"), c("rejBytes"), c("rejOther"), c("answered"), c("ok"), c("other"),
      STARTED.get() - DONE.get());
  }

  static int selftest() {
    String[][] cases = {
      { "org.apache.hbase.thirdparty.com.google.protobuf.ServiceException: org.apache.hadoop.hbase.CallQueueTooBigException: Call queue is full on h,16000,1, too many items queued ? | ", "rejCount" },
      { "org.apache.hbase.thirdparty.com.google.protobuf.ServiceException: org.apache.hadoop.hbase.CallQueueTooBigException: Call queue is full on h,16000,1, is hbase.ipc.server.max.callqueue.size too small? | ", "rejBytes" },
      { "org.apache.hbase.thirdparty.com.google.protobuf.ServiceException: org.apache.hadoop.hbase.YouAreDeadException: RegionServerReport received from h,16020,1, but another server with the same name and higher startcode is already registered, ignoring | ", "answered" },
      { "org.apache.hbase.thirdparty.com.google.protobuf.ServiceException: org.apache.hadoop.hbase.ipc.CallTimeoutException: Call id=5, waitTime=300001 | ", "other" },
      { "org.apache.hadoop.hbase.CallQueueTooBigException: something else | ", "rejOther" },
      { null, "ok" } };
    int bad = 0;
    for (int i = 0; i < cases.length; i++) {
      String got = classify(cases[i][0]);
      boolean pass = got.equals(cases[i][1]);
      bad += pass ? 0 : 1;
      System.out.println("SELFTEST case" + i + " expected=" + cases[i][1] + " got=" + got + " " + (pass ? "PASS" : "FAIL"));
    }
    System.out.println("SELFTEST " + (bad == 0 ? "PASS" : "FAIL " + bad));
    return bad;
  }

  public static void main(String[] args) throws Exception {
    for (String k : CLASSES) {
      COUNTS.put(k, new AtomicInteger());
    }
    if (args.length > 0 && args[0].equals("--selftest")) {
      System.exit(selftest() == 0 ? 0 : 1);
    }
    final int n = Integer.parseInt(args[0]);
    final int s = Integer.parseInt(args[1]);
    final int timeoutMs = Integer.parseInt(args[2]);
    Configuration conf = HBaseConfiguration.create();
    ServerName master, rs;
    String clusterId;
    try (Connection conn = ConnectionFactory.createConnection(conf); Admin admin = conn.getAdmin()) {
      ClusterMetrics cm = admin.getClusterMetrics(EnumSet.of(ClusterMetrics.Option.LIVE_SERVERS,
        ClusterMetrics.Option.MASTER, ClusterMetrics.Option.CLUSTER_ID));
      master = cm.getMasterName();
      clusterId = cm.getClusterId();
      rs = cm.getLiveServerMetrics().keySet().iterator().next();
      System.out.println("FLOOD setup master=" + master + " clusterId=" + clusterId + " liveServers="
        + cm.getLiveServerMetrics().keySet());
    }
    ServerName spoof = ServerName.valueOf(rs.getHostname(), rs.getPort(), 1L);
    StringBuilder name = new StringBuilder(s);
    for (int i = 0; i < s; i++) {
      name.append('x');
    }
    final RegionServerReportRequest req = RegionServerReportRequest.newBuilder()
      .setServer(ProtobufUtil.toServerName(spoof))
      .setLoad(ServerLoad.newBuilder().addCoprocessors(Coprocessor.newBuilder().setName(name.toString())))
      .build();
    System.out.println("FLOOD request spoof=" + spoof + " serializedSize=" + req.getSerializedSize()
      + " n=" + n + " s=" + s + " timeoutMs=" + timeoutMs);
    RpcClient client = RpcClientFactory.createClient(conf, clusterId);
    BlockingRpcChannel ch = client.createBlockingRpcChannel(master, User.getCurrent(), timeoutMs);
    final RegionServerStatusService.BlockingInterface stub = RegionServerStatusService.newBlockingStub(ch);
    final CountDownLatch barrier = new CountDownLatch(1);
    for (int i = 0; i < n; i++) {
      Thread t = new Thread(() -> {
        try {
          barrier.await();
        } catch (InterruptedException e) {
          return;
        }
        STARTED.incrementAndGet();
        String d = null;
        try {
          stub.regionServerReport(new HBaseRpcControllerImpl(), req);
        } catch (Throwable e) {
          d = describe(e);
        }
        String k = classify(d);
        COUNTS.get(k).incrementAndGet();
        DONE.incrementAndGet();
        if (FIRST.putIfAbsent(k, Boolean.TRUE) == null) {
          System.out.println("FLOOD first-" + k + " " + line() + " msg="
            + (d == null ? "-" : d.substring(0, Math.min(400, d.length()))));
        }
      }, "flood-" + i);
      t.setDaemon(true);
      t.start();
    }
    T0 = System.currentTimeMillis();
    System.out.println("FLOOD barrier-release epoch=" + T0 / 1000.0);
    barrier.countDown();
    long limit = T0 + timeoutMs + 30_000L;
    while (true) {
      Thread.sleep(1000);
      System.out.println("FLOOD " + line());
      if (DONE.get() >= n || System.currentTimeMillis() > limit) {
        break;
      }
    }
    System.out.println("FLOOD FINAL " + line());
    System.out.flush();
    client.close();
    System.exit(0);
  }
}
